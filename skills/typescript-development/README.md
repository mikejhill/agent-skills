# typescript-development

TypeScript standards for snippets, scripts, libraries, CLIs, services, and browser apps. It covers class-first design, one fixed toolset, a `src/` layout divided by feature, strict lint and type rules enforced by configuration, and one reproducible check command.

## Use

Loads automatically when the agent writes, refactors, or reviews TypeScript, or sets up a TypeScript or Node.js project. Examples:

- "Create a small Node CLI that converts CSV to JSON."
- "Start an HTTP service for storing notes."
- "Review the typing in src/api."

In existing repositories the agent keeps the current package manager, linter, module format, and code structure unless you ask for a migration.

## Requirements

- Python 3.10 or later for the project script (Windows, macOS, or Linux). Without it, the agent writes the files itself.
- Node.js (current LTS), pnpm, and access to the npm registry. Every other tool is a local devDependency.
- Browser apps only: end-to-end tests need a Playwright browser, which the agent downloads to your user cache.

## Results

- Behavior lives in classes. ESLint rejects top-level functions, module state, and work at import time.
- New projects get `src/` and mirrored `tests/`, a lockfile, strict `tsconfig`, typed lint for source, tests, scripts, and configuration, architecture rules, unused-code checks, and a 90% coverage floor.
- `pnpm check` runs every gate, and `pnpm verify` adds end-to-end and package tests. A tool is named for each further suite: integration, performance, UX, and mutation.
- New projects start from a complete CLI, library, service, or browser project. The script never overwrites a file; it only adds missing entries to an existing `package.json`.
