# Language analyzer coverage

YNTKTS impact analysis uses bounded, read-only source inspection. It does not execute the repository, install dependencies, invoke compilers, or claim compiler-grade accuracy.

## Built-in adapters

| Language | Static references inspected | Important limits |
|---|---|---|
| Python | AST imports, including relative imports | Dynamic imports and runtime module loading are not resolved |
| JavaScript / TypeScript | Relative import, export-from, dynamic import(), and require() | Package imports, tsconfig path aliases, bundler aliases, and runtime-generated paths are not resolved |
| Go | Imports within the module declared by go.mod | External modules are ignored; package-level mapping is file-oriented |
| Rust | Local mod declarations and common crate, self, and super paths | Macro expansion, include!, build scripts, and complex module layouts may be missed |
| Java / Kotlin | Package declarations and explicit imports; wildcard package imports | Reflection, generated sources, nested classes, and build-tool-specific source sets are not resolved |
| C# | Namespace declarations and using directives | Project references, aliases, global using directives, and generated code are not fully modeled |
| C / C++ | Quoted local #include paths | System/angle-bracket includes, compiler include paths, macros, and conditional compilation are excluded |
| Ruby | require_relative | Load paths, gems, autoloading, and dynamic require are not resolved |
| PHP | Literal relative require / include paths | Composer autoloading and computed paths are not resolved |
| Dart | Relative imports/exports/parts and package: paths under lib/ | Conditional imports and generated code are not resolved |
| Elixir | Conventional alias, import, and require module paths under lib/ | Compile-time macros and dynamic module loading are not resolved |
| Lua | Dotted require() module names with same-directory and root-based module resolution | Custom package.path patterns and runtime loaders are not resolved |
| Swift | Import names matched to local Swift file/module names | SwiftPM target graphs, conditional compilation, and module visibility are not compiler-verified |

All built-in adapters are conservative source heuristics. An unresolved relationship is not evidence that no dependency exists. Dynamic behavior, reflection, dependency injection, framework conventions, generated code, macro expansion, and runtime reachability can produce false negatives.

The report includes languages_analyzed, unsupported_files, unresolved_files, and truncated. Review those fields before relying on an impact estimate. If a scan is incomplete, retain broad verification.

## Extending coverage

Hosts can pass objects implementing the ImportAnalyzer protocol to analyze_impact:

- name: a descriptive adapter name.
- extensions: a set of file suffixes including the leading dot, for example .scala.
- dependencies(path, source, index): return repository-relative dependency paths.

The core only accepts returned paths that resolve inside the bounded source index. Adapter errors are isolated to the file being analyzed. Extensions claimed by a custom analyzer are added to the scan, even when the language is unknown to the built-in project inspector.

Adapters should be deterministic, local-only, bounded, and must not execute project code. Prefer a native compiler or build-system graph when exact semantics are required.
