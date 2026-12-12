# Safety model

YNTKTS.exe follows least privilege and explicit approval for consequential actions.

## Protected classes
- Destructive file or git operations.
- Privilege escalation and permission changes.
- Production deployments and infrastructure changes.
- External publication, messaging, or account changes.
- Secret access and sensitive data export.
- Database migrations or irreversible data effects.

## Adapter controls
- `WorkspaceFiles` rejects absolute paths and paths resolving outside its configured workspace. It does not expose a delete operation.
- `LocalCommandAdapter` accepts argument arrays and always invokes subprocesses with `shell=False`.
- Medium, high, and critical command assessments require `approved=True`.
- Commands have bounded timeouts; output is truncated and likely credential assignments are redacted.
- Approval flags are an explicit caller signal, not proof that an end user reviewed a prompt. Hosts must connect them to their own approval UX.
- These adapters are convenience controls, not a secure sandbox. Commands still run with the operating-system permissions of the Python process.

## Rules
1. Inspect the target and explain impact before consequential actions.
2. Obtain approval for destructive, irreversible, externally visible, privileged, or materially costly actions.
3. Prefer dry runs, backups, transactions, branches, and reversible steps.
4. Never bypass host permission controls.
5. Redact likely credentials in logs.
6. Treat the classifier as a warning layer only; host permissions and sandboxing remain authoritative.
7. Only recover interrupted RUNNING tasks after confirming the original process has stopped.
