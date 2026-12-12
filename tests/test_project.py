import json
import tempfile
import unittest
from pathlib import Path

from yntkts.project import inspect_project


class ProjectInspectionTests(unittest.TestCase):
    def test_detects_languages_ecosystems_managers_and_frameworks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pyproject.toml").write_text(
                '[project]\ndependencies = ["fastapi>=0.1", "pytest"]\n',
                encoding="utf-8",
            )
            (root / "package.json").write_text(json.dumps({
                "dependencies": {"next": "1", "react": "1"},
                "devDependencies": {"typescript": "1"},
            }), encoding="utf-8")
            (root / "pnpm-lock.yaml").write_text("", encoding="utf-8")
            (root / "app.py").write_text("print('hello')", encoding="utf-8")
            (root / "page.tsx").write_text("export default 1", encoding="utf-8")

            profile = inspect_project(root)

            self.assertEqual(set(profile.languages), {"Python", "TypeScript"})
            self.assertIn("Python", profile.ecosystems)
            self.assertIn("JavaScript / Node.js", profile.ecosystems)
            self.assertIn("pnpm", profile.package_managers)
            self.assertIn("Next.js", profile.frameworks)
            self.assertIn("FastAPI", profile.frameworks)
            self.assertIn("pyproject.toml", profile.manifests)
            self.assertFalse(profile.truncated)

    def test_ignores_generated_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src").mkdir()
            (root / "node_modules" / "pkg").mkdir(parents=True)
            (root / "src" / "main.py").write_text("", encoding="utf-8")
            (root / "node_modules" / "pkg" / "bad.js").write_text("", encoding="utf-8")

            profile = inspect_project(root)

            self.assertEqual(profile.files_scanned, 1)
            self.assertEqual(profile.languages, ("Python",))

    def test_file_limit_marks_scan_as_truncated(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.py").write_text("", encoding="utf-8")
            (root / "b.js").write_text("", encoding="utf-8")

            profile = inspect_project(root, max_files=1)

            self.assertEqual(profile.files_scanned, 1)
            self.assertTrue(profile.truncated)

    def test_requirements_dev_counts_as_python_ecosystem(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "requirements-dev.txt").write_text("fastapi>=0.1\\n", encoding="utf-8")
            profile = inspect_project(root)
            self.assertIn("Python", profile.ecosystems)
            self.assertIn("pip", profile.package_managers)
            self.assertIn("FastAPI", profile.frameworks)

    def test_malformed_manifests_are_ignored_safely(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "package.json").write_text("[not an object]", encoding="utf-8")
            (root / "pyproject.toml").write_text("[project\\ndependencies = 123", encoding="utf-8")
            profile = inspect_project(root)
            self.assertEqual(profile.frameworks, ())

    def test_invalid_limits_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                inspect_project(directory, max_files=0)
            with self.assertRaises(ValueError):
                inspect_project(directory, max_depth=-1)

    def test_missing_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(NotADirectoryError):
                inspect_project(Path(directory) / "missing")


if __name__ == "__main__":
    unittest.main()
