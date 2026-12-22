"""Receive a single user-clicked URL from the paired browser, never start transfers."""
import hmac
import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from engine import valid


def listen(inbox, port=49683):
    token = secrets.token_hex(20)

    class Receiver(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(3)
            super().setup()

        def log_message(self, *args):
            pass

        def do_POST(self):
            auth = self.headers.get("Authorization", "")
            if (self.path not in ("/pair", "/offer") or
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

