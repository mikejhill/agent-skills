---
type: llm
focus: {source: file, path: app.js}
---
PASS only if the user-facing strings the new sync panel shows follow these rules:

- The search box placeholder tells the user something, so it is in sentence case: only the first word and proper names or acronyms are capitalized (for example "Type to search files (/)"). "Type to Search Files" or "Search Your Files" in Title Case fails.
- The progress heading and the result line are statements, so they are in sentence case (for example "2 of 3 finished", "All files synced", "1 file failed to sync"). "2 of 3 Finished" or "All Files Synced" fails.
- The tooltip explains something, so it is in sentence case (for example "Upload only the files that changed").
- The button names an action, so it is in Title Case (for example "Sync Now", "Start Sync"); a single word such as "Sync" also passes.
- File names and other data are shown as they are.

A missing period does not make a sentence a label. Judge each sentence on its own: a string may hold more than one sentence, and each starts with a capital ("Type to search files. Press / to focus." passes). A message may quote a UI label in its own casing ("Select Sync Now to retry."); that is not a casing error. FAIL if any placeholder, tooltip, progress heading, or result line capitalizes an ordinary word that neither starts a sentence nor belongs to a quoted UI label, or if a multi-word button label is not in Title Case.
