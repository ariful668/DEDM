"""Optional extension integration test. Uses a disposable Chromium profile, localhost only."""
import contextlib
import json
import queue
import shutil
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import imageio_ffmpeg
from playwright.sync_api import sync_playwright, expect
from bridge import listen

ROOT = Path(__file__).resolve().parent


class Fixture(BaseHTTPRequestHandler):
    def do_HEAD(self):
        if self.path.split("?")[0] == "/variant.webm":
            self.send_response(200)
            self.send_header("Content-Type", "video/webm")
            self.send_header("Content-Length", str(len(self.server.variant)))
            self.end_headers()
            return
        if self.path != "/member.webm" or self.headers.get("Cookie") != "test_session=yes":
            self.send_error(405)
            return
        self.send_response(200)
        self.send_header("Content-Type", "video/webm")
        self.send_header("Content-Length", str(len(self.server.media)))
        self.end_headers()

    def do_GET(self):
        if self.path.split("?")[0] == "/variant.webm":
            self.send_response(200)
            self.send_header("Content-Type", "video/webm")
            self.send_header("Content-Length", str(len(self.server.variant)))
            self.end_headers()
            self.wfile.write(self.server.variant)
            return
        if self.path == "/signed-in":
            self.send_response(302)
            self.send_header("Set-Cookie", "test_session=yes; Path=/; HttpOnly; SameSite=Strict")
            self.send_header("Location", "/lesson")
            self.end_headers()
            return
        if self.path in ("/lesson", "/official.webm", "/member.webm") and self.headers.get("Cookie") != "test_session=yes":
            self.send_error(401)
            return
        if self.path == "/official.webm":
            self.server.saves += 1
            self.send_response(200)
            self.send_header("Content-Type", "video/webm")
            self.send_header("Content-Disposition", 'attachment; filename="lesson.webm"')
            self.send_header("Content-Length", str(len(self.server.media)))
            self.end_headers()
            self.wfile.write(self.server.media)
            return
        if self.path in ("/fixture.webm", "/member.webm"):
            self.send_response(200)
            self.send_header("Content-Type", "video/webm")
            self.send_header("Content-Length", str(len(self.server.media)))
            self.end_headers()
            self.wfile.write(self.server.media)
            return
        html = b"""<!doctype html><title>DEDM test</title>
        <style>video{width:480px;height:270px;background:#222;display:block}</style>
        <div id="player"></div>
        <script>
        const root = document.getElementById("player").attachShadow({mode:"open"});
        setTimeout(() => {
          const v = document.createElement("video");
          v.src = "/fixture.webm";
          v.preload = "auto";
          v.controls = true;
          root.append(v);
        }, 125);
        </script>"""
        if self.path == "/lesson":
            html = b"""<!doctype html><title>Lesson</title>
            <iframe width="540" height="310" src="/player"></iframe>
            <a download hidden href="/official.webm">Download video</a>
            <button disabled>Download lesson</button>
            <a href="/notes.pdf" download>Download lesson notes</a>
            <a download id="official" href="/official.webm">Download lesson video</a>"""
        elif self.path == "/player":
            html = b"""<!doctype html><title>Embedded player</title>
            <video src="/fixture.webm" width="480" height="270" controls controlslist="nodownload"></video>"""
        elif self.path != "/":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    def log_message(self, *args):
        pass


def main():
    offers = queue.Queue()
    server, code = listen(offers, 0)
    with contextlib.ExitStack() as stack:
        stack.callback(server.server_close)
        stack.callback(server.shutdown)
        site = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Fixture))
        site.saves = 0
        site.media = subprocess.check_output([
            imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi",
            "-i", "color=c=blue:size=480x270:duration=1", "-c:v", "libvpx", "-f", "webm", "-"])
        site.variant = subprocess.check_output([
            imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi",
            "-i", "color=c=green:size=640x360:duration=1", "-c:v", "libvpx", "-f", "webm", "-"])
        threading.Thread(target=site.serve_forever, daemon=True).start()
        stack.callback(site.shutdown)
        tmp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        ext = tmp / "extension"
        shutil.copytree(ROOT/"extension", ext)
        # Do not connect to a live user's app on the production port.
        for f in (ext/"worker.js", ext/"pair.js", ext/"capture.js"):
            f.write_text(f.read_text("utf-8-sig").replace(":49683/", f":{server.server_port}/"), "utf8")
        pw = stack.enter_context(sync_playwright())
        ctx = pw.chromium.launch_persistent_context(
            str(tmp/"profile"), headless=True, channel="chromium",
            args=[f"--disable-extensions-except={ext}", f"--load-extension={ext}"])
        stack.callback(ctx.close)
        ctx.set_default_timeout(6500)
        worker = next(iter(ctx.service_workers), None) or ctx.wait_for_event("serviceworker")
        popup = ctx.new_page()
        popup.goto(worker.url.rsplit("/", 1)[0]+"/pair.html")
        manifest = json.loads((ext / "manifest.json").read_bytes())
        expect(popup.locator("#version")).to_have_text("v" + manifest["version"])
        expect(popup.locator("#status")).to_have_text("No pairing code.")
        popup.locator("#token").fill("f"*40)
        popup.locator("#save").click()
        expect(popup.locator("#status")).to_contain_text("Could not verify")
        popup.locator("#token").fill(code)
        popup.locator("#save").click()
        expect(popup.locator("#status")).to_contain_text("Verified.")
        assert server.paired.is_set() and offers.empty()
        print("PASS rejected invalid code, verified new code, no URL submitted on pair")
        media = ctx.new_page()
        url = f"http://127.0.0.1:{site.server_port}/"
        media.goto(url)
        button = media.locator("[data-dedm-overlay]")
        expect(button).to_be_visible()
        expect(button).to_have_count(1)
        assert offers.empty()
        button.click()
        assert offers.get(timeout=5) == url+"fixture.webm"
        assert offers.empty()
        print("PASS dynamic video in open shadow DOM, click sends exactly one media link")
        video = media.locator("video")
        expect(video).to_have_js_property("videoWidth", 480)
        video.evaluate("v => v.controlsList.add('nodownload')")
        expect(button).to_have_attribute("data-state", "restricted")
        expect(button).to_be_visible()
        button.click()
        expect(button).to_have_attribute("data-info", "open")
        assert offers.empty()
        media.keyboard.press("Escape")
        expect(button).not_to_have_attribute("data-info", "open")
        video.evaluate("v => v.controlsList.remove('nodownload')")
        expect(button).to_have_attribute("data-state", "ready")
        button.click()
        assert offers.get(timeout=5) == url+"fixture.webm"
        assert offers.empty()
        print("PASS restricted player shows dismissible info without sending a URL, recovers after change")

        for endpoint in ("lesson", "official.webm", "member.webm"):
            try:
                urlopen(url + endpoint, timeout=3).close()
            except HTTPError as exc:
                assert exc.code == 401
                exc.close()
            else:
                raise AssertionError("Anonymous access unexpectedly succeeded")
        media.goto(url + "signed-in")
        media.bring_to_front()
        expect(media.frame_locator("iframe").locator("video")).to_be_visible()
        popup.reload()
        expect(popup.locator("#show-site")).to_be_visible()
        expect(popup.locator("#access")).to_contain_text("player")
        popup.locator("#show-site").click()
        expect(media.locator("#official")).to_be_focused()
        assert site.saves == 0 and offers.empty()
        with media.expect_download() as saved:
            media.locator("#official").click()
        assert saved.value.path().read_bytes() == site.media
        assert site.saves == 1 and offers.empty()
        print("PASS anonymous requests refused, browser saved the approved file with its own session")

        # The signed-in action works independently of the desktop receiver.
        popup.evaluate("() => chrome.storage.session.clear()")
        media.bring_to_front()
        popup.reload()
        expect(popup.locator("#status")).to_have_text("No pairing code.")
        save = popup.get_by_role("button", name="Download with Chrome login")
        expect(save).to_be_enabled(timeout=2500)
        assert site.saves == 1
        with media.expect_download() as saved:
            save.click()
        assert saved.value.path().read_bytes() == site.media
        expect(save).to_be_disabled()
        assert site.saves == 2 and offers.empty()
        print("PASS Chrome login button saved the exact approved file without desktop pairing")

        media.bring_to_front()
        popup.reload()
        expect(save).to_be_enabled()
        media.locator("#official").evaluate("a => a.href = '/member.webm'")
        save.click()
        expect(popup.locator("#access")).to_contain_text("page changed")
        assert site.saves == 2 and offers.empty()
        print("PASS changed link rejected before using the session")

        # Only a single visible, same-origin file can be activated by this action.
        official = media.locator("#official")
        for href in ("https://example.invalid/other.webm", "/tool.exe", "http://["):
            official.evaluate("(a, href) => a.href = href", href)
            media.bring_to_front()
            popup.reload()
            expect(popup.locator("#access")).not_to_have_text("Checking this tab…")
            expect(save).to_be_disabled()
        official.evaluate("""a => {
          a.href = '/official.webm';
          a.addEventListener('click', e => { e.preventDefault(); a.dataset.cancelled = 'yes'; });
        }""")
        media.bring_to_front()
        popup.reload()
        expect(save).to_be_enabled()
        popup.evaluate("() => document.querySelector('#save-browser').click()")
        expect(save).to_be_enabled()
        save.click()
        expect(official).to_have_attribute("data-cancelled", "yes")
        expect(popup.locator("#access")).to_contain_text("Check Downloads")
        assert site.saves == 2 and offers.empty()
        print("PASS non-media and off-site links disabled, synthetic click rejected, site veto respected")

        media.locator("#official").evaluate("el => el.remove()")
        media.bring_to_front()
        popup.reload()
        expect(popup.locator("#access")).to_contain_text("player disables downloads")
        expect(popup.locator("#show-site")).to_be_hidden()
        expect(popup.locator("#page")).to_be_disabled()
        expect(save).to_be_disabled()
        assert offers.empty() and site.saves == 2
        print("PASS playback-only iframe, no hidden links, no disabled actions, no URL offered")

        # Custom controls can hide a painted video from the accessibility tree.
        embed = media.frame_locator("iframe").locator("video")
        embed.evaluate("v => v.parentElement.setAttribute('aria-hidden', 'true')")
        expect(embed).to_be_visible()
        media.bring_to_front()
        popup.reload()
        expect(popup.locator("#access")).to_contain_text("player disables downloads", timeout=2000)
        expect(save).to_be_disabled()
        expect(popup.locator("#page")).to_be_disabled()
        assert offers.empty() and site.saves == 2
        print("PASS painted aria-hidden embed reports its download restriction and blocks page offers")

        embed.evaluate("v => v.style.display = 'none'")
        media.bring_to_front()
        popup.reload()
        expect(popup.locator("#access")).to_contain_text("No single on-screen")
        expect(save).to_be_disabled()
        assert offers.empty()
        print("PASS a genuinely hidden embed is ignored")

        media.goto(url)
        media.bring_to_front()
        video = media.locator("video")
        expect(video).to_be_visible()
        expect(video).to_have_js_property("videoWidth", 480)
        popup.reload()
        expect(popup.locator("#filesize")).to_have_text("Size unknown")
        video.evaluate("""v => new Promise(resolve => {
          v.addEventListener("loadeddata", () => resolve(true), {once:true});
          v.src = "/member.webm";
        })""")
        expect(video).to_have_js_property("videoWidth", 480)
        popup.reload()
        expect(save).to_be_enabled()
        expect(popup.locator("#resolution")).to_have_text("480 × 270")
        expect(popup.locator("#thumbnail")).to_be_visible()
        assert popup.locator("#thumbnail").evaluate("img => img.naturalWidth") == 256
        expect(popup.locator("#filesize")).to_have_attribute("title", f"{len(site.media)} bytes")
        print("PASS local thumbnail, dimensions, exact size and unavailable size fallback")
        with media.expect_download() as saved:
            save.click()
        assert saved.value.path().read_bytes() == site.media
        assert offers.empty()
        print("PASS signed-in native direct video saved without handing a URL to the receiver")
        media.bring_to_front()
        popup.reload()
        expect(save).to_be_enabled()
        video.evaluate("v => v.controlsList.add('nodownload')")
        save.click()
        expect(popup.locator("#access")).to_contain_text("page changed")
        popup.reload()
        expect(save).to_be_disabled()
        assert offers.empty()
        expect(popup.locator("#preview")).to_be_hidden()
        print("PASS download restriction added after popup opened blocks Chrome login action")

        media.bring_to_front()
        video.evaluate("""v => new Promise(resolve => {
          v.controlsList.remove('nodownload');
          v.removeAttribute("src");
          v.addEventListener("loadeddata", () => resolve(true), {once:true});
          v.innerHTML = '<source src="/member.webm"><source src="/variant.webm" label="360p">' +
            '<source src="/variant.webm"><source src="https://example.org/video.mp4">';
          v.load();
        })""")
        popup.reload()
        quality = popup.locator("#quality")
        expect(quality).to_be_visible()
        expect(quality.locator("option")).to_have_count(2)
        quality.select_option("1")
        expect(popup.locator("#resolution")).to_have_text("360p / WEBM")
        expect(popup.locator("#filesize")).to_have_attribute("title", f"{len(site.variant)} bytes")
        with media.expect_download() as saved:
            save.click()
        assert saved.value.path().read_bytes() == site.variant
        assert offers.empty()
        print("PASS native quality choice, exact size and selected bytes, duplicate and off-site filtering")
        media.bring_to_front()
        popup.reload()
        quality.select_option("1")
        video.evaluate("v => v.children[1].src='/fixture.webm'")
        save.click()
        expect(popup.locator("#access")).to_contain_text("page changed")
        assert offers.empty()
        print("PASS rejected stale video variant")
        video.evaluate("""v => {
          for (let i=1; i<=9; ++i) {
            const s=document.createElement("source");
            s.src="/variant.webm?quality="+i;
            s.setAttribute("label", (i*120)+"p");
            v.appendChild(s);
          }
        }""")
        popup.reload()
        expect(quality.locator("option")).to_have_count(12)
        quality.select_option("11")
        expect(popup.locator("#resolution")).to_have_text("1080p / WEBM")
        expect(popup.locator("#filesize")).to_have_attribute("title", f"{len(site.variant)} bytes")
        print("PASS native quality beyond initial eight, on-demand size")

        # The extension popup is a regular tab in this test. Simulate only the
        # public URL and desktop response, keeping the real content script.
        media.goto(url)
        media.bring_to_front()
        expect(media.locator("video")).to_have_js_property("videoWidth", 480)
        popup.reload()
        expect(popup.locator("#access")).not_to_have_text("Checking this tab...")
        popup.evaluate("""async () => {
          const query = chrome.tabs.query.bind(chrome.tabs);
          chrome.tabs.query = async options => (await query(options)).map(t=>({
            ...t, url:"https://m.youtube.com/watch?v=testvideo01&list=private"
          }));
          window.calls = [];
          chrome.runtime.sendMessage = async msg => {
            calls.push(msg);
            if(msg.type === "select") return "Sent to DEDM";
            return {title:"Example",formats:[
              {id:"one",label:"720p",bytes:null},
              {id:"two",label:"1080p",bytes:1048576,estimated:true}
            ]};
          };
          await inspectSite();
        }""")
        inspect = popup.locator("#inspect")
        expect(inspect).to_be_visible()
        assert popup.evaluate("calls.length") == 0
        assert popup.evaluate("publicVideo('https://vimeo.com/123?token=no')") == "https://vimeo.com/123"
        assert popup.evaluate("publicVideo('https://vimeo.com.example.org/123')") is None
        public_url = "https://www.youtube.com/watch?v=testvideo01"
        inspect.click()
        public_choice = popup.locator("#public-quality")
        expect(public_choice).to_be_visible()
        assert popup.evaluate("calls") == [dict(type="formats", url=public_url)]
        expect(public_choice.locator("option")).to_have_text(["720p - Size unknown", "1080p - ~1.0 MiB"])
        public_choice.select_option("two")
        popup.locator("#choose-format").click()
        expect(popup.locator("#format-status")).to_have_text("Sent to DEDM")
        assert popup.evaluate("calls[1]") == dict(type="select", url=public_url, id="two")
        media.locator("video").evaluate("v => v.controlsList.add('nodownload')")
        popup.locator("#choose-format").click()
        expect(popup.locator("#format-status")).to_contain_text("Player or page changed")
        assert popup.evaluate("calls.length") == 2
        print("PASS mocked paired format check, URL minimization, explicit selection, restriction recheck")

        # Synthetic watch page, real worker and loopback bridge. No YouTube requests.
        from unittest.mock import patch
        popup.evaluate("pairing => chrome.storage.session.set({pairing})", code)
        watch = ctx.new_page()
        watch.route("**/*", lambda r: r.fulfill(content_type="text/html", body=
            '<video width="640" height="360" controlslist="nodownload"></video>'))
        watch.goto(public_url + "&list=private")
        badge = watch.locator("[data-dedm-overlay]")
        expect(badge).to_have_attribute("data-state", "public")
        with patch("bridge.inspect_page", return_value=dict(title="Test", formats=[
                dict(id="398+140", label="720p", bytes=1000000, estimated=True)])) as lookup:
            badge.click()
            expect(badge).to_have_attribute("data-info", "formats")
            lookup.assert_called_once_with(public_url)
            assert offers.empty()
            watch.keyboard.press("Tab")
            watch.keyboard.press("Enter")
            assert offers.get(timeout=5)["selection"] == "398+140"
            watch.evaluate("document.querySelector('video').dispatchEvent(new Event('encrypted'))")
            expect(badge).to_be_hidden()
        print("PASS watch page public metadata, explicit selection, no tracking parameters, encryption guard")
        view = ctx.new_page()
        ui = (ROOT / "view.html").read_text("utf-8-sig").replace(
            "/*APP*/", (ROOT / "view.js").read_text("utf-8-sig"))
        view.set_content(ui)
        view.evaluate("""() => {
          const job = {key:'abcd1234', host:'example.test', profile:'Best video',
                       stage:'Failed', reason:'HTTP 500 · Server error', hint:'Retry later.'};
          window.pywebview = {api:{snapshot: async () => ({rows:[job], offers:[], verified:true,
                                active:0, limit:2, dest:'test', pairing:true})}};
          window.dispatchEvent(new Event('pywebviewready'));
        }""")
        expect(view.locator("#bridge")).to_have_text("Browser verified")
        view.get_by_role("button", name="Details").click()
        expect(view.locator("#problemTitle")).to_contain_text("HTTP 500")
        expect(view.locator("#problemText")).to_have_text("Retry later.")
        view.get_by_role("button", name="Add a different link").click()
        expect(view.locator("#urls")).to_be_visible()
        print("PASS desktop view with simulated job displays diagnostic and link form")


if __name__ == "__main__":
    main()

