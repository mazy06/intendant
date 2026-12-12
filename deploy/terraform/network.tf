provider "aws" {
  region = local.region
  default_tags {
    tags = local.tags
  }
}

locals {
  region = "eu-west-3"
  tags   = { Project = "Intendant", IntendantDemo = var.name }
}

resource "aws_vpc" "demo" {
  cidr_block           = "10.77.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
}

resource "aws_subnet" "demo" {
  vpc_id     = aws_vpc.demo.id
  cidr_block = "10.77.0.0/24"
}

resource "aws_internet_gateway" "demo" {
  vpc_id = aws_vpc.demo.id
}

resource "aws_route_table" "demo" {
  vpc_id = aws_vpc.demo.id
}

resource "aws_route" "internet" {
  route_table_id         = aws_route_table.demo.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.demo.id
}

resource "aws_route_table_association" "demo" {
  subnet_id      = aws_subnet.demo.id
  route_table_id = aws_route_table.demo.id
}

resource "aws_security_group" "demo" {
  name_prefix = "${var.name}-"
  description = "Intendant HTTPS and ACME"
  vpc_id      = aws_vpc.demo.id
}

resource "aws_vpc_security_group_ingress_rule" "web" {
  for_each = { http = 80, https = 443 }

  security_group_id = aws_security_group.demo.id
  ip_protocol       = "tcp"
  from_port         = each.value
  to_port           = each.value
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_egress_rule" "https" {
  security_group_id = aws_security_group.demo.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_eip" "demo" {
  domain     = "vpc"
  depends_on = [aws_internet_gateway.demo]
}

resource "aws_eip_association" "demo" {
  instance_id   = aws_instance.demo.id
  allocation_id = aws_eip.demo.id
}

data "aws_route53_zone" "public" {
  zone_id      = var.zone_id
  private_zone = false
}

resource "aws_route53_record" "demo" {
  zone_id = var.zone_id
  name    = var.domain
  type    = "A"
  ttl     = 60
  records = [aws_eip.demo.public_ip]

  lifecycle {
    precondition {
      condition     = !data.aws_route53_zone.public.private_zone && endswith("${var.domain}.", ".${trimsuffix(data.aws_route53_zone.public.name, ".")}.")
      error_message = "Le nom doit être un sous-domaine de la zone publique fournie."
    }
  }

  depends_on = [aws_eip_association.demo]
}
