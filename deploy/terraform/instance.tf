data "aws_caller_identity" "current" {}

resource "aws_iam_role" "node" {
  name = "${var.name}-node"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "node_ssm" {
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "node_secret" {
  name = "read-intendant-secret"
  role = aws_iam_role.node.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Action = "secretsmanager:GetSecretValue", Resource = var.secret_arn
    }]
  })
}

resource "aws_iam_instance_profile" "node" {
  name = "${var.name}-node"
  role = aws_iam_role.node.name
}

resource "aws_instance" "demo" {
  ami                         = var.ami_id
  instance_type               = "t3.large"
  subnet_id                   = aws_subnet.demo.id
  vpc_security_group_ids      = [aws_security_group.demo.id]
  associate_public_ip_address = false
  iam_instance_profile        = aws_iam_instance_profile.node.name
  volume_tags                 = local.tags
  monitoring                  = false

  credit_specification {
    cpu_credits = "standard"
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    encrypted             = true
    delete_on_termination = true
    volume_type           = "gp3"
    volume_size           = 25
  }

  tags = { Name = var.name }

  lifecycle {
    precondition {
      condition     = split(":", var.secret_arn)[4] == data.aws_caller_identity.current.account_id
      error_message = "Le Secret Manager doit appartenir au compte de l'installation."
    }
  }

  depends_on = [
    aws_iam_role_policy_attachment.node_ssm,
    aws_iam_role_policy.node_secret,
    aws_route.internet,
    aws_route_table_association.demo,
  ]
}
