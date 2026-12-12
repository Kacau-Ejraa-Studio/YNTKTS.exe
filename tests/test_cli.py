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
from yntkts.memory import MemoryKind, MemoryStore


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

    def test_impact_json_lists_affected_python_dependents(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src" / "pkg").mkdir(parents=True)
            (root / "src" / "pkg" / "__init__.py").write_text("", encoding="utf-8")
            (root / "src" / "pkg" / "core.py").write_text("VALUE = 1\n", encoding="utf-8")
            (root / "src" / "pkg" / "service.py").write_text(
                "from pkg.core import VALUE\n", encoding="utf-8"
            )
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main([
                    "impact", "src/pkg/core.py", "--root", str(root), "--json"
                ]), 0)
            report = json.loads(output.getvalue())
            self.assertIn("src/pkg/service.py", report["impacted_files"])

    def test_architecture_json_reports_nodes_and_edges(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "core.py").write_text("def run():\n    pass\n", encoding="utf-8")
            (root / "service.py").write_text("import core\n", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["architecture", str(root), "--json"]), 0)
            graph = json.loads(output.getvalue())
            self.assertEqual(len(graph["nodes"]), 2)
            self.assertIn(
                {"source": "service.py", "target": "core.py", "kind": "imports"},
                graph["edges"],
            )

    def test_architecture_json_reports_nodes_and_edges(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "core.py").write_text("def run():\n    pass\n", encoding="utf-8")
            (root / "service.py").write_text("import core\n", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["architecture", str(root), "--json"]), 0)
            graph = json.loads(output.getvalue())
            self.assertEqual(len(graph["nodes"]), 2)
            self.assertIn(
                {"source": "service.py", "target": "core.py", "kind": "imports"},
                graph["edges"],
            )

    def test_route_json_reports_effort_and_budget(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([
                "route", "Update authentication flow",
                "--file", "src/auth/login.py", "--json",
            ]), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result["mode"], "thorough")
        self.assertEqual(result["risk"], "high")
        self.assertGreater(result["budget"]["max_context_items"], 0)

    def test_memory_add_search_and_forget(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = Path.cwd()
            output = io.StringIO()
            try:
                os.chdir(directory)
                Path(".yntkts").mkdir()
                Path(".yntkts/config.toml").write_text(
                    '[yntkts]\nmemory_database = ".yntkts/memory.sqlite3"\n',
                    encoding="utf-8",
                )
                with contextlib.redirect_stdout(output):
                    self.assertEqual(main([
                        "memory", "add", "convention", "formatting", "Use Ruff",
                        "--tag", "python"
                    ]), 0)
                    self.assertEqual(main(["memory", "search", "Ruff"]), 0)
                    self.assertEqual(main([
                        "memory", "forget", "convention", "formatting"
                    ]), 0)
                self.assertIn("Use Ruff", output.getvalue())
                self.assertIn("Forgot memory", output.getvalue())
                self.assertIsNone(
                    MemoryStore(".yntkts/memory.sqlite3").get(
                        MemoryKind.CONVENTION, "formatting"
                    )
                )
            finally:
                os.chdir(previous)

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
