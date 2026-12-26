# Intent

Give every language the same structural rules (layers, dependency direction, module boundaries, naming, and side-effect design), so projects look alike across languages and language standards only add idioms.

## Goals

1. One language-agnostic architecture that applies to any project, in any language.
2. Business rules are testable without frameworks, I/O, or the clock.
3. Structure stays proportional: a small tool stays flat, and layers appear only when they have a purpose.
4. Boundaries are enforced by tools, not only by convention.

## Requirements

- "Per-language patterns, such as Python, TypeScript, Java, Rust, etc.: Module and package structuring (layers, SOLID, clean/onion architecture), common frameworks, SAST patterns, naming patterns, etc."
- "In particular, it would be extremely valuable if a generic version of these concepts could be abstracted and applied across **all** languages."
- Language standards own syntax, frameworks, lint, and test tools. This skill owns structure only, and defers to language standards on idioms.
- Concise. Lead with the dependency rule.

## Log

- 2026-11-28: Created. Distilled from the owner's language standards (ports and adapters, domain core, composition root, in-memory fakes per port, side effects that survive replay) and recent projects (layer table in the philosophy document).
- 2026-12-18: [operator] "Conceptually, packages are often laid out either by feature or by technical role (e.g., controller, service, repository, etc.). This same principle applies to several languages. Can this be applied centrally, perhaps in the architecture skill?" Added Package Layout: role vs feature, the flat/layered/feature/units stages, role-name-to-layer mapping, feature public surfaces; language-mapping gained a feature-unit column. Language skills now keep only their concrete trees and boundary-tool config.
- 2026-12-18: [operator] "I strongly prefer dividing modules by feature, rather than by technical role. The technical role aspect was simply mentioned as an example of how different division methodologies may be applied. We should strongly prefer separation by feature in our case, rather than by role." Package Layout now divides by feature from the second capability onward and never by role at the top level; layers live inside features; stages are flat, features, layers inside features, units; role names describe layers inside a feature only.
- 2026-12-21: [operator] "Essentially, all skills within the repository should be reviewed and refined." The outer layer was called both "Interfaces" and "delivery", while "interface" also meant a port; it is now "Delivery" everywhere. A feature's surface says what the composition root builds it from. Added how to treat an existing project: small changes follow its structure, and restructuring is proposed separately and moves one feature at a time. The architecture document now names the tool that checks the import rules: Codex left it out of 3 of 3 eval runs.
