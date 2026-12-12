import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from yntkts.cli import main


class ChangeSetCliTests(unittest.TestCase):
    def write_spec(self, root):
        path = root / "changes.json"
        path.write_text(json.dumps({
            "summary": "add config",
            "changes": [{"path": "config/app.toml", "content": "enabled = true\n"}],
        }), encoding="utf-8")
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


if __name__ == "__main__":
    unittest.main()
