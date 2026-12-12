# AI Provider Compatibility

YNTKTS uses a provider-neutral interface. Browse available endpoints with `yntkts providers`; filter by a name or keyword with `yntkts providers --search local`.

## Supported connection families

- **Native protocols:** Anthropic Messages API; Google Gemini generateContent API.
- **OpenAI-compatible endpoints:** OpenAI, Mistral, Cohere compatibility API, Groq, DeepSeek, Together AI, Fireworks AI, Cerebras, SambaNova, NVIDIA NIM, Novita, SiliconFlow, OpenRouter, Perplexity, xAI, GitHub Models, AI21, Upstage, Alibaba DashScope/Qwen, Moonshot/Kimi, Zhipu/GLM, MiniMax, Hyperbolic, OVHcloud AI Endpoints.
- **Local and self-hosted:** Ollama, LM Studio, llama.cpp server, vLLM, LocalAI, LiteLLM Proxy.
- **Custom gateway:** Azure OpenAI, Bedrock-compatible gateways, IBM watsonx-compatible gateways, and other OpenAI-compatible services can use `--base-url`.

The catalogue describes protocol conventions, not guaranteed account entitlements or live model availability. Vendor model IDs, URLs, API versions, regions, and quotas can change. Check vendor documentation before use. Direct AWS Bedrock SigV4 and native IBM watsonx authentication are not implemented by the generic client; use a compatible gateway or write a dedicated adapter.

## Browse

```bash
yntkts providers
yntkts providers --search qwen
yntkts providers --search local
yntkts providers --json
```

## Single provider

Set the matching environment variable, such as `GROQ_API_KEY`, `DEEPSEEK_API_KEY`, `ANTHROPIC_API_KEY`, or `GOOGLE_API_KEY`.

```bash
yntkts complete --target groq=llama-3.3-70b-versatile \
  --prompt "Review this design" --confirm-cost
```

## Multiple providers in parallel

```bash
yntkts complete \
  --target groq=llama-3.3-70b-versatile \
  --target deepseek=deepseek-chat \
  --target ollama=qwen2.5-coder:7b \
  --prompt "Independently review the design" --confirm-cost
```

Use `--sequential` to call providers one at a time. At most eight targets are accepted. A partial provider failure does not discard successful responses. Provider usage may incur charges, so requests require explicit `--confirm-cost`.

## Adapter boundaries

The common contract normalizes text completions, request IDs, and usage metadata. OpenAI-compatible text endpoints do not imply support for tools, image/audio/video, structured output, streaming, caching, or fine-tuning. Those require explicit capability adapters. Local endpoints may not require credentials. Use `--base-url` for a custom endpoint with one target.

Credentials are read from environment variables and never written to project context or handoff packages. Provider responses are untrusted input and must be moderated before they influence code changes or tool calls.
