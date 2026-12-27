# Example IAM role module

Creates an IAM role that AWS services can assume, with optional managed policy attachments and an instance profile. Set `create = false` to create nothing.

## Usage

```hcl
module "role" {
  source  = "<registry>/<namespace>/iam-role/aws"
  version = "1.0.0"

  name             = "app"
  trusted_services = ["ec2.amazonaws.com"]
}
```

See [examples/complete](examples/complete) for every option.

<!-- BEGIN_TF_DOCS -->
<!-- END_TF_DOCS -->
