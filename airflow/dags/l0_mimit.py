"""Daily MIMIT extraction. The build DAG starts when it succeeds."""

from airflow.sdk import DAG
from comune import L0_MIMIT, POOL, START, project_task, wait_for_build

with DAG(
    dag_id="L0_MIMIT",
    description="Prezzi e anagrafica del giorno; fallisce se il MIMIT serve ancora il file vecchio",
    schedule="10 9 * * *",  # prices in force at 8:00, Rome time
    start_date=START,
    catchup=False,  # the daily URL only serves the latest file: past days need the archive
    max_active_runs=1,
    tags=["mimit", "l0"],
):
    project_task(
        "L0_MIMIT",
        "uv run tco-ingest mimit-daily --require-fresh",
        retries=6,  # up to three hours of delay
        wait_minutes=30,
        outlets=[L0_MIMIT],
        pool=POOL,
        pre_execute=wait_for_build,
    )
