variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "create_infrastructure" {
  type    = bool
  default = false
}

variable "gitlab_project_path" {
  type    = string
  default = "securebank/securebank-mobile-devsecops"
}
