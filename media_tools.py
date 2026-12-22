"""Fetch the pinned Windows media helper on first use in standalone installs."""
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.request
import zipfile

URL = ("https://files.pythonhosted.org/packages/d9/07/73b19acba7237928a8199c5526d9370b"
       "842bf51db457c4cbe835d7d2b9cd/imageio_ffmpeg-0.8.2-py3-none-win_amd64.whl")
DIGEST = "c5d528e1daa9c17c71d7a600c31e1a0983ca739a20dd014159b2b7431b0b1ea7"


def binary_path():
    runtime = Path(sys.executable).parent
    if not (runtime / "python312._pth").is_file():
        import imageio_ffmpeg
        return Path(imageio_ffmpeg.get_ffmpeg_exe())
    target = runtime / "tools" / "ffmpeg.exe"
    if target.is_file():
        return target
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        wheel = Path(tmp) / "media.whl"
        with urllib.request.urlopen(URL, timeout=45) as response, wheel.open("wb") as out:
            if response.url != URL:
                raise ValueError("Unexpected media source")
            for chunk in iter(lambda: response.read(1024 * 1024), b""):
                out.write(chunk)
                if out.tell() > 128 * 1024**2:
                    raise ValueError("Unexpected package size")
        with wheel.open("rb") as inp:
            if hashlib.file_digest(inp, "sha256").hexdigest() != DIGEST:
                raise ValueError("Invalid media package")
        staged = Path(tmp) / "ffmpeg.exe"
        with zipfile.ZipFile(wheel) as archive, staged.open("wb") as out:
            with archive.open("imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe") as inp:
                shutil.copyfileobj(inp, out)
        try:
            staged.rename(target)
        except FileExistsError:
            pass
    return target
