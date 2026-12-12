variable "bedrock_enabled" {
  type        = bool
  default     = false
  description = "Active les profils Bedrock UE et les comptes de démo à échéance."
}

variable "demo_accounts_expires_at" {
  type        = string
  default     = ""
  description = "Échéance absolue UTC au format AAAA-MM-JJTHH:MM:SSZ."
  validation {
    condition = var.demo_accounts_expires_at == "" || (
      can(regex("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$", var.demo_accounts_expires_at)) &&
      can(formatdate("YYYY", var.demo_accounts_expires_at))
    )
    error_message = "Indiquer une date UTC au format RFC 3339, avec le suffixe Z."
  }
}

locals {
  bedrock_models  = ["amazon.nova-lite-v1:0", "amazon.nova-micro-v1:0"]
  bedrock_regions = ["eu-central-1", "eu-north-1", "eu-west-1", "eu-west-3"]
  bedrock_profiles = [
    for model in local.bedrock_models :
    "arn:aws:bedrock:${local.region}:${data.aws_caller_identity.current.account_id}:inference-profile/eu.${model}"
  ]
}

resource "aws_iam_role" "bedrock" {
  count = var.bedrock_enabled ? 1 : 0
  name  = "${var.name}-bedrock"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Principal = { AWS = aws_iam_role.node.arn }, Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "bedrock" {
  count = var.bedrock_enabled ? 1 : 0
  name  = "invoke-nova-eu"
  role  = one(aws_iam_role.bedrock).name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "bedrock:InvokeModel"
        Resource = local.bedrock_profiles
        Condition = {
          DateLessThan = { "aws:CurrentTime" = var.demo_accounts_expires_at }
        }
      },
      {
        Effect   = "Allow"
        Action   = "bedrock:InvokeModel"
        Resource = [for pair in setproduct(local.bedrock_regions, local.bedrock_models) : "arn:aws:bedrock:${pair[0]}::foundation-model/${pair[1]}"]
        Condition = {
          ArnEquals    = { "bedrock:InferenceProfileArn" = local.bedrock_profiles }
          DateLessThan = { "aws:CurrentTime" = var.demo_accounts_expires_at }
        }
      },
    ]
  })
}

resource "aws_iam_role_policy" "assume_bedrock" {
  count = var.bedrock_enabled ? 1 : 0
  name  = "assume-bedrock-for-k3s"
  role  = aws_iam_role.node.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Action = "sts:AssumeRole", Resource = one(aws_iam_role.bedrock).arn
    }]
  })
}
