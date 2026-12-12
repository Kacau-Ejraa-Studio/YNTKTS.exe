import sys
import tempfile
import unittest
from pathlib import Path

from yntkts.adapters import (
    CommandApprovalRequired,
    LocalCommandAdapter,
    WorkspaceFiles,
    WorkspaceViolation,
)


class WorkspaceFilesTests(unittest.TestCase):
    def test_read_write_and_list(self):
        with tempfile.TemporaryDirectory() as directory:
            files = WorkspaceFiles(directory)
            files.write_text("nested/demo.txt", "hello")
            files.write_text(".git/internal.txt", "ignored")
            files.write_text("node_modules/pkg/index.js", "ignored")
            self.assertEqual(files.read_text("nested/demo.txt"), "hello")
            self.assertEqual(files.list_files(), ("nested/demo.txt",))

    def test_rejects_paths_outside_root(self):
        with tempfile.TemporaryDirectory() as directory:
            files = WorkspaceFiles(directory)
            with self.assertRaises(WorkspaceViolation):
                files.write_text("../outside.txt", "nope")
            with self.assertRaises(WorkspaceViolation):
                files.read_text(Path(directory).parent / "outside.txt")


class LocalCommandAdapterTests(unittest.TestCase):
    def test_runs_argv_without_a_shell(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = LocalCommandAdapter(directory)
            result = runner.run([sys.executable, "-c", "print('hello')"])
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout.strip(), "hello")
            self.assertFalse(result.timed_out)

    def test_high_risk_command_requires_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = LocalCommandAdapter(directory)
            with self.assertRaises(CommandApprovalRequired):
                runner.run(["git", "push"])

    def test_secret_output_is_redacted(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = LocalCommandAdapter(directory)
            result = runner.run([
                sys.executable, "-c", "print('api_key=example-secret')"
            ])
            self.assertIn("[REDACTED]", result.stdout)
            self.assertNotIn("example-secret", result.stdout)

    def test_shell_strings_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = LocalCommandAdapter(directory)
            with self.assertRaises(TypeError):
                runner.run("echo hello")

    def test_timeout_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = LocalCommandAdapter(directory)
            result = runner.run(
                [sys.executable, "-c", "import time; time.sleep(1)"],
                timeout=0.05,
            )
            self.assertTrue(result.timed_out)
            self.assertIsNone(result.returncode)


if __name__ == "__main__":
    unittest.main()
