output "radice_dati" {
  description = "Valore per la variabile d'ambiente TCO_DATI"
  value       = "s3://${data.aws_s3_bucket.dati.id}"
}
