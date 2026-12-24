#!/usr/bin/env python3
"""The updater (6.5.0; Adam, 2026-12-24): the folder `updater`, a program of its own and the
only part of Qualcite that asks GitHub anything. These checks hold what keeps it to that:

    TheVersions          the latest published release, compared as numbers; never backwards
    TheOneAddress        https to GitHub's two hosts and nowhere else; one redirect, to the
                         download host only; nothing sent but the question; the proxy honoured
    WhenItCannotCheck    no internet, no answer, an unreadable answer, too many requests
    TheDownload          a wrong digest, none, a download cut short, a file that would land
                         outside its folder, a redirect elsewhere: nothing changed
    TheSwap              the new version put in place; `config` the same byte for byte; a
                         failure half-way and a power cut, with the old version back
    TheClone             a git clone moved by git, fast-forward only, to the release's tag
    ApartFromTheApp      nothing shared with the app, read from the code
    FromThePage          the two requests of the Settings page, on a copy of the program

No check asks the real GitHub (tests/fake_github.py stands in for it on this computer), and
none updates the program folder itself: each works on a copy unzipped in a temporary folder.

    python -B -m unittest tests.test_updater
"""
import ast
import hashlib
import http.client
import io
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
import zipfile

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("app", "tools", "tests", "updater"):
    sys.path.insert(0, os.path.join(ROOT, sub))

import make_release                     # noqa: E402
import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
import updater as upd                   # noqa: E402   (the updater's one file)
import updatedoor                       # noqa: E402   (the app's)
import test_app                         # noqa: E402
from fake_github import Github          # noqa: E402

OLD, NEW = "6.9.0", "6.10.0"            # 6.10.0 is later than 6.9.0 only when compared as numbers
ZIPS = {}                               # version -> the bytes of its release zip, built once


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def release_tree(into, version, change=None):
    """What a release of `version` unzips to: the files tools/make_release.py lists, with the
    version set and release.json written. `change(folder, files)` may add or alter files first."""
    files = list(make_release.wanted())
    for rel in files:
        dest = os.path.join(into, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(os.path.join(ROOT, *rel.split("/")), dest)
    for rel in ("app/model.py", "gatehouse/gatehouse.py"):
        path = os.path.join(into, *rel.split("/"))
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(re.sub(r'^VERSION = "[^"]+"', 'VERSION = "%s"' % version, text, count=1, flags=re.M))
    if change:
        change(into, files)
    make_release.write_manifest(into, files, version)
    return files


def zip_of(folder, version, files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files + [make_release.MANIFEST]:
            z.write(os.path.join(folder, *rel.split("/")), "Qualcite-%s/%s" % (version, rel))
    return out.getvalue()


def old_only(folder, files):
    write(os.path.join(folder, "app", "old_only.py"), "# a file version 6.9.0 had and 6.10.0 no longer has\n")
    files.append("app/old_only.py")


def new_only(folder, files):
    write(os.path.join(folder, "app", "fresh", "new_only.py"), "# a file version 6.10.0 brings\n")
    files.append("app/fresh/new_only.py")


def setUpModule():
    tmp = tempfile.mkdtemp(prefix="qualcite-upd-zips-")
    try:
        for version, change in ((OLD, old_only), (NEW, new_only)):
            folder = os.path.join(tmp, version)
            ZIPS[version] = zip_of(folder, version, release_tree(folder, version, change))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def a_copy(tmp, version=OLD, standin=True):
    """A copy of Qualcite as a researcher has it: a release unzipped, with settings of the
    computer in `config`, a file of the researcher's own, and (so that the checks' stand-in
    for GitHub is allowed) tests/fake_github.py, which no release holds."""
    with zipfile.ZipFile(io.BytesIO(ZIPS[version])) as z:
        z.extractall(tmp)
    program = os.path.join(tmp, "Qualcite-" + version)
    for name, raw in (("projects.json", b'{"projects": {"p1": {"root": "C:/Research/Study"}}}\r\n'),
                      ("model.json", os.urandom(300)), ("model-key.txt", os.urandom(40))):
        os.makedirs(os.path.join(program, "config"), exist_ok=True)
        with open(os.path.join(program, "config", name), "wb") as f:
            f.write(raw)
    write(os.path.join(program, "my notes", "about this study.txt"), "mine\n")
    write(os.path.join(program, "app", "my_own_tool.py"), "# the researcher's own\n")
    if standin:
        os.makedirs(os.path.join(program, "tests"))
        shutil.copy2(os.path.join(ROOT, "tests", "fake_github.py"), os.path.join(program, "tests", "fake_github.py"))
    return program


def snapshot(folder, but=("updates", )):
    """{path: sha256} of every file under the folder, the named top folders aside."""
    out = {}
    for here, dirs, files in os.walk(folder):
        if here == folder:
            dirs[:] = [d for d in dirs if d not in but]
        for name in files:
            path = os.path.join(here, name)
            out[os.path.relpath(path, folder).replace(os.sep, "/")] = upd.sha256_of(path)
    return out


class WithStandIn(unittest.TestCase):
    longMessage = False
    mode, version = "ok", NEW

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-upd-")
        self.gh = Github(self.version, ZIPS.get(self.version, b""), self.mode)
        self.env = {k: os.environ.get(k) for k in (upd.STANDIN_ENV, upd.QUIET_ENV)}
        os.environ[upd.STANDIN_ENV] = self.gh.url
        os.environ[upd.QUIET_ENV] = "1"
        self.program = a_copy(self.tmp)

    def tearDown(self):
        self.gh.stop()
        for k, v in self.env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def refused(self, do, *args):
        with self.assertRaises(upd.Refused) as c:
            do(*args)
        return c.exception


class TheVersions(WithStandIn):
    def test_1_numbers_are_compared_as_numbers(self):
        self.assertGreater(upd.parse_version("6.10.0"), upd.parse_version("6.9.0"))
        self.assertGreater(upd.parse_version("v10.0.0"), upd.parse_version("9.99.99"))
        self.assertEqual(upd.parse_version("6.4.3"), (6, 4, 3))
        for bad in ("", "6.4", "6.4.3-beta", "six", "6.4.3.1", " 6.4.x", None, "v", "6..3"):
            self.assertIsNone(upd.parse_version(bad), bad)

    def test_2_a_newer_release_is_offered(self):
        d = upd.check(self.program)
        self.assertEqual((d["have"], d["latest"], d["newer"], d["kind"]), (OLD, NEW, True, "release"))
        self.assertEqual(d["notes"], "https://github.com/adamjohntaylor/qualcite/releases/tag/v" + NEW)

    def test_3_the_same_version_is_the_latest(self):
        self.gh.version = OLD
        d = upd.check(self.program)
        self.assertEqual((d["have"], d["latest"], d["newer"]), (OLD, OLD, False))

    def test_4_a_copy_newer_than_the_latest_release_has_the_latest_and_never_goes_back(self):
        self.gh.version, self.gh.zipped = "6.8.9", ZIPS[OLD]
        d = upd.check(self.program)
        self.assertEqual((d["latest"], d["newer"]), ("6.8.9", False))
        before = snapshot(self.program, but=())
        e = self.refused(upd.fetch, self.program)                     # asked to update all the same: it does not
        self.assertEqual(e.why, "latest")
        self.assertEqual(snapshot(self.program, but=()), before)

    def test_5_drafts_and_pre_releases_do_not_count(self):
        for mode in ("draft", "prerelease"):
            self.gh.mode = mode
            self.assertEqual(self.refused(upd.check, self.program).why, "unreadable", mode)


class TheOneAddress(WithStandIn):
    def test_1_only_github_over_https(self):
        self.assertEqual(upd.permitted("https://api.github.com/repos/a/b?x=1"), ("https", "api.github.com", 443, "/repos/a/b?x=1"))
        self.assertEqual(upd.permitted("https://release-assets.githubusercontent.com/x", download=True)[1],
                         "release-assets.githubusercontent.com")
        for url in ("http://api.github.com/x", "https://api.github.com.example.com/x", "https://example.com/x",
                    "https://api.github.com:8443/x", "https://user:pw@api.github.com/x", "https://github.com/x",
                    "https://release-assets.githubusercontent.com/x", "ftp://api.github.com/x", "", None,
                    "https://127.0.0.1/x", "http://127.0.0.1:%d/x" % self.gh.port, "//api.github.com/x"):
            with self.assertRaises(upd.Refused, msg=url):
                upd.permitted(url)
        for url in ("https://api.github.com/x", "https://objects.githubusercontent.com/x", "https://example.com/x",
                    "http://release-assets.githubusercontent.com/x", "https://release-assets.githubusercontent.com.evil.test/x"):
            with self.assertRaises(upd.Refused, msg=url):
                upd.permitted(url, download=True)                     # a download is sent on to one host only

    def test_2_the_stand_in_is_allowed_only_where_its_file_is_and_only_on_this_computer(self):
        self.assertEqual(upd.stand_in(self.program), ("127.0.0.1", self.gh.port))
        os.remove(os.path.join(self.program, "tests", "fake_github.py"))          # as in a release: no tests folder
        self.assertIsNone(upd.stand_in(self.program))                 # whatever the environment says
        with self.assertRaises(upd.Refused):                          # and its address is then one that is refused
            upd.permitted(self.gh.url + "/repos/adamjohntaylor/qualcite/releases/latest")

    def test_2b_an_address_elsewhere_is_never_a_stand_in(self):
        for given in ("http://192.0.2.7:8080", "https://127.0.0.1:%d" % self.gh.port, "http://localhost:%d" % self.gh.port,
                      "http://127.0.0.1:%d/x" % self.gh.port, "http://127.0.0.1", "http://127.0.0.1.example.com:80", ""):
            os.environ[upd.STANDIN_ENV] = given
            self.assertIsNone(upd.stand_in(self.program), given)
        files = make_release.wanted()
        self.assertEqual([f for f in files if f.startswith("tests/")], [])    # and a release holds no tests folder
        self.assertIn("updater/updater.py", files)
        self.assertIn("docs/HOWTO-update.md", files)

    def test_3_nothing_is_sent_but_the_question(self):
        upd.check(self.program)
        upd.fetch(self.program)
        self.assertEqual([a["path"] for a in self.gh.asked],
                         ["/repos/adamjohntaylor/qualcite/releases/latest"] * 2 +
                         ["/repos/adamjohntaylor/qualcite/releases/assets/932955455", "/download/932955455?signed=1"])
        for a in self.gh.asked:
            self.assertEqual(sorted(a["headers"]), ["accept", "accept-encoding", "host", "user-agent", "x-github-api-version"])
            self.assertEqual(a["headers"]["user-agent"], "Qualcite-updater")
            said = json.dumps(a).lower()
            for word in ("authorization", "cookie", "token", OLD, "config", self.tmp.lower().replace("\\", "\\\\"),
                         os.environ.get("USERNAME", "no-user-name").lower(), socket.gethostname().lower()):
                self.assertNotIn(word, said, word)

    def test_4_a_download_sent_to_another_host_is_refused_and_not_followed(self):
        seen, real = [], socket.socket.connect

        def connect(sock, address):
            seen.append(address[0])
            return real(sock, address)
        before = snapshot(self.program, but=())
        socket.socket.connect = connect
        try:
            for mode in ("away", "twice"):
                self.gh.mode = mode
                e = self.refused(upd.fetch, self.program)
                self.assertIn("Refused", str(e), mode)
        finally:
            socket.socket.connect = real
        self.assertEqual({a for a in seen if a != "127.0.0.1"}, set())            # 192.0.2.9 was never tried
        self.assertEqual(snapshot(self.program, but=()), before)

    def test_5_the_computers_proxy_is_used_and_github_is_never_reached_past_it(self):
        """With a proxy set, the one socket opened goes to the proxy, which is asked to connect
        to api.github.com:443. (The proxy here refuses, so nothing reaches GitHub.)"""
        os.remove(os.path.join(self.program, "tests", "fake_github.py"))          # the real rule, not the stand-in
        asked, seen, real = [], [], socket.socket.connect
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen(2)
        at = ("127.0.0.1", server.getsockname()[1])

        def proxy():
            try:
                conn, _a = server.accept()
                asked.append(conn.recv(4096).decode("latin-1"))
                conn.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
                conn.close()
            except OSError:
                pass
        threading.Thread(target=proxy, daemon=True).start()

        def connect(sock, address):
            seen.append(address)
            return real(sock, address)
        names = ("HTTPS_PROXY", "https_proxy", "NO_PROXY", "no_proxy")
        old = {k: os.environ.get(k) for k in names}
        os.environ["HTTPS_PROXY"] = os.environ["https_proxy"] = "http://%s:%d" % at
        os.environ.pop("NO_PROXY", None)
        os.environ.pop("no_proxy", None)
        socket.socket.connect = connect
        try:
            e = self.refused(upd.check, self.program)
        finally:
            socket.socket.connect = real
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
            server.close()
        self.assertEqual(e.why, "unreachable")
        self.assertEqual(seen, [at])
        self.assertTrue(asked and asked[0].startswith("CONNECT api.github.com:443 HTTP/1."), asked)


class WhenItCannotCheck(WithStandIn):
    def said(self, why):
        e = self.refused(upd.check, self.program)
        self.assertEqual(e.why, why)
        for word in ("Traceback", "Errno", "Exception", "socket", "urlopen", "HTTP"):
            self.assertNotIn(word, str(e))                           # plain words, not a technical error
        return str(e)

    def test_1_no_internet(self):
        self.gh.stop()
        self.gh = Github()                                           # (so that tearDown has one to stop)
        began = time.time()
        self.assertIn("could not be reached", self.said("unreachable"))
        self.assertLess(time.time() - began, upd.ASK_WAIT + 4)

    def test_2_no_answer_is_given_up_on_after_a_few_seconds(self):
        self.gh.mode, real = "silent", upd.ASK_WAIT
        self.assertLessEqual(real, 10)                               # a few seconds, as the program has it
        upd.ASK_WAIT = 2                                             # (fewer here, so that the check is quick)
        try:
            began = time.time()
            self.said("unreachable")
            self.assertLess(time.time() - began, 8)
        finally:
            upd.ASK_WAIT = real

    def test_3_an_answer_that_cannot_be_read(self):
        self.gh.mode = "unreadable"
        self.assertIn("not in a way Qualcite could read", self.said("unreadable"))
        self.gh.mode = "down"
        self.said("unreadable")
        self.gh.mode = "none"
        self.said("unreadable")

    def test_4_github_refusing_because_of_too_many_requests(self):
        self.gh.mode = "limited"
        self.assertIn("limiting how often", self.said("limited"))

    def test_5_the_updater_run_as_the_app_runs_it_says_the_same_in_one_line(self):
        self.gh.mode = "limited"
        r = subprocess.run([sys.executable, "-B", os.path.join(self.program, "updater", "updater.py"), "check"],
                           capture_output=True, timeout=60)
        d = json.loads(r.stdout.decode("utf-8").strip().splitlines()[-1])
        self.assertEqual((r.returncode, d["ok"], d["why"]), (2, False, "limited"))
        for words in (["fetch", "extra"], ["swap", "12", "elsewhere"], ["check", "https://example.com"], ["nonsense"], []):
            r = subprocess.run([sys.executable, "-B", os.path.join(self.program, "updater", "updater.py")] + words,
                               capture_output=True, timeout=60)
            self.assertEqual((r.returncode, json.loads(r.stdout.decode("utf-8").strip())["said"]), (2, "Not understood."), words)


class TheDownload(WithStandIn):
    def nothing_changed(self, why="download"):
        before = snapshot(self.program, but=())
        e = self.refused(upd.fetch, self.program)
        self.assertEqual(e.why, why, str(e))
        self.assertIn("Nothing has been changed", str(e))
        self.assertEqual(snapshot(self.program, but=()), before)     # no dated folder left behind either
        return str(e)

    def serve(self, raw):
        self.gh.zipped = raw

    def rezipped(self, alter):
        """The new release's zip with one thing altered, under a digest that matches it."""
        src, out = zipfile.ZipFile(io.BytesIO(ZIPS[NEW])), io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for info in src.infolist():
                z.writestr(info, src.read(info))
            alter(z)
        self.serve(out.getvalue())

    def test_1_a_wrong_digest(self):
        self.gh.mode = "wrong-digest"
        self.assertIn("SHA-256 does not match", self.nothing_changed())

    def test_2_no_digest(self):
        self.gh.mode = "no-digest"
        self.assertIn("gave no SHA-256", self.nothing_changed())
        self.assertEqual(len(self.gh.asked), 1)                      # and so nothing was downloaded

    def test_3_a_download_cut_short(self):
        self.gh.mode = "short"
        self.assertIn("cut short", self.nothing_changed())

    def test_4_a_file_that_would_land_outside_its_folder(self):
        outside = os.path.join(self.tmp, "evil.txt")
        for name in ("Qualcite-%s/../../evil.txt" % NEW, "../evil.txt", "Qualcite-%s/app/../../../evil.txt" % NEW,
                     "Qualcite-%s\\..\\..\\evil.txt" % NEW, "C:/evil.txt", "/evil.txt", "Qualcite-%s/C:/evil.txt" % NEW):
            self.rezipped(lambda z, name=name: z.writestr(name, "x"))
            self.nothing_changed()
            self.assertFalse(os.path.exists(outside), name)

    def test_5_a_file_for_a_place_that_is_the_researchers(self):
        for rel in ("config/projects.json", "config/model-key.txt", "updates/x.txt", ".git/config", "app/settings.json",
                    "CONFIG/new.json", "scratch/a.txt"):
            self.rezipped(lambda z, rel=rel: z.writestr("Qualcite-%s/%s" % (NEW, rel), "x"))
            self.nothing_changed()

    def test_6_a_zip_that_is_not_the_version_offered_or_not_what_its_own_list_says(self):
        self.serve(ZIPS[OLD])                                        # version 6.9.0 inside, offered as 6.10.0
        self.nothing_changed()
        self.rezipped(lambda z: z.writestr("Qualcite-%s/app/slipped_in.py" % NEW, "x"))      # not in its list
        self.assertIn("its own list", self.nothing_changed())
        self.serve(b"this is not a zip at all")
        self.nothing_changed()

    def test_7_a_release_with_no_zip(self):
        self.gh.mode = "no-zip"
        self.nothing_changed()

    def test_8_made_ready_changes_nothing_of_the_program(self):
        before = snapshot(self.program)
        d = upd.fetch(self.program)
        self.assertEqual((d["ok"], d["kind"], d["to"]), (True, "release", NEW))
        self.assertTrue(updatedoor.WORK_RX.match(d["work"]), d["work"])
        self.assertEqual(snapshot(self.program), before)
        work = os.path.join(self.program, "updates", d["work"])
        self.assertEqual(sorted(os.listdir(work)), ["journal.json", "new", "updater.py"])
        j = upd.read_json(os.path.join(work, "journal.json"))
        self.assertEqual((j["state"], j["from"], j["to"], j["gone"]), ("ready", OLD, NEW, ["app/old_only.py"]))
        upd.fetch(self.program)                                      # made ready again: the first, never begun, is gone
        self.assertEqual(len(os.listdir(os.path.join(self.program, "updates"))), 1)


class TheSwap(WithStandIn):
    def setUp(self):
        WithStandIn.setUp(self)
        self.words = os.path.join(self.program, "app", "ui", "wording.txt")
        with open(self.words, "a", encoding="utf-8") as f:           # the researcher changed the words
            f.write("\n# my own note\n")
        self.before = snapshot(self.program, but=())
        self.work = os.path.join(self.program, "updates", upd.fetch(self.program)["work"])
        self.started = []

    def start(self, program, mode):
        self.started.append((upd.version_in(program), mode))

    def last(self):
        return upd.read_json(os.path.join(self.program, "updates", "last.json"))

    def test_1_the_new_version_is_put_in_place_and_nothing_of_the_researchers_is_touched(self):
        ok, why = upd.swap(self.work, start=self.start, started=lambda when: True)
        self.assertEqual((ok, why), (True, ""))
        self.assertEqual(self.started, [(NEW, "window")])
        after = snapshot(self.program)
        self.assertEqual(upd.version_in(self.program), NEW)
        with zipfile.ZipFile(io.BytesIO(ZIPS[NEW])) as z:            # every file of the new release, exactly
            for name in z.namelist():
                rel = name.split("/", 1)[1]
                self.assertEqual(after[rel], hashlib.sha256(z.read(name)).hexdigest(), rel)
        for rel in self.before:                                      # config, byte for byte; and what is unrecognised
            if rel.startswith(("config/", "my notes/", "tests/")) or rel == "app/my_own_tool.py":
                self.assertEqual(after[rel], self.before[rel], rel)
        self.assertEqual(sorted(r for r in after if r.startswith("config/")),
                         ["config/model-key.txt", "config/model.json", "config/projects.json"])
        self.assertNotIn("app/old_only.py", after)                   # a file the new release no longer has: moved,
        old = snapshot(os.path.join(self.work, "old"))               # not left and not deleted
        self.assertEqual(old["app/old_only.py"], self.before["app/old_only.py"])
        with zipfile.ZipFile(io.BytesIO(ZIPS[OLD])) as z:            # and every old program file is kept
            for name in z.namelist():
                rel = name.split("/", 1)[1]
                self.assertEqual(old[rel], self.before[rel], rel)
        self.assertEqual(old["app/ui/wording.txt"], self.before["app/ui/wording.txt"])       # the edited words, as left
        self.assertNotEqual(after["app/ui/wording.txt"], self.before["app/ui/wording.txt"])  # the new file is in
        last = self.last()
        self.assertEqual((last["ok"], last["from"], last["to"], last["edited"]), (True, OLD, NEW, ["app/ui/wording.txt"]))
        self.assertEqual(last["kept"], "updates\\%s\\old" % os.path.basename(self.work))
        self.assertFalse(os.path.exists(os.path.join(self.program, "updates", "unfinished.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.work, "new")))
        said = upd.said_after(upd.read_json(os.path.join(self.work, "journal.json")), True, "", os.path.join(self.work, "old"))
        self.assertIn("wording.txt", said)
        self.assertIn(os.path.join(self.work, "old"), said)

    def test_2_a_failure_half_way_puts_the_old_version_back_and_starts_it(self):
        def each(i, rel):
            if i == 40:
                raise PermissionError("in use")
        ok, why = upd.swap(self.work, start=self.start, started=lambda when: True, each=each)
        self.assertFalse(ok)
        self.assertIn("could not be replaced", why)
        self.assertEqual(snapshot(self.program), self.before)        # the whole folder, as it was
        self.assertEqual(self.started, [(OLD, "window")])
        last = self.last()
        self.assertEqual((last["ok"], last["from"], last["to"], last["edited"]), (False, OLD, NEW, []))
        self.assertFalse(os.path.exists(os.path.join(self.program, "updates", "unfinished.txt")))
        self.assertIn("did not go through", upd.said_after({"from": OLD, "to": NEW}, False, why, ""))
        r = subprocess.run([sys.executable, "-B", os.path.join(self.program, "app", "qualcite.py"), "model", "--help"],
                           capture_output=True, timeout=120)
        self.assertEqual(r.returncode, 0)                            # and the old version works

    def test_3_a_new_version_that_does_not_start_is_taken_out_again(self):
        ok, why = upd.swap(self.work, start=self.start, started=lambda when: False)
        self.assertEqual((ok, why), (False, "The new version did not start."))
        self.assertEqual(snapshot(self.program), self.before)
        self.assertEqual(self.started, [(NEW, "window"), (OLD, "window")])
        self.assertFalse(self.last()["ok"])

    def test_4_a_power_cut_in_the_middle_is_undone_at_the_next_start(self):
        class Cut(BaseException):
            pass

        def each(i, rel):
            if i == 60:
                raise Cut()
        with self.assertRaises(Cut):
            upd.swap(self.work, start=self.start, started=lambda when: True, each=each)
        self.assertEqual(self.started, [])
        mixed = snapshot(self.program)
        self.assertNotEqual(mixed, self.before)                      # a mixture of two versions...
        for rel in mixed:                                            # ...in which every file is whole: old or new
            if rel in self.before and mixed[rel] != self.before[rel]:
                with zipfile.ZipFile(io.BytesIO(ZIPS[NEW])) as z:
                    self.assertEqual(mixed[rel], hashlib.sha256(z.read("Qualcite-%s/%s" % (NEW, rel))).hexdigest(), rel)
        marker = os.path.join(self.program, "updates", "unfinished.txt")
        with open(marker, encoding="ascii") as f:
            self.assertEqual(f.read(), os.path.basename(self.work) + "\n")
        with open(os.path.join(self.program, "Qualcite.cmd"), "rb") as f:
            launcher = f.read()
        self.assertLess(launcher.index(b"unfinished.txt"), launcher.index(b"qualcite.py"))   # before Qualcite is started
        if os.name == "nt":                                          # as Qualcite.cmd does it: its own lines, to :begin
            part = launcher[:launcher.index(b":begin\r\n")] + b":begin\r\n"
            self.assertIn(b'if not exist "updates\\unfinished.txt" goto begin\r\n', part)
            self.assertIn(b"if errorlevel 3 exit /b 0\r\n", part)
            with open(os.path.join(self.program, "start-part.cmd"), "wb") as f:
                f.write(part + b"echo Qualcite would start now\r\n")
            r = subprocess.run(["cmd", "/c", os.path.join(self.program, "start-part.cmd")], cwd=self.tmp, capture_output=True, timeout=120)
            os.remove(os.path.join(self.program, "start-part.cmd"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(b"has been put back", r.stdout)
            self.assertIn(b"Qualcite would start now", r.stdout)
            self.assertEqual(r.stderr, b"")
        else:
            self.assertEqual(upd.recover(self.work), 0)
        self.assertEqual(snapshot(self.program), self.before)
        self.assertFalse(os.path.exists(marker))
        self.assertEqual((self.last()["ok"], upd.version_in(self.program)), (False, OLD))
        self.assertEqual(upd.recover(self.work), 0)                  # asked again: nothing more to undo
        self.assertEqual(snapshot(self.program), self.before)

    def test_5_qualcite_is_not_started_while_the_swap_is_being_made(self):
        lock = upd.held(self.work)
        try:
            self.assertEqual(upd.recover(self.work), 3)
            self.assertEqual(upd.swap(self.work, start=self.start), (False, "The update is already being made."))
        finally:
            lock.close()
        self.assertEqual(snapshot(self.program), self.before)

    def test_6_it_waits_for_qualcite_to_end_and_gives_up_if_it_does_not(self):
        still = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            ok, why = upd.swap(self.work, pid=still.pid, start=self.start, wait=1.5)
        finally:
            still.kill()
            still.wait()
        self.assertEqual((ok, why, self.started), (False, "Qualcite did not close.", []))
        self.assertEqual(snapshot(self.program), self.before)
        self.assertTrue(upd.ended(still.pid, 5))

    def test_7_what_the_new_version_needs_is_said_and_nothing_is_installed(self):
        self.assertEqual(upd.lacking({"python": [3, 8], "packages": ["json", "no_such_package_qc"]}),
                         (False, ["the Python package no_such_package_qc"]))
        self.assertTrue(upd.lacking({"python": [99, 0]})[0])
        self.assertEqual(upd.lacking({"python": "3.8", "packages": "x; rm -rf"}), (False, []))
        j = {"from": OLD, "to": NEW, "edited": [], "needs": ["the Python package no_such_package_qc"]}
        said = upd.said_after(j, True, "", "")
        self.assertIn("Setup.cmd", said)
        self.assertEqual(upd.said_after(dict(j, needs=[]), True, "", ""), "")
        with open(os.path.join(ROOT, "updater", "updater.py"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(re.findall(r"pip|ensurepip|winget|Setup\.cmd\"", text), [])          # it runs no installer


def git(folder, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="A Check", GIT_AUTHOR_EMAIL="check@example.invalid",
               GIT_COMMITTER_NAME="A Check", GIT_COMMITTER_EMAIL="check@example.invalid")
    r = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false",
                        "-c", "tag.gpgsign=false"] + list(args), cwd=folder, env=env, capture_output=True, timeout=120)
    assert r.returncode == 0, (args, r.stdout, r.stderr)
    return r.stdout.decode("utf-8").strip()


@unittest.skipUnless(shutil.which("git"), "git is not on this computer")
class TheClone(WithStandIn):
    """A copy kept by git is moved by git, fast-forward only, to the release's tag: never
    overwritten from the zip, and not taken to the tip of main."""

    def setUp(self):
        WithStandIn.setUp(self)
        self.origin, self.program = os.path.join(self.tmp, "origin"), os.path.join(self.tmp, "clone")
        os.makedirs(self.origin)
        git(self.origin, "init", "-q")
        self.commit = {}
        for version in (OLD, NEW, "6.10.1"):                         # 6.10.1 is on main, pushed, and not released
            write(os.path.join(self.origin, "app", "model.py"), 'VERSION = "%s"\n' % version)
            os.makedirs(os.path.join(self.origin, "tests"), exist_ok=True)
            shutil.copy2(os.path.join(ROOT, "tests", "fake_github.py"), os.path.join(self.origin, "tests", "fake_github.py"))
            git(self.origin, "add", "-A")
            git(self.origin, "commit", "-q", "-m", version)
            self.commit[version] = git(self.origin, "rev-parse", "HEAD")
            if version != "6.10.1":
                git(self.origin, "tag", "v" + version)
        git(self.tmp, "clone", "-q", "--no-tags", self.origin, self.program)
        git(self.program, "config", "core.autocrlf", "false")         # line ends as the checks wrote them
        git(self.program, "reset", "-q", "--hard", self.commit[OLD])
        self.started = []

    def start(self, program, mode):
        self.started.append(upd.version_in(program))

    def head(self):
        return git(self.program, "rev-parse", "HEAD")

    def test_1_a_clean_clone_moves_to_the_releases_tag_and_not_to_the_tip_of_main(self):
        self.assertEqual(upd.check(self.program)["kind"], "clone")
        d = upd.fetch(self.program)
        self.assertEqual((d["ok"], d["kind"], d["to"]), (True, "clone", NEW))
        self.assertEqual(self.head(), self.commit[OLD])              # made ready: nothing moved yet
        work = os.path.join(self.program, "updates", d["work"])
        self.assertEqual(sorted(os.listdir(work)), ["journal.json", "updater.py"])           # no zip was unpacked
        self.assertEqual([a["path"] for a in self.gh.asked], ["/repos/adamjohntaylor/qualcite/releases/latest"] * 2)
        self.assertEqual(upd.swap(work, start=self.start), (True, ""))
        self.assertEqual(self.head(), self.commit[NEW])
        self.assertNotEqual(self.head(), self.commit["6.10.1"])
        self.assertEqual((upd.version_in(self.program), self.started), (NEW, [NEW]))
        self.assertEqual(git(self.program, "status", "--porcelain", "--untracked-files=no"), "")
        self.assertEqual(git(self.program, "rev-parse", "--abbrev-ref", "HEAD"), "main")

    def test_2_uncommitted_changes_nothing_is_changed_and_the_push_routine_is_named(self):
        write(os.path.join(self.program, "app", "model.py"), 'VERSION = "%s"\n# work in hand\n' % OLD)
        e = self.refused(upd.fetch, self.program)
        self.assertEqual(e.why, "uncommitted")
        self.assertIn("Qualcite-PUSH.cmd", str(e))
        self.assertIn("Nothing has been changed", str(e))
        self.assertEqual(self.head(), self.commit[OLD])
        self.assertFalse(os.path.exists(os.path.join(self.program, "updates")))

    def test_3_unpushed_commits_nothing_is_changed_and_the_push_routine_is_named(self):
        write(os.path.join(self.program, "notes.txt"), "mine\n")
        git(self.program, "add", "-A")
        git(self.program, "commit", "-q", "-m", "mine")
        mine = self.head()
        e = self.refused(upd.fetch, self.program)
        self.assertEqual(e.why, "unpushed")
        self.assertIn("Qualcite-PUSH.cmd", str(e))
        self.assertEqual(self.head(), mine)
        self.assertFalse(os.path.exists(os.path.join(self.program, "updates")))

    def test_4_a_clone_already_past_the_release_has_the_latest(self):
        git(self.program, "reset", "-q", "--hard", self.commit["6.10.1"])
        self.assertFalse(upd.check(self.program)["newer"])
        self.assertEqual(self.refused(upd.fetch, self.program).why, "latest")
        self.assertEqual(self.head(), self.commit["6.10.1"])

    def test_5_a_check_can_never_move_a_clone_of_the_real_repository(self):
        git(self.program, "remote", "set-url", "origin", upd.ORIGINS[0])
        e = self.refused(upd.fetch, self.program)                    # the stand-in is on: only a folder is allowed
        self.assertEqual(e.why, "git")
        self.assertEqual(self.head(), self.commit[OLD])
        os.environ.pop(upd.STANDIN_ENV)                              # and the rule without it, read from the code
        git(self.program, "remote", "set-url", "origin", "https://github.com/someone-else/qualcite")
        calls, real = [], upd.git

        def spy(program, *args, **kw):
            calls.append(args[0])
            return real(program, *args, **kw)
        upd.git = spy
        try:
            e = self.refused(upd.clone_ready, self.program)
        finally:
            upd.git = real
        self.assertIn("origin is not Qualcite's repository", str(e))
        self.assertNotIn("fetch", calls)                             # refused before git was asked to fetch anything


class ApartFromTheApp(unittest.TestCase):
    """Read from the code: the updater and the app share nothing."""
    longMessage = False

    @staticmethod
    def imports(path):
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                found.add((node.module or "").split(".")[0])
        return found

    def test_1_the_updater_is_one_file_of_python_and_nothing_of_the_app_or_gatehouse(self):
        files = []
        for d, _dirs, names in os.walk(os.path.join(ROOT, "updater")):
            files += [os.path.join(d, n) for n in names if not n.endswith(".pyc")]
        self.assertEqual([os.path.relpath(f, ROOT).replace(os.sep, "/") for f in files], ["updater/updater.py"])
        got = self.imports(files[0])
        self.assertEqual(got - set(sys.stdlib_module_names), set())
        others = {os.path.splitext(n)[0] for folder in ("app", "gatehouse") for n in os.listdir(os.path.join(ROOT, folder))
                  if n.endswith(".py")}
        self.assertEqual(got & others, set())
        self.assertNotIn("updater", others)
        with open(files[0], "rb") as f:
            raw = f.read()
        self.assertEqual(raw.decode("ascii").encode("ascii"), raw)               # pure ASCII

    def test_2_it_connects_in_one_place_to_the_hosts_named_and_opens_no_browser(self):
        with open(os.path.join(ROOT, "updater", "updater.py"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual((upd.API_HOST, upd.DOWNLOAD_HOST), ("api.github.com", "release-assets.githubusercontent.com"))
        self.assertEqual(len(re.findall(r"HTTPS?Connection\(", text)), 3)       # all three in _connect
        body = text[text.index("def _connect("):text.index("def ask(")]
        self.assertEqual(len(re.findall(r"HTTPS?Connection\(", body)), 3)
        self.assertEqual(re.findall(r"urlopen|urlretrieve|build_opener|create_connection\(|\.connect\(|webbrowser|"
                                    r"startfile|import smtplib|import ftplib|import requests", text), [])
        self.assertEqual(re.findall(r"urllib\.request\.(\w+)", text), ["proxy_bypass", "getproxies"])
        self.assertIn("ssl.create_default_context()", text)
        self.assertNotIn("CERT_NONE", text)
        self.assertNotIn("check_hostname = False", text)
        hosts = set(re.findall(r"https://([a-z0-9.-]+)", text.split('"""', 2)[2]))
        self.assertEqual(hosts, {"github.com"})                                  # the tag's page and the clone's origin

    def test_3_what_the_updater_knows_of_the_researchers_things_is_only_what_to_leave_alone(self):
        with open(os.path.join(ROOT, "updater", "updater.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        docs = {ast.get_docstring(n, clean=False) for n in ast.walk(tree)
                if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef))}
        strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                   and n.value not in docs]
        for value in strings:
            low = value.lower()
            for word in ("qualcite-locked", "anonymisation", ".xlsx", ".vtt", "locked", "gatehouse", "onedrive", "twin"):
                self.assertNotIn(word, low, value[:60])
        named = [s for s in strings if s in ("projects.json", "model.json", "model-key.txt", "key.txt", "settings.json", "config")]
        self.assertEqual(sorted(set(named)), ["config", "key.txt", "model-key.txt", "model.json", "projects.json", "settings.json"])
        for name in ("config", "updates", ".git", "scratch"):
            self.assertIn(name, upd.NEVER_TOUCHED)
            self.assertFalse(upd.good_rel(name + "/x.txt"))
        for name in upd.NEVER_NAMES:
            self.assertFalse(upd.good_rel("app/" + name))
        self.assertTrue(upd.good_rel("app/ui/wording.txt"))
        for rel in ("../x", "/x", "C:/x", "app/../../x", "app\\x", "", "app//x", "app/./x", "app/x.", "app/ x"):
            self.assertFalse(upd.good_rel(rel), rel)

    def test_4_the_app_takes_nothing_from_the_updater_and_its_door_connects_to_nothing(self):
        for name in os.listdir(os.path.join(ROOT, "app")):
            if name.endswith(".py"):
                self.assertNotIn("updater", self.imports(os.path.join(ROOT, "app", name)), name)
        door = os.path.join(ROOT, "app", "updatedoor.py")
        with open(door, encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(re.findall(r"http\.client|urllib|import socket|import ssl|webbrowser|startfile", text), [])
        self.assertEqual(self.imports(door), {"json", "os", "re", "subprocess", "sys", "threading", "model"})
        self.assertEqual(updatedoor.command("check"), [sys.executable, "-B", os.path.join(ROOT, "updater", "updater.py"), "check"])
        self.assertEqual(updatedoor.command("fetch")[3:], ["fetch"])             # one word; no path, address or version
        # 6.5.3: files changed under a Qualcite that is open are said to be so, in plain words
        said = updatedoor.stale({"ok": True, "have": "6.10.0", "latest": "6.10.0"}, "6.9.0")
        self.assertIn("already version 6.10.0", said)
        self.assertIn("still running version 6.9.0", said)
        self.assertIn("start it again", said)
        self.assertIsNone(updatedoor.stale({"ok": True, "have": "6.9.0"}, "6.9.0"))
        self.assertIsNone(updatedoor.stale({"ok": False, "said": "x", "have": "6.10.0"}, "6.9.0"))
        self.assertIsNone(updatedoor.stale({"ok": True, "have": "<b>6.10.0"}, "6.9.0"))
        self.assertIsNone(updatedoor.stale(None, "6.9.0"))
        cmd = updatedoor.swap_command("2026-12-24_101500_6.9.0-to-6.10.0", 4321, "anything else")
        self.assertEqual(cmd[1:], ["-B", os.path.join(ROOT, "updates", "2026-12-24_101500_6.9.0-to-6.10.0", "updater.py"),
                                   "swap", "4321", "window"])

    def test_5_the_page_sends_nothing_with_either_press_and_asks_github_only_when_pressed(self):
        with open(os.path.join(ROOT, "app", "ui", "app.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertEqual(sorted(set(re.findall(r"api\('(/api/update[a-z/]*)', ([^,)]+)", js))),
                         [("/api/update", "undefined"), ("/api/update/check", "{}"), ("/api/update/go", "{}")])
        with open(os.path.join(ROOT, "app", "qualcite.py"), encoding="utf-8") as f:
            app = f.read()
        self.assertEqual(len(re.findall(r"UPDATING\.check\(\)", app)), 1)        # one place asks: the press
        self.assertEqual(len(re.findall(r"UPDATING\.begin\(", app)), 1)
        go = app[app.index("def update_go("):]
        go = go[:go.index("\n\n\n")]
        self.assertNotIn("data", go.replace("update", ""))                        # nothing the page sent reaches it
        self.assertIn("return self.send_json(update_go(self.server))", app)
        self.assertIn("return self.send_json(UPDATING.check())", app)
        serve = app[app.index("def cmd_serve("):app.index("def show(step, r)")]
        self.assertNotIn("UPDATING", serve)                                      # nothing at start, and no timer
        self.assertNotIn("updatedoor", serve)

    def test_6_the_release_lists_itself_and_the_updater_goes_into_it(self):
        self.assertIn("updater", make_release.FOLDERS)
        with zipfile.ZipFile(io.BytesIO(ZIPS[NEW])) as z:
            d = json.loads(z.read("Qualcite-%s/release.json" % NEW).decode("utf-8"))
            names = {n.split("/", 1)[1] for n in z.namelist()}
        self.assertEqual(d["version"], NEW)
        self.assertEqual(set(d["files"]) | {"release.json"}, names)
        self.assertEqual(d["needs"], make_release.NEEDS)
        with open(os.path.join(ROOT, ".gitignore"), encoding="utf-8") as f:
            ignored = f.read().split()
        self.assertIn("/updates/", ignored)


class Copy(test_app.Server):
    """Qualcite started from a copy of the program in a temporary folder, as test_app.Server
    starts the program folder's own."""

    def __init__(self, program, machine):
        real = test_app.APP
        test_app.APP = os.path.join(program, "app", "qualcite.py")
        try:
            test_app.Server.__init__(self, machine)
        finally:
            test_app.APP = real


def listening_pid(port):
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "(Get-NetTCPConnection -LocalPort %d -State Listen -ErrorAction SilentlyContinue).OwningProcess" % port],
                       capture_output=True, timeout=60)
    found = [int(x) for x in r.stdout.decode("ascii", "replace").split() if x.isdigit()]
    return found[0] if found else 0


def ping(port):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        c.request("GET", "/api/ping", headers={"Host": "127.0.0.1:%d" % port})
        return json.loads(c.getresponse().read().decode("utf-8"))
    finally:
        c.close()


class FromThePage(WithStandIn):
    """The two requests of the Settings page, put to a copy of the program."""

    def setUp(self):
        WithStandIn.setUp(self)
        self.p = syn.copy_of(os.path.join(self.tmp, "study"), "anonymised", quiet=True)
        self.s = None

    def tearDown(self):
        if self.s is not None and self.s.proc.poll() is None:
            self.s.stop()
        WithStandIn.tearDown(self)

    def serve(self):
        self.s = Copy(self.program, self.p["machine"])
        return self.s

    def test_1_nothing_is_asked_until_the_link_is_pressed_and_then_only_what_the_page_may_ask(self):
        s = self.serve()
        u = s.get("/api/update")
        self.assertEqual((u["have"], u["state"], u["found"], u["last"]), (OLD, "idle", None, None))
        s.get("/api/projects")
        time.sleep(1.5)
        self.assertEqual(self.gh.asked, [])                          # started, looked at, and GitHub not asked
        status, _h, body = s.raw("POST", "/api/update/go", {}, {"X-Qualcite": "1", "X-Qualcite-Key": s.key})
        self.assertEqual(status, 400)                                # no update before a check found one
        self.assertIn("Check for the latest version first", body.decode("utf-8"))
        u = s.post("/api/update/check", {"latest": "99.0.0", "address": "http://192.0.2.9/", "path": "C:\\Windows",
                                         "version": "0.0.1", "notes": "https://example.com/"})
        self.assertEqual(u["found"], {"have": OLD, "latest": NEW, "newer": True,
                                      "notes": "https://github.com/adamjohntaylor/qualcite/releases/tag/v" + NEW})
        self.assertEqual(len(self.gh.asked), 1)
        self.assertNotIn("99.0.0", json.dumps(self.gh.asked))
        self.assertEqual(s.get("/api/update")["found"], u["found"])  # looking again asks nobody
        self.assertEqual(len(self.gh.asked), 1)
        # as every request since 6.4.0: this computer, the key, the header on a write
        for path, method in (("/api/update", "GET"), ("/api/update/check", "POST"), ("/api/update/go", "POST")):
            head = {"X-Qualcite": "1"} if method == "POST" else {}
            self.assertEqual(s.raw(method, path, {} if method == "POST" else None, head)[0], 403, path)
            self.assertEqual(s.raw(method, path, {} if method == "POST" else None, dict(head, **{"X-Qualcite-Key": s.key}),
                                   host="evil.example:%d" % s.port)[0], 403, path)
        self.assertEqual(s.raw("POST", "/api/update/check", {}, {"X-Qualcite-Key": s.key})[0], 403)
        self.assertEqual(s.raw("GET", "/api/update/check", None, {"X-Qualcite-Key": s.key})[0], 404)
        status, head, _b = s.raw("GET", "/api/update", None, {"X-Qualcite-Key": s.key})
        self.assertIn("Content-Security-Policy", head)
        self.assertNotIn("Set-Cookie", head)
        self.assertEqual(len(self.gh.asked), 1)

    def test_2_the_latest_version_and_github_not_reached(self):
        s = self.serve()
        self.gh.version = OLD
        u = s.post("/api/update/check")
        self.assertEqual((u["found"]["newer"], u["found"]["latest"]), (False, OLD))
        self.gh.mode = "limited"
        u = s.post("/api/update/check")
        self.assertIsNone(u["found"])
        self.assertIn("limiting how often", u["could_not"])
        self.gh.stop()
        self.gh = Github()
        began = time.time()
        u = s.post("/api/update/check")
        self.assertIn("could not be reached", u["could_not"])
        self.assertLess(time.time() - began, 15)
        self.assertEqual(s.get("/api/projects")["version"], OLD)     # and the rest goes on working

    def test_3_no_update_while_gatehouse_is_open_or_work_is_under_way(self):
        pid = model.Project(self.p["root"]).id
        old = os.environ.get("QUALCITE_GATEHOUSE_SETTINGS")
        os.environ["QUALCITE_GATEHOUSE_SETTINGS"] = os.path.join(self.tmp, "gate-settings")     # never the real one
        before = snapshot(self.program, but=())
        try:
            s = self.serve()
            self.assertTrue(s.post("/api/update/check")["found"]["newer"])
            self.assertTrue(s.post("/api/p/%s/gatehouse/start" % pid)["running"])
            end = time.time() + 60
            while True:                                              # (the project was just opened: its .qdpx file is
                status, _h, body = s.raw("POST", "/api/update/go", {}, {"X-Qualcite": "1", "X-Qualcite-Key": s.key})
                said = json.loads(body.decode("utf-8"))["error"]     # brought up to date first, which also stops one)
                self.assertEqual(status, 400)
                if ".qdpx" not in said or time.time() > end:
                    break
                time.sleep(0.5)
            self.assertIn("Gatehouse is open. Stop Gatehouse first", said)
            s.post("/api/p/%s/gatehouse/stop" % pid)
        finally:
            os.environ.pop("QUALCITE_GATEHOUSE_SETTINGS", None) if old is None else \
                os.environ.__setitem__("QUALCITE_GATEHOUSE_SETTINGS", old)
        self.assertEqual(s.get("/api/update")["state"], "idle")
        after = snapshot(self.program, but=())
        self.assertEqual({k: v for k, v in after.items() if not k.startswith("config/")},
                         {k: v for k, v in before.items() if not k.startswith("config/")})
        self.assertEqual(len(self.gh.asked), 1)                      # the check; the refused update asked nothing

    def test_4_each_kind_of_work_stops_an_update_with_words_that_say_what_to_finish(self):
        import qualcite
        self.assertEqual(qualcite.update_blocked(1), "", "close every Qualcite and site on this computer for this check")
        for kind, words in ((qualcite.DRAFTING, "being drafted"), (qualcite.RUNNING, "being built"),
                            (qualcite.LOOKING, "being checked"), (qualcite.BUNDLING, "package is being written")):
            kind.jobs["a-check"] = {"running": True}
            try:
                self.assertIn(words, qualcite.update_blocked(1))
                self.assertTrue(qualcite.busy())
                with self.assertRaises(ValueError):
                    qualcite.update_go(type("H", (), {"server_port": 1})())
            finally:
                del kind.jobs["a-check"]
        qualcite.IN_HAND["n"] += 2                                   # this request, and another change in hand
        try:
            self.assertIn("in the middle of something", qualcite.update_blocked(1, own=1))
        finally:
            qualcite.IN_HAND["n"] -= 2
        self.assertEqual(qualcite.update_blocked(1), "")
        self.assertFalse(qualcite.busy())

    def test_5_an_open_site_or_another_qualcite_stops_an_update(self):
        import entry
        import qualcite
        other = self.serve()                                         # another Qualcite, on its own port
        self.assertEqual(qualcite.update_blocked(other.port), "")    # itself does not count
        self.assertIn("Another Qualcite is running", qualcite.update_blocked(1))
        other.stop()
        self.s = None
        entry.drop_word("qualcite", other.port)
        self.assertEqual(qualcite.update_blocked(1), "")
        built = Copy(self.program, self.p["machine"])
        try:
            pid = model.Project(self.p["root"]).id
            site = built.site(pid)                                   # the project's site, open in its own program
            self.assertIn("A site Qualcite built is open", qualcite.update_blocked(1))
            site.stop()
            entry.drop_word("site", site.port)
            built.sites.clear()
        finally:
            built.stop()
            entry.drop_word("qualcite", built.port)
        self.assertEqual(qualcite.update_blocked(1), "")

    @unittest.skipUnless(os.name == "nt", "the whole update is made on Windows")
    def test_6_the_whole_update_from_the_second_press_to_the_new_version_running(self):
        """Pressed twice: made ready, Qualcite ends, the copy of the updater puts the new version
        in place and starts it. (Qualcite.cmd of the new version is, here, one that starts it
        with no window on a port of the check's choosing.)"""
        port = test_app.free_port()

        def launcher(folder, files):
            line = ("powershell -NoProfile -Command \"Start-Process -WindowStyle Hidden -FilePath '%s' -ArgumentList "
                    "'-B','app\\qualcite.py','--machine','%s','serve','--port','%d'\"" % (sys.executable, self.p["machine"], port))
            with open(os.path.join(folder, "Qualcite.cmd"), "w", encoding="ascii", newline="") as f:
                f.write("@echo off\r\ncd /d \"%~dp0\"\r\n" + line + "\r\n")
            new_only(folder, files)
        folder = os.path.join(self.tmp, "new-release")
        self.gh.zipped = zip_of(folder, NEW, release_tree(folder, NEW, launcher))
        config = {k: v for k, v in snapshot(self.program, but=()).items() if k.startswith("config/")}
        s = self.serve()
        self.assertTrue(s.post("/api/update/check")["found"]["newer"])
        u = s.post("/api/update/go", {"version": "0.0.1", "to": "C:\\Windows"})
        self.assertEqual(u["state"], "fetching")
        steps, end = set(), time.time() + 60
        while time.time() < end and s.proc.poll() is None:
            try:
                u = s.get("/api/update")
            except (OSError, AssertionError):
                break
            steps.add(u["step"])
            self.assertEqual(u["error"], "")
            time.sleep(0.05)
        self.assertEqual(s.proc.wait(30), 0)                         # Qualcite ended by itself
        s.proc.stdout.close()
        self.assertIn("closing", steps)
        new_pid, end, said = 0, time.time() + 90, {}
        try:
            while time.time() < end:
                try:
                    said = ping(port)
                    break
                except OSError:
                    time.sleep(0.5)
            self.assertEqual((said.get("app"), said.get("version")), ("Qualcite", NEW))
            new_pid = listening_pid(port)
            end = time.time() + 30
            last = None
            while time.time() < end and not last:
                last = upd.read_json(os.path.join(self.program, "updates", "last.json"))
                time.sleep(0.3)
            self.assertEqual((last["ok"], last["from"], last["to"]), (True, OLD, NEW))
            after = snapshot(self.program, but=())
            self.assertEqual({k: v for k, v in after.items() if k.startswith("config/")}, config)
            self.assertEqual(upd.version_in(self.program), NEW)
            self.assertIn("app/fresh/new_only.py", after)
            self.assertNotIn("app/old_only.py", after)
            self.assertNotIn("updates/unfinished.txt", after)
        finally:
            for pid in (new_pid or listening_pid(port), ):
                if pid:
                    try:
                        os.kill(pid, 9)
                    except OSError:
                        pass
            time.sleep(1)


if __name__ == "__main__":
    unittest.main()
