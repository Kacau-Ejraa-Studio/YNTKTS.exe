"""Provider-neutral text completion client using stdlib HTTP transports."""

from __future__ import annotations
import json
import os
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .catalog import APIStyle, ProviderSpec, get_provider


class ProviderError(RuntimeError):
    """A provider request failed without exposing credentials or response bodies."""


@dataclass(frozen=True)
class Completion:
    provider: str
    model: str
    content: str
    request_id: str = ""
    usage: dict[str, object] | None = None


class ProviderClient:
    def __init__(self, provider: str, *, api_key: str | None = None,
                 base_url: str | None = None, timeout: float = 60,
                 api_version: str | None = None) -> None:
        self.spec = get_provider(provider)
        if timeout <= 0 or timeout > 300:
            raise ValueError("timeout must be between 0 and 300 seconds")
        self.api_key = api_key if api_key is not None else (
            os.getenv(self.spec.api_key_env, "") if self.spec.api_key_env else ""
        )
        self.base_url = (base_url or self.spec.base_url).rstrip("/")
        self.timeout = timeout
        self.api_version = api_version or "2023-06-01"

    def _request(self, url: str, payload: dict[str, object], headers: dict[str, str]) -> dict[str, object]:
        request = Request(url, data=json.dumps(payload).encode("utf-8"),
                          headers=headers, method="POST")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise ProviderError(f"{self.spec.id} returned HTTP {exc.code}.") from None
        except (URLError, TimeoutError, OSError):
            raise ProviderError(f"{self.spec.id} request failed or timed out.") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ProviderError(f"{self.spec.id} returned invalid JSON.") from None
        if not isinstance(result, dict):
            raise ProviderError(f"{self.spec.id} returned an unexpected response.")
        return result

    def complete(self, model: str, prompt: str, *, system: str = "You are a helpful AI assistant.",
                 max_tokens: int = 2048) -> Completion:
        if not model.strip() or not prompt.strip():
            raise ValueError("model and prompt cannot be empty")
        if not 1 <= max_tokens <= 8192:
            raise ValueError("max_tokens must be between 1 and 8192")
        if not self.base_url:
            raise ProviderError(f"{self.spec.id} requires a configured --base-url.")
        if self.spec.api_key_env and not self.api_key:
            raise ProviderError(f"Missing credential: set {self.spec.api_key_env}.")
        if self.spec.style is APIStyle.ANTHROPIC:
            headers = {"x-api-key": self.api_key, "anthropic-version": self.api_version,
                       "content-type": "application/json"}
            data = self._request(self.base_url + "/messages", {
                "model": model, "max_tokens": max_tokens, "system": system,
                "messages": [{"role": "user", "content": prompt}],
            }, headers)
            try:
                content = "\n".join(
                    block["text"] for block in data["content"]
                    if block.get("type") == "text" and isinstance(block.get("text"), str)
                )
                if not content:
                    raise TypeError
                return Completion(self.spec.id, model, content, str(data.get("id", "")),
                                  data.get("usage") if isinstance(data.get("usage"), dict) else None)
            except (KeyError, TypeError):
                raise ProviderError("Anthropic response did not contain text.") from None
        if self.spec.style is APIStyle.GEMINI:
            headers = {"content-type": "application/json"}
            if self.api_key:
                headers["x-goog-api-key"] = self.api_key
            url = f"{self.base_url}/models/{model}:generateContent"
            data = self._request(url, {
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": max_tokens},
            }, headers)
            try:
                content = "\n".join(part["text"] for part in data["candidates"][0]["content"]["parts"]
                                    if isinstance(part.get("text"), str))
                if not content:
                    raise TypeError
                return Completion(self.spec.id, model, content, usage=data.get("usageMetadata"))
            except (KeyError, IndexError, TypeError):
                raise ProviderError("Gemini response did not contain text.") from None
        headers = {"content-type": "application/json"}
        if self.api_key:
            headers["authorization"] = "Bearer " + self.api_key
        data = self._request(self.base_url + "/chat/completions", {
            "model": model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
        }, headers)
        try:
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                raise TypeError
            usage = data.get("usage")
            return Completion(self.spec.id, str(data.get("model", model)), content,
                              str(data.get("id", "")), usage if isinstance(usage, dict) else None)
        except (KeyError, IndexError, TypeError):
            raise ProviderError(f"{self.spec.id} response did not contain text.") from None
