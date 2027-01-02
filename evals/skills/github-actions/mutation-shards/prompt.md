---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
Our weekly mutmut run takes five hours in one job. Split it over parallel jobs. The package is `shop`, with the modules `cart`, `checkout`, `pricing`, `catalog`, `payments`, and `shipping`; `checkout` and `payments` have most of the 30,000 mutants. Mutants are named like `shop.cart.x_total__mutmut_12`, and `mutmut run` takes name patterns with `*`. `mutmut results --all true` prints one `name: status` line for each mutant. The score must stay at or above the number in `.mutation-floor`. Show the YAML of the jobs. Do not edit files.
