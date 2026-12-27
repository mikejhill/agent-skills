output "iam_role_arn" {
  description = "ARN of the example role"
  value       = module.role.iam_role_arn
}

output "iam_instance_profile_arn" {
  description = "ARN of the example instance profile"
  value       = module.role.iam_instance_profile_arn
}
