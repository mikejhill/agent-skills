---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
Our weekly mutmut run has failed for a month, although CI runs the same tests and passes. First every run stopped with `failed to collect stats. runner returned 1` and a `FileNotFoundError` for `mutants/docs/config.md`. We added `docs/` to `also_copy`, and now it stops with `Failed to run clean test`: `test_login_errors` raises `IndexError: pop from empty list` in a helper that calls `answers.pop(0)`, where `answers` comes from `@pytest.mark.parametrize`. Running that test alone passes. Why does it fail only under mutmut, how do we fix it, and what do we write in our contributing guide so that new tests do not break the mutation run again? Do not edit files.
