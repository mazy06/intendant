terraform {
  required_version = "~> 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.100.0"
    }
  }

  backend "s3" {
    region       = "eu-west-3"
    encrypt      = true
    use_lockfile = true
  }
}
