# Multi-model Handoff

The core creates portable handoff packages; host adapters are responsible for actual provider calls.

```bash
yntkts handoff "Implement the search API" \
  --criterion "Returns stable paginated results" \
  --file src/search.py \
  --context "Existing response schema is public" \
  --constraint "Do not add runtime dependencies" \
  --verify "python -m unittest discover -s tests" \
  --mode manual
```

Modes: manual, single, parallel, review, debate, consensus. Packages contain acceptance criteria, relevant context, exact file scope, constraints, expected output, and verification. If no connected provider adapter is supplied, YNTKTS explicitly leaves dispatch unexecuted and returns a ready-to-send package. Never send secrets or irrelevant private context to external models.
