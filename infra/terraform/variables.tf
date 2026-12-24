variable "bucket" {
  type        = string
  description = "Nome del bucket esistente per i dati"
}

variable "regione" {
  type    = string
  default = "eu-north-1"
}

variable "profilo" {
  type        = string
  description = "Profilo della AWS CLI"
}

variable "budget_mensile_usd" {
  type    = string
  default = "10"
}

variable "email_avvisi" {
  type        = string
  description = "Destinatario degli avvisi di spesa; da passare in un file .tfvars non versionato"
}
