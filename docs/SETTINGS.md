# Agent Settings

Settings are independent and stored in `.yntkts/settings.toml`.

```toml
[agent]
execution_mode = "ultra-speed"

[communication]
mode = "silent"
ask_questions = "when-needed"

[moderation]
mode = "strict"

[personality]
name = "YNTKTS"
presentation = "feminine"
tone = "calm, direct, practical"
humor = "light"
verbosity = "concise"
custom_instructions = ""

[notifications]
enabled = ["success", "warning", "error", "needs-input", "blocked"]
```

Execution profiles are workflow preferences, not permissions. High-risk tasks retain thorough verification. Communication settings control narration, not required approval. Personality affects tone only.

Ask Never suppresses routine preference questions, not consequential safety or authorization questions. Ask Minimal and Ask When Needed use safe defaults and ask only for material blockers. Ask Freely permits more preference questions.

Notification events are typed and filtered by enabled categories. A connected host sink must confirm delivery before YNTKTS reports a notification as delivered. Without a sink, the event remains undelivered and is reported honestly.
