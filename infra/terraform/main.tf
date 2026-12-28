terraform {
  required_version = ">= 1.10"
  # Il bucket contiene l'ID del progetto AWS: si passa con -backend-config.
  backend "s3" {
    key          = "terraform/tco.tfstate"
    region       = "eu-north-1"
    use_lockfile = true
  }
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

# Il bucket esiste già ed è stato creato a mano: Terraform lo legge, non lo gestisce.
# Accesso pubblico bloccato e cifratura SSE-S3 sono già attivi.
data "aws_s3_bucket" "dati" {
  bucket = var.bucket
}

data "aws_iam_policy_document" "solo_https" {
  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [data.aws_s3_bucket.dati.arn, "${data.aws_s3_bucket.dati.arn}/*"]
    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "solo_https" {
  bucket = data.aws_s3_bucket.dati.id
  policy = data.aws_iam_policy_document.solo_https.json
}

# I caricamenti interrotti occupano spazio senza comparire nel bucket.
resource "aws_s3_bucket_lifecycle_configuration" "dati" {
  bucket = data.aws_s3_bucket.dati.id
  rule {
    id     = "caricamenti-incompleti"
    status = "Enabled"
    filter {}
    abort_incomplete_multipart_upload { days_after_initiation = 7 }
  }
  # Solo i risultati per la pagina: raw/ non scade mai.
  rule {
    id     = "risultati-pagina"
    status = "Enabled"
    filter { prefix = "pagina/esecuzioni/" }
    expiration { days = 30 }
  }
}

data "aws_iam_policy_document" "pipeline" {
  statement {
    actions   = ["s3:ListBucket"]
    resources = [data.aws_s3_bucket.dati.arn]
  }
  statement {
    # L0 è append-only: la pipeline non può cancellare. Lo stato di Terraform resta escluso.
    actions   = ["s3:GetObject", "s3:PutObject"]
    resources = ["${data.aws_s3_bucket.dati.arn}/raw/*"]
  }
}

resource "aws_iam_policy" "pipeline" {
  name_prefix = "tco-pipeline-"
  policy      = data.aws_iam_policy_document.pipeline.json
}

# Ruolo di Airflow: solo raw/, senza cancellazione. Lo assume chi ha già fatto `aws login` nel
# progetto; le credenziali durano un'ora e si rinnovano da sole finché la sessione è attiva.
data "aws_caller_identity" "progetto" {}

data "aws_iam_policy_document" "fiducia_pipeline" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${data.aws_caller_identity.progetto.account_id}:root"]
    }
    condition {
      test     = "ArnEquals"
      variable = "aws:PrincipalArn"
      values = [
        "arn:aws:iam::${data.aws_caller_identity.progetto.account_id}:role/managed/AccountFullAccessRole"
      ]
    }
  }
}

resource "aws_iam_role" "pipeline" {
  name                 = "tco-pipeline"
  description          = "Pipeline TCO: legge e scrive solo in raw/"
  assume_role_policy   = data.aws_iam_policy_document.fiducia_pipeline.json
  max_session_duration = 3600
}

resource "aws_iam_role_policy_attachment" "pipeline" {
  role       = aws_iam_role.pipeline.name
  policy_arn = aws_iam_policy.pipeline.arn
}

# Un budget avvisa ma non blocca la spesa.
resource "aws_budgets_budget" "mensile" {
  name         = "tco-mensile"
  budget_type  = "COST"
  limit_amount = var.budget_mensile_usd
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  # Spesa al lordo dei crediti gratuiti: al netto sarebbe zero finché durano.
  cost_types {
    include_credit = false
  }
  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 50
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.email_avvisi]
  }
  # La previsione richiede circa 5 settimane di dati: questi avvisi valgono da subito.
  dynamic "notification" {
    for_each = [80, 100]
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = "ACTUAL"
      subscriber_email_addresses = [var.email_avvisi]
    }
  }
}
