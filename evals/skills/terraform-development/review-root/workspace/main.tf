terraform {
  backend "local" {}
}

provider "aws" {
  region     = "us-east-1"
  secret_key = "not-a-real-secret"
}

module "vpc_module" {
  source = "terraform-aws-modules/vpc/aws"

  name = "prod"
  cidr = "10.0.0.0/16"
}

resource "aws_instance" "web_instance" {
  count         = length(var.names)
  ami           = "ami-12345678"
  instance_type = "t3.micro"
  subnet_id     = module.vpc_module.private_subnets[0]

  depends_on = [module.vpc_module]
}

variable "names" {
  default = ["a", "b"]
}
