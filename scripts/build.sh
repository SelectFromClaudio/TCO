#!/usr/bin/env bash
# Costruisce il database da L0. Senza un passo li esegue tutti, nell'ordine:
#   rf        seed con norme e classificazioni
#   snapshot  storicizza le anagrafiche in ordine cronologico (SCD2)
#   l1 l2 l3  un layer alla volta, con i suoi test
# Uso: ./scripts/build.sh [passo] [opzioni di dbt]
set -euo pipefail
cd "$(dirname "$0")/.."
export DBT_PROFILES_DIR="$PWD/dbt"
passo=tutto
case "${1:-}" in
  rf | snapshot | l1 | l2 | l3) passo="$1"; shift ;;
  "" | -*) ;;
  *) echo "Passo sconosciuto: $1" >&2; exit 64 ;;
esac
# I modelli degli scenari si accendono solo se in L0 ce n'è almeno uno.
TCO_SCENARI_ATTIVI="${TCO_SCENARI_ATTIVI:-$(uv run python scripts/scenari_presenti.py)}"
export TCO_SCENARI_ATTIVI

storicizza() {
  local giorni giorno
  giorni="$(uv run python scripts/estrazioni_da_storicizzare.py)"
  for giorno in $giorni; do
    (cd dbt && uv run dbt snapshot --vars "{data_estrazione_impianto: \"$giorno\"}")
  done
}

# buildable: un test su più layer aspetta l'ultimo layer che usa.
costruisci() {
  local selezione="$1" test="$2"
  shift 2
  (cd dbt && uv run dbt build --select "$selezione" --indirect-selection "$test" "$@")
}

case "$passo" in
  tutto)
    (cd dbt && uv run dbt seed)
    storicizza
    (cd dbt && uv run dbt build "$@")
    ;;
  rf) costruisci resource_type:seed buildable "$@" ;;
  snapshot)
    storicizza
    (cd dbt && uv run dbt test --select resource_type:snapshot --indirect-selection buildable "$@")
    ;;
  l1) costruisci path:models/staging buildable "$@" ;;
  l2) costruisci path:models/intermediate buildable "$@" ;;
  l3) costruisci path:models/marts eager "$@" ;; # a questo punto esiste tutto
esac
