#!/usr/bin/env bash
# Spegne o riaccende l'indirizzo pubblico della chat. La pagina resta online.
# Uso: TCO_CHAT=https://ID.execute-api.REGIONE.amazonaws.com/chiedi ./scripts/interruttore_chat.sh spegni|accendi
set -euo pipefail
case "${1:-}" in
  spegni) opzione=--disable-execute-api-endpoint atteso=True ;;
  accendi) opzione=--no-disable-execute-api-endpoint atteso=False ;;
  *) echo "Uso: $0 spegni|accendi" >&2; exit 2 ;;
esac
if [[ ! "${TCO_CHAT:-}" =~ ^https://([a-z0-9]+)\.execute-api\. ]]; then
  echo "TCO_CHAT non è l'indirizzo della chat" >&2
  exit 2
fi
api="${BASH_REMATCH[1]}"
aws apigatewayv2 update-api --api-id "$api" "$opzione" --query ApiId --output text >/dev/null
stato="$(aws apigatewayv2 get-api --api-id "$api" --query DisableExecuteApiEndpoint --output text)"
if [ "$stato" != "$atteso" ]; then
  echo "La chat non ha cambiato stato (DisableExecuteApiEndpoint: $stato)" >&2
  exit 1
fi
if [ "$1" = spegni ]; then echo "Chat spenta"; else echo "Chat accesa"; fi
