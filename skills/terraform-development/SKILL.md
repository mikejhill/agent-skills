---
name: terraform-development
description: >-
  Terraform and OpenTofu standards for shared modules and the root
  configurations that call them: composition, create toggles, naming, state,
  versions, tests, and strict lint and security checks. Use when writing,
  reviewing, or refactoring Terraform (.tf files) or setting up its checks.
---

# Terraform development

Terraform has two layers. Decide which one you are writing before anything else, because the rules differ.

| Layer | What it is | Owns |
| --- | --- | --- |
| **Shared module** (library) | Reusable module published to a registry or Git and called by others | Resources and their interface. Never providers, backends, or environment names |
| **Root configuration** (end user) | The folder `plan` and `apply` run in: an environment or component that calls modules and creates resources | Provider configuration, backend and state, exact version pins, `.tfvars` |

Example folders (`examples/*`) are root configurations. Rules for OpenTofu are the same; run `tofu` in place of `terraform`.

## Core rules

**Composition, not inheritance**

- Keep the module tree flat: a root calls modules, and modules wire into each other only through the root's expressions (one module's outputs into another's inputs). A shared module calls at most its own `modules/` submodules, one level deep.
- Inject dependencies. A module takes the IDs or objects it needs (VPC ID, role ARN, KMS key) as inputs; it never creates shared dependencies for itself and never looks up by data source what a caller can pass.
- Shared modules declare no `provider` blocks. They list providers in `required_providers`, with `configuration_aliases` when they need more than one configuration. A child module inherits only the caller's default provider configurations, so callers pass aliased ones with `providers = { ... }`.
- No pass-through wrapper modules, no "god modules", no behaviour that depends on an environment's name or on `terraform.workspace`, no `terraform_remote_state` in any layer.

**Interface (shared modules)**

- A master `variable "create"` (`bool`, default `true`, `nullable = false`) disables the whole module. Mirror it in `locals { create = var.create }`.
- Every resource or resource group beyond the module's primary one (dead-letter queue, IAM role, log group, policy, alarm) gets its own `create_<thing>` bool, even when the code you start from always creates it. Every `resource`, `data`, and `module` block is gated: `count = local.create && var.create_<thing> ? 1 : 0`, or `for_each = local.create ? var.items : {}`. A `for_each` group that callers fill from a map, such as policy attachments, needs no bool of its own: an empty map switches it off. A call to a child module that has its own `create` input passes the switch there instead.
- Pair each `create_<thing>` that defaults off with an input for an existing one ("bring your own"), for example `create_role` plus `role_arn`.
- Every caller-adjustable property is a variable with a `description`, an explicit `type` (never `any`), a safe default where one exists, `nullable = false` unless null means something, and `validation` for every constraint the provider would reject late. Invariants of the module stay in `locals`.
- Every output has a `description`, is null-safe when disabled (`try(<resource>[0].<attr>, null)` for `count`, a map keyed like the input for `for_each`), and exposes attributes, not whole resource objects.

**Code**

- Never repeat the block's type in its name: `aws_s3_bucket.logs`, not `aws_s3_bucket.logs_bucket`; `module "vpc"`, not `module "vpc_module"`. Use `this` for the only one of its type; use singular snake_case nouns otherwise.
- `count` only for a bool toggle. Use `for_each` over a map or set with stable keys for anything plural; never `count = length(...)`.
- `depends_on` only for a dependency Terraform cannot see, with a `#` comment saying what it is. Never on a `module` block. Pass the value instead, so the reference creates the edge.
- Rename or move an address only with a `moved` block; adopt with `import` blocks and drop with `removed` blocks, never with `terraform state` commands in normal work.
- Keep plans repeatable: no `timestamp()`, `uuid()`, or `bcrypt()` in resource arguments, no `ignore_changes = all`, no provisioners, no `external` data sources, and no `for_each` keys taken from an `id` or `arn`.
- Secrets never go in variable defaults, `.tfvars`, outputs, or state: read them with ephemeral resources or ephemeral variables and pass them to write-only (`*_wo`) arguments. An ordinary data source read lands in state. `sensitive = true` hides display only.
- Capture assumptions and guarantees as `precondition`, `postcondition`, and `validation`, so errors surface at plan where the values are known then.

**Checks are a gate.** Formatting, linting, security, documentation, and tests all fail on any finding. Fix the code; never relax a config or add a blanket skip. Suppress one finding only inline, with a reason, at the exact line.

## Existing code

- Apply these rules to the code you add or change. Report other violations instead of fixing them, unless the task is a cleanup or refactor.
- Keep the repository's own layout and naming where they differ, unless they break a core rule.
- A rename, a new `for_each`, or a move into a module changes resource addresses. Ship the `moved` blocks in the same change, or the next apply destroys and recreates the resource. Terraform moves `x` to `x[0]` by itself when `count` is added under the same name. The plan must show "has moved" or "(moved from ...)" for every existing object, and destroy or replace nothing.

## Procedure

1. For a task that only sets up or fixes checks, read [checks.md](references/checks.md) and go to step 4. Otherwise pick the layer. Read [module-design.md](references/module-design.md) for a shared module or [root-configuration.md](references/root-configuration.md) for a root configuration, together with [code-style.md](references/code-style.md) when you write code.
2. Start a new shared module from [assets/module/](assets/module/). Replace its resources and its `create_instance_profile` toggle with the real resources and one toggle per secondary resource; keep the gating, outputs, tests, and example shape.
3. Give a shared module the full required test set in [testing.md](references/testing.md).
4. Run TFLint and the repository's other checks (`python scripts/check.py` where [assets/check.py](assets/check.py) is set up; it needs no state or cloud credentials), and fix every finding in the code you added or changed before delivering. Report findings in code you did not touch. If the repository has no checks, or lacks some of the gates, propose adding them from [checks.md](references/checks.md); add them without asking only when the task is to create a module repository or set up checks. When a tool is not installed, say which checks did not run.
5. For a root configuration, plan and deliver a summary of addresses and actions for review. The saved plan file holds secrets in clear form, and its text prints every value not marked sensitive, so keep both private. Never apply, and never `destroy`, without a reviewed plan and the user's go-ahead.

## TFLint is the main check

Treat TFLint as essential, like a compiler: run it after every edit, and do not call Terraform work done while it reports anything in code you added or changed. If a repository has no TFLint setup, say so and propose [assets/tflint.hcl](assets/tflint.hcl).

```bash
tflint --init
tflint --recursive --config "$(pwd)/.tflint.hcl" --minimum-failure-severity=notice --format=compact
```

Three rulesets work together: `terraform` (language hygiene, all rules on), the provider's (invalid values), and [best-practices](https://github.com/mikejhill/tflint-ruleset-best-practices), which enforces the design rules above that no standard tool covers. Its [rule list](https://github.com/mikejhill/tflint-ruleset-best-practices/blob/main/docs/rules/README.md) gives the reason and the fix for each finding. Fix a finding by changing the design, not by rewording the code until the rule stops matching. For a real exception, write `# tflint-ignore: <rule> # <reason>` on the line above and mention it when you deliver.

What it cannot see, so check by hand:

- **Folders outside the globs.** Shared-module and root rules run only in folders that match `shared_modules` and `root_modules`, relative to where TFLint starts. A wrong glob, or a runner that changes into each folder first, skips them without an error.
- **Secondary resources of another type.** A missing `create_*` toggle is found only when two resources share a type. Check roles, log groups, policies, and alarms.
- **Missing `moved` blocks**, missing `validation` blocks, and secrets under names that do not look like one.

## References

| Read | When |
| --- | --- |
| [references/module-design.md](references/module-design.md) | Writing or reviewing a shared module: layout, composition patterns, create toggles, variables, outputs, providers, versioning and releases |
| [references/root-configuration.md](references/root-configuration.md) | Writing a root configuration: layout, environments, state and backends, version pins, calling modules, refactoring, plan and apply safety |
| [references/code-style.md](references/code-style.md) | Naming, file layout, block and argument order, `for_each`, `depends_on`, locals, dynamic blocks, version-gated language features |
| [references/testing.md](references/testing.md) | Writing `terraform test` suites, mocks, required shared-module tests, examples as integration tests |
| [references/checks.md](references/checks.md) | Setting up, extending, or debugging the checks: the local check command, TFLint, Trivy, Checkov, terraform-docs, CI order, and suppressions. Not needed to run checks a repository already has |

User requirements override these defaults unless they break a core rule; when they do, say so and ask.
