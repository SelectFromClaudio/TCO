output "radice_dati" {
  description = "Valore per la variabile d'ambiente TCO_DATI"
  value       = "s3://${data.aws_s3_bucket.dati.id}"
}

output "ruolo_pipeline" {
  description = "Ruolo da indicare nel profilo tco-pipeline della AWS CLI; contiene l'ID del progetto"
  value       = aws_iam_role.pipeline.arn
}

output "ruolo_github" {
  description = "Valore del secret AWS_RUOLO su GitHub; contiene l'ID del progetto"
  value       = aws_iam_role.github.arn
}

output "archivio_immagini" {
  description = "Indirizzo ECR per caricare la prima immagine; contiene l'ID del progetto"
  value       = aws_ecr_repository.lambda.repository_url
}

output "chat" {
  description = "Valore della variabile TCO_CHAT su GitHub: è pubblico, compare nella pagina"
  value       = "${aws_apigatewayv2_api.chat.api_endpoint}/chiedi"
}
