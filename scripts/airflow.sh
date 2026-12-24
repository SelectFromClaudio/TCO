#!/usr/bin/env bash
# Avvia Airflow con i DAG del progetto; con argomenti esegue quel comando di Airflow.
# Uso: ./scripts/airflow.sh   oppure   ./scripts/airflow.sh dags list
set -euo pipefail
cd "$(dirname "$0")/.."
export AIRFLOW_HOME="${AIRFLOW_HOME:-$PWD/.airflow}"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/airflow/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
[ $# -gt 0 ] || set -- standalone
exec uv run --project airflow airflow "$@"
