#!/usr/bin/env python3
"""Tests on the app itself (roadmap Phase 4): the server's API, driven over
HTTP on a spare port, on the synthetic study and on temporary folders.

    python -B -m unittest discover -s tests -v

Nothing here reads a real study.
"""
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import xml.etree.ElementTree as ET
from urllib.parse import quote
import zipfile

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app", "qualcite.py")
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
import make_synthetic_study as syn      # noqa: E402
import media                            # noqa: E402
import model                            # noqa: E402
import sitebuild                        # noqa: E402
from study import Study                 # noqa: E402
from text import parse_turns            # noqa: E402

PSEUDONYMS = ["Helena", "Sylvia", "Agnes", "Julian"]


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


# The project file as the checks read it. Until 4.2.1 these were Study.source_view, extracts and matrix, kept
# in the program from the days when Qualcite showed interviews itself (before 1.0.0) and used since by the
# checks alone; they are the checks' own now. The site has its own reading of a project (sitebuild.py).
def view_of(st, sid):
    src = st.source(sid)
    text = st.text(src)
    if text is None:
        raise ValueError("This interview has not been built into the project yet.")
    turns = parse_turns(text, st.researchers())
    blocks = [{"n": t["n"], "o": t["body"], "text": text[t["body"]:t["end"]], "ts": t["ts"], "t": t["t"],
               "speaker": t["speaker"], "researcher": t["researcher"]} for t in turns]
    codings = [{"id": c["id"], "start": c["start"], "end": c["end"], "code": c["code"], "user": c["user"],
                "note": c.get("note", ""), "created": c.get("created")} for c in st.codings if c["source"] == sid]
    return {"id": sid, "name": src["name"], "group": src.get("group"), "transcript": len(turns) >= 3,
            "blocks": blocks, "codings": codings, "length": len(text)}


def extracts_of(st, cid):
    ids, out = st.descendants(cid), []
    for c in st.codings:
        src = st.source(c["source"]) if c["code"] in ids else None
        text = st.text(src) if src else None
        if text is None:
            continue
        turn = ([t for t in parse_turns(text) if t["start"] <= c["start"]] or [None])[-1]
        out.append({"id": c["id"], "source": src["id"], "source_name": src["name"], "start": c["start"], "end": c["end"],
                    "text": text[c["start"]:c["end"]], "ts": turn["ts"] if turn else "",
                    "speaker": turn["speaker"] if turn else "", "code": c["code"], "user": c["user"],
                    "note": c.get("note", ""), "created": c.get("created")})
    order = {s["id"]: i for i, s in enumerate(st.sources)}
    return sorted(out, key=lambda e: (order.get(e["source"], 0), e["start"]))


def matrix_of(st):
    m = {}
    for c in st.codings:
        m.setdefault(c["code"], {}).setdefault(c["source"], 0)
        m[c["code"]][c["source"]] += 1
    return m


class Site:
    """A built site's own program (app/siteserve.py), running in this process on a
    spare port. This is where recordings are played and coding is done."""

    def __init__(self, folder, machine):
        import siteserve
        self.httpd, self.desk = siteserve.serve(folder, free_port(), machine)
        self.port = self.httpd.server_port
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        # Let in as the site's program lets in the browser it opens: by an address with a ticket (6.4.0),
        # which sends the browser into the site's place, the first part of every path from then on.
        status, head, _b = Server.raw(self, "GET", siteserve.enter_url(self.port, self.desk).split("localhost:%d" % self.port)[1])
        assert status == 302 and head["Location"] == "/%s/index.html" % self.desk.place, "the site did not let its own browser in"
        # A check says "as a browser that was let in" by this header, which raw() turns into the place in
        # the path. (Until the cookie was taken out the same day, it was the cookie itself.)
        self.cookie = "let-in=as-a-browser-the-site-let-in-9f3c"

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def raw(self, method, path, body=None, headers=None, host=None):
        headers = dict(headers or {})
        if headers.get("Cookie") == self.cookie:         # as a browser that was let in: in the site's place
            del headers["Cookie"]
            path = "/" + self.desk.place + path
        return Server.raw(self, method, path, body, headers, host)

    def base(self):
        """Where a browser that was let in is: the address every page's own address starts with."""
        return "http://localhost:%d/%s/" % (self.port, self.desk.place)

    def get(self, what, ok=200):
        status, _h, body = self.raw("GET", "/_qualcite/" + what, headers={"Cookie": self.cookie})
        d = json.loads(body.decode("utf-8"))
        assert status == ok, "%s -> %d %s" % (what, status, d)
        return d

    def post(self, what, body=None, ok=200):
        status, _h, out = self.raw("POST", "/_qualcite/" + what, body or {},
                                   {"Cookie": self.cookie, "X-From-Site": "1"})
        d = json.loads(out.decode("utf-8"))
        assert status == ok, "%s -> %d %s" % (what, status, d)
        return d


class Server:
    """Qualcite running on a spare port against one machine file.

    Since 1.0.0 Qualcite is the workflow only: interviews are read and coded on the
    site, which has a program of its own. So that a test can still be written as one
    story, a request here for the codebook or a coding (`code`, `coding`, and what
    follows them) is sent to the project's site (in the locked store since 2.0.0), built
    and started on first use, over HTTP as its own pages send it; and a request to read an interview (`source/<id>`,
    a code's passages, the table of codes by interview) is answered from the project
    file by the same Study the site reads it with."""

    def __init__(self, machine):
        self.machine, self.sites = machine, {}
        self.port = free_port()
        self.proc = subprocess.Popen([sys.executable, "-B", APP, "--machine", machine, "serve", "--port",
                                      str(self.port)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        # Since 6.4.0 the page gives its key only to a browser Qualcite let in. A check is let in as a
        # researcher who starts Qualcite in a console is: by the address it prints, which works once.
        self.printed, self.enter = [], ""
        while not self.enter:
            line = self.proc.stdout.readline()
            if not line:
                break
            self.printed.append(line)
            m = re.search(r"Open it at\s+(http://localhost:%d(/enter\?t=[\w-]+))" % self.port, line)
            if m:
                self.enter = m.group(2)
        assert self.enter, "Qualcite did not print an address to open it at: %r" % self.printed
        status, head, body = self.raw("GET", self.enter)     # the ticket's address sends on to a landing (6.4.1),
        assert status == 302 and re.match(r"/in/[\w-]{20,}$", head.get("Location") or ""), "no landing: %r" % status
        self.landing = head["Location"]                       # which gives the page, with this run's key
        status, _h, body = self.raw("GET", self.landing)
        m = re.search(r'name="qualcite-key" content="([^"]+)"', body.decode("utf-8"))
        assert status == 200 and m, "the page did not carry a key"
        self.key = m.group(1)

    def stop(self):
        for site in self.sites.values():
            site.stop()
        self.proc.kill()
        self.proc.communicate()
        self.proc.stdout.close()

    def site(self, pid):
        """The project's site, built into its own folder and started, once."""
        if pid not in self.sites:
            d = self.post("/api/p/%s/site/build" % pid)
            self.sites[pid] = Site(d["folder"], self.machine)
        return self.sites[pid]

    def study(self, pid):
        return Study(model.Machine(self.machine).root_of(pid))

    def raw(self, method, path, body=None, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=120)
        h = dict(headers or {})
        if host:
            h["Host"] = host
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        out = (r.status, dict(r.getheaders()), r.read())
        c.close()
        return out

    def get(self, path, ok=200):
        m = re.match(r"/api/p/(\w+)/(?:source/([\w-]+)|code/([\w-]+)/extracts|(matrix))$", path)
        if m:                                        # reading an interview: the project file, as the site reads it
            st = self.study(m.group(1))
            if m.group(2):
                return view_of(st, m.group(2))
            return {"extracts": extracts_of(st, m.group(3))} if m.group(3) else matrix_of(st)
        status, _h, body = self.raw("GET", path, headers={"X-Qualcite-Key": self.key})
        d = json.loads(body.decode("utf-8"))
        assert status == ok, "%s -> %d %s" % (path, status, d)
        return d

    def post(self, path, body=None, ok=200):
        m = re.match(r"/api/p/(\w+)/((?:code|coding)(?:/\w+)?)$", path)
        if m:                                        # the codebook and coding: the site's own program
            site = self.site(m.group(1))
            if m.group(2) == "coding" and body and "start" in body:
                # Since 2.0.0 the site's pages count in the real wording. These stories
                # are written in the project's own (anonymised) positions, so a passage
                # is taken to where it sits on the page, as a reader selecting it would.
                import sitebuild
                st = self.study(m.group(1))
                maps = sitebuild.restored(st, model.Machine(self.machine).locked_for(st.p))[1]
                if body.get("source") in maps:
                    m2 = maps[body["source"]]
                    try:
                        a, b = int(body["start"]), int(body["end"])
                        if 0 <= a < b <= m2.a_len:           # anything else goes as it is, to be refused
                            a, b = m2.span_to_rest(a, b)
                            body = dict(body, start=a, end=b)
                    except (TypeError, ValueError):
                        pass
            out = site.post(m.group(2), body, ok)
            timer = site.desk._timer                 # the .qdpx file follows a moment later: wait for it
            if timer is not None:
                timer.join(30)
            return out
        status, _h, out = self.raw("POST", path, body or {}, {"X-Qualcite": "1", "X-Qualcite-Key": self.key})
        d = json.loads(out.decode("utf-8"))
        assert status == ok, "%s -> %d %s" % (path, status, d)
        return d


def lets_in(browser, server):
    """For the browser checks: every page this Playwright browser opens from now on holds the key
    the workflow gave for its ticket, where the page itself keeps it (the window's session storage
    for that port). Each new page of Playwright's is a browser of its own, and since 6.4.0 Qualcite
    shows nothing to a browser it did not let in. (A site needs nothing here: its place is in the
    address, Site.base().)"""
    made = browser.new_page

    def new_page(**kw):
        page = made(**kw)
        page.add_init_script("if (location.port === '%d') { try { sessionStorage.setItem('qualcite-key', '%s'); } "
                             "catch (e) {} }" % (server.port, server.key))
        return page
    browser.new_page = new_page


def everything_in(root):
    for d, _dirs, files in os.walk(root):
        for name in files:
            path = os.path.join(d, name)
            if name.lower().endswith(".qdpx"):
                with zipfile.ZipFile(path) as z:
                    yield path, "\n".join(z.read(n).decode("utf-8", "replace") for n in z.namelist())
            else:
                try:
                    with open(path, encoding="utf-8", errors="replace") as f:
                        text = f.read()
                except FileNotFoundError:
                    continue            # the .qdpx's working copy, gone between the listing and the reading (seen 2026-12-14)
                yield path, text


_MADE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"      # a uuid
                   r"|\b[0-9a-f]{12}\b"                                                    # a project or source id
                   r"|qualcite-[a-z-]+-[a-z0-9_]{8}\b")                                     # a temporary folder


def no_made_ids(text):
    """Text without the ids and temporary folder names Qualcite and Python make at random.
    One in several thousand of them holds "0491", the start of a phone number in the key,
    and was read as a leak (seen on Hannah, 2026-12-05: project id 4c88c40491cd)."""
    return _MADE.sub("", text)


def leaks_in(root, leaks):
    found = []
    for path, text in everything_in(root):
        text = no_made_ids(text)
        for leak in leaks:
            if re.search(r"(?<![A-Za-z])%s(?![a-z])" % re.escape(leak), text, re.I):
                found.append("%s in %s" % (leak, os.path.relpath(path, root)))
            # the date and time Qualcite stamps a file with are left out: at 49 minutes and 10 to 19
            # seconds past any hour they hold "0491", the start of a phone number in the key
            if leak.lower() in re.sub(r"\d{8}-\d{6}", "", os.path.basename(path)).lower():
                found.append("%s in a file name" % leak)
    return found


class Requests(unittest.TestCase):
    """Who may ask: this computer, this port, this run's key."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-app-req-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_reads_need_the_key(self):
        self.assertEqual(self.s.raw("GET", "/api/projects")[0], 403)
        self.assertEqual(self.s.raw("GET", "/api/projects", headers={"X-Qualcite-Key": "wrong"})[0], 403)
        self.assertEqual(len(self.s.get("/api/projects")["projects"]), 1)

    def test_writes_are_refused_without_the_key(self):
        body = {"name": "A code"}
        path = "/api/p/%s/code" % self.pid
        self.assertEqual(self.s.raw("POST", path, body, {"X-Qualcite": "1"})[0], 403)
        self.assertEqual(self.s.raw("POST", path, body, {"X-Qualcite": "1", "X-Qualcite-Key": "x" * 32})[0], 403)
        self.assertEqual(self.s.raw("POST", path, body, {"X-Qualcite-Key": self.s.key})[0], 403)     # no header
        self.assertEqual(self.s.raw("POST", path + "?k=" + self.s.key, body, {"X-Qualcite": "1"})[0], 403)
        self.assertEqual(self.s.get("/api/p/%s/summary" % self.pid)["codes"], [])

    def test_another_host_name_is_refused(self):
        for host in ("example.com", "localhost:1", "127.0.0.1"):
            self.assertEqual(self.s.raw("GET", "/api/ping", host=host)[0], 403, host)
            self.assertEqual(self.s.raw("POST", "/api/projects/remove", {"id": "x"},
                                        {"X-Qualcite": "1", "X-Qualcite-Key": self.s.key}, host=host)[0], 403)
        self.assertEqual(self.s.raw("GET", "/api/ping", host="localhost:%d" % self.s.port)[0], 200)

    def test_each_start_has_its_own_key(self):
        other = Server(self.p["machine"])
        try:
            self.assertNotEqual(other.key, self.s.key)
            self.assertEqual(other.raw("GET", "/api/projects", headers={"X-Qualcite-Key": self.s.key})[0], 403)
        finally:
            other.stop()

    def test_the_key_is_given_only_to_the_browser_qualcite_let_in(self):
        """6.4.0. Until then the front page gave the key to anything on this computer that asked
        for it, and the key opens step 3's list (the words of the raw transcripts) and lists any
        folder, the locked store's included."""
        s = self.s
        key = s.key.encode("ascii")
        for headers in ({}, {"Sec-Fetch-Site": "none"}, {"Cookie": "qualcite_%d=x; qualcite-key=x" % s.port},
                        {"X-Qualcite-Show": "1"}, {"X-Qualcite-Key": "x"}):
            for path in ("/", "/index.html", "/enter", "/enter?t=", "/enter?t=wrong", "/enter?k=" + s.key):
                status, head, body = s.raw("GET", path, headers=headers)
                self.assertIn(status, (200, 302), path)
                self.assertNotIn(key, body, path)
                self.assertNotIn("Set-Cookie", head)                     # and no cookie: every port would be sent it
                if status == 200:
                    self.assertIn(b'name="qualcite-key" content=""', body)
                    self.assertIn(b"Start Qualcite again", body)         # the page says how it is opened
        # the address Qualcite printed gave the page with the key once
        self.assertRegex(s.enter, r"^/enter\?t=[\w-]{20,}$")
        self.assertEqual(len(s.get("/api/projects")["projects"]), 1)

    def test_a_ticket_used_twice_shuts_out_whoever_used_it_first(self):
        """The ticket is in the address a browser is started with, which other programs of the
        same Windows account can read. One that uses it before the browser does is found out when
        the browser arrives: the key it was given opens nothing from then on."""
        other = Server(self.p["machine"])
        try:
            self.assertEqual(other.raw("GET", "/api/projects", headers={"X-Qualcite-Key": other.key})[0], 200)
            status, _h, body = other.raw("GET", other.enter)             # the same ticket, a second time
            self.assertEqual(status, 403)
            self.assertNotIn(other.key.encode("ascii"), body)
            self.assertIn(b"used the way in before this window did", body)
            self.assertEqual(other.raw("GET", "/api/projects", headers={"X-Qualcite-Key": other.key})[0], 403)
            self.assertEqual(other.raw("GET", "/enter?t=never-made")[0], 200)     # one never made is only not let in
        finally:
            other.stop()

    def test_a_window_that_loads_its_address_twice_is_still_let_in(self):
        """6.4.1. Microsoft Edge, started on an address, can load it again a tenth of a second
        later. In 6.4.0 that second load presented the ticket a second time, and Qualcite took its
        own window for another program: every start showed 'Something else on this computer used
        the way in'. The ticket's address now sends the browser on, once, to a landing; it is the
        landing Edge loads again, and for a few seconds the landing gives the page each time."""
        import entry
        other = Server(self.p["machine"])
        try:
            key = other.key.encode("ascii")
            status, head, body = other.raw("GET", other.landing)         # the second load
            self.assertEqual(status, 200)
            self.assertIn(key, body)
            self.assertNotIn("Set-Cookie", head)
            self.assertEqual(other.raw("GET", "/api/projects", headers={"X-Qualcite-Key": other.key})[0], 200)
            for wrong in ("/in/", "/in/wrong", "/in/" + other.key, other.landing + "x", other.landing + "/x"):
                status, _h, body = other.raw("GET", wrong)
                self.assertEqual(status, 200, wrong)
                self.assertIn(b'name="qualcite-key" content=""', body, wrong)
            # the ticket itself is still good once only, and its second use still shuts everything out:
            self.assertEqual(other.raw("GET", other.enter)[0], 403)
            status, _h, body = other.raw("GET", other.landing)           # the landing gives nothing from then on
            self.assertIn(b'name="qualcite-key" content=""', body)
        finally:
            other.stop()
        lands, real = entry.Landings(), time.time
        word = lands.open()
        self.assertTrue(lands.good(word))
        self.assertFalse(lands.good(word + "x") or lands.good("") or lands.good(None))
        try:                                                             # and only for a few seconds
            time.time = lambda: real() + entry.LANDS_FOR + 1
            self.assertFalse(lands.good(word))
        finally:
            time.time = real
        self.assertLessEqual(entry.LANDS_FOR, 30)

    def test_every_answer_carries_the_headers_that_keep_it_to_qualcites_own_page(self):
        s = self.s
        for path, headers in (("/", {}), ("/ui/app.js", {}), ("/api/ping", {}),
                              ("/api/projects", {"X-Qualcite-Key": s.key}), ("/enter", {}), ("/nothing", {})):
            head = s.raw("GET", path, headers=headers)[1]
            self.assertEqual(head.get("Cross-Origin-Resource-Policy"), "same-origin", path)
            self.assertEqual(head.get("X-Content-Type-Options"), "nosniff", path)
            self.assertEqual(head.get("Referrer-Policy"), "no-referrer", path)
            csp = head.get("Content-Security-Policy") or ""
            for part in ("default-src 'self'", "script-src 'self';", "connect-src 'self'", "object-src 'none'",
                         "base-uri 'none'", "frame-ancestors 'none'"):
                self.assertIn(part, csp, path)

    def test_a_second_start_is_shown_by_the_one_running_and_is_told_no_ticket(self):
        import entry
        opened = []
        for headers in ({}, {"X-Qualcite-Show": "1"}, {"X-Qualcite-Show": "wrong"}):      # not this run's word
            status, _h, body = self.s.raw("GET", "/api/ping", headers=headers)
            d = json.loads(body.decode("utf-8"))
            self.assertEqual(sorted(d), ["app", "pid", "shown", "version", "window"])
            self.assertFalse(d["shown"], headers)
            opened.append(d["pid"])
        self.assertEqual(opened, [0, 0, 0])
        # the word is kept in a file of this computer, which Qualcite's own start reads
        self.assertRegex(entry.read_word("qualcite", self.s.port), r"^[\w-]{20,}$")

    def test_the_interface_files_are_served(self):
        for name in ("app.js", "app.css", "wording.txt", "help.txt", "icon.svg"):
            self.assertEqual(self.s.raw("GET", "/ui/" + name)[0], 200, name)
        page = self.s.raw("GET", "/")[2]
        self.assertNotIn(b"__KEY__", page)
        self.assertNotIn(b"__VERSION__", page)
        self.assertRegex(page.decode("utf-8"), r"<footer id=\"credit\"><a href=\"https://creativecommons\.org/licenses/by-nc-sa/4\.0/deed\.en\" rel=\"license noopener\" target=\"_blank\">&copy; Adam J\. Taylor, Version \d+\.\d+\.\d+</a></footer>")


class Projects(unittest.TestCase):
    """Creating and opening projects through the app."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-app-proj-")
        self.od = os.path.join(self.tmp, "OneDrive")
        os.makedirs(self.od)
        self.machine = os.path.join(self.tmp, "config", "projects.json")
        self.s = Server(self.machine)

    def tearDown(self):
        self.s.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def new(self, folder="research/Study", name="Study", groups=None, ok=200):
        return self.s.post("/api/projects/new", {"folder": os.path.join(self.tmp, folder), "name": name,
                                                 "groups": groups or [], "onedrive": self.od}, ok)

    def test_create_makes_both_places_and_lists_the_project(self):
        pid = self.new(groups=[{"code": "PRIN", "label": "Principals", "set": "Principals"}])["id"]
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "research", "Study", model.PROJECT_FILE)))
        self.assertTrue(os.path.isdir(os.path.join(self.od, "Qualcite-locked", "Study", "raw")))
        listed = self.s.get("/api/projects")
        self.assertEqual([(p["id"], p["name"], p["locked_known"]) for p in listed["projects"]], [(pid, "Study", True)])
        s = self.s.get("/api/p/%s/summary" % pid)
        self.assertEqual([g["code"] for g in s["groups"]], ["PRIN"])
        self.assertTrue(s["locked_known"])

    def test_the_models_refusals_reach_the_page_as_worded(self):
        r = self.s.post("/api/projects/new", {"folder": self.od, "name": "Study", "onedrive": self.od}, ok=400)
        self.assertIn("cannot be the OneDrive folder itself", r["error"])
        r = self.new("Qualcite-x", name="  ", ok=400)
        self.assertIn("needs a name", r["error"])
        r = self.s.post("/api/projects/new", {"folder": os.path.join(self.tmp, "r"), "name": "Study",
                                              "onedrive": os.path.join(self.tmp, "nowhere")}, ok=400)
        self.assertIn("OneDrive", r["error"])

    def test_a_0_6_2_project_is_refused_and_left_untouched(self):
        old = os.path.join(self.tmp, "old")
        os.makedirs(os.path.join(old, "identifiable"))
        with open(os.path.join(old, "project.json"), "w") as f:
            f.write('{"format": "qualcite-project", "name": "old", "sources": []}')
        before = {n: os.path.getmtime(os.path.join(old, n)) for n in os.listdir(old)}
        r = self.s.post("/api/projects/open", {"folder": old}, ok=400)
        self.assertIn("0.6.2", r["error"])
        self.assertIn("Nothing in it has been changed", r["error"])
        self.assertEqual({n: os.path.getmtime(os.path.join(old, n)) for n in os.listdir(old)}, before)
        self.assertEqual(self.s.get("/api/projects")["projects"], [])
        r = self.s.post("/api/projects/new", {"folder": old, "name": "Study", "onedrive": self.od}, ok=400)
        self.assertIn("0.6.2", r["error"])

    def test_a_folder_with_no_project_is_refused(self):
        r = self.s.post("/api/projects/open", {"folder": self.tmp}, ok=400)
        self.assertIn("no Qualcite project", r["error"])

    def test_a_project_opened_where_its_store_is_not_known(self):
        pid = self.new()["id"]
        root = os.path.join(self.tmp, "research", "Study")
        locked = os.path.join(self.od, "Qualcite-locked", "Study")
        self.s.stop()
        elsewhere = os.path.join(self.tmp, "second-computer", "projects.json")
        self.s = Server(elsewhere)
        # that computer's own OneDrive folder (on Windows the real one would otherwise be found)
        self.assertEqual(self.s.post("/api/onedrive", {"folder": self.od})["onedrive"], os.path.abspath(self.od))
        self.assertEqual(self.s.post("/api/projects/open", {"folder": root})["id"], pid)
        s = self.s.get("/api/p/%s/summary" % pid)
        self.assertFalse(s["locked_known"])
        self.assertIn("Confirm the locked store", s["locked_why"])
        st = self.s.get("/api/p/%s/prep/status" % pid)
        self.assertFalse(st["locked_known"])
        self.assertIn("Coding by an outside AI and the .qdpx file", st["why"])
        r = self.s.post("/api/p/%s/prep/scan" % pid, ok=400)            # Prepare says plainly why not
        self.assertIn("locked store", r["error"])
        # Since 2.0.0 the site holds real names and lives in the locked store, so without
        # the store there is no site here, and no coding by hand: step 5 says so.
        site = self.s.get("/api/p/%s/site/status" % pid)
        self.assertEqual((site["store"], site["folder"]), (False, ""))
        self.assertIn("locked store", self.s.post("/api/p/%s/site/build" % pid, ok=400)["error"])
        r = self.s.post("/api/p/%s/locked/confirm" % pid, {"folder": os.path.join(self.od, "Qualcite-locked", "Other")}, ok=400)
        self.assertIn("not found", r["error"])
        self.s.post("/api/p/%s/locked/confirm" % pid, {"folder": locked})
        self.assertTrue(self.s.get("/api/p/%s/summary" % pid)["locked_known"])

    def test_coding_is_done_one_way_and_older_settings_are_read_by_nothing(self):
        pid = self.new()["id"]
        P = "/api/p/%s/" % pid
        self.assertEqual(self.s.get(P + "prep/status")["route"], {"code": "claude"})
        # coding is the one job of an outside AI: tidying left the page at 2.9.16 and the outside second look
        # with it; their settings went in 4.2.2 and 4.2.3
        st = self.s.post(P + "prep/set", {"route": {"tidy": "none", "code": "paste", "review": "anything"}})
        self.assertEqual(st["route"], {"code": "paste"})
        self.assertNotIn("skip", st)
        self.assertEqual(self.s.post(P + "prep/set", {"route": {"code": "none"}})["route"], {"code": "none"})
        # a project last used in 0.18.0 has only its Skip boxes: they are for two jobs that are gone
        root = os.path.join(self.tmp, "research", "Study")
        with open(os.path.join(root, model.PROJECT_FILE), encoding="utf-8") as f:
            d = json.load(f)
        d["settings"].pop("route")
        d["settings"]["skip"] = [4, 5]
        model.write_json(os.path.join(root, model.PROJECT_FILE), d)
        self.assertEqual(self.s.get(P + "prep/status")["route"], {"code": "claude"})

    def test_the_site_is_written_in_the_locked_store(self):
        pid = self.new()["id"]
        P = "/api/p/%s/" % pid
        root = os.path.join(self.tmp, "research", "Study")
        locked = os.path.join(self.od, "Qualcite-locked", "Study")
        d = self.s.get(P + "site/status")
        self.assertEqual((d["folder"], d["exists"], d["store"], d["earlier"]), (os.path.join(locked, "web"), False, True, []))
        self.assertFalse(os.path.exists(os.path.join(root, "site")))            # a new project has no site folder in it
        self.assertEqual(self.s.post(P + "site/build")["folder"], os.path.join(locked, "web"))
        self.assertTrue(os.path.isfile(os.path.join(locked, "web", "index.html")))
        self.assertTrue(os.path.isfile(os.path.join(locked, "web", "Open-site.cmd")))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "research", "web")))
        self.assertFalse(os.path.exists(os.path.join(locked, "web" + sitebuild.BUILDING)))
        # a site Qualcite 1 wrote beside the project folder is reported and left alone
        old = os.path.join(self.tmp, "research", "web")
        os.makedirs(old)
        model.write_json(os.path.join(old, model.SITE_MARKER), {"project": pid})
        with open(os.path.join(old, "index.html"), "w") as f:
            f.write("old")
        self.assertEqual(self.s.get(P + "site/status")["earlier"], [old])
        self.s.post(P + "site/build")
        with open(os.path.join(old, "index.html")) as f:
            self.assertEqual(f.read(), "old")
        # each project's site is in its own store
        pid2 = self.s.post("/api/projects/new", {"name": "Second", "folder": os.path.join(self.tmp, "research", "Second"),
                                                 "onedrive": self.od})["id"]
        self.assertEqual(self.s.get("/api/p/%s/site/status" % pid2)["folder"],
                         os.path.join(self.od, "Qualcite-locked", "Second", "web"))

    def test_groups_can_be_edited_but_not_removed_while_in_use(self):
        pid = self.new(groups=[{"code": "A", "label": "As"}])["id"]
        r = self.s.post("/api/p/%s/groups" % pid, {"groups": [{"code": "A", "label": "As"}, {"code": "B", "label": "Bs"}]})
        self.assertEqual([g["code"] for g in r["groups"]], ["A", "B"])
        project = model.Project(os.path.join(self.tmp, "research", "Study"))
        project.sync_sources({"A_Helena_anon.vtt": {"group": "A", "pseudonym": "Helena", "cues": 3}})
        r = self.s.post("/api/p/%s/groups" % pid, {"groups": [{"code": "B", "label": "Bs"}]}, ok=400)
        self.assertIn("cannot be removed", r["error"])
        r = self.s.post("/api/p/%s/groups" % pid, {"groups": [{"code": "two words"}]}, ok=400)
        self.assertIn("group code", r["error"])

    def test_remove_from_the_list_deletes_nothing(self):
        pid = self.new()["id"]
        self.s.post("/api/projects/remove", {"id": pid})
        self.assertEqual(self.s.get("/api/projects")["projects"], [])
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "research", "Study", model.PROJECT_FILE)))


class MachineFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-app-machine-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_0_6_2_list_is_archived_unread_not_overwritten(self):
        path = os.path.join(self.tmp, "config", "projects.json")
        os.makedirs(os.path.dirname(path))
        old = '["X:\\\\Research\\\\Somewhere\\\\Qualcite"]'
        with open(path, "w") as f:
            f.write(old)
        m = model.Machine(path)
        self.assertEqual(m.listing(), [])
        self.assertEqual(open(path).read(), old)             # reading changes nothing
        od = os.path.join(self.tmp, "OneDrive")
        os.makedirs(od)
        model.create_project(os.path.join(self.tmp, "r", "S"), "S", None, m, od)
        kept = os.listdir(os.path.join(self.tmp, "config", "archive"))
        self.assertEqual(len(kept), 1)
        self.assertRegex(kept[0], r"^\d{4}-\d\d-\d\d_projects-0\.6\.2\.json$")
        self.assertEqual(open(os.path.join(self.tmp, "config", "archive", kept[0])).read(), old)
        self.assertEqual(len(model.Machine(path).listing()), 1)

    def test_how_the_workflow_page_shows_where_things_stand_is_a_setting_of_this_computer(self):
        """3.6.3: a choice of words and bars or the factory picture; kept beside the projects,
        never in a project; anything else refused. 6.1.1: side by side where nothing is chosen."""
        path = os.path.join(self.tmp, "config", "projects.json")
        m = model.Machine(path)
        self.assertEqual(m.display(), "both")
        m.set_display("words")
        self.assertEqual(model.Machine(path).display(), "words")
        m.set_display("factory")
        self.assertEqual(model.Machine(path).display(), "factory")
        m.set_display("both")                     # 3.6.8: side by side
        self.assertEqual(model.Machine(path).display(), "both")
        m.set_display("factory")
        with self.assertRaises(model.ModelError):
            m.set_display("oven")
        self.assertEqual(model.Machine(path).display(), "factory")
        m.d["workflow_display"] = "something else"
        self.assertEqual(m.display(), "both")
        server = Server(path)
        try:
            self.assertEqual(server.get("/api/display"), {"workflow": "factory"})
            self.assertEqual(server.post("/api/display", {"workflow": "words"}), {"workflow": "words"})
            self.assertEqual(server.get("/api/display"), {"workflow": "words"})
            server.post("/api/display", {"workflow": "oven"}, ok=400)
        finally:
            server.stop()

    def test_no_code_or_document_still_uses_the_old_name(self):
        hits = []
        for folder in ("app", "tests", "tools"):
            for d, _dirs, files in os.walk(os.path.join(ROOT, folder)):
                for name in files:
                    if name.endswith((".py", ".js", ".html", ".cmd")):
                        with open(os.path.join(d, name), encoding="utf-8") as f:
                            text = f.read()
                        if "machine" + ".json" in text:
                            hits.append(name)
        self.assertEqual(hits, [])


class PrepareAndCode(unittest.TestCase):
    """From raw Zoom files to coded anonymised sources with playback, through the app."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-app-study-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "raw", quiet=True)
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id
        cls.P = "/api/p/%s/" % cls.pid
        s = cls.s
        cls.steps = {}
        cls.steps["scan"] = s.post(cls.P + "prep/scan")
        syn.fill_review(cls.p["review"])                    # the researcher's decisions, as made in Excel
        cls.steps["build"] = s.post(cls.P + "prep/build")
        for sheet, term, sub in syn.REPLACE:
            s.post(cls.P + "prep/add", {"sheet": sheet, "term": term, "substitution": sub})
        for term in syn.KEEP:
            s.post(cls.P + "prep/add", {"sheet": "Retained verbatim", "term": term, "substitution": term})
        cls.steps["apply"] = s.post(cls.P + "prep/apply")
        cls.before_finish = s.get(cls.P + "summary")
        cls.steps["finish"] = s.post(cls.P + "prep/finish", {"mode": "auto"})

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def sid(self, name):
        return next(x["id"] for x in self.s.get(self.P + "summary")["sources"] if x["name"] == name)

    def passage(self, sid, words):
        v = self.s.get(self.P + "source/" + sid)
        for b in v["blocks"]:
            i = b["text"].find(words)
            if i >= 0:
                return b["o"] + i, b["o"] + i + len(words)
        self.fail("%r is not in the text" % words)

    def coded_text(self, sid, code):
        v = self.s.get(self.P + "source/" + sid)
        text = "".join(" " * (b["o"] - 0) for b in [])        # (blocks carry their own offsets)
        out = []
        for c in v["codings"]:
            if c["code"] != code:
                continue
            for b in v["blocks"]:
                if b["o"] <= c["start"] < b["o"] + len(b["text"]):
                    out.append(b["text"][c["start"] - b["o"]:c["end"] - b["o"]])
        return out + ([text] if text else [])

    def test_1_every_step_reports_counts(self):
        self.assertTrue(all(r["ok"] for r in self.steps.values()), self.steps)
        self.assertEqual(self.steps["scan"]["counts"]["transcripts"], 4)
        self.assertEqual(self.steps["apply"]["counts"]["transcripts written"], 4)
        self.assertEqual(self.steps["apply"]["sources"]["added"], 4)
        self.assertEqual(self.steps["apply"]["no_group"], 0)
        self.assertEqual(self.steps["apply"]["recordings"], {"sources": 4, "with a recording": 4, "recordings": 4})
        self.assertEqual(self.steps["finish"]["counts"]["new"], 4)
        self.assertTrue(all(not x["text"] for x in self.before_finish["sources"]))      # not readable until built in

    def test_1_status_shows_the_store_and_counts(self):
        st = self.s.get(self.P + "prep/status")
        self.assertTrue(st["locked_known"])
        self.assertEqual((st["raw"], st["audio"], st["recordings"], st["with_recording"]), (4, 4, 0, 4))    # the invented recordings are audio only
        self.assertTrue(st["table"] and st["review"])
        self.assertEqual(sorted(f["name"] for f in st["files"]),
                         ["COORD_Helena", "COORD_Sylvia", "VOL_Agnes", "VOL_Julian"])
        self.assertTrue(all(f["in_project"] and f["wording"] == "zoom" and not f["stale"] for f in st["files"]))

    def test_1_sources_are_anonymised_and_nothing_else_is_offered(self):
        s = self.s.get(self.P + "summary")
        self.assertEqual(sorted(x["name"] for x in s["sources"]),
                         ["COORD_Helena", "COORD_Sylvia", "VOL_Agnes", "VOL_Julian"])
        v = self.s.get(self.P + "source/" + self.sid("COORD_Sylvia"))
        said = " ".join(b["speaker"] + " " + b["text"] for b in v["blocks"])
        self.assertIn("Thanks for having me, [Researcher 1].", said)
        self.assertNotIn("track", v)
        self.assertNotIn("tracks", v)
        for answer in (s, v, self.s.get(self.P + "prep/status"), self.s.get("/api/projects")):
            text = no_made_ids(json.dumps(answer))
            for leak in [x for x in syn.LEAKS if x != "Qualcite-locked"]:
                self.assertNotIn(leak, text)
        # Qualcite itself shows no interview: reading is done on the site
        for gone in ("source/" + v["id"], "search?q=roster", "matrix", "context?source=" + v["id"]):
            self.assertEqual(self.s.raw("GET", self.P + gone, headers={"X-Qualcite-Key": self.s.key})[0], 404, gone)
        self.assertEqual(self.s.raw("POST", self.P + "coding", {"source": v["id"], "start": 1, "end": 9, "codes": []},
                                    {"X-Qualcite": "1", "X-Qualcite-Key": self.s.key})[0], 404)

    def test_2_code_a_passage_and_remove_it(self):
        sid = self.sid("VOL_Julian")
        code = self.s.post(self.P + "code", {"name": "Not consulted", "description": "decisions made without them"})["id"]
        a, b = self.passage(sid, "The roster comes out and nobody asked us.")
        self.assertEqual(self.s.post(self.P + "coding", {"source": sid, "start": a, "end": b, "codes": [code],
                                                         "note": "first"})["added"], 1)
        self.assertEqual(self.s.post(self.P + "coding", {"source": sid, "start": a, "end": b, "codes": [code]})["added"], 0)
        self.assertEqual(self.coded_text(sid, code), ["The roster comes out and nobody asked us."])
        ex = self.s.get(self.P + "code/%s/extracts" % code)["extracts"]
        self.assertEqual([(e["source_name"], e["speaker"], e["note"]) for e in ex], [("VOL_Julian", "Julian", "first")])
        self.assertEqual(self.s.get(self.P + "matrix"), {code: {sid: 1}})
        self.s.post(self.P + "coding/delete", {"ids": [ex[0]["id"]]})
        self.assertEqual(self.s.get(self.P + "code/%s/extracts" % code)["extracts"], [])
        r = self.s.post(self.P + "coding", {"source": sid, "start": 5, "end": 10 ** 9, "codes": [code]}, ok=400)
        self.assertIn("not inside the text", r["error"])

    def test_4_ai_export_and_import(self):
        r = self.s.post(self.P + "ai/export")
        self.assertEqual((r["sources"], r["not_built_yet"]), (4, 0))
        out = os.path.join(self.p["root"], "ai_export")
        self.assertEqual(leaks_in(out, syn.LEAKS), [])
        self.assertEqual(len(os.listdir(os.path.join(out, "turns"))), 4)
        spec = {"codebook": [{"code": "Council > Uncertainty", "description": "not knowing the criteria"}],
                "codings": [{"source": "COORD_Helena", "t": "00:01:07", "whole": True, "codes": ["Council > Uncertainty"]},
                            {"source": "COORD_Helena", "n": 5, "from": "Well, nobody", "to": "what they want",
                             "codes": ["Council > Uncertainty"]},
                            {"source": "COORD_Helena", "n": 1, "whole": True, "codes": ["Council > Uncertainty"]},
                            {"source": "Nobody", "n": 1, "whole": True, "codes": ["Council > Uncertainty"]}]}
        v = self.s.get(self.P + "source/" + self.sid("COORD_Helena"))
        spec["codings"][0]["t"] = next(b["ts"] for b in v["blocks"] if "Mostly rosters" in b["text"])
        spec["codings"][1]["n"] = next(b["n"] for b in v["blocks"] if "Well, nobody" in b["text"])
        with open(os.path.join(out, "codings.json"), "w", encoding="utf-8") as f:
            json.dump(spec, f)
        r = self.s.post(self.P + "ai/import", {})
        self.assertEqual((r["added"], len(r["failures"]), r["user"]), (2, 2, "Claude (auto)"))
        self.assertIn("researcher's", " ".join(r["failures"]))
        s = self.s.get(self.P + "summary")
        self.assertIn("Claude (auto)", s["users"])
        self.assertIn("Uncertainty", [c["name"] for c in s["codes"]])

    def test_5_recordings_are_played_by_id_by_the_site_from_the_locked_store(self):
        sid = self.sid("COORD_Helena")
        site = self.s.site(self.pid)
        state = site.get("state")
        self.assertEqual(state["sources"][sid]["state"], "ok")
        self.assertIn(state["sources"][sid]["kind"], ("audio", "video"))
        self.assertEqual(sorted(state["sources"][sid]), ["kind", "slug", "state", "why"])     # no path and no file name; slug (3.2.0) is the name of the interview's page
        url = "/" + state["media"] + sid
        self.assertEqual(site.raw("GET", url)[0], 403)                        # not without the site's pass
        self.assertEqual(self.s.raw("GET", "/media/%s/%s?k=%s" % (self.pid, sid, self.s.key))[0], 404)   # not from Qualcite
        jar = {"Cookie": site.cookie}
        status, head, body = site.raw("GET", url, headers=dict(jar, Range="bytes=100-299"))
        self.assertEqual((status, len(body)), (206, 200))
        rec = next(i["recording"] for i in json.load(open(self.p["key"]))["interviews"] if i["pseudonym"] == "Helena")
        full = os.path.join(self.p["recordings"], rec)
        self.assertEqual(head["Content-Range"], "bytes 100-299/%d" % os.path.getsize(full))
        with open(full, "rb") as f:
            f.seek(100)
            self.assertEqual(body, f.read(200))
        status, head, body = site.raw("GET", url, headers=dict(jar, Range="bytes=-50"))
        self.assertEqual((status, len(body)), (206, 50))
        self.assertEqual(site.raw("GET", url, headers=dict(jar, Range="bytes=999999999-"))[0], 416)
        self.assertEqual(site.raw("GET", "/_qualcite/media/nosuchsource", headers=jar)[0], 404)

    def test_5_the_media_record_is_kept_in_the_locked_store_only(self):
        self.assertTrue(os.path.isfile(os.path.join(self.p["audit"], "media.json")))
        for path, text in everything_in(self.p["root"]):
            self.assertNotIn("_Recording", text, path)
            self.assertNotIn(".m4a", text, path)
            self.assertNotIn(".wav", text, path)

    def test_7_anonymising_again_carries_the_coding_to_the_new_wording(self):
        sid = self.sid("VOL_Julian")
        code = self.s.post(self.P + "code", {"name": "Before volunteering"})["id"]
        a, b = self.passage(sid, "I came after I retired from the, um, the post office in [suburb A].")
        self.s.post(self.P + "coding", {"source": sid, "start": a, "end": b, "codes": [code]})
        other = self.s.post(self.P + "code", {"name": "Hired help"})["id"]
        a, b = self.passage(sid, "Except nobody's hiring us.")
        self.s.post(self.P + "coding", {"source": sid, "start": a, "end": b, "codes": [other]})
        # a detail the researcher decides, on a second look, could identify him
        self.assertTrue(self.s.post(self.P + "prep/add", {"sheet": "Roles and descriptions", "term": "post office",
                                                          "substitution": "[former workplace]"})["ok"])
        self.assertTrue(self.s.post(self.P + "prep/apply")["ok"])
        stale = {f["name"]: f["stale"] for f in self.s.get(self.P + "prep/status")["files"]}
        self.assertTrue(stale["VOL_Julian"])
        self.assertFalse(stale["COORD_Helena"])
        r = self.s.post(self.P + "prep/finish", {"mode": "auto"})
        self.assertEqual((r["counts"]["replaced"], r["counts"]["codings lost"]), (1, 0))
        self.assertEqual(self.coded_text(sid, code),
                         ["I came after I retired from the, um, the [former workplace] in [suburb A]."])
        self.assertEqual(self.coded_text(sid, other), ["Except nobody's hiring us."])
        self.assertEqual(self.sid("VOL_Julian"), sid)                         # the same source, not a new one
        kept = os.listdir(os.path.join(self.p["root"], "backups", "texts"))
        self.assertTrue(any(k.startswith(sid) for k in kept))                 # the old text is kept

    def test_7a_the_qdpx_file_follows_a_re_anonymisation(self):
        path = os.path.join(self.p["root"], "qdpx", "Shared-Ground.qdpx")

        def settled():
            for _ in range(150):
                d = self.s.get(self.P + "qdpx/status")
                if not d["pending"]:
                    return d
                time.sleep(0.2)
            self.fail("the .qdpx file was still being written")

        def texts():
            with zipfile.ZipFile(path) as z:
                return "\n".join(z.read(n).decode("utf-8") for n in z.namelist() if n.startswith("Sources/"))
        before = settled()
        self.assertTrue(before["exists"])
        self.assertIn("The roster comes out", texts())
        self.assertTrue(self.s.post(self.P + "prep/add", {"sheet": "Roles and descriptions", "term": "roster",
                                                          "substitution": "[schedule]"})["ok"])
        self.assertTrue(self.s.post(self.P + "prep/apply")["ok"])
        self.s.post(self.P + "prep/finish", {"mode": "auto"})
        after = settled()
        self.assertIn("The [schedule] comes out", texts())
        self.assertNotIn("The roster comes out", texts())
        self.assertEqual(after["counts"]["codings"], sum(x["codings"] for x in self.s.get(self.P + "summary")["sources"]))
        self.assertIn(after["validated"], ("valid", "not validated"))
        self.assertEqual(after["n_problems"], 1 if after["validated"] == "not validated" else 0)
        # the passages in the file are the passages on the new wording
        ns = "{urn:QDA-XML:project:1.0}"
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read("project.qde"))
            src = next(x for x in root.iter(ns + "TextSource") if x.get("name") == "VOL_Julian")
            text = z.read("Sources/%s.txt" % src.get("guid")).decode("utf-8")
        said = [text[int(x.get("startPosition")):int(x.get("endPosition"))] for x in src.findall(ns + "PlainTextSelection")]
        self.assertIn("I came after I retired from the, um, the [former workplace] in [suburb A].", said)
        self.assertIn("Except nobody's hiring us.", said)
        self.assertEqual(os.listdir(os.path.dirname(path)), ["Shared-Ground.qdpx"])

    def test_9_export_and_the_project_root_hold_nothing_identifiable(self):
        status, head, body = self.s.raw("GET", self.P + "export.qdpx?k=" + self.s.key)
        self.assertEqual(status, 200)
        self.assertIn(".qdpx", head.get("Content-Disposition", ""))
        path = os.path.join(self.tmp, "out.qdpx")
        with open(path, "wb") as f:
            f.write(body)
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            qde = z.read("project.qde").decode("utf-8")
        self.assertEqual(len([n for n in names if n.startswith("Sources/")]), 4)
        self.assertIn("PlainTextSelection", qde)
        self.assertEqual(leaks_in(self.p["root"], [x for x in syn.LEAKS if x != "Qualcite-locked"]), [])
        self.assertEqual(model.find_identifiable(self.p["root"]), {})
        for path, text in everything_in(self.p["root"]):
            self.assertNotIn("Qualcite-locked", text, path)
            self.assertNotIn(os.path.basename(self.tmp), text, path)

    def test_9_a_raw_file_in_the_project_folder_stops_the_step(self):
        stray = os.path.join(self.p["root"], "GMT20260101-000000_Recording.transcript.vtt")
        with open(stray, "w") as f:
            f.write("WEBVTT\n")
        try:
            r = self.s.post(self.P + "prep/apply", ok=400)
            self.assertIn("belong in the locked store", r["error"])
            self.assertIn("1 raw transcripts", r["error"])
        finally:
            os.remove(stray)


class InboxFromThePage(unittest.TestCase):
    """3.1.0: Zoom files are copied into the inbox of the locked store from the page."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-app-inbox-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "raw", quiet=True)
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id
        cls.P = "/api/p/%s/" % cls.pid
        cls.L = model.Machine(cls.p["machine"]).locked_for(model.Project(cls.p["root"]))
        cls.inbox = os.path.join(cls.L, "inbox")

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def send(self, name, data, headers=None, length=None):
        c = http.client.HTTPConnection("127.0.0.1", self.s.port, timeout=60)
        h = {"X-Qualcite": "1", "X-Qualcite-Key": self.s.key, "X-Qualcite-Name": quote(name),
             "Content-Type": "application/octet-stream", "Content-Length": str(len(data) if length is None else length)}
        h.update(headers or {})
        c.request("POST", self.P + "inbox/upload", body=data, headers=h)
        try:
            r = c.getresponse()
            return r.status, json.loads(r.read().decode("utf-8"))
        finally:
            c.close()

    def test_1_a_file_arrives_whole_and_is_then_sorted(self):
        data = b"WEBVTT\n\n1\n00:00:01.000 --> 00:00:02.000\nInvented Person: hello\n" * 40000      # more than one block
        before = self.s.get(self.P + "prep/status")
        self.assertEqual(self.s.post(self.P + "inbox/offer", {"names": ["New one.vtt"]})["files"], [{"ok": True, "why": ""}])
        status, d = self.send("New one.vtt", data)
        self.assertEqual((status, d), (200, {"ok": True, "bytes": len(data)}))
        with open(os.path.join(self.inbox, "New one.vtt"), "rb") as f:
            self.assertEqual(f.read(), data)
        self.assertEqual(os.listdir(self.inbox), ["New one.vtt"])                      # no working folder left behind
        after = self.s.get(self.P + "prep/status")
        self.assertEqual((after["inbox"], after["raw"]), (before["inbox"] + 1, before["raw"]))
        r = self.s.post(self.P + "prep/sort")
        self.assertEqual(r["counts"]["transcripts to raw"], 1)
        self.assertTrue(os.path.isfile(os.path.join(self.L, "raw", "New one.vtt")))
        for folder, _dirs, files in os.walk(self.p["root"]):                           # nothing of it in the project folder
            for f in files:
                self.assertNotIn("New one", f)
                with open(os.path.join(folder, f), "rb") as fh:
                    self.assertNotIn(b"New one", fh.read(), f)

    def test_2_what_is_refused_and_why(self):
        data = b"x" * 10
        offer = self.s.post(self.P + "inbox/offer", {"names": ["notes.docx", "a.mp4", "A.MP4", "New one.vtt"]})["files"]
        self.assertEqual([f["ok"] for f in offer], [False, True, False, False])
        self.assertIn("Not a Zoom", offer[0]["why"])
        self.assertIn("Two of the files", offer[2]["why"])
        self.assertIn("already in the store", offer[3]["why"])                         # sorted into raw by the test before
        for name in ("notes.docx", "../up.vtt", "..\\up.vtt", "sub/in.vtt", "C:evil.vtt", ".hidden.vtt", "con.vtt",
                     "desktop.ini", "", "New one.vtt"):
            status, d = self.send(name, data)
            self.assertEqual(status, 400, name)
            self.assertTrue(d["error"], name)
        self.assertEqual(self.send("empty.vtt", b"")[0], 400)
        self.assertEqual(os.listdir(self.inbox), [])
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.L), "up.vtt")))
        self.assertFalse(os.path.exists(os.path.join(self.L, "up.vtt")))

    def test_3_it_is_never_replaced_and_needs_the_key(self):
        self.assertEqual(self.send("clip.mp4", b"first")[0], 200)
        status, d = self.send("clip.mp4", b"second")
        self.assertEqual(status, 400)
        self.assertIn("already in the inbox", d["error"])
        with open(os.path.join(self.inbox, "clip.mp4"), "rb") as f:
            self.assertEqual(f.read(), b"first")
        self.assertEqual(self.send("other.mp4", b"x", {"X-Qualcite-Key": "x" * 32})[0], 403)
        c = http.client.HTTPConnection("127.0.0.1", self.s.port, timeout=60)
        c.request("POST", self.P + "inbox/upload", body=b"x", headers={"X-Qualcite-Key": self.s.key,
                                                                       "X-Qualcite-Name": "other.mp4"})
        self.assertEqual(c.getresponse().status, 403)                                  # no X-Qualcite header
        c.close()
        self.assertEqual(sorted(os.listdir(self.inbox)), ["clip.mp4"])
        os.remove(os.path.join(self.inbox, "clip.mp4"))

    def test_4_a_copy_cut_short_leaves_nothing(self):
        s = socket.create_connection(("127.0.0.1", self.s.port), timeout=30)
        s.sendall(("POST %sinbox/upload HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nX-Qualcite: 1\r\nX-Qualcite-Key: %s\r\n"
                   "X-Qualcite-Name: cut.mp4\r\nContent-Length: 5000000\r\n\r\n"
                   % (self.P, self.s.port, self.s.key)).encode("ascii") + b"y" * 1000)
        s.shutdown(socket.SHUT_WR)
        try:
            s.recv(4096)
        except OSError:
            pass
        s.close()
        for _ in range(50):
            if not os.listdir(self.inbox):
                break
            time.sleep(0.1)
        self.assertEqual(os.listdir(self.inbox), [])


class NoStore(unittest.TestCase):
    """A prepared project on a computer that does not know its locked store."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-app-nostore-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        subprocess.run([sys.executable, "-B", APP, "--machine", cls.p["machine"], "sources", cls.p["root"]],
                       check=True, capture_output=True)
        cls.s = Server(os.path.join(cls.tmp, "elsewhere", "projects.json"))
        cls.pid = cls.s.post("/api/projects/open", {"folder": cls.p["root"]})["id"]
        cls.P = "/api/p/%s/" % cls.pid

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_ai_export_works_and_there_is_no_site_here(self):
        """Steps 4 and 6 work on the anonymised material. The site holds real names and
        lives in the locked store, so it is neither built nor opened where the store is
        not known; with it goes reading and coding by hand on this computer."""
        s = self.s.get(self.P + "summary")
        sid = s["sources"][0]["id"]
        self.assertTrue(self.s.get(self.P + "source/" + sid)["blocks"])
        self.assertEqual(self.s.post(self.P + "ai/export")["sources"], 4)
        d = self.s.get(self.P + "site/status")
        self.assertEqual((d["store"], d["exists"], d["folder"]), (False, False, ""))
        self.assertIn("locked store", self.s.post(self.P + "site/build", ok=400)["error"])
        self.assertIn("not been built", self.s.post(self.P + "site/open", ok=400)["error"])
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.p["root"]), "web")))

    def test_opening_what_is_in_the_locked_store_is_refused(self):
        r = self.s.post(self.P + "prep/open", {"what": "table"}, ok=400)
        self.assertIn("locked store", r["error"])


class Inbox(unittest.TestCase):
    """New Zoom downloads are dropped in the locked store's inbox and sorted by kind."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-inbox-")
        self.p = syn.copy_of(os.path.join(self.tmp, "study"), "raw", quiet=True)
        self.prep = model.Prepare(model.Project(self.p["root"]), model.Machine(self.p["machine"]))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def drop(self, folder, name, text="x"):
        with open(os.path.join(self.p["locked"], folder, name), "w", encoding="utf-8") as f:
            f.write(text)

    def has(self, folder):
        return sorted(f for f in os.listdir(os.path.join(self.p["locked"], folder)) if f != "desktop.ini")

    def test_a_chat_is_told_from_a_transcript_by_its_name(self):
        kind = model.kind_of_download
        self.assertEqual(kind("ab-GMT20261117-232948_Recording.transcript.vtt"), "raw")
        self.assertEqual(kind("ab-GMT20261117-232948_RecordingnewChat.vtt"), "chat")
        self.assertEqual(kind("GMT20261117-232948_RecordingnewChat.txt"), "chat")
        self.assertEqual(kind("chat.txt"), "chat")
        self.assertEqual(kind("GMT20261117-232948_Recording_1920x1080.mp4"), "recordings")
        self.assertEqual(kind("GMT20261117-232948_Recording.m4a"), "audio")
        self.assertIsNone(kind("notes.docx"))
        self.assertEqual(kind("A chatty interview.transcript.vtt"), "raw")

    def test_the_store_has_a_folder_for_each_kind(self):
        for d in ("inbox", "raw", "recordings", "audio", "chat", "audit", "backups"):
            self.assertTrue(os.path.isdir(os.path.join(self.p["locked"], d)), d)
        shutil.rmtree(os.path.join(self.p["locked"], "chat"))               # a store made before 1.0.0 gains them
        model.Prepare(model.Project(self.p["root"]), model.Machine(self.p["machine"]))
        self.assertTrue(os.path.isdir(os.path.join(self.p["locked"], "chat")))

    def test_sorting_moves_each_download_to_its_folder_and_replaces_nothing(self):
        was = self.has("raw")
        stored = was[0]
        for name in ("zz-GMT20270101-010101_Recording.transcript.vtt", "zz-GMT20270101-010101_RecordingnewChat.vtt",
                     "zz-GMT20270101-010101_Recording.m4a", "zz-GMT20270101-010101_Recording_1920x1080.mp4",
                     "notes.docx", stored):
            self.drop("inbox", name, "newcomer")
        self.assertEqual(self.prep.status()["inbox"], 6)
        r = self.prep.sort()
        self.assertTrue(r["ok"])
        self.assertEqual(r["counts"], {"transcripts to raw": 1, "video to recordings": 1, "audio to audio": 1,
                                       "chat to chat": 1,
                                       "left in the inbox: not a Zoom transcript, recording or chat": 1,
                                       "left in the inbox: one of that name is already stored": 1})
        self.assertEqual(self.has("inbox"), sorted(["notes.docx", stored]))
        self.assertEqual(self.has("raw"), sorted(was + ["zz-GMT20270101-010101_Recording.transcript.vtt"]))
        self.assertEqual(self.has("chat"), ["zz-GMT20270101-010101_RecordingnewChat.vtt"])
        self.assertEqual(self.has("recordings"), ["zz-GMT20270101-010101_Recording_1920x1080.mp4"])
        self.assertIn("zz-GMT20270101-010101_Recording.m4a", self.has("audio"))
        with open(os.path.join(self.p["raw"], stored), encoding="utf-8") as f:
            self.assertNotEqual(f.read(), "newcomer")                       # the stored transcript was not replaced
        st = self.prep.status()
        self.assertEqual((st["raw transcripts"], st["chat"], st["recordings"], st["misplaced"]), (5, 1, 1, 0))

    def test_a_chat_among_the_transcripts_stops_the_scan_until_it_is_sorted(self):
        self.drop("raw", "zz-GMT20270101-010101_RecordingnewChat.vtt", "WEBVTT\n")
        self.drop("recordings", "zz-GMT20270101-010101_Recording.m4a")
        self.assertEqual(self.prep.n_raw(), 4)                              # a chat is not counted as a transcript
        self.assertEqual(self.prep.status()["misplaced"], 2)
        for step in (self.prep.scan, self.prep.apply):
            with self.assertRaises(model.ModelError) as e:
                step()
            self.assertIn("chat file", str(e.exception))
            self.assertIn("Sort the inbox", str(e.exception))
        r = self.prep.sort()
        self.assertEqual((r["counts"]["chat to chat"], r["counts"]["audio to audio"]), (1, 1))
        self.assertEqual(self.prep.status()["misplaced"], 0)
        self.assertEqual(self.has("recordings"), [])
        self.assertTrue(self.prep.scan()["ok"])


class Recordings(unittest.TestCase):
    def test_zoom_names_pair_a_recording_with_its_transcript(self):
        key = media.name_key("GMT20260302-010512_Recording.transcript.vtt")
        self.assertEqual(key, media.name_key("GMT20260302-010512_Recording_1920x1080.mp4"))
        self.assertEqual(key, media.name_key("GMT20260302-010512_Recording.m4a"))
        self.assertNotEqual(key, media.name_key("GMT20260305-230140_Recording.m4a"))

    def test_a_file_onedrive_holds_online_only_is_recognised(self):
        self.assertTrue(media.online_only("x", attributes=0x400000 | 0x20))      # recall on data access
        self.assertTrue(media.online_only("x", attributes=0x1000))               # offline
        self.assertFalse(media.online_only("x", attributes=0x20))                # an ordinary file
        self.assertFalse(media.online_only(os.path.join(ROOT, "no-such-file")))
        self.assertIn("not downloaded to this computer", media.WHY["online"])

    def test_an_online_only_recording_is_reported_not_served(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-app-online-")
        real = media.online_only
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True)
            project = model.Project(p["root"])
            media.online_only = lambda path, attributes=None: True
            sid = project.sources[0]["id"]
            state, kind, path = media.find(project, p["locked"], sid)
            self.assertEqual((state, path), ("online", None))
            self.assertIn(kind, ("audio", "video"))
        finally:
            media.online_only = real
            shutil.rmtree(tmp, ignore_errors=True)


class NothingLeftOfTheIdentifiableSide(unittest.TestCase):
    GONE = ("ident_name", "TurnMap", "identifiable/", "add-study", "study_import", "--track", "data-track",
            "qc-track", "write_docx", "cmd_twin", "ident_docx", "import_qdpx", "take_supplied")

    def test_the_app_has_no_code_for_it(self):
        found = []
        for d, _dirs, files in os.walk(os.path.join(ROOT, "app")):
            for name in files:
                if not name.endswith((".py", ".js", ".html", ".css")):
                    continue
                with open(os.path.join(d, name), encoding="utf-8") as f:
                    text = f.read()
                found += ["%s in %s" % (w, name) for w in self.GONE if w in text]
        self.assertEqual(found, [])

    def test_python_and_cmd_files_are_ascii(self):
        for folder in ("app", "tests", "tools"):
            for d, _dirs, files in os.walk(os.path.join(ROOT, folder)):
                for name in files:
                    if name.endswith((".py", ".cmd")):
                        with open(os.path.join(d, name), "rb") as f:
                            data = f.read()
                        data.decode("ascii")
                        if name.endswith(".cmd"):
                            self.assertNotIn(b"\n", data.replace(b"\r\n", b""), name)


if __name__ == "__main__":
    unittest.main()
