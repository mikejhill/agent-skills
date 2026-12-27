# Checks

Every check fails the run on any finding. One script, [assets/check.py](../assets/check.py), defines how each check runs. People and agents run it locally on demand, and CI runs the same script from a clean checkout, so the two cannot drift apart. CI is the gate; a local run is a preview of it. Fix the code. Never lower a severity, disable a rule globally, or widen a skip list to get green.

Versions below were current on 2026-12-26; pin them and update them in their own change.

Contents: [Running the checks](#running-the-checks), [Tools](#tools), [Configuration](#configuration), [Shared modules](#shared-modules-extra-strictness), [Suppressing one finding](#suppressing-one-finding), [CI order](#ci-order).

## Running the checks

```bash
python scripts/check.py              # every check
python scripts/check.py fmt tflint   # only these, for a quick look while editing
```

- No check reads state, contacts a backend, or needs a cloud account. `init` runs with `-backend=false`, unit tests use mock providers, and TFLint's `deep_check` stays off. Only downloads need the network; private module sources also need access to their registry or Git host.
- The checks run in a temporary copy of the files that Git tracks or would add. They see uncommitted edits, but not ignored files or local state, and they change nothing in the repository.
- Providers are kept in `TF_PLUGIN_CACHE_DIR`, by default `~/.terraform.d/plugin-cache`, so later runs are faster. Cache that folder in CI. TFLint keeps its plugins in `~/.tflint.d`, and Trivy its checks in its own cache folder.
- A check whose tool is missing reports `NOT RUN` and the script exits 2. Say so when you deliver; it is not a pass.
- Anything that needs state or credentials runs only in CI: plans, drift checks, integration tests, and TFLint with `deep_check`.
- If the repository already has one command for its checks (a Makefile target, a task runner), put the missing checks there instead of adding a second entry point.
- Do not add commit hooks for these checks unless the user asks.

## Tools

The script runs these commands. The names in the first column are the ones it takes.

| Check | Tool | Command | Fails on |
| --- | --- | --- | --- |
| `fmt` | `terraform fmt` | `terraform fmt -check -recursive`, with `-diff` where a `diff` command exists | Any file fmt would change, including `.tfvars` and `.tftest.hcl` |
| `validate` | `terraform validate` | `terraform init -backend=false -input=false` (plus `-lockfile=readonly` where a lock file is committed) then `terraform validate` in each module, example, and root | Syntax, types, references, provider schema. A module with `configuration_aliases` cannot be validated alone, so a root, example, or parent module here must call it and pass the providers |
| `tflint` | TFLint 0.66 with `tflint-ruleset-terraform` 0.17 (`preset = "all"`), the provider ruleset, and `tflint-ruleset-best-practices` 0.2 | `tflint --init` then `tflint --recursive --config "$(pwd)/.tflint.hcl" --minimum-failure-severity=notice --format=compact`, from the repository root (`--recursive` ignores the config's `format`) | Unused declarations, undocumented or untyped variables and outputs, unpinned modules, module structure, naming, invalid provider values, and the design rules listed in `SKILL.md` |
| `trivy` | Trivy 0.77 | `trivy config --exit-code 1 --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL .` | Misconfigurations (tfsec's checks now live here) |
| `checkov` | Checkov 3.4 | `checkov -d . --framework terraform --quiet --compact` | Failed policies, including graph checks across resources |
| `docs` | terraform-docs 0.25 | `terraform-docs --config <repo>/.terraform-docs.yml --output-check <module>` for each module | README inputs and outputs out of date. It skips a module whose README or markers are missing; the plugin's `shared_module_readme` rule fails those for shared modules |
| `test` | `terraform test` | `terraform test -filter=tests/unit.tftest.hcl` for each `tests/unit*.tftest.hcl` | A shared module (by the `shared_modules` globs) without unit tests, any failed `run` or assertion, and zero tests run (an unmatched filter is only a warning). On Windows the filter needs a backslash, which the script handles |
| `lock` | Git | `git ls-files --error-unmatch .terraform.lock.hcl` in each folder with a backend; `validate` then uses the file read-only | A lock file that is missing, not committed, or does not fit the version constraints |

A bare `terraform test` also runs `integration.tftest.hcl`, which applies real infrastructure. Run integration tests only in a separate job with sandbox credentials, never in the default gate.

OpenTofu: `tofu` takes the same commands and flags. The script uses it when Terraform is not installed, or when `TF_BINARY=tofu` is set. With `.tofu` files and Terraform, it reports `NOT RUN`.

`.tofu` files: write `.tf` unless code needs OpenTofu-only syntax. Terraform ignores `.tofu` files, OpenTofu reads `x.tofu` in place of `x.tf`, TFLint and Checkov read only `.tf`, and Trivy reads both without replacing one with the other. When a configuration has `.tofu` files, scan what OpenTofu applies: copy the module to a temporary folder, replace each `x.tf` with its `x.tofu` (renamed to `.tf`), run the scanners there, and prove the gate works by planting one known finding in a `.tofu` file once. The best-practices plugin does not see `.tofu` files either, and goes quiet on rules that report something missing when a folder has any, so the staged copy covers it too.

## Configuration

Copy these files with a shell command; there is no need to read them first. Then make only the edits named here.

- [assets/check.py](../assets/check.py) to `scripts/check.py`. It needs Python 3.10+ and nothing else. It treats the folder above its own as the repository root.
- [assets/tflint.hcl](../assets/tflint.hcl) to `.tflint.hcl` at the repository root:
  - Delete the provider plugins (`aws`, `azurerm`, `google`) that the code does not use.
  - Set `shared_modules` and `root_modules` to the repository's folders. The defaults are `modules/*` and `live/*`, `live/*/*`. For a repository that is itself one module, use `shared_modules = ["."]`. Leave `examples/*` out of both: examples need no remote backend.
  - `deep_check = true` on the AWS plugin catches invalid IDs and AMIs but needs read credentials; leave it off here and turn it on in a separate CI job that has them.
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

Install the pinned tools, then run the script once per check, each as its own named step, on every pull request: `python scripts/check.py fmt`, then `lock`, `validate`, `tflint`, `trivy`, `checkov`, `docs`, and `test`. A failed step then names the tool. These steps need no secrets, so they are safe for pull requests from forks.

After them, in separate jobs, with credentials only for 3 and 4:

1. When any `.tofu` file exists, TFLint, Trivy, and Checkov again on the staged copy described above. The script does not scan that copy.
2. When a lock file or provider constraint changes, `terraform providers lock -platform=...` for each platform in use, then `git diff --exit-code`: it fails when hashes for a platform are missing. It downloads every provider once per platform, so it is not part of the script.
3. For roots: `terraform init -input=false` with the real backend (the role may read and lock state but not change managed infrastructure), then `plan -out` with that read-only role. Publish only a summary of addresses and actions. Keep the plan file as a restricted, short-lived artifact that only the apply job can read, because it holds every value in clear form. Its `terraform show` text prints every value not marked sensitive, so reviewers who need it get it under the same restriction. Never plan a pull request from a fork with credentials, because planning runs the code in it. `apply` that file only after approval on the protected branch.
4. Integration tests (`command = apply`) in their own job with sandbox credentials, on the protected branch or a schedule.
