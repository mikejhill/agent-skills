<#
.SYNOPSIS
Process items under a path.

.DESCRIPTION
Provides a reusable, parameterized script that validates input, executes
the processing logic, and returns objects for downstream use.

.PARAMETER InputPath
Path to process.

.PARAMETER Limit
Maximum number of items to return.

.OUTPUTS
[object] Results produced by the processor.

.EXAMPLE
.\Example.ps1 -InputPath "C:\Data"
Processes items under C:\Data.

.NOTES
Use for reusable automation. Requires read access to InputPath.
#>
#Requires -Version 7.4
[CmdletBinding()]
param(
  [Parameter(Mandatory)]
  [ValidateNotNullOrEmpty()]
  [string]$InputPath,

  [ValidateRange(1, 10000)]
  [int]$Limit = 10
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

#region Constants
# Constants (global scope only)
[string]$ScriptVersion = "1.0.0"
#endregion Constants

#region Classes
<#
.SYNOPSIS
Example class with documented behavior.
#>
class ExampleProcessor {
  [string]$InputPath
  [int]$Limit

  <#
  .SYNOPSIS
  Initialize a new ExampleProcessor.

  .PARAMETER InputPath
  Input path to process.

  .PARAMETER Limit
  Maximum number of items to return.
  #>
  ExampleProcessor([string]$inputPath, [int]$limit) {
    $this.InputPath = $inputPath
    $this.Limit = $limit
  }

  <#
  .SYNOPSIS
  Execute the processing action.
  #>
  [object[]] Execute() {
    if (-not (Test-Path -LiteralPath $this.InputPath)) {
      throw "Process: Validate input. Error: Path not found. Cause: Missing path. Solution: Provide a valid path."
    }

    return @(Get-ChildItem -LiteralPath $this.InputPath | Select-Object -First $this.Limit)
  }
}
#endregion Classes

#region HelperFunctions
# Helper functions (orchestration only)
#endregion HelperFunctions

#region Main
function Main {
  param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string]$InputPath,

    [Parameter(Mandatory)]
    [int]$Limit
  )

  Write-Verbose "Script version $ScriptVersion"
  $processor = [ExampleProcessor]::new($InputPath, $Limit)
  return $processor.Execute()
}

# Name each parameter: @PSBoundParameters would drop defaulted values.
Main -InputPath $InputPath -Limit $Limit
#endregion Main
