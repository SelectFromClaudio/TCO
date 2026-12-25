#!/usr/bin/env bash
# Porta su AWS Lambda il codice della chat, se è cambiato. Usato da GitHub dopo il merge.
set -euo pipefail
cd "$(dirname "$0")/.."
funzione=tco-chat
zip="$(mktemp -d)/chat.zip"
nuovo="$(uv run python scripts/pacchetto_chat.py "$zip")"
attuale="$(aws lambda get-function-configuration --function-name "$funzione" --query CodeSha256 --output text)"
if [ "$nuovo" = "$attuale" ]; then
  echo "La chat usa già questo codice"
  exit 0
fi
aws lambda update-function-code --function-name "$funzione" --zip-file "fileb://$zip" \
  --query LastUpdateStatus --output text
aws lambda wait function-updated-v2 --function-name "$funzione"
echo "Chat aggiornata"
