# Accesso di GitHub Actions ad AWS senza chiavi salvate: credenziali di un'ora, solo per questo
# repository, solo dal branch main e solo dal job che pubblica la pagina.

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_policy_document" "fiducia_github" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      # GitHub usa il formato con gli ID nei repository più recenti.
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values = [
        "repo:${var.github.proprietario}/${var.github.nome}:environment:github-pages",
        "repo:${var.github.proprietario}@${var.github.id_proprietario}/${var.github.nome}@${var.github.id}:environment:github-pages",
      ]
    }
    condition {
      # Gli ID non si riusano se il repository viene rinominato o eliminato.
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:repository_id"
      values   = [var.github.id]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:ref"
      values   = ["refs/heads/main"]
    }
  }
}

data "aws_iam_policy_document" "github" {
  statement {
    sid       = "LeggeSoloIRisultati"
    actions   = ["s3:GetObject"]
    resources = ["${data.aws_s3_bucket.dati.arn}/pagina/*"]
  }
  statement {
    sid = "AggiornaEdEsegueLaFunzione"
    actions = [
      "lambda:GetFunction",
      "lambda:GetFunctionConfiguration",
      "lambda:InvokeFunction",
      "lambda:UpdateFunctionCode",
    ]
    resources = [aws_lambda_function.giornaliera.arn]
  }
  statement {
    sid       = "AggiornaLaChat"
    actions   = ["lambda:GetFunctionConfiguration", "lambda:UpdateFunctionCode"]
    resources = [aws_lambda_function.chat.arn]
  }
  statement {
    sid       = "AccendeESpegneLaChat"
    actions   = ["apigateway:GET", "apigateway:PATCH"]
    resources = [aws_apigatewayv2_api.chat.arn]
  }
  statement {
    sid       = "AccessoAlleImmagini"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"] # l'azione non accetta una risorsa specifica
  }
  statement {
    sid = "CaricaLeImmagini"
    actions = [
      "ecr:BatchCheckLayerAvailability",
      "ecr:BatchGetImage",
      "ecr:CompleteLayerUpload",
      "ecr:GetDownloadUrlForLayer",
      "ecr:InitiateLayerUpload",
      "ecr:PutImage",
      "ecr:UploadLayerPart",
    ]
    resources = [aws_ecr_repository.lambda.arn]
  }
}

resource "aws_iam_role" "github" {
  name                 = "tco-github"
  description          = "GitHub Actions: rilascia ed esegue il job giornaliero, legge pagina/"
  assume_role_policy   = data.aws_iam_policy_document.fiducia_github.json
  max_session_duration = 3600
}

resource "aws_iam_role_policy" "github" {
  name   = "rilascio-e-lettura"
  role   = aws_iam_role.github.id
  policy = data.aws_iam_policy_document.github.json
}
