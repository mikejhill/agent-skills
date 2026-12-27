# Intent

Codify best practices for Terraform at both layers of development: shareable module creation (libraries) and module usage and resource creation (end users).

## Goals

1. Shared modules are composable building blocks; inheritance is minimized as much as possible.
2. Callers control modules through variables, including `create_...` toggles and a master `create` switch.
3. Every rule is enforced strictly by modern, well-established tooling for formatting, linting, testing, and security, and checks fail on any finding.
4. Validation of shared modules is particularly strong and strict.
5. Static analysis goes beyond the standard tools where they leave gaps, for example verifying that a `depends_on` is necessary.
6. Formatting is consistent across the board.
7. TFLint is a critical and essential verifier for Terraform work, and is expanded where possible to increase the robustness, safety, consistency, performance, and maintainability of Terraform modules.

## Requirements

- Cover both layers: shareable module creation (libraries) and module usage and resource creation (end users).
- Modules must be composable. Inheritance should be minimized as much as possible.
- Use variables to control user-configurable properties.
- Use `create_...` Boolean variables to control whether specific resources are created, including a master `create` variable on the module which can be used to disable the module as a whole.
- Do not repeat types for resources or other blocks within block names.
- Strongly consider best practices from other sources: <https://www.terraform-best-practices.com/> (strong), <https://github.com/antonbabenko/terraform-skill>, <https://developer.hashicorp.com/terraform/cloud-docs/recommended-practices>, <https://developer.hashicorp.com/terraform/language/modules/develop/composition>, <https://github.com/terraform-aws-modules/terraform-aws-lambda>.
- Use modern and well-established tooling for formatting, linting, testing, security, and other checks. Enforce these checks strictly.
- Module validation is particularly strong and strict for shared modules.
- Strict checks can be enforced for all cases, for example enhanced static analysis such as verifying that a `depends_on` block is necessary.
- Formatting is consistent across the board. Fail checks if formatting is not passed.
- Apply any other concerns or considerations which are relevant when using Terraform.

## Log

- 2026-12-09: Created from the operator's request (goals and requirements above).
- 2026-12-09: [agent] Named `terraform-development` to match the library's other language skills. Tool versions checked against upstream tags on 2026-12-09: Terraform 1.17.3, OpenTofu 1.13.11, TFLint 0.66.0, tflint-ruleset-terraform 0.17.0, Trivy 0.77.0, Checkov 3.4.14, terraform-docs 0.25.1, pre-commit-terraform 1.109.6.
- 2026-12-09: [agent] Added `scripts/check_terraform.py` for the rules no standard tool enforces: redundant or unexplained `depends_on`, `depends_on` on module calls, block names that repeat their type, `count` over collections, and, for shared modules, the `create` switch and gates, `create_*` usage, and no provider or backend blocks. TFLint's naming rule takes only an RE2 pattern, which cannot express "does not repeat the type".
- 2026-12-09: [agent] Where sources disagree: explicit object types over terraform-best-practices.com's "prefer `any`" (strict validation is a goal); `count = var.create_x ? 1 : 0` follows terraform-aws-lambda; HashiCorp's "avoid conditional creation" targets modules that detect existing objects, which caller-set `create_*` flags plus "bring your own" inputs do not do.
- 2026-12-09: [agent] Codex review round 1: secrets guidance now says ordinary data-source reads land in state (use ephemeral resources or variables); default test gate filters to mocked unit tests; plan files kept private, only redacted output published; lock-file gate catches untracked files; examples use version floors both runtimes meet. Checker: `create-gate` now proves the block is off when `var.create` is false (&&, ||, ternaries, locals); `create` must be non-nullable; nested blocks end the attribute before them; for-expression and dynamic iterator names are not references; `count` rule only on blocks; `.tofu` files read, replacing same-stem `.tf`.
- 2026-12-09: [agent] Codex review round 2: checker now proves each `create_*` turns something off (not just appears in a gate), treats `null` as not disabled, checks Terraform's and OpenTofu's file sets (`--runtime`), ends a `depends_on` at its expression, and adds `module-readme` (terraform-docs skips modules without markers). Docs: `.tofu` scanning via a staged copy, backend init before CI plans, refresh-only drift checks; example gains variables.tf; principal validation accepts `.amazonaws.com.cn`.
- 2026-12-09: [agent] First full-tier evals: Codex made the module shareable without a toggle for the dead-letter queue and kept the template's `create_instance_profile`. SKILL.md now says every secondary resource gets its own `create_*` even when the source always creates it, and that the template's toggle is replaced.
- 2026-12-09: [agent] Codex review round 3: plan text kept under plan access (only an address/action summary leaves it); `.tofu` scanning is a required CI step, not claimed for pre-commit; one root terraform-docs config; unit gate fails when zero tests run. Checker: shadowed names of every kind ignored, override and hidden files skipped, and `create-secondary-toggle` flags two same-type resources gated only by `var.create` (the eval failure above). Example derives the partition.
- 2026-12-26: Operator chose to move the bundled checker into a TFLint plugin, so the rules run on a well-supported harness. Removed `scripts/check_terraform.py`; the skill now pins `tflint-ruleset-best-practices` 0.1.0, which also covers hardcoded ARNs and AMI IDs, `terraform_remote_state`, version ceilings, and local backends in roots. `terraform_remote_state` is now ruled out in roots too, to match.
- 2026-12-26: [agent] Brought up to the current skill standards: shorter description, config assets copied unread, and `checks.md` read only when setting up checks. The pre-commit TFLint hook uses `--delegate-chdir`, because its default changes into each folder and the plugin's folder globs then match nothing. Versions re-checked against upstream tags: Checkov 3.4.17, terraform-docs 0.25.1, pre-commit-terraform 1.110.0, OpenTofu 1.13.13; the others were unchanged.
- 2026-12-26: [agent] Review pass before the operator's own review: added rules for existing code (scope of changes, `moved` blocks when toggles or renames change addresses), aligned the child-module gate in `SKILL.md` with `module-design.md`, and dropped `examples/minimal`, which the template never had.
- 2026-12-27: [agent] Review against the current skill standards, testing the assets with Terraform 1.17.3 and TFLint 0.66.0 on a fixture repository. Confirmed the template passes every rule, the plugin fires on planted violations, and `--delegate-chdir` is needed (changing into the folder drops the shared-module rules). Added what the tests turned up: on Windows `terraform test -filter` needs a backslash, `tflint --recursive` ignores the config's `format`, and plugin 0.1.0 misses a redundant `depends_on` behind an indexed reference. Added OpenTofu state encryption and contents lists for the two long references.
- 2026-12-27: Operator asked that TFLint be treated as a critical and essential verifier and expanded where possible (goal 7). [agent] Pinned `tflint-ruleset-best-practices` 0.2.0, which adds 17 rules and finds a redundant `depends_on` behind `this[0]`, so the hand check for that is gone. `SKILL.md` now makes TFLint the main check, run after every edit, and lists only what it cannot see.
- 2026-12-26: Operator removed pre-commit from standard skills for now. Open questions: whether checks must run before each commit, consistency with CI (which is authoritative), redundant or conflicting work, and managing its libraries and configuration. Operator asked instead for a standard way to run checks locally on demand, without state files or authenticated providers. [agent] Added `assets/check.py`, which CI also calls, so there is one definition of each check. It works in a temporary copy, because `-backend=false` still reads a local state file and `init` writes a lock file, and a missing tool is reported as not run instead of passing.
