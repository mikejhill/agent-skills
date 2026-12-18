# Strict TFLint config. Copy to the repository root as .tflint.hcl and run:
#   tflint --init
#   tflint --recursive --config "$(pwd)/.tflint.hcl" --minimum-failure-severity=notice

config {
  call_module_type = "local"
  format           = "compact"
}

plugin "terraform" {
  enabled = true
  preset  = "all"
}

# Keep one provider plugin per provider the code uses; delete the others.
plugin "aws" {
  enabled    = true
  version    = "0.50.0"
  source     = "github.com/terraform-linters/tflint-ruleset-aws"
  deep_check = false # true calls AWS APIs and needs credentials
}

plugin "azurerm" {
  enabled = true
  version = "0.33.0"
  source  = "github.com/terraform-linters/tflint-ruleset-azurerm"
}

plugin "google" {
  enabled = true
  version = "0.41.0"
  source  = "github.com/terraform-linters/tflint-ruleset-google"
}

rule "terraform_naming_convention" {
  enabled = true
  format  = "snake_case"
}

# Root configurations pin registry modules exactly; shared modules use the same rule.
rule "terraform_module_version" {
  enabled = true
  exact   = true
}
