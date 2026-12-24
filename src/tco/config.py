"""Runtime configuration, read from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """`data_root` is a local path or an `s3://bucket/prefix` URI."""

    data_root: str = "data"

    @property
    def raw_root(self) -> str:
        return f"{self.data_root.rstrip('/')}/raw"


def load_settings() -> Settings:
    return Settings(data_root=os.environ.get("TCO_DATI", "data"))
