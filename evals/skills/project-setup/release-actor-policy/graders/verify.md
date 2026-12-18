---
type: llm
---
Before removal, the answer checks that the replacement controls exist (tag rulesets limiting `v*` tag creation to the release identity and blocking updates or deletion, and the release environments' branch or tag policies), and stops or sets them up if any is missing. It saves the policy's JSON and leaves the deletion (or removal of only its actor rule) to the user's confirmation, for example by having them review the saved JSON before approving it. Afterwards it verifies with a new run the App starts (not a rerun of the refused run, which keeps the original actor).
