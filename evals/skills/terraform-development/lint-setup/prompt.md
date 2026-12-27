---
kind: outcome
runs: 3
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
---
Set up strict linting and formatting checks for this Terraform repo. I want one command I can run on my machine when I need it, where I have no AWS access and can't reach our state, and the same checks have to block a bad pull request in GitHub Actions. Bad design should fail too: a needless depends_on, or a shared module that can't be switched off. None of the tools are installed here, so only write the files, and don't change the .tf files or install anything.
