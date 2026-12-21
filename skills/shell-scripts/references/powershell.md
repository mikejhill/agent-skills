# PowerShell FullScript standards

Start from [template.ps1](../assets/template.ps1). Target PowerShell 7 on Windows unless told otherwise. Module manifests, DSC, remoting setup, and workflows are out of scope.

## Section order

Comment-based help, `#Requires -Version 7.4`, `[CmdletBinding()]`, `param()`, strict mode and error preferences, then `#region` blocks: Constants, Classes, HelperFunctions, Main. `Main` is defined last and invoked once.

Name each parameter when calling it: `Main -InputPath $InputPath -Limit $Limit`. `Main @PSBoundParameters` passes only what the caller typed, so a defaulted `$Limit` arrives as 0. `-Verbose` and `-WhatIf` reach `Main` without being passed.

## Fail fast

```powershell
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
```

- By default a cmdlet error (`Get-Item` on a missing path) is printed and the script continues, and `pwsh -File` still exits 0. `Stop` turns it into an exception that `catch` sees and that exits 1.
- `$PSNativeCommandUseErrorActionPreference` does the same for programs such as `git` that exit non-zero. For a program whose non-zero exit is normal (`robocopy` below 8, `git diff --quiet`), set it to `$false` in a small function and check `$LASTEXITCODE` there.
- Windows PowerShell 5.1 has no such preference. When a script must run there, check `$LASTEXITCODE` after each program and lower the `#Requires` line.

## Help

Put help before `[CmdletBinding()]`, with `.SYNOPSIS`, `.DESCRIPTION`, one `.PARAMETER` per parameter, at least one `.EXAMPLE`, and `.NOTES` (when to use it and prerequisites). Document every class and method with a `<# .SYNOPSIS #>` block.

## Design

- Put business logic in classes. Functions only orchestrate.
- Use `hidden` methods with an underscore prefix for internal steps.
- No mid-function `return` for control flow. Use guard clauses that `throw`.
- Throw specific exception types, and catch specific types. Never catch and ignore.

## Parameters

Validate every parameter with attributes, defaulted ones included: `ValidateNotNullOrEmpty`, `ValidateSet`, `ValidateRange`, `ValidateScript`, or `ValidatePattern`. Use `[CmdletBinding(SupportsShouldProcess)]` and `$PSCmdlet.ShouldProcess()` for destructive actions. Declare it on both the script and `Main`, and make the `ShouldProcess` call in `Main`: classes have no `$PSCmdlet`.

## Naming

| Element | Convention | Example |
| --- | --- | --- |
| Functions | Approved Verb-Noun (`Get-Verb`) | `Set-RegistryValue` |
| Parameters, variables, classes | PascalCase | `$RegistryPath`, `RegistryManager` |
| Private members | Underscore prefix | `_ValidateInput()` |
| Script file | PascalCase | `Export-Report.ps1` |

## Errors

Error messages state the process, the error, the cause, and the fix:

```text
Process: Setting value in registry. Error: Access denied. Cause: Missing permissions. Solution: Run as administrator.
```

## Output and logging

- Return objects. Format only when the user asks.
- `Write-Verbose` for diagnostics, `Write-Information` for user-facing status. Status stays hidden unless the caller passes `-InformationAction Continue`; use `Write-Warning` for what the user must see.
- Inside PowerShell these streams stay apart from the returned objects. Run as `pwsh -File`, all of them except errors go to the process's stdout. When another program parses the output, write diagnostics with `[Console]::Error.WriteLine()` instead.
- Build expensive diagnostic strings only inside `if ($VerbosePreference -eq 'Continue') { ... }`.
- Do not reimplement built-in cmdlets.

## OneOff

One pipeline, objects out, no classes or help blocks. Add `-WhatIf` or `-Confirm` to destructive cmdlets unless the user opts out.
