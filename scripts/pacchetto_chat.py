"""Zip of the chat function: same sources, same bytes, so an unchanged release is recognised.

Usage: uv run python scripts/pacchetto_chat.py OUTPUT.zip
boto3 is already in the Lambda runtime; DuckDB has the version of uv.lock.
"""

import base64
import hashlib
import subprocess
import sys
import tempfile
import zipfile
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(output: Path) -> str:
    """Write the zip and return its SHA-256 as AWS Lambda shows it."""
    with tempfile.TemporaryDirectory() as folder:
        command = ["uv", "pip", "install", "-q", "--target", folder, "--no-deps"]
        command += ["--only-binary", ":all:", "--python-version", "3.12"]
        command += ["--python-platform", "x86_64-manylinux_2_28", f"duckdb=={version('duckdb')}"]
        subprocess.run(command, check=True)
        files = {p.relative_to(folder): p for p in Path(folder).rglob("*")}
        source = ROOT / "infra/chat"
        files |= {p.relative_to(source): p for p in (source / "chat").iterdir()}
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, path in sorted(files.items()):
                if path.is_file() and "__pycache__" not in name.parts and name.name != ".lock":
                    entry = zipfile.ZipInfo(name.as_posix(), (2020, 1, 1, 0, 0, 0))
                    entry.external_attr = 0o644 << 16
                    archive.writestr(entry, path.read_bytes(), zipfile.ZIP_DEFLATED, 9)
    return base64.b64encode(hashlib.sha256(output.read_bytes()).digest()).decode()


if __name__ == "__main__":
    print(build(Path(sys.argv[1])))
