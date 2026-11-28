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
