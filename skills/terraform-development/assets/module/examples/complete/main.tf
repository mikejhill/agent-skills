provider "aws" {
  region = var.region
}

module "role" {
  source = "../.."

  name                    = "example-complete"
  trusted_services        = ["ec2.amazonaws.com"]
  create_instance_profile = true

  policy_arns = {
    ssm = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
  }

  tags = {
    Example = "complete"
  }
}
