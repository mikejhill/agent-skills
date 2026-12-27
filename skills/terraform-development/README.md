# terraform-development

Terraform standards for both layers: shared modules (libraries) and the root configurations that use them and create resources. Covers OpenTofu too.

## Use

Loads automatically when the agent writes, reviews, or refactors Terraform, or sets up its checks. Examples:

- "Write a reusable module for an S3 bucket with optional replication."
- "Add a Postgres database to our prod stack using the shared module."
- "Set up linting and tests for our Terraform repo."

## Requirements

- Terraform 1.11+ or OpenTofu 1.11+ for the module template.
- For the full check suite: TFLint 0.62+, Trivy, Checkov, terraform-docs, and Python 3.10+. One script, `check.py`, runs them the same way locally and in CI, without state or cloud credentials.

## Results

- Modules: composable, flat, every resource gated by `create` / `create_*` variables, typed and validated inputs, documented outputs, examples, and `terraform test` suites.
- Root configurations: pinned versions, remote state, small blast radius, no secrets in state where avoidable.
- Checks that fail on any formatting, lint, design, security, documentation, or test finding. The design rules come from the [best-practices TFLint plugin](https://github.com/mikejhill/tflint-ruleset-best-practices).

## Security and side effects

- `terraform test` with `command = apply` and example runs create real infrastructure. The skill keeps unit tests on mock providers and never applies without a reviewed plan.
