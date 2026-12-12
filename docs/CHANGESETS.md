# Workspace Change Sets

YNTKTS can apply bounded text-file changes through an explicit preview and
approval boundary. The unified runtime exposes the workspace-scoped API with
agent.change_applier(). This connects model-produced proposals to the existing
workspace and verification adapters without giving a model direct filesystem
authority.

## Safety model

- Preview validates the complete set and writes nothing.
- Apply requires explicit approval.
- New files are create-only; they cannot silently overwrite existing files.
- Updates and deletions require the current file SHA-256 digest.
- Stale files, symlinks, path traversal, protected directories, duplicate paths,
  oversized files, and oversized batches are rejected.
- Replacements are staged and committed per file with os.replace.
- Failed writes trigger best-effort rollback of already-applied files.
- Verification can run existing checks and roll back when a required check fails.
- If another process edits an affected file during verification, rollback refuses
  to overwrite that external edit and returns rollback_error.

This is defense-in-depth, not a secure OS sandbox or crash-proof multi-file
filesystem transaction. Host permissions remain authoritative.

## Change specification

A JSON file passed to yntkts changeset preview|apply uses this structure:

~~~json
{
  "id": "stable-change-id",
  "summary": "Add a small configuration file",
  "changes": [
    {
      "path": "config/example.toml",
      "content": "enabled = true\n"
    }
  ]
}
~~~

A new file omits expected_sha256. Updating or deleting an existing file requires
its current SHA-256 digest:

~~~json
{
  "path": "src/example.py",
  "content": "print('updated')\n",
  "expected_sha256": "replace-with-the-current-64-character-sha256"
}
~~~

For deletion, set content to null and include the digest. The CLI is preview-only
unless --approve is explicitly supplied:

~~~bash
yntkts changeset preview changes.json
yntkts changeset apply changes.json
yntkts changeset apply changes.json --approve
~~~

## Python API with verification

~~~python
from pathlib import Path

from yntkts.adapters import LocalCommandAdapter
from yntkts.changeset import ChangeSet, ChangeSetApplier, FileChange, sha256_text
from yntkts.models import Mode
from yntkts.verification import VerificationCheck, VerificationRunner

root = Path(".")
changes = ChangeSet(
    summary="Update the app configuration",
    changes=(
        FileChange("config/app.toml", "enabled = true\n"),
        FileChange(
            "src/app.py",
            "print('updated')\n",
            expected_sha256=sha256_text((root / "src/app.py").read_text()),
        ),
    ),
)
runner = VerificationRunner(LocalCommandAdapter(root), Mode.BALANCED)
result = ChangeSetApplier(root).apply_and_verify(
    changes,
    [VerificationCheck("unit", "Unit tests", ("python", "-m", "unittest", "discover", "-s", "tests"))],
    runner,
    approved=True,
)
print(result.verified, result.rolled_back, result.rollback_error)
~~~

An optional verification list may be included in the change-set JSON. Preview
reports the checks but never runs them. Applying a spec with checks requires
both --approve (file writes) and --approve-verification (command execution).
Verification commands are argv arrays and run without a shell. Required failed
or skipped checks trigger rollback. The spec cannot approve its own commands;
the separate CLI flag is required.

Example verification entry:

~~~json
{
  "id": "unit",
  "label": "Unit tests",
  "args": ["python", "-m", "unittest", "discover", "-s", "tests"],
  "level": "standard",
  "required": true
}
~~~

Default limits are 50 files, 1 MB per file, and 5 MB total before/after data.
