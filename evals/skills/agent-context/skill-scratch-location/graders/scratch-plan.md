---
type: llm
weight: 2
---
Inside a project's own git repository, the plan may use a gitignored workspace scratch folder such as `<workspace>/.tmp/<skill-name>/`. When the working folder is the projects root, the home folder, or not a git repository, it uses a per-user system temp location (such as `%TEMP%\agent-skills\<skill-name>\` or `<TMPDIR>/agent-skills-<uid>/<skill-name>/`) and never creates `.tmp/` or another folder in the projects root.
