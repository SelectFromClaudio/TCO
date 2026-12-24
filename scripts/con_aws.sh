#!/usr/bin/env bash
# Esegue un comando con le credenziali temporanee del profilo AWS (predefinito: tco).
# Le credenziali restano nel processo figlio: niente file, niente output.
# Uso: TCO_DATI=s3://bucket DBT_TARGET=s3 ./scripts/con_aws.sh ./scripts/build.sh
set -euo pipefail
profilo="${TCO_AWS_PROFILE:-tco}"
# Le variabili già presenti prevarrebbero sul profilo.
unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_PROFILE
if ! credenziali="$(aws configure export-credentials --profile "$profilo" --format env)"; then
  echo "Accesso AWS non valido per il profilo $profilo: esegui 'aws login --profile tco' e riprova" >&2
  exit 1
fi
eval "$credenziali"
AWS_REGION="$(aws configure get region --profile "$profilo")"
export AWS_REGION AWS_DEFAULT_REGION="$AWS_REGION"
exec "$@"
