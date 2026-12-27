# Checks

Every check fails the run on any finding. Run them locally through pre-commit and again in CI from a clean checkout. Fix the code. Never lower a severity, disable a rule globally, or widen a skip list to get green.

Versions below were current on 2026-12-26; pin them and update them in their own change.

Contents: [Tools](#tools), [Configuration](#configuration), [Shared modules](#shared-modules-extra-strictness), [Suppressing one finding](#suppressing-one-finding), [CI order](#ci-order).

## Tools

| Stage | Tool | Command | Fails on |
| --- | --- | --- | --- |
| Format | `terraform fmt` | `terraform fmt -check -recursive -diff` | Any file fmt would change, including `.tfvars` and `.tftest.hcl` |
| Validate | `terraform validate` | `terraform init -backend=false -input=false` then `terraform validate` in each module, example, and root | Syntax, types, references, provider schema |
| Lint | TFLint 0.66 with `tflint-ruleset-terraform` 0.17 (`preset = "all"`), the provider ruleset, and `tflint-ruleset-best-practices` 0.2 | `tflint --init` then `tflint --recursive --config "$(pwd)/.tflint.hcl" --minimum-failure-severity=notice --format=compact`, from the repository root (`--recursive` ignores the config's `format`) | Unused declarations, undocumented or untyped variables and outputs, unpinned modules, module structure, naming, invalid provider values, and the design rules listed in `SKILL.md` |
| Security | Trivy 0.77 | `trivy config --exit-code 1 --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL .` | Misconfigurations (tfsec's checks now live here) |
| Security and compliance | Checkov 3.4 | `checkov -d . --framework terraform --quiet --compact` | Failed policies, including graph checks across resources |
| Docs | terraform-docs 0.25 | `terraform-docs --config <repo>/.terraform-docs.yml --output-check <module>` for each module | README inputs and outputs out of date. It skips a module whose README or markers are missing; the plugin's `shared_module_readme` rule fails those for shared modules |
| Unit tests | `terraform test` | `set -o pipefail; test -f tests/unit.tftest.hcl && terraform test -filter=tests/unit.tftest.hcl -no-color \| tee test.log && grep -Eq 'Success! [1-9][0-9]* passed, 0 failed' test.log` in each shared module | A missing unit file, zero tests run (an unmatched filter is only a warning), or any failed `run` or assertion. On Windows the filter needs a backslash, `tests\unit.tftest.hcl`; a forward slash matches nothing |
| Lock files | `terraform providers lock` | `terraform providers lock -platform=...`, then `git ls-files --error-unmatch .terraform.lock.hcl` and `test -z "$(git status --porcelain -- .terraform.lock.hcl)"` in roots | A lock file that is missing, untracked, or changed |

A bare `terraform test` also runs `integration.tftest.hcl`, which applies real infrastructure. Run integration tests only in a separate job with sandbox credentials, never in the default gate.

OpenTofu: `tofu fmt`, `tofu validate`, `tofu test`, and `tofu providers lock` take the same flags. In pre-commit, add `--hook-config=--tf-path=tofu` to the `terraform_fmt` and `terraform_validate` hooks.

`.tofu` files: write `.tf` unless code needs OpenTofu-only syntax. Terraform ignores `.tofu` files, OpenTofu reads `x.tofu` in place of `x.tf`, TFLint and Checkov read only `.tf`, and Trivy reads both without replacing one with the other. When a configuration has `.tofu` files, scan what OpenTofu applies: copy the module to a temporary folder, replace each `x.tf` with its `x.tofu` (renamed to `.tf`), run the scanners there, and prove the gate works by planting one known finding in a `.tofu` file once. The best-practices plugin does not see `.tofu` files either, and goes quiet on rules that report something missing when a folder has any, so the staged copy covers it too.

## Configuration

Copy these three files with a shell command; there is no need to read them first. Then make only the edits named here.

- [assets/tflint.hcl](../assets/tflint.hcl) to `.tflint.hcl` at the repository root:
  - Delete the provider plugins (`aws`, `azurerm`, `google`) that the code does not use.
  - Set `shared_modules` and `root_modules` to the repository's folders. The defaults are `modules/*` and `live/*`, `live/*/*`. For a repository that is itself one module, use `shared_modules = ["."]`. Leave `examples/*` out of both: examples need no remote backend.
  - `deep_check = true` on the AWS plugin catches invalid IDs and AMIs but needs read credentials; enable it in CI jobs that have them.
- [assets/pre-commit-config.yaml](../assets/pre-commit-config.yaml) to `.pre-commit-config.yaml`. Keep `--delegate-chdir` on the TFLint hook: without it the hook changes into each folder, so the `shared_modules` and `root_modules` globs match nothing and those rules pass silently.
- [assets/terraform-docs.yml](../assets/terraform-docs.yml) to `.terraform-docs.yml` at the repository root; every module README needs `<!-- BEGIN_TF_DOCS -->` and `<!-- END_TF_DOCS -->` markers.
- Add `.terraform/`, `*.tfstate*`, `*.tfplan`, and `crash.log` to `.gitignore`; commit `.terraform.lock.hcl` in roots only.

## Shared modules: extra strictness

- Prove the `shared_modules` glob matches: rename the module's `create` variable once and confirm that TFLint reports `shared_module_create_variable`, then undo it.
- TFLint `terraform_standard_module_structure`, `terraform_documented_variables`, `terraform_documented_outputs`, and `terraform_unused_required_providers` must pass (all on under `preset = "all"`).
- Run `validate` and TFLint in every `examples/*` folder; they are the module's public contract.
- `terraform test` must include the required tests in [testing.md](testing.md); a module without `tests/` fails review.
- A module release must not lower `required_version` or provider floors below what the code uses: `terraform validate` with the floor versions installed proves it.

## Suppressing one finding

Only at the exact block or line, always with a reason, and reviewed like code:

| Tool | Syntax |
| --- | --- |
| TFLint, including the best-practices plugin | `# tflint-ignore: <rule_name> # <reason>` on the line above |
| Trivy | `#trivy:ignore:<check-id>` on the line above, with a reason in the same comment block |
| Checkov | `#checkov:skip=<CKV_ID>:<reason>` inside the resource block |

Never use a repository-wide skip list for a finding that is fixable in code. Organization-wide policy exceptions go in the tool's config file with a comment naming who accepted them.

## CI order

Run cheap, deterministic stages first and stop at the first failure:

1. Format.
2. `init -backend=false`, validate, TFLint.
3. Trivy, Checkov.
4. terraform-docs check.
5. Unit tests (mocks only, filtered and counted as above).
6. For roots: `terraform init -input=false` with the real backend (the role may read and lock state but not change managed infrastructure), then `plan -out` with that read-only role. Publish only a summary of addresses and actions. Keep the plan file as a restricted, short-lived artifact that only the apply job can read, because it holds every value in clear form. Its `terraform show` text prints every value not marked sensitive, so reviewers who need it get it under the same restriction. Never plan a pull request from a fork with credentials, because planning runs the code in it. `apply` that file only after approval on the protected branch.
7. Integration tests (`command = apply`) in their own job with sandbox credentials, on the protected branch or a schedule.

`pre-commit run --all-files` covers stages 1 to 4 for the `.tf` file set locally and in CI. Run as separate required CI steps: unit tests, plans, and, when any `.tofu` file exists, TFLint, Trivy, and Checkov again on the staged effective OpenTofu copy described above. Pre-commit never scans that copy.
