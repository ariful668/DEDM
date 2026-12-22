"""DEDM | one isolated child per job. URLs arrive over stdin, never argv."""
import json
import os
import re
import shutil
import sys
import urllib.parse
from pathlib import Path

HEIGHTS = {f"Up to {n}p": n for n in (4320, 2160, 1440, 1080, 720, 480, 360)}
PROFILES = ("Best video", *HEIGHTS, "Audio only", "Direct file")
LIMITS = {"Unlimited": None, "1 MiB/s": 1048576, "5 MiB/s": 5242880, "10 MiB/s": 10485760}


def valid(url):
    try:
        u = urllib.parse.urlsplit(url)
        return (u.scheme in ("http", "https") and bool(u.hostname) and
                u.username is None and u.password is None and u.port != 0 and
                "\\" not in url and not any(ord(c) < 33 for c in url))
    except ValueError:
        return False


def retainable(url):
    return valid(url) and not any(c in url for c in "?#")


def selector(profile):
    if profile == "Audio only":
        return "bestaudio/best"
    h = HEIGHTS.get(profile)
    limit = f"[height<={h}]" if h else ""
    return f"bestvideo{limit}+bestaudio/best{limit}"


def ffmpeg_dir():
    from media_tools import binary_path
    binary = binary_path()
    if binary.name == "ffmpeg.exe":
        return str(binary.parent)
    folder = Path(sys.prefix) / "dedm-tools" / binary.stem
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    if not target.exists():
        try:
            os.link(binary, target)
        except FileExistsError:
            pass
        except OSError:
            tmp = target.with_suffix(f".{os.getpid()}.tmp")
            shutil.copy2(binary, tmp)
            os.replace(tmp, target)
    return str(folder)


def emit(**data):
    print(json.dumps(data, ensure_ascii=True), flush=True)


def explain(error, message="", *, public=False):
    """Only return fixed text. Exception messages can contain private URLs."""
    from urllib.error import HTTPError
    from yt_dlp.networking.exceptions import HTTPError as MediaHTTPError
    from yt_dlp.utils import UnsupportedError

    seen = set()
    cause = error
    while cause is not None and id(cause) not in seen:
        seen.add(id(cause))
        if isinstance(cause, (MediaHTTPError, HTTPError)):
            return http_problem(cause.status, public)
        if isinstance(cause, UnsupportedError):
            return unsupported_page()
        if isinstance(cause, TimeoutError):
            return "Network timeout", "Check your connection and retry later."
        info = getattr(cause, "exc_info", None)
        cause = ((info and info[1]) or getattr(cause, "cause", None)
                 or cause.__cause__ or cause.__context__)

    # Some extractors report a failure to the logger without its original type.
    text = re.sub(r"https?://\S+", "", (message + " " + str(error)).lower())
    status = re.search(r"\bhttp (?:error |status )?([45]\d\d)\b", text)
    if status:
        return http_problem(int(status[1]), public)
    if "unsupported url" in text or "no video" in text:
        return unsupported_page()
    if "drm" in text:
        return "DRM protected", "Use the provider's own offline player if available."
    if any(s in text for s in ("sign in", "login required", "log in")):
        return http_problem(401)
    if "timed out" in text:
        return "Network timeout", "Check your connection and retry later."
    if "certificate verify failed" in text:
        return "Certificate error", "Check the address and your system clock."
    if "requested format" in text or "no formats" in text:
        return "Format unavailable", "Try Best video instead of a resolution cap."
    if "no space" in text:
        return "Disk full", "Free some space or choose another output folder."
    if "ffmpeg" in text:
        return "Conversion failed", "Check the FFmpeg installation and available disk space."
    return "Download failed", "Check the link, network connection and output folder."


def unsupported_page():
    return "Unsupported page", ("No supported video was found at this address. Open the DEDM extension "
                                "on the video tab to check for the site's own download control.")


def http_problem(status, public=False):
    if public and status == 403:
        return "HTTP 403 · Media request denied", (
            "The provider refused this request. For public videos, Resume or retry refreshes "
            "the media links for the same selection. If access remains restricted, use the provider's offline option.")
    if status in (401, 403):
        return f"HTTP {status} · Access restricted", (
            "Your sign-in stays in the browser. Try Download with Chrome login in the DEDM extension "
            "or use the provider's Offline option.")
    if status in (404, 410):
        return f"HTTP {status} · Not found", "Check whether the link has expired."
    if status == 429:
        return "HTTP 429 · Rate limited", "Wait before retrying and reduce concurrent downloads."
    if 500 <= status < 600:
        return f"HTTP {status} · Server error", (
            "The server returned an error to DEDM. Retry later. If the page works only while signed in, "
            "open the DEDM extension and try Download with Chrome login. Pairing does not transfer a login.")
    return f"HTTP {status}", "The server rejected the request. Check the supplied address."


def run(job):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from formats import safe_id, public_page
    choice = job.get("selection")
    if choice and (not public_page(job["url"]) or job["profile"] != "Best video" or
                   len(choice.split("+")) > 2 or not all(map(safe_id, choice.split("+")))):
        raise ValueError("Invalid format")
    folder = Path(job["folder"])
    folder.mkdir(parents=True, exist_ok=True)
    if not valid(job["url"]) or job["profile"] not in PROFILES:
        raise ValueError("Invalid input")
    marker = folder / ".pause"

    if job["profile"] == "Direct file":
        from urllib.error import HTTPError
        from direct import fetch
        try:
            fetch(job["url"], folder, LIMITS[job["limit"]], emit, job.get("connections", 8), job.get("name"))
        except HTTPError as exc:
            reason, hint = http_problem(exc.code)
            emit(stage="Failed", reason=reason, hint=hint)
        except Exception:
            if marker.exists():
                emit(stage="Paused")
            else:
                emit(stage="Failed", reason="Check file link, revision or storage")
        return

    import yt_dlp
    from yt_dlp.utils import DownloadCancelled

    def progress(p):
        if marker.exists():
            raise DownloadCancelled()
        if p["status"] == "downloading":
            emit(done=p.get("downloaded_bytes", 0),
                 total=p.get("total_bytes") or p.get("total_bytes_estimate"),
                 speed=p.get("speed"), eta=p.get("eta"))
        elif p["status"] == "finished":
            emit(stage="Processing")

    class Logger:
        message = ""
        def debug(self, msg):
            pass
        def warning(self, msg):
            pass
        def error(self, msg):
            self.message = msg

    log = Logger()
    settings = dict(logger=log, quiet=True, noprogress=True, noplaylist=True,
                    playlistend=1, max_downloads=1, windowsfilenames=True,
                    outtmpl=str(folder).replace("%", "%%") + "/%(title).80s [%(id).32s].%(ext)s",
                    continuedl=True, overwrites=False, retries=4, fragment_retries=4,
                    socket_timeout=15, concurrent_fragment_downloads=4,
                    skip_unavailable_fragments=False, progress_hooks=[progress],
                    ratelimit=LIMITS[job["limit"]], format=choice or selector(job["profile"]),
                    ffmpeg_location=ffmpeg_dir(), writesubtitles=job["subs"],
                    subtitleslangs=["en", "bn"], writeinfojson=False, cachedir=False)
    if job["profile"] == "Audio only":
        settings["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                                       "preferredquality": "192"}]
    try:
        with yt_dlp.YoutubeDL(settings) as ydl:
            info = ydl.extract_info(job["url"], download=True)
            if not info:
                raise ValueError("No video")
    except yt_dlp.utils.MaxDownloadsReached:
        pass
    except Exception as exc:
        if marker.exists():
            emit(stage="Paused")
        else:
            reason, hint = explain(exc, log.message, public=public_page(job["url"]))
            emit(stage="Failed", reason=reason, hint=hint)
        return
    files = [p for p in folder.iterdir() if p.is_file() and p.stat().st_size and
             p.suffix.lower() not in ("", ".pause", ".part", ".ytdl", ".vtt", ".srt", ".ass", ".ttml")
             and ".part-" not in p.name]
    if files:
        media = max(files, key=lambda p: p.stat().st_size)
        emit(stage="Complete", name=media.name, size=media.stat().st_size)
    else:
        emit(stage="Paused" if marker.exists() else "Failed", reason="No output file")


if __name__ == "__main__":
    try:
        run(json.loads(sys.stdin.buffer.readline()))
    except Exception:
        emit(stage="Failed", reason="Check setup and output folder")

