"""Download the page data computed by AWS Lambda; run the function first if they are not current.

Usage: uv run python scripts/dati_da_aws.py OUTPUT --bucket NAME --commit SHA [--da-zero]
Current means: computed today, by the code of this commit. Needs the AWS CLI and its credentials.
"""

import argparse
import json
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROME = ZoneInfo("Europe/Rome")
FUNCTION = "tco-giornaliera"
WAIT, PAUSE = 16 * 60, 10  # seconds; the function stops by itself after 15 minutes


class JobError(RuntimeError):
    """The function did not produce usable data."""


def aws(*arguments: str, **options) -> subprocess.CompletedProcess:
    return subprocess.run(["aws", *arguments], capture_output=True, text=True, **options)


def read(bucket: str, name: str) -> dict | None:
    done = aws("s3", "cp", f"s3://{bucket}/pagina/{name}", "-")
    if done.returncode == 0:
        return json.loads(done.stdout)
    # Without permission to list the bucket, S3 answers 403 also for a missing file.
    if "404" in done.stderr or "403" in done.stderr:
        return None
    raise JobError(f"cannot read {name}: {done.stderr.strip()[-300:]}")


def is_current(result: dict | None, commit: str, now: datetime) -> bool:
    if result is None or result.get("commit") != commit:
        return False
    return datetime.fromisoformat(result["creato"]).astimezone(ROME).date() == now.date()


def run(bucket: str, from_zero: bool) -> dict:
    """Start the function without keeping a connection open, then wait for its result file."""
    request = uuid.uuid4().hex
    payload = json.dumps({"richiesta": request, "da_zero": from_zero})
    started = aws(
        *("lambda", "invoke", "--function-name", FUNCTION, "--invocation-type", "Event"),
        *("--cli-binary-format", "raw-in-base64-out", "--payload", payload, "/dev/null"),
    )
    if started.returncode:
        raise JobError(f"cannot start the function: {started.stderr.strip()[-300:]}")
    print(f"Function started, request {request}", flush=True)
    deadline = time.monotonic() + WAIT
    while time.monotonic() < deadline:
        time.sleep(PAUSE)
        for name in ("ultimo.json", "ultimo_errore.json"):
            result = read(bucket, name)
            if result and result.get("richiesta") == request:
                if "errore" in result:
                    raise JobError(f"the function failed ({result['errore']}): see its logs on AWS")
                return result
    raise JobError("no result in time: see the logs of the function on AWS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--da-zero", action="store_true")
    args = parser.parse_args()
    try:
        result = read(args.bucket, "ultimo.json")
        if args.da_zero or not is_current(result, args.commit, datetime.now(ROME)):
            result = run(args.bucket, args.da_zero)
        args.output.mkdir(parents=True)
        for name in result["file"]:
            source = f"s3://{args.bucket}/pagina/{result['cartella']}/{name}"
            aws("s3", "cp", source, str(args.output / name), check=True)
    except (JobError, subprocess.CalledProcessError) as error:
        print(f"Dati non disponibili, non pubblico: {error}", file=sys.stderr)
        return 1
    print(f"Data of {result['creato']}, last day {result['ultimo_giorno']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
