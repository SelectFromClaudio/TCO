#!/usr/bin/env bash
# Avvia Airflow con i DAG del progetto; con argomenti esegue quel comando di Airflow.
# Uso: ./scripts/airflow.sh   oppure   ./scripts/airflow.sh dags list
set -euo pipefail
cd "$(dirname "$0")/.."
export AIRFLOW_HOME="${AIRFLOW_HOME:-$PWD/.airflow}"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/airflow/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
# La pagina web risponde solo a questo computer, non alla rete locale.
export AIRFLOW__API__HOST="${AIRFLOW__API__HOST:-127.0.0.1}"
if [ $# -eq 0 ]; then
  # Un posto solo: caricamenti MIMIT e build non girano mai insieme (ADR-011).
  uv run --project airflow airflow db migrate >/dev/null
  uv run --project airflow airflow pools set tco 1 "Caricamenti MIMIT e build, uno alla volta" >/dev/null
  set -- standalone
fi
exec uv run --project airflow airflow "$@"
