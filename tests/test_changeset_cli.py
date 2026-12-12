import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from yntkts.cli import main


class ChangeSetCliTests(unittest.TestCase):
    def write_spec(self, root, *, verification=None):
        path = root / "changes.json"
        payload = {
            "summary": "add config",
            "changes": [{"path": "config/app.toml", "content": "enabled = true\n"}],
        }
        if verification is not None:
            payload["verification"] = verification
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_preview_does_not_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.write_spec(root)
            output = StringIO()
            with patch("pathlib.Path.cwd", return_value=root), redirect_stdout(output):
                result = main(["changeset", "preview", str(spec)])
            self.assertEqual(result, 0)
            self.assertIn("No files were changed", output.getvalue())
            self.assertFalse((root / "config" / "app.toml").exists())
            self.assertFalse((root / ".yntkts").exists())

    def test_apply_requires_approval_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.write_spec(root)
            error = StringIO()
            with patch("pathlib.Path.cwd", return_value=root), redirect_stderr(error):
                result = main(["changeset", "apply", str(spec)])
            self.assertEqual(result, 2)
            self.assertFalse((root / "config" / "app.toml").exists())

    def test_apply_with_approval_writes_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.write_spec(root)
            with patch("pathlib.Path.cwd", return_value=root), redirect_stdout(StringIO()):
                result = main(["changeset", "apply", str(spec), "--approve"])
            self.assertEqual(result, 0)
            self.assertEqual((root / "config" / "app.toml").read_text(), "enabled = true\n")

    def test_verification_requires_separate_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checks = [{"id": "unit", "label": "Unit tests", "args": [sys.executable, "-c", "print('ok')"]}]
            spec = self.write_spec(root, verification=checks)
            error = StringIO()
            with patch("pathlib.Path.cwd", return_value=root), redirect_stderr(error):
                result = main(["changeset", "apply", str(spec), "--approve"])
            self.assertEqual(result, 2)
            self.assertFalse((root / "config" / "app.toml").exists())

    def test_failed_verification_rolls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checks = [{"id": "unit", "label": "Unit tests", "args": [sys.executable, "-c", "raise SystemExit(1)"]}]
            spec = self.write_spec(root, verification=checks)
            output = StringIO()
            with patch("pathlib.Path.cwd", return_value=root), redirect_stdout(output):
                result = main([
                    "changeset", "apply", str(spec),
                    "--approve", "--approve-verification",
                ])
            self.assertEqual(result, 1)
            self.assertFalse((root / "config" / "app.toml").exists())
            self.assertIn("rollback", output.getvalue().lower())

    def test_successful_verification_keeps_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checks = [{"id": "unit", "label": "Unit tests", "args": [sys.executable, "-c", "print('ok')"]}]
            spec = self.write_spec(root, verification=checks)
            with patch("pathlib.Path.cwd", return_value=root), redirect_stdout(StringIO()):
                result = main([
                    "changeset", "apply", str(spec),
                    "--approve", "--approve-verification",
                ])
            self.assertEqual(result, 0)
            self.assertTrue((root / "config" / "app.toml").exists())


if __name__ == "__main__":
    unittest.main()
