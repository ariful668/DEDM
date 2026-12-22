"""Exercise the opted-in extension in disposable Chromium with a slow local file."""
import contextlib
import hashlib
import json
import queue
import shutil
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from bridge import listen
from manager import Manager

ROOT = Path(__file__).resolve().parent
file = bytes(range(256))*8192


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        if self.path == "/":
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b'<a download href="/demo.pdf">Download</a>')
            return
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Disposition", "attachment; filename=demo.pdf")
        self.send_header("Content-Length", str(len(file)))
        self.end_headers()
        try:
            for i in range(0, len(file), 32768):
                self.wfile.write(file[i:i+32768])
                time.sleep(.045)
        except ConnectionError:
            pass


with contextlib.ExitStack() as stack:
    tmp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
    manager = Manager(tmp/"queue.json")
    manager._dest = tmp
    server, code = listen(queue.Queue(), 0, manager._accept_file)
    stack.callback(server.server_close)
    stack.callback(server.shutdown)
    site = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Fixture))
    threading.Thread(target=site.serve_forever, daemon=True).start()
    stack.callback(site.shutdown)
    ext = tmp / "extension"
    shutil.copytree(ROOT/"extension", ext)
    for f in (ext/"capture.js", ext/"worker.js", ext/"pair.js"):
        f.write_text(f.read_text("utf-8-sig").replace(":49683/", f":{server.server_port}/"), "utf8")
    # Model a profile that already granted the optional downloads permission.
    manifest = json.loads((ext/"manifest.json").read_text())
    manifest["permissions"].extend(manifest.pop("optional_permissions"))
    (ext/"manifest.json").write_text(json.dumps(manifest))
    pw = stack.enter_context(sync_playwright())
    ctx = pw.chromium.launch_persistent_context(
        str(tmp/"profile"), headless=True, channel="chromium", accept_downloads=True,
        args=[f"--disable-extensions-except={ext}", f"--load-extension={ext}"])
    stack.callback(ctx.close)
    ctx.set_default_timeout(9000)
    worker = next(iter(ctx.service_workers), None) or ctx.wait_for_event("serviceworker")
    popup = ctx.new_page()
    popup.goto(worker.url.rsplit("/", 1)[0]+"/pair.html")
    popup.locator("#token").fill(code)
    popup.locator("#save").click()
    expect(popup.locator("#status")).to_contain_text("Verified")
    popup.locator("#capture").check()
    page = ctx.new_page()
    page.goto(f"http://127.0.0.1:{site.server_port}/")
    popup.get_by_text("Capture exclusions", exact=True).click()
    popup.locator("#skip-domains").fill("127.0.0.1")
    popup.locator("#apply-rules").click()
    expect(popup.locator("#rule-status")).to_contain_text("saved")
    before = ctx.pages
    with page.expect_download() as browser:
        page.locator("a").click()
    assert browser.value.path().read_bytes() == file
    assert ctx.pages == before and not manager.snapshot()["rows"]
    print("PASS excluded domain stays in browser without a review or queue entry")
    popup.reload()
    popup.get_by_text("Capture exclusions", exact=True).click()
    expect(popup.locator("#skip-domains")).to_have_value("127.0.0.1")
    popup.locator("#skip-domains").fill("")
    popup.locator("#apply-rules").click()
    expect(popup.locator("#rule-status")).to_contain_text("saved")
    with ctx.expect_page() as opened, page.expect_download() as original:
        page.locator("a").click()
    review = opened.value
    expect(review.locator("#send")).to_be_enabled()
    assert not manager.snapshot()["rows"]
    review.locator("#keep").click()
    assert original.value.path().read_bytes() == file
    print("PASS keep in browser resumes the original file")
    with ctx.expect_page() as opened:
        page.locator("a").click()
    review = opened.value
    expect(review.locator("#send")).to_be_enabled()
    expect(review.locator("#category")).to_have_value("Documents")
    with review.expect_event("close"):
        review.locator("#send").click()
    assert len(manager.snapshot()["rows"])==1
    for _ in range(120):
        manager._tick()
        row = manager.snapshot()["rows"][0]
        if row["stage"] in ("Complete","Failed"):
            break
        time.sleep(.1)
    assert row["stage"]=="Complete", row["stage"]
    assert row["sha256"]==hashlib.sha256(file).hexdigest()
    assert (tmp/"Documents"/row["key"]/row["name"]).read_bytes()==file
    print("PASS captured transfer, manual acceptance, category and exact bytes")
