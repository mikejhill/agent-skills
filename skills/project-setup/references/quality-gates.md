# Quality Gates

What every project's static checks must enforce, whatever the language. The language's own standards pick the tools and write their configuration; this page defines the slots they fill.

## Required Slots

| Slot | Requirement |
| --- | --- |
| Formatter | One formatter owns layout; the check mode fails on any difference. No formatting rules in the linter |
| Linter | The tool's strictest maintained rule sets, including type-aware rules where the language has them; warnings fail the run (zero warnings) |
| Type checker | Strictest mode, every optional strictness flag on, run over source, tests, scripts, and typed config files |
| Architecture boundaries | The dependency rule, feature-to-feature imports, and cycles checked by a tool, not by review |
| Documentation presence | Every file has a purpose comment; public classes, functions, and methods have doc comments, enforced by a rule |
| Complexity | Cyclomatic complexity at most 10 and nesting at most 3 levels per function, enforced by a rule |
| Output discipline | No direct console printing in shipped code; output goes through an injected writer or logger |
| Dependency audit | Known-vulnerable dependencies reported in CI |

Each slot is filled by a mature tool with a large, active community and current releases. Prefer one tool per slot; two tools may share a slot only when neither covers the required rules alone.

## Configuration Rules

- Tool configuration lives in the ecosystem's conventional files, one per tool, committed. No legacy or duplicate configuration formats.
- Exact versions for every gate tool, recorded by the package manager and lockfile, and known to work together: check each tool's supported range for the compiler or runtime before upgrading either, and upgrade them together.
- Suppress a finding only for one named rule at one site, with the reason on the same line. Disabling a rule project-wide needs a comment giving the reason in the configuration. Never blanket-disable a file or a tool.
- Never loosen a gate to get a green run; fix the code. A deliberate change to a gate is its own reviewed change.

## Commands

- `check` runs every slot plus the test gates and the build, never modifies files, and is exactly what CI runs.
- `fix` applies the formatter and the linter's safe fixes, and nothing else.
- Each slot also runs on its own, for fast local feedback.
- The same commands work on every supported operating system, without global installs.
