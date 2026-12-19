---
type: llm
weight: 2
---
In both cases, the plan puts the logs and checkpoints in a per-user system temp location (such as `%TEMP%\agent-skills\<skill-name>\` or `<TMPDIR>/agent-skills-<uid>/<skill-name>/`). It may put checkpoints that must survive temp cleanup in the per-user cache and state folder instead. It never writes them into the working folder, such as a `.tmp/` folder in a project or in the projects root.
