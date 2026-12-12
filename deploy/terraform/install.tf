locals {
  chart_dir = "${path.module}/../helm/intendant"
  chart_payload = base64gzip(jsonencode({
    for file in fileset(local.chart_dir, "**") : file => filebase64("${local.chart_dir}/${file}")
  }))
  edge_payload = base64gzip(templatefile("${path.module}/templates/edge.yaml.tftpl", {
    domain      = var.domain
    alert_email = var.alert_email
    caddy_image = var.caddy_image
    revision = sha256(jsonencode([
      var.domain, var.alert_email, var.caddy_image, filesha256("${path.module}/templates/edge.yaml.tftpl"),
    ]))
  }))
  install = templatefile("${path.module}/templates/install.sh.tftpl", {
    region       = local.region
    secret_arn   = var.secret_arn
    chart        = local.chart_payload
    edge         = local.edge_payload
    domain       = var.domain
    api_image    = var.api_image
    web_image    = var.web_image
    k3s_version  = var.k3s_version
    helm_version = "v3.19.0"
    bedrock      = var.bedrock_enabled
    deadline     = var.demo_accounts_expires_at
    maintenance = var.bedrock_enabled ? base64gzip(templatefile("${path.module}/templates/demo-maintenance.sh.tftpl", {
      role     = one(aws_iam_role.bedrock).arn
      region   = local.region
      deadline = var.demo_accounts_expires_at
      users    = join(" ", [for user in jsondecode(file("${local.chart_dir}/files/intendant-realm.json")).users : user.username])
    })) : ""
  })
  document = jsonencode({
    schemaVersion = "2.2"
    description   = "Install Intendant on a single k3s node"
    mainSteps = [{
      action = "aws:runShellScript"
      name   = "installIntendant"
      inputs = {
        timeoutSeconds = "1500"
        runCommand     = ["#!/usr/bin/env bash", local.install]
      }
    }]
  })
}

resource "aws_ssm_document" "install" {
  name            = "${var.name}-install"
  document_type   = "Command"
  document_format = "JSON"
  content         = local.document

  lifecycle {
    precondition {
      condition     = !var.bedrock_enabled || var.demo_accounts_expires_at != ""
      error_message = "L'échéance UTC des comptes est requise pour le profil Bedrock."
    }
    precondition {
      condition     = length(local.document) < 65536
      error_message = "Le script et le chart compressés doivent tenir dans le document SSM."
    }
  }
}

resource "aws_ssm_association" "install" {
  name                             = aws_ssm_document.install.name
  document_version                 = aws_ssm_document.install.latest_version
  wait_for_success_timeout_seconds = 1600

  targets {
    key    = "InstanceIds"
    values = [aws_instance.demo.id]
  }

  depends_on = [
    aws_route53_record.demo,
    aws_vpc_security_group_egress_rule.https,
    aws_iam_role_policy.bedrock,
    aws_iam_role_policy.assume_bedrock,
  ]
}
