#!/usr/bin/env bash
# Copia il database e apre la copia nell'interfaccia web di DuckDB.
# DuckDB 2.0.1 non offre l'interfaccia per i Mac Intel: la copia usa il formato della 1.5, che
# ce l'ha su tutti i sistemi. La copia non blocca il database vero, quindi la build può partire.
# Uso: ./scripts/vista.sh   oppure   ./scripts/vista.sh -c "select ..."
set -euo pipefail
cd "$(dirname "$0")/.."
copia="$PWD/data/vista.duckdb"
mkdir -p data
# Come per dbt, un TCO_DUCKDB relativo parte dalla cartella dbt/.
(cd dbt && uv run python ../scripts/copia_per_vista.py "${TCO_DUCKDB:-../data/tco.duckdb}" "$copia")
[ $# -gt 0 ] || {
  echo "Interfaccia su http://localhost:4213 - per chiudere scrivi .quit"
  set -- -ui
}
# Niente -readonly: l'interfaccia deve creare il database delle sue impostazioni.
exec uvx --from duckdb-cli@1.5.4 duckdb "$copia" "$@"
