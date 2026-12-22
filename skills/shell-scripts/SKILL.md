---
name: shell-scripts
description: >-
  Standards for Bash and PowerShell scripts and one-liners: structure, strict
  error handling, argument parsing, validation, and output streams. Use when
  writing, refactoring, or reviewing a .sh/.bash or .ps1 script or a terminal
  one-off. Not for Python or other code that runs commands.
---

# Shell scripts

Write shell code in one of two modes, in the language the target system runs.

## Pick the mode

| Mode | Use when | Output |
| --- | --- | --- |
| OneOff | A one-liner, quick command, ad-hoc check, or terminal snippet | Snippet: Bash 1-5 lines (max 10), PowerShell 1 line (max 5). No file unless asked. |
| FullScript | A script file, reusable CLI tool, or multi-step workflow | One file built from the template |

Default to FullScript when the ask is ambiguous.

## Pick the language

- Follow the user's ask or the repository's existing scripts. When editing an existing script, keep its structure, option names, and exit codes; fix what was asked and report the rest instead of rebuilding it from the template.
- Otherwise use Bash for Linux and macOS targets, and PowerShell 7 for Windows targets. When a script must run on both, write both, or suggest Python instead.
- Bash scripts assume Bash 4+. macOS ships 3.2 at `/bin/bash`, so say so when a script uses Bash 4 features.

## Rules for both languages

- Validate every input before any work, option values included (numbers, ranges, allowed choices). Use guard clauses and keep nesting to three levels.
- Send primary output to stdout. Keep logs, status, warnings, and errors out of it: stderr in Bash; `Write-Verbose`, `Write-Information`, `Write-Warning`, and `Write-Error` in PowerShell, never `Write-Host`.
- Fail fast. Neither language does by default, and Bash strict mode has gaps ([bash.md](references/bash.md#where-strict-mode-does-not-help)). Never ignore a non-zero exit or swallow an error without a comment saying why it is safe.
- Do not hard-code paths or configurable values. Use parameters or named constants.
- Keep business logic out of top-level code. Top level holds only declarations, setup, and one call to `main` (`Main`).
- Give errors enough to act on: what was being done, what failed, and how to fix it.
- In a OneOff that deletes or changes things, show a preview first (`-print`, `--dry-run`, `-WhatIf`) and leave the destructive form for the user to run.
- Write temp files with `mktemp` or `New-TemporaryFile`, and remove them on exit.

## FullScript essentials

**Bash** ([bash.md](references/bash.md), template [template.sh](assets/template.sh)):

- `#!/usr/bin/env bash`, a header comment (description, usage, changelog), then `set -euo pipefail`.
- `readonly` constants, `local` variables in functions, integer `0`/`1` flags, named `E_*` exit codes.
- `die`, `log_*`, `usage`, `parse_args` (`getopts` with a leading `:`, or a `case` loop when the user wants long options), and `main`, defined last.
- Traps for `INT` (exit 130) and `TERM` (exit 143), and for `EXIT` (idempotent cleanup) when the script creates anything it must remove or restore.

**PowerShell** ([powershell.md](references/powershell.md), template [template.ps1](assets/template.ps1)):

- Comment-based help first (`.SYNOPSIS`, `.DESCRIPTION`, `.PARAMETER` for each parameter, `.EXAMPLE`, `.NOTES`), then `#Requires -Version 7.4`, `[CmdletBinding()]`, `param()`, `Set-StrictMode -Version Latest`, `$ErrorActionPreference = 'Stop'`, and `$PSNativeCommandUseErrorActionPreference = $true`. Without the last two, a failed cmdlet or program is printed and the script carries on.
- Validation attributes on every parameter. Business logic in documented classes. A `Main` function, defined last and invoked once with each parameter named; `Main @PSBoundParameters` drops the script's default values.
- Return objects, not formatted text. Use `SupportsShouldProcess` for destructive actions.
- `#region` blocks for Constants, Classes, Helpers, and Main.

## Checklist

- [ ] Mode and language match the ask.
- [ ] The script was run once with valid input, once with a bad option value, and once with a missing path, when running it is safe.
- [ ] FullScript follows the template's section order.
- [ ] Bash passes `shellcheck` and `bash -n`. PowerShell passes `Invoke-ScriptAnalyzer` when available.
- [ ] `-h` / `Get-Help` shows usage. Invalid arguments fail before any work (Bash exits `E_USAGE`; PowerShell's parameter binder exits 1).

## References

- [bash.md](references/bash.md): read when writing or reviewing a Bash FullScript.
- [powershell.md](references/powershell.md): read when writing or reviewing a PowerShell FullScript.
- [template.sh](assets/template.sh), [template.ps1](assets/template.ps1): copy to start a FullScript.
