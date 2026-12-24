"""Shared by the DAGs: how a project command runs, and what happens when it fails for good.

Settings come from the environment: TCO_DATI (local folder or s3://bucket), TCO_AWS_PROFILE,
TCO_WEBHOOK_AVVISI (optional, Slack-style incoming webhook).
"""

import json
import logging
import os
import urllib.request
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import Asset
from airflow.sdk.exceptions import AirflowRescheduleException

PROJECT_ROOT = os.environ.get("TCO_ROOT", str(Path(__file__).resolve().parents[2]))
ON_S3 = os.environ.get("TCO_DATI", "").startswith("s3://")
START = pendulum.datetime(2026, 12, 1, tz="Europe/Rome")
# Written by the extractions, read by the only DAG that writes to DuckDB.
L0_MIMIT = Asset("tco://l0/mimit")
BUILD_DAG = "L1_L3_TCO"
# One slot, created by scripts/airflow.sh: MIMIT loads and build steps never run together.
POOL = "tco"


def wait_for_build(context) -> None:
    """Give the slot back if a build is halfway: it must find the same L0 from start to end.

    The slot is already ours, so no build step can start between this check and the load.
    """
    if context["ti"].get_dr_count(dag_id=BUILD_DAG, states=["running"]):
        logging.info("%s is running: trying again in a minute", BUILD_DAG)
        raise AirflowRescheduleException(pendulum.now("UTC").add(minutes=1))


def notify_failure(context) -> None:
    """Called once per task, after the last retry. Sends no data, paths or error text."""
    task = context["ti"]
    when = pendulum.now("Europe/Rome").strftime("%d/%m/%Y alle %H:%M")
    text = f"TCO: task {task.dag_id}.{task.task_id} fallito il {when}"
    logging.error(text)
    url = os.environ.get("TCO_WEBHOOK_AVVISI", "")
    if not url:
        return
    request = urllib.request.Request(
        url, json.dumps({"text": text}).encode(), {"Content-Type": "application/json"}
    )
    try:
        urllib.request.urlopen(request, timeout=10).close()
    except (OSError, ValueError) as error:
        # The URL is a secret: log only the kind of error.
        logging.error("Failure notice not delivered: %s", type(error).__name__)


def project_task(
    task_id: str, command: str, retries: int = 0, wait_minutes: int = 5, **options
) -> BashOperator:
    """Run a command in the project's own uv environment, not in Airflow's."""
    env = {"VIRTUAL_ENV": "", "PYTHONPATH": ""}
    if ON_S3:
        env |= {
            "DBT_TARGET": os.environ.get("DBT_TARGET", "s3"),
            "TCO_AWS_PROFILE": os.environ.get("TCO_AWS_PROFILE", "tco-pipeline"),
        }
        command = f"./scripts/con_aws.sh {command}"
    options.setdefault("execution_timeout", timedelta(minutes=30))
    return BashOperator(
        task_id=task_id,
        # The trailing space stops Airflow from reading a .sh path as a Jinja template file.
        bash_command=f"{command} ",
        cwd=PROJECT_ROOT,
        env=env,
        append_env=True,
        retries=retries,
        retry_delay=timedelta(minutes=wait_minutes),
        on_failure_callback=notify_failure,
        **options,
    )
