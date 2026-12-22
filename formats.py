"""Public video metadata. Only labels and size information leave the desktop."""
import json
from pathlib import Path
import re
import subprocess
import sys


def public_page(url):
    return isinstance(url, str) and bool(re.fullmatch(
        r"https://(?:(?:(?:www\.|m\.)?youtube\.com/watch\?v=|youtu\.be/)[\w-]{11}|"
        r"(?:www\.)?vimeo\.com/[0-9]{1,15})", url, re.ASCII))


def safe_id(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}", value))


def size(fmt, duration):
    for name in ("filesize", "filesize_approx"):
        n = fmt.get(name)
        if isinstance(n, (float, int)) and 0 < n < 2**53:
            return int(n), name != "filesize"
    # yt-dlp reports total bitrate in decimal kilobits per second.
    rate = fmt.get("tbr")
    if (isinstance(rate, (int, float)) and 0 < rate < 10**8 and
            isinstance(duration, (int, float)) and 0 < duration < 10**7):
        estimate = int(rate * duration * 125)
        if 0 < estimate < 2**53:
            return estimate, True
    return None, False


def describe(info):
    formats = [f for f in info.get("formats", []) if not f.get("has_drm") and
               safe_id(f.get("format_id")) and f.get("protocol") in
               ("https", "http", "m3u8_native", "m3u8", "http_dash_segments")]
    from yt_dlp.utils import get_compatible_ext
    tracks = [f for f in reversed(formats) if f.get("vcodec") == "none"
              and f.get("acodec") not in (None, "none")]
    result = []
    for f in reversed(formats):
        codec = f.get("vcodec")
        if not codec or codec == "none":
            continue
        video_only = f.get("acodec") == "none"
        n, approx = size(f, info.get("duration"))
        ident = f["format_id"]
        container = f.get("ext", "")
        if video_only and tracks:
            # Prefer a matching audio container, then predict the actual muxer's choice.
            preferred = {"mp4": ("m4a", "mp4"), "webm": ("webm",)}.get(container, ())
            audio = next((t for t in tracks if t.get("ext") in preferred), tracks[0])
            container = get_compatible_ext(vcodecs=[codec], acodecs=[audio["acodec"]],
                                           vexts=[container], aexts=[audio.get("ext", "")])
            extra, _ = size(audio, info.get("duration"))
            n = n + extra if n and extra else None
            approx = True
            ident += "+" + audio["format_id"]
        height = f.get("height")
        fps = f.get("fps")
        label = f"{height}p" if height else str(f.get("resolution") or "Video")
        if fps:
            label += f" {fps} fps"
        label += f" · {str(codec).split('.')[0]} · {container}"
        if video_only and not tracks:
            label += " · no audio"
        result.append(dict(id=ident, label=label[:120], bytes=n, estimated=bool(n and approx)))
    return dict(title=str(info.get("title", ""))[:180], formats=result)


def inspect_page(url):
    if not public_page(url):
        raise ValueError("Unsupported page")
    py = Path(sys.executable).with_name("python.exe") if sys.platform == "win32" else sys.executable
    proc = subprocess.run([py, "-I", __file__], input=url.encode(), stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, timeout=32, check=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return json.loads(proc.stdout)


if __name__ == "__main__":
    import yt_dlp
    page = sys.stdin.read()
    if not public_page(page):
        sys.exit(1)
    with yt_dlp.YoutubeDL(dict(quiet=True, no_warnings=True, noplaylist=True, playlistend=1,
                               cachedir=False, socket_timeout=7, retries=1, extractor_retries=1,
                               skip_download=True, allowed_extractors=["youtube", "vimeo"])) as client:
        info = client.extract_info(page, download=False)
        if info.get("is_live") or info.get("_type") == "playlist":
            sys.exit(1)
        print(json.dumps(describe(info), ensure_ascii=True))
