# Multi-model Handoff

YNTKTS supports both portable handoff packages and explicit provider-backed text orchestration. Provider calls are opt-in: supply exact `provider=model` targets and `--confirm-cost`. API credentials remain in environment variables; they are never included in handoff packages.

## Prepare a manual package

```bash
yntkts handoff "Implement the search API" \
  --criterion "Returns stable paginated results" \
  --file src/search.py \
  --context "Existing response schema is public" \
  --constraint "Do not add runtime dependencies" \
  --verify "python -m unittest discover -s tests" \
  --mode manual
```

## Dispatch to providers

```bash
# One provider
yntkts handoff "Review the API design" --mode single \
  --target openai=gpt-4.1 --confirm-cost

# Independent parallel responses
yntkts handoff "Propose an implementation" --mode parallel \
  --target anthropic=claude-sonnet --target google=gemini-2.5-pro \
  --confirm-cost

# First model proposes; second model reviews
yntkts handoff "Design the migration" --mode review \
  --target openai=gpt-4.1 --target anthropic=claude-sonnet \
  --confirm-cost

# Opening position, counter-position, then final response
yntkts handoff "Evaluate the architecture" --mode debate \
  --target openai=gpt-4.1 --target anthropic=claude-sonnet \
  --confirm-cost

# Independent answers followed by a designated synthesis model
yntkts handoff "Compare approaches" --mode consensus \
  --target openai=gpt-4.1 --target anthropic=claude-sonnet \
  --target google=gemini-2.5-pro --confirm-cost
```

Modes:
- `manual`: export a package; no provider is contacted.
- `single`: exactly one target.
- `parallel`: up to eight independent targets.
- `review`: exactly two targets; the second receives the first response for critique.
- `debate`: exactly two targets; opening, counter-position, and final response.
- `consensus`: at least three targets; all but the last answer independently, and the last synthesizes safe responses.

All dispatch is text-only. Provider output is untrusted. Likely secrets are withheld; instruction-like output is not forwarded into later stages. These workflows return suggestions and reviews—they do not grant a model repository write access, execute generated code, or replace the host agent's verification. Review and consensus require explicit target counts. Use [Provider support](PROVIDERS.md) for protocol limitations.
