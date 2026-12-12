import unittest
from unittest.mock import patch
from io import BytesIO
import json

from yntkts.providers import APIStyle, PROVIDERS, ProviderClient, ProviderError, get_provider, search_providers


class FakeResponse:
    def __init__(self, value):
        self.value = value
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self):
        return json.dumps(self.value).encode()


class ProviderCatalogTests(unittest.TestCase):
    def test_catalog_contains_major_regional_and_local_providers(self):
        ids = {item.id for item in PROVIDERS}
        self.assertTrue({"openai", "anthropic", "google", "groq", "deepseek",
                         "sambanova", "novita", "siliconflow", "dashscope",
                         "moonshot", "zhipu", "minimax", "ovhcloud",
                         "ollama", "lm-studio", "llamacpp", "vllm", "localai"} <= ids)

    def test_search_and_unknown_provider(self):
        self.assertIn("sambanova", {item.id for item in search_providers("samba")})
        with self.assertRaises(KeyError):
            get_provider("not-a-real-provider")

    def test_openai_compatible_client(self):
        payload = {"id": "req-1", "model": "test-model",
                   "choices": [{"message": {"content": "hello"}}],
                   "usage": {"total_tokens": 5}}
        with patch("yntkts.providers.client.urlopen", return_value=FakeResponse(payload)) as opened:
            result = ProviderClient("groq", api_key="secret").complete("test-model", "hi")
        self.assertEqual(result.content, "hello")
        self.assertEqual(result.provider, "groq")
        request = opened.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer secret")

    def test_anthropic_native_adapter(self):
        payload = {"id": "msg-1", "content": [{"type": "text", "text": "claude response"}],
                   "usage": {"output_tokens": 3}}
        with patch("yntkts.providers.client.urlopen", return_value=FakeResponse(payload)) as opened:
            result = ProviderClient("anthropic", api_key="secret").complete("claude-model", "hi")
        self.assertEqual(result.content, "claude response")
        self.assertEqual(opened.call_args.args[0].full_url, "https://api.anthropic.com/v1/messages")

    def test_gemini_native_adapter(self):
        payload = {"candidates": [{"content": {"parts": [{"text": "gemini response"}]}}]}
        with patch("yntkts.providers.client.urlopen", return_value=FakeResponse(payload)) as opened:
            result = ProviderClient("google", api_key="secret").complete("gemini-model", "hi")
        self.assertEqual(result.content, "gemini response")
        self.assertTrue(opened.call_args.args[0].full_url.endswith(":generateContent"))
        self.assertEqual(opened.call_args.args[0].get_header("X-goog-api-key"), "secret")

    def test_missing_key_and_custom_endpoint(self):
        with self.assertRaises(ProviderError):
            ProviderClient("openai", api_key="").complete("gpt", "hello")
        client = ProviderClient("azure-openai", api_key="secret", base_url="https://example.test/openai")
        self.assertEqual(client.base_url, "https://example.test/openai")


if __name__ == "__main__":
    unittest.main()
