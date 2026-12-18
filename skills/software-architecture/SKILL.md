---
name: software-architecture
description: >-
  Language-agnostic code structure: layers, the inward dependency rule, ports
  and adapters, module boundaries, SOLID checks, naming, configuration, errors,
  and replay-safe side effects. Use when designing, laying out, or reviewing
  the structure of a project or module in any language.
---

# Software Architecture

Dependencies point inward. The core knows nothing about frameworks, I/O, delivery, or the clock; everything outside it depends on it, never the reverse.

## Layers

| Layer | Holds | May depend on |
| --- | --- | --- |
| Domain | Entities, value objects, domain services, pure state machines, domain errors | Nothing but the language and its standard library |
| Application | Use cases, and the ports (interfaces) they need: repositories, gateways, clock, process runner | Domain |
| Adapters | One technology each, implementing a port: file system, OS API, HTTP client, database | Application, domain, and that technology |
| Interfaces | Delivery: CLI, GUI, HTTP handlers, plugin entry points. Parse input, call a use case, render output | Application, domain |
| Composition root | The only place that constructs concrete classes and wires them | Everything |

- Size the structure to the project. A small tool may be one core module, one adapter module, and one entry point. Never create empty layers or placeholder folders.
- Adapters never import each other or an interface. Interfaces never import adapters; the composition root passes them in.
- The domain and application layers never read the clock, environment, file system, or randomness directly. Inject them through ports.

## Package Layout

Code is grouped either by **technical role** (`controllers/`, `services/`, `repositories/`) or by **feature**, a vertical slice of the product (`billing/`, `search/`). Use both, at different levels:

| Stage | When | Shape |
| --- | --- | --- |
| Flat | A few modules | One module per responsibility, named for it (`stats_service`, `file_text_source`), in one package |
| Layered | Several adapters or about ten modules | One folder per layer: `core/` (domain and application), `adapters/`, delivery (`cli/`, `ui/`, `api/`), and the composition root beside them |
| Feature | Several unrelated areas | Top-level folders by feature, each keeping its own layer split inside; shared domain code in a `shared/` feature only when two features truly need it |
| Units | Build time, reuse, or enforcement needs it | Each feature or layer becomes a separate package, module, or crate with declared dependencies |

- Move to the next stage when the current one stops fitting, not in advance. Never create empty layers or placeholder folders.
- Role names map onto the layers: a controller or handler is delivery, a service is an application use case, a repository or gateway is a port in the core with its implementation in an adapter, a model or entity is domain.
- Features import each other only through a feature's public surface (an index module or package API), never its internals, and never in a cycle.
- Some ecosystems use "feature" for a UI module (Android `-feature-*`). Say which meaning a project uses.

## Design Checks

- **Single responsibility:** one reason to change per module and class. Split a unit that mixes I/O with decisions.
- **Open/closed:** add a variant by adding an adapter or strategy, not by editing a switch in the core.
- **Liskov:** every port implementation, fakes included, honours the same contract and errors.
- **Interface segregation:** ports are narrow and named for the core's need (`HoldFinder`), not the technology (`Win32Api`).
- **Dependency inversion:** the core owns its ports; adapters implement them.
- Prefer composition to inheritance. Keep public surfaces small; everything else is private to its module.
- Value objects validate on construction, so holding one means it is valid. State changes go through methods that check the transition.

## Naming

- Modules and packages are domain nouns (`matching`, `devices`, `actions`), never `utils`, `helpers`, `common`, `misc`, or `manager`.
- Adapters are named for the technology and the port: `SqliteTaskRepository`, `SmsTextMessageSender`.
- Use cases are verb phrases (`ScanTargets`, `EndProcess`). Errors name the failure (`TargetNotFound`).
- One term per concept across code, docs, and UI.

## Boundaries

- **Configuration:** load once at the edge into a typed, validated, immutable object; pass it in. No global settings lookups in the core.
- **Errors:** the core raises domain errors. Adapters translate technology errors into them. Interfaces translate them into exit codes, messages, or responses, once.
- **Side effects:** store intent before acting, make inputs idempotent, keep waits and retries as data rather than scheduler state, and re-read state inside a transaction before deciding.
- **External data is hostile:** validate and normalize at the adapter. The operation's contract decides bad records: fail when completeness is required (migrations, restores, exports); skip and report them when partial results are allowed.
- **Long or blocking work:** never on a UI or request thread; give every blocking call a timeout or watchdog.

## Testing Seams

- Provide an in-memory fake for every port, shared by all test suites. Prefer fakes to mocking frameworks.
- Test the core through use cases with fakes; test each adapter against the real technology; test interfaces end to end through the composition root.

## Enforcement

Check the dependency rule in CI with the ecosystem's boundary tool, such as import-linter (Python), dependency-cruiser (TypeScript), ArchUnit or Gradle modules (Java and Kotlin), or crates in a Cargo workspace (Rust). Where no tool exists, add a test that scans imports. The check covers layers, feature-to-feature imports, and cycles, and runs in the project's single check command.

## Documentation

Record the layer or package table (package, responsibility) and the key decisions with rejected alternatives in the project's architecture document. Update both in the same change that alters structure.

## References

- [language-mapping.md](references/language-mapping.md): read when mapping these layers or layout stages onto a specific language's packages, modules, or build units.
