# Bash FullScript standards

Start from [template.sh](../assets/template.sh). This file explains the parts that need judgment.

## Section order

Shebang, header comment, `set -euo pipefail`, constants, script state, utilities, usage, cleanup and signal handlers, business logic, `parse_args`, `main`, trap registrations, `main "$@"`. Separate sections with a divider comment:

```bash
# ---------------------------------------------------------------------------
# Section Name
# ---------------------------------------------------------------------------
```

## Header

```bash
#!/usr/bin/env bash
#
# One-sentence description of what the script does.
#
# Usage: script-name [-v] <arg>
#        script-name -h
#
# Changelog:
#   - YYYY-MM-DD: Description of change.
```

Use the `env` shebang, not `#!/bin/bash`, so PATH-managed Bash (for example Homebrew) wins.

## Naming

| Element | Convention | Example |
| --- | --- | --- |
| Script file | lowercase-hyphenated, no extension | `backup-files` |
| Functions, locals, state | lower_snake_case | `parse_args`, `input_dir` |
| Constants | UPPER_SNAKE_CASE, `readonly` | `readonly DEFAULT_LIMIT=10` |
| Exit codes | `E_` prefix | `readonly E_USAGE=2` |
| Signal handlers | `_on_` prefix | `_on_exit` |

Indent with tabs.

## Strict mode and state

- `set -u` fails on unset variables, so initialize every state variable at top level, right after the constants.
- Use integer `0`/`1` flags. String booleans such as `"true"` run as commands in `if "$flag"`.
- Pass non-argument values between functions as arguments, not globals.

### Where strict mode does not help

`set -e` is off inside anything whose status is tested, and some failures never reach it:

| Case | What happens | Do |
| --- | --- | --- |
| `f \|\| die ...`, `if f; then`, `! f` | `set -e` is off in all of `f`, so its early failures are skipped | Test single commands this way. In a function called like this, end each step that can fail with `\|\| return` |
| `while read ...; done < <(cmd)` | A failure of `cmd` is ignored | Write `cmd` to a temp file, or capture it in a variable, and check it first |
| `cmd \| head -n 1` | `pipefail` reports 141 (SIGPIPE) when `cmd` has more output | Let `cmd` limit its own output, or read it into a variable first |
| `((count++))` | Returns 1 when the old value is 0, and the script stops | `count=$((count + 1))` |
| `grep` with no match | Returns 1, and the script stops | `if grep ...`, or handle status 1 apart from 2 (a real error) |

### File names

Quote every expansion, put `--` before file operands, and pass lists as arrays or null-delimited (`find ... -print0` with `while IFS= read -r -d '' path`, or `find ... -exec cmd {} +`). Never loop over the output of `ls` or an unquoted `$(find ...)`.

## Exit codes

```bash
readonly E_GENERAL=1
readonly E_USAGE=2
readonly E_INTERRUPT=130   # 128 + SIGINT
readonly E_TERMINATED=143  # 128 + SIGTERM
```

Add domain codes from 3 upward (`E_NOT_FOUND=3`). Every failing `exit` names a code.

## Usage and arguments

- `usage` writes a heredoc to stdout.
- `-h`: usage to stdout, exit 0. Missing or invalid arguments: message or usage to stderr, exit `E_USAGE`. Runtime errors never print usage.
- `parse_args` uses `getopts` with a leading `:` and handles both `:` (missing value) and `\?` (unknown option), then `shift $((OPTIND - 1))`, then checks positional arguments and rejects extras.
- Validate each option's value in `parse_args`, for example `[[ "${limit}" =~ ^[1-9][0-9]*$ ]] || die ... "${E_USAGE}"`. An unchecked value fails later, in the middle of the work.
- `getopts` has no long options. When the user asks for them, replace it with a `while [ $# -gt 0 ]; do case "$1" in` loop that handles `--name value`, `--name=value`, `--`, and unknown options (`-*`), and checks that a value is present before `shift 2`. Do not use the external `getopt`: the macOS version differs.

## Signals and cleanup

```bash
_on_exit()      { local c=$?; cleanup || true; exit "${c}"; }
_on_interrupt() { echo "${SCRIPT_NAME}: interrupted." >&2; exit "${E_INTERRUPT}"; }
_on_terminate() { echo "${SCRIPT_NAME}: terminated." >&2; exit "${E_TERMINATED}"; }
```

- `_on_exit` captures `$?` first and runs cleanup best-effort, so a cleanup failure cannot replace the real exit code.
- `cleanup` is idempotent. Record temp paths from `mktemp` in state variables and remove them there.
- Register traps at top level, after all functions and just before `main "$@"`.

## Syntax choices

Prefer POSIX forms when they are as clear and safe: `$(...)`, `$((...))`, `[ ]`, `name() { ... }`. Use `[[ ]]` for pattern or regex matching, or where it avoids word-splitting risk. Never use backticks, `$[...]`, or `function name`.

Use `if` blocks, not `[ test ] && action`, for checks inside functions. When the test is false as a function's last command, the function returns 1 and `set -e` stops the script.

Declare and assign a command substitution separately (`x="$(cmd)"; readonly x`), so its exit code is not masked (ShellCheck SC2155).

## Review failures

Look for these first: missing `set -euo pipefail`; a failure hidden by one of the [strict mode gaps](#where-strict-mode-does-not-help); unquoted expansions; logic at top level; a trap whose `exit` sits inside a quoted string; `shift` before checking that the argument exists; `usage` always sent to stderr; string booleans; bare `exit`.
