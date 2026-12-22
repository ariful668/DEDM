import hashlib
import http.client
import json
import queue
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from media_tools import binary_path
from bridge import listen
from engine import valid, retainable, selector, PROFILES

ROOT = Path(__file__).resolve().parent
FF = str(binary_path())


class Site(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.serve(False)

    def do_GET(self):
        self.serve(True)

    def serve(self, send):
        name = self.path.split("?")[0].split("/")[-1]
        if name in {"401", "403", "500"}:
            self.send_error(int(name))
            return
        path = self.server.folder / name
        if not path.is_file():
            self.send_error(404)
            return
        data = path.read_bytes()
        mime = {".mp4": "video/mp4", ".m3u8": "application/vnd.apple.mpegurl",
                ".ts": "video/mp2t", ".mpd": "application/dash+xml", ".html": "text/html"}
        header = self.headers.get("Range", "")
        m = re.fullmatch(r"bytes=(\d+)-(\d*)", header)
        self.send_response(206 if m else 200)
        self.send_header("Content-Type", mime.get(path.suffix, "application/octet-stream"))
        self.send_header("Accept-Ranges", "bytes")
        if "weak" not in self.path:
            tag = '"fixture-2"' if "changed" in self.path and self.headers.get("If-Range") else '"fixture-1"'
            self.send_header("ETag", tag)
        if m:
            begin = int(m[1])
            end = min(len(data)-1, int(m[2]) if m[2] else len(data)-1)
            self.server.offsets.append(begin)
            self.send_header("Content-Range", f"bytes {begin}-{end}/{len(data)}")
            data = data[begin:end+1]
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if send:
            try:
                self.wfile.write(data)
            except (ConnectionError, OSError):
                pass


class Profiles(unittest.TestCase):
    def test_resolution_caps_apply_to_both_fallbacks(self):
        for height in (360, 480, 720, 1080, 1440, 2160, 4320):
            profile = f"Up to {height}p"
            self.assertIn(profile, PROFILES)
            self.assertEqual(selector(profile),
                             f"bestvideo[height<={height}]+bestaudio/best[height<={height}]")


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name)
        cls.site = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        cls.site.folder = cls.path
        cls.site.offsets = []
        threading.Thread(target=cls.site.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/" % cls.site.server_port
        cls.src = cls.path / "video.mp4"
        def make(*args):
            subprocess.run([FF, "-v", "error", *args], cwd=cls.path, check=True)
        make("-f","lavfi","-i","testsrc2=size=640x360:rate=24:duration=7","-f","lavfi","-i",
             "sine=frequency=440:duration=7","-c:v","libx264","-g","24","-preset","ultrafast",
             "-c:a","aac","video.mp4")
        make("-i","video.mp4","-c","copy","-f","hls","-hls_time","2","-hls_list_size","0","video.m3u8")
        make("-i","video.mp4","-c","copy","-f","dash","-seg_duration","2","video.mpd")
        (cls.path / "page.html").write_text('<html><title>Demo</title><video controls src="video.mp4"></video></html>')

    @classmethod
    def tearDownClass(cls):
        cls.site.shutdown()
        cls.site.server_close()
        cls.tmp.cleanup()

    def download(self, name, profile="Best video", stop=False):
        folder = self.path / self._testMethodName
        folder.mkdir(exist_ok=True)
        marker = folder / ".pause"
        marker.unlink(missing_ok=True)
        job = dict(folder=str(folder), url=self.url + name, profile=profile, connections=4,
                   limit="1 MiB/s" if stop else "Unlimited", subs=False)
        with subprocess.Popen([sys.executable, "-I", ROOT/"engine.py"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as p:
            p.stdin.write(json.dumps(job).encode() + b"\n")
            p.stdin.close()
            events = []
            for line in p.stdout:
                event = json.loads(line)
                events.append(event)
                if stop and event.get("done", 0) > 100000:
                    marker.touch()
        self.assertEqual(events[-1]["stage"], "Paused" if stop else "Complete", events[-2:])
        if stop:
            return
        file = folder / events[-1]["name"]
        if profile == "Direct file":
            self.assertEqual(events[-1]["sha256"], hashlib.sha256(file.read_bytes()).hexdigest())
        if file.suffix != ".zip":
            subprocess.run([FF, "-v","error","-xerror","-i",file,"-f","null","-"], check=True)
        return file

    def test_ranges(self):
        self.site.offsets.clear()
        data = self.download("video.mp4", "Direct file")
        self.assertGreaterEqual(len(self.site.offsets), 5)
        self.assertEqual(data.read_bytes(), self.src.read_bytes())

    def test_cli_integrity(self):
        out = self.path / "cli"
        out.mkdir()
        cmd = [sys.executable, ROOT / "dedm_cli.py", "get", "--folder", out,
               "--connections", "2", "--sha256"]
        url = (self.url + "video.mp4").encode()
        target = out / "video.mp4"
        self.assertNotEqual(subprocess.run(cmd + ["0"*64], input=url, capture_output=True).returncode, 0)
        self.assertFalse(target.exists())
        digest = hashlib.sha256(self.src.read_bytes()).hexdigest()
        subprocess.run(cmd + [digest], input=url, check=True, capture_output=True)
        self.assertEqual(target.read_bytes(), self.src.read_bytes())

    def test_cli_clip(self):
        for ext in ["mp4", "mp3"]:
            out = self.path / ("export." + ext)
            cmd = [sys.executable, ROOT / "dedm_cli.py", "convert", self.src, out,
                   "--start", "1", "--duration", "2", "--compact"]
            subprocess.run(cmd, check=True)
            subprocess.run([FF, "-v", "error", "-xerror", "-i", out, "-f", "null", "-"], check=True)
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)

    def test_more_chunks_than_workers(self):
        source = self.path / "large.zip"
        source.write_bytes(bytes(range(251)) * 70000)
        self.site.offsets.clear()
        result = self.download(source.name, "Direct file")
        self.assertGreaterEqual(len(self.site.offsets), 6)
        self.assertEqual(result.read_bytes(), source.read_bytes())

    def test_file_resume(self):
        self.download("video.mp4", "Direct file", True)
        data = self.download("video.mp4", "Direct file")
        self.assertEqual(data.read_bytes(), self.src.read_bytes())

    def test_weak_validator(self):
        data = self.download("video.mp4?weak", "Direct file")
        self.assertEqual(data.read_bytes(), self.src.read_bytes())

    def test_changed_file_is_not_merged(self):
        from direct import fetch
        folder = self.path / self._testMethodName
        folder.mkdir()
        with self.assertRaises((ValueError, OSError)):
            fetch(self.url+"video.mp4?changed", folder, None, lambda **kw: None)
        self.assertFalse((folder / "video.mp4").exists())

    def test_names(self):
        from direct import safe_name
        self.assertEqual(safe_name("https://example.org/a.exe"), "a.exe.download")
        self.assertEqual(safe_name("https://example.org/con.mp4"), "_con.mp4")
        self.assertNotIn("/", safe_name("https://example.org/%2Ffile.mp4"))

    def test_queue(self):
        from manager import Manager
        import time
        saved = self.path / "queue.json"
        app = Manager(saved)
        app._dest = self.path
        app.configure(True, 1, 99)
        self.assertEqual(app.snapshot()["connections"], 32)
        urls = [self.url+"video.mp4", self.url+"video.mp4?token=private"]
        for count in [2, 0]:
            result = app.enqueue(chr(10).join(urls),"Direct file","Unlimited",False,time.time()+600)
            self.assertEqual(result["added"],count)
        app._tick()
        self.assertFalse(app._active)
        self.assertNotIn("private",saved.read_text())
        self.assertEqual(Manager(saved).snapshot()["rows"][0]["stage"],"Paused")
        app.action("", "pause")
        app.action("", "resume")
        deadline = time.monotonic()+30
        while time.monotonic()<deadline:
            app._tick()
            self.assertLessEqual(len(app._active),1)
            if all(j["stage"]=="Complete" for j in app.snapshot()["rows"]) and not app._active:
                break
            time.sleep(.1)
        self.assertEqual([j["stage"] for j in app.snapshot()["rows"]], ["Complete"]*2)
        app.action("", "clear")
        self.assertFalse(app.snapshot()["rows"])

    def test_direct(self):
        self.assertEqual(self.src.read_bytes(), self.download("video.mp4").read_bytes())

    def test_page(self):
        self.download("page.html")

    def test_page_failures(self):
        (self.path / "empty.html").write_text("<html><title>Course</title><div id='app'></div></html>")
        for name, expected in [("500", "HTTP 500"), ("401", "HTTP 401"), ("403", "HTTP 403"),
                               ("missing", "HTTP 404"), ("empty.html", "Unsupported page")]:
            with self.subTest(name=name):
                job = dict(folder=str(self.path / self._testMethodName),
                           url=self.url + name + "?key=private403", profile="Best video",
                           limit="Unlimited", subs=False)
                result = subprocess.run([sys.executable, "-I", ROOT/"engine.py"],
                                        input=json.dumps(job), capture_output=True,
                                        text=True, check=True, timeout=25)
                self.assertNotIn("private403", result.stdout + result.stderr)
                event = json.loads(result.stdout.splitlines()[-1])
                self.assertEqual(event["stage"], "Failed")
                self.assertIn(expected, event["reason"])
                self.assertTrue(event["hint"])

    def test_hls(self):
        self.download("video.m3u8")

    def test_dash(self):
        self.download("video.mpd")

    def test_audio(self):
        self.assertEqual(self.download("video.mp4", "Audio only").suffix, ".mp3")

    def test_resume(self):
        self.download("video.mp4", stop=True)
        self.site.offsets.clear()
        result = self.download("video.mp4")
        self.assertTrue(any(self.site.offsets))
        self.assertEqual(hashlib.sha256(result.read_bytes()).digest(), hashlib.sha256(self.src.read_bytes()).digest())

    def test_bridge(self):
        q = queue.Queue()
        s, token = listen(q, 0)
        try:
            for key, url, code in [("bad", self.url, 403), (token,"file:///bad",400), (token,self.url,204)]:
                client = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=3)
                client.request("POST", "/offer", body=url, headers={"Origin":"chrome-extension://"+"a"*32,
                                                                    "Authorization":"Bearer "+key})
                self.assertEqual(client.getresponse().status, code)
                client.close()
            self.assertEqual(q.get_nowait(), self.url)
            self.assertTrue(q.empty())
        finally:
            s.shutdown()
            s.server_close()

    def test_pairing_does_not_queue_a_url(self):
        q = queue.Queue()
        s, token = listen(q, 0)
        try:
            origin = "chrome-extension://" + "b"*32
            for key, site, code in [("wrong", origin, 401), (token, self.url, 403), (token, origin, 204)]:
                client = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=3)
                client.request("POST", "/pair", body=b"", headers={
                    "Origin": site, "Authorization": "Bearer " + key})
                self.assertEqual(client.getresponse().status, code)
                client.close()
            self.assertTrue(s.paired.is_set())
            self.assertTrue(q.empty())
        finally:
            s.shutdown()
            s.server_close()

    def test_urls(self):
        for url in ("file:///tmp/a", "https://user:pwd@example.org", "javascript:0", "https://a/\nb", "http://["):
            self.assertFalse(valid(url))
        self.assertFalse(retainable(self.url + "video.mp4?signature=private"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

