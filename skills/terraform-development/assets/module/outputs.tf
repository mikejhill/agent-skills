output "iam_role_arn" {
  description = "ARN of the role, or null when not created"
  value       = try(aws_iam_role.this[0].arn, null)
}

output "iam_role_name" {
  description = "Name of the role, or null when not created"
  value       = try(aws_iam_role.this[0].name, null)
}

output "iam_instance_profile_arn" {
  description = "ARN of the instance profile, or null when not created"
  value       = try(aws_iam_instance_profile.this[0].arn, null)
}
