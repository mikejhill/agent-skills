# typescript-development

TypeScript standards for snippets, scripts, libraries, Node.js services, CLIs, and browser apps. It matches `python-development` in depth: one predefined toolset, a concrete `src/` layout divided by feature, with layers inside each feature, strict lint and type rules enforced by configuration, and one reproducible check task.

## Use

Loads automatically when the agent writes, refactors, or reviews TypeScript, or sets up a TypeScript or Node.js project. Examples:

- "Create a small Node CLI that converts CSV to JSON."
- "Review the typing in src/api."

In existing repositories the agent keeps the current package manager, linter, and module format unless you ask for a migration.

## Requirements

- Node.js (current LTS) and pnpm. Every other tool is a local devDependency: TypeScript, ESLint with typescript-eslint and plugins, Prettier, Vitest, dependency-cruiser, StrykerJS, tsx.

## Results

New projects get `src/` and mirrored `tests/`, a lockfile, `.node-version`, strict `tsconfig`, typed lint with documentation rules, architecture rules, a 90% coverage floor, and `pnpm check` covering format, lint, types, boundaries, tests, and build.
