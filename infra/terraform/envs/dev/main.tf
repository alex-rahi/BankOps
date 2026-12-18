provider "aws" {
  region                      = var.aws_region
  skip_credentials_validation = !var.create_infrastructure
  skip_requesting_account_id  = !var.create_infrastructure
  skip_metadata_api_check     = true
}

module "platform" {
  source                 = "../../modules/platform"
  environment            = "dev"
  aws_region             = var.aws_region
  create_infrastructure  = var.create_infrastructure
  gitlab_project_path    = var.gitlab_project_path
}
