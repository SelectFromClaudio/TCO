"""Install the DuckDB S3 extension in the image, over HTTPS. DuckDB checks its signature."""

import gzip
import urllib.request
from pathlib import Path

import duckdb

with duckdb.connect() as con:
    version, platform = con.execute(
        "select library_version, (select platform from pragma_platform()) from pragma_version()"
    ).fetchall()[0]
    url = f"https://extensions.duckdb.org/{version}/{platform}/httpfs.duckdb_extension.gz"
    file = Path("/tmp/httpfs.duckdb_extension")
    request = urllib.request.Request(url, headers={"User-Agent": "tco-open-data/0.1"})
    with urllib.request.urlopen(request, timeout=60) as response:
        file.write_bytes(gzip.decompress(response.read()))
    con.execute(f"install '{file}'")
    con.execute("load httpfs")
    file.unlink()
