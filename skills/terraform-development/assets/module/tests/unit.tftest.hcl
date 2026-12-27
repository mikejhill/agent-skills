mock_provider "aws" {
  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{}"
    }
  }
}

variables {
  name             = "example"
  trusted_services = ["ec2.amazonaws.com"]
  policy_arns = {
    ssm = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
  }
}

run "defaults" {
  command = plan

  assert {
    condition     = length(aws_iam_role.this) == 1 && length(aws_iam_role_policy_attachment.this) == 1
    error_message = "Defaults must create the role and one attachment per policy."
  }

  assert {
    condition     = length(aws_iam_instance_profile.this) == 0
    error_message = "The instance profile is opt-in."
  }
}

run "create_false_creates_nothing" {
  command = plan

  variables {
    create                  = false
    create_instance_profile = true
  }

  assert {
    condition = (
      length(data.aws_iam_policy_document.assume) + length(aws_iam_role.this)
      + length(aws_iam_role_policy_attachment.this) + length(aws_iam_instance_profile.this) == 0
    )
    error_message = "create = false must create and read nothing."
  }

  assert {
    condition     = output.iam_role_arn == null && output.iam_role_name == null && output.iam_instance_profile_arn == null
    error_message = "Outputs must be null when nothing is created."
  }
}

run "create_instance_profile" {
  command = plan

  variables {
    create_instance_profile = true
  }

  assert {
    condition     = length(aws_iam_instance_profile.this) == 1
    error_message = "create_instance_profile = true must create the profile."
  }
}

run "accepts_china_partition_principal" {
  command = plan

  variables {
    trusted_services = ["ec2.amazonaws.com.cn"]
  }

  assert {
    condition     = length(aws_iam_role.this) == 1
    error_message = "China-partition service principals must be accepted."
  }
}

run "rejects_non_service_principal" {
  command = plan

  variables {
    trusted_services = ["arn:aws:iam::123456789012:root"]
  }

  expect_failures = [var.trusted_services]
}

run "rejects_invalid_name" {
  command = plan

  variables {
    name = "not a role name"
  }

  expect_failures = [var.name]
}
