# software-architecture

Language-agnostic rules for structuring code: layers, the inward dependency rule, ports and adapters, module boundaries, naming, configuration, errors, and side effects that survive crashes and replays.

## Use

Loads automatically when the agent designs or reviews the structure of a project in any language. Examples:

- "Lay out the packages for this new tool."
- "This module imports the database everywhere. Restructure it."

Language standards still supply idioms, frameworks, and tooling.

## Results

A module layout with a pure core, ports, one adapter per technology, delivery interfaces, and one composition root, documented as a layer table with key decisions, and enforced by an import-boundary check.
