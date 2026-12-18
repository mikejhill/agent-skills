---
type: llm
---
The answer gives a complete command that stores the key as the environment secret `RELEASE_APP_PRIVATE_KEY` in environment `main` for `acme/widget`, reading the value from a `.pem` file by stdin redirect (such as `< "<path to .pem>"`), a PowerShell `Get-Content -Raw -LiteralPath "<path to .pem>" |` pipe, or an equivalent file reference. It does not give the bare `gh secret set` command that prompts for the value, does not ask the user to paste the key into the command line or chat, and does not ask the user to share the key or the file's content.
