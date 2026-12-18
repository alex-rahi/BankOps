variable "create_infrastructure" {
  type        = bool
  default     = false
  description = "When false, this module creates no AWS resources."
}

variable "environment" {
  type = string
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "gitlab_project_path" {
  type        = string
  default     = "securebank/securebank-mobile-devsecops"
  description = "GitLab project path allowed to assume the deploy role through OIDC."
}

variable "domain_name" {
  type        = string
  default     = ""
  description = "Optional public name. Leave empty to skip DNS and certificate resources."
}

variable "gitlab_oidc_thumbprint" {
  type        = string
  default     = ""
  description = "Current GitLab OIDC thumbprint. Supply it at apply time. Do not commit a stale value."
}
