"""Tests for scripts/check_terraform.py. Run: python3 -m unittest discover -s tests"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import textwrap
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_terraform  # noqa: E402

SHARED_OK = """
variable "create" {
  description = "Controls whether resources are created"
  type        = bool
  default     = true
  nullable    = false
}

variable "create_policy" {
  description = "Controls whether the policy is created"
  type        = bool
  default     = true
  nullable    = false
}

locals {
  create = var.create
}

data "aws_partition" "current" {
  count = local.create ? 1 : 0
}

resource "aws_iam_role" "this" {
  count = local.create ? 1 : 0

  name = "x-${data.aws_partition.current[0].partition}"
}

resource "aws_iam_role_policy" "this" {
  count = local.create && var.create_policy ? 1 : 0

  role = aws_iam_role.this[0].id
}

module "label" {
  source  = "example/label/null"
  version = "1.0.0"

  for_each = local.create ? toset(["a"]) : toset([])
}

module "part" {
  source = "./modules/part"

  create = local.create && var.create_policy
}
"""


class CheckTerraformTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, rel: str, text: str) -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(text), encoding="utf-8")
        if rel.startswith("mod/"):  # shared modules need the terraform-docs README
            (p.parent / "README.md").write_text("# M\n\n<!-- BEGIN_TF_DOCS -->\n<!-- END_TF_DOCS -->\n",
                                                encoding="utf-8")
        return p.parent

    def rules(self, dirs: list[Path], shared: list[Path] | None = None) -> list[tuple[str, int]]:
        return [(f.rule, f.line) for f in check_terraform.run(dirs, shared or [], recursive=False)]

    # ------------------------------------------------------------ depends_on

    def test_redundant_direct_reference(self) -> None:
        d = self.write("m/main.tf", """
            resource "aws_iam_role" "lambda" {
              name = "r"
            }

            resource "aws_lambda_function" "this" {
              role = aws_iam_role.lambda.arn

              # Role must exist first.
              depends_on = [aws_iam_role.lambda]
            }
            """)
        self.assertEqual(self.rules([d]), [("redundant-depends-on", 10)])

    def test_redundant_through_local_and_chain(self) -> None:
        d = self.write("m/main.tf", """
            resource "aws_s3_bucket" "logs" {}

            resource "aws_s3_bucket_policy" "logs" {
              bucket = aws_s3_bucket.logs.id
            }

            locals {
              policy_id = aws_s3_bucket_policy.logs.id
            }

            resource "null_resource" "after" {
              triggers = { p = local.policy_id }
              # Bucket must exist.
              depends_on = [aws_s3_bucket.logs]
            }
            """)
        self.assertEqual(self.rules([d]), [("redundant-depends-on", 15)])

    def test_needed_depends_on_with_comment_passes(self) -> None:
        d = self.write("m/main.tf", """
            resource "aws_iam_role_policy" "this" {
              role = "r"
            }

            resource "aws_lambda_function" "this" {
              role = "r"

              # The function assumes the role at create time, so the inline policy must exist first.
              depends_on = [aws_iam_role_policy.this]
            }
            """)
        self.assertEqual(self.rules([d]), [])

    def test_unexplained_depends_on(self) -> None:
        d = self.write("m/main.tf", """
            resource "aws_iam_role_policy" "this" {}

            resource "aws_lambda_function" "this" {
              depends_on = [aws_iam_role_policy.this]
            }
            """)
        self.assertEqual(self.rules([d]), [("unexplained-depends-on", 5)])

    def test_module_output_reference_does_not_make_module_depends_on_redundant(self) -> None:
        d = self.write("m/main.tf", """
            module "network" {
              source = "./network"
            }

            module "cluster" {
              source    = "./cluster"
              subnet_id = module.network.subnet_id
              # Needs the whole network, including routes, not only the subnet output.
              depends_on = [module.network]
            }
            """)
        self.assertEqual(self.rules([d]), [("module-depends-on", 10)])

    def test_reference_inside_string_literal_is_ignored(self) -> None:
        d = self.write("m/main.tf", """
            resource "aws_iam_role" "this" {}

            resource "aws_lambda_function" "this" {
              description = "uses aws_iam_role.this"
              # Role first.
              depends_on = [aws_iam_role.this]
            }
            """)
        self.assertEqual(self.rules([d]), [])

    def test_reference_inside_interpolation_and_heredoc_counts(self) -> None:
        d = self.write("m/main.tf", """
            resource "aws_iam_role" "this" {}

            resource "aws_iam_policy" "this" {
              policy = <<-EOT
                {"Resource": "${aws_iam_role.this.arn}", "x": "}"}
              EOT
              # Role first.
              depends_on = [aws_iam_role.this]
            }
            """)
        self.assertEqual(self.rules([d]), [("redundant-depends-on", 9)])

    def test_suppression_with_reason(self) -> None:
        d = self.write("m/main.tf", """
            resource "aws_iam_role" "lambda" {}

            resource "aws_lambda_function" "this" {
              role = aws_iam_role.lambda.arn
              # Kept for readers of the SAM metadata.
              # tfcheck:ignore=redundant-depends-on documented for SAM CLI
              depends_on = [aws_iam_role.lambda]
            }
            """)
        self.assertEqual(self.rules([d]), [])

    def test_suppression_without_reason_or_unknown_rule(self) -> None:
        d = self.write("m/main.tf", """
            # tfcheck:ignore=type-in-name
            resource "aws_s3_bucket" "bucket" {}

            # tfcheck:ignore=no-such-rule because
            resource "aws_s3_bucket" "this" {}
            """)
        self.assertEqual(self.rules([d]), [("bad-suppression", 2), ("bad-suppression", 5)])

    # ------------------------------------------------------------ names and count

    def test_type_in_name(self) -> None:
        d = self.write("m/main.tf", """
            resource "aws_s3_bucket" "logs_bucket" {}
            resource "aws_route_table" "public" {}
            data "aws_iam_policy_document" "assume_role" {}
            data "aws_iam_policy_document" "policies" {}
            module "vpc_module" {
              source = "./vpc"
            }
            variable "environment_variables" {
              type = map(string)
            }
            variable "name_var" {
              type = string
            }
            output "id_output" {
              value = 1
            }
            """)
        self.assertEqual(self.rules([d]), [
            ("type-in-name", 2), ("type-in-name", 5), ("type-in-name", 6),
            ("type-in-name", 12), ("type-in-name", 15)])

    def test_count_over_collection(self) -> None:
        d = self.write("m/main.tf", """
            variable "names" {
              type = list(string)
            }

            resource "aws_s3_bucket" "this" {
              count  = length(var.names)
              bucket = var.names[count.index]
            }
            """)
        self.assertEqual(self.rules([d]), [("count-over-collection", 7)])

    # ------------------------------------------------------------ shared modules

    def test_shared_module_passes(self) -> None:
        d = self.write("mod/main.tf", SHARED_OK)
        self.assertEqual(self.rules([], [d]), [])

    def test_shared_module_failures(self) -> None:
        d = self.write("mod/main.tf", """
            variable "create" {
              type    = string
              default = "yes"
            }

            variable "create_extra" {
              type    = bool
              default = false
            }

            variable "create_mode" {
              type = string
            }

            provider "aws" {
              region = "us-east-1"
            }

            terraform {
              backend "s3" {}
            }

            resource "aws_s3_bucket" "this" {}

            resource "aws_s3_object" "this" {
              count = var.create ? 1 : 0
            }
            """)
        self.assertEqual(self.rules([], [d]), [
            ("create-variable", 2), ("create-flag-unused", 7), ("create-flag-unused", 12),
            ("provider-in-module", 16), ("backend-in-module", 21), ("create-gate", 24)])

    def test_missing_create_variable(self) -> None:
        d = self.write("mod/main.tf", 'resource "aws_s3_bucket" "this" {}\n')
        self.assertEqual(self.rules([], [d]), [("create-variable", 0), ("create-gate", 1)])

    def test_root_config_skips_shared_rules(self) -> None:
        d = self.write("root/main.tf", 'provider "aws" {}\nresource "aws_s3_bucket" "this" {}\n')
        self.assertEqual(self.rules([d]), [])

    def test_attribute_does_not_absorb_following_nested_block(self) -> None:
        d = self.write("mod/main.tf", SHARED_OK + """
            resource "aws_s3_bucket" "extra" {
              count = 1

              lifecycle {
                precondition {
                  condition     = var.create
                  error_message = "x"
                }
              }
            }
            """)
        self.assertIn(("create-gate", 49), self.rules([], [d]))

    def test_gate_must_disable_when_create_false(self) -> None:
        d = self.write("mod/main.tf", SHARED_OK + """
            variable "create_extra" {
              type    = bool
              default = false
            }

            locals {
              create_extra = local.create && var.create_extra
            }

            resource "aws_s3_bucket" "either" {
              count = var.create || var.create_extra ? 1 : 0
            }

            resource "aws_s3_bucket" "negated" {
              count = !var.create ? 1 : 0
            }

            resource "aws_s3_bucket" "via_local" {
              count = (local.create_extra) ? 1 : 0
            }

            resource "aws_s3_bucket" "wrong_branch" {
              for_each = local.create ? {} : var.names
            }

            resource "aws_s3_bucket" "nested" {
              for_each = local.create ? (var.create_extra ? var.names : {}) : {}
            }

            variable "names" {
              type = map(string)
            }
            """)
        gates = [line for rule, line in self.rules([], [d]) if rule == "create-gate"]
        self.assertEqual(gates, [58, 62, 70])  # either, negated, wrong_branch

    def test_optional_flag_must_control_existence(self) -> None:
        d = self.write("mod/main.tf", SHARED_OK + """
            variable "create_extra" {
              type    = bool
              default = false
            }

            resource "aws_s3_bucket" "extra" {
              for_each = var.create ? { extra = var.create_extra } : {}
            }
            """)
        self.assertEqual(self.rules([], [d]), [("create-flag-unused", 49)])

    def test_null_child_create_is_not_disabled(self) -> None:
        d = self.write("mod/main.tf", SHARED_OK + """
            module "child" {
              source = "./child"
              create = var.create ? true : null
            }
            """)
        self.assertEqual(self.rules([], [d]), [("create-gate", 49)])

    def test_shared_module_needs_docs_readme(self) -> None:
        d = self.write("lib/main.tf", SHARED_OK)
        found = check_terraform.run([], [d], recursive=False)
        self.assertEqual([(Path(f.path).name, f.rule) for f in found], [("README.md", "module-readme")])

    def test_comment_above_next_attribute_does_not_explain_depends_on(self) -> None:
        d = self.write("m/main.tf", """
            resource "aws_iam_role_policy" "this" {}

            resource "aws_lambda_function" "this" {
              depends_on = [aws_iam_role_policy.this]
              # About the lifecycle below.
              timeout = 3
            }
            """)
        self.assertEqual(self.rules([d]), [("unexplained-depends-on", 5)])

    def test_secondary_resource_needs_its_own_toggle(self) -> None:
        d = self.write("mod/main.tf", SHARED_OK + """
            resource "aws_sqs_queue" "this" {
              count = local.create ? 1 : 0
            }

            resource "aws_sqs_queue" "dead_letter" {
              count = local.create ? 1 : 0
            }
            """)
        self.assertEqual(self.rules([], [d]), [("create-secondary-toggle", 53)])

    def test_iterator_named_local_shadows_locals(self) -> None:
        d = self.write("m/main.tf", """
            resource "terraform_data" "a" {}

            locals {
              marker = terraform_data.a.id
            }

            resource "aws_s3_bucket" "this" {
              tags = { for local in var.items : local.marker => 1 }
              # Must wait for the marker.
              depends_on = [terraform_data.a]
            }
            """)
        self.assertEqual(self.rules([d]), [])

    def test_override_and_hidden_files_are_skipped(self) -> None:
        self.write("m/main.tf", """
            resource "aws_iam_role_policy" "this" {}

            resource "aws_lambda_function" "this" {
              # Policy must exist before the function assumes the role.
              depends_on = [aws_iam_role_policy.this]
            }
            """)
        self.write("m/override.tf", 'resource "aws_lambda_function" "this" {\n  timeout = 9\n}\n')
        d = self.write("m/.backup.tf", 'resource "aws_s3_bucket" "x_bucket" {}\n')
        self.assertEqual(self.rules([d]), [])

    def test_create_must_be_non_nullable(self) -> None:
        d = self.write("mod/main.tf", SHARED_OK.replace("  nullable    = false\n}\n\nvariable \"create_policy\"",
                                                        "}\n\nvariable \"create_policy\"", 1))
        self.assertEqual(self.rules([], [d]), [("create-variable", 2)])

    def test_count_rule_ignores_locals_named_count(self) -> None:
        d = self.write("m/main.tf", """
            variable "names" {
              type = list(string)
            }

            locals {
              count = length(var.names)
            }
            """)
        self.assertEqual(self.rules([d]), [])

    def test_for_expression_variables_are_not_references(self) -> None:
        d = self.write("m/main.tf", """
            resource "terraform_data" "a" {}

            resource "aws_s3_bucket" "this" {
              tags = { for terraform_data in var.items : terraform_data.a => 1 }
              # Must wait for the marker.
              depends_on = [terraform_data.a]
            }
            """)
        self.assertEqual(self.rules([d]), [])

    def test_tofu_and_tf_selection_per_runtime(self) -> None:
        self.write("m/main.tf", 'resource "aws_s3_bucket" "logs_bucket" {}\n')
        d = self.write("m/main.tofu", 'resource "aws_s3_bucket" "logs" {}\n')
        self.write("m/extra.tofu", 'resource "aws_s3_bucket" "x_bucket" {}\n')

        def names(runtime: str) -> list[str]:
            return [Path(f.path).name for f in check_terraform.run([d], [], recursive=False, runtime=runtime)]

        self.assertEqual(names("opentofu"), ["extra.tofu"])
        self.assertEqual(names("terraform"), ["main.tf"])
        self.assertEqual(names("both"), ["extra.tofu", "main.tf"])

    # ------------------------------------------------------------ CLI

    def test_cli_recursive_json_and_exit_codes(self) -> None:
        self.write("repo/modules/a/main.tf", 'resource "aws_s3_bucket" "a_bucket" {}\n')
        self.write("repo/.terraform/modules/x/main.tf", 'resource "aws_s3_bucket" "x_bucket" {}\n')
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = check_terraform.main(["--recursive", "--json", str(self.root / "repo")])
        self.assertEqual(code, 1)
        found = json.loads(out.getvalue())
        self.assertEqual([f["rule"] for f in found], ["type-in-name"])
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(check_terraform.main([str(self.root / "missing")]), 2)
            self.assertEqual(check_terraform.main(["--list-rules"]), 0)


if __name__ == "__main__":
    unittest.main()
