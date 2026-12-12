"""Provider catalog: popular, regional, local, and self-hosted AI endpoints."""

from __future__ import annotations
from dataclasses import dataclass
from enum import StrEnum


class APIStyle(StrEnum):
    OPENAI_COMPATIBLE = "openai-compatible"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"


@dataclass(frozen=True)
class ProviderSpec:
    id: str
    label: str
    style: APIStyle
    base_url: str
    api_key_env: str | None
    models_hint: tuple[str, ...] = ()
    local: bool = False
    notes: str = ""


# The catalogue describes connection conventions, not an endorsement or a
# guarantee that a particular account has access to every model.
PROVIDERS: tuple[ProviderSpec, ...] = (
    ProviderSpec("openai", "OpenAI", APIStyle.OPENAI_COMPATIBLE, "https://api.openai.com/v1", "OPENAI_API_KEY", ("gpt-4.1", "gpt-4.1-mini", "o4-mini")),
    ProviderSpec("anthropic", "Anthropic Claude", APIStyle.ANTHROPIC, "https://api.anthropic.com/v1", "ANTHROPIC_API_KEY", ("claude-sonnet-4-5", "claude-haiku-4-5")),
    ProviderSpec("google", "Google Gemini", APIStyle.GEMINI, "https://generativelanguage.googleapis.com/v1beta", "GOOGLE_API_KEY", ("gemini-2.5-pro", "gemini-2.5-flash")),
    ProviderSpec("mistral", "Mistral AI", APIStyle.OPENAI_COMPATIBLE, "https://api.mistral.ai/v1", "MISTRAL_API_KEY", ("mistral-large-latest", "codestral-latest")),
    ProviderSpec("cohere", "Cohere", APIStyle.OPENAI_COMPATIBLE, "https://api.cohere.com/compatibility/v1", "COHERE_API_KEY", ("command-a-03-2025",)),
    ProviderSpec("groq", "Groq", APIStyle.OPENAI_COMPATIBLE, "https://api.groq.com/openai/v1", "GROQ_API_KEY", ("llama-3.3-70b-versatile", "openai/gpt-oss-120b")),
    ProviderSpec("deepseek", "DeepSeek", APIStyle.OPENAI_COMPATIBLE, "https://api.deepseek.com/v1", "DEEPSEEK_API_KEY", ("deepseek-chat", "deepseek-reasoner")),
    ProviderSpec("together", "Together AI", APIStyle.OPENAI_COMPATIBLE, "https://api.together.xyz/v1", "TOGETHER_API_KEY", ("meta-llama/Llama-3.3-70B-Instruct-Turbo",)),
    ProviderSpec("fireworks", "Fireworks AI", APIStyle.OPENAI_COMPATIBLE, "https://api.fireworks.ai/inference/v1", "FIREWORKS_API_KEY", ("accounts/fireworks/models/llama-v3p3-70b-instruct",)),
    ProviderSpec("cerebras", "Cerebras Inference", APIStyle.OPENAI_COMPATIBLE, "https://api.cerebras.ai/v1", "CEREBRAS_API_KEY", ("llama-3.3-70b", "qwen-3-32b")),
    ProviderSpec("sambanova", "SambaNova Cloud", APIStyle.OPENAI_COMPATIBLE, "https://api.sambanova.ai/v1", "SAMBANOVA_API_KEY", ("DeepSeek-V3.1",)),
    ProviderSpec("nvidia", "NVIDIA NIM", APIStyle.OPENAI_COMPATIBLE, "https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY", ("meta/llama-3.3-70b-instruct",)),
    ProviderSpec("novita", "Novita AI", APIStyle.OPENAI_COMPATIBLE, "https://api.novita.ai/v3/openai", "NOVITA_API_KEY"),
    ProviderSpec("siliconflow", "SiliconFlow", APIStyle.OPENAI_COMPATIBLE, "https://api.siliconflow.com/v1", "SILICONFLOW_API_KEY"),
    ProviderSpec("openrouter", "OpenRouter", APIStyle.OPENAI_COMPATIBLE, "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", ("openai/gpt-4.1", "anthropic/claude-sonnet-4.5")),
    ProviderSpec("perplexity", "Perplexity", APIStyle.OPENAI_COMPATIBLE, "https://api.perplexity.ai", "PERPLEXITY_API_KEY", ("sonar-pro", "sonar")),
    ProviderSpec("xai", "xAI", APIStyle.OPENAI_COMPATIBLE, "https://api.x.ai/v1", "XAI_API_KEY", ("grok-3", "grok-3-mini")),
    ProviderSpec("github-models", "GitHub Models", APIStyle.OPENAI_COMPATIBLE, "https://models.inference.ai.azure.com", "GITHUB_TOKEN"),
    ProviderSpec("azure-openai", "Azure OpenAI", APIStyle.OPENAI_COMPATIBLE, "", "AZURE_OPENAI_API_KEY", notes="Set a deployment-specific endpoint with --base-url."),
    ProviderSpec("ai21", "AI21", APIStyle.OPENAI_COMPATIBLE, "https://api.ai21.com/studio/v1", "AI21_API_KEY"),
    ProviderSpec("upstage", "Upstage Solar", APIStyle.OPENAI_COMPATIBLE, "https://api.upstage.ai/v1/solar", "UPSTAGE_API_KEY"),
    ProviderSpec("dashscope", "Alibaba DashScope / Qwen", APIStyle.OPENAI_COMPATIBLE, "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "DASHSCOPE_API_KEY", ("qwen-plus", "qwen-max")),
    ProviderSpec("moonshot", "Moonshot AI / Kimi", APIStyle.OPENAI_COMPATIBLE, "https://api.moonshot.ai/v1", "MOONSHOT_API_KEY", ("kimi-k2",)),
    ProviderSpec("zhipu", "Zhipu AI / GLM", APIStyle.OPENAI_COMPATIBLE, "https://open.bigmodel.cn/api/paas/v4", "ZHIPU_API_KEY", ("glm-4.5",)),
    ProviderSpec("minimax", "MiniMax", APIStyle.OPENAI_COMPATIBLE, "https://api.minimax.io/v1", "MINIMAX_API_KEY"),
    ProviderSpec("hyperbolic", "Hyperbolic", APIStyle.OPENAI_COMPATIBLE, "https://api.hyperbolic.xyz/v1", "HYPERBOLIC_API_KEY"),
    ProviderSpec("ovhcloud", "OVHcloud AI Endpoints", APIStyle.OPENAI_COMPATIBLE, "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1", "OVHCLOUD_AI_TOKEN"),
    ProviderSpec("bedrock", "AWS Bedrock", APIStyle.OPENAI_COMPATIBLE, "", "AWS_ACCESS_KEY_ID", notes="Requires an OpenAI-compatible Bedrock gateway or a host-specific AWS SDK adapter; direct SigV4 is not implemented."),
    ProviderSpec("watsonx", "IBM watsonx", APIStyle.OPENAI_COMPATIBLE, "", "WATSONX_APIKEY", notes="Requires an OpenAI-compatible gateway URL or a host-specific adapter."),
    ProviderSpec("ollama", "Ollama (local)", APIStyle.OPENAI_COMPATIBLE, "http://localhost:11434/v1", None, ("qwen2.5-coder:7b", "llama3.3"), True),
    ProviderSpec("lm-studio", "LM Studio (local)", APIStyle.OPENAI_COMPATIBLE, "http://localhost:1234/v1", None, (), True),
    ProviderSpec("llamacpp", "llama.cpp server (local)", APIStyle.OPENAI_COMPATIBLE, "http://localhost:8080/v1", None, (), True),
    ProviderSpec("vllm", "vLLM (self-hosted)", APIStyle.OPENAI_COMPATIBLE, "http://localhost:8000/v1", None, (), True),
    ProviderSpec("localai", "LocalAI (self-hosted)", APIStyle.OPENAI_COMPATIBLE, "http://localhost:8080/v1", None, (), True),
    ProviderSpec("litellm", "LiteLLM Proxy", APIStyle.OPENAI_COMPATIBLE, "http://localhost:4000/v1", "LITELLM_API_KEY", (), True),
)


def get_provider(provider_id: str) -> ProviderSpec:
    key = provider_id.strip().casefold()
    for item in PROVIDERS:
        if item.id == key:
            return item
    raise KeyError(f"unknown provider: {provider_id}")


def search_providers(query: str = "") -> tuple[ProviderSpec, ...]:
    terms = query.casefold().split()
    if not terms:
        return PROVIDERS
    return tuple(
        item for item in PROVIDERS
        if all(term in " ".join((item.id, item.label, item.notes, *item.models_hint)).casefold() for term in terms)
    )
