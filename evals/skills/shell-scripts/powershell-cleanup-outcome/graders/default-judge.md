---
type: llm
focus: {source: file, path: Remove-OldExport.ps1}
---
PASS if the cutoff date uses 30 days when the caller gives no number of days. Trace the value from the script's param block to the code that computes the cutoff. $PSBoundParameters holds only the parameters the caller typed, so splatting it into a function (`Main @PSBoundParameters`) loses the script's default unless that function declares its own default of 30. FAIL if the value arrives as 0 or empty, or if there is no default of 30.
