# Chat della pagina: API Gateway -> Lambda -> Bedrock. Vedi docs/decisions/ADR-015-chat-della-pagina.md

locals {
  chat = "tco-chat"
}

# Contatori di spesa e per visitatore; le righe scadono da sole.
resource "aws_dynamodb_table" "chat" {
  name         = local.chat
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "chiave"
  attribute {
    name = "chiave"
    type = "S"
  }
  ttl {
    attribute_name = "scade"
    enabled        = true
  }
}

resource "aws_cloudwatch_log_group" "chat" {
  name              = "/aws/lambda/${local.chat}"
  retention_in_days = 30
}

data "aws_iam_policy_document" "chat" {
  statement {
    sid       = "LeggeSoloIDatiPubblici"
    actions   = ["s3:GetObject"]
    resources = ["${data.aws_s3_bucket.dati.arn}/pagina/*"]
  }
  statement {
    sid       = "UnSoloModello"
    actions   = ["bedrock:InvokeModel"]
    resources = var.chat_modello.risorse
  }
  statement {
    sid       = "Contatori"
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem"]
    resources = [aws_dynamodb_table.chat.arn]
  }
  statement {
    sid       = "Log"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.chat.arn}:*"]
  }
}

resource "aws_iam_role" "chat" {
  name               = local.chat
  description        = "Chat della pagina: legge i dati pubblici e usa un solo modello"
  assume_role_policy = data.aws_iam_policy_document.fiducia_lambda.json
}

resource "aws_iam_role_policy" "chat" {
  name   = "dati-modello-contatori"
  role   = aws_iam_role.chat.id
  policy = data.aws_iam_policy_document.chat.json
}

resource "aws_lambda_function" "chat" {
  function_name = local.chat
  description   = "Risponde alle domande della pagina sui dati pubblici"
  role          = aws_iam_role.chat.arn
  runtime       = "python3.12"
  handler       = "chat.handler.handler"
  filename      = var.chat_zip
  architectures = ["x86_64"]
  memory_size   = 1769 # una CPU intera
  timeout       = 29   # API Gateway smette di aspettare dopo 30
  environment {
    variables = {
      TCO_BUCKET  = data.aws_s3_bucket.dati.id
      TCO_TABELLA = aws_dynamodb_table.chat.name
      TCO_MODELLO = var.chat_modello.nome
    }
  }
  logging_config {
    log_format = "Text"
    log_group  = aws_cloudwatch_log_group.chat.name
  }
  lifecycle {
    ignore_changes = [filename] # il codice lo aggiorna GitHub a ogni merge
  }
  depends_on = [aws_iam_role_policy.chat]
}

resource "aws_apigatewayv2_api" "chat" {
  name          = local.chat
  description   = "Chat della pagina web"
  protocol_type = "HTTP"
  cors_configuration {
    allow_origins = [regex("^https://[^/]+", var.sito)]
    allow_methods = ["POST"]
    allow_headers = ["content-type"]
    max_age       = 3600
  }
  lifecycle {
    ignore_changes = [disable_execute_api_endpoint] # la chat spenta non si riaccende con un apply
  }
}

resource "aws_apigatewayv2_integration" "chat" {
  api_id                 = aws_apigatewayv2_api.chat.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.chat.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "chat" {
  api_id    = aws_apigatewayv2_api.chat.id
  route_key = "POST /chiedi"
  target    = "integrations/${aws_apigatewayv2_integration.chat.id}"
}

# Il progetto AWS ammette 10 esecuzioni Lambda insieme: con 12 domande al minuto e 29 secondi al
# massimo ne restano sempre libere per il job giornaliero.
# Nessun log degli accessi: conterrebbe gli indirizzi IP.
resource "aws_apigatewayv2_stage" "chat" {
  api_id      = aws_apigatewayv2_api.chat.id
  name        = "$default"
  auto_deploy = true
  default_route_settings {
    throttling_rate_limit  = 0.2
    throttling_burst_limit = 3
  }
}

resource "aws_lambda_permission" "chat" {
  statement_id  = "api-gateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.chat.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.chat.execution_arn}/*/POST/chiedi"
}

# Molte più richieste dell'uso normale: un'e-mail in pochi minuti, mentre il budget impiega ore.
# Per spegnere la chat: .github/workflows/chat.yml
resource "aws_sns_topic" "avvisi" {
  name = "tco-avvisi"
}

data "aws_iam_policy_document" "avvisi" {
  statement {
    sid       = "SoloGliAllarmiDelProgetto"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.avvisi.arn]
    principals {
      type        = "Service"
      identifiers = ["cloudwatch.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.progetto.account_id]
    }
    condition {
      test     = "ArnLike"
      variable = "aws:SourceArn"
      values   = ["arn:aws:cloudwatch:${var.regione}:${data.aws_caller_identity.progetto.account_id}:alarm:tco-*"]
    }
  }
}

resource "aws_sns_topic_policy" "avvisi" {
  arn    = aws_sns_topic.avvisi.arn
  policy = data.aws_iam_policy_document.avvisi.json
}

# Va confermata una volta dal link che AWS manda per e-mail.
resource "aws_sns_topic_subscription" "avvisi" {
  topic_arn = aws_sns_topic.avvisi.arn
  protocol  = "email"
  endpoint  = var.email_avvisi
}

resource "aws_cloudwatch_metric_alarm" "chat_richieste" {
  alarm_name          = "tco-chat-richieste"
  alarm_description   = "Traffico anomalo sulla chat. Per spegnerla: GitHub, Actions, Chat, spegni"
  namespace           = "AWS/ApiGateway"
  metric_name         = "Count"
  dimensions          = { ApiId = aws_apigatewayv2_api.chat.id }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 100
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.avvisi.arn]
  ok_actions          = [aws_sns_topic.avvisi.arn]
  depends_on          = [aws_sns_topic_policy.avvisi]
}
