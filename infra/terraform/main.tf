terraform {
  required_version = ">= 1.9"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region  = var.regione
  profile = var.profilo
  default_tags {
    tags = { progetto = "tco", gestione = "terraform" }
  }
}

resource "aws_s3_bucket" "dati" {
  bucket_prefix = "tco-dati-"
}

resource "aws_s3_bucket_public_access_block" "dati" {
  bucket                  = aws_s3_bucket.dati.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "dati" {
  bucket = aws_s3_bucket.dati.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}

# I caricamenti interrotti occupano spazio senza comparire nel bucket.
resource "aws_s3_bucket_lifecycle_configuration" "dati" {
  bucket = aws_s3_bucket.dati.id
  rule {
    id     = "caricamenti-incompleti"
    status = "Enabled"
    filter {}
    abort_incomplete_multipart_upload { days_after_initiation = 7 }
  }
}

data "aws_iam_policy_document" "pipeline" {
  statement {
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.dati.arn]
  }
  statement {
    # DeleteObject serve alla rinomina del file temporaneo dopo la scrittura.
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.dati.arn}/*"]
  }
}

resource "aws_iam_policy" "pipeline" {
  name_prefix = "tco-pipeline-"
  policy      = data.aws_iam_policy_document.pipeline.json
}

# Un budget avvisa ma non blocca la spesa.
resource "aws_budgets_budget" "mensile" {
  name         = "tco-mensile"
  budget_type  = "COST"
  limit_amount = var.budget_mensile_usd
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 50
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.email_avvisi]
  }
}
