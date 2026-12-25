#!/usr/bin/env bash
# Porta su AWS Lambda il codice di un commit, se non c'è già. Usato da GitHub dopo il merge.
# Uso: ./scripts/rilascia_lambda.sh COMMIT
set -euo pipefail
cd "$(dirname "$0")/.."
commit="$1"
funzione=tco-giornaliera
attuale="$(aws lambda get-function --function-name "$funzione" --query Code.ImageUri --output text)"
if [ "${attuale##*:}" = "$commit" ]; then
  echo "La funzione usa già questo commit"
  exit 0
fi
archivio="${attuale%:*}"
immagine="$archivio:$commit"
aws ecr get-login-password | docker login --username AWS --password-stdin "${archivio%%/*}"
# Lambda accetta un solo manifesto per immagine: niente attestazioni di provenienza.
docker build --provenance=false --platform linux/amd64 -f infra/lambda/Dockerfile \
  --build-arg TCO_COMMIT="$commit" -t "$immagine" .
docker push --quiet "$immagine"
aws lambda update-function-code --function-name "$funzione" --image-uri "$immagine" \
  --query LastUpdateStatus --output text
aws lambda wait function-updated-v2 --function-name "$funzione"
echo "Funzione aggiornata"
