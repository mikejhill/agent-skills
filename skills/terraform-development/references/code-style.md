# Code style

`terraform fmt` decides layout. These rules cover what it does not.

Contents: [Names](#names), [Files](#files), [Block order](#block-order), [Iteration and conditionals](#iteration-and-conditionals), [Dependencies](#dependencies), [Expressions and locals](#expressions-and-locals), [Version-gated features](#version-gated-features).

## Names

- Snake case for every label and attribute name: lowercase letters, digits, underscores. Hyphens only inside values humans read (resource `name` arguments, DNS names).
- Never repeat the type, fully or partly:

  | Bad | Good |
  | --- | --- |
  | `aws_route_table.public_route_table` | `aws_route_table.public` |
  | `aws_s3_bucket.logs_bucket` | `aws_s3_bucket.logs` |
  | `data.aws_iam_policy_document.assume_role_policy` | `data.aws_iam_policy_document.assume_role` |
  | `module "vpc_module"` | `module "vpc"` |
  | `variable "region_var"`, `output "arn_output"` | `variable "region"`, `output "arn"` |

- `this` when a module has only one resource of that type, or no better general name exists. Otherwise name by role: `public`, `private`, `primary`, `replica`.
- Singular nouns for resource names, plural for collection variables and outputs.
- Data sources that read the caller's context are named `current` (`data.aws_region.current`).

## Files

| File | Holds |
| --- | --- |
| `main.tf` | Locals, data sources, resources, module calls. Split by concern (`iam.tf`, `network.tf`) when it passes a few hundred lines |
| `variables.tf` | All variables (`create` first, then `create_*`, then the rest) |
| `outputs.tf` | All outputs |
| `versions.tf` | The `terraform` block: `required_version`, `required_providers` |
| `providers.tf`, `backend.tf` | Roots only |

Comments use `#`; never `//` or `/* */`.

## Block order

Resources and data sources:

```hcl
resource "aws_lambda_function" "this" {
  count = local.create ? 1 : 0

  function_name = var.name
  role          = local.role_arn

  environment {
    variables = var.environment_variables
  }

  tags = var.tags

  # Logs must exist before the first invocation, or the service creates an unmanaged group.
  depends_on = [aws_cloudwatch_log_group.this]

  lifecycle {
    ignore_changes = [filename]
  }
}
```

1. `count` or `for_each`, then a blank line.
2. `provider` (when not default), then arguments, single-line before nested blocks.
3. `tags`, then a blank line.
4. `depends_on`, then `lifecycle` (including `precondition` and `postcondition`), each after a blank line.

Module calls: `source`, `version`, blank line, `count`/`for_each`, `providers`, then inputs grouped as in the module's `variables.tf`.

## Iteration and conditionals

- `count = <bool> ? 1 : 0` only for create toggles, with a bool variable or local, never `length(x) > 0`.
- `for_each` over a map or set whose keys are known at plan time and stable across edits. Convert a list with a key: `{ for s in var.subnets : s.name => s }`.
- Never key on a value only known after apply (IDs, ARNs). The plan will fail with "Invalid for_each argument".
- `dynamic` blocks only for genuinely repeated nested blocks driven by input; write fixed nested blocks literally. Name the iterator when nesting: `iterator = rule`.
- Use `try()` for optional attributes and gated references, not `element(concat(...))` or `lookup()` with two arguments. Use `one()` for a zero-or-one list.

## Dependencies

- Real cases for `depends_on`: IAM policy propagation, a log group the service would otherwise create, an API that must be enabled first. Put the comment on the line above.
- `depends_on` on a module or data source defers its reads to apply whenever the dependency has pending changes, so the plan shows unknown values. Pass an attribute of the dependency instead.
- A local that prefers a conditional resource's attribute over its parent's (`try(aws_vpc_ipv4_cidr_block_association.this[0].vpc_id, aws_vpc.this[0].id)`) orders deletion without `depends_on`.

## Expressions and locals

- Locals name derived values used more than once or too complex to read inline. Do not wrap a single variable in a local, except the module's `create`.
- No 0.11-style interpolation (`"${var.x}"` as a whole value) and no legacy index syntax (`list.0`).
- `templatefile()` for multi-line policy or config text, or `jsonencode()` / provider policy documents for JSON; avoid heredoc JSON.
- Avoid provisioners and `null_resource`. Use `terraform_data` for trigger-only resources, and a provider resource or an external process for configuration management.

## Version-gated features

Use a feature only when `required_version` allows it.

| Feature | Minimum |
| --- | --- |
| `moved` blocks, `nullable` | 1.1 |
| `optional()` with defaults | 1.3 |
| `import` blocks, `check` blocks | 1.5 |
| `terraform test` | 1.6 |
| `removed` blocks, mock providers | 1.7 |
| Cross-variable validation | 1.9 |
| Ephemeral resources and variables, S3 `use_lockfile` | 1.10 |
| Write-only arguments | 1.11 |
| `const` variables for module sources, `deprecated` variables and outputs, output `type` | 1.15 |
| `import` inside modules, `lifecycle { destroy = false }` | 1.16 |

OpenTofu version numbers differ; check its changelog before using a feature there.
