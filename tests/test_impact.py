import tempfile
import unittest
from pathlib import Path

from yntkts.impact import analyze_impact


class ImpactTests(unittest.TestCase):
    def test_finds_transitive_python_dependents_and_tests(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src" / "app").mkdir(parents=True)
            (root / "tests").mkdir()
            (root / "src" / "app" / "__init__.py").write_text("", encoding="utf-8")
            (root / "src" / "app" / "core.py").write_text("VALUE = 1\n", encoding="utf-8")
            (root / "src" / "app" / "service.py").write_text(
                "from app.core import VALUE\n", encoding="utf-8"
            )
            (root / "src" / "app" / "api.py").write_text(
                "from app.service import VALUE\n", encoding="utf-8"
            )
            (root / "tests" / "test_core.py").write_text(
                "from app.core import VALUE\n", encoding="utf-8"
            )
            (root / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")

            report = analyze_impact(root, ["src/app/core.py"])

            self.assertEqual(
                set(report.impacted_files),
                {"src/app/core.py", "src/app/service.py", "src/app/api.py", "tests/test_core.py"},
            )
            self.assertIn("tests/test_core.py", report.recommended_tests)
            self.assertFalse(report.truncated)
            self.assertEqual(report.unresolved_files, ())

    def test_resolves_relative_package_imports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "src" / "pkg"
            package.mkdir(parents=True)
            (package / "__init__.py").write_text("", encoding="utf-8")
            (package / "util.py").write_text("VALUE = 1\\n", encoding="utf-8")
            (package / "service.py").write_text(
                "from .util import VALUE\\n", encoding="utf-8"
            )
            report = analyze_impact(root, ["src/pkg/util.py"])
            self.assertIn("src/pkg/service.py", report.impacted_files)

    def test_reports_changed_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
            report = analyze_impact(root, ["pyproject.toml"])
            self.assertEqual(report.related_manifests, ("pyproject.toml",))

    def test_outside_path_is_reported_not_scanned(self):
        with tempfile.TemporaryDirectory() as directory:
            report = analyze_impact(directory, ["../secret.py", "/etc/passwd"])
            self.assertEqual(len(report.unresolved_files), 2)
            self.assertEqual(report.impacted_files, ())

    def test_unknown_in_repo_path_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            report = analyze_impact(directory, ["missing.py"])
            self.assertEqual(report.unresolved_files, ("missing.py",))

    def test_scan_limit_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("a.py", "b.py", "c.py"):
                (root / name).write_text("", encoding="utf-8")
            report = analyze_impact(root, ["a.py"], max_files=1)
            self.assertTrue(report.truncated)

    def test_invalid_limits_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                analyze_impact(directory, [], max_files=0)
            with self.assertRaises(ValueError):
                analyze_impact(directory, [], max_depth=-1)


if __name__ == "__main__":
    unittest.main()
