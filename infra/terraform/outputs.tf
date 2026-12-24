output "radice_dati" {
  description = "Valore per la variabile d'ambiente TCO_DATI"
  value       = "s3://${data.aws_s3_bucket.dati.id}"
}

output "ruolo_pipeline" {
  description = "Ruolo da indicare nel profilo tco-pipeline della AWS CLI; contiene l'ID del progetto"
  value       = aws_iam_role.pipeline.arn
}
