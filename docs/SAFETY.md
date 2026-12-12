# Safety model

YNTKTS.exe follows least privilege and explicit approval for consequential actions.

## Protected classes
- Destructive file or git operations.
- Privilege escalation and permission changes.
- Production deployments and infrastructure changes.
- External publication, messaging, or account changes.
- Secret access and sensitive data export.
- Database migrations or irreversible data effects.

## Rules
1. Inspect the target and explain impact before consequential actions.
2. Obtain approval for destructive, irreversible, externally visible, privileged, or materially costly actions.
3. Prefer dry runs, backups, transactions, branches, and reversible steps.
4. Never bypass host permission controls.
5. Redact likely credentials in logs.
6. Treat the classifier as a warning layer only; host permissions and sandboxing remain authoritative.
