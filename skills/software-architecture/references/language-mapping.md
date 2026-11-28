# Language Mapping

How the layers map onto common languages. Language standards override this table where they differ.

| Language | Unit of a layer | Ports | Composition root | Boundary check |
| --- | --- | --- | --- | --- |
| Python | Subpackage under `src/<package>/` (`core/`, `adapters/`, `cli/`, `gui/`) | `typing.Protocol` | `__main__.py` or an `app.py` factory | import-linter contracts |
| TypeScript | Folder with an `index.ts` public surface, or a workspace package | `interface` | `main.ts` / bootstrap module | dependency-cruiser, eslint-plugin-boundaries |
| Java / Kotlin | Gradle or Maven module (`-core-domain`, `-core-application`, `-data-*`, `-feature-*`, `-app`) | `interface` | `-app` module (`AppContainer`) | Module dependencies, ArchUnit |
| Rust | Crate in a Cargo workspace (`<name>-core`, `<name>-cli`) or module tree | `trait` | Binary crate `main.rs` | Crate dependency graph, `cargo-deny` bans |
| Go | Package under `internal/` (`internal/core`, `internal/adapters/...`), entry in `cmd/<name>` | `interface` declared by the consumer | `cmd/<name>/main.go` | `go-arch-lint`, depguard |
| C# | Project per layer in one solution | `interface` | Host / `Program.cs` | Project references, NetArchTest |
| AutoHotkey / scripting | Folder per layer, one class per file, explicit includes | Duck-typed class with documented methods | Entry script | Test that scans includes |

- Map a small project onto modules inside one package before splitting into build units. Split when build time, reuse, or enforcement needs it.
- Keep platform-specific adapters (Windows, macOS, Linux) in their own modules, so the portable core and its tests run on every OS.
