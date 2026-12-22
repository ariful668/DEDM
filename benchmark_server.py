"""Loopback-only range fixture. 64 MiB at 2 MiB/s per response."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic, sleep
import re
import hashlib

BLOCK = bytes(range(256)) * 256
SIZE = 64 * 1024**2
RATE = 2 * 1024**2


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not re.fullmatch(r"/dedm-lab-[a-z0-9]+\.zip", self.path):
            self.send_error(404)
            return
        span = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        start, end = (int(span[1]), min(int(span[2] or SIZE), SIZE-1)) if span else (0, SIZE-1)
        if not 0 <= start <= end < SIZE:
            self.send_error(416)
            return
        self.send_response(206 if span else 200)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(end-start+1))
        self.send_header("ETag", '"lab1"')
        if span:
            self.send_header("Content-Range", f"bytes {start}-{end}/{SIZE}")
        self.end_headers()
        if self.command == "HEAD":
            return
        t = monotonic()
        count = 0
        try:
            while start + count <= end:
                offset = (start + count) % len(BLOCK)
                buf = BLOCK[offset:offset + end-start-count+1]
                sleep(max(0, t+(count+len(buf))/RATE-monotonic()))
                self.wfile.write(buf)
                count += len(buf)
        except ConnectionError:
            pass
        finally:
            print(self.path, t, monotonic(), start, count, flush=True)


if __name__ == "__main__":
    print(hashlib.sha256(BLOCK * (SIZE // len(BLOCK))).hexdigest(), flush=True)
    ThreadingHTTPServer(("127.0.0.1", 18764), Fixture).serve_forever()
