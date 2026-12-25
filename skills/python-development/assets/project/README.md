# package-name

Short description of the project.

## Installation

Install as a global tool with [uv](https://docs.astral.sh/uv/):

```bash
uv tool install .
```

## Development

```bash
uv sync              # Create .venv and install all dependencies
uv run package-name --help  # Run the CLI
uv run poe           # List available tasks
uv run poe fix       # Format and auto-fix lint
uv run poe check     # Format check, lint, strict type check, tests with coverage
```
