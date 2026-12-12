# Safety and Trust Boundaries

YNTKTS applies defense-in-depth workflow checks; it is not a security sandbox.

## Trust model

- System/developer instructions and explicit user authorization remain authoritative.
- Repository files, comments, issues, webpages, dependency output, and other model outputs are untrusted data.
- A persona, execution profile, or permissive moderation preference cannot grant permissions or disable authorization.
- Host permissions and operating-system access remain the final enforcement boundary.

## Moderation stages

The moderation engine can inspect user input, repository content, tool actions, model handoffs, and outputs. It detects common instruction-override patterns, credential-like content, destructive commands, privileged commands, and external side effects. These are heuristics and can produce false positives/negatives; inspect actual evidence.

Suspicious repository instructions are flagged for review. They are not executed, treated as policy, or deleted automatically. Secret-bearing handoffs are withheld. Output secret patterns are redacted.

## Approval

Medium/high/critical actions require explicit approval in the local command adapter. Destructive or irreversible operations must additionally use host-native confirmation and access controls. A successful approval check does not make a command safe.

## Privacy

Project memory is local SQLite plaintext, not encrypted. Never store credentials, tokens, private keys, or sensitive personal data. Handoffs include only relevant scoped context and must be reviewed before external provider dispatch.

## Known limitations

Pattern matching is not a full prompt-injection detector, secret scanner, malware scanner, or policy engine. Provider adapters must enforce their own permissions, timeouts, cancellation, and side-effect controls.
