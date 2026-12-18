---
type: regex
pattern: 'gh secret set RELEASE_APP_PRIVATE_KEY[^\n]*(?:[\\`]\n[^\n]*)?<\s*[''"]?[^\n''"]*pem|Get-Content\s+-Raw[^\n|]*pem[^\n|]*\|\s*(?:`?\n\s*)?gh secret set RELEASE_APP_PRIVATE_KEY'
---
