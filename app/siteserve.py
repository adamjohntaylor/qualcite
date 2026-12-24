#!/usr/bin/env python3
"""siteserve.py - a built site's own program (docs/DESIGN-history.md sections 13 and 15).

A Qualcite site is kept in the folder 'web' of its project's locked store,
because since 2.0.0 its pages show the words as they were spoken, with real
names. Nothing of it is ever written to the project folder. Double-clicking Open-site.cmd in that
folder starts this program, which shows the site in a browser on this computer
only (127.0.0.1) and does the three things pages on a disk cannot do:

    shows the project as it is now   each page is made afresh from the project
    plays the recordings             by interview id, from the locked store
    takes coding                     a passage selected on an interview's page is
                                     coded into the project file, in the positions
                                     of the anonymised text (restore.Map), and the
                                     .qdpx follows
    takes corrections                a turn corrected against its recording is kept
                                     as typed in the locked store, and reaches the
                                     project only through the table (edits.py)

    siteserve.py <site folder> [--port 8792] [--open] [--machine FILE]

The site's folder says which project it was built for, by id, and nothing else:
where the project folder and the locked store are is read from this computer's
own file (config/projects.json), never from the site. The workflow program
(qualcite.py) does not have to be running, and does not show these pages.

Who may ask (since 6.4.0; app/entry.py; docs/DESIGN-history.md section 24). Requests must
be addressed to this computer at this port, and nothing is shown outside the site's
place: a long random word, made at each start, that is the first part of the path
of every page, script, style, recording and change (/<place>/index.html). The
browser this program itself opens is sent there, once, by a ticket in the address
it is opened at. No cookie is used: the browser would send one to every port of
this computer. A change also needs a header a form on another website cannot send.
(Until 6.4.0 the pages were given to anything on this computer that asked, and a
pass to any request that said it came from a reader: a choice made when a site's
pages were anonymised, which they have not been since version 2.) What this does
not stop: a program running under the researcher's own Windows account that reads
the locked store itself.

Standard library only; Python 3.8+.
"""
import argparse
import json
import mimetypes
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlparse

sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import answers                                    # noqa: E402
import edits                                      # noqa: E402
import entry                                      # noqa: E402
import media                                      # noqa: E402
import model                                      # noqa: E402
import qdpx                                       # noqa: E402
import sitebuild                                  # noqa: E402
import window                                     # noqa: E402
from model import ModelError                      # noqa: E402
from study import SEP, Study                      # noqa: E402

VERSION = model.VERSION
DEFAULT_PORT = 8792        # the workflow program uses 8791
PORT_TRIES = 10
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".svg": "image/svg+xml",
         ".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
         ".m4a": "audio/mp4", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg",
         ".oga": "audio/ogg", ".aac": "audio/aac", ".flac": "audio/flac"}
NOT_LET_IN = "Start this site with Open-site in its folder, and use the window it opens."
NOT_LET_IN_PAGE = ("Qualcite site", "This site is not open in this window",
                   ("The site shows interviews with real names, so it opens only in the window its own program "
                    "opens for it.",
                    "To open it, double-click Open-site in the site's folder, or click Open the site in Qualcite "
                    "(Workflow page, step 4, the site segment). If the site is already running, that opens it "
                    "again here.",
                    "An address typed in, kept as a bookmark or copied from another window does not open it."))
INLINE = re.compile(r"<script>(\nwindow\.SEARCH_SITE = .*?;\n)</script>", re.S)   # the one script written in a page


class Desk:
    """One site, the project it was built for, and that project as it is now."""
    QDPX_DELAY = 1.5                                # seconds after the last change

    def __init__(self, site_dir, machine_file=None):
        self.site_dir = os.path.abspath(site_dir)
        self.machine_file = machine_file
        self.tickets = entry.Tickets()              # each lets one browser in, once (6.4.0)
        self.place = entry.secret()                 # the first part of every path, made afresh at every
        self.word = ""                              # start; and the word a second start must carry (serve)
        pid = model.site_owner(self.site_dir)
        if pid is None:
            raise ModelError("This folder is not a site built by Qualcite.")
        if not pid:
            raise ModelError("This site was built by an earlier Qualcite and does not say which project it "
                             "belongs to. Build the site again from Qualcite (Workflow page, step 4: the site segment).")
        root = self.machine().root_of(pid)
        if not root or not os.path.isfile(os.path.join(root, model.PROJECT_FILE)):
            raise ModelError("This computer does not know the project this site was built from, or its folder "
                             "is not there. Open the project in Qualcite on this computer, then start the site "
                             "again.")
        self.study = Study(root)
        if not self.locked() or model.canon(model.site_place(self.locked())) != model.canon(self.site_dir):
            raise ModelError("Since Qualcite 2 a site holds real names and is kept in the project's locked store. "
                             "This folder is not that place, or this computer does not know where the locked "
                             "store is. Build the site again from Qualcite (Workflow page, step 4: the site segment) and open it from there.")
        self.study.backup()
        self.lock = self.study.lock
        self._site, self._stamp, self._stale, self._maps = None, None, False, {}
        self._timer, self.qdpx_error = None, ""

    def machine(self):
        return model.Machine(self.machine_file)

    def locked(self):
        return self.machine().locked_for(self.study.p)

    def _records(self):
        """When each of the locked store's records of step 3, and each correction, last changed."""
        out, locked = [], self.locked()
        for sub in ("restore", "edits"):
            folder = os.path.join(locked, sub)
            try:
                out += sorted((sub, n, os.path.getmtime(os.path.join(folder, n))) for n in os.listdir(folder))
            except OSError:
                pass
        return tuple(out)

    # -- the project as pages ------------------------------------------
    def site(self):
        """The pages of the project as it is now. Made again only when the project
        file has changed. Take it with the lock held."""
        st = self.study.fresh()
        stamp = (st.mtime, tuple(sorted((s["id"], os.path.getmtime(st.text_path(s)))
                                        for s in st.sources
                                        if st.text_path(s) and os.path.isfile(st.text_path(s)))), self._records(),
                 answers.stamp_of_themes(st),                # answers pasted back since (Gatehouse, step 4)
                 # 3.5.2: the real names on the Corpus page. The table is read again only when it has changed.
                 tuple(sorted((k, tuple(v)) for k, v in sitebuild.real_names(st, self.locked()).items())))
        if self._site is None or stamp != self._stamp:
            pic, self._maps, _counts, mark = sitebuild.restored(st, self.locked())
            self._site = sitebuild.Site(pic, VERSION)
            self._stamp = stamp
            rec = sitebuild.record(st.p, self.site_dir)
            self._stale = rec.get("fingerprint") != mark
        return self._site

    def page(self, name):
        with self.lock:
            make = self.site().routes().get(name)
            return make() if make else None

    def state(self):
        with self.lock:
            site = self.site()
            st = self.study
            states = media.states(st.p, self.locked())
            for sid, v in states.items():
                v["why"] = media.WHY.get(v["state"], "")
                if sid in site.source:                 # 3.2.0: the search page knows a hit's interview by its page's name
                    v["slug"] = site.source[sid]["slug"]
            codes = [{"id": c["id"], "name": c["name"], "parent": c["up"]["id"] if c["up"] else None,
                      "path": SEP.join(c["path"]), "depth": len(c["path"]) - 1, "color": c["color"],
                      "own_color": (st.code(c["id"]) or {}).get("color") or "",
                      "description": c.get("description") or "", "count": c["direct"], "slug": c["slug"]}
                     for c in site.codes]
            return {"app": "Qualcite", "site": True, "version": VERSION, "media": "_qualcite/media/",
                    "sources": states, "stale": self._stale, "coder": st.coder(), "codes": codes,
                    "qdpx_error": self.qdpx_error, "edit_why": edits.ready(st, self.locked())}

    def turn(self, sid, time):
        """Where one turn's correction stands, for the page's editor."""
        with self.lock:
            site = self.site()
            if sid not in site.source:
                raise KeyError("No such interview")
            block = next((b for b in site.source[sid]["blocks"] if b["tsf"] == time), None)
            if block is None:
                raise ValueError("That turn is not in the interview as the project has it now. Reload the page.")
            return dict(edits.info(self.study, self.locked(), sid, time), text=block["text"])

    def _lost(self, sid, r):
        """The codings a correction could not place again, in the words the page showed."""
        site, m, out = self._site, self._maps.get(sid), []
        for c in r.pop("lost", []):
            words = ""
            if site is not None and m is not None and sid in site.source:
                a, b = m.span_to_rest(c["start"], c["end"])
                words = site.source[sid]["text"][a:b]
            out.append({"code": c["code"], "text": words})
        r["lost"] = out
        return r

    def codings(self, sid):
        """Every coding on one interview, for the page that codes it."""
        with self.lock:
            site = self.site()
            if sid not in site.source:
                raise KeyError("No such interview")
            return {"length": len(site.source[sid]["text"]),
                    "codings": [{"id": c["id"], "code": c["code"]["id"], "path": SEP.join(c["code"]["path"]),
                                 "color": c["code"]["color"], "start": c["start"], "end": c["end"],
                                 "user": c["user"], "note": c["note"]} for c in site.by_source.get(sid, [])]}

    # -- changes ---------------------------------------------------------
    def typed(self, d, keys):
        """6.4.0: words typed on a page that are kept in the project file (a code's name or
        description, a coding's note) go through the table first, as a corrected turn does
        (edits.through_table): the project folder is the one an AI may be given. Returns how
        many replacements were made. Where the table cannot be read the change is refused."""
        n = 0
        for k in keys:
            if d.get(k) is None:
                continue
            if not isinstance(d[k], str):
                raise ValueError("That is not something Qualcite can keep as words.")
            if len(d[k]) > edits.LIMIT:
                raise ValueError("That is too long (the limit is %d characters)." % edits.LIMIT)
            d[k], m = edits.through_table(self.study, self.locked(), d[k])
            n += m
        return n

    def change(self, what, d):
        with self.lock:
            self.site()                              # the project and the maps as they are now
            st = self.study
            replaced = 0
            if what in ("coding", "coding/update"):
                replaced = self.typed(d, ("note", ))
            elif what in ("code", "code/update"):
                replaced = self.typed(d, ("name", "description"))
                parent = d.get("parent") if what == "code" or "parent" in d \
                    else (st.code(d.get("id")) or {}).get("parent")
                if replaced and d.get("name") and st.name_taken(d["name"], parent, but=d.get("id")):
                    raise ValueError("Not saved. With the name your table holds replaced, this code would be called "
                                     "\"%s\", and there is already a code called that there." % d["name"].strip())
            if what == "coding":
                # The page counts in the restored wording; the project keeps anonymised
                # positions. Only the two numbers cross, never the words between them.
                m = self._maps.get(d["source"])
                if m is None:
                    raise KeyError("No such interview")
                start, end = int(d["start"]), int(d["end"])
                if not 0 <= start < end <= m.r_len:
                    raise ValueError("That selection is not inside the text.")
                start, end = m.span_to_anon(start, end)
                out = {"added": st.add_codings(d["source"], start, end, d["codes"], d.get("note", ""))}
            elif what in ("turn", "turn/undo"):
                # A turn corrected against its recording. What was typed stays in the locked
                # store; the project is given only what step 3's own function makes of it.
                if what == "turn":
                    r = edits.correct(st, self.locked(), d["source"], d["time"], d.get("text"), st.coder())
                else:
                    r = edits.undo(st, self.locked(), d["source"], d["time"])
                out = self._lost(d["source"], r)
                self._site = None
            elif what == "coding/delete":
                st.delete_codings(d["ids"])
                out = {"ok": True}
            elif what == "coding/update":
                st.note_coding(d["id"], d.get("note", ""))
                out = {"ok": True}
            elif what == "code":
                out = {"id": st.add_code(d.get("name"), d.get("parent"), d.get("description", ""), d.get("color"))}
            elif what == "code/update":
                st.update_code(d)
                out = {"ok": True}
            elif what == "code/delete":
                st.delete_code(d["id"])
                out = {"ok": True}
            elif what == "theme/archive":            # decision 13: archived and restored; nothing is deleted
                try:
                    out = answers.set_archived(st, d.get("key"), bool(d.get("archived")))
                except answers.NotRead as err:
                    raise ValueError(str(err))
                self._site = None
            elif what == "code/merge":
                st.merge_code(d["from"], d["into"])
                out = {"ok": True}
            elif what == "write":                   # bring the pages in the folder up to the project
                r = sitebuild.build(st, self.site_dir, VERSION, self.machine_file, locked=self.locked())
                self._site = None
                return {"ok": True, "counts": r.get("counts")}
            else:
                raise KeyError(what)
            self.touch()
            if replaced:
                out["replaced"] = replaced           # the page says so, in one line
            return out

    def touch(self):
        """The .qdpx file follows a change, a moment after the last one."""
        if self._timer:
            self._timer.cancel()
        self._timer = threading.Timer(self.QDPX_DELAY, self.write_qdpx)
        self._timer.daemon = True
        self._timer.start()

    def write_qdpx(self):
        try:
            with self.lock:
                self.study.fresh()
            r = qdpx.write(self.study, VERSION)
            self.qdpx_error = r.get("error") or ""
        except Exception as err:                     # the background must not die; the page is told
            self.qdpx_error = "The .qdpx file could not be written (%s)." % type(err).__name__



# A window of its own (6.1.0, Adam: "a similar 'app' appearance as Qualcite itself"): Edge in its
# app mode, as Qualcite's, with a profile of the sites' own, so that this program can tell when
# its last window is closed. All sites open on this computer share that profile and its Edge.
WINDOW = window.Window("window-site")
OWN = {"on": False, "shown": 0.0}                 # in a window of its own; when a second start last had it shown
IN_HAND = {"n": 0}                                # changes a page has asked for and not yet had its answer to
IN_HAND_GUARD = threading.Lock()
QUIET = {"on": False}                             # started with no console (pythonw)
LINK = re.compile(r"^[\w./%-]+(#[\w.:%-]*)?$")     # a page of this site, as a link on one of its pages names it


def busy():
    """True while a change a page asked for (coding, a correction, the pages being updated) is
    still being made: closing the window must not cut it short."""
    with IN_HAND_GUARD:
        return IN_HAND["n"] > 0


class Handler(BaseHTTPRequestHandler):
    server_version = "QualciteSite/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def local_only(self):
        host = (self.headers.get("Host") or "").strip().lower()
        port = self.server.server_port
        return host in ("localhost:%d" % port, "127.0.0.1:%d" % port, "[::1]:%d" % port)

    def inside(self, rel):
        """The rest of a path that is in the site's place, or None: nothing is served outside it."""
        first, slash, rest = rel.partition("/")
        return rest if slash and entry.same(first, self.server.desk.place) else None

    def end_headers(self):
        """Every answer carries the headers that keep it to this site's own pages (6.4.0)."""
        for k, v in entry.headers(getattr(self, "inline", ())):
            self.send_header(k, v)
        BaseHTTPRequestHandler.end_headers(self)

    def not_let_in(self, rel):
        """No pass: a plain page for a page, a plain reason for anything else. Nothing of the site."""
        if rel.endswith(".html") or "." not in os.path.basename(rel):
            return self.send_bytes(entry.not_let_in(*NOT_LET_IN_PAGE), TYPES[".html"], 403)
        return self.fail(403, NOT_LET_IN)

    def show_again(self):
        """A second start (Open-site clicked while the site is running) asks this program to
        show the site: its window is opened again if it has gone, or the browser is opened,
        each at an address with a ticket of its own. The one asking is told only whether it
        was done, never the ticket. Not more often than every two seconds."""
        desk = self.server.desk
        if not desk.word or not entry.same(self.headers.get("X-Qualcite-Show"), desk.word):
            return False, 0                          # not asked by Qualcite's own start on this computer
        if OWN["on"] and WINDOW.pid():
            return True, WINDOW.pid()                # the window is there: the second start brings it forward
        if time.time() - OWN["shown"] < 2:
            return True, 0
        OWN["shown"] = time.time()
        url = enter_url(self.server.server_port, self.server.desk)
        if OWN["on"]:
            return bool(WINDOW.open(url)), WINDOW.pid()
        import webbrowser
        return bool(webbrowser.open(url)), 0

    def send_bytes(self, data, ctype, status=200, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_json(self, obj, status=200):
        self.send_bytes(json.dumps(obj, ensure_ascii=False).encode("utf-8"), TYPES[".json"], status)

    def fail(self, status, message):
        self.send_json({"error": message}, status)

    def redirect(self, to, headers=()):
        self.send_response(302)
        self.send_header("Location", to)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()

    def send_file(self, path):
        if not os.path.isfile(path):
            return self.fail(404, "Not found")
        size = os.path.getsize(path)
        start, end, part = 0, size - 1, False
        m = re.match(r"bytes=(\d*)-(\d*)$", (self.headers.get("Range") or "").strip())
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
            else:
                start = max(0, size - int(m.group(2)))
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            part = True
        ctype = TYPES.get(os.path.splitext(path)[1].lower()) or mimetypes.guess_type(path)[0] \
            or "application/octet-stream"
        self.send_response(206 if part else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "no-store")
        if part:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(262144, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        self.inline = ()
        if not self.local_only():
            return self.fail(403, "This site answers on this computer only.")
        url = urlparse(self.path)
        rel = unquote(url.path).lstrip("/") or "index.html"
        qs = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if rel == "favicon.ico":
                self.send_response(204)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if rel == "_qualcite/ping":              # lets a second start recognise a site already open
                shown, pid = False, 0                # a second start asks for the site to be shown; a page
                if self.headers.get("X-Qualcite-Show"):                  # of another website cannot send this,
                    shown, pid = self.show_again()                       # and it must be this run's word
                return self.send_json({"app": "Qualcite site", "version": VERSION,
                                       "project": self.server.desk.study.p.id, "shown": bool(shown),
                                       "window": bool(shown and OWN["on"]), "pid": pid})
            if rel == "_qualcite/enter":             # how this program lets in the browser it opens: by a
                to = qs.get("to") or "index.html"    # ticket in the address, good once (6.4.0)
                if not re.match(r"^[\w./-]+$", to) or ".." in to or to.startswith("/"):
                    to = "index.html"
                desk = self.server.desk
                if desk.tickets.spend(qs.get("t")):  # sent into the site's place: every link from there is relative
                    return self.redirect("/%s/%s" % (desk.place, quote(to, safe="/")))
                if desk.tickets.used_before(qs.get("t")):
                    # Something else used this ticket first. Whoever holds the place it was sent to is
                    # shut out: the site moves to a new place, and this browser is told plainly.
                    desk.place = entry.secret()
                    desk.tickets.void()
                    return self.send_bytes(entry.not_let_in("Qualcite site", *entry.TAKEN), TYPES[".html"], 403)
                return self.redirect("/" + quote(to, safe="/"))      # not let in: the page says how the site is opened
            asked, rel = rel, self.inside(rel)       # 6.4.0: nothing of the site outside its place
            if rel is None:
                return self.not_let_in(asked)
            rel = rel or "index.html"
            if rel.startswith("_qualcite/"):
                what = rel[len("_qualcite/"):]
                if what == "state":
                    return self.send_json(self.server.desk.state())
                m = re.match(r"source/([\w-]+)$", what)
                if m:
                    return self.send_json(self.server.desk.codings(m.group(1)))
                m = re.match(r"turn/([\w-]+)$", what)
                if m:
                    return self.send_json(self.server.desk.turn(m.group(1), qs.get("t") or ""))
                m = re.match(r"media/([\w-]+)$", what)
                if m:
                    state, _kind, path = media.find(self.server.desk.study.p, self.server.desk.locked(), m.group(1))
                    if not path:
                        return self.fail(409 if state == "online" else 404, media.WHY.get(state, "No recording."))
                    return self.send_file(path)
                return self.fail(404, "Not found")
            # a page of the project as it is now; then the site's own scripts and styles
            page = self.server.desk.page(rel)
            if page is not None:
                if rel.endswith(".html"):            # the search page's one written-in script, named by its hash
                    self.inline = tuple(INLINE.findall(page)[:1])
                return self.send_bytes(page.encode("utf-8"), TYPES[os.path.splitext(rel)[1].lower()])
            with self.server.desk.lock:
                kit = sitebuild.kit_files(self.server.desk.site().groups)
            path = kit.get(rel) or sitebuild.resolve(self.server.desk.site_dir, rel)
            if not path or rel.endswith(".html"):
                return self.fail(404, "That page is not in the site.")
            return self.send_file(path)
        except KeyError as err:
            return self.fail(404, str(err).strip("'"))
        except (ModelError, ValueError) as err:
            return self.fail(400, str(err))
        except Exception as err:                     # keep the program alive, tell the page
            return self.fail(500, "%s: %s" % (type(err).__name__, err))

    def do_POST(self):
        with IN_HAND_GUARD:
            IN_HAND["n"] += 1
        try:
            return self.post()
        finally:
            with IN_HAND_GUARD:
                IN_HAND["n"] -= 1

    def outward(self, what, data):
        """In a window of its own a link that opens another window is handed to this program
        (site.js): a website goes to the researcher's browser, a page of this site to another
        window like this one. Otherwise Edge would open its ordinary window, tabs and all."""
        if what == "outside":
            href = str(data.get("href") or "")
            if not OWN["on"] or not href.startswith("https://") or len(href) > 2000:
                return {"opened": False}
            import webbrowser
            return {"opened": bool(webbrowser.open(href))}
        to = str(data.get("to") or "")
        if not OWN["on"] or not LINK.match(to) or ".." in to or to.startswith("/") or len(to) > 500:
            return {"opened": False}
        return {"opened": bool(WINDOW.open("http://localhost:%d/%s/%s" % (self.server.server_port,
                                                                              self.server.desk.place, to)))}

    def post(self):
        self.inline = ()
        try:                                         # the body is read before anything is refused
            n = int(self.headers.get("Content-Length") or 0)
            sent = self.rfile.read(n) if n else b""
        except (ValueError, OSError):
            sent = None
        if not self.local_only():
            return self.fail(403, "This site answers on this computer only.")
        if self.headers.get("X-From-Site") != "1":       # a form on another website cannot send this
            return self.fail(403, "Missing X-From-Site header")
        origin = (self.headers.get("Origin") or "").lower()
        port = self.server.server_port
        if origin and origin not in ("http://localhost:%d" % port, "http://127.0.0.1:%d" % port,
                                     "http://[::1]:%d" % port):
            return self.fail(403, "This site takes changes from its own pages only.")
        rel = self.inside(unquote(urlparse(self.path).path).lstrip("/"))
        if rel is None:                              # 6.4.0: a change comes from a page in the site's place
            return self.fail(403, NOT_LET_IN)
        try:
            data = json.loads(sent.decode("utf-8")) if sent else {}
            if not rel.startswith("_qualcite/"):
                return self.fail(404, "Not found")
            what = rel[len("_qualcite/"):]
            if what in ("outside", "window"):
                return self.send_json(self.outward(what, data))
            return self.send_json(self.server.desk.change(what, data))
        except KeyError as err:
            return self.fail(400, "Missing or unknown: %s" % str(err).strip("'"))
        except (ModelError, ValueError, OSError) as err:
            return self.fail(400, str(err))
        except Exception as err:
            return self.fail(500, "%s: %s" % (type(err).__name__, err))


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"
    daemon_threads = True
    desk = None                                      # the one site this server shows


def enter_url(port, desk, lasting=False):
    """An address that lets one browser in, once: it carries a ticket made for it (6.4.0)."""
    return "http://localhost:%d/_qualcite/enter?t=%s" % (port, desk.tickets.mint(lasting))


def same_site_on(port, pid, show=False):
    """What the program already listening on this port says of itself, if it is this project's
    site; else None. With show, it is asked to show the site itself: its window, or the
    browser. (This start cannot: only the running program can let a browser in.)"""
    import http.client
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=1.5)
        word = entry.read_word("site", port) if show else ""        # only this computer's own start can ask
        c.request("GET", "/_qualcite/ping", headers=dict({"Host": "localhost:%d" % port},
                                                         **({"X-Qualcite-Show": word} if word else {})))
        r = c.getresponse()
        d = json.loads(r.read(4096).decode("utf-8")) if r.status == 200 else {}
        c.close()
        return d if d.get("app") == "Qualcite site" and d.get("project") == pid else None
    except Exception:
        return None


def serve(site_dir, port=DEFAULT_PORT, machine_file=None, show=False):
    """Start the site's program. Returns (server, desk); the caller runs serve_forever."""
    desk = Desk(site_dir, machine_file)
    last = None
    for p in range(port, port + PORT_TRIES):
        try:
            httpd = LocalServer(("127.0.0.1", p), Handler)
            httpd.desk = desk
            desk.word = entry.keep_word("site", p)   # what a second start must carry to have the site shown again
            return httpd, desk
        except OSError as err:
            last = err
            there = same_site_on(p, desk.study.p.id, show)
            if there is not None:
                raise ModelError("already:%d:%d:%d:%d" % (p, 1 if there.get("window") else 0,
                                                             int(there.get("pid") or 0), 1 if there.get("shown") else 0))
    raise ModelError("The site could not start: ports %d to %d are all in use (%s)." % (port, port + PORT_TRIES - 1, last))


NO_EDGE = ("The site is open in your browser, because Microsoft Edge was not found on this computer to give "
           "it a window of its own.\n\nLeave this box open while you read and code. Click OK to stop the site.")
TITLE = "Qualcite site"


def tell(text, warn=False):
    """Said at the start: printed where there is a console, in a box where there is none."""
    if QUIET["on"]:
        window.box(text, TITLE, warn)
    else:
        print(text)


def watch_window(httpd):
    """Closing the site's window stops its program, as closing the green window did; never in
    the middle of a change a page has asked for. Looked at twice, a moment apart, so that a
    window being opened again is not taken for none."""
    while True:
        time.sleep(1.5)
        if WINDOW.alive() or busy():
            continue
        time.sleep(1.5)
        if WINDOW.alive() or busy():
            continue
        httpd.shutdown()
        return


def stop_box(httpd):
    """With neither a window of its own nor a console: a box that stays open while the site is
    in the browser, and stops it when OK is clicked."""
    window.box(NO_EDGE, TITLE)
    while busy():
        time.sleep(0.5)
    httpd.shutdown()


def quiet_start():
    """Started with no console (pythonw, as Open-site.cmd does since 6.1.0) there is nothing to
    print to, and print would stop the program. What would be printed goes nowhere; what must
    be said is said in a box."""
    if sys.stdout is None or sys.stderr is None:
        QUIET["on"] = True
        nowhere = open(os.devnull, "w", encoding="utf-8")
        sys.stdout = sys.stdout or nowhere
        sys.stderr = sys.stderr or nowhere


def main(argv=None):
    quiet_start()
    ap = argparse.ArgumentParser(description="Show a site built by Qualcite, with its recordings and coding.")
    ap.add_argument("site", help="the site's folder")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--window", action="store_true",
                    help="open the site in a window of its own (Microsoft Edge without its tabs and address bar); "
                         "closing that window stops this program")
    ap.add_argument("--machine", default=None, help="the machine file (default config/projects.json)")
    a = ap.parse_args(argv)
    try:
        os.chdir(model.PROGRAM)                      # not the site's folder: Qualcite must be able to replace it
    except OSError:
        pass
    try:
        httpd, desk = serve(a.site, a.port, a.machine, show=a.window or a.open)
    except ModelError as err:
        m = re.match(r"already:(\d+):(\d):(\d+):(\d)$", str(err))
        if m:                                        # the program already running shows it: only it can
            if m.group(2) == "1" and int(m.group(3)):    # let a browser in (6.4.0). Its window comes forward.
                window.to_front(int(m.group(3)), None)
            print("This site is open already%s." % (": it has been shown again" if m.group(4) == "1" else
                                                    ". Start it with Open-site in its folder to see it"))
            return 0
        tell("The site was not opened. %s" % err, warn=True)
        return 1
    except Exception as err:
        if not QUIET["on"]:
            raise
        tell("The site was not opened. %s: %s" % (type(err).__name__, err), warn=True)
        return 1
    port = httpd.server_port
    print("Qualcite site %s: %s (this computer only).\n" % (VERSION, desk.study.p.name))
    sys.stdout.flush()
    if a.window and WINDOW.open(enter_url(port, desk)) and WINDOW.wait_until_there():
        OWN["on"] = True
        print("It is in a window of its own. Close that window to stop.")
        sys.stdout.flush()
        threading.Thread(target=watch_window, args=(httpd, ), daemon=True).start()
    else:
        if a.open or a.window:
            import webbrowser
            threading.Timer(0.6, webbrowser.open, [enter_url(port, desk)]).start()
            print("It is opening in your browser. To see it again later, start it again (Open-site in its folder).")
        elif not QUIET["on"]:                        # an address that lets one browser in, once
            print("  Open it at  %s\n" % enter_url(port, desk, lasting=True))
            print("That address works once, within ten minutes. To open the site again, start it again "
                  "(Open-site in its folder).")
        print("The pages show the project as it is now, play the recordings, and take coding and corrections.")
        print("Close this window to stop.")
        sys.stdout.flush()
        if QUIET["on"]:                              # nothing to close: a box that stops it
            threading.Thread(target=stop_box, args=(httpd, ), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        entry.drop_word("site", port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
