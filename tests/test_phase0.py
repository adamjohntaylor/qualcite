#!/usr/bin/env python3
"""Phase 0 of version 3 (docs/DESIGN-history.md section 16): the program that measures a model
on this computer, run here against a scripted fake (tests/fake_model.py).

    python -B -m unittest tests.test_phase0
"""
import contextlib
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("app", "tools", "tests"):
    sys.path.insert(0, os.path.join(ROOT, sub))

import phase0_model_test as ph          # noqa: E402
from fake_model import Fake             # noqa: E402

try:
    import openpyxl                     # noqa: F401
    HAVE_XLSX = True
except ImportError:
    HAVE_XLSX = False


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = ph.main(argv)
    return code, out.getvalue()


def record():
    folder = os.path.join(ROOT, "scratch", "phase0")
    newest = max((f for f in os.listdir(folder) if f.startswith("unit-test-")),
                 key=lambda f: os.path.getmtime(os.path.join(folder, f)))
    with open(os.path.join(folder, newest), encoding="utf-8") as f:
        return json.load(f)


class TheConnectionRule(unittest.TestCase):
    longMessage = False

    def test_1_only_this_computer(self):
        for url in ("http://192.0.2.1:9931", "http://example.com:9931", "http://0.0.0.0:9931",
                    "http://127.0.0.1.example.com:9931", "https://127.0.0.1:9931", "http://[2001:db8::1]:9931",
                    "http://127.0.0.1@example.com:9931", "ftp://localhost"):
            with self.assertRaises(ph.Refused, msg=url):
                ph.loopback_address(url)
        self.assertEqual(ph.loopback_address("http://127.0.0.1:9931")[:2], ("127.0.0.1", 9931))
        self.assertTrue(ph.loopback_address("http://localhost:9931/")[0] in ("127.0.0.1", "::1"))

    def test_2_a_name_that_leads_elsewhere_is_refused(self):
        real = socket.getaddrinfo
        socket.getaddrinfo = lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("203.0.113.9", 9931))]
        try:
            with self.assertRaises(ph.Refused):
                ph.loopback_address("http://localhost:9931")
        finally:
            socket.getaddrinfo = real

    def test_3_a_redirect_is_refused_and_not_followed(self):
        fake = Fake("redirect")
        try:
            with self.assertRaises(ph.Refused) as c:
                ph.Server(fake.url).call("GET", "/health")
            self.assertIn("redirect", str(c.exception))
            code, out = run(["--label", "unit-test-redirect", "--url", fake.url])
            self.assertEqual(code, 2)
        finally:
            fake.stop()

    def test_4_a_proxy_is_not_used_and_no_socket_leaves_this_computer(self):
        """Every socket opened while the whole program runs goes to a loopback address,
        whatever the proxy settings say."""
        fake = Fake("good")
        seen, real = [], socket.socket.connect

        def connect(sock, address):
            seen.append(address[0])
            return real(sock, address)
        old = {k: os.environ.get(k) for k in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "NO_PROXY")}
        os.environ.update(HTTP_PROXY="http://192.0.2.7:3128", http_proxy="http://192.0.2.7:3128",
                          ALL_PROXY="http://192.0.2.7:3128")
        os.environ.pop("NO_PROXY", None)
        socket.socket.connect = connect
        try:
            code, out = run(["--label", "unit-test-sockets", "--url", fake.url, "--jobs", "tidy"])
        finally:
            socket.socket.connect = real
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
            fake.stop()
        self.assertEqual(code, 0, out)
        self.assertTrue(seen)
        self.assertEqual({a for a in seen if a not in ("127.0.0.1", "::1")}, set())


class OnTheSyntheticStudy(unittest.TestCase):
    longMessage = False

    def test_1_a_careful_model_passes_and_is_counted(self):
        fake = Fake("good")
        try:
            code, out = run(["--label", "unit-test-good", "--url", fake.url])
        finally:
            fake.stop()
        self.assertEqual(code, 0, out)
        for name in ("Dorothea", "Wattlebrook", "Fenwick", "Kestrel", "0491 570", "570 156"):      # counts only on screen
            self.assertNotIn(name, out)
        d = record()
        t = d["summary"]["tidy"]
        self.assertEqual((t["transcripts"], t["chunks"], t["chunks refused"], t["answers not JSON"]), (4, 4, 0, 0))
        self.assertGreater(t["rows"], 40)
        self.assertEqual(t["rows reverted"], 0, t["by check"])
        self.assertTrue(t["same answer twice"])
        self.assertTrue(t["outside the model's reach unchanged"])
        self.assertGreater(t["share of words changed in kept rows"], 0)
        asked = " ".join(m["messages"][1]["content"] for m in fake.asked if m["messages"][0]["content"].startswith("JOB: tidy"))
        if HAVE_XLSX:
            self.assertIn("@@M1@@", asked)
            for name in ("Dorothea", "Alasdair", "Wattlebrook", "Quillfeather", "Miriam", "rafael.okl"):
                self.assertNotIn(name, asked)       # the model never sees a name the table holds
        self.assertEqual(fake.asked[0]["temperature"], 0)
        self.assertEqual(fake.asked[0]["cache_prompt"], False)
        u = d["summary"]["turns"]
        self.assertGreater(u["sent"], 40)
        self.assertEqual((u["reverted"], u["kept"]), (0, u["sent"]), u["by check"])
        f = d["summary"]["find"]
        self.assertEqual(f["harder interview (what a scan cannot see)"]["in the key"], 7)
        self.assertEqual(f["transcripts"], 4)
        self.assertGreater(f["identifying terms in the key"], 25)
        self.assertGreater(f["model alone"]["terms found"], 15)
        if HAVE_XLSX:
            self.assertGreaterEqual(f["scan with the model"]["terms found"], f["scan alone"]["terms found"])
            self.assertGreaterEqual(f["scan with the model"]["terms found"], f["model alone"]["terms found"])
        self.assertEqual(f["names to keep: in the key"], 2)
        w = d["summary"]["twin"]
        self.assertEqual((w["names put back"], w["found"]), (3, 3))

    def test_2_a_careless_model_is_caught(self):
        fake = Fake("bad")
        try:
            code, out = run(["--label", "unit-test-bad", "--url", fake.url])
        finally:
            fake.stop()
        self.assertEqual(code, 0, out)
        d = record()
        t = d["summary"]["tidy"]
        self.assertGreater(t["rows reverted"], 0)
        self.assertGreater(t["by check"].get("no new capitalised word", 0), 0)
        self.assertGreater(t["by check"].get("negations kept", 0), 0)
        if HAVE_XLSX:
            self.assertGreater(t["by check"].get("placeholders intact", 0), 0)
        self.assertEqual(d["summary"]["turns"]["kept"], 0)
        self.assertEqual(d["summary"]["find"]["model alone"]["terms found"], 0)
        self.assertEqual(d["summary"]["twin"]["found"], 0)

    def test_3_an_answer_that_is_not_json_is_counted_not_fatal(self):
        fake = Fake("junk")
        try:
            code, out = run(["--label", "unit-test-junk", "--url", fake.url, "--jobs", "tidy"])
        finally:
            fake.stop()
        self.assertEqual(code, 0, out)
        t = record()["summary"]["tidy"]
        self.assertEqual((t["answers not JSON"], t["chunks refused"], t["rows"]), (4, 4, 0))

    def test_4_no_server_is_said_plainly(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        code, out = run(["--label", "unit-test-none", "--url", "http://127.0.0.1:%d" % port])
        self.assertEqual(code, 2)
        self.assertIn("No answer from the model server", out)


class OneRealTranscript(unittest.TestCase):
    longMessage = False

    def test_its_output_may_not_be_written_inside_the_qualcite_folder(self):
        import make_synthetic_study as syn
        tmp = tempfile.mkdtemp(prefix="qualcite-phase0-")
        fake = Fake("good")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "raw", quiet=True)
            vtt = os.path.join(p["raw"], sorted(os.listdir(p["raw"]))[0])
            code, out = run(["--label", "unit-test-real", "--url", fake.url, "--vtt", vtt,
                             "--out", os.path.join(ROOT, "scratch", "phase0", "real")])
            self.assertEqual(code, 2)
            self.assertIn("outside the Qualcite folder", out)
            dest = os.path.join(tmp, "locked")
            code, out = run(["--label", "unit-test-real", "--url", fake.url, "--vtt", vtt, "--out", dest])
            self.assertEqual(code, 0, out)
            self.assertNotIn("Dorothea", out)
            made = os.listdir(dest)
            self.assertEqual(len(made), 1)
            with open(os.path.join(dest, made[0]), encoding="utf-8") as f:
                text = f.read()
            self.assertTrue(text.startswith("IDENTIFIABLE"))
            self.assertIn("TIDIED: ", text)
            self.assertIn("Dorothea", text)
        finally:
            fake.stop()
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
