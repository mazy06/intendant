mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
  mock_data "aws_route53_zone" {
    defaults = { name = "example.test." }
  }
  mock_resource "aws_instance" {
    defaults = {
      key_name = ""
      id       = "i-0123456789abcdef0"
      arn      = "arn:aws:ec2:eu-west-3:123456789012:instance/i-0123456789abcdef0"
    }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::123456789012:role/intendant-demo-test-role" }
  }
  mock_resource "aws_scheduler_schedule_group" {
    defaults = { arn = "arn:aws:scheduler:eu-west-3:123456789012:schedule-group/intendant-demo-test-stop" }
  }
  mock_resource "aws_ssm_document" {
    defaults = { latest_version = "1" }
  }
  mock_resource "aws_eip" {
    defaults = { public_ip = "192.0.2.10" }
  }
}

variables {
  name        = "intendant-demo-test"
  ami_id      = "ami-0123456789abcdef0"
  zone_id     = "Z123EXAMPLE"
  domain      = "demo.example.test"
  secret_arn  = "arn:aws:secretsmanager:eu-west-3:123456789012:secret:intendant-demo-test-XxXxXx"
  alert_email = "infra@example.test"
  monthly_usd = 35
  api_image   = "example.test/intendant/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  web_image   = "example.test/intendant/web@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  caddy_image = "docker.io/library/caddy@sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
}

run "deploiement_paris_dns_tls_et_ssm" {
  command = apply
  assert {
    condition     = output.region == "eu-west-3" && output.url == "https://demo.example.test"
    error_message = "La démo doit être adressée en HTTPS en région Paris."
  }
  assert {
    condition = (toset([for rule in aws_vpc_security_group_ingress_rule.web : rule.from_port]) == toset([80, 443]) &&
    (aws_instance.demo.key_name == null || aws_instance.demo.key_name == ""))
    error_message = "Seuls HTTP et HTTPS doivent être publics. L'administration passe par SSM."
  }
  assert {
    condition     = one(aws_instance.demo.metadata_options).http_tokens == "required" && one(aws_instance.demo.metadata_options).http_put_response_hop_limit == 1
    error_message = "L'identité EC2 doit rester confinée à l'hôte via IMDSv2."
  }
  assert {
    condition     = one(aws_instance.demo.root_block_device).encrypted && one(aws_instance.demo.root_block_device).delete_on_termination
    error_message = "Le disque chiffré est supprimé à la résiliation."
  }
  assert {
    condition     = aws_route53_record.demo.records == toset(["192.0.2.10"]) && contains(one(aws_ssm_association.install.targets).values, "i-0123456789abcdef0")
    error_message = "Le DNS et l'association SSM doivent cibler cette instance."
  }
}

run "installation_avec_secret_reference" {
  command = plan
  assert {
    condition     = strcontains(aws_ssm_document.install.content, var.secret_arn) && strcontains(aws_ssm_document.install.content, "secretsmanager get-secret-value")
    error_message = "Le nœud doit récupérer lui-même le secret référencé."
  }
  assert {
    condition     = one(jsondecode(aws_iam_role_policy.node_secret.policy).Statement).Resource == var.secret_arn
    error_message = "Le rôle EC2 doit rester limité à l'ARN du secret déclaré."
  }
  assert {
    condition     = length(aws_ssm_document.install.content) < 65536 && strcontains(aws_ssm_document.install.content, "helm upgrade --install")
    error_message = "Le document SSM doit embarquer un installateur Helm compatible avec la limite AWS."
  }
}

run "budget_et_arret_hors_plage" {
  command = plan
  assert {
    condition     = tonumber(aws_budgets_budget.demo.limit_amount) == var.monthly_usd && one(aws_budgets_budget.demo.notification).threshold == 80
    error_message = "Le budget doit alerter à 80 % du montant configuré."
  }
  assert {
    condition     = aws_budgets_budget_action.stop.approval_model == "AUTOMATIC" && one(aws_budgets_budget_action.stop.action_threshold).action_threshold_value == 100
    error_message = "Le seuil budgétaire doit déclencher l'arrêt de l'instance."
  }
  assert {
    condition     = length(aws_scheduler_schedule.stop) == 2 && alltrue([for s in aws_scheduler_schedule.stop : s.schedule_expression_timezone == "Europe/Paris" && endswith(one(s.target).arn, ":ec2:stopInstances")])
    error_message = "Les horaires appliquent uniquement l'arrêt, en semaine et le week-end, en heure de Paris."
  }
}

run "refuse_une_fenetre_inversee" {
  command = plan
  variables {
    demo_window = { start_hour = 19, end_hour = 8 }
  }
  expect_failures = [var.demo_window]
}

run "refuse_un_nom_hors_de_la_zone" {
  command = plan
  variables {
    domain = "demo.other.test"
  }
  expect_failures = [aws_route53_record.demo]
}

run "limite_bedrock_aux_profils_ue_et_a_la_date_de_demo" {
  command = plan
  variables {
    bedrock_enabled          = true
    demo_accounts_expires_at = "2099-01-01T12:00:00Z"
  }
  assert {
    condition = alltrue([
      for rule in jsondecode(one(aws_iam_role_policy.bedrock).policy).Statement :
      rule.Action == "bedrock:InvokeModel" &&
      rule.Condition.DateLessThan["aws:CurrentTime"] == var.demo_accounts_expires_at &&
      alltrue([for arn in rule.Resource : can(regex("^arn:aws:bedrock:eu-", arn))])
    ])
    error_message = "Le rôle Bedrock doit s'arrêter à l'échéance et ne couvrir que des régions UE."
  }
  assert {
    condition     = strcontains(aws_ssm_document.install.content, "bedrock.enabled=true")
    error_message = "SSM doit sélectionner le profil Helm Bedrock."
  }
}
