# Language Mapping

How features and the layers inside them map onto common languages. Language standards override this table where they differ.

| Language | Feature unit | Layer unit inside a feature | Ports | Composition root | Boundary check |
| --- | --- | --- | --- | --- | --- |
| Python | Subpackage `src/<package>/<feature>/` with its `__init__.py` as the public surface, or a uv workspace member | `<feature>/core/`, `<feature>/adapters/` | `typing.Protocol` | `__main__.py` or an `app.py` factory | import-linter contracts |
| TypeScript | Folder `src/<feature>/` with an `index.ts` public surface, or a pnpm workspace package | `<feature>/core/`, `<feature>/adapters/` | `interface` | `main.ts` / bootstrap module | dependency-cruiser, eslint-plugin-boundaries |
| Java / Kotlin | Package `<app>.<feature>` whose public types are the surface, then a Gradle module `<root>-<feature>` as it grows (Android `-feature-*` modules are UI only) | Subpackages `<feature>.core`, `<feature>.adapters`; modules `<root>-<feature>-core`, `<root>-<feature>-<technology>` | `interface` | `Main` class, or a `<root>-app` module (`AppContainer`) | ArchUnit, Gradle module dependencies |
| Rust | Module per feature, then a crate per feature in a Cargo workspace | Submodules `core`, `adapters`; binary crate for delivery | `trait` | Binary crate `main.rs` | Crate dependency graph, `cargo-deny` bans |
| Go | `internal/<feature>/` package | Subpackages inside the feature; entry in `cmd/<name>` | `interface` declared by the consumer | `cmd/<name>/main.go` | `go-arch-lint`, depguard |
| C# | Folder and namespace per feature, or a project per feature | Folders or projects per layer within the feature | `interface` | Host / `Program.cs` | Project references, NetArchTest |
| AutoHotkey / scripting | Folder per feature, one class per file, explicit includes | Subfolders per layer within the feature | Duck-typed class with documented methods | Entry script | Test that scans includes |

- Map a small project onto modules inside one package before splitting into build units. Split when build time, reuse, or enforcement needs it.
- Keep platform-specific adapters (Windows, macOS, Linux) in their own modules, so the portable core and its tests run on every OS.
