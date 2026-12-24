"""Print `true` when L0 holds at least one user scenario file, `false` otherwise."""

from tco.config import load_settings
from tco.ingestion.scenari import TABLE
from tco.storage import RawStore

print(str(bool(RawStore(load_settings().raw_root).extraction_dates(TABLE))).lower())
