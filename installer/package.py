"""Build the Windows x64 application archive with pinned Python and wheels."""
from pathlib import Path
import hashlib
import tempfile
import subprocess
import sys
import urllib.request
import zipfile

root = Path(__file__).resolve().parents[1]
build = root / "installer/build"
build.mkdir(exist_ok=True)
runtime = build / "python-3.12.10-embed-amd64.zip"
if not runtime.exists():
    urllib.request.urlretrieve("https://www.python.org/ftp/python/3.12.10/" + runtime.name, runtime)
if hashlib.sha256(runtime.read_bytes()).hexdigest() != "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3":
    raise SystemExit("Unexpected Python archive")
staging = tempfile.TemporaryDirectory(dir=build)
packages = Path(staging.name) / "packages"
subprocess.run([sys.executable, "-I", "-m", "pip", "--isolated", "install", "--no-compile",
                "--no-input", "--disable-pip-version-check", "--require-hashes", "--target",
                str(packages), "-r", str(root / "installer/windows.lock")], check=True)
with zipfile.ZipFile(build / "application.zip", "w", zipfile.ZIP_DEFLATED) as out:
    with zipfile.ZipFile(runtime) as archive:
        for name in archive.namelist():
            if name != "python312._pth":
                out.writestr("runtime/" + name, archive.read(name))
    out.writestr("runtime/python312._pth", "python312.zip\n.\npackages\n..\n")
    for file in packages.rglob("*"):
        if not file.is_file():
            continue
        rel = file.relative_to(packages)
        if rel.parts[0] == "bin" or rel.name.startswith("ffmpeg-win-"):
            continue
        out.write(file, "runtime/packages/" + rel.as_posix())
    for name in ("DEDM.pyw", "bridge.py", "engine.py", "direct.py", "manager.py", "formats.py",
                 "dedm_cli.py", "media_tools.py", "appearance.js", "appearance.css",
                 "extension/file.html", "extension/file.js", "extension/capture.js", "convert_ui.py", "view.html", "view.js", "LICENSE", "README.md",
                 "extension/manifest.json", "extension/overlay.js", "extension/pair.html",
                 "extension/pair.js", "extension/worker.js", "installer/windows.lock"):
        out.write(root / name, name)
    out.write(build / "DEDM.exe", "DEDM.exe")
staging.cleanup()
