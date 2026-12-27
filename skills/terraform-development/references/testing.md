# Testing

Use the native framework (`terraform test`, 1.6+; `tofu test`). Reach for Terratest only when a test must drive real infrastructure through steps HCL cannot express.

## Layout

```text
<module>/tests/
├── unit.tftest.hcl          # mock providers, command = plan; runs on every change
└── integration.tftest.hcl   # real providers, command = apply; runs on main or a schedule
```

- Run unit tests with `terraform test -filter=tests/unit.tftest.hcl` (on Windows, `tests\unit.tftest.hcl`: a forward slash there matches no file and runs zero tests, with only a warning). A bare `terraform test` also runs the integration file and creates real infrastructure; run it only where sandbox credentials are meant to be used.
- Tests run from the module root, so the module under test is the root module and its resources are addressed directly (`aws_iam_role.this`).

## Required tests for a shared module

| Test | Asserts |
| --- | --- |
| Defaults | The expected resources exist with the expected key arguments |
| `create = false` | Every `length(<resource>)` and gated data source is 0, and every output is null, or an empty map when it comes from `for_each` |
| Each `create_*` flipped from its default | Only the resources it names appear or disappear |
| Each `validation` | A bad value fails, with `expect_failures = [var.<name>]` |
| Each `for_each` input | Keys map to instances (`aws_x.this["a"]`), and adding a key leaves others untouched |
| Each `precondition` or `postcondition` | The violating input fails, with `expect_failures = [<resource>]` |

Start from `assets/module/tests/unit.tftest.hcl`.

## Plan or apply

- `command = plan` with `mock_provider` for everything decided by inputs. It is free and fast.
- Values computed by the provider (IDs, ARNs, generated names) are unknown at plan. Assert them only with `command = apply`, against mocks (which fill computed attributes with generated or `defaults` values) or real providers.
- Set-type nested blocks cannot be indexed (`rule[0]`). Assert with `alltrue([for r in x.rule : ...])` or `one(...)`.
- Override a single resource or data source in an otherwise real run with `override_resource` / `override_data`, for example to skip an expensive lookup.

## Mock providers

```hcl
mock_provider "aws" {
  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{}"
    }
  }
}
```

- Give `mock_data` defaults for data sources whose attributes the code parses (JSON, lists), because generated mock strings will not parse.
- Use `mock_provider "aws" { alias = "replica" }` for aliased providers the module requires.
- Mocks do not check that the provider would accept the values. Keep provider-facing constraints in `validation` blocks and cover the real API in integration tests.

## Integration tests and examples

- Each `examples/*` folder is a root configuration that must pass `init` and `validate` in every check run.
- Integration tests apply an example (`module { source = "./examples/complete" }` in a `run` block) against a sandbox account, assert on real outputs, and let `terraform test` destroy everything. Tag test resources and give them unique names so leaks are findable and parallel runs do not collide.
- Run integration tests only where real credentials exist (protected branch, schedule), never on untrusted pull requests.

## Root configurations

- Roots are tested by their plan: `terraform plan -detailed-exitcode` in CI, reviewed before apply, plus `check` blocks for live assertions (endpoint reachable, certificate valid) that warn without blocking.
- Policy as code (OPA/Conftest, Sentinel, or Terraform policy) on the JSON plan (`terraform show -json <plan>`) enforces organization rules a linter cannot see, such as allowed regions or instance types.
