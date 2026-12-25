"""Append-only L0 storage: Parquet files on the local filesystem or on S3."""

from datetime import date
from pathlib import Path

import pyarrow as pa
import pyarrow.fs as pafs
import pyarrow.parquet as pq

HASH_KEY = b"tco_content_hash"


def resolve(root: str) -> tuple[pafs.FileSystem, str]:
    """File system and path of a local folder or of an `s3://bucket/prefix` URI."""
    if "://" in root:
        return pafs.FileSystem.from_uri(root)
    return pafs.LocalFileSystem(), str(Path(root).resolve())


class RawStore:
    """One directory per table and extraction date, one immutable file per run."""

    def __init__(self, root: str) -> None:
        self.fs, self.base = resolve(root)

    def _partition(self, table: str, extraction_date: date) -> str:
        return f"{self.base}/{table}/DT_ESTRAZIONE={extraction_date.isoformat()}"

    def _files(self, directory: str) -> list[str]:
        selector = pafs.FileSelector(directory, allow_not_found=True)
        return [f.path for f in self.fs.get_file_info(selector) if f.path.endswith(".parquet")]

    def extraction_dates(self, table: str) -> list[str]:
        """Dates with at least one run, oldest first."""
        selector = pafs.FileSelector(f"{self.base}/{table}", allow_not_found=True, recursive=True)
        paths = [f.path for f in self.fs.get_file_info(selector) if f.path.endswith(".parquet")]
        return sorted({p.split("DT_ESTRAZIONE=")[1].split("/")[0] for p in paths})

    def latest_runs(self, table: str) -> dict[str, str]:
        """Newest run of every extraction date, oldest date first."""
        selector = pafs.FileSelector(f"{self.base}/{table}", allow_not_found=True, recursive=True)
        runs: dict[str, str] = {}
        for file in self.fs.get_file_info(selector):
            if file.path.endswith(".parquet"):
                day, name = file.path.split("DT_ESTRAZIONE=")[1].split("/")
                runs[day] = max(runs.get(day, ""), name.removesuffix(".parquet"))
        return dict(sorted(runs.items()))

    def latest_hash(self, table: str, extraction_date: date) -> str | None:
        """Content hash of the newest run: run ids sort chronologically."""
        files = sorted(self._files(self._partition(table, extraction_date)))
        if not files:
            return None
        metadata = pq.read_schema(files[-1], filesystem=self.fs).metadata or {}
        return metadata.get(HASH_KEY, b"").decode() or None

    def copy_to(self, target: "RawStore") -> list[str]:
        """Add these runs to another store, except those already there. Returns the new files."""
        copied = []
        selector = pafs.FileSelector(self.base, allow_not_found=True, recursive=True)
        for path in sorted(f.path for f in self.fs.get_file_info(selector)):
            if not path.endswith(".parquet"):
                continue
            relative = path.removeprefix(f"{self.base}/")
            table, partition, name = relative.split("/")
            day = date.fromisoformat(partition.removeprefix("DT_ESTRAZIONE="))
            data = pq.read_table(path, filesystem=self.fs, partitioning=None)
            content_hash = data.schema.metadata[HASH_KEY].decode()
            if target.append(table, day, name.removesuffix(".parquet"), data, content_hash):
                copied.append(relative)
        return copied

    def append(
        self, table: str, extraction_date: date, run_id: str, data: pa.Table, content_hash: str
    ) -> bool:
        """Write a run. Returns False when the same content is already the latest run."""
        if self.latest_hash(table, extraction_date) == content_hash:
            return False
        partition = self._partition(table, extraction_date)
        stamped = data.replace_schema_metadata({HASH_KEY: content_hash.encode()})
        final = f"{partition}/{run_id}.parquet"
        if not isinstance(self.fs, pafs.LocalFileSystem):
            # An S3 object appears only when complete: no temporary name, no delete permission.
            pq.write_table(stamped, final, filesystem=self.fs, compression="zstd")
            return True
        # The temporary name keeps an interrupted local write out of the *.parquet glob.
        self.fs.create_dir(partition, recursive=True)
        pq.write_table(stamped, f"{final}.tmp", filesystem=self.fs, compression="zstd")
        self.fs.move(f"{final}.tmp", final)
        return True
