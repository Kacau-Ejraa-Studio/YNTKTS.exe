# Architecture graph

`yntkts architecture [path]` builds a bounded, read-only view of a repository.

## Output

- **Nodes:** source files, detected language, line/byte estimates, and likely top-level symbols.
- **Edges:** source-level imports or module references, directed from importer to dependency.
- **Clusters:** files grouped by detected language.
- **Cycles:** strongly connected components containing at least two files.
- **Hubs:** files with the largest combined incoming/outgoing dependency counts.
- **Orphans:** files with no detected incoming or outgoing relationships.
- **Manifests:** recognized project and package manifests.
- **Truncation:** indicates that scan limits or depth bounds prevented a complete inventory.

## Limits and interpretation

This is a navigation aid, not a compiler, runtime call graph, or proof of architectural boundaries. It inherits the language-specific limitations of the static impact analyzers. Dynamic imports, reflection, generated code, aliases, dependency injection, macros, conditional compilation, and framework conventions can hide relationships.

Python top-level classes and functions are extracted with the AST. Other languages use conservative declaration patterns and may omit valid symbols or include declarations from unusual contexts. Hubs and orphans are relative to the detected graph: an orphan is not necessarily dead code.

The scan does not execute source code, load plugins, install packages, or invoke build tools. Use native language servers, compilers, or build-system dependency reports when exact semantics are required.
