"""Daily MIMIT load: L0 extraction, then SCD2 snapshot and dbt build."""

import os
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PROJECT_ROOT = os.environ.get("TCO_ROOT", str(Path(__file__).resolve().parents[2]))
# The tasks use the project's own uv environment, not Airflow's.
ENV = {"VIRTUAL_ENV": "", "PYTHONPATH": ""}

with DAG(
    dag_id="L0_L3_MIMIT",
    description="Prezzi carburanti: estrazione giornaliera e aggiornamento dei mart",
    schedule="10 9 * * *",  # regional averages are published from 08:30, Rome time
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Rome"),
    catchup=False,  # the daily URL only serves the latest file: past days need the archive
    max_active_runs=1,  # DuckDB accepts a single writer
    default_args={"retries": 3, "retry_delay": timedelta(minutes=15)},
    tags=["mimit"],
) as dag:
    extract = BashOperator(
        task_id="L0_MIMIT",
        bash_command="uv run tco-ingest mimit-daily",
        cwd=PROJECT_ROOT,
        env=ENV,
        append_env=True,
    )
    build = BashOperator(
        task_id="DBT_BUILD",
        # The trailing space stops Airflow from reading the .sh path as a Jinja template file.
        bash_command="./scripts/build.sh ",
        cwd=PROJECT_ROOT,
        env=ENV,
        append_env=True,
    )
    extract >> build
