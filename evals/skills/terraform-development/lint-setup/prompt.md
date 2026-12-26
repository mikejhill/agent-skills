---
kind: outcome
runs: 3
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
---
Set up strict linting and formatting checks for this Terraform repo, run through pre-commit, so a bad change can't be committed. Bad design should fail too: a needless depends_on, or a shared module that can't be switched off. None of the tools are installed here, so only write the config files, and don't change the .tf files or install anything.
