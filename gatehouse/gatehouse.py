#!/usr/bin/env python3
"""gatehouse.py - the Gatehouse: a program of its own, walled off from the rest of
Qualcite (docs/DESIGN.md section 18; Adam, 2026-12-16).

The main program never calls an AI. This program is the one part of Qualcite that
may, and it is kept apart:

  - It is started by the main program (the Workflow page, Coding by an outside AI)
    and shares no code with it: nothing here imports anything from app/.
  - It is given two folders and no other path: the project's AI export folder,
    which it only reads, and a folder of its own in the project, `gatehouse`, which
    is the only place in the project it writes. It knows nothing of the locked
    store, of config/projects.json or of the Anonymisation Table.
  - It listens on 127.0.0.1 only, at its own port, with a key made afresh at each
    start that its own page is given when it loads.
  - It reaches one address: the one in its settings (gatehouse/outside.py).
  - gatehouse/wall.py makes Python refuse anything else for as long as it runs.

AS BUILT SO FAR (3.2.3, step 1 of five; named the prompt workshop in 3.2.2): the wall, the Settings card (provider,
address, model, the API key), and what the Gatehouse can see of the project in
numbers. The dialogue and *Write the prompt* are steps to come; nothing here sends
any text of a project to anyone yet. The one call it can make, *Check the key*,
asks the provider for its list of models and sends the key and nothing else.

    python -B gatehouse/gatehouse.py --export "<project>/ai_export" --own "<project>/gatehouse"

Standard library only.
"""
import argparse
import json
import os
import re
import secrets
import socketserver
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))          # <Qualcite>/gatehouse
PROGRAM = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import outside                             # noqa: E402
import settings as settings_file           # noqa: E402
import wall                                # noqa: E402

VERSION = "3.2.3"                          # kept in step with app/model.py by tests/test_gatehouse.py
DEFAULT_PORT = 8795                        # Qualcite itself is 8791; a site's own program takes the next ones
PORT_TRIES = 10
EXPORT_NAME, OWN_NAME = "ai_export", "gatehouse"
OLD_OWN, OLD_PLACE = "workshop", "Qualcite-prompt-workshop"     # its names in 3.2.2, when it was the prompt workshop
KEY = secrets.token_urlsafe(24)            # made afresh at every start; the page is given it when it loads
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}
README = ("The Gatehouse's own folder (Qualcite). The Gatehouse keeps here what it makes: the dialogues and\n"
          "the prompts written from them. It holds anonymised material only, like the rest of this project folder.\n"
          "The Gatehouse's settings and the API key are NOT here: they are kept on the computer, outside the\n"
          "project folder and outside Qualcite's own folder.\n")


class NotStarted(Exception):
    pass


class Gate:
    """What this run of the Gatehouse was given, and its settings."""

    def __init__(self, export, own, place=None):
        self.export, self.own = os.path.abspath(export), os.path.abspath(own)
        project = os.path.dirname(self.own)
        if os.path.basename(self.own) != OWN_NAME or os.path.basename(self.export) != EXPORT_NAME \
                or os.path.dirname(self.export) != project:
            raise NotStarted("The Gatehouse is given a project's %s folder and its %s folder, and nothing else."
                             % (EXPORT_NAME, OWN_NAME))
        if not os.path.isdir(project):
            raise NotStarted("The project folder is not there.")
        self.place = place or settings_file.folder()
        try:
            settings_file.check_place(self.place, (PROGRAM, project))
        except settings_file.NotKept as err:
            raise NotStarted(str(err))
        self.carry_old_names()
        os.makedirs(self.place, exist_ok=True)
        os.makedirs(self.own, exist_ok=True)
        wall.raise_wall(read=(HERE, self.export), write=(self.own, self.place))
        readme = os.path.join(self.own, "README.txt")
        try:
            with open(readme, encoding="utf-8") as f:
                current = f.read() == README
        except OSError:
            current = False
        if not current:
            with open(readme, "w", encoding="utf-8", newline="\n") as f:
                f.write(README)
        self.settings = settings_file.Settings(self.place)
        self.lock = threading.Lock()

    def carry_old_names(self):
        """Once, before the wall goes up: in 3.2.2 the Gatehouse was the prompt workshop, with
        a folder `workshop` in the project and its settings in `Qualcite-prompt-workshop`. Each
        is renamed where it is, if the new one is not there yet, so that an API key already
        typed is not left behind in a folder nothing reads. Nothing is copied or deleted."""
        old_place = OLD_PLACE if os.path.basename(self.place) == settings_file.FOLDER_NAME else OLD_PLACE.lower()
        for old, new in ((os.path.join(os.path.dirname(self.own), OLD_OWN), self.own),
                         (os.path.join(os.path.dirname(self.place), old_place), self.place)):
            if os.path.isdir(old) and not os.path.lexists(new):
                try:
                    os.rename(old, new)
                except OSError:
                    pass

    # -- what the page is told: never the key ---------------------------
    def seen(self):
        """What the Gatehouse can see of the project, in whole numbers."""
        turns = os.path.join(self.export, "turns")
        try:
            names = [n for n in os.listdir(turns) if n.lower().endswith(".txt")]
        except OSError:
            names = []
        book = os.path.join(self.export, "codebook.md")
        try:
            written = int(os.path.getmtime(book))
        except OSError:
            written = 0
        kept = 0
        for _d, _dirs, files in os.walk(self.own):
            kept += len([n for n in files if n != "README.txt"])
        return {"interviews": len(names), "codebook": bool(written), "written": written, "kept": kept}

    def state(self):
        s = self.settings
        return {"version": VERSION, "provider": s.provider, "address": s.address, "model": s.model,
                "providers": [{"id": k, "label": v["label"], "address": v["address"], "models": v["models"]}
                              for k, v in sorted(outside.PROVIDERS.items())],
                "has_key": s.has_key(), "kept_in": self.place, "seen": self.seen(), "refused": wall.refused()}

    def save(self, d):
        with self.lock:
            try:
                self.settings.set(d.get("provider"), d.get("address"), d.get("model"))
            except settings_file.NotKept as err:
                raise ValueError(str(err))
        return self.state()

    def key(self, d):
        with self.lock:
            try:
                self.settings.set_key(d.get("key"))
            except settings_file.NotKept as err:
                raise ValueError(str(err))
        return self.state()

    def forget(self):
        with self.lock:
            self.settings.forget_key()
        return self.state()

    def check(self):
        """Ask the provider for its list of models. The key is sent; nothing of a project is."""
        s = self.settings
        try:
            ids = outside.Outside(s.provider, s.address, s.read_key()).models()
        except outside.Refused as err:
            raise ValueError(str(err))
        return {"ok": True, "models": len(ids), "has_model": s.model in ids}


GATE = None


class Handler(BaseHTTPRequestHandler):
    server_version = "Qualcite-gatehouse/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def local_only(self):
        host = (self.headers.get("Host") or "").strip().lower()
        port = self.server.server_port
        return host in ("localhost:%d" % port, "127.0.0.1:%d" % port, "[::1]:%d" % port)

    def keyed(self):
        given = self.headers.get("X-Qualcite-Key") or ""
        return secrets.compare_digest(given.encode("utf-8"), KEY.encode("utf-8"))

    def send_bytes(self, data, ctype, status=200):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Connection", "close")         # one request to a connection: the browser is told so,
        self.close_connection = True                    # and never sends a second one down a closing line
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_json(self, obj, status=200):
        self.send_bytes(json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", status)

    def fail(self, status, message):                    # what was sent with a refused request is not read:
        self.send_json({"error": message}, status)      # send_bytes closes the connection after every answer

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.local_only():
            return self.fail(403, "The Gatehouse answers on this computer only.")
        path = urlparse(self.path).path
        try:
            if path in ("/", "/index.html"):
                with open(os.path.join(HERE, "ui", "index.html"), encoding="utf-8") as f:
                    page = f.read().replace("__KEY__", KEY).replace("__VERSION__", VERSION)
                return self.send_bytes(page.encode("utf-8"), TYPES[".html"])
            if path == "/favicon.ico":
                return self.send_bytes(b"", "image/x-icon", 204)
            m = re.match(r"/ui/([A-Za-z0-9_-]+\.(?:js|css|svg))$", path)
            if m:
                with open(os.path.join(HERE, "ui", m.group(1)), "rb") as f:
                    return self.send_bytes(f.read(), TYPES[os.path.splitext(m.group(1))[1]])
            if path == "/api/ping":
                return self.send_json({"app": "Qualcite Gatehouse", "version": VERSION})
            if not self.keyed():
                return self.fail(403, "This page is out of date. Reload it (F5).")
            if path == "/api/state":
                return self.send_json(GATE.state())
            return self.fail(404, "Not found")
        except FileNotFoundError:
            return self.fail(404, "Not found")
        except wall.Refused as err:
            return self.fail(403, str(err))
        except Exception as err:                        # keep the Gatehouse alive, tell the page
            return self.fail(500, "%s: %s" % (type(err).__name__, err))

    def do_POST(self):
        if not self.local_only():
            return self.fail(403, "The Gatehouse answers on this computer only.")
        if self.headers.get("X-Qualcite") != "1":       # blocks a form posted from another site
            return self.fail(403, "Missing X-Qualcite header")
        if not self.keyed():
            return self.fail(403, "This page is out of date. Reload it (F5).")
        path = urlparse(self.path).path
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 100000:
                return self.fail(413, "Too much was sent.")
            d = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
            if not isinstance(d, dict):
                raise ValueError("Not understood.")
            if path == "/api/settings":
                return self.send_json(GATE.save(d))
            if path == "/api/key":
                return self.send_json(GATE.key(d))
            if path == "/api/key/forget":
                return self.send_json(GATE.forget())
            if path == "/api/check":
                return self.send_json(GATE.check())
            return self.fail(404, "Not found")
        except ValueError as err:
            return self.fail(400, str(err))
        except wall.Refused as err:
            return self.fail(403, str(err))
        except Exception as err:
            return self.fail(500, "%s: %s" % (type(err).__name__, err))


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"               # as Qualcite's own: on Windows it would hide a clash
    daemon_threads = True

    def handle_error(self, request, client_address):   # a caller that went away: nothing is printed
        pass

    def server_bind(self):                              # as http.server's, without asking for this computer's name
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]


def say(line):
    """One line for the program that started the Gatehouse. Never anything of a project."""
    try:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()
    except (OSError, ValueError):
        pass


def main(argv=None):
    global GATE
    ap = argparse.ArgumentParser(description="Qualcite's Gatehouse: a program of its own, started from "
                                             "the Workflow page of Qualcite.")
    ap.add_argument("--export", required=True, help="the project's ai_export folder (read only)")
    ap.add_argument("--own", required=True, help="the project's gatehouse folder (the Gatehouse's own)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--stay", action="store_true",
                    help="stop when the program that started this one closes its end (or goes away)")
    a = ap.parse_args(argv)
    try:
        GATE = Gate(a.export, a.own)
    except (NotStarted, OSError) as err:
        say("not started: %s" % err)
        return 2
    httpd = None
    for port in range(a.port, a.port + PORT_TRIES):
        try:
            httpd = LocalServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if httpd is None:
        say("not started: ports %d to %d are all in use on this computer." % (a.port, a.port + PORT_TRIES - 1))
        return 2
    if a.stay:
        def watch():
            try:
                while sys.stdin.buffer.read(1024):
                    pass
            except (OSError, ValueError, AttributeError):
                pass
            httpd.shutdown()
        threading.Thread(target=watch, daemon=True).start()
    say("listening %d" % httpd.server_address[1])
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
