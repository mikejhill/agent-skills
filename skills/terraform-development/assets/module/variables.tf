variable "create" {
  description = "Controls whether any resource in this module is created"
  type        = bool
  default     = true
  nullable    = false
}

variable "create_instance_profile" {
  description = "Controls whether an instance profile is created for the role"
  type        = bool
  default     = false
  nullable    = false
}

variable "name" {
  description = "Name of the IAM role"
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9+=,.@_-]{1,64}$", var.name))
    error_message = "name must be 1-64 characters of letters, digits, and +=,.@_-."
  }
}

variable "trusted_services" {
  description = "AWS service principals allowed to assume the role, such as ec2.amazonaws.com"
  type        = set(string)
  nullable    = false

  validation {
    condition     = length(var.trusted_services) > 0 && alltrue([for s in var.trusted_services : can(regex("\\.amazonaws\\.com(\\.cn)?$", s))])
    error_message = "trusted_services needs at least one service principal ending in .amazonaws.com or .amazonaws.com.cn."
  }
}

variable "policy_arns" {
  description = "Managed policies to attach, keyed by a stable name"
  type        = map(string)
  default     = {}
  nullable    = false
}

variable "tags" {
  description = "Tags added to every resource"
  type        = map(string)
  default     = {}
  nullable    = false
}
