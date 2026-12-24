"""Small HTTP helper: retries, resume, and checks that a response really is data."""

import time
import urllib.error
import urllib.request
from pathlib import Path

USER_AGENT = "tco-open-data/0.1"
CHUNK = 1 << 20


class SourceUnavailableError(RuntimeError):
    """The source did not answer with usable data."""


class NotPublishedError(SourceUnavailableError):
    """The file does not exist (HTTP 404): it may be published later."""


def _open(url: str, offset: int, timeout: float):
    headers = {"User-Agent": USER_AGENT}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout)


def download(url: str, target: Path, attempts: int = 5, timeout: float = 60) -> Path:
    """Download to `target`, resuming a partial `.part` file after a dropped connection."""
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    last_error: Exception | None = None
    for attempt in range(attempts):
        offset = part.stat().st_size if part.exists() else 0
        try:
            with _open(url, offset, timeout) as response:
                resumed = response.status == 206
                expected = int(response.headers.get("Content-Length") or 0)
                expected += offset if resumed and expected else 0
                with part.open("ab" if resumed else "wb") as out:
                    while chunk := response.read(CHUNK):
                        out.write(chunk)
            if expected and part.stat().st_size != expected:
                raise OSError(f"got {part.stat().st_size} of {expected} bytes")
            part.replace(target)
            return target
        except urllib.error.HTTPError as error:
            if error.code == 416:  # the partial file does not match the remote one any more
                part.unlink(missing_ok=True)
            elif error.code == 404:
                raise NotPublishedError(f"{url}: HTTP 404") from error
            elif error.code < 500:
                raise SourceUnavailableError(f"{url}: HTTP {error.code}") from error
            last_error = error
        except OSError as error:
            last_error = error
        if attempt < attempts - 1:
            time.sleep(2**attempt)
    raise SourceUnavailableError(f"{url}: {last_error}") from last_error


def fetch_bytes(url: str, attempts: int = 3, timeout: float = 60) -> tuple[bytes, str]:
    """Return body and content type. HTTP errors and HTML pages are handled by the caller."""
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with _open(url, 0, timeout) as response:
                return response.read(), response.headers.get("Content-Type", "")
        except OSError as error:
            last_error = error
            if attempt < attempts - 1:
                time.sleep(2**attempt)
    raise SourceUnavailableError(f"{url}: {last_error}") from last_error
