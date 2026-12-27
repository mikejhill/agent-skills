provider "aws" {
  region = var.region
}

data "aws_partition" "current" {}

module "role" {
  source = "../.."

  name                    = "example-complete"
  trusted_services        = ["ec2.amazonaws.com"]
  create_instance_profile = true

  policy_arns = {
    ssm = "arn:${data.aws_partition.current.partition}:iam::aws:policy/AmazonSSMManagedInstanceCore"
  }

  tags = {
    Example = "complete"
  }
}
