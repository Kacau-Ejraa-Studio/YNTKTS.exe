# YNTKTS Agent Runtime

YNTKTS.exe is the agent runtime facade and a set of composable engines. It remains runtime-agnostic: the host model performs reasoning and generation; YNTKTS supplies workflow policy, durable state, context, moderation, and adapters.

## Quick start

```bash
python -m pip install .
yntkts init
yntkts doctor
yntkts status
yntkts settings show
yntkts setup quick
yntkts request "Implement the endpoint; keep the public API stable"
yntkts task add "Implement endpoint" --file src/api.py
yntkts task list
yntkts task relate <task-id> pause --detail "Waiting for updated requirements"
yntkts task relate <task-id> resume
yntkts handoff "Implement endpoint" --criterion "Returns 200" --file src/api.py
```

## Runtime API

```python
from yntkts import YNTKTSAgent
from yntkts.settings import AgentSettings, ExecutionMode, CommunicationMode

agent = YNTKTSAgent.open(".")
analysis = agent.analyze("Implement endpoint; keep the API stable")
applier = agent.change_applier()
print(agent.pending_work())
print(agent.system_guidance())
```

## Independent settings

Settings are stored in `.yntkts/settings.toml`:

- Execution: ultra-speed, speed, balanced, thorough, minimal, quality-first, refactor, debug, autonomous, precision, exploration.
- Communication: silent, concise, normal.
- Ask questions: never, minimal, when-needed, freely. A consequential approval or safety blocker is never suppressed.
- Moderation: strict, balanced, permissive, custom. Permissive never disables authorization, approval gates, or secret protections.
- Personality: editable name, presentation, tone, humor, verbosity, and custom presentation instructions.
- Notifications: success, info, warning, error, needs-input, blocked, progress. Actual delivery depends on host notification support.

Execution profile, safety policy, and communication policy are separate. Profiles map to the existing speed/balanced/thorough verification effort scale; high-risk work retains its safety floor. Persona customization affects presentation only.

## First-run context

`yntkts setup quick|guided|skip|later` manages:

- `.yntkts/CONTEXT.md`: stable purpose, stack, architecture.
- `.yntkts/STATE.md`: current state and unfinished work.
- `.yntkts/DECISIONS.md`: durable decisions.
- `.yntkts/HISTORY.md`: meaningful delivery summaries.

Existing files are preserved. Context retrieval is selective. Verify remembered facts against source code; source remains authoritative. Never store credentials or sensitive personal information.

## Task continuity

The ledger tracks pending, running, done, failed, blocked, paused, and cancelled tasks. Event history records user-requested pause/resume/cancel/replace/reprioritize relationships. New work should not silently erase older work. A replacement explicitly links the new task to the cancelled task. Interrupted RUNNING work must only be recovered after confirming its original runner stopped.

## Moderation

Moderation checks user input, repository text, tool actions, handoffs, and outputs for likely prompt injection, secrets, policy overrides, destructive actions, privileged commands, and external side effects. Findings are proportionate: suspicious repository text is reviewed as untrusted data, not automatically executed or deleted. Credentials are blocked from handoffs and redacted from output. Host permissions remain authoritative.

## Multi-model handoff

The handoff builder creates portable Markdown/JSON packages with task, criteria, scoped files, context, constraints, expected output, and verification. Modes include manual, single, parallel, review, debate, and consensus. The core does not claim a provider is connected: host adapters must actually dispatch the package. Without an adapter, the package is ready for manual transfer.

## Limits

YNTKTS does not supply model inference, vendor API credentials, guaranteed notification delivery, a secure OS sandbox, or autonomous external actions. Host capabilities must be registered explicitly. The core never fabricates workers or tool results.


## Approved workspace changes

The runtime facade exposes change sets through agent.change_applier(). A change
set must be previewed and explicitly approved before any file is changed.
Updates/deletions carry SHA-256 preconditions. The optional Python
apply_and_verify() API rolls back when required checks fail or are skipped.

Automatic retries also require both a retryable worker result and, by default,
task metadata containing idempotent=true. Tasks without that marker do not
repeat automatically; suppressed retries appear in the task event history.
