import tempfile
import unittest
from pathlib import Path

from yntkts.architecture import build_architecture_graph


class ArchitectureTests(unittest.TestCase):
    def test_builds_python_edges_symbols_clusters_and_hubs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
            (root / "pkg" / "core.py").write_text(
                "class Engine:\n    pass\n\ndef run():\n    pass\n",
                encoding="utf-8",
            )
            (root / "pkg" / "service.py").write_text(
                "from pkg.core import Engine\n",
                encoding="utf-8",
            )
            graph = build_architecture_graph(root)
            self.assertIn(("pkg/service.py", "pkg/core.py"), {
                (edge.source, edge.target) for edge in graph.edges
            })
            core = next(node for node in graph.nodes if node.path == "pkg/core.py")
            self.assertEqual(core.symbols, ("Engine", "run"))
            self.assertIn("Python", graph.clusters)
            self.assertIn("pkg/core.py", graph.hubs)

    def test_reports_dependency_cycles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.py").write_text("import b\n", encoding="utf-8")
            (root / "b.py").write_text("import a\n", encoding="utf-8")
            graph = build_architecture_graph(root)
            self.assertEqual(graph.cycles, (("a.py", "b.py"),))

    def test_reports_orphans_and_bounded_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.py").write_text("print('ok')\n", encoding="utf-8")
            (root / "isolated.py").write_text("VALUE = 1\n", encoding="utf-8")
            graph = build_architecture_graph(root, max_files=1)
            self.assertTrue(graph.truncated)
            self.assertTrue(graph.nodes)
            self.assertTrue(graph.orphans)

    def test_cycle_detection_handles_deep_graph_without_recursion(self):
        from yntkts.architecture import _strong_components

        graph = {f"node-{i}": {f"node-{i + 1}"} for i in range(2500)}
        graph["node-2500"] = {"node-2499"}
        components = _strong_components(graph)
        self.assertEqual(len(components), 1)
        self.assertEqual(len(components[0]), 2501)

    def test_cycle_detection_handles_deep_graph_without_recursion(self):
        from yntkts.architecture import _strong_components

        graph = {f"node-{i}": {f"node-{i + 1}"} for i in range(2500)}
        graph["node-2500"] = {"node-2499"}
        components = _strong_components(graph)
        self.assertEqual(len(components), 1)
        self.assertEqual(len(components[0]), 2501)

    def test_invalid_limits_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                build_architecture_graph(directory, max_files=0)
            with self.assertRaises(ValueError):
                build_architecture_graph(directory, max_depth=-1)


if __name__ == "__main__":
    unittest.main()
