import tempfile
import unittest
from pathlib import Path

from yntkts.changeset import (
    ChangeSet,
    ChangeSetApplier,
    ChangeSetApprovalRequired,
    ChangeSetConflict,
    FileChange,
    sha256_text,
)
from yntkts.models import Mode
from yntkts.verification import VerificationCheck, VerificationReport, VerificationResult


class StaticVerificationRunner:
    def __init__(self, passed=True):
        self.passed = passed

    def run(self, checks):
        return VerificationReport(
            Mode.BALANCED,
            tuple(VerificationResult(
                check_id=check.id,
                label=check.label,
                required=check.required,
                passed=self.passed,
            ) for check in checks),
        )


class ChangeSetTests(unittest.TestCase):
    def test_preview_is_read_only_and_reports_digests(self):
        with tempfile.TemporaryDirectory() as directory:
            applier = ChangeSetApplier(directory)
            changes = ChangeSet("add a config", (FileChange("config/demo.txt", "hello"),))
            preview = applier.preview(changes)
            self.assertEqual(preview.items[0].action, "create")
            self.assertEqual(preview.items[0].after_sha256, sha256_text("hello"))
            self.assertFalse((Path(directory) / "config" / "demo.txt").exists())

    def test_apply_requires_explicit_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            applier = ChangeSetApplier(directory)
            changes = ChangeSet("create file", (FileChange("new.txt", "hello"),))
            with self.assertRaises(ChangeSetApprovalRequired):
                applier.apply(changes)
            self.assertFalse((Path(directory) / "new.txt").exists())

    def test_create_update_delete_in_one_change_set(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "old.txt").write_text("before", encoding="utf-8")
            (root / "remove.txt").write_text("remove", encoding="utf-8")
            changes = ChangeSet("update and remove", (
                FileChange("new.txt", "created"),
                FileChange("old.txt", "updated", sha256_text("before")),
                FileChange("remove.txt", None, sha256_text("remove")),
            ))
            result = ChangeSetApplier(root).apply(changes, approved=True)
            self.assertEqual(result.applied_paths, ("new.txt", "old.txt", "remove.txt"))
            self.assertEqual((root / "new.txt").read_text(), "created")
            self.assertEqual((root / "old.txt").read_text(), "updated")
            self.assertFalse((root / "remove.txt").exists())

    def test_stale_digest_rejects_entire_set_before_any_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "first.txt").write_text("original", encoding="utf-8")
            (root / "second.txt").write_text("changed", encoding="utf-8")
            changes = ChangeSet("stale update", (
                FileChange("first.txt", "new", sha256_text("original")),
                FileChange("second.txt", "new", sha256_text("stale")),
            ))
            with self.assertRaises(ChangeSetConflict):
                ChangeSetApplier(root).apply(changes, approved=True)
            self.assertEqual((root / "first.txt").read_text(), "original")

    def test_create_cannot_overwrite_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "exists.txt").write_text("keep", encoding="utf-8")
            changes = ChangeSet("overwrite", (FileChange("exists.txt", "replace"),))
            with self.assertRaises(ChangeSetConflict):
                ChangeSetApplier(root).preview(changes)
            self.assertEqual((root / "exists.txt").read_text(), "keep")

    def test_delete_requires_expected_digest(self):
        with self.assertRaises(ValueError):
            ChangeSet("invalid delete", (FileChange("gone.txt", None),))

    def test_rejects_traversal_and_protected_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            applier = ChangeSetApplier(directory)
            for path in ("../outside.txt", ".git/config", ".yntkts/STATE.md", "a\\b.txt"):
                with self.subTest(path=path):
                    changes = ChangeSet("unsafe", (FileChange(path, "x"),))
                    with self.assertRaises(ChangeSetConflict):
                        applier.preview(changes)

    def test_rolls_back_when_required_verification_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "app.txt").write_text("before", encoding="utf-8")
            changes = ChangeSet("update app", (
                FileChange("app.txt", "after", sha256_text("before")),
            ))
            check = VerificationCheck("unit", "Unit tests", ("python", "-m", "unittest"))
            result = ChangeSetApplier(root).apply_and_verify(
                changes, [check], StaticVerificationRunner(passed=False), approved=True,
            )
            self.assertTrue(result.rollback_attempted)
            self.assertTrue(result.rolled_back)
            self.assertFalse(result.verified)
            self.assertEqual((root / "app.txt").read_text(), "before")

    def test_successful_verification_keeps_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            changes = ChangeSet("create app", (FileChange("app.txt", "new"),))
            check = VerificationCheck("unit", "Unit tests", ("python", "-m", "unittest"))
            result = ChangeSetApplier(root).apply_and_verify(
                changes, [check], StaticVerificationRunner(), approved=True,
            )
            self.assertTrue(result.verified)
            self.assertFalse(result.rolled_back)
            self.assertEqual((root / "app.txt").read_text(), "new")


    def test_required_skipped_verification_rolls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            change = ChangeSet("create app", (FileChange("app.txt", "new"),))
            check = VerificationCheck("deep", "Deep tests", ("python", "-m", "unittest"), required=True)

            class SkippingRunner:
                def run(self, checks):
                    return VerificationReport(
                        Mode.SPEED,
                        (VerificationResult("deep", "Deep tests", True, None, skipped=True),),
                    )

            result = ChangeSetApplier(root).apply_and_verify(
                change, [check], SkippingRunner(), approved=True,
            )
            self.assertTrue(result.rollback_attempted)
            self.assertTrue(result.rolled_back)
            self.assertFalse(result.verified)
            self.assertFalse((root / "app.txt").exists())

    def test_rollback_does_not_overwrite_external_edit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "app.txt").write_text("before", encoding="utf-8")
            changes = ChangeSet("update app", (
                FileChange("app.txt", "after", sha256_text("before")),
            ))

            class ConcurrentEditor:
                def run(self, checks):
                    (root / "app.txt").write_text("external", encoding="utf-8")
                    return VerificationReport(
                        Mode.BALANCED,
                        (VerificationResult("unit", "Unit tests", True, False),),
                    )

            result = ChangeSetApplier(root).apply_and_verify(
                changes,
                [VerificationCheck("unit", "Unit tests", ("python", "-m", "unittest"))],
                ConcurrentEditor(),
                approved=True,
            )
            self.assertFalse(result.rolled_back)
            self.assertIsNotNone(result.rollback_error)
            self.assertEqual((root / "app.txt").read_text(), "external")


if __name__ == "__main__":
    unittest.main()
