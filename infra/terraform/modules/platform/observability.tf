resource "aws_cloudtrail" "this" {
  count                         = local.enabled ? 1 : 0
  name                          = local.name
  s3_bucket_name                = aws_s3_bucket.audit[0].id
  include_global_service_events = true
  is_multi_region_trail         = true
  enable_log_file_validation    = true
  tags                          = local.tags
}

resource "aws_cloudwatch_log_group" "app" {
  count             = local.enabled ? 1 : 0
  name              = "/securebank/${var.environment}"
  retention_in_days = var.environment == "prod" ? 90 : 14
  tags              = local.tags
}

resource "aws_iam_role" "config" {
  count = local.enabled ? 1 : 0
  name  = "${local.name}-config"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "config.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "config" {
  count      = local.enabled ? 1 : 0
  role       = aws_iam_role.config[0].name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWS_ConfigRole"
}

resource "aws_config_configuration_recorder" "this" {
  count    = local.enabled ? 1 : 0
  name     = local.name
  role_arn = aws_iam_role.config[0].arn
  recording_group { all_supported = true }
}

resource "aws_s3_bucket_policy" "audit" {
  count  = local.enabled ? 1 : 0
  bucket = aws_s3_bucket.audit[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AWSCloudTrailAclCheck"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = "s3:GetBucketAcl"
        Resource  = aws_s3_bucket.audit[0].arn
      },
      {
        Sid       = "AWSCloudTrailWrite"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = "s3:PutObject"
        Resource  = "${aws_s3_bucket.audit[0].arn}/AWSLogs/*"
        Condition = { StringEquals = { "s3:x-amz-acl" = "bucket-owner-full-control" } }
      }
    ]
  })
}

resource "aws_budgets_budget" "monthly" {
  count        = local.enabled ? 1 : 0
  name         = local.name
  budget_type  = "COST"
  limit_amount = var.environment == "prod" ? "1500" : "300"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
}
