# Root configurations

A root configuration is where `plan` and `apply` run. It composes modules, configures providers and state, and holds environment values.

## Layout

```text
<repo>/
├── modules/                    # shared modules kept in this repo, if any
└── live/                       # or environments/
    ├── prod/
    │   ├── network/            # one state per environment x component
    │   │   ├── main.tf         # module calls, few direct resources
    │   │   ├── providers.tf
    │   │   ├── backend.tf
    │   │   ├── versions.tf
    │   │   ├── variables.tf
    │   │   ├── outputs.tf
    │   │   ├── terraform.tfvars
    │   │   └── .terraform.lock.hcl
    │   └── app/
    └── staging/
```

- Separate folders (and states) per environment, not CLI workspaces, when environments differ in credentials, approvals, or shape. Workspaces suit identical, short-lived copies.
- Split state by component when parts have different owners, change rates, or blast radius. Keep tightly coupled resources together. Treat a state above a few hundred resources, or plans over a few minutes, as a reason to split.
- Environments differ only by inputs: the same module versions and calls, different `.tfvars`. Promote a change by moving the same module version from staging to prod.
- `.tfvars` live only in roots and never hold secrets.

## Providers and state

- Configure providers only here. Put shared settings (`region`, `default_tags`, assumed role) in the provider block; use aliases for extra regions or accounts and pass them to modules explicitly.
- Remote state from the start, with locking, encryption, versioning, and restricted access. On S3 use `use_lockfile = true` (1.10+); DynamoDB locking is legacy. Bootstrap the state bucket in its own small root.
- Pass values between states only at true ownership boundaries, through a data source on the real resource or a parameter store. Do not use `terraform_remote_state`: it needs read access to the whole other state, secrets included, and ties both sides to its layout.
- `prevent_destroy = true` on stateful resources whose loss is unrecoverable: databases, state buckets, KMS keys. A plan that would destroy or replace them then fails, but only while the block stays in the configuration: deleting the block deletes the protection too, and destroys the object. Also turn on the provider's own deletion protection where it exists. `destroy = false` is not the same: Terraform forgets the object and leaves it running unmanaged.

## Versions

| Item | Constraint |
| --- | --- |
| Terraform | `required_version = "~> 1.17.0"` (pin the minor of the runtime the root uses; OpenTofu numbers differ) |
| Providers | `version = "~> 6.12"` (pin the major, floor the minor), plus the committed `.terraform.lock.hcl` |
| Registry modules | Exact: `version = "5.4.1"` |
| Git modules | `?ref=<tag or commit SHA>`; prefer a SHA for third-party sources |

- Commit `.terraform.lock.hcl` with hashes for every platform that runs Terraform: `terraform providers lock -platform=linux_amd64 -platform=darwin_arm64 -platform=windows_amd64`.
- Upgrade Terraform, providers, and modules in their own changes, separate from functional changes, and read the upgrade guides.

## Calling modules

- Call a module with `count` or `for_each` only to create several instances; to disable one, set its `create = false` input. On a deployed module, that destroys everything in it: show the plan and get the user's go-ahead first.
- Pass every input the module needs; do not rely on module defaults for values that differ between environments.
- Wire modules through outputs (`module.network.private_subnet_ids`), never with `depends_on` on the module block.
- Keep few direct resources in a root. Several related resources repeated across roots belong in a module.

## Refactoring and adoption

| Change | Use |
| --- | --- |
| Rename or move a resource or module call | `moved { from = ..., to = ... }` |
| Bring existing infrastructure under management | `import { to = ..., id = ... }` (1.5+), with `terraform plan -generate-config-out=generated.tf` to draft code |
| Stop managing without destroying | `removed { from = ...  lifecycle { destroy = false } }` (1.7+) |
| Switch `count` to `for_each` | One `moved` block per instance (`aws_x.this[0]` to `aws_x.this["a"]`) |

The plan after a refactor must show no destroy or create for moved objects. Remove `moved`, `import`, and `removed` blocks from a root after every environment has applied them.

## Plan and apply safety

- Every change gets `terraform plan -out=<file>` and a review of the plan before `terraform apply <file>`. Apply the reviewed file; never re-plan in the apply step.
- A saved plan file holds every sensitive value in clear form, including those the terminal shows as `(sensitive value)`. Keep it in restricted, short-lived storage that only the apply job can read.
- The plan's text output (`terraform show <file>`) redacts only values the configuration or provider marks sensitive; anything unmarked prints in clear. Give it only to reviewers who may see those values, and post everywhere else only a summary of addresses and actions (`terraform show -json <file> | jq -r '.resource_changes[] | "\(.change.actions | join(",")) \(.address)"'`).
- `-auto-approve` only in automation that applies a reviewed plan file.
- Never run `apply` or `destroy` for the user without their explicit go-ahead. For a destroy, run `terraform plan -destroy -out=<file>` first and show every resource it deletes.
- Avoid `-target` except to recover from an incident; it hides dependencies and leaves state inconsistent with code.
- Watch plans for replacements (`-/+`, `+/-`) of stateful resources (databases, buckets, volumes). Stop and ask when one appears: `create_before_destroy` does not carry the data over. Use it only for stateless resources whose two copies can exist side by side.
- Check drift on a schedule with `terraform plan -refresh-only -detailed-exitcode`: exit 2 means real infrastructure differs from state. A normal plan's exit 2 also counts committed but unapplied changes, so do not report it as drift.

## Secrets

- Read secrets with an ephemeral resource (1.10+, for example `ephemeral "aws_secretsmanager_secret_version"`) or an `ephemeral = true` variable supplied from outside, and pass them only to write-only arguments (`password_wo`, 1.11+), provider configuration, or other ephemeral contexts. Then neither the source nor the destination reaches state.
- An ordinary data source that reads a secret stores the value in state, even when only a write-only argument uses it. `*_wo` protects the destination, not the read.
- Where a secret must reach state, protect the state as a secret: encrypted backend, least-privilege access, no local copies. On OpenTofu (1.7+), also turn on its client-side state and plan encryption (`terraform { encryption { ... } }`) with a key from a KMS, so the backend never holds the clear text.
- Never commit credentials; provider authentication comes from the environment (OIDC in CI, SSO or profiles locally).
