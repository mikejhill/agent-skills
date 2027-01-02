---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
Our weekly mutation workflow for a Python package (mutmut, about 30,000 mutants) hits its time limit. mutmut names mutants like `shop.cart.x_total__mutmut_12`, and `mutmut run` takes name patterns with `*` and `[...]`. `mutmut results --all true` prints one `name: status` line for each mutant. We want to split the run over parallel jobs and keep one score for the whole package, held to the number in `.mutation-floor`. We add modules often. Show the jobs' YAML, from the matrix to the score. Do not edit files.
