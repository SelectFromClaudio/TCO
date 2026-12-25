"""Third-party files of the web page: fixed versions from npm, checked against their hash.

They are served by our own site, so visitors contact nobody else. No Node.js needed.
"""

import base64
import gzip
import hashlib
import re
import tarfile
from pathlib import Path

from tco.http import download

CACHE = Path(__file__).resolve().parents[1] / "data/cache/pagina"
PACKAGES = {
    "duckdb": (
        "https://registry.npmjs.org/@duckdb/duckdb-wasm/-/duckdb-wasm-1.33.1-dev57.0.tgz",
        "ndn5l2EHq1PEMvCg8G6lRV0vjhSUcbqdM/niNBTTqH4/PyyUUVKbge0uUyCnj27b9SF/CiqBwDsgKLTqBvaxdw==",
    ),
    "arrow": (
        "https://registry.npmjs.org/apache-arrow/-/apache-arrow-17.0.0.tgz",
        "X0p7auzdnGuhYMVKYINdQssS4EcKec9TCXyez/qtJt32DrIMGbzqiaMiQ0X6fQlQpw8Fl0Qygcv4dfRAr5Gu9Q==",
    ),
    "overpass": (
        "https://registry.npmjs.org/@fontsource-variable/overpass/-/overpass-5.3.1.tgz",
        "U3b+g98S8J5mNzrl/NhHfZSQTUiExVGJX1Qb8RGjVGWwbEHk0/YwOLioZiXCmBP1qGRqtY4l09lUye4LHPv6nw==",
    ),
}


def _read(package: str, *names: str) -> list[bytes]:
    url, expected = PACKAGES[package]
    archive = download(url, CACHE / url.rsplit("/", 1)[1])
    actual = base64.b64encode(hashlib.sha512(archive.read_bytes()).digest()).decode()
    if actual != expected:
        archive.unlink()
        raise RuntimeError(f"{url}: unexpected content, not used")
    with tarfile.open(archive) as tar:
        return [tar.extractfile(f"package/{name}").read() for name in names]


def install(folder: Path) -> None:
    folder.mkdir(parents=True)
    module, worker, engine = _read(
        "duckdb",
        "dist/duckdb-browser.mjs",
        "dist/duckdb-browser-eh.worker.js",
        "dist/duckdb-eh.wasm",
    )
    arrow, arrow_license = _read("arrow", "Arrow.es2015.min.js", "LICENSE.txt")
    font, font_license = _read("overpass", "files/overpass-latin-wght-normal.woff2", "LICENSE")

    # The packages are published for bundlers: Arrow is wrapped here as the module DuckDB imports.
    code = re.sub(
        r'import\*as (\w+) from"apache-arrow"', r'import \1 from"./arrow.js"', module.decode()
    )
    if 'from"apache-arrow"' in code:
        raise RuntimeError("duckdb-browser.mjs imports Arrow in an unexpected way")
    wrapped = (
        "const exports={},module={exports};(function(){"
        + re.sub(r"^//# sourceMappingURL.*$", "", arrow.decode(), flags=re.M)
        + "\n}).call(globalThis);export default exports;\n"
    )
    code = re.sub(r"^//# sourceMappingURL.*$", "", code, flags=re.M)
    (folder / "duckdb.js").write_text(code, encoding="utf-8")
    (folder / "arrow.js").write_text(wrapped, encoding="utf-8")
    (folder / "duckdb-worker.js").write_bytes(worker)
    (folder / "duckdb.wasm.gz").write_bytes(gzip.compress(engine, 9, mtime=0))
    (folder / "overpass.woff2").write_bytes(font)
    (folder / "LICENZE.txt").write_bytes(
        b"DuckDB-Wasm: MIT, https://github.com/duckdb/duckdb-wasm/blob/main/LICENSE\n\n"
        b"Apache Arrow\n\n" + arrow_license + b"\n\nOverpass\n\n" + font_license
    )
