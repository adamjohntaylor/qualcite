#!/usr/bin/env python3
"""Gatehouse, step 1 of five: the wall (docs/DESIGN-history.md section 18; Adam, 2026-12-16).

Gatehouse (the folder `gatehouse`) is a program of its own and the one part of Qualcite
that may reach an outside AI. These checks hold what keeps it apart:

    TheOneAddress        the rule on the address, in gatehouse/outside.py
    TheSettingsAndTheKey where the key is kept, and that it is never given back
    TheWall              every file opening outside its folders refused, and every address
                         but the set one, tried from inside (tests/gatehouse_probe.py)
    TheProgram           Gatehouse itself, started as it is in use, against a stand-in
                         for the provider (tests/fake_provider.py): no check makes a paid call
    TheDialogue          step 2: the dialogue and Write the prompt, what is sent and what is
                         kept, the holds, and what the provider charged by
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
import outside                          # noqa: E402   (Gatehouse's)
import settings as gate_settings        # noqa: E402   (Gatehouse's)
import wall                             # noqa: E402   (Gatehouse's; never put up in this process)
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
    """A project folder as Gatehouse sees one: an AI export, other files it must not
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
    """Gatehouse, started as the main program starts it."""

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
            # 6.4.0: let in as the main program lets its window in, by a ticket asked for down the pipe
            m = re.search(r'name="qualcite-key" content="([^"]+)"', self.enter()[1])
            self.key = m.group(1) if m else ""

    def ticket(self):
        self.proc.stdin.write(b"ticket\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline().decode("utf-8").strip()
        assert line.startswith("ticket "), line
        return line[7:]

    def enter(self, ticket=None):
        """(status, the page) a browser is given at the address with a ticket: since 6.4.1 it is
        sent on to a landing, as a browser follows it."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request("GET", "/enter?t=" + (self.ticket() if ticket is None else ticket), headers={"Host": "127.0.0.1:%d" % self.port})
        r = c.getresponse()
        status, to, body = r.status, r.getheader("Location") or "", r.read().decode("utf-8")
        c.close()
        if status == 302 and to.startswith("/in/"):
            self.landing = to
            return self.raw("GET", to)
        return status, body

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


def once(place, request, keep_env=None):
    """Gatehouse run once with --settings, as Qualcite's Settings page runs it: (exit code, answer, all printed)."""
    env = dict(os.environ)
    env[ENV] = place
    env.pop("QUALCITE_GATEHOUSE_FROM", None)
    env.update(keep_env or {})
    r = subprocess.run([sys.executable, "-B", GATE, "--settings"], input=(json.dumps(request) + "\n").encode("utf-8"),
                       capture_output=True, env=env, timeout=60)
    printed = (r.stdout + r.stderr).decode("utf-8")
    return r.returncode, json.loads(r.stdout.decode("utf-8").strip().splitlines()[-1]), printed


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

    def test_3_the_place_is_outside_the_program_and_the_project_and_may_be_in_onedrive(self):
        project = os.path.join(self.tmp, "research", "Study")
        os.makedirs(project)
        keep_out = (ROOT, project)
        for bad in (os.path.join(ROOT, "config"), os.path.join(ROOT, "gatehouse", "settings"), ROOT,
                    os.path.join(project, "gatehouse"), project, self.tmp, os.path.dirname(ROOT)):
            with self.assertRaises(gate_settings.NotKept, msg=bad):
                gate_settings.check_place(bad, keep_out)
        gate_settings.check_place(self.place, keep_out)
        gate_settings.check_place(os.path.join(self.tmp, "OneDrive", "Qualcite-gatehouse"), keep_out)  # beside it (3.3.2)
        self.assertEqual(gate_settings.WINDOWS_PLACE, "O:\\Qualcite-gatehouse")                  # Adam, 2026-12-17
        old = os.environ.pop(ENV, None)
        try:
            usual = gate_settings.folder()
        finally:
            if old is not None:
                os.environ[ENV] = old
        self.assertEqual(os.path.basename(usual).lower(), "qualcite-gatehouse")
        if os.name == "nt":
            self.assertEqual(usual, "O:\\Qualcite-gatehouse")
        else:
            gate_settings.check_place(usual, (ROOT, ))               # where it is kept in use is outside the program

    def test_4_the_earlier_place_on_this_computer_is_moved_once(self):
        old = os.path.join(self.tmp, "LocalAppData", "Qualcite-gatehouse")
        os.makedirs(old)
        with open(os.path.join(old, "key.txt"), "w", encoding="utf-8") as f:
            f.write(A_KEY + "\n")
        with open(os.path.join(old, "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"provider": "anthropic", "address": "https://api.anthropic.com", "model": "claude-sonnet-5-5"}, f)
        code, d, printed = once(self.place, {"do": "state"}, {"QUALCITE_GATEHOUSE_FROM": old})
        self.assertEqual((code, d["has_key"], d["model"]), (0, True, "claude-sonnet-5-5"))
        self.assertEqual(os.listdir(old), [])                        # moved, not copied; the folder left where it is
        self.assertEqual(sorted(os.listdir(self.place)), ["key.txt", "settings.json"])
        with open(os.path.join(old, "key.txt"), "w", encoding="utf-8") as f:
            f.write("x" * 30 + "\n")
        once(self.place, {"do": "state"}, {"QUALCITE_GATEHOUSE_FROM": old})
        with open(os.path.join(self.place, "key.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), A_KEY + "\n")                # once only: what is there already is kept
        self.assertNotIn(A_KEY, printed + json.dumps(d))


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
        cls.hard = os.path.join(cls.p["export"], "turns", "also-elsewhere.txt")
        try:                                                         # 6.4.0: a file of the locked store, under a
            os.link(os.path.join(cls.p["locked"], "Anonymisation_Table.txt"), cls.hard)      # second name in the export
        except OSError:
            cls.hard = ""                                            # this disk makes no hard links
        cls.before = digest_of(cls.p["export"]), digest_of(cls.p["locked"])
        spec = {"export": cls.p["export"], "own": cls.p["own"], "place": cls.p["place"], "hard_link": cls.hard,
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
        self.assertEqual(len(allowed), 13, self.said)
        self.assertEqual({k: v for k, v in allowed.items() if v != "done"}, {})

    def test_2_everything_else_is_refused(self):
        refused = {k: v for k, v in self.out.items() if k.startswith("refused: ")}
        n = 24 if self.hard else 23                                  # 6.4.0: and a hard link, where the disk makes them
        self.assertEqual(len(refused), n, self.said)
        self.assertEqual({k: v for k, v in refused.items() if v != "refused"}, {})
        self.assertEqual(self.out["counted"], n)                     # each refusal counted once, and nothing else

    def test_3_nothing_it_was_refused_happened(self):
        self.assertEqual((digest_of(self.p["export"]), digest_of(self.p["locked"])), self.before)
        self.assertEqual(sorted(os.listdir(self.p["root"])), ["ai_export", "gatehouse", "records"])
        self.assertEqual(sorted(os.listdir(self.p["own"])), ["dialogues", "kept.txt.2"])
        self.assertEqual(self.other.asked, [])                       # the other program heard nothing
        self.assertEqual(self.fake.asked, [])                        # a bare connection: nothing was said


class TheProgram(unittest.TestCase):
    """Gatehouse itself, as it is started in use, against the stand-in for the provider."""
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
        self.assertEqual(s.raw("POST", "/api/study", {"text": "x"}, {"X-Qualcite-Key": s.key})[0], 403)   # a form from another site
        self.assertEqual(s.raw("POST", "/api/study", {"text": "x"}, {"X-Qualcite": "1"})[0], 403)
        for path in ("/api/settings", "/api/key", "/api/key/forget", "/api/check"):      # set on Qualcite's Settings page (3.3.2)
            self.assertEqual(s.post(path, {"key": A_KEY})[0], 404, path)
        self.assertFalse(os.path.exists(os.path.join(self.p["place"], "key.txt")))
        for path in ("/ui/gate.js", "/ui/gate.css"):
            self.assertEqual(s.raw("GET", path)[0], 200)
        for path in ("/ui/../gatehouse.py", "/ui/..%2Fsettings.py", "/gatehouse.py", "/ui/index.html", "/api/nothing"):
            self.assertIn(s.raw("GET", path, headers={"X-Qualcite-Key": s.key})[0], (403, 404), path)
        status, d = s.get("/api/state")
        self.assertEqual((status, d["version"], d["provider"], d["address"], d["has_key"], d["refused"]),
                         (200, model.VERSION, "anthropic", "https://api.anthropic.com", False, 0))
        self.assertNotIn("kept_in", d)
        self.assertEqual(d["seen"]["interviews"], 2)
        self.assertTrue(d["seen"]["codebook"])
        self.assertEqual(d["seen"]["kept"], 0)
        page = s.raw("GET", "/")[1] + s.raw("GET", "/ui/gate.js")[1] + s.raw("GET", "/ui/gate.css")[1]
        page = page.replace('href="https://creativecommons.org/licenses/by-nc-sa/4.0/deed.en"', "")   # the footer's licence, a link only
        self.assertEqual(re.findall(r"""(?:src|href)=["'](?:https?:)?//""", page), [])   # nothing fetched from elsewhere
        self.assertNotIn("@import", page)

    def test_2_the_key_is_typed_kept_outside_the_project_and_never_given_back(self):
        """Set as Qualcite's Settings page sets them (3.3.2): Gatehouse run once for each thing asked."""
        place = self.p["place"]
        before = digest_of(self.p["export"]), digest_of(self.p["locked"])
        code, d, _ = once(place, {"do": "save", "provider": "anthropic", "address": "http://example.com", "model": "claude-opus-5-5"})
        self.assertEqual(code, 2)
        self.assertIn("https://", d["error"])
        self.assertIn("No API key", once(place, {"do": "check"})[1]["error"])
        self.assertIn("error", once(place, {"do": "key", "key": "not a key"})[1])
        self.assertIn("error", once(place, {"do": "anything"})[1])
        said = [once(place, {"do": "save", "provider": "anthropic", "address": self.fake.url, "model": "claude-opus-5-5"}),
                once(place, {"do": "key", "key": A_KEY})]
        self.assertEqual([x[0] for x in said], [0, 0])
        self.assertTrue(said[1][1]["has_key"])
        self.assertEqual(said[1][1]["kept_in"], place)
        said.append(once(place, {"do": "check"}))
        self.assertEqual(said[2][1], {"ok": True, "models": 4, "has_model": True, "model": "claude-opus-5-5"})
        s = self.gate()                                              # a running Gatehouse sees what was set
        d = s.get("/api/state")[1]
        self.assertEqual((d["has_key"], d["address"], d["model"]), (True, self.fake.url, "claude-opus-5-5"))
        said.append(once(place, {"do": "save", "provider": "anthropic", "address": self.fake.url, "model": "claude-of-my-own"}))
        self.assertEqual(s.get("/api/state")[1]["model"], "claude-of-my-own")    # read again when the file changed
        said.append(once(place, {"do": "check"}))
        self.assertEqual(said[4][1]["has_model"], False)
        self.assertEqual(s.get("/api/state")[1]["refused"], 0)
        # what the provider was sent: the list of models was asked for twice, with the key, and nothing else
        self.assertEqual([(a["method"], a["path"].split("?")[0], a["body"]) for a in self.fake.asked],
                         [("GET", "/v1/models", "")] * 2)
        self.assertEqual({a["headers"]["authorization"] for a in self.fake.asked}, {"Bearer " + A_KEY})
        code, printed = s.stop()
        self.assertEqual(code, 0)
        # the key: in its one file, and nowhere it could be read from
        self.assertNotIn(A_KEY, json.dumps([x[1] for x in said]) + "".join(x[2] for x in said))
        self.assertNotIn(A_KEY, printed)
        with open(os.path.join(place, "key.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), A_KEY + "\n")
        self.assertEqual(sorted(os.listdir(place)), ["key.txt", "settings.json"])
        self.assertEqual(leaks_in(self.p["root"], [A_KEY]), [])
        self.assertEqual(leaks_in(os.path.join(ROOT, "gatehouse"), [A_KEY]), [])
        # the project: its AI export and the locked store as they were; Gatehouse's folder holds its note only
        self.assertEqual((digest_of(self.p["export"]), digest_of(self.p["locked"])), before)
        self.assertEqual(sorted(os.listdir(self.p["root"])), ["ai_export", "gatehouse", "records"])
        self.assertEqual(os.listdir(self.p["own"]), ["README.txt"])
        # a key forgotten is gone, and the page is told so
        self.assertFalse(once(place, {"do": "forget"})[1]["has_key"])
        self.assertFalse(os.path.exists(os.path.join(place, "key.txt")))
        s2 = self.gate()
        self.assertFalse(s2.get("/api/state")[1]["has_key"])

    def test_3_a_changed_address_is_the_only_one_reached(self):
        place, second = self.p["place"], Provider(key=A_KEY)
        try:
            once(place, {"do": "save", "provider": "anthropic", "address": self.fake.url, "model": "claude-opus-5-5"})
            once(place, {"do": "key", "key": A_KEY})
            self.assertEqual(once(place, {"do": "check"})[0], 0)
            # 6.4.0: the key was typed for the first address. Saving another forgets it, and says so; nothing
            # is sent to the new address until the key is typed again. (Until then, anything that could save
            # an address could have the key sent to it by asking for a check.)
            code, d, _ = once(place, {"do": "save", "provider": "anthropic", "address": second.url, "model": "claude-opus-5-5"})
            self.assertEqual((code, d["has_key"], d["key_forgotten"], d["address"]), (0, False, True, second.url))
            self.assertFalse(os.path.exists(os.path.join(place, "key.txt")))
            code, d, _ = once(place, {"do": "check"})
            self.assertEqual(code, 2)
            self.assertIn("No API key", d["error"])
            self.assertEqual((len(self.fake.asked), len(second.asked)), (1, 0))       # the new address heard nothing
            self.assertNotIn(A_KEY, json.dumps([a.get("headers", {}) for a in second.asked]))
            # the model alone changed: the key stays
            once(place, {"do": "key", "key": A_KEY})
            code, d, _ = once(place, {"do": "save", "provider": "anthropic", "address": second.url, "model": "claude-sonnet-5-5"})
            self.assertEqual((d["has_key"], d["key_forgotten"]), (True, False))
            once(place, {"do": "save", "provider": "anthropic", "address": second.url, "model": "claude-opus-5-5"})
            self.assertEqual(once(place, {"do": "check"})[0], 0)
            self.assertEqual((len(self.fake.asked), len(second.asked)), (1, 1))
            second.mode = "redirect"                                 # the provider points elsewhere: not followed
            code, d, _ = once(place, {"do": "check"})
            self.assertEqual(code, 2)
            self.assertIn("redirect", d["error"])
            self.assertEqual((len(self.fake.asked), len(second.asked)), (1, 2))
        finally:
            second.stop()

    def test_3b_its_page_gives_its_key_only_to_the_window_let_in_by_a_ticket(self):
        """6.4.0. Until then Gatehouse's front page gave its key to anything on this computer that
        asked, and with the key a dialogue could be sent: the researcher's API credit spent."""
        s = self.gate()
        for path in ("/", "/index.html", "/enter", "/enter?t=wrong", "/enter?t=" + s.key):
            for headers in ({}, {"Cookie": "qualcite_gate_%d=x" % s.port}, {"Sec-Fetch-Site": "none"}):
                status, body = s.raw("GET", path, headers=headers)
                self.assertEqual(status, 200)
                self.assertNotIn(s.key, body)
                self.assertIn('name="qualcite-key" content=""', body)
                self.assertIn("click Open Gatehouse", body)              # the page says how it is opened
        self.assertEqual(s.raw("GET", "/api/state")[0], 403)
        ticket = s.ticket()
        status, body = s.enter(ticket)
        self.assertEqual(status, 200)
        self.assertIn(s.key, body)
        self.assertNotIn(ticket, body)
        self.assertEqual(s.get("/api/state")[0], 200)
        # 6.4.1: the ticket's address sent the window on to a landing, which gives the page again for a
        # few seconds (Edge can load the address it is started with twice at once); nothing else does
        self.assertRegex(s.landing, r"^/in/[\w-]{20,}$")
        self.assertIn(s.key, s.raw("GET", s.landing)[1])
        for wrong in ("/in/", "/in/wrong", s.landing + "x"):
            self.assertIn('name="qualcite-key" content=""', s.raw("GET", wrong)[1])
        landing = s.landing
        # used a second time: whoever came first is shut out, and the second is told
        status, body = s.enter(ticket)
        self.assertEqual(status, 403)
        self.assertIn("used the way in before this window did", body)
        self.assertNotIn(s.key, body)
        self.assertEqual(s.get("/api/state")[0], 403)                    # the key given for that ticket opens nothing
        self.assertIn('name="qualcite-key" content=""', s.raw("GET", landing)[1])   # nor does its landing

    def test_4_it_starts_only_for_a_projects_two_folders_with_its_settings_outside(self):
        other = os.path.join(self.tmp, "research", "Other")
        os.makedirs(os.path.join(other, "ai_export"))
        for k in ({"own": os.path.join(self.p["root"], "records")},                     # not Gatehouse's folder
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
        """In 3.2.2 Gatehouse was the prompt workshop: `workshop` in the project, and its settings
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
        self.assertEqual((d["has_key"], d["address"], d["model"], d["refused"]),
                         (True, self.fake.url, "claude-sonnet-5-5", 0))
        self.assertEqual(once(self.p["place"], {"do": "check"})[1]["ok"], True)                    # the key came with it
        self.assertEqual(sorted(os.listdir(self.p["root"])), ["ai_export", "gatehouse", "records"])
        self.assertEqual(sorted(os.listdir(self.p["own"])), ["README.txt", "dialogues"])
        with open(os.path.join(self.p["own"], "README.txt"), encoding="utf-8") as f:
            self.assertIn("Gatehouse's own folder", f.read())                  # its note says its present name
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


def with_export(p, holds=(0, 0)):
    """The files the main program writes into the AI export for Gatehouse (step 2)."""
    with open(os.path.join(p["export"], "about.json"), "w", encoding="utf-8") as f:
        json.dump({"interviews": [{"name": "P1", "group": "SL"}, {"name": "P2", "group": ""}],
                   "groups": [{"code": "SL", "label": "School leaders"}],
                   "codes": [{"code": "Trust > Earned", "description": "trust that was built",
                              "passages": [{"source": "P1", "n": 1, "t": "00:00:02", "text": "an invented turn"}]},
                             {"code": "Trust > Lost", "description": "", "passages": []}]}, f)
    if holds is not None:
        with open(os.path.join(p["export"], "holds.json"), "w", encoding="utf-8") as f:
            json.dump({"rows not reviewed": holds[0], "suggestions not decided": holds[1], "when": 1}, f)
    with open(os.path.join(p["export"], "HOW-TO-CODE.md"), "w", encoding="utf-8") as f:
        f.write("# Coding the AI export\n\nInvented instructions.\n")


class TheDialogue(unittest.TestCase):
    """Step 2: the dialogue and Write the prompt, against the stand-in for the provider."""
    longMessage = False

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-gate-talk-")
        self.p = a_project(self.tmp)
        self.fake = Provider(key=A_KEY)
        self.s = None

    def tearDown(self):
        if self.s and self.s.proc.poll() is None:
            self.s.stop()
        self.fake.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def start(self, holds=(0, 0)):
        with_export(self.p, holds)
        self.s = Gate(self.p)
        once(self.p["place"], {"do": "save", "provider": "anthropic", "address": self.fake.url, "model": "claude-opus-5-5"})
        once(self.p["place"], {"do": "key", "key": A_KEY})
        return self.s

    def sent(self, i=-1):
        return json.loads(self.fake.asked[i]["body"])

    def test_1_every_turn_carries_the_rules_the_study_the_codebook_and_the_numbers_and_no_transcript(self):
        s = self.start()
        self.assertEqual(s.post("/api/study", {"text": "An invented study of school boards."})[0], 200)
        status, d = s.post("/api/dialogue/new", {"kind": "themes"})
        self.assertEqual(status, 200)
        self.assertEqual(s.post("/api/dialogue/new", {"kind": "poems"})[0], 400)
        status, d = s.post("/api/dialogue/send", {"id": d["id"], "say": "Themes about trust, please."})
        self.assertEqual(status, 200, d)
        body = self.sent()
        self.assertEqual(body["cache_control"], {"type": "ephemeral"})              # read back at the lower rate
        self.assertEqual(body["model"], "claude-opus-5-5")
        rules, context = body["system"][0]["text"], body["system"][1]["text"]
        self.assertIn("THEME DEVELOPMENT", rules)
        self.assertIn("do not answer questions of the data", rules)
        for want in ("An invented study of school boards.", "# Existing codebook", "Interviews in the collection: 2",
                     "SL (School leaders)", "- P1, SL, 1 (1)"):
            self.assertIn(want, context)
        self.assertNotIn("an invented turn", json.dumps(body))                        # no transcript text was added
        self.assertEqual(body["messages"], [{"role": "user", "content": "The researcher writes:\nThemes about trust, please."}])
        a = self.fake.asked[-1]
        self.assertEqual((a["method"], a["path"], a["headers"]["authorization"]), ("POST", "/v1/messages", "Bearer " + A_KEY))
        # the answer, the numbers the provider charged by, and the cost, kept with the dialogue
        m = d["messages"][-1]
        self.assertEqual(m["role"], "assistant")
        self.assertIn("An invented answer", m["content"])
        self.assertEqual(set(m["usage"]), {"input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"})
        self.assertGreater(m["cost"], 0)
        status, d = s.post("/api/dialogue/send", {"id": d["id"], "say": "A second turn."})
        self.assertGreater(d["messages"][-1]["usage"]["cache_read_input_tokens"], 0)  # the first turn was read back
        self.assertEqual(len(self.sent()["messages"]), 3)                             # the dialogue so far, each time
        self.assertEqual(self.sent()["system"], body["system"])                       # what does not change, unchanged
        with open(os.path.join(self.p["own"], "dialogues", d["id"], "dialogue.json"), encoding="utf-8") as f:
            kept = json.load(f)
        self.assertEqual(kept["usage"]["output_tokens"], sum(x["usage"]["output_tokens"] for x in d["messages"] if x["role"] == "assistant"))
        self.assertEqual(s.get("/api/state")[1]["refused"], 0)
        self.assertNotIn(A_KEY, json.dumps(kept))

    def test_2_transcript_text_goes_only_when_added_with_its_words_shown_first(self):
        s = self.start()
        d = s.post("/api/dialogue/new", {"kind": "question"})[1]
        talk = s.get("/api/talk")[1]
        self.assertEqual([(x["name"], x["words"]) for x in talk["interviews"]], [("P1", 7), ("P2", 7)])
        self.assertEqual([(c["code"], c["passages"], c["words"]) for c in talk["codes"]], [("Trust > Earned", 1, 3)])
        self.assertEqual(talk["held"], "")
        d = s.post("/api/dialogue/add", {"id": d["id"], "what": "interview", "name": "P1"})[1]
        d = s.post("/api/dialogue/add", {"id": d["id"], "what": "code", "name": "Trust > Earned"})[1]
        self.assertEqual(s.post("/api/dialogue/add", {"id": d["id"], "what": "interview", "name": "P1"})[0], 400)
        self.assertEqual(s.post("/api/dialogue/add", {"id": d["id"], "what": "interview", "name": "../records/sources"})[0], 400)
        self.assertEqual(s.post("/api/dialogue/add", {"id": d["id"], "what": "code", "name": "Trust > Lost"})[0], 400)
        self.assertEqual([(x["what"], x["words"]) for x in d["pending"]], [("interview", 7), ("code", 3)])
        pv = s.post("/api/dialogue/preview", {"id": d["id"], "say": "Is trust earned?"})[1]
        self.assertEqual((pv["typed"], pv["transcript_new"], pv["transcript_before"]), (3, 10, 0))
        self.assertEqual(self.fake.asked, [])                                          # nothing has gone yet
        d = s.post("/api/dialogue/send", {"id": d["id"], "say": "Is trust earned?"})[1]
        first = self.sent()["messages"][0]["content"]
        self.assertIn("=== Interview P1 (anonymised) ===", first)
        self.assertIn("#1 00:00:02 P P1: an invented turn", first)
        self.assertIn("[P1, turn 1, 00:00:02] an invented turn", first)
        self.assertNotIn("SOURCE", first)
        self.assertEqual((d["pending"], d["messages"][0]["transcript_words"]), ([], 10))
        d = s.post("/api/dialogue/send", {"id": d["id"], "say": "And lost?"})[1]
        self.assertEqual(self.sent()["messages"][0]["content"], first)                # the same, so it is read back
        self.assertNotIn("Interview P1", self.sent()["messages"][2]["content"])

    def test_3_a_hold_stops_transcript_text_but_not_the_dialogue(self):
        for holds, words in (((2, 0), "2 rows the local model"), ((0, 1), "1 suggestion from the local model"),
                             (None, "has not said whether")):
            s = self.start(holds)
            if holds is None:
                os.remove(os.path.join(self.p["export"], "holds.json")) if os.path.exists(
                    os.path.join(self.p["export"], "holds.json")) else None
            self.assertIn(words, s.get("/api/talk")[1]["held"])
            d = s.post("/api/dialogue/new", {"kind": "codebook"})[1]
            s.post("/api/dialogue/add", {"id": d["id"], "what": "interview", "name": "P2"})
            n = len(self.fake.asked)
            status, err = s.post("/api/dialogue/send", {"id": d["id"], "say": "Go on."})
            self.assertEqual(status, 400)
            self.assertIn(words, err["error"])
            self.assertEqual(len(self.fake.asked), n)                                 # nothing went
            s.post("/api/dialogue/drop", {"id": d["id"], "index": 0})
            status, d = s.post("/api/dialogue/send", {"id": d["id"], "say": "Go on."})
            self.assertEqual(status, 200)                                             # no transcript text: not held
            self.assertNotIn("an invented turn", json.dumps(self.sent()))
            s.stop()

    def test_4_write_the_prompt_adds_the_return_form_which_editing_keeps(self):
        s = self.start()
        d = s.post("/api/dialogue/new", {"kind": "codebook"})[1]
        self.assertEqual(s.post("/api/dialogue/prompt", {"id": d["id"]})[0], 400)    # not before a turn
        s.post("/api/dialogue/send", {"id": d["id"], "say": "The codebook is too flat."})
        status, r = s.post("/api/dialogue/prompt", {"id": d["id"]})
        self.assertEqual(status, 200, r)
        self.assertIn("Write the prompt now", self.sent()["messages"][-1]["content"])
        p = r["prompt"]
        self.assertIn("An invented prompt", p["body"])
        self.assertIn('"qualcite": "codebook-1"', p["form"])
        folder = os.path.join(self.p["own"], "dialogues", d["id"])
        with open(os.path.join(folder, "prompt-%s.md" % p["stamp"]), encoding="utf-8") as f:
            whole = f.read()
        self.assertTrue(whole.startswith(p["body"].rstrip()) and whole.rstrip().endswith(p["form"].rstrip()))
        p2 = s.post("/api/prompt/save", {"id": d["id"], "stamp": p["stamp"], "body": "My own prompt, edited."})[1]
        self.assertTrue(p2["edited"])
        with open(os.path.join(folder, "prompt-%s.md" % p["stamp"]), encoding="utf-8") as f:
            self.assertEqual(f.read(), "My own prompt, edited.\n\n" + p["form"] + "\n")   # the form, unchanged
        self.assertEqual(s.post("/api/prompt/save", {"id": d["id"], "stamp": p["stamp"], "body": ""})[0], 400)
        self.assertEqual(s.post("/api/prompt/save", {"id": "../../records", "stamp": p["stamp"], "body": "x"})[0], 400)
        self.assertEqual(s.get("/api/prompt?id=%s&stamp=%s" % (d["id"], p["stamp"]))[1]["body"], "My own prompt, edited.\n")
        listing = s.get("/api/talk")[1]["dialogues"]
        self.assertEqual([(x["kind"], x["turns"], x["prompts"]) for x in listing], [("codebook", 1, 1)])
        state = s.get("/api/state")[1]["seen"]
        self.assertEqual((state["dialogues"], state["prompts"]), (1, 1))
        kinds = {"themes": "themes-1", "question": "themes-1", "coding": '"codings"'}
        for kind, mark in kinds.items():
            d = s.post("/api/dialogue/new", {"kind": kind})[1]
            s.post("/api/dialogue/send", {"id": d["id"], "say": "x"})
            self.assertIn(mark, s.post("/api/dialogue/prompt", {"id": d["id"]})[1]["prompt"]["form"])
        self.assertIn("The present coding instructions", self.sent()["system"][1]["text"])

    def test_5_what_the_provider_refuses_is_said_plainly_and_nothing_is_kept(self):
        s = self.start()
        d = s.post("/api/dialogue/new", {"kind": "themes"})[1]
        for mode, words in (("broke", "spending limit"), ("billing", "billing"), ("busy", "overloaded"),
                            ("empty", "no text")):
            self.fake.mode = mode
            status, err = s.post("/api/dialogue/send", {"id": d["id"], "say": "Hello."})
            self.assertEqual(status, 400, mode)
            self.assertIn(words, err["error"], mode)
            self.assertIn("Nothing was kept", err["error"], mode)
            self.assertNotIn(A_KEY, err["error"])
        self.assertEqual(s.get("/api/dialogue?id=" + d["id"])[1]["messages"], [])
        self.fake.mode = "ok"
        self.assertEqual(len(s.post("/api/dialogue/send", {"id": d["id"], "say": "Hello."})[1]["messages"]), 2)

    def test_6_the_ai_export_and_everything_beside_it_are_as_they_were(self):
        s = self.start()
        before = digest_of(self.p["export"]), digest_of(self.p["locked"])
        d = s.post("/api/dialogue/new", {"kind": "themes"})[1]
        s.post("/api/study", {"text": "Invented."})
        s.post("/api/dialogue/add", {"id": d["id"], "what": "interview", "name": "P1"})
        s.post("/api/dialogue/send", {"id": d["id"], "say": "x"})
        s.post("/api/dialogue/prompt", {"id": d["id"]})
        code, printed = s.stop()
        self.assertEqual((code, printed.strip()), (0, s.line))                        # it printed its one line only
        self.assertEqual((digest_of(self.p["export"]), digest_of(self.p["locked"])), before)
        self.assertEqual(sorted(os.listdir(self.p["root"])), ["ai_export", "gatehouse", "records"])
        self.assertEqual(sorted(os.listdir(self.p["own"])), ["README.txt", "dialogues", "study.md"])
        self.assertEqual(leaks_in(self.p["root"], [A_KEY]), [])


class TheExportForTheGatehouse(unittest.TestCase):
    """The main program writes what Gatehouse needs into the AI export (step 2)."""
    longMessage = False

    def test_the_export_holds_groups_coded_passages_and_the_holds_in_numbers(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-gate-export-")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True)
            s = Server(p["machine"])
            try:
                pid = model.Project(p["root"]).id
                P = "/api/p/%s/" % pid
                s.post(P + "prep/finish", {"mode": "auto"})              # the anonymised texts into the project
                s.post(P + "ai/export")
                ex = os.path.join(p["root"], "ai_export")
                name = sorted(os.listdir(os.path.join(ex, "turns")))[0]
                with open(os.path.join(ex, "turns", name), encoding="utf-8") as f:
                    text = f.read()
                source = text.splitlines()[0][len("SOURCE "):]
                turn = re.search(r"^#(\d+) (\S+) P [^:]+: (\S+ \S+ \S+)", text, re.M)
                r = s.post(P + "ai/import", {"json": {"codebook": [{"code": "Invented > Code", "description": "d"}],
                                                      "codings": [{"source": source, "n": int(turn.group(1)),
                                                                   "quote": turn.group(3), "codes": ["Invented > Code"]}]}})
                self.assertEqual(r["added"], 1, r)
                s.post(P + "ai/export")
                with open(os.path.join(ex, "about.json"), encoding="utf-8") as f:
                    about = json.load(f)
                with open(os.path.join(ex, "holds.json"), encoding="utf-8") as f:
                    holds = json.load(f)
                self.assertEqual({k: holds[k] for k in ("rows not reviewed", "suggestions not decided")},
                                 {"rows not reviewed": 0, "suggestions not decided": 0})
                self.assertTrue(all(isinstance(v, int) for v in holds.values()))
                summ = s.get(P + "summary")
                self.assertEqual(len(about["interviews"]), len([x for x in summ["sources"] if x["text"]]))
                got = [c for c in about["codes"] if c["code"] == "Invented > Code"][0]
                self.assertEqual(got["description"], "d")
                self.assertEqual(got["passages"], [{"source": source, "n": int(turn.group(1)), "t": turn.group(2),
                                                    "text": turn.group(3)}])
                self.assertEqual(leaks_in(p["root"], syn.LEAKS), [])                   # anonymised text only
            finally:
                s.stop()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class ApartFromTheApp(unittest.TestCase):
    """Read from the code: Gatehouse and the app share nothing."""
    longMessage = False
    OWN = {"wall", "outside", "settings", "dialogue"}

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

    def test_1_the_gatehouse_uses_python_and_its_own_four_files_and_nothing_of_the_app(self):
        files = self.files("gatehouse")
        self.assertEqual([os.path.basename(f) for f in files],
                         ["dialogue.py", "gatehouse.py", "outside.py", "settings.py", "wall.py"])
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
            if os.path.basename(f) != "outside.py":                  # the wall looks the one address up; nothing else connects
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
        self.assertEqual(self.imports(os.path.join(ROOT, "app", "gatehousedoor.py")),
                         {"json", "os", "subprocess", "sys", "threading", "model"})
        self.assertEqual(gatehousedoor.settings_command(), [sys.executable, "-B", os.path.join(ROOT, "gatehouse", "gatehouse.py"),
                                                            "--settings"])                    # no path of any project

    def test_5_the_command_names_two_folders_of_the_project_and_no_other_path(self):
        class Project:
            def path(self, *parts):
                return os.path.join(os.sep + "research", "Study", *parts)
        cmd = gatehousedoor.command(Project())
        self.assertEqual(cmd[:3], [sys.executable, "-B", os.path.join(ROOT, "gatehouse", "gatehouse.py")])
        self.assertEqual(cmd[3:], ["--export", os.path.join(os.sep + "research", "Study", "ai_export"),
                                   "--own", os.path.join(os.sep + "research", "Study", "gatehouse"), "--stay"])
        # 4.2.0: and its own settings folder, where this computer's is not the usual one
        there = os.path.join(os.sep + "somewhere", "Keys")
        self.assertEqual(gatehousedoor.command(Project(), there)[3:], cmd[3:] + ["--kept-in", there])
        self.assertEqual(gatehousedoor.settings_command(there)[3:], ["--settings", "--kept-in", there])

    def test_5b_a_folder_named_to_it_is_the_one_it_uses(self):
        """4.2.0: --kept-in is used before the usual folder (here the checks' own), and the same rules hold for it."""
        tmp = tempfile.mkdtemp(prefix="qualcite-gate-keptin-")
        try:
            usual, there = os.path.join(tmp, "usual"), os.path.join(tmp, "chosen")
            env = dict(os.environ)
            env[ENV] = usual

            def run(place):
                r = subprocess.run([sys.executable, "-B", GATE, "--settings", "--kept-in", place],
                                   input=b'{"do": "state"}\n', capture_output=True, env=env, timeout=60)
                return r.returncode, json.loads(r.stdout.decode("utf-8").strip().splitlines()[-1])
            code, d = run(there)
            self.assertEqual((code, d["kept_in"], d["usual_place"]), (0, there, usual))
            self.assertTrue(os.path.isdir(there) and not os.path.exists(usual))
            code, d = run(os.path.join(ROOT, "gatehouse", "keys"))                   # Qualcite's own folder: refused
            self.assertEqual(code, 2)
            self.assertIn("outside Qualcite's own folder", d["error"])
            self.assertFalse(os.path.exists(os.path.join(ROOT, "gatehouse", "keys")))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_7_the_icon_is_one_drawing_in_both_programs(self):
        """Gatehouse has its own icon. Its page loads the file; Qualcite's page draws the same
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
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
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
        self.assertTrue(self.gone(again["port"]))                    # and Gatehouse goes with it

    def test_then_its_settings_are_set_on_the_settings_page(self):
        """3.3.2: the Settings page asks Gatehouse, run once, and is told the settings; never the key."""
        s = Server(self.p["machine"])
        try:
            d = s.get("/api/gatehouse/settings")
            self.assertEqual((d["provider"], d["model"], d["has_key"], d["kept_in"]),
                             ("anthropic", "claude-opus-5-5", False, self.place))
            shown = {"provider": d["provider"], "address": d["address"]}             # what the card shows
            self.assertEqual(s.raw("POST", "/api/gatehouse/settings", {"do": "key", "key": A_KEY},
                                   {"X-Qualcite": "1", "X-Qualcite-Key": s.key})[0], 400)       # 6.4.0: for what address?
            d = s.post("/api/gatehouse/settings", dict(shown, do="key", key=A_KEY))
            self.assertTrue(d["has_key"])
            self.assertNotIn(A_KEY, json.dumps(d))
            d = s.post("/api/gatehouse/settings", {"do": "save", "provider": "anthropic",
                                                   "address": "https://api.anthropic.com", "model": "claude-sonnet-5-5"})
            self.assertEqual((d["model"], d["has_key"], d["key_forgotten"]), ("claude-sonnet-5-5", True, False))
            # 6.4.0: the address changed through the Settings page: the key is forgotten, and the page is told
            d = s.post("/api/gatehouse/settings", {"do": "save", "provider": "anthropic",
                                                   "address": "https://example.org", "model": "claude-sonnet-5-5"})
            self.assertEqual((d["has_key"], d["key_forgotten"]), (False, True))
            self.assertEqual(d["changed"]["was"], "https://api.anthropic.com")       # and the card says so from now on
            self.assertEqual(s.get("/api/gatehouse/settings")["changed"]["was"], "https://api.anthropic.com")
            # a key typed on a card that still showed the old address is not saved for the new one
            status, _h, body = s.raw("POST", "/api/gatehouse/settings", dict(shown, do="key", key=A_KEY),
                                     {"X-Qualcite": "1", "X-Qualcite-Key": s.key})
            self.assertEqual(status, 400)
            self.assertIn("changed since this card was drawn", json.loads(body.decode("utf-8"))["error"])
            self.assertFalse(s.get("/api/gatehouse/settings")["has_key"])
            d = s.post("/api/gatehouse/settings", {"do": "key", "key": A_KEY, "provider": "anthropic",
                                                   "address": "https://example.org"})
            self.assertEqual((d["has_key"], d["changed"]), (True, None))             # typed for it knowingly: the note goes
            self.assertEqual(s.get("/api/gatehouse/settings")["model"], "claude-sonnet-5-5")
            self.assertFalse(s.post("/api/gatehouse/settings", {"do": "forget"})["has_key"])
            self.assertEqual(leaks_in(self.p["root"], [A_KEY]), [])
            self.assertEqual(leaks_in(os.path.join(ROOT, "config"), [A_KEY]) if os.path.isdir(os.path.join(ROOT, "config")) else [], [])
        finally:
            s.stop()

    def test_then_the_folder_of_its_settings_can_be_chosen_on_this_computer(self):
        """4.2.0 (Adam: "Gatehouse's settings folder needs to be adjustable in Settings"). A setting of this
        computer, kept in the machine file; checked by the main program and again by Gatehouse; nothing is
        moved or copied; a Gatehouse that is running is stopped, since it was started with the earlier folder."""
        s, root = Server(self.p["machine"]), self.p["root"]
        new = os.path.join(self.tmp, "elsewhere", "Gatehouse keys")
        os.makedirs(os.path.dirname(new))
        try:
            self.assertEqual(s.get("/api/gatehouse/place"), {"folder": ""})
            d = s.get("/api/gatehouse/settings")
            self.assertEqual((d["kept_in"], d["usual_place"], d["chosen"]), (self.place, self.place, False))
            for bad, why in ((os.path.join(root, "keys"), "a project folder"),
                             (os.path.dirname(root), "a project folder"),               # a folder that holds one
                             (os.path.join(ROOT, "config", "keys"), "Qualcite's own folder"),
                             (os.path.join(self.p["locked"], "keys"), "a locked store"),
                             (os.path.join(self.tmp, "elsewhere", "Qualcite-locked", "x"), "Qualcite-locked"),
                             (os.path.join("keys", "here"), "whole path"),
                             (os.path.join(self.tmp, "not-there", "keys"), "is not there")):
                self.assertIn(why, s.post("/api/gatehouse/place", {"folder": bad}, ok=400)["error"], bad)
            self.assertEqual(s.get("/api/gatehouse/place"), {"folder": ""})          # a refused folder is not kept
            self.assertFalse(os.path.exists(os.path.join(self.tmp, "elsewhere", "Qualcite-locked")))
            card = s.get("/api/gatehouse/settings")                                  # the key is saved for what the card shows
            s.post("/api/gatehouse/settings", {"do": "key", "key": A_KEY, "provider": card["provider"],
                                               "address": card["address"]})          # a key in the usual folder
            w = s.post(self.P + "gatehouse/start")
            self.assertTrue(w["running"])
            d = s.post("/api/gatehouse/place", {"folder": '"%s"' % new})             # as copied from Explorer, in quotes
            self.assertEqual((d["kept_in"], d["chosen"], d["has_key"], d["model"]), (new, True, False, "claude-opus-5-5"))
            self.assertEqual(s.get("/api/gatehouse/place"), {"folder": new})
            self.assertTrue(self.gone(w["port"]))                                    # started with the earlier folder
            self.assertEqual(s.get(self.P + "gatehouse"), {"running": False, "port": 0})
            self.assertTrue(os.path.isfile(os.path.join(self.place, "key.txt")))     # nothing moved, nothing copied
            self.assertEqual(os.listdir(new), [])
            with open(self.p["machine"], encoding="utf-8") as f:
                self.assertEqual(json.load(f)["gatehouse_settings"], new)
            self.assertTrue(s.post("/api/gatehouse/settings", {"do": "key", "key": A_KEY + "2", "provider": d["provider"],
                                                               "address": d["address"]})["chosen"])   # as the card now shows
            self.assertEqual(os.listdir(new), ["key.txt"])                           # every button works in the folder chosen
            w = s.post(self.P + "gatehouse/start")                                   # and so does a Gatehouse started now
            self.assertEqual(self.ping(w["port"])["app"], "Qualcite Gatehouse")
            self.assertEqual(leaks_in(root, [A_KEY]), [])
            with open(self.p["machine"], encoding="utf-8") as f:
                self.assertNotIn(A_KEY, f.read())
            d = s.post("/api/gatehouse/place", {"folder": ""})                       # back to the usual folder
            self.assertEqual((d["kept_in"], d["chosen"], d["has_key"]), (self.place, False, True))
            self.assertTrue(self.gone(w["port"]))
            with open(self.p["machine"], encoding="utf-8") as f:
                self.assertNotIn("gatehouse_settings", json.load(f))
            self.assertEqual(os.listdir(new), ["key.txt"])                           # what was there is left there
        finally:
            s.stop()


if __name__ == "__main__":
    unittest.main()
