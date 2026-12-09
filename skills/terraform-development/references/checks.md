# Checks

Every check fails the run on any finding. Run them locally through pre-commit and again in CI from a clean checkout. Fix the code. Never lower a severity, disable a rule globally, or widen a skip list to get green.

Versions below were current on 2026-12-09; pin them and update them in their own change.

## Tools

| Stage | Tool | Command | Fails on |
| --- | --- | --- | --- |
| Format | `terraform fmt` | `terraform fmt -check -recursive -diff` | Any file fmt would change, including `.tfvars` and `.tftest.hcl` |
| Validate | `terraform validate` | `terraform init -backend=false -input=false` then `terraform validate` in each module, example, and root | Syntax, types, references, provider schema |
| Lint | TFLint 0.66 with `tflint-ruleset-terraform` 0.17 (`preset = "all"`) and the provider ruleset | `tflint --init` then `tflint --recursive --config "$(pwd)/.tflint.hcl" --minimum-failure-severity=notice` | Every rule, including unused declarations, undocumented or untyped variables and outputs, unpinned modules, standard module structure, naming, invalid provider values |
| Custom rules | `check_terraform.py` from this skill, copied into the repo | `python3 tools/check_terraform.py --recursive --shared <module>... .` | `depends_on` necessity, type in names, `count` over collections, create toggles, providers or backends in shared modules |
| Security | Trivy 0.77 | `trivy config --exit-code 1 --severity LOW,MEDIUM,HIGH,CRITICAL .` | Misconfigurations (tfsec's checks now live here) |
| Security and compliance | Checkov 3.4 | `checkov -d . --framework terraform --quiet --compact` | Failed policies, including graph checks across resources |
| Docs | terraform-docs 0.25 | `terraform-docs --config <repo>/.terraform-docs.yml --output-check <module>` for each module | README inputs and outputs out of date. It skips a module whose README or markers are missing; the custom checker's `module-readme` rule fails those |
| Unit tests | `terraform test` | `test -f tests/unit.tftest.hcl && terraform test -filter=tests/unit.tftest.hcl -no-color \| tee test.log && grep -Eq 'Success! [1-9][0-9]* passed, 0 failed' test.log` in each shared module | A missing unit file, zero tests run (an unmatched filter is only a warning), or any failed `run` or assertion |
| Lock files | `terraform providers lock` | `terraform providers lock -platform=...`, then `git ls-files --error-unmatch .terraform.lock.hcl` and `test -z "$(git status --porcelain -- .terraform.lock.hcl)"` in roots | A lock file that is missing, untracked, or changed |

A bare `terraform test` also runs `integration.tftest.hcl`, which applies real infrastructure. Run integration tests only in a separate job with sandbox credentials, never in the default gate.

OpenTofu: `tofu fmt`, `tofu validate`, `tofu test`, and `tofu providers lock` take the same flags.

`.tofu` files: write `.tf` unless code needs OpenTofu-only syntax. Terraform ignores `.tofu` files, OpenTofu reads `x.tofu` in place of `x.tf`, and TFLint, Trivy, and Checkov read only `.tf`. When a configuration has `.tofu` files, scan what OpenTofu applies: copy the module to a temporary folder, replace each `x.tf` with its `x.tofu` (renamed to `.tf`), run the scanners there, and prove the gate works by planting one known finding in a `.tofu` file once. The custom checker reads both file sets itself (`--runtime` selects one).

## Configuration

- [assets/tflint.hcl](../assets/tflint.hcl): copy to `.tflint.hcl` at the repository root. Keep only the provider plugins in use. `deep_check = true` on the AWS plugin catches invalid IDs and AMIs but needs read credentials; enable it in CI jobs that have them.
- [assets/pre-commit-config.yaml](../assets/pre-commit-config.yaml): copy to `.pre-commit-config.yaml`. Edit the `--shared` list of the custom hook to name every shared module folder.
- [assets/terraform-docs.yml](../assets/terraform-docs.yml): copy once to `.terraform-docs.yml` at the repository root; every module README needs `<!-- BEGIN_TF_DOCS -->` and `<!-- END_TF_DOCS -->` markers.
- Add `.terraform/`, `*.tfstate*`, `*.tfplan`, and `crash.log` to `.gitignore`; commit `.terraform.lock.hcl` in roots only.

## Shared modules: extra strictness

- Run the custom checker with `--shared <module>` so the create-toggle and no-provider rules apply.
- TFLint `terraform_standard_module_structure`, `terraform_documented_variables`, `terraform_documented_outputs`, and `terraform_unused_required_providers` must pass (all on under `preset = "all"`).
- Run `validate` and TFLint in every `examples/*` folder; they are the module's public contract.
- `terraform test` must include the required tests in [testing.md](testing.md); a module without `tests/` fails review.
- A module release must not lower `required_version` or provider floors below what the code uses: `terraform validate` with the floor versions installed proves it.

## Suppressing one finding

Only at the exact block or line, always with a reason, and reviewed like code:

| Tool | Syntax |
| --- | --- |
| TFLint | `# tflint-ignore: <rule_name> # <reason>` on the line above |
| Trivy | `#trivy:ignore:<check-id>` on the line above, with a reason in the same comment block |
| Checkov | `#checkov:skip=<CKV_ID>:<reason>` inside the resource block |
| Custom checker | `# tfcheck:ignore=<rule> <reason>` on the line above the block or attribute |

Never use a repository-wide skip list for a finding that is fixable in code. Organization-wide policy exceptions go in the tool's config file with a comment naming who accepted them.

## CI order

Run cheap, deterministic stages first and stop at the first failure:

1. Format, then custom checker (no init needed).
2. `init -backend=false`, validate, TFLint.
3. Trivy, Checkov.
4. terraform-docs check.
5. Unit tests (mocks only, filtered and counted as above).
6. For roots: `terraform init -input=false` with the real backend (the role may read and lock state but not change managed infrastructure), then `plan -out` with that read-only role. Publish the redacted `terraform show` text for review; keep the plan file itself as a restricted, short-lived artifact for the apply job, because it contains sensitive values in clear form. `apply` that file only after approval on the protected branch.
7. Integration tests (`command = apply`) in their own job with sandbox credentials, on the protected branch or a schedule.

`pre-commit run --all-files` covers stages 1 to 4 for the `.tf` file set locally and in CI. Run as separate required CI steps: unit tests, plans, and, when any `.tofu` file exists, TFLint, Trivy, and Checkov again on the staged effective OpenTofu copy described above. Pre-commit never scans that copy.
