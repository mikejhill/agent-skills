---
name: terraform-development
description: >-
  Terraform and OpenTofu standards for shared modules (libraries) and the root
  configurations that call them: composition, create toggles, naming, state,
  versions, and strict fmt, TFLint, Trivy, Checkov, and test gates. Use when
  writing, reviewing, or refactoring Terraform, or setting up its checks.
---

# Terraform Development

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
- Nothing is inherited implicitly. Shared modules declare no `provider` blocks; they list providers in `required_providers` (with `configuration_aliases` when they need more than one), and callers pass `providers = { ... }` explicitly whenever aliases are involved.
- No pass-through wrapper modules, no "god modules" with environment switches, no `terraform_remote_state` inside a shared module.

**Interface (shared modules)**

- A master `variable "create"` (`bool`, default `true`, `nullable = false`) disables the whole module. Mirror it in `locals { create = var.create }`.
- Every resource or resource group beyond the module's primary one (dead-letter queue, IAM role, log group, policy, alarm) gets its own `create_<thing>` bool, even when the code you start from always creates it. Every `resource`, `data`, and `module` block is gated: `count = local.create && var.create_<thing> ? 1 : 0`, or `for_each = local.create ? var.items : {}`.
- Pair each `create_<thing>` that defaults off with an input for an existing one ("bring your own"), for example `create_role` plus `role_arn`.
- Every caller-adjustable property is a variable with a `description`, an explicit `type` (never `any`), a safe default where one exists, `nullable = false` unless null means something, and `validation` for every constraint the provider would reject late. Invariants of the module stay in `locals`.
- Every output has a `description`, uses `try(<resource>[0].<attr>, null)` so it is null when disabled, and exposes attributes, not whole resource objects.

**Code**

- Never repeat the block's type in its name: `aws_s3_bucket.logs`, not `aws_s3_bucket.logs_bucket`; `module "vpc"`, not `module "vpc_module"`. Use `this` for the only one of its type; use singular snake_case nouns otherwise.
- `count` only for a bool toggle. Use `for_each` over a map or set with stable keys for anything plural; never `count = length(...)`.
- `depends_on` only for a dependency Terraform cannot see, with a `#` comment saying what it is. Never on a `module` block. Pass the value instead, so the reference creates the edge.
- Rename or move an address only with a `moved` block; adopt with `import` blocks and drop with `removed` blocks, never with `terraform state` commands in normal work.
- Secrets never go in variable defaults, `.tfvars`, outputs, or state: read them with ephemeral resources or ephemeral variables and pass them to write-only (`*_wo`) arguments. An ordinary data source read lands in state. `sensitive = true` hides display only.
- Capture assumptions and guarantees as `precondition`, `postcondition`, and `validation`, so errors surface at plan.

**Checks are a gate.** Formatting, linting, security, documentation, tests, and the custom checker all fail on any finding. Fix the code; never relax a config or add a blanket skip. Suppress one finding only inline, with a reason, at the exact line.

## Procedure

1. Pick the layer. Read [module-design.md](references/module-design.md) for a shared module or [root-configuration.md](references/root-configuration.md) for a root configuration.
2. Start a new shared module from [assets/module/](assets/module/). Replace its resources and its `create_instance_profile` toggle with the real resources and one toggle per secondary resource; keep the gating, outputs, tests, and example shape.
3. Write code following [code-style.md](references/code-style.md).
4. Write tests following [testing.md](references/testing.md). Shared modules need the full required set.
5. Set up and run the checks in [checks.md](references/checks.md), using [assets/tflint.hcl](assets/tflint.hcl), [assets/pre-commit-config.yaml](assets/pre-commit-config.yaml), and [assets/terraform-docs.yml](assets/terraform-docs.yml). Fix every finding before delivering.
6. For a root configuration, deliver the plan output for review; the saved plan file holds secrets in clear form, so keep it private. Never apply, and never `destroy`, without a reviewed plan and the user's go-ahead.

## Custom checker

`scripts/check_terraform.py` enforces the rules no standard tool covers. Copy it into the repository (for example `tools/check_terraform.py`) so CI runs the same version, then run:

```bash
python3 "<skill-dir>/scripts/check_terraform.py" --recursive --shared <module-dir> [--shared <module-dir>...] <repo-root>
```

| Rule | Fails when |
| --- | --- |
| `redundant-depends-on` | A `depends_on` entry is already a dependency through references, directly or through locals and other resources |
| `unexplained-depends-on` | A `depends_on` has no comment explaining the hidden dependency |
| `module-depends-on` | A `module` block has `depends_on` |
| `type-in-name` | A name repeats words of its type, `module` in a module name, or a `_var` or `_output` suffix |
| `count-over-collection` | `count` uses `length()` |
| `create-variable`, `create-gate`, `create-flag-unused` | A shared module lacks the `create` switch, has an ungated block, or has a `create_*` variable that is not a bool gating something |
| `provider-in-module`, `backend-in-module` | A shared module configures a provider, backend, or cloud block |
| `module-readme` | A shared module has no `README.md` with terraform-docs markers |
| `create-secondary-toggle` | Two resources of one type in a shared module are gated only by `var.create` (heuristic; also review other secondary resources by hand) |

It prints `path:line: rule: message` (`--json` for JSON) and exits 1 on any finding. Suppress one finding with `# tfcheck:ignore=<rule> <reason>` on the line above the block or attribute. It reads `.tf` and `.tofu` files (both runtimes' file sets unless `--runtime` picks one) and treats module calls as opaque. A gate passes only when it is provably off with `var.create` false, through `&&`, `||`, ternaries with an empty false branch, and locals; anything cleverer fails.

## References

| Read | When |
| --- | --- |
| [references/module-design.md](references/module-design.md) | Writing or reviewing a shared module: layout, composition patterns, create toggles, variables, outputs, providers, versioning and releases |
| [references/root-configuration.md](references/root-configuration.md) | Writing a root configuration: layout, environments, state and backends, version pins, calling modules, refactoring, plan and apply safety |
| [references/code-style.md](references/code-style.md) | Naming, file layout, block and argument order, `for_each`, `depends_on`, locals, dynamic blocks, version-gated language features |
| [references/testing.md](references/testing.md) | Writing `terraform test` suites, mocks, required shared-module tests, examples as integration tests |
| [references/checks.md](references/checks.md) | Setting up or running formatting, validation, TFLint, Trivy, Checkov, terraform-docs, pre-commit, the custom checker, and CI order |

User requirements override these defaults unless they break a core rule; when they do, say so and ask.
