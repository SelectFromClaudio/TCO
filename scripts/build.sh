#!/usr/bin/env bash
# Storicizza le anagrafiche presenti in L0 in ordine cronologico, poi esegue dbt build.
# Lo snapshot SCD2 va alimentato dal più vecchio al più recente: su un database già
# popolato si elaborano solo le estrazioni successive all'ultima storicizzata.
set -euo pipefail
cd "$(dirname "$0")/.."
export DBT_PROFILES_DIR="$PWD/dbt"
# I modelli degli scenari si accendono solo se in L0 ce n'è almeno uno.
TCO_SCENARI_ATTIVI="${TCO_SCENARI_ATTIVI:-$(uv run python scripts/scenari_presenti.py)}"
export TCO_SCENARI_ATTIVI
giorni="$(uv run python scripts/estrazioni_da_storicizzare.py)"
cd dbt
uv run dbt seed
for giorno in $giorni; do
  uv run dbt snapshot --vars "{data_estrazione_impianto: \"$giorno\"}"
done
uv run dbt build "$@"
