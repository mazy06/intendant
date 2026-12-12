locals {
  outside_weekday_hours = join(",", concat(range(var.demo_window.start_hour), range(var.demo_window.end_hour, 24)))
  stop_schedules = {
    weekdays = "cron(0/15 ${local.outside_weekday_hours} ? * MON-FRI *)"
    weekends = "cron(0/15 * ? * SAT,SUN *)"
  }
}

resource "aws_scheduler_schedule_group" "stop" {
  name = "${var.name}-stop"
}

resource "aws_iam_role" "scheduler" {
  name = "${var.name}-scheduler"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Principal = { Service = "scheduler.amazonaws.com" }, Action = "sts:AssumeRole"
      Condition = {
        StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.current.account_id }
        ArnEquals    = { "aws:SourceArn" = aws_scheduler_schedule_group.stop.arn }
      }
    }]
  })
}

resource "aws_iam_role_policy" "scheduler_stop" {
  name = "stop-demo"
  role = aws_iam_role.scheduler.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Action = "ec2:StopInstances", Resource = aws_instance.demo.arn
    }]
  })
}

resource "aws_scheduler_schedule" "stop" {
  for_each = local.stop_schedules

  name                         = "${var.name}-${each.key}"
  group_name                   = aws_scheduler_schedule_group.stop.name
  schedule_expression          = each.value
  schedule_expression_timezone = "Europe/Paris"
  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = "arn:aws:scheduler:::aws-sdk:ec2:stopInstances"
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({ InstanceIds = [aws_instance.demo.id] })
    retry_policy {
      maximum_event_age_in_seconds = 60
      maximum_retry_attempts       = 1
    }
  }

  depends_on = [aws_iam_role_policy.scheduler_stop, aws_ssm_association.install]
}

resource "aws_budgets_budget" "demo" {
  name         = var.name
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  cost_filter {
    name   = "TagKeyValue"
    values = [format("user:IntendantDemo$%s", var.name)]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.alert_email]
  }
}

resource "aws_iam_role" "budget" {
  name = "${var.name}-budget"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Principal = { Service = "budgets.amazonaws.com" }, Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "budget_stop" {
  name = "stop-demo-via-ssm"
  role = aws_iam_role.budget.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "ec2:StopInstances", Resource = aws_instance.demo.arn },
      { Effect = "Allow", Action = ["ec2:DescribeInstances", "ec2:DescribeInstanceStatus"], Resource = "*" },
      {
        Effect = "Allow", Action = "ssm:StartAutomationExecution",
        Resource = [
          "arn:aws:ssm:${local.region}::document/AWS-StopEC2Instance",
          "arn:aws:ssm:${local.region}::automation-definition/AWS-StopEC2Instance:*",
          "arn:aws:ssm:${local.region}:${data.aws_caller_identity.current.account_id}:automation-execution/*",
        ]
      },
    ]
  })
}

resource "aws_budgets_budget_action" "stop" {
  budget_name        = aws_budgets_budget.demo.name
  action_type        = "RUN_SSM_DOCUMENTS"
  approval_model     = "AUTOMATIC"
  notification_type  = "ACTUAL"
  execution_role_arn = aws_iam_role.budget.arn

  action_threshold {
    action_threshold_type  = "PERCENTAGE"
    action_threshold_value = 100
  }

  definition {
    ssm_action_definition {
      action_sub_type = "STOP_EC2_INSTANCES"
      region          = local.region
      instance_ids    = [aws_instance.demo.id]
    }
  }

  subscriber {
    subscription_type = "EMAIL"
    address           = var.alert_email
  }

  depends_on = [aws_iam_role_policy.budget_stop]
}
