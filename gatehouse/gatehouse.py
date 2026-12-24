#!/usr/bin/env python3
"""gatehouse.py - Gatehouse: a program of its own, walled off from the rest of
Qualcite (docs/DESIGN-history.md section 18; Adam, 2026-12-16).

The main program never calls an AI. This program is the one part of Qualcite that
may, and it is kept apart:

  - It is started by the main program (the Workflow page, its own card since 3.3.7)
    and shares no code with it: nothing here imports anything from app/.
  - It is given two folders and no other path: the project's AI export folder,
    which it only reads, and a folder of its own in the project, `gatehouse`, which
    is the only place in the project it writes. It knows nothing of the locked
    store, of config/projects.json or of the Anonymisation Table.
  - It listens on 127.0.0.1 only, at its own port, with a key made afresh at each
    start that its own page is given when it loads.
  - It reaches one address: the one in its settings (gatehouse/outside.py).
  - gatehouse/wall.py makes Python refuse anything else for as long as it runs.

AS BUILT (3.3.0; the wall was step 1, 3.2.2, named the prompt workshop until 3.2.3): the
wall, what Gatehouse can see of the project in numbers, and the dialogue with *Write the
prompt* (dialogue.py).

ITS SETTINGS (provider, address, model, the API key) are set on Qualcite's Settings page
since 3.3.2 (Adam, 2026-12-17). The main program never connects to Gatehouse, so it runs
this program once for each thing asked there, with --settings: one line of JSON in,
one line of JSON out, behind a wall that lets it read and write its settings folder and
nothing else of the computer, and reach only the address of its settings. *Check the key*
asks the provider for its list of models and sends the key and nothing else. A running
Gatehouse reads its settings again whenever settings.json has changed. A turn of the dialogue sends Gatehouse's instructions, the study's
description, the codebook, numbers about the collection and the dialogue so far; transcript
text only where the researcher adds it, and never while the AI export is held.

    python -B gatehouse/gatehouse.py --export "<project>/ai_export" --own "<project>/gatehouse"
    python -B gatehouse/gatehouse.py --settings      (one JSON line on its input)

Standard library only.
"""
import argparse
import json
import os
import re
import secrets
import socketserver
import stat
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))          # <Qualcite>/gatehouse
PROGRAM = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import dialogue                            # noqa: E402
import outside                             # noqa: E402
import settings as settings_file           # noqa: E402
import wall                                # noqa: E402

VERSION = "6.5.1"                         # kept in step with app/model.py by tests/test_gatehouse.py
DEFAULT_PORT = 8795                        # Qualcite itself is 8791; a site's own program takes the next ones
PORT_TRIES = 10
EXPORT_NAME, OWN_NAME = "ai_export", "gatehouse"
OLD_OWN, OLD_PLACE = "workshop", "Qualcite-prompt-workshop"     # its names in 3.2.2, when it was the prompt workshop
KEY = secrets.token_urlsafe(24)            # made afresh at every start. Since 6.4.0 the page is given it only at an
                                           # address that carries a ticket, good once; the page keeps it in the
                                           # window's own session storage. No cookie: the browser would send one
TICKETS = {}                               # to every port of this computer. ticket -> when it stops being good
SPENT = {}                                 # ticket -> when it was used, so that a second use is noticed
TICKETS_GUARD = threading.Lock()
TICKET_KEPT = 90                           # seconds
LANDINGS = {}                              # 6.4.1: where a ticket's address sends the browser on to; the landing
LANDS_FOR = 20                             # gives the page with the key for these seconds. landing -> until when.
                                           # Edge can load the address it is started with twice at once, and the
                                           # second load must not present the ticket again (app/entry.py, Landings).
TAKEN = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Qualcite: Gatehouse</title>
<style>body{font:16px/1.5 system-ui,"Segoe UI",sans-serif;color:#1f2933;background:#f3f4f6;margin:0}
main{max-width:34em;margin:12vh auto 0;background:#fff;border:1px solid #d5d9df;border-radius:8px;padding:22px 28px 14px}
h1{font-size:20px;margin:0 0 10px}p{margin:0 0 12px}</style></head>
<body><main><h1>Something else on this computer used the way in before this window did</h1>
<p>Gatehouse lets a window in once, by a ticket in its address. The ticket had already been used, so another
program on this computer used it first. Whatever that was has been shut out: the key it was given no longer
opens anything. This window was not let in either.</p>
<p>Close this window, stop Gatehouse on Qualcite's Workflow page and start it again. If you see this more than
once, have the computer looked at before you go on.</p>
</main></body></html>
"""


def mint():
    """A ticket for one opening of Gatehouse's page (6.4.0): asked for by the program that
    started Gatehouse, down the pipe it holds, and put in the address it opens."""
    now = time.time()
    with TICKETS_GUARD:
        for t in [t for t, until in TICKETS.items() if until < now]:
            del TICKETS[t]
        while len(TICKETS) >= 40:
            del TICKETS[next(iter(TICKETS))]
        ticket = secrets.token_urlsafe(24)
        TICKETS[ticket] = now + TICKET_KEPT
    return ticket


def landing():
    """A new landing: an address that gives the page with the key, for LANDS_FOR seconds."""
    now = time.time()
    with TICKETS_GUARD:
        for w in [w for w, until in LANDINGS.items() if until < now]:
            del LANDINGS[w]
        word = secrets.token_urlsafe(24)
        LANDINGS[word] = now + LANDS_FOR
    return word


def landed(given):
    given = str(given or "").encode("utf-8", "replace")
    now = time.time()
    with TICKETS_GUARD:
        return any([until >= now and secrets.compare_digest(w.encode("ascii"), given) for w, until in LANDINGS.items()])


def spend(given):
    """'in', once, for a ticket this run made that has not been used or run out; 'again' for
    one that has already let something in (whoever presents it now came second); else ''."""
    given = str(given or "").encode("utf-8", "replace")
    now, hit = time.time(), None
    with TICKETS_GUARD:
        for t, until in TICKETS.items():
            if secrets.compare_digest(t.encode("ascii"), given) and until >= now:
                hit = t
        if hit is not None:
            del TICKETS[hit]
            SPENT[hit] = now
            return "in"
        for t in [t for t, when in SPENT.items() if now - when > 900]:
            del SPENT[t]
        if any(secrets.compare_digest(t.encode("ascii"), given) for t in SPENT):
            TICKETS.clear()
            LANDINGS.clear()
            return "again"
        return ""
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}
README = ("Gatehouse's own folder (Qualcite). Gatehouse keeps here what it makes: the dialogues and\n"
          "the prompts written from them, in dialogues/, and the study's description, in study.md.\n"
          "It holds anonymised material only, like the rest of this project folder.\n"
          "Gatehouse's settings and the API key are NOT here: they are kept on the computer, outside the\n"
          "project folder and outside Qualcite's own folder.\n")


class NotStarted(Exception):
    pass


def is_link(path):
    """True for a symbolic link or a Windows junction."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) in (0xA000000C, 0xA0000003)


class Gate:
    """What this run of Gatehouse was given, and its settings."""

    def __init__(self, export, own, place=None):
        self.export, self.own = os.path.abspath(export), os.path.abspath(own)
        project = os.path.dirname(self.own)
        if os.path.basename(self.own) != OWN_NAME or os.path.basename(self.export) != EXPORT_NAME \
                or os.path.dirname(self.export) != project:
            raise NotStarted("Gatehouse is given a project's %s folder and its %s folder, and nothing else."
                             % (EXPORT_NAME, OWN_NAME))
        if not os.path.isdir(project):
            raise NotStarted("The project folder is not there.")
        for folder in (self.export, self.own):           # 6.4.0: each must be a folder of the project's own.
            if is_link(folder):                          # A link would give Gatehouse the place it leads to.
                raise NotStarted("The project's %s folder is a link to another place, not a folder of the "
                                 "project's own. Gatehouse does not start on it." % os.path.basename(folder))
        self.place = place or settings_file.folder()
        try:
            settings_file.check_place(self.place, (PROGRAM, project))
        except settings_file.NotKept as err:
            raise NotStarted(str(err))
        self.carry_old_names()
        settings_file.carry_from_this_computer(self.place)
        os.makedirs(self.place, exist_ok=True)
        os.makedirs(self.own, exist_ok=True)
        if is_link(self.own) or is_link(self.export):    # looked at again, with every folder made (6.4.0)
            raise NotStarted("A folder Gatehouse was given is a link to another place. Gatehouse does not start on it.")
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
        self._settings = settings_file.Settings(self.place)
        self._stamp = self._settings.stamp()
        self.talk = dialogue.Dialogues(self.own, self.export)
        self.lock = threading.Lock()

    @property
    def settings(self):
        """The settings, read again if Qualcite's Settings page has changed them since."""
        now = self._file_stamp()
        if now != self._stamp:
            self._settings, self._stamp = settings_file.Settings(self.place), now
        return self._settings

    def _file_stamp(self):
        try:
            st = os.stat(os.path.join(self.place, "settings.json"))
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def carry_old_names(self):
        """Once, before the wall goes up: in 3.2.2 Gatehouse was the prompt workshop, with
        a folder `workshop` in the project and its settings in `Qualcite-prompt-workshop`. Each
        is renamed where it is, if the new one is not there yet, so that an API key already
        typed is not left behind in a folder nothing reads. Nothing is copied or deleted."""
        old_place = OLD_PLACE if os.path.basename(self.place) == settings_file.FOLDER_NAME else OLD_PLACE.lower()
        for old, new in ((os.path.join(os.path.dirname(self.own), OLD_OWN), self.own),
                         (os.path.join(os.path.dirname(self.place), old_place), self.place)):
            if os.path.isdir(old) and not is_link(old) and not os.path.lexists(new):
                try:
                    os.rename(old, new)
                except OSError:
                    pass

    # -- what the page is told: never the key ---------------------------
    def seen(self):
        """What Gatehouse can see of the project, in whole numbers."""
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
        listing = self.talk.listing()
        return {"interviews": len(names), "codebook": bool(written), "written": written, "kept": kept,
                "dialogues": len(listing), "prompts": sum(x["prompts"] for x in listing)}

    def state(self):
        s = self.settings
        return {"version": VERSION, "provider": s.provider, "label": outside.PROVIDERS[s.provider]["label"],
                "address": s.address, "model": s.model, "has_key": s.has_key(), "seen": self.seen(),
                "refused": wall.refused()}

    # -- the dialogue (step 2) ---------------------------------------------
    def outside(self):
        s = self.settings
        return outside.Outside(s.provider, s.address, s.read_key(), timeout=dialogue.TIMEOUT)

    def prices(self):
        s = self.settings
        return (outside.PROVIDERS.get(s.provider, {}).get("prices") or {}).get(s.model)

    def talk_state(self):
        d = self.talk.material()
        d.update(dialogues=self.talk.listing(), kinds=[{"id": k, "label": v} for k, v in dialogue.KINDS.items()],
                 model=self.settings.model, priced=self.prices() is not None)
        return d

    def act(self, path, d):
        """What the dialogue's buttons do. Plain words back where something is refused."""
        t = self.talk
        try:
            if path == "/api/study":
                return {"study": t.set_study(d.get("text"))}
            if path == "/api/dialogue/new":
                return t.new(d.get("kind"), self.settings.provider, self.settings.model)
            if path == "/api/dialogue/add":
                return t.add(d.get("id"), d.get("what"), d.get("name"))
            if path == "/api/dialogue/drop":
                return t.drop(d.get("id"), d.get("index"))
            if path == "/api/dialogue/preview":
                return t.preview(d.get("id"), d.get("say"))
            if path == "/api/dialogue/send":
                return t.send(d.get("id"), d.get("say"), self.outside(), self.settings.model, self.prices())
            if path == "/api/dialogue/prompt":
                rec, p = t.write_prompt(d.get("id"), self.outside(), self.settings.model, self.prices())
                return {"dialogue": rec, "prompt": p}
            if path == "/api/prompt/save":
                return t.edit_prompt(d.get("id"), d.get("stamp"), d.get("body"))
        except dialogue.Refused as err:
            raise ValueError(str(err))
        except outside.Refused as err:
            raise ValueError("%s Nothing was kept of this send." % err)
        raise KeyError(path)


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

    def send_bytes(self, data, ctype, status=200, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")          # 6.4.0, with the next
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' "
                         "'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; "
                         "base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        for k, v in headers:
            self.send_header(k, v)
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
        global KEY
        if not self.local_only():
            return self.fail(403, "Gatehouse answers on this computer only.")
        path = urlparse(self.path).path
        try:
            if path in ("/", "/index.html", "/enter") or path.startswith("/in/"):
                # 6.4.0: the page carries the key only at an address with a ticket, good once; asked for
                # in any other way it is given with no key and says how Gatehouse is opened (gate.js).
                key = ""
                if path == "/enter":
                    how = spend((parse_qs(urlparse(self.path).query).get("t") or [""])[0])
                    if how == "in":                      # sent on to a landing, which gives the page (6.4.1)
                        return self.send_bytes(b"", TYPES[".html"], 302, [("Location", "/in/" + landing())])
                    elif how == "again":                 # something else used the ticket first: it is shut out
                        KEY = secrets.token_urlsafe(24)
                        return self.send_bytes(TAKEN.encode("utf-8"), TYPES[".html"], 403)
                if path.startswith("/in/") and landed(path[4:]):
                    key = KEY
                with open(os.path.join(HERE, "ui", "index.html"), encoding="utf-8") as f:
                    page = f.read().replace("__KEY__", key).replace("__VERSION__", VERSION)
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
            if path == "/api/talk":
                return self.send_json(GATE.talk_state())
            q = parse_qs(urlparse(self.path).query)
            if path == "/api/dialogue":
                try:
                    return self.send_json(GATE.talk.load((q.get("id") or [""])[0]))
                except dialogue.Refused as err:
                    return self.fail(404, str(err))
            if path == "/api/prompt":
                try:
                    return self.send_json(GATE.talk.prompt((q.get("id") or [""])[0], (q.get("stamp") or [""])[0]))
                except dialogue.Refused as err:
                    return self.fail(404, str(err))
            return self.fail(404, "Not found")
        except FileNotFoundError:
            return self.fail(404, "Not found")
        except wall.Refused as err:
            return self.fail(403, str(err))
        except Exception as err:                        # keep Gatehouse alive, tell the page
            return self.fail(500, "%s: %s" % (type(err).__name__, err))

    def do_POST(self):
        if not self.local_only():
            return self.fail(403, "Gatehouse answers on this computer only.")
        if self.headers.get("X-Qualcite") != "1":       # blocks a form posted from another site
            return self.fail(403, "Missing X-Qualcite header")
        if not self.keyed():
            return self.fail(403, "This page is out of date. Reload it (F5).")
        path = urlparse(self.path).path
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 1000000:
                return self.fail(413, "Too much was sent.")
            d = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
            if not isinstance(d, dict):
                raise ValueError("Not understood.")
            if path.startswith(("/api/dialogue/", "/api/prompt/")) or path == "/api/study":
                try:
                    return self.send_json(GATE.act(path, d))
                except KeyError:
                    return self.fail(404, "Not found")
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


# -- the settings, asked for by Qualcite's Settings page (3.3.2) ------------------
def settings_state(s, place):
    return {"provider": s.provider, "address": s.address, "model": s.model, "has_key": s.has_key(),
            "changed": s.d.get("changed") or None,
            "kept_in": place, "usual_place": settings_file.folder(),
            "providers": [{"id": k, "label": v["label"], "address": v["address"], "models": v["models"],
                           "notes": v.get("notes") or {}} for k, v in sorted(outside.PROVIDERS.items())]}


def settings_once(request, place=None):
    """One thing asked of Gatehouse's settings, behind the wall: `do` is state, save, key,
    forget or check. Returns a dict for the page; the key is never in it. Raises ValueError
    with the reason in plain words."""
    place = place or settings_file.folder()
    try:
        settings_file.check_place(place, (PROGRAM, ))
    except settings_file.NotKept as err:
        raise ValueError(str(err))
    old = os.path.join(os.path.dirname(place),
                       OLD_PLACE if os.path.basename(place) == settings_file.FOLDER_NAME else OLD_PLACE.lower())
    if os.path.isdir(old) and not os.path.lexists(place):
        try:
            os.rename(old, place)                        # as Gate.carry_old_names, for the settings alone
        except OSError:
            pass
    settings_file.carry_from_this_computer(place)
    os.makedirs(place, exist_ok=True)
    wall.raise_wall(read=(HERE, ), write=(place, ))
    s = settings_file.Settings(place)
    do = request.get("do")
    try:
        if do == "save":
            s.set(request.get("provider"), request.get("address"), request.get("model"))
            return dict(settings_state(s, place), key_forgotten=bool(getattr(s, "forgot", False)))
        elif do == "key":
            # 6.4.0: the key is for the provider and address the card showed when it was typed. Where
            # they are not what is kept now, something changed them since, and nothing is saved.
            for name, now in (("provider", s.provider), ("address", s.address)):
                if request.get(name) is not None and str(request.get(name)) != now:
                    raise ValueError("Not saved. The provider or the address has been changed since this card was "
                                     "drawn. The card now shows what is kept: look at the address, and type the "
                                     "key again only if it is the one you mean.")
            s.set_key(request.get("key"))
        elif do == "forget":
            s.forget_key()
        elif do == "check":
            try:
                ids = outside.Outside(s.provider, s.address, s.read_key()).models()
            except outside.Refused as err:
                raise ValueError(str(err))
            return {"ok": True, "models": len(ids), "has_model": s.model in ids, "model": s.model}
        elif do != "state":
            raise ValueError("Not understood.")
    except settings_file.NotKept as err:
        raise ValueError(str(err))
    return settings_state(s, place)


def settings_main(place=None):
    """--settings: one line of JSON in, one line of JSON out, and stop."""
    try:
        line = sys.stdin.buffer.readline(100000)
        request = json.loads(line.decode("utf-8") or "{}")
        if not isinstance(request, dict):
            raise ValueError("Not understood.")
        answer = settings_once(request, place)
    except (ValueError, wall.Refused) as err:
        answer = {"error": str(err)}
    except Exception as err:                         # said plainly; never the key, which no message holds
        answer = {"error": "%s: %s" % (type(err).__name__, err)}
    say(json.dumps(answer, ensure_ascii=True))
    return 0 if "error" not in answer else 2


def say(line):
    """One line for the program that started Gatehouse. Never anything of a project."""
    try:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()
    except (OSError, ValueError):
        pass


def main(argv=None):
    global GATE
    ap = argparse.ArgumentParser(description="Qualcite's Gatehouse: a program of its own, started from "
                                             "the Workflow page of Qualcite.")
    ap.add_argument("--export", help="the project's ai_export folder (read only)")
    ap.add_argument("--own", help="the project's gatehouse folder (Gatehouse's own)")
    ap.add_argument("--settings", action="store_true",
                    help="do one thing asked of its settings (a line of JSON on its input) and stop")
    ap.add_argument("--kept-in", default="", metavar="FOLDER",
                    help="the folder its settings and key are kept in, where this computer's is not the usual "
                         "one (4.2.0: chosen on Qualcite's Settings page)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--stay", action="store_true",
                    help="stop when the program that started this one closes its end (or goes away)")
    a = ap.parse_args(argv)
    place = os.path.abspath(a.kept_in) if a.kept_in else None
    if a.settings:
        return settings_main(place)
    if not (a.export and a.own):
        say("not started: Gatehouse is given a project's %s folder and its %s folder." % (EXPORT_NAME, OWN_NAME))
        return 2
    try:
        GATE = Gate(a.export, a.own, place)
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
                while True:
                    line = sys.stdin.buffer.readline(1024)
                    if not line:
                        break
                    if line.strip() == b"ticket":        # 6.4.0: the program that started this one asks for
                        say("ticket " + mint())          # a ticket, to open the page with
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
