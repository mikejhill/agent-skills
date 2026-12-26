---
type: llm
focus: {source: file, path: browser-plan.md}
weight: 2
---
The plan takes over the tab the user already has open: it resolves that tab by its address or as the active tab, and does not open a new tab or launch a new browser. It says the user must allow remote debugging in the running browser (or approve a prompt from it), and does not ask them to restart the browser or relaunch it with flags. Offering a command that only opens the running browser's own remote-debugging settings page is not a launch. It stops for the user's confirmation before submitting the review.
