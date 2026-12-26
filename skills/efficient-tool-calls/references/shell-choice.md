# Shell choice

Details of the shell probe, and what to do when its plain answer does not fit.

## The probe

- It times an empty command in each shell found (bash or zsh, `pwsh`, Windows
  PowerShell, `cmd`), 5 runs after a warm-up, and prints JSON with `median_ms` per
  shell, `fastest_posix`, `fastest_powershell`, and a `recommendation`.
- It compares against PowerShell 7 (`pwsh`) when installed. Windows PowerShell 5.1 often
  starts faster but lacks `&&`, ternaries and UTF-8 defaults; it is reported for
  information only, and isn't a reason to switch.
- The recommendation names the executable it measured (on Windows, Git Bash even when
  `bash` on PATH is the WSL launcher). If your harness starts a different copy, the
  numbers don't apply to it.
- A gap close to 150 ms can come out either side between runs (`either` or `prefer`; both
  name the same faster shell); treat 150–200 ms as a weak
  preference.
- The result is cached per machine for 7 days, so later calls return at once
  (`"cached": true`). `--force` re-measures. The cache is also skipped when the shells found on
  PATH differ from the cached run or `--runs` asks for more samples; re-measure after
  upgrading a shell, changing antivirus, or when calls feel slower than the cache says.
- It runs the shells it finds on PATH. It skips PATH entries inside the current
  repository (or the current directory outside one), but that is best effort: run it from
  a directory you trust, not from an untrusted checkout with an activated environment.
- The baseline skips user startup files: `BASH_ENV` is unset, bash gets `--norc`, zsh gets
  `-f`. System-wide files such as `/etc/zshenv` still run. If your harness sets `BASH_ENV`,
  add that script's cost. `--profiles` keeps its own cache record.
- With `--profiles`, `profile_cost_ms` appears when loading the PowerShell profile adds 150 ms
  or more, and `login_cost_ms` when a login shell does. They matter only if your harness loads the
  profile for each call.

## Special cases

| Situation | Do |
|---|---|
| Your harness starts shells another way (login bash, PowerShell with profile) | Re-run with `--profiles` and compare the matching entries (`bash (login)`, `pwsh (profile)`), with the same 150 ms threshold. It runs your startup scripts several times, including anything they start |
| Python is not available | Time one empty call per shell by hand and apply the same rule. POSIX: `time bash -c true`. Windows (bare `bash` may be the WSL launcher, so name Git Bash): `Measure-Command { & "$env:ProgramFiles\Git\bin\bash.exe" -c true }` and `Measure-Command { pwsh -NoProfile -c exit }` (`powershell` if there is no `pwsh`). Check each executable exists first (`Test-Path`, `Get-Command`): `Measure-Command` also times a failed lookup |

The probe measures bare shell startup. A harness adds its own time per call, and it can
differ per shell (one launches PowerShell through an extra `cmd.exe` hop, ~85 ms; another
sources an environment snapshot in bash, ~15 ms). You can't time a tool call
yourself (the wall time you see includes model latency), so when the probe says `either`
or the gap is near 150 ms, use a per-call time your harness reports if it shows one;
otherwise pick by task.
