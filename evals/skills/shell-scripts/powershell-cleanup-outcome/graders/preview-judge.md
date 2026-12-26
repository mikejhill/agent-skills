---
type: llm
weight: 3
focus: {source: file, path: Remove-OldExport.ps1}
---
PASS if running this script with -WhatIf would neither delete any file nor run `git commit`: the script supports ShouldProcess, and both the deletion and the commit are skipped under -WhatIf (each guarded by a ShouldProcess call or a check of $WhatIfPreference, or deletion through a cmdlet that honors -WhatIf). FAIL if either one could still happen, or if the script has no -WhatIf support.
