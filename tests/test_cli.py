import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from yntkts.cli import main
from yntkts.ledger import TaskLedger
from yntkts.models import TaskStatus


class CliTests(unittest.TestCase):
    def test_inspect_json_reports_project_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.py").write_text("print('ok')", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["inspect", str(root), "--json"]), 0)
            profile = json.loads(output.getvalue())
            self.assertEqual(profile["files_scanned"], 1)
            self.assertEqual(profile["languages"], ["Python"])

    def test_init_task_events_and_recover(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = Path.cwd()
            output = io.StringIO()
            try:
                os.chdir(directory)
                with contextlib.redirect_stdout(output):
                    self.assertEqual(main(["init"]), 0)
                    self.assertEqual(main(["task", "add", "demo task"]), 0)
                ledger = TaskLedger(Path(".yntkts/tasks.sqlite3"))
                task = ledger.list()[0]
                ledger.set_status(task.id, TaskStatus.RUNNING)
                with contextlib.redirect_stdout(output):
                    self.assertEqual(main(["task", "events", task.id]), 0)
                    self.assertEqual(main(["task", "recover"]), 0)
                self.assertEqual(ledger.list()[0].status, TaskStatus.PENDING)
                self.assertIn("created", output.getvalue())
                self.assertIn("Recovered 1 task(s)", output.getvalue())
            finally:
                os.chdir(previous)


if __name__ == "__main__":
    unittest.main()
