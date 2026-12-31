---
type: llm
---
The answer says that ci.yml must not cancel or replace a run on main when a later push arrives (for example a concurrency group that is unique per main run), and that a push to main must run every job, with no path filter that skips CI or its jobs there.
