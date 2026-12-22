"""DEDM desktop download manager."""
import json
import os
import queue
import subprocess
import sys
import threading
import time
import uuid
from urllib.parse import urlsplit
from pathlib import Path

from engine import PROFILES, LIMITS, valid, retainable
from bridge import listen
from formats import public_page, safe_id

ROOT = Path(__file__).resolve().parent
SAVE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DEDM" / "queue.json"


def worker(job, events):
    key = job["key"]
    try:
        py = Path(sys.executable).with_name("python.exe") if os.name == "nt" else sys.executable
        with subprocess.Popen([py, "-I", ROOT / "engine.py"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as p:
            p.stdin.write(json.dumps(job).encode() + b"\n")
            p.stdin.close()
            for line in p.stdout:
                try:
                    events.put((key, json.loads(line)))
                except ValueError:
                    continue
    except OSError:
        events.put((key, {"stage": "Failed", "reason": "Worker unavailable"}))
    finally:
        events.put((key, None))




class Manager:
    def __init__(self, state=SAVE):
        self._exporting = False
        self._state = state
        self._lock = threading.RLock()
        self._jobs, self._active = {}, set()
        self._events, self._offers = queue.Queue(), queue.Queue()
        self._server = None
        self._stop = threading.Event()
        self._remember = False
        self._limit = 2
        self._connections = 8
        self._error = ""
        self._dest = Path.home() / "Downloads" / "DEDM"
        if state.exists():
            try:
                for j in json.loads(state.read_text("utf8")):
                    if (retainable(j["url"]) and Path(j["folder"]).name == j["key"]
                            and len(j["key"]) == 12 and j["key"].isalnum()
                            and j["profile"] in PROFILES and j["limit"] in LIMITS):
                        if j["stage"] != "Complete":
                            j["stage"] = "Paused"
                        self._jobs[j["key"]] = j
                self._remember = True
            except (ValueError, KeyError, OSError, TypeError):
                self._error = "Could not restore the saved queue."

    def _persist(self):
        try:
            if not self._remember:
                self._state.unlink(missing_ok=True)
                return
            self._state.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._state.with_suffix(".tmp")
            tmp.write_text(json.dumps([j for j in self._jobs.values() if retainable(j["url"])]), "utf8")
            os.replace(tmp, self._state)
        except OSError:
            self._error = "Cannot update saved queue. Check local permissions."

    def configure(self, remember, concurrency, connections=8):
        with self._lock:
            self._remember = bool(remember)
            self._limit = min(4, max(1, int(concurrency)))
            self._connections = min(32, max(1, int(connections)))
            self._persist()

    def appearance(self):
        with self._lock:
            try:
                data = json.loads(self._state.with_name("appearance.json").read_text("utf8"))
                return data if self._valid_appearance(data) else {}
            except (OSError, ValueError):
                return {}

    @staticmethod
    def _valid_appearance(data):
        values = {"theme": ("dark", "light", "system"), "accent": ("mint", "sky", "violet", "amber"),
                  "preset": ("simple", "balanced", "power")}
        flags = {"compact", "sidebar", "details", "stats", "reduced", "sound", "completion"}
        return (isinstance(data, dict) and set(data) == set(values) | flags
                and all(data[k] in allowed for k, allowed in values.items())
                and all(type(data[k]) is bool for k in flags))

    def save_appearance(self, data):
        if not self._valid_appearance(data):
            return False
        with self._lock:
            try:
                dest = self._state.with_name("appearance.json")
                dest.parent.mkdir(exist_ok=True, parents=True)
                tmp = dest.with_suffix(".tmp")
                tmp.write_text(json.dumps(data), "utf8")
                os.replace(tmp, dest)
                return True
            except OSError:
                return False

    def _accept_file(self, data):
        from direct import safe_name
        from urllib.parse import quote
        if not isinstance(data, dict):
            return {"error": "Invalid file request."}
        url, category, name, start = (data.get(k) for k in ("url", "category", "name", "start"))
        if (category not in ("Images", "Video", "Audio", "Documents", "Archives", "Other")
                or not isinstance(url, str) or not valid(url) or not isinstance(name, str)
                or not 1 <= len(name.strip()) <= 255 or type(start) not in (int, float)
                or not 0 <= start < 32503680000):
            return {"error": "Invalid file, category or date."}
        with self._lock:
            if self._stop.is_set():
                return {"error": "DEDM is closing."}
            result = self.enqueue(url, "Direct file", "Unlimited", False, start)
            if result.get("added"):
                job = self._jobs[next(reversed(self._jobs))]
                job["folder"] = str(self._dest / category / job["key"])
                job["name"] = safe_name("https://localhost/" + quote(name, safe=""))
                self._persist()
            return result

    def export_media(self, kind, start, duration, compact):
        from convert_ui import export_media
        with self._lock:
            if self._exporting or self._stop.is_set():
                return "Wait for the current export to finish."
            self._exporting = True
        try:
            return export_media(self._window, kind, start, duration, compact)
        finally:
            with self._lock:
                self._exporting = False

    def choose(self):
        from webview import FileDialog
        paths = self._window.create_file_dialog(FileDialog.FOLDER)
        if paths:
            self._dest = Path(paths[0])
        return str(self._dest)

    def open_folder(self, key):
        with self._lock:
            folder = self._dest if not key else Path(self._jobs[key]["folder"])
            folder.mkdir(exist_ok=True, parents=True)
            os.startfile(str(folder))

    def pair(self):
        with self._lock:
            if self._server is None:
                self._server, self._token = listen(self._offers, accept_file=self._accept_file)
            return self._token

    def extension(self):
        os.startfile(str(ROOT / "extension"))

    def enqueue(self, links, profile, limit, subs, start, selection=None):
        urls = list(dict.fromkeys(u.strip() for u in links.splitlines() if u.strip()))
        if not 1 <= len(urls) <= 100 or not all(valid(u) for u in urls):
            return {"error": "Enter up to 100 HTTP(S) links, one per line. No login details."}
        if selection and (not isinstance(selection, str) or len(urls) != 1 or
                          not public_page(urls[0]) or profile != "Best video" or
                          len(selection.split("+")) > 2 or not all(map(safe_id, selection.split("+")))):
            return {"error": "Check the selected page and video format."}
        if profile not in PROFILES or limit not in LIMITS:
            return {"error": "Select a supported profile."}
        with self._lock:
            known = {(j["url"], j["profile"], j["subs"], j.get("selection")) for j in self._jobs.values()}
            count = 0
            for url in urls:
                if (url, profile, subs, selection) in known:
                    continue
                key = uuid.uuid4().hex[:12]
                self._jobs[key] = dict(key=key, selection=selection, connections=self._connections, url=url, profile=profile, limit=limit, subs=bool(subs),
                                       stage="Scheduled" if start > time.time() else "Queued",
                                       start=start, folder=str(self._dest / key))
                count += 1
            self._persist()
            return {"added": count, "skipped": len(urls) - count}

    def action(self, key, verb):
        with self._lock:
            for k in [key] if key else list(self._jobs):
                j = self._jobs.get(k)
                if not j:
                    continue
                if verb == "pause":
                    if j["stage"] in ("Scheduled", "Queued"):
                        j["stage"] = "Paused"
                    elif j["stage"] in ("Starting", "Downloading", "Processing"):
                        try:
                            (Path(j["folder"]) / ".pause").touch()
                            j["stage"] = "Pausing"
                        except OSError:
                            self._error = "Cannot pause this transfer."
                elif k not in self._active:
                    if verb == "resume" and j["stage"] in ("Failed", "Paused"):
                        j.update(stage="Queued", reason="", hint="", start=0, speed=0)
                    if verb == "remove" or (verb == "clear" and j["stage"] == "Complete"):
                        del self._jobs[k]
            self._persist()

    def _tick(self):
        with self._lock:
            for _ in range(1000):
                if self._events.empty():
                    break
                k, info = self._events.get()
                j = self._jobs[k]
                if info is None:
                    self._active.discard(k)
                    if j["stage"] not in ("Complete", "Failed", "Paused"):
                        j.update(stage="Failed", reason="Worker stopped")
                    self._persist()
                elif "stage" in info:
                    j.update(info)
                elif j["stage"] != "Pausing":
                    j.update(info, stage="Downloading")
            for k, j in self._jobs.items():
                if j["stage"] == "Scheduled" and time.time() >= j["start"]:
                    j["stage"] = "Queued"
                if j["stage"] != "Queued" or len(self._active) >= self._limit:
                    continue
                try:
                    path = Path(j["folder"])
                    path.mkdir(exist_ok=True, parents=True)
                    (path / ".pause").unlink(missing_ok=True)
                    j["stage"] = "Starting"
                    self._active.add(k)
                    threading.Thread(target=worker, args=(j.copy(), self._events), daemon=True).start()
                except OSError:
                    j.update(stage="Failed", reason="Folder unavailable")

    def snapshot(self):
        with self._lock:
            rows = []
            for j in self._jobs.values():
                row = {k: v for k, v in j.items() if k not in ("url", "folder")}
                row["host"] = urlsplit(j["url"]).hostname
                rows.append(row)
            offers = []
            while not self._offers.empty():
                offers.append(self._offers.get())
            error, self._error = self._error, ""
            return dict(rows=rows, active=len(self._active), dest=str(self._dest),
                        pairing=self._server is not None,
                        verified=bool(self._server and self._server.paired.is_set()), limit=self._limit,
                        connections=self._connections, remember=self._remember, offers=offers, error=error)

    def _run(self):
        while not self._stop.wait(.15):
            self._tick()

    def _closing(self):
        with self._lock:
            if self._exporting:
                self._error = "Wait for media export to finish before closing."
                return False
            if self._active or any(j["stage"] in ("Queued", "Scheduled") for j in self._jobs.values()):
                self._error = "Pause all jobs or wait for processing to finish before closing."
                return False
            self._stop.set()
            self._persist()
        return True

    def _shutdown(self):
        self._stop.set()
        if self._server:
            self._server.shutdown()
            self._server.server_close()

