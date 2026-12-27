# Shared module design

Contents: [Scope](#scope), [Layout](#layout), [Composition patterns](#composition-patterns), [Create toggles](#create-toggles), [Variables](#variables), [Outputs](#outputs), [Versions and releases](#versions-and-releases), [Review checklist](#review-checklist).

## Scope

| Kind | Holds | Example |
| --- | --- | --- |
| Resource module | One logical group of connected resources, as plain as possible | Role with attachments; bucket with its policy, versioning, encryption |
| Infrastructure module | Resource modules wired for one purpose in one region or account | "Service": role + function + queue |
| Composition | Infrastructure modules across regions or accounts; a root configuration | `prod/`, `staging/` |

- Build resource modules first. An infrastructure module is justified only when several roots repeat the same wiring.
- One module, one lifecycle. Resources that change at different rates or belong to different owners go in different modules.
- Keep a module small enough that `create = false` and each `create_*` combination can be tested.

## Layout

```text
<module>/
├── README.md            # usage + terraform-docs block
├── main.tf              # locals, data sources, resources (split by concern: iam.tf, network.tf)
├── variables.tf         # every variable, create first
├── outputs.tf           # every output
├── versions.tf          # terraform { required_version, required_providers }
├── examples/
│   └── complete/        # every option exercised; same version floors as the module, so both Terraform and OpenTofu run it
├── modules/<part>/      # optional internal submodules, one level only
└── tests/*.tftest.hcl
```

- One module per repository (`terraform-<provider>-<name>`) is what registries expect. A monorepo of modules keeps the same layout under `modules/<name>/`, with its own tests and examples, and versions modules with separate tags.
- No `provider`, `backend`, or `cloud` blocks, no `.tfvars`, no `.terraform.lock.hcl` in a shared module (lock files belong to roots; examples may have them ignored).

## Composition patterns

- **Dependency inversion.** Take what the module needs as inputs:

  ```hcl
  variable "subnet_ids" {
    description = "Subnets the cluster runs in"
    type        = list(string)
  }
  ```

  The caller decides whether those come from a resource, another module, or a data source.
- **Pass objects with only the attributes used.** `type = object({ id = string, arn = string })` lets callers pass a resource or a data source interchangeably.
- **Bring your own.** For each dependency the module can create, offer `create_<thing>` and an input for an existing one, and pick with a local:

  ```hcl
  locals {
    role_arn = var.create_role ? try(aws_iam_role.this[0].arn, null) : var.role_arn
  }
  ```

  Validate that the existing-object input is set when `create_<thing>` is false.
- **No existence detection.** Never make a module look up whether something exists and create it otherwise; the caller states it through `create_*`.
- **Data-only modules** are fine when they hide how a value is found, and their outputs match the module that manages the same object, so one can replace the other.
- **Cross-vendor abstraction** only by composition: shared object types as inputs and outputs, one provider-specific module per vendor.

## Create toggles

```hcl
variable "create" {
  description = "Controls whether any resource in this module is created"
  type        = bool
  default     = true
  nullable    = false
}

locals {
  create = var.create
}

resource "aws_lambda_function" "this" {
  count = local.create && var.create_function ? 1 : 0
  # ...
}

resource "aws_lambda_permission" "this" {
  for_each = local.create ? var.allowed_triggers : {}
  # ...
}
```

- Gate data sources too, so a disabled module calls no API and needs no credentials.
- A gate must be provably off when its switch is false. Put the switch in the `count` condition or the `for_each` ternary, not inside map values, and pass `false` (never `null`) to a child's `create`.
- Name toggles for what they create: `create_role`, `create_log_group`. A bool that changes behaviour rather than existence uses another prefix (`enable_`, `use_`, or a positive adjective such as `versioning_enabled`).
- Default `create_*` to `true` for parts most callers need and `false` for opt-in extras.
- Child module calls are gated the same way: pass `create = local.create && var.create_<part>` into submodules that have their own switch, rather than `count` on the module block, when the submodule supports it.
- References to gated resources use `[0]` inside resources that share the gate, and `try(...[0]..., null)` everywhere else.

## Variables

| Rule | Detail |
| --- | --- |
| Order of keys | `description`, `type`, `default`, `nullable`, `sensitive`, `ephemeral`, `deprecated`, `validation` |
| Types | Explicit and narrow: `string`, `set(string)`, `map(object({...}))`. Never `any` or `map(any)` |
| Objects | `optional(<type>, <default>)` for optional attributes |
| Maps vs lists | `map(object)` keyed by stable names for anything that becomes a `for_each` |
| Names | Snake case, positive (`encryption_enabled`, not `disable_encryption`), plural for collections. Reuse the provider argument name when the variable maps to one argument |
| Validation | One `validation` per rule with a specific `error_message`. Cross-variable conditions need Terraform 1.9+ |
| Secrets | `sensitive = true`; prefer `ephemeral = true` (1.10+) for values passed only to write-only arguments or providers |
| Deprecation | `deprecated = "Use x instead"` (1.15+) for one release before removing a variable or output |
| Tags | One `tags` map merged into every taggable resource; provider `default_tags` belong to the root |

Expose a provider argument when a caller could reasonably need a different value. Hard-code only what the module's purpose fixes, in `locals`, and say why in a comment if it is not obvious.

## Outputs

- Name `<type-without-provider>_<attribute>` for the main resource (`iam_role_arn`), adding a role word when there are several (`public_subnet_ids`). Drop `this`.
- Plural names for lists and maps; return maps keyed like the input when the source used `for_each`.
- Declare `type` (1.15+) on outputs whose shape callers depend on.
- Mark outputs `sensitive` only when the value is secret; never output secrets you could avoid outputting.

## Versions and releases

- `required_version = ">= <floor>"` and providers `version = ">= <floor>"`: the lowest versions whose features the module uses. Shared modules set floors only; roots set ceilings. Raise a floor only in a release note.
- Release with semantic versions tags (`v1.4.0`). Breaking interface changes (removed or renamed variables and outputs, changed types, resource address changes without `moved`) are major.
- Every address change ships a `moved` block in the module, kept for at least one major version.
- Keep a CHANGELOG generated from Conventional Commits if the repository uses them.

## Review checklist

- [ ] `create = false` plans zero resources and zero data reads; every `create_*` gates something and is tested.
- [ ] No provider, backend, `terraform_remote_state`, or environment names; inputs injected.
- [ ] Every variable typed, described, validated where constrained; every output described and null-safe.
- [ ] `examples/complete` validates; README regenerated.
- [ ] All checks in [checks.md](checks.md) pass with no new suppressions, or each has a reason.
