"""Run with the test installation's runtime/python.exe, in its installation directory."""
from pathlib import Path
import sys
import subprocess
import tempfile
import threading
import time

import webview
from manager import Manager, ROOT

assert Path(sys.executable).resolve().parent == ROOT / "runtime"
assert all(Path(entry).resolve().is_relative_to(ROOT) for entry in sys.path)
done = threading.Event()
with tempfile.TemporaryDirectory() as scratch:
    app = Manager(Path(scratch) / "queue.json")
    html = (ROOT / "view.html").read_text("utf-8-sig").replace(
        "/*APP*/", (ROOT / "view.js").read_text("utf-8-sig"))
    html = html.replace("</style>", (ROOT/"appearance.css").read_text("utf8") + "</style>")
    html = html.replace("</script>", "\n" + (ROOT/"appearance.js").read_text("utf8") + "</script>")
    window = webview.create_window("DEDM install test", html=html, js_api=app, hidden=True)
    app._window = window

    def check():
        try:
            for _ in range(60):
                if window.evaluate_js("document.getElementById('guide') && document.documentElement.dataset.ready") == "true":
                    done.set()
                    break
                time.sleep(.15)
        finally:
            window.destroy()

    webview.start(check, gui="edgechromium", private_mode=True)
    assert done.is_set(), "WebView2 did not reach desktop ready state"
    subprocess.run([sys.executable, "-I", "dedm_cli.py", "--help"], check=True)
    print("PASS standalone runtime, WebView2 and desktop bridge startup")
