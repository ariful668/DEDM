"""Offline metadata, pairing and queue tests."""
import http.client
import json
import queue
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bridge import listen
from formats import describe, public_page, size
from manager import Manager

PAGE = "https://www.youtube.com/watch?v=abcdefghijk"


class Formats(unittest.TestCase):
    def test_public_pages(self):
        self.assertTrue(public_page(PAGE))
        self.assertTrue(public_page("https://vimeo.com/12345"))
        for url in [PAGE + "&token=x", PAGE.replace("www.", "www.youtube.com@"),
                    "https://localhost/video", "https://vimeo.com.evil.test/123", "file:///foo"]:
            self.assertFalse(public_page(url))

    def test_bitrate_estimate(self):
        self.assertEqual(size({"tbr": 1000}, 60), (7500000, True))
        self.assertEqual(size({"tbr": 1000, "filesize": 123}, 60), (123, False))
        self.assertEqual(size({"tbr": 1000}, None), (None, False))
        self.assertEqual(size({"tbr": float("nan")}, 60), (None, False))

    def test_metadata(self):
        base = dict(protocol="https", height=720, fps=30, vcodec="avc1", acodec="aac",
                    filesize=500, url="https://example.com/private", ext="mp4")
        report = describe(dict(formats=[
            dict(base, format_id="140", vcodec="none", filesize=25),
            dict(base, format_id="22"),
            dict(base, format_id="137", height=1080, acodec="none"),
            dict(base, format_id="unavailable", filesize=None),
            dict(base, format_id="bad/format"),
            dict(base, format_id="protected", has_drm=True),
            dict(base, format_id="approx", filesize=None, filesize_approx=730),
        ]))
        self.assertNotIn("private", json.dumps(report))
        self.assertEqual({f["id"]: (f["bytes"], f["estimated"]) for f in report["formats"]},
                         {"22": (500, False), "137+140": (525, True),
                          "unavailable": (None, False), "approx": (730, True)})

    def test_merged_container(self):
        video = dict(format_id="398", vcodec="av01.0.05M.08", acodec="none",
                     protocol="https", height=720, ext="mp4", filesize=100)
        audio = dict(format_id="251", vcodec="none", acodec="opus",
                     protocol="https", ext="webm", filesize=30)
        row, = describe(dict(formats=[video, audio]))["formats"]
        self.assertTrue(row["label"].endswith("webm"), row)
        aac = dict(audio, format_id="140", acodec="mp4a.40.2", ext="m4a", filesize=20)
        row, = describe(dict(formats=[video, aac, audio]))["formats"]
        self.assertEqual((row["id"], row["bytes"]), ("398+140", 120))
        self.assertTrue(row["label"].endswith("mp4"), row)

    def test_public_denial(self):
        from engine import explain
        error = Exception("HTTP Error 403 https://host/private")
        reason, hint = explain(error, public=True)
        self.assertIn("403", reason)
        self.assertNotIn("Chrome login", hint)
        self.assertNotIn("private", hint)
        self.assertIn("Chrome login", explain(error)[1])

    def test_review_required(self):
        inbox = queue.Queue()
        server, token = listen(inbox, 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def send(path, fmt="", page=PAGE, key=token):
            client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            try:
                client.request("POST", path, body=page, headers={
                    "Origin": "chrome-extension://" + "a"*32,
                    "Authorization": "Bearer " + key, "X-DEDM-Format": fmt})
                response = client.getresponse()
                return response.status, response.read()
            finally:
                client.close()

        data = dict(title="Example", formats=[dict(id="137+140", label="1080p")])
        with patch("bridge.inspect_page", return_value=data) as inspect:
            self.assertEqual(send("/formats", key="wrong")[0], 403)
            self.assertEqual(send("/formats", page="http://127.0.0.1/")[0], 400)
            inspect.assert_not_called()
            self.assertEqual(send("/select", "137+140")[0], 409)
            self.assertEqual(json.loads(send("/formats")[1]), data)
            self.assertEqual(send("/select", "22")[0], 409)
            self.assertEqual(send("/select", "137+140", "https://vimeo.com/123")[0], 409)
            self.assertTrue(inbox.empty())
            self.assertEqual(send("/select", "137+140")[0], 204)
        with tempfile.TemporaryDirectory() as tmp:
            app = Manager(Path(tmp) / "queue.json")
            app._offers = inbox
            snap = app.snapshot()
            self.assertEqual(snap["rows"], [])
            self.assertEqual(snap["offers"], [dict(url=PAGE, selection="137+140", label="1080p")])
            add = lambda fmt: app.enqueue(PAGE, "Best video", "Unlimited", False, 0, fmt)
            self.assertIn("error", add("137/best"))
            self.assertEqual(add("137+140")["added"], 1)
            self.assertEqual(add("137+140")["added"], 0)
            self.assertEqual(add("22")["added"], 1)
            self.assertEqual(app.snapshot()["rows"][0]["selection"], "137+140")
