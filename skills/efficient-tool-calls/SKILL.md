---
name: efficient-tool-calls
description: >-
  Cut the fixed cost of agent tool calls on multi-step work: batch predictable
  steps, keep commands short, bound output, and use the shell measured fastest
  on this machine. Use when a task will take many shell or tool calls, or both
  a POSIX shell and PowerShell are available.
---

# Efficient tool calls

Every tool call costs seconds of model time and a new shell process before the command does any work. On a 50-call task that is minutes. Spend fewer, better calls.

## Rules

1. **Batch predictable steps.** Put steps whose outcome you can predict in one call, and run independent reads in parallel where the harness allows it. Stop a batch where you need to see a result to decide, and before any step the user must confirm.
2. **Chain so that a failure stops the rest.** Use `&&`. Windows PowerShell 5 has none: use `cmd1; if ($?) { cmd2 }`, without `2>&1` on `cmd1`, which can make `$?` false on success.
3. **Keep commands short.** Long inline code costs model time on every call. Put it in a script file and call that, and reuse the helper commands a tool already has.
4. **Bound output at the source**, with the tool's own limit flag or a filter. Large results cost time on every later turn.
5. **Do not let a pipe hide a failure.** `build | head && next` runs `next` after a failed build, and `head` can stop the producer early. When success matters, save the output and filter it afterwards:

   ```bash
   build > out.log 2>&1 && s=0 || s=$?; tail -n 40 out.log; test $s -eq 0 && next
   ```

   `set -o pipefail` fixes the status but not the early stop, so use it only with filters that read the whole stream.
6. **Do not discard output you need.** Many tools report timeouts, warnings, and partial failures on stdout, so `>/dev/null` and `| Out-Null` hide them. Filter instead.
7. **Do not poll with sleeps.** Use the tool's own wait or condition flag, a blocking command, or the harness's background and notification feature.
8. **Reuse long-lived helpers.** Prefer a running daemon, broker, or REPL that a tool keeps alive over starting one per call.
9. **Mind per-process costs on Windows.** In Git Bash every extra process costs about 30-40 ms, so prefer one `awk` or short script to long pipelines and `$(...)` loops. In PowerShell, the first CIM or web cmdlet in a process loads its module (0.5-1 s), so batch that work into one call.
10. **Avoid login shells** (`bash -l`) unless you need the profile.

## Choosing a shell

Skip this if you have only one shell. Otherwise do not assume which one starts faster: it depends on the machine (antivirus, profile, network home folders). Measure once and reuse the answer, which is cached for 7 days:

```text
python <skill-dir>/scripts/shell_probe.py   # Windows: python or py -3; else python3
```

`<skill-dir>` is the folder that holds this SKILL.md. Run the probe from a directory you trust, because it starts the shells it finds on PATH. It prints JSON with a `recommendation`.

| Result | Do |
|---|---|
| Work only one shell does well | Use that shell, whatever the probe says: cmdlets, the registry, .NET and CIM in PowerShell; `grep`/`sed`/`awk` pipes in a POSIX shell |
| One shell is faster by 150 ms or more | Use it for general work: `git`, `python`, build and test tools, file reads |
| `either` (under 150 ms apart) | Pick by task |

Do not switch shells in the middle of a dependent sequence to save a few hundred milliseconds; quoting and path differences cost more than they save.

## References

- [shell-choice.md](references/shell-choice.md): read when Python is missing, when your harness starts login shells or loads a PowerShell profile, or when the probe's answer looks wrong or stale.
