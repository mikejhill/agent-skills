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

**Existing projects:** a small change follows the structure that is there, even when it breaks the rules below. Propose a restructuring separately, and move one feature at a time with the tests passing after each move, never the whole tree at once.

## Layers

| Layer | Holds | May depend on |
| --- | --- | --- |
| Domain | Entities, value objects, domain services, pure state machines, domain errors | Nothing but the language and its standard library |
| Application | Use cases, and the ports (interfaces) they need: repositories, gateways, clock, process runner | Domain |
| Adapters | One technology each, implementing a port: file system, OS API, HTTP client, database | Application, domain, and that technology |
| Delivery | CLI, GUI, HTTP handlers, plugin entry points. Parse input, call a use case, render output | Application, domain |
| Composition root | The only place that constructs concrete classes and wires them | Everything |

- Size the structure to the project. A small tool may be one core module, one adapter module, and one entry point.
- Adapters never import each other or the delivery layer. Delivery never imports adapters; the composition root passes them in.
- The domain and application layers never read the clock, environment, file system, or randomness directly. Inject them through ports.

## Package Layout

Divide code by **feature**: a vertical slice named for a domain capability (`billing/`, `search/`, `stats/`). Never group the top level by technical role (`controllers/`, `services/`, `repositories/`, `models/`); role is a concern inside a feature, not a way to divide the code base.

| Stage | When | Shape |
| --- | --- | --- |
| Flat | One feature, a few modules | The package is the feature: one module per responsibility, named for it (`stats_service`, `file_text_source`) |
| Features | A second capability appears, or about ten modules | One folder per feature, each holding its own modules for every layer it needs. Beside them only the delivery shell (`cli/`, `api/`, `ui/`) that routes to features, the composition root, and `shared/` |
| Layers inside features | A feature grows several adapters or about ten modules | That feature gets `core/` (domain and application) and `adapters/` subfolders, plus feature-specific delivery when it has its own handlers |
| Units | Build time, reuse, or enforcement needs it | Each feature becomes a separate package, module, or crate with declared dependencies |

- Move to the next stage when the current one stops fitting, not in advance. Never create empty layers or placeholder folders.
- Inside a feature, role names map onto the layers: a controller or handler is delivery, a service is an application use case, a repository or gateway is a port in the feature's core with its implementation in an adapter, a model or entity is domain.
- Each feature has one public surface (an index module or package API): its use cases and values, and either its adapters or one factory, so the composition root can build it. Other features, the delivery shell, and the composition root import only that surface, never a feature's internals, and never in a cycle.
- `shared/` holds only code that two or more features genuinely use (error base classes, value types); it imports no feature. Move code there when a second feature needs it, not before.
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
- **Errors:** the core raises domain errors. Adapters translate technology errors into them. Delivery translates them into exit codes, messages, or responses, once.
- **Side effects:** store intent before acting, make inputs idempotent, keep waits and retries as data rather than scheduler state, and re-read state inside a transaction before deciding.
- **External data is hostile:** validate and normalize at the adapter. The operation's contract decides bad records: fail when completeness is required (migrations, restores, exports); skip and report them when partial results are allowed.
- **Long or blocking work:** never on a UI or request thread; give every blocking call a timeout or watchdog.

## Testing Seams

- Provide an in-memory fake for every port, shared by all test suites. Prefer fakes to mocking frameworks.
- Test the core through use cases with fakes; test each adapter against the real technology; test delivery end to end through the composition root.

## Enforcement

Check the dependency rule in CI with the ecosystem's boundary tool, such as import-linter (Python), dependency-cruiser (TypeScript), ArchUnit or Gradle modules (Java and Kotlin), or crates in a Cargo workspace (Rust). Where no tool exists, add a test that scans imports. The check covers the layers inside each feature, imports between features (public surface only), `shared/` staying a leaf, and cycles, and runs in the project's single check command.

## Documentation

Record the layer or package table (package, responsibility), the import rules with the tool or test that checks them, and the key decisions with rejected alternatives in the project's architecture document. Update them in the same change that alters structure.

## References

- [language-mapping.md](references/language-mapping.md): read when mapping these layers or layout stages onto a specific language's packages, modules, or build units.
