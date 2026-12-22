"""Handle paired browser offers and explicitly confirmed file jobs."""
import hmac
import json
import time
import subprocess
from formats import inspect_page, public_page
import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from engine import valid


def listen(inbox, port=49683, accept_file=None):
    token = secrets.token_hex(20)

    inspection = threading.Lock()
    choices = {}

    class Receiver(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(3)
            super().setup()

        def log_message(self, *args):
            pass

        def do_POST(self):
            auth = self.headers.get("Authorization", "")
            if (self.path not in ("/pair", "/offer", "/formats", "/select", "/file") or
                    self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}" or
                    not re.fullmatch(r"chrome-extension://[a-p]{32}", self.headers.get("Origin", ""))):
                self.send_error(403)
                return
            if not hmac.compare_digest(auth.encode(), ("Bearer " + token).encode()):
                self.send_error(401 if self.path == "/pair" else 403)
                return
            if self.path == "/pair":
                self.server.paired.set()
                self.send_response(204)
                self.end_headers()
                return
            size = self.headers.get("Content-Length", "")
            if not re.fullmatch(r"[0-9]{1,5}", size) or not 1 <= int(size) <= 8192:
                self.send_error(413)
                return
            url = self.rfile.read(int(size)).decode("utf8", "replace")
            if self.path == "/file":
                if not accept_file:
                    self.send_error(404)
                    return
                try:
                    result = accept_file(json.loads(url))
                except (ValueError, RecursionError):
                    self.send_error(400)
                    return
                body = json.dumps(result).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path in ("/formats", "/select"):
                if not public_page(url):
                    self.send_error(400)
                    return
                if not inspection.acquire(blocking=False):
                    self.send_error(409)
                    return
                try:
                    if self.path == "/formats":
                        data = inspect_page(url)
                        choices.clear()
                        choices.update({(url, f["id"]): (time.monotonic(), f["label"])
                                        for f in data["formats"]})
                        body = json.dumps(data).encode()
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Content-Length", str(len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                    else:
                        ident = self.headers.get("X-DEDM-Format")
                        item = choices.get((url, ident))
                        if not item or time.monotonic() - item[0] > 600 or inbox.qsize() >= 20:
                            self.send_error(409)
                            return
                        inbox.put(dict(url=url, selection=ident, label=item[1]))
                        self.send_response(204)
                        self.end_headers()
                except (ValueError, subprocess.SubprocessError):
                    self.send_error(502)
                finally:
                    inspection.release()
                return
            if not valid(url) or inbox.qsize() >= 20:
                self.send_error(400)
                return
            self.server.paired.set()
            inbox.put(url)
            self.send_response(204)
            self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", port), Receiver)
    server.paired = threading.Event()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, token

