resource "aws_ecr_repository" "services" {
  for_each = local.enabled ? toset(["auth", "accounts", "transactions", "transfers", "notifications", "audit", "gateway", "ops"]) : toset([])
  name     = "${local.name}/${each.key}"
  image_scanning_configuration { scan_on_push = true }
  encryption_configuration { encryption_type = "KMS" }
  tags = local.tags
}

resource "aws_db_subnet_group" "this" {
  count      = local.enabled ? 1 : 0
  name       = local.name
  subnet_ids = aws_subnet.private[*].id
  tags       = local.tags
}

resource "aws_db_instance" "postgres" {
  count                     = local.enabled ? 1 : 0
  identifier                = local.name
  engine                    = "postgres"
  engine_version            = "16"
  instance_class            = "db.t4g.micro"
  allocated_storage         = 20
  storage_encrypted         = true
  db_name                   = "securebank"
  username                  = "securebank"
  manage_master_user_password = true
  multi_az                  = var.environment == "prod"
  db_subnet_group_name      = aws_db_subnet_group.this[0].name
  vpc_security_group_ids    = [aws_security_group.data[0].id]
  backup_retention_period   = var.environment == "prod" ? 14 : 3
  deletion_protection       = var.environment == "prod"
  skip_final_snapshot       = var.environment != "prod"
  publicly_accessible       = false
  tags                      = local.tags
}

resource "aws_elasticache_subnet_group" "this" {
  count      = local.enabled ? 1 : 0
  name       = local.name
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_elasticache_replication_group" "redis" {
  count                      = local.enabled ? 1 : 0
  replication_group_id       = local.name
  description                = "SecureBank session and rate-limit cache"
  engine                     = "redis"
  engine_version             = "7.1"
  node_type                  = "cache.t4g.micro"
  num_cache_clusters         = 2
  automatic_failover_enabled = true
  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  subnet_group_name          = aws_elasticache_subnet_group.this[0].name
  security_group_ids         = [aws_security_group.data[0].id]
  tags                       = local.tags
}

resource "aws_secretsmanager_secret" "app" {
  count = local.enabled ? 1 : 0
  name  = "${local.name}/app"
  tags  = local.tags
}

resource "aws_s3_bucket" "audit" {
  count  = local.enabled ? 1 : 0
  bucket = "${local.name}-audit-${data.aws_caller_identity.current[0].account_id}"
  tags   = local.tags
}

resource "aws_s3_bucket_versioning" "audit" {
  count  = local.enabled ? 1 : 0
  bucket = aws_s3_bucket.audit[0].id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "audit" {
  count  = local.enabled ? 1 : 0
  bucket = aws_s3_bucket.audit[0].id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "aws:kms" }
  }
}

resource "aws_s3_bucket_public_access_block" "audit" {
  count                   = local.enabled ? 1 : 0
  bucket                  = aws_s3_bucket.audit[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

data "aws_caller_identity" "current" {
  count = local.enabled ? 1 : 0
}
