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

variable "sito" {
  type        = string
  default     = "https://selectfromclaudio.github.io/TCO"
  description = "Pagina pubblicata: la prima esecuzione ne riprende lo storico"
}

variable "github" {
  type        = object({ proprietario = string, id_proprietario = string, nome = string, id = string })
  description = "Repository che può rilasciare ed eseguire il job"
  default = {
    proprietario    = "SelectFromClaudio"
    id_proprietario = "53081720"
    nome            = "TCO"
    id              = "1509297455"
  }
}

variable "immagine_iniziale" {
  type        = string
  default     = "iniziale"
  description = "Tag della prima immagine; poi la aggiorna GitHub a ogni merge"
}
