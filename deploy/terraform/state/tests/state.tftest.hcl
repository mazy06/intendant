mock_provider "aws" {}

variables {
  bucket_name       = "intendant-state-example-123456789012"
  access_log_bucket = "intendant-logs-example-123456789012"
}

run "etat_prive_chiffre_et_versionne" {
  command = plan
  assert {
    condition     = one(one(aws_s3_bucket_server_side_encryption_configuration.state.rule).apply_server_side_encryption_by_default).sse_algorithm == "AES256"
    error_message = "Le chiffrement côté serveur est obligatoire."
  }
  assert {
    condition = (
      one(aws_s3_bucket_versioning.state.versioning_configuration).status == "Enabled" &&
      aws_s3_bucket_public_access_block.state.block_public_acls &&
      aws_s3_bucket_public_access_block.state.block_public_policy &&
      aws_s3_bucket_public_access_block.state.ignore_public_acls &&
      aws_s3_bucket_public_access_block.state.restrict_public_buckets
    )
    error_message = "Le bucket d'état doit être privé et versionné."
  }
  assert {
    condition     = aws_s3_bucket_logging.state.target_bucket == var.access_log_bucket
    error_message = "Les accès au bucket d'état doivent être journalisés séparément."
  }
}
