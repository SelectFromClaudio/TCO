"""Manual EEA load. Exit code 2 (source unavailable) fails the task and is retried."""

from airflow.sdk import DAG
from comune import START, project_task

with DAG(
    dag_id="L0_T_EEA_VEICOLO",
    description="Immatricolazioni EEA: esecuzione manuale, la fonte si aggiorna una volta l'anno",
    schedule=None,
    start_date=START,
    tags=["eea", "l0"],
):
    project_task("L0_T_EEA_VEICOLO", "uv run tco-ingest eea", retries=2, wait_minutes=360)
