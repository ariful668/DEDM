"""Bounded HTTP transfers. Only combine ranges with a matching strong ETag."""
import hashlib
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit, unquote
from urllib.request import Request, urlopen

CHUNK = 64 * 1024


class Paused(Exception):
    pass


def safe_name(url):
    name = unquote(urlsplit(url).path.rsplit("/", 1)[-1])
    name = re.sub(r'[^\w .()-]', '_', name).strip(". ")[:120].rstrip(". ") or "download.bin"
    if re.fullmatch(r"(?:con|prn|aux|nul|com\d|lpt\d)", name.split(".")[0].strip(), re.I):
        name = "_" + name
    if Path(name).suffix.lower() not in {
        ".mp4", ".mp3", ".m4a", ".mov", ".mkv", ".webm", ".flac", ".ogg", ".avi",
        ".wav", ".pdf", ".zip", ".tar", ".gz", ".7z", ".rar", ".txt", ".csv", ".json",
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".docx", ".xlsx", ".pptx", ".epub"
    }:
        name += ".download"
    return name


def fetch(url, folder, limit, emit, connections=8, filename=None):
    stop = threading.Event()
    lock = threading.Lock()
    begin = time.monotonic()
    progress = [0, 0, 0.0]
    marker = folder / ".pause"
    cache = folder / ".segments"
    cache.mkdir(exist_ok=True)
    dest = folder / safe_name("https://localhost/" + filename if filename else url)
    if dest.exists():
        raise FileExistsError()

    def check():
        if marker.exists():
            raise Paused()
        if stop.is_set():
            raise OSError("Stopped")

    def request(**headers):
        check()
        req = Request(url, headers={"Accept-Encoding": "identity", **headers})
        response = urlopen(req, timeout=18)
        if (urlsplit(response.url).scheme not in ("http", "https") or
                (url.startswith("https://") and not response.url.startswith("https://")) or
                response.headers.get_content_type() == "text/html" or
                response.headers.get("Content-Encoding", "identity") != "identity"):
            response.close()
            raise OSError("Expected a direct file")
        return response

    def copy(response, path, expected, append):
        remaining = expected
        with path.open("ab" if append else "wb") as out:
            while remaining is None or remaining:
                check()
                data = response.read(min(CHUNK, remaining) if remaining else CHUNK)
                if not data:
                    if remaining:
                        raise OSError("Incomplete response")
                    break
                out.write(data)
                if remaining is not None:
                    remaining -= len(data)
                with lock:
                    progress[0] += len(data)
                    progress[1] += len(data)
                    elapsed = max(.01, time.monotonic() - begin)
                    delay = progress[1] / limit - elapsed if limit else 0
                    if elapsed - progress[2] >= .1 or progress[0] == total:
                        speed = progress[1] / elapsed
                        emit(done=progress[0], total=total, speed=speed,
                             eta=int((total - progress[0]) / speed) if total else None)
                        progress[2] = elapsed
                if delay > 0:
                    time.sleep(delay)

    try:
        probe = request(Range="bytes=0-0")
    except HTTPError as exc:
        if exc.code != 416:
            raise
        exc.close()
        probe = request()
    parts = []
    with probe:
        tag = probe.headers.get("ETag", "")
        match = re.fullmatch(r"bytes 0-0/(\d+)", probe.headers.get("Content-Range", ""))
        segmented = probe.status == 206 and match and re.fullmatch(r'"[!#-~]+"', tag)
        if probe.status == 200:
            total = int(probe.headers.get("Content-Length", 0)) or None
            parts.append(cache / "single")
            copy(probe, parts[0], total, False)
        elif probe.status != 206:
            raise OSError("Unexpected response")
    if segmented:
        total = int(match[1])
        # Let idle workers take another chunk instead of waiting for a slow quarter.
        # Keep both request count and cache file count bounded for large downloads.
        workers = min(32, max(1, int(connections)))
        target = 4 * 1024 * 1024
        chunks = min(64, max(4, (total + target - 1) // target))
        width = max(256 * 1024, (total + chunks - 1) // chunks)
        ranges = [(pos, min(pos + width, total) - 1) for pos in range(0, total, width)]
        # Separate partial data across revisions. Do not store URL, ETag or access tokens.
        prefix = hashlib.sha256(f"{url}\n{tag}\n{total}".encode()).hexdigest()[:32]
        parts = [cache / f"{prefix}-{left}-{right}" for left, right in ranges]
        for part, (left, right) in zip(parts, ranges):
            if part.exists():
                size = part.stat().st_size
                if size > right - left + 1:
                    raise OSError("Invalid partial file")
                progress[0] += size

        def transfer(pair):
            part, (first, last) = pair
            try:
                for attempt in range(3):
                    check()
                    start = first + (part.stat().st_size if part.exists() else 0)
                    if start > last:
                        return
                    try:
                        with request(Range=f"bytes={start}-{last}", **{"If-Range": tag}) as r:
                            if (r.status != 206 or r.headers.get("ETag") != tag or
                                    r.headers.get("Content-Range") != f"bytes {start}-{last}/{total}"):
                                raise ValueError("Source changed")
                            copy(r, part, last - start + 1, True)
                            return
                    except HTTPError:
                        raise
                    except OSError:
                        if attempt == 2:
                            raise
                        time.sleep(1 + attempt)
            except Exception:
                stop.set()
                raise

        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(transfer, zip(parts, ranges)))
    elif not parts:
        with request() as single:
            if single.status != 200:
                raise OSError("Expected a complete response")
            total = int(single.headers.get("Content-Length", 0)) or None
            parts = [cache / "single"]
            copy(single, parts[0], total, False)

    check()
    emit(stage="Processing")
    temp = cache / "assembled"
    digest = hashlib.sha256()
    with temp.open("wb") as out:
        for part in parts:
            with part.open("rb") as stream:
                while data := stream.read(1024 * 1024):
                    check()
                    digest.update(data)
                    out.write(data)
    if total is not None and temp.stat().st_size != total:
        raise OSError("Incorrect final size")
    if os.name == "nt":
        with open(str(temp) + ":Zone.Identifier", "w", encoding="ascii") as zone:
            zone.write("[ZoneTransfer]\nZoneId=3\n")
    temp.rename(dest)
    for part in parts:
        part.unlink(missing_ok=True)
    emit(stage="Complete", size=dest.stat().st_size, name=dest.name, sha256=digest.hexdigest())

