resource "aws_lb" "this" {
  count              = local.enabled ? 1 : 0
  name               = substr(local.name, 0, 32)
  load_balancer_type = "application"
  internal           = false
  security_groups    = [aws_security_group.alb[0].id]
  subnets            = aws_subnet.public[*].id
  tags               = local.tags
}

resource "aws_wafv2_web_acl" "this" {
  count = local.enabled ? 1 : 0
  name  = local.name
  scope = "REGIONAL"
  default_action { allow {} }
  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = local.name
    sampled_requests_enabled   = true
  }
  rule {
    name     = "common"
    priority = 1
    override_action { none {} }
    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesCommonRuleSet"
        vendor_name = "AWS"
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "common"
      sampled_requests_enabled   = true
    }
  }
  tags = local.tags
}

resource "aws_wafv2_web_acl_association" "alb" {
  count        = local.enabled ? 1 : 0
  resource_arn = aws_lb.this[0].arn
  web_acl_arn  = aws_wafv2_web_acl.this[0].arn
}

resource "aws_acm_certificate" "this" {
  count             = local.enabled && var.domain_name != "" ? 1 : 0
  domain_name       = var.domain_name
  validation_method = "DNS"
  tags              = local.tags
}

resource "aws_route53_zone" "this" {
  count = local.enabled && var.domain_name != "" ? 1 : 0
  name  = var.domain_name
  tags  = local.tags
}
