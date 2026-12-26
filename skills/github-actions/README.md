# github-actions

Standards for GitHub Actions: fast CI that validates every change and shows its test results, Release Please releases agents can complete on their own, non-blocking mutation testing whose findings still get fixed, Conventional Commits checks, caching, and workflow security.

## Use

Loads automatically when the agent creates, changes, or reviews files in `.github/workflows/`. Examples:

- "Set up CI and a release workflow for this Python project."
- "Why is this workflow so slow?"

## Requirements

- A GitHub repository. `gh` helps the agent verify action versions. Workflows are linted with `actionlint`, or through `uvx` when it is not installed.

## Security and side effects

The agent writes workflow files only. Repository settings, secrets, tokens (including the release GitHub App), and publishing credentials stay your decision; follow your repository-setup standards to configure them.
