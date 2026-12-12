output "region" {
  value = local.region
}

output "url" {
  value = "https://${var.domain}"
}

output "instance_id" {
  value = aws_instance.demo.id
}
