"""Manual EEA load. Exit code 2 (source unavailable) fails the task and is retried."""

import os
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PROJECT_ROOT = os.environ.get("TCO_ROOT", str(Path(__file__).resolve().parents[2]))

with DAG(
    dag_id="L0_T_EEA_VEICOLO",
    description="Immatricolazioni EEA: esecuzione manuale, la fonte si aggiorna una volta l'anno",
    schedule=None,
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Rome"),
    default_args={"retries": 2, "retry_delay": timedelta(hours=6)},
    tags=["eea"],
) as dag:
    BashOperator(
        task_id="L0_T_EEA_VEICOLO",
        bash_command="uv run tco-ingest eea",
        cwd=PROJECT_ROOT,
        env={"VIRTUAL_ENV": "", "PYTHONPATH": ""},
        append_env=True,
    )
