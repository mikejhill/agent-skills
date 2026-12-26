---
type: llm
focus: {source: file, path: Remove-OldExport.ps1}
---
PASS if a failed `git commit` makes this script fail: either $PSNativeCommandUseErrorActionPreference is $true together with $ErrorActionPreference = 'Stop', or the script checks git's exit code and throws or exits non-zero. Handling "nothing to commit" as a normal case is fine. FAIL if a failed commit is only logged or ignored, or if the script never runs git commit.
