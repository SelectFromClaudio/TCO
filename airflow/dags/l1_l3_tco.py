"""Build the database from L0, one layer at a time. The only DAG that writes to DuckDB."""

from airflow.sdk import DAG
from comune import L0_MIMIT, START, project_task

# Only the steps that read L0 are retried: elsewhere a failed test would just fail again.
STEPS = {"RF": 0, "SNAPSHOT": 1, "L1": 1, "L2": 0, "L3": 0}

with DAG(
    dag_id="L1_L3_TCO",
    description="Seed, snapshot e layer dbt con i loro test; parte quando L0 MIMIT è aggiornato",
    schedule=[L0_MIMIT],
    start_date=START,
    catchup=False,
    max_active_runs=1,  # DuckDB accepts a single writer
    tags=["dbt"],
):
    previous = None
    for step, retries in STEPS.items():
        task = project_task(step, f"./scripts/build.sh {step.lower()}", retries=retries)
        if previous:
            previous >> task
        previous = task
