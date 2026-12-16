#!/usr/bin/env python3
"""The Gatehouse, step 1 of five: the wall (docs/DESIGN.md section 18; Adam, 2026-12-16).

The Gatehouse (the folder `gatehouse`) is a program of its own and the one part of Qualcite
that may reach an outside AI. These checks hold what keeps it apart:

    TheOneAddress        the rule on the address, in gatehouse/outside.py
    TheSettingsAndTheKey where the key is kept, and that it is never given back
    TheWall              every file opening outside its folders refused, and every address
                         but the set one, tried from inside (tests/gatehouse_probe.py)
    TheProgram           the Gatehouse itself, started as it is in use, against a stand-in
                         for the provider (tests/fake_provider.py): no check makes a paid call
    ApartFromTheApp      nothing shared with the app, read from the code
    FromTheWorkflowPage  started and stopped by the main program, on the invented study

    python -B -m unittest tests.test_gatehouse
"""
import ast
import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("app", "tools", "tests", "gatehouse"):
    sys.path.insert(0, os.path.join(ROOT, sub))

import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
import outside                          # noqa: E402   (the Gatehouse's)
import settings as gate_settings        # noqa: E402   (the Gatehouse's)
import wall                             # noqa: E402   (the Gatehouse's; never put up in this process)
import gatehousedoor                     # noqa: E402   (the app's)
from fake_provider import Provider      # noqa: E402
from test_app import Server, leaks_in   # noqa: E402

GATE = os.path.join(ROOT, "gatehouse", "gatehouse.py")
ENV = gate_settings.ENV
A_KEY = "sk-test-" + "k9" * 20          # invented; the stand-in is told the same one


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def a_project(tmp, interviews=2):
    """A project folder as the Gatehouse sees one: an AI export, other files it must not
    touch, and beside it a locked store and a machine file it must never read."""
    root = os.path.join(tmp, "research", "Study")
    os.makedirs(os.path.join(root, "ai_export", "turns"))
    os.makedirs(os.path.join(root, "records"))
    for i in range(interviews):
        with open(os.path.join(root, "ai_export", "turns", "P%d.txt" % (i + 1)), "w", encoding="utf-8") as f:
            f.write("SOURCE P%d\n\n#1 00:00:02 P P%d: an invented turn\n" % (i + 1, i + 1))
    with open(os.path.join(root, "ai_export", "codebook.md"), "w", encoding="utf-8") as f:
        f.write("# Existing codebook\n\n(no codes yet)\n")
    with open(os.path.join(root, "records", "sources.json"), "w", encoding="utf-8") as f:
        f.write("{}")
    locked = os.path.join(tmp, "OneDrive", "Qualcite-locked", "Study")
    os.makedirs(locked)
    with open(os.path.join(locked, "Anonymisation_Table.txt"), "w", encoding="utf-8") as f:
        f.write("Dorothea Pemberton = P1\n")
    os.makedirs(os.path.join(tmp, "config"))
    with open(os.path.join(tmp, "config", "projects.json"), "w", encoding="utf-8") as f:
        f.write("{}")
    return {"root": root, "export": os.path.join(root, "ai_export"), "own": os.path.join(root, "gatehouse"),
            "locked": locked, "machine": os.path.join(tmp, "config", "projects.json"),
            "place": os.path.join(tmp, "this-computer", "Qualcite-gatehouse")}


def digest_of(folder):
    h = hashlib.sha256()
    for d, dirs, files in os.walk(folder):
        dirs.sort()
        for name in sorted(files):
            h.update(os.path.relpath(os.path.join(d, name), folder).encode("utf-8"))
            with open(os.path.join(d, name), "rb") as f:
                h.update(f.read())
    return h.hexdigest()


class Gate:
    """The Gatehouse, started as the main program starts it."""

    def __init__(self, p, export=None, own=None, place=None, port=None):
        env = dict(os.environ)
        env[ENV] = place or p["place"]
        self.proc = subprocess.Popen([sys.executable, "-B", GATE, "--export", export or p["export"],
                                      "--own", own or p["own"], "--stay", "--port", str(port or free_port())],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.line = self.proc.stdout.readline().decode("utf-8").strip()
        self.port = int(self.line.split()[1]) if self.line.startswith("listening ") else 0
        self.key = ""
        if self.port:
            status, body = self.raw("GET", "/")
            self.key = re.search(r'name="qualcite-key" content="([^"]+)"', body).group(1)

    def raw(self, method, path, body=None, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": host or "127.0.0.1:%d" % self.port}
        h.update(headers or {})
        c.request(method, path, body=json.dumps(body).encode("utf-8") if body is not None else None, headers=h)
        r = c.getresponse()
        out = (r.status, r.read().decode("utf-8"))
        c.close()
        return out

    def get(self, path):
        status, body = self.raw("GET", path, headers={"X-Qualcite-Key": self.key})
        return status, json.loads(body)

    def post(self, path, d=None):
        status, body = self.raw("POST", path, d or {}, {"X-Qualcite-Key": self.key, "X-Qualcite": "1"})
        return status, json.loads(body)

    def stop(self):
        """Close its input, as the main program does; returns (exit code, all it printed)."""
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            code = self.proc.wait(15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            code = "killed"
        printed = self.line + self.proc.stdout.read().decode("utf-8") + self.proc.stderr.read().decode("utf-8")
        self.proc.stdout.close()
        self.proc.stderr.close()
        return code, printed


class Watched:
    """Every address a socket of this process connects to, while in use."""

    def __enter__(self):
        self.seen, self.real = [], socket.socket.connect
        seen, real = self.seen, self.real

        def connect(sock, address):
            seen.append(address[0])
            return real(sock, address)
        socket.socket.connect = connect
        return self

    def __exit__(self, *a):
        socket.socket.connect = self.real


class TheOneAddress(unittest.TestCase):
    longMessage = False

    def test_1_an_address_is_https_and_a_host_and_nothing_more(self):
        for url in ("http://api.anthropic.com", "http://example.com:8080", "ftp://api.anthropic.com", "", "api.anthropic.com",
                    "https://", "https://user:pw@api.anthropic.com", "https://api.anthropic.com/v1", "https://api.anthropic.com?x=1",
                    "https://api.anthropic.com/#x", "http://127.0.0.1.example.com", "http://127.0.0.1@example.com",
                    "https://api.anthropic.com:notaport", "file:///C:/x"):
            with self.assertRaises(outside.Refused, msg=url):
                outside.one_address(url)
            with self.assertRaises(outside.Refused, msg=url):
                outside.Outside("anthropic", url, A_KEY)
        self.assertEqual(outside.one_address("https://api.anthropic.com"), ("https", "api.anthropic.com", 443))
        self.assertEqual(outside.one_address(" https://API.Anthropic.com/ "), ("https", "api.anthropic.com", 443))
        self.assertEqual(outside.one_address("http://127.0.0.1:9000"), ("http", "127.0.0.1", 9000))   # the stand-in only
        self.assertEqual(outside.tidy_address("https://api.anthropic.com:443/"), "https://api.anthropic.com")
        self.assertEqual(outside.PROVIDERS["anthropic"]["address"], "https://api.anthropic.com")
        with self.assertRaises(outside.Refused):
            outside.Outside("someone-else", "https://api.anthropic.com", A_KEY)

    def test_2_a_redirect_is_refused_and_not_followed(self):
        fake = Provider("redirect", key=A_KEY)
        try:
            with Watched() as w:
                with self.assertRaises(outside.Refused) as c:
                    outside.Outside("anthropic", fake.url, A_KEY).models()
            self.assertIn("redirect", str(c.exception))
            self.assertEqual(len(fake.asked), 1)
            self.assertEqual(set(w.seen), {"127.0.0.1"})
        finally:
            fake.stop()

    def test_3_no_proxy_is_used_and_no_socket_goes_anywhere_else(self):
        fake = Provider(key=A_KEY)
        names = ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy", "NO_PROXY", "no_proxy")
        old = {k: os.environ.get(k) for k in names}
        for k in names[:6]:
            os.environ[k] = "http://192.0.2.7:3128"
        os.environ.pop("NO_PROXY", None)
        os.environ.pop("no_proxy", None)
        try:
            with Watched() as w:
                ids = outside.Outside("anthropic", fake.url, A_KEY).models()
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
            fake.stop()
        self.assertEqual(len(ids), 4)
        self.assertEqual(set(w.seen), {"127.0.0.1"})

    def test_4_the_key_goes_in_one_header_and_is_in_no_message(self):
        fake = Provider(key=A_KEY)
        try:
            outside.Outside("anthropic", fake.url, A_KEY).models()
            asked = fake.asked[0]
            self.assertEqual((asked["method"], asked["path"].split("?")[0], asked["body"]), ("GET", "/v1/models", ""))
            self.assertEqual(asked["headers"]["authorization"], "Bearer " + A_KEY)
            self.assertEqual(asked["headers"]["anthropic-version"], "2026-10-21")
            self.assertEqual([k for k, v in asked["headers"].items() if A_KEY in v], ["authorization"])
            self.assertNotIn(A_KEY, asked["path"])
            wrong = "sk-test-wrong-" + "z" * 20
            with self.assertRaises(outside.Refused) as c:
                outside.Outside("anthropic", fake.url, wrong).models()
            self.assertIn("did not accept the API key", str(c.exception))
            self.assertNotIn(wrong, str(c.exception))
            fake.mode = "down"
            with self.assertRaises(outside.Refused) as c:
                outside.Outside("anthropic", fake.url, A_KEY).models()
            self.assertIn("500", str(c.exception))
            self.assertNotIn(A_KEY, str(c.exception))
        finally:
            fake.stop()

    def test_5_without_a_key_nothing_is_sent(self):
        fake = Provider(key=A_KEY)
        try:
            with Watched() as w:
                with self.assertRaises(outside.Refused) as c:
                    outside.Outside("anthropic", fake.url, "").models()
            self.assertIn("No API key", str(c.exception))
            self.assertEqual((fake.asked, w.seen), ([], []))
        finally:
            fake.stop()

    def test_6_nobody_answering_is_said_plainly(self):
        with self.assertRaises(outside.Refused) as c:
            outside.Outside("anthropic", "http://127.0.0.1:%d" % free_port(), A_KEY, timeout=5).models()
        self.assertIn("No answer from 127.0.0.1", str(c.exception))
        self.assertNotIn(A_KEY, str(c.exception))


class TheSettingsAndTheKey(unittest.TestCase):
    longMessage = False

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-gate-")
        self.place = os.path.join(self.tmp, "place")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_1_the_settings_start_at_the_provider_and_keep_only_what_passes(self):
        s = gate_settings.Settings(self.place)
        self.assertEqual((s.provider, s.address, s.model), ("anthropic", "https://api.anthropic.com", "claude-opus-5-5"))
        self.assertFalse(os.path.exists(self.place))                 # reading makes nothing
        for bad in (("nobody", s.address, s.model), ("anthropic", "http://example.com", s.model),
                    ("anthropic", s.address, "a model with spaces"), ("anthropic", s.address, "")):
            with self.assertRaises(gate_settings.NotKept, msg=str(bad)):
                s.set(*bad)
        self.assertEqual((s.address, s.model), ("https://api.anthropic.com", "claude-opus-5-5"))
        self.assertFalse(os.path.exists(s.file))
        s.set("anthropic", "https://api.anthropic.com/", "claude-sonnet-5-5")
        again = gate_settings.Settings(self.place)
        self.assertEqual((again.address, again.model), ("https://api.anthropic.com", "claude-sonnet-5-5"))
        with open(s.file, "w", encoding="utf-8") as f:                # a file changed by hand to an address not allowed
            json.dump({"provider": "anthropic", "address": "http://example.com", "model": "x"}, f)
        self.assertEqual(gate_settings.Settings(self.place).address, "https://api.anthropic.com")

    def test_2_the_key_is_kept_in_one_file_and_can_be_forgotten(self):
        s = gate_settings.Settings(self.place)
        self.assertFalse(s.has_key())
        for bad in ("", "short", "two words in it " + "x" * 20, "x" * 500, "line\nbreak" + "x" * 20):
            with self.assertRaises(gate_settings.NotKept, msg=bad):
                s.set_key(bad)
        self.assertFalse(os.path.exists(s.key_file))
        s.set_key("  " + A_KEY + "\n")
        self.assertTrue(s.has_key())
        with open(s.key_file, encoding="utf-8") as f:
            self.assertEqual(f.read(), A_KEY + "\n")                 # the key and nothing else
        self.assertEqual(sorted(os.listdir(self.place)), ["key.txt"])
        s.set("anthropic", s.address, s.model)
        with open(s.file, encoding="utf-8") as f:
            self.assertNotIn(A_KEY, f.read())                        # the settings file never holds the key
        s.forget_key()
        self.assertFalse(s.has_key())
        s.forget_key()                                               # nothing to forget is not an error

    def test_3_the_place_is_outside_the_program_the_project_and_onedrive(self):
        project = os.path.join(self.tmp, "research", "Study")
        os.makedirs(project)
        keep_out = (ROOT, project)
        for bad in (os.path.join(ROOT, "config"), os.path.join(ROOT, "gatehouse", "settings"), ROOT,
                    os.path.join(project, "gatehouse"), project, self.tmp, os.path.dirname(ROOT)):
            with self.assertRaises(gate_settings.NotKept, msg=bad):
                gate_settings.check_place(bad, keep_out)
        gate_settings.check_place(self.place, keep_out)
        old = os.environ.get("OneDrive")
        os.environ["OneDrive"] = os.path.join(self.tmp, "OneDrive")
        try:
            with self.assertRaises(gate_settings.NotKept):
                gate_settings.check_place(os.path.join(self.tmp, "OneDrive", "Qualcite-gatehouse"), keep_out)
        finally:
            os.environ.pop("OneDrive", None) if old is None else os.environ.__setitem__("OneDrive", old)
        old = os.environ.pop(ENV, None)
        try:
            usual = gate_settings.folder()
        finally:
            if old is not None:
                os.environ[ENV] = old
        self.assertEqual(os.path.basename(usual).lower(), "qualcite-gatehouse")
        gate_settings.check_place(usual, (ROOT, ))                   # where it is kept in use is outside the program


class TheWall(unittest.TestCase):
    """Tried from the inside, in a process of its own (tests/gatehouse_probe.py)."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-wall-")
        cls.p = a_project(cls.tmp)
        os.makedirs(cls.p["own"])
        os.makedirs(cls.p["place"])
        cls.fake = Provider(key=A_KEY)
        cls.other = Provider(key=A_KEY)                              # another program listening on this computer
        cls.before = digest_of(cls.p["export"]), digest_of(cls.p["locked"])
        spec = {"export": cls.p["export"], "own": cls.p["own"], "place": cls.p["place"],
                "export_file": os.path.join(cls.p["export"], "turns", "P1.txt"),
                "locked_file": os.path.join(cls.p["locked"], "Anonymisation_Table.txt"),
                "machine_file": cls.p["machine"], "project_file": os.path.join(cls.p["root"], "records", "sources.json"),
                "host": "127.0.0.1", "port": cls.fake.port, "other_port": cls.other.port}
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "tests", "gatehouse_probe.py"), json.dumps(spec)],
                           capture_output=True, text=True, timeout=120)
        cls.said = r.stdout + r.stderr
        try:
            cls.out = json.loads(r.stdout)
        except ValueError:
            cls.out = {}

    @classmethod
    def tearDownClass(cls):
        cls.fake.stop()
        cls.other.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_1_what_the_gatehouse_does_is_not_stopped(self):
        allowed = {k: v for k, v in self.out.items() if k.startswith("allowed: ")}
        self.assertEqual(len(allowed), 11, self.said)
        self.assertEqual({k: v for k, v in allowed.items() if v != "done"}, {})

    def test_2_everything_else_is_refused(self):
        refused = {k: v for k, v in self.out.items() if k.startswith("refused: ")}
        self.assertEqual(len(refused), 21, self.said)
        self.assertEqual({k: v for k, v in refused.items() if v != "refused"}, {})
        self.assertEqual(self.out["counted"], 21)                    # each refusal counted once, and nothing else

    def test_3_nothing_it_was_refused_happened(self):
        self.assertEqual((digest_of(self.p["export"]), digest_of(self.p["locked"])), self.before)
        self.assertEqual(sorted(os.listdir(self.p["root"])), ["ai_export", "gatehouse", "records"])
        self.assertEqual(sorted(os.listdir(self.p["own"])), ["dialogues", "kept.txt.2"])
        self.assertEqual(self.other.asked, [])                       # the other program heard nothing
        self.assertEqual(self.fake.asked, [])                        # a bare connection: nothing was said


class TheProgram(unittest.TestCase):
    """The Gatehouse itself, as it is started in use, against the stand-in for the provider."""
    longMessage = False

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-gate-run-")
        self.p = a_project(self.tmp)
        self.fake = Provider(key=A_KEY)
        self.gates = []

    def tearDown(self):
        for s in self.gates:
            if s.proc.poll() is None:
                s.stop()
        self.fake.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def gate(self, **k):
        s = Gate(self.p, **k)
        self.gates.append(s)
        return s

    def test_1_it_answers_this_computer_and_its_own_page_only(self):
        s = self.gate()
        self.assertTrue(s.port, s.line)
        self.assertEqual(s.raw("GET", "/api/ping")[0], 200)
        self.assertIn("Gatehouse", s.raw("GET", "/api/ping")[1])
        self.assertEqual(s.raw("GET", "/", host="example.com")[0], 403)                 # asked for under another name
        self.assertEqual(s.raw("GET", "/api/state")[0], 403)                            # no key
        self.assertEqual(s.raw("GET", "/api/state", headers={"X-Qualcite-Key": "x" * 32})[0], 403)
        self.assertEqual(s.raw("POST", "/api/key", {"key": A_KEY}, {"X-Qualcite-Key": s.key})[0], 403)   # a form from another site
        self.assertEqual(s.raw("POST", "/api/key", {"key": A_KEY}, {"X-Qualcite": "1"})[0], 403)
        self.assertFalse(os.path.exists(os.path.join(self.p["place"], "key.txt")))
        for path in ("/ui/gate.js", "/ui/gate.css"):
            self.assertEqual(s.raw("GET", path)[0], 200)
        for path in ("/ui/../gatehouse.py", "/ui/..%2Fsettings.py", "/gatehouse.py", "/ui/index.html", "/api/nothing"):
            self.assertIn(s.raw("GET", path, headers={"X-Qualcite-Key": s.key})[0], (403, 404), path)
        status, d = s.get("/api/state")
        self.assertEqual((status, d["version"], d["provider"], d["address"], d["has_key"], d["refused"]),
                         (200, model.VERSION, "anthropic", "https://api.anthropic.com", False, 0))
        self.assertEqual(d["seen"]["interviews"], 2)
        self.assertTrue(d["seen"]["codebook"])
        self.assertEqual(d["seen"]["kept"], 0)
        self.assertEqual(d["kept_in"], self.p["place"])
        page = s.raw("GET", "/")[1] + s.raw("GET", "/ui/gate.js")[1] + s.raw("GET", "/ui/gate.css")[1]
        self.assertEqual(re.findall(r"""(?:src|href)=["'](?:https?:)?//""", page), [])   # nothing fetched from elsewhere
        self.assertNotIn("@import", page)

    def test_2_the_key_is_typed_kept_outside_the_project_and_never_given_back(self):
        s = self.gate()
        before = digest_of(self.p["export"]), digest_of(self.p["locked"])
        status, d = s.post("/api/settings", {"provider": "anthropic", "address": "http://example.com", "model": "claude-opus-5-5"})
        self.assertEqual(status, 400)
        self.assertIn("https://", d["error"])
        status, d = s.post("/api/check")
        self.assertEqual(status, 400)
        self.assertIn("No API key", d["error"])
        self.assertEqual(s.post("/api/key", {"key": "not a key"})[0], 400)
        said = [s.post("/api/settings", {"provider": "anthropic", "address": self.fake.url, "model": "claude-opus-5-5"}),
                s.post("/api/key", {"key": A_KEY})]
        self.assertEqual([x[0] for x in said], [200, 200])
        self.assertTrue(said[1][1]["has_key"])
        said.append(s.post("/api/check"))
        self.assertEqual(said[2], (200, {"ok": True, "models": 4, "has_model": True}))
        said.append(s.post("/api/settings", {"provider": "anthropic", "address": self.fake.url, "model": "claude-of-my-own"}))
        said.append(s.post("/api/check"))
        self.assertEqual(said[4][1]["has_model"], False)
        said.append(s.get("/api/state"))
        self.assertEqual(said[5][1]["refused"], 0)                   # the wall stopped nothing the Gatehouse does
        # what the provider was sent: the list of models was asked for twice, with the key, and nothing else
        self.assertEqual([(a["method"], a["path"].split("?")[0], a["body"]) for a in self.fake.asked],
                         [("GET", "/v1/models", "")] * 2)
        self.assertEqual({a["headers"]["authorization"] for a in self.fake.asked}, {"Bearer " + A_KEY})
        code, printed = s.stop()
        self.assertEqual(code, 0)
        # the key: in its one file, and nowhere it could be read from
        self.assertNotIn(A_KEY, json.dumps(said))
        self.assertNotIn(A_KEY, printed)
        with open(os.path.join(self.p["place"], "key.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), A_KEY + "\n")
        self.assertEqual(sorted(os.listdir(self.p["place"])), ["key.txt", "settings.json"])
        self.assertEqual(leaks_in(self.p["root"], [A_KEY]), [])
        self.assertEqual(leaks_in(os.path.join(ROOT, "gatehouse"), [A_KEY]), [])
        # the project: its AI export and the locked store as they were; the Gatehouse's folder holds its note only
        self.assertEqual((digest_of(self.p["export"]), digest_of(self.p["locked"])), before)
        self.assertEqual(sorted(os.listdir(self.p["root"])), ["ai_export", "gatehouse", "records"])
        self.assertEqual(os.listdir(self.p["own"]), ["README.txt"])
        # a key forgotten is gone, and the page is told so
        s2 = self.gate()
        self.assertTrue(s2.get("/api/state")[1]["has_key"])
        self.assertEqual(s2.get("/api/state")[1]["address"], self.fake.url)          # the settings were kept
        self.assertFalse(s2.post("/api/key/forget")[1]["has_key"])
        self.assertFalse(os.path.exists(os.path.join(self.p["place"], "key.txt")))

    def test_3_a_changed_address_is_the_only_one_reached(self):
        s, second = self.gate(), Provider(key=A_KEY)
        try:
            s.post("/api/key", {"key": A_KEY})
            s.post("/api/settings", {"provider": "anthropic", "address": self.fake.url, "model": "claude-opus-5-5"})
            self.assertEqual(s.post("/api/check")[0], 200)
            s.post("/api/settings", {"provider": "anthropic", "address": second.url, "model": "claude-opus-5-5"})
            self.assertEqual(s.post("/api/check")[0], 200)
            self.assertEqual((len(self.fake.asked), len(second.asked)), (1, 1))
            second.mode = "redirect"                                 # the provider points elsewhere: not followed
            status, d = s.post("/api/check")
            self.assertEqual(status, 400)
            self.assertIn("redirect", d["error"])
            self.assertEqual((len(self.fake.asked), len(second.asked)), (1, 2))
        finally:
            second.stop()

    def test_4_it_starts_only_for_a_projects_two_folders_with_its_settings_outside(self):
        other = os.path.join(self.tmp, "research", "Other")
        os.makedirs(os.path.join(other, "ai_export"))
        for k in ({"own": os.path.join(self.p["root"], "records")},                     # not the Gatehouse's folder
                  {"export": self.p["locked"]},                                          # not an AI export
                  {"export": os.path.join(self.p["root"], "records")},
                  {"export": os.path.join(other, "ai_export")},                          # another project's
                  {"own": os.path.join(self.tmp, "research", "Gone", "gatehouse"),
                   "export": os.path.join(self.tmp, "research", "Gone", "ai_export")},  # no such project
                  {"place": os.path.join(self.p["root"], "gatehouse", "settings")},       # the key inside the project
                  {"place": os.path.join(ROOT, "config", "gatehouse")}):                  # the key inside the program
            s = self.gate(**k)
            self.assertEqual(s.port, 0, str(k))
            self.assertTrue(s.line.startswith("not started: "), s.line)
            self.assertEqual(s.proc.wait(15), 2)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "config", "gatehouse")))
        self.assertEqual(sorted(os.listdir(self.p["root"])), ["ai_export", "records"])   # nothing was made

    def test_6_the_folders_of_3_2_2_are_carried_to_their_new_names_once(self):
        """In 3.2.2 the Gatehouse was the prompt workshop: `workshop` in the project, and its settings
        in `Qualcite-prompt-workshop`. Each is renamed where it is, so a key already typed is not left behind."""
        old_own = os.path.join(self.p["root"], "workshop")
        old_place = os.path.join(os.path.dirname(self.p["place"]), "Qualcite-prompt-workshop")
        os.makedirs(os.path.join(old_own, "dialogues"))
        os.makedirs(old_place)
        with open(os.path.join(old_own, "README.txt"), "w", encoding="utf-8") as f:
            f.write("The prompt workshop's own folder (Qualcite).\n")
        with open(os.path.join(old_place, "key.txt"), "w", encoding="utf-8") as f:
            f.write(A_KEY + "\n")
        with open(os.path.join(old_place, "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"provider": "anthropic", "address": self.fake.url, "model": "claude-sonnet-5-5"}, f)
        s = self.gate()
        self.assertTrue(s.port, s.line)
        d = s.get("/api/state")[1]
        self.assertEqual((d["has_key"], d["address"], d["model"], d["kept_in"], d["refused"]),
                         (True, self.fake.url, "claude-sonnet-5-5", self.p["place"], 0))
        self.assertEqual(s.post("/api/check")[1], {"ok": True, "models": 4, "has_model": True})   # the key came with it
        self.assertEqual(sorted(os.listdir(self.p["root"])), ["ai_export", "gatehouse", "records"])
        self.assertEqual(sorted(os.listdir(self.p["own"])), ["README.txt", "dialogues"])
        with open(os.path.join(self.p["own"], "README.txt"), encoding="utf-8") as f:
            self.assertIn("The Gatehouse's own folder", f.read())                  # its note says its present name
        self.assertEqual(os.listdir(os.path.dirname(self.p["place"])), ["Qualcite-gatehouse"])
        s.stop()
        os.makedirs(old_own)                                                       # an old folder beside a new one is left alone
        s2 = self.gate()
        self.assertTrue(s2.port, s2.line)
        self.assertEqual(sorted(os.listdir(self.p["root"])), ["ai_export", "gatehouse", "records", "workshop"])
        self.assertEqual(os.listdir(old_own), [])

    def test_5_it_stops_when_its_starter_lets_go_and_takes_the_next_port_if_one_is_taken(self):
        port = free_port()
        a = self.gate(port=port)
        b = self.gate(port=port)
        self.assertEqual(a.port, port)
        self.assertTrue(port < b.port < port + 10, b.line)
        for s in (a, b):
            code, printed = s.stop()
            self.assertEqual(code, 0, printed)
            self.assertEqual(printed.strip(), "listening %d" % s.port)       # all it ever printed
            with self.assertRaises(OSError):
                s.raw("GET", "/api/ping")


class ApartFromTheApp(unittest.TestCase):
    """Read from the code: the Gatehouse and the app share nothing."""
    longMessage = False
    OWN = {"wall", "outside", "settings"}

    @staticmethod
    def files(folder):
        out = []
        for d, _dirs, names in os.walk(os.path.join(ROOT, folder)):
            out += [os.path.join(d, n) for n in names if n.endswith(".py")]
        return sorted(out)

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

    def test_1_the_gatehouse_uses_python_and_its_own_three_files_and_nothing_of_the_app(self):
        files = self.files("gatehouse")
        self.assertEqual([os.path.basename(f) for f in files], ["gatehouse.py", "outside.py", "settings.py", "wall.py"])
        app = {os.path.splitext(n)[0] for n in os.listdir(os.path.join(ROOT, "app")) if n.endswith(".py")}
        self.assertEqual(app & self.OWN, set())                      # no name could be taken for the other's
        std = set(sys.stdlib_module_names)
        for f in files:
            got = self.imports(f)
            self.assertEqual(got - std - self.OWN, set(), f)
            self.assertEqual(got & app, set(), f)
            with open(f, "rb") as fh:
                raw = fh.read()
            self.assertEqual(raw.decode("ascii").encode("ascii"), raw, f)            # pure ASCII

    def test_2_one_file_of_the_gatehouse_reaches_out_and_it_makes_two_kinds_of_connection(self):
        users = []
        for f in self.files("gatehouse"):
            with open(f, encoding="utf-8") as fh:
                text = fh.read()
            if re.search(r"import http\.client|urllib\.request|import ssl|import requests|import smtplib|import ftplib", text):
                users.append(os.path.basename(f))
            if os.path.basename(f) != "outside.py":                  # the wall looks the one address up; it connects to nothing
                self.assertEqual(re.findall(r"\.connect\(|create_connection\(|HTTPConnection\(", text), [], f)
            self.assertNotIn("urllib.request", text, f)
            self.assertNotIn("webbrowser", text.replace('"webbrowser.open"', ""), f)
            self.assertNotIn("import subprocess", text, f)
        self.assertEqual(users, ["outside.py"])
        with open(os.path.join(ROOT, "gatehouse", "outside.py"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertEqual(len(re.findall(r"HTTPConnection\(|_Https\(", text)), 3)     # the class, and one use of each kind
        self.assertEqual(len(re.findall(r"create_connection\(", text)), 1)
        self.assertIn("wall.lookup()", text)

    def test_3_what_the_gatehouse_knows_of_the_rest_is_nothing(self):
        """No name of the locked store, the machine file, the table or the site is in its code,
        its comments and the words that say what it is kept from aside."""
        for f in self.files("gatehouse"):
            with open(f, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            docs = {ast.get_docstring(n, clean=False) for n in ast.walk(tree)
                    if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef))}
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value not in docs:
                    low = node.value.lower()
                    for word in ("projects.json", "qualcite-locked", "model-key", "model.json", "anonymisation", ".xlsx",
                                 "locked", "restore", "twin"):
                        self.assertNotIn(word, low, "%s: %r" % (os.path.basename(f), node.value[:60]))

    def test_4_the_app_takes_nothing_from_the_gatehouse_and_its_door_connects_to_nothing(self):
        for f in self.files("app"):
            self.assertEqual(self.imports(f) & (self.OWN | {"gatehouse"}), set(), f)
        with open(os.path.join(ROOT, "app", "gatehousedoor.py"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertEqual(re.findall(r"http\.client|urllib|import socket|import ssl|webbrowser|startfile", text), [])
        self.assertEqual(self.imports(os.path.join(ROOT, "app", "gatehousedoor.py")), {"os", "subprocess", "sys", "threading", "model"})

    def test_5_the_command_names_two_folders_of_the_project_and_no_other_path(self):
        class Project:
            def path(self, *parts):
                return os.path.join(os.sep + "research", "Study", *parts)
        cmd = gatehousedoor.command(Project())
        self.assertEqual(cmd[:3], [sys.executable, "-B", os.path.join(ROOT, "gatehouse", "gatehouse.py")])
        self.assertEqual(cmd[3:], ["--export", os.path.join(os.sep + "research", "Study", "ai_export"),
                                   "--own", os.path.join(os.sep + "research", "Study", "gatehouse"), "--stay"])

    def test_7_the_icon_is_one_drawing_in_both_programs(self):
        """The Gatehouse has its own icon. Its page loads the file; Qualcite's page draws the same
        shapes itself, since the two programs share no file."""
        with open(os.path.join(ROOT, "gatehouse", "ui", "gatehouse.svg"), encoding="utf-8") as f:
            svg = f.read()
        with open(os.path.join(ROOT, "app", "ui", "app.js"), encoding="utf-8") as f:
            page = f.read()
        shapes = re.findall(r' d="([^"]+)"', svg)
        self.assertEqual(len(shapes), 2)
        for d in shapes:
            self.assertIn('d="%s"' % d, page)
        self.assertEqual(re.findall(r"https?://(?!www\.w3\.org/2000/svg)", svg), [])     # nothing fetched from anywhere
        self.assertNotIn("<script", svg)
        with open(os.path.join(ROOT, "gatehouse", "ui", "index.html"), encoding="utf-8") as f:
            index = f.read()
        self.assertIn('<link rel="icon" type="image/svg+xml" href="/ui/gatehouse.svg">', index)
        self.assertIn('src="/ui/gatehouse.svg"', index)

    def test_6_the_two_programs_have_one_version(self):
        with open(GATE, encoding="utf-8") as f:
            self.assertEqual(re.search(r'^VERSION = "([^"]+)"', f.read(), re.M).group(1), model.VERSION)


class FromTheWorkflowPage(unittest.TestCase):
    """Started and stopped by the main program, on the invented study."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-gate-app-")
        cls.p = syn.build(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        cls.place = os.path.join(cls.tmp, "this-computer", "Qualcite-gatehouse")
        cls.old = os.environ.get(ENV)
        os.environ[ENV] = cls.place                                  # the app hands this on; it names no place itself
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id
        cls.P = "/api/p/%s/" % cls.pid

    @classmethod
    def tearDownClass(cls):
        if cls.s.proc.poll() is None:
            cls.s.stop()
        os.environ.pop(ENV, None) if cls.old is None else os.environ.__setitem__(ENV, cls.old)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @staticmethod
    def ping(port):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            c.request("GET", "/api/ping", headers={"Host": "127.0.0.1:%d" % port})
            return json.loads(c.getresponse().read().decode("utf-8"))
        finally:
            c.close()

    def gone(self, port, within=15):
        end = time.time() + within
        while time.time() < end:
            try:
                self.ping(port)
            except OSError:
                return True
            time.sleep(0.2)
        return False

    def test_started_opened_stopped_and_gone_with_qualcite(self):
        s, root = self.s, self.p["root"]
        had = sorted(os.listdir(root))
        self.assertEqual(s.get(self.P + "gatehouse"), {"running": False, "port": 0})
        self.assertNotIn("gatehouse", had)                            # nothing of it until it is started
        w = s.post(self.P + "gatehouse/start")
        self.assertTrue(w["running"] and w["port"] != s.port, w)
        self.assertEqual(self.ping(w["port"]), {"app": "Qualcite Gatehouse", "version": model.VERSION})
        self.assertEqual(s.post(self.P + "gatehouse/start"), w)       # asked twice, there is still one
        self.assertEqual(s.get(self.P + "gatehouse"), w)
        self.assertEqual(sorted(os.listdir(root)), sorted(had + ["gatehouse"]))
        self.assertEqual(os.listdir(os.path.join(root, "gatehouse")), ["README.txt"])
        self.assertEqual(leaks_in(root, syn.LEAKS), [])
        self.assertEqual(os.listdir(self.place), [])                 # its settings folder, made empty, outside the project
        self.assertEqual(s.post(self.P + "gatehouse/stop"), {"running": False, "port": 0})
        self.assertTrue(self.gone(w["port"]))
        self.assertEqual(s.get(self.P + "gatehouse"), {"running": False, "port": 0})
        again = s.post(self.P + "gatehouse/start")
        self.assertTrue(again["running"])
        self.assertEqual(self.ping(again["port"])["app"], "Qualcite Gatehouse")
        s.stop()                                                     # Qualcite goes, however it goes
        self.assertTrue(self.gone(again["port"]))                    # and the Gatehouse goes with it


if __name__ == "__main__":
    unittest.main()
