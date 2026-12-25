#!/usr/bin/env bash
# Prepara la pagina web con i dati di questo computer (mai gli scenari) e la apre in locale.
# Uso: ./scripts/pagina.sh [porta]
set -euo pipefail
cd "$(dirname "$0")/.."
porta="${1:-8090}"
# Come per dbt, un TCO_DUCKDB relativo parte dalla cartella dbt/.
(cd dbt && uv run python ../scripts/esporta_pagina.py "${TCO_DUCKDB:-../data/tco.duckdb}" ../data/pagina)
echo "Pagina su http://localhost:$porta - per chiudere premi Ctrl+C"
exec uv run python -m http.server "$porta" --bind 127.0.0.1 --directory data/pagina
