import tempfile
import unittest
from pathlib import Path

from yntkts.impact import analyze_impact


class MultiLanguageImpactTests(unittest.TestCase):
    def analyze(self, files, changed, extra=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, source in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding="utf-8")
            return analyze_impact(root, [changed], analyzers=extra or ())

    def test_javascript_relative_imports_and_transitive_dependents(self):
        report = self.analyze({
            "src/core.ts": "export const answer = 42\n",
            "src/service.ts": "import { answer } from './core';\n",
            "src/main.ts": "import { run } from './service';\n",
            "src/main.test.ts": "import './core';\n",
        }, "src/core.ts")
        self.assertIn("src/service.ts", report.impacted_files)
        self.assertIn("src/main.ts", report.impacted_files)
        self.assertIn("src/main.test.ts", report.recommended_tests)
        self.assertIn("TypeScript", report.languages_analyzed)

    def test_go_module_imports_map_to_package_files(self):
        report = self.analyze({
            "go.mod": "module example.com/demo\ngo 1.22\n",
            "internal/core/core.go": "package core\n",
            "internal/api/api.go": 'package api\nimport "example.com/demo/internal/core"\n',
        }, "internal/core/core.go")
        self.assertIn("internal/api/api.go", report.impacted_files)
        self.assertIn("Go", report.languages_analyzed)

    def test_rust_module_declaration(self):
        report = self.analyze({
            "src/lib.rs": "mod engine;\n",
            "src/engine.rs": "pub fn run() {}\n",
        }, "src/engine.rs")
        self.assertIn("src/lib.rs", report.impacted_files)
        self.assertIn("Rust", report.languages_analyzed)

    def test_rust_use_paths_resolve_nested_crate_modules(self):
        report = self.analyze({
            "src/lib.rs": "pub mod engine;\n",
            "src/engine/helper.rs": "pub struct Helper;\n",
            "src/app.rs": "use crate::engine::helper::Helper;\n",
        }, "src/engine/helper.rs")
        self.assertIn("src/app.rs", report.impacted_files)

    def test_depth_limit_is_reported_as_incomplete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src" / "deep").mkdir(parents=True)
            (root / "src" / "core.py").write_text("VALUE = 1\n", encoding="utf-8")
            (root / "src" / "deep" / "service.py").write_text(
                "from core import VALUE\n", encoding="utf-8"
            )
            report = analyze_impact(root, ["src/core.py"], max_depth=0)
            self.assertTrue(report.truncated)

    def test_jvm_imports_use_package_and_class_files(self):
        report = self.analyze({
            "src/main/java/demo/Core.java": "package demo;\npublic class Core {}",
            "src/main/java/demo/Service.java": "package demo;\nimport demo.Core;\nclass Service {}",
        }, "src/main/java/demo/Core.java")
        self.assertIn("src/main/java/demo/Service.java", report.impacted_files)
        self.assertIn("Java", report.languages_analyzed)

    def test_c_and_cpp_quoted_includes(self):
        report = self.analyze({
            "include/core.h": "#pragma once\n",
            "src/main.c": '#include "../include/core.h"\nint main(void) { return 0; }',
        }, "include/core.h")
        self.assertIn("src/main.c", report.impacted_files)

    def test_kotlin_package_imports(self):
        report = self.analyze({
            "src/main/kotlin/demo/Core.kt": "package demo\nclass Core",
            "src/main/kotlin/demo/Service.kt": "package demo\nimport demo.Core\nclass Service",
        }, "src/main/kotlin/demo/Core.kt")
        self.assertIn("src/main/kotlin/demo/Service.kt", report.impacted_files)
        self.assertIn("Kotlin", report.languages_analyzed)

    def test_csharp_namespace_usings(self):
        report = self.analyze({
            "src/Core.cs": "namespace Demo.Core; public class Core {}",
            "src/App.cs": "using Demo.Core; namespace Demo.App; public class App {}",
        }, "src/Core.cs")
        self.assertIn("src/App.cs", report.impacted_files)
        self.assertIn("C#", report.languages_analyzed)

    def test_ruby_require_relative(self):
        report = self.analyze({
            "lib/core.rb": "class Core; end",
            "lib/service.rb": "require_relative 'core'\nclass Service; end",
        }, "lib/core.rb")
        self.assertIn("lib/service.rb", report.impacted_files)
        self.assertIn("Ruby", report.languages_analyzed)

    def test_php_relative_include(self):
        report = self.analyze({
            "src/core.php": "<?php class Core {}",
            "src/service.php": "<?php require_once './core.php';",
        }, "src/core.php")
        self.assertIn("src/service.php", report.impacted_files)
        self.assertIn("PHP", report.languages_analyzed)

    def test_dart_relative_imports(self):
        report = self.analyze({
            "lib/core.dart": "class Core {}",
            "lib/service.dart": "import 'core.dart';\nclass Service {}",
        }, "lib/core.dart")
        self.assertIn("lib/service.dart", report.impacted_files)
        self.assertIn("Dart", report.languages_analyzed)

    def test_elixir_conventional_module_paths(self):
        report = self.analyze({
            "lib/demo/core.ex": "defmodule Demo.Core do end",
            "lib/demo/service.ex": "alias Demo.Core\n",
        }, "lib/demo/core.ex")
        self.assertIn("lib/demo/service.ex", report.impacted_files)
        self.assertIn("Elixir", report.languages_analyzed)

    def test_lua_require_module_names(self):
        report = self.analyze({
            "src/core.lua": "return {}",
            "src/main.lua": "local core = require('core')",
        }, "src/core.lua")
        self.assertIn("src/main.lua", report.impacted_files)
        self.assertIn("Lua", report.languages_analyzed)

    def test_swift_import_matches_local_module_name(self):
        report = self.analyze({
            "Sources/Core/Core.swift": "public struct Core {}",
            "Sources/App/App.swift": "import Core\npublic struct App {}",
        }, "Sources/Core/Core.swift")
        self.assertIn("Sources/App/App.swift", report.impacted_files)
        self.assertIn("Swift", report.languages_analyzed)

    def test_unsupported_language_is_reported_not_guessed(self):
        report = self.analyze({"src/Main.scala": "object Main {}"}, "src/Main.scala")
        self.assertEqual(report.unsupported_files, ("src/Main.scala",))
        self.assertEqual(report.languages_analyzed, ())

    def test_custom_analyzer_extension_point(self):
        class IniAnalyzer:
            name = "ini-test"
            extensions = frozenset({".ini"})

            def dependencies(self, path, source, index):
                if "imports=shared.ini" in source and "shared.ini" in index.file_set:
                    return {"shared.ini"}
                return set()

        report = self.analyze({
            "shared.ini": "[core]\n",
            "app.ini": "imports=shared.ini\n",
        }, "shared.ini", extra=(IniAnalyzer(),))
        self.assertIn("app.ini", report.impacted_files)
        self.assertEqual(report.unsupported_files, ())


if __name__ == "__main__":
    unittest.main()
