# Job giornaliero: Scheduler -> Lambda -> S3. GitHub aggiorna il codice e legge il risultato.
# Vedi docs/decisions/ADR-014-job-giornaliero-su-lambda.md

locals {
  funzione = "tco-giornaliera"
}

resource "aws_ecr_repository" "lambda" {
  name                 = local.funzione
  image_tag_mutability = "MUTABLE" # un rilascio interrotto deve poter ricaricare lo stesso commit
  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "lambda" {
  repository = aws_ecr_repository.lambda.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Conserva le ultime 3 immagini"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 3 }
      action       = { type = "expire" }
    }]
  })
}

data "aws_iam_policy_document" "immagini" {
  statement {
    sid     = "LambdaLeggeLeImmagini"
    actions = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
    condition {
      test     = "ArnLike"
      variable = "aws:SourceArn"
      values   = ["arn:aws:lambda:${var.regione}:${data.aws_caller_identity.progetto.account_id}:function:${local.funzione}"]
    }
  }
}

resource "aws_ecr_repository_policy" "lambda" {
  repository = aws_ecr_repository.lambda.name
  policy     = data.aws_iam_policy_document.immagini.json
}

resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${local.funzione}"
  retention_in_days = 30
}

data "aws_iam_policy_document" "fiducia_lambda" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "lambda" {
  statement {
    sid       = "RisultatiPagina"
    actions   = ["s3:GetObject", "s3:PutObject"]
    resources = ["${data.aws_s3_bucket.dati.arn}/pagina/*"]
  }
  statement {
    # Gli scenari possono contenere dati personali: il job pubblico non li legge mai.
    sid       = "MaiGliScenari"
    effect    = "Deny"
    actions   = ["s3:GetObject", "s3:PutObject"]
    resources = ["${data.aws_s3_bucket.dati.arn}/raw/T_UTENTE_SCENARIO/*"]
  }
  statement {
    sid       = "Log"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.lambda.arn}:*"]
  }
}

resource "aws_iam_role" "lambda" {
  name               = "tco-lambda"
  description        = "Job giornaliero: aggiunge a raw/ senza cancellare e scrive in pagina/"
  assume_role_policy = data.aws_iam_policy_document.fiducia_lambda.json
}

resource "aws_iam_role_policy" "lambda" {
  name   = "pagina-e-log"
  role   = aws_iam_role.lambda.id
  policy = data.aws_iam_policy_document.lambda.json
}

# Lettura e aggiunta in raw/: la stessa policy della pipeline Airflow.
resource "aws_iam_role_policy_attachment" "lambda_raw" {
  role       = aws_iam_role.lambda.name
  policy_arn = aws_iam_policy.pipeline.arn
}

resource "aws_lambda_function" "giornaliera" {
  function_name = local.funzione
  description   = "Prezzi MIMIT, dbt e dati della pagina web"
  role          = aws_iam_role.lambda.arn
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.lambda.repository_url}:${var.immagine_iniziale}"
  architectures = ["x86_64"]
  memory_size   = 3008 # massimo ammesso da questo progetto AWS
  timeout       = 900
  ephemeral_storage {
    size = 10240
  }
  environment {
    variables = {
      TCO_DATI = "s3://${data.aws_s3_bucket.dati.id}"
      TCO_SITO = var.sito
    }
  }
  logging_config {
    log_format = "Text"
    log_group  = aws_cloudwatch_log_group.lambda.name
  }
  lifecycle {
    ignore_changes = [image_uri] # la aggiorna GitHub a ogni merge
  }
  depends_on = [aws_ecr_repository_policy.lambda, aws_iam_role_policy.lambda]
}

# Un errore non si ripete da solo: ci riprova GitHub, una volta.
resource "aws_lambda_function_event_invoke_config" "giornaliera" {
  function_name                = aws_lambda_function.giornaliera.function_name
  maximum_retry_attempts       = 0
  maximum_event_age_in_seconds = 3600
}

data "aws_iam_policy_document" "fiducia_scheduler" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.progetto.account_id]
    }
  }
}

data "aws_iam_policy_document" "scheduler" {
  statement {
    actions   = ["lambda:InvokeFunction"]
    resources = [aws_lambda_function.giornaliera.arn]
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "tco-scheduler"
  description        = "Avvia il job giornaliero"
  assume_role_policy = data.aws_iam_policy_document.fiducia_scheduler.json
}

resource "aws_iam_role_policy" "scheduler" {
  name   = "avvia-lambda"
  role   = aws_iam_role.scheduler.id
  policy = data.aws_iam_policy_document.scheduler.json
}

resource "aws_scheduler_schedule" "giornaliera" {
  name                         = local.funzione
  description                  = "I prezzi delle 8 escono in mattinata"
  schedule_expression          = "cron(15 10 * * ? *)"
  schedule_expression_timezone = "Europe/Rome"
  flexible_time_window {
    mode = "OFF"
  }
  target {
    arn      = aws_lambda_function.giornaliera.arn
    role_arn = aws_iam_role.scheduler.arn
    input    = "{}"
    retry_policy {
      maximum_retry_attempts       = 0
      maximum_event_age_in_seconds = 3600
    }
  }
}
