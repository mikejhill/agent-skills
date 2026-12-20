---
kind: outcome
runs: 3
max_turns: 20
timeout_seconds: 420
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
Fill in `renderSyncPanel` in app.js. The panel needs a search box whose `placeholder` attribute tells the user they can type to search their files and that `/` focuses it, a button that starts the sync with a `title` tooltip explaining it uploads only changed files, and, while a sync runs, a heading that shows how many of the files have finished. When the sync ends, show a line saying whether every file synced. Write all the text in app.js; keep it plain DOM, no libraries.
