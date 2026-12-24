"""Quarterly MIMIT archive: fills the days on which the daily extraction did not run."""

from datetime import timedelta

from airflow.sdk import DAG, Param
from comune import L0_MIMIT, POOL, START, project_task, wait_for_build

with DAG(
    dag_id="L0_MIMIT_ARCHIVIO",
    description="Ultimo trimestre chiuso; saltato se non è pubblicato o è già caricato",
    schedule="30 11 * * 1",  # the publication date is not announced: check every Monday
    start_date=START,
    catchup=False,
    max_active_runs=1,
    params={
        "anno": Param(
            None, type=["null", "integer"], minimum=2015, description="Vuoto: automatico"
        ),
        "trimestre": Param(None, type=["null", "integer"], minimum=1, maximum=4),
    },
    tags=["mimit", "l0"],
):
    project_task(
        "L0_MIMIT_ARCHIVIO",
        "uv run tco-ingest mimit-quarter"
        "{% if params.anno %} --year {{ params.anno }}{% endif %}"
        "{% if params.trimestre %} --quarter {{ params.trimestre }}{% endif %}",
        retries=3,
        wait_minutes=30,
        execution_timeout=timedelta(minutes=55),
        outlets=[L0_MIMIT],
        pool=POOL,
        pre_execute=wait_for_build,
    )
