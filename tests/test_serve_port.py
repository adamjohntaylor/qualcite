#!/usr/bin/env python3
"""Tests on how Qualcite chooses its port (roadmap Phase 1: the clash with
the AnonTranscripts UI, which also listened on 8765).

    python -B -m unittest discover -s tests -v
"""
import http.client
import json
import os
import socket
import subprocess
import sys
import time
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app", "qualcite.py")


def ping(port):
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=1.5)
        c.request("GET", "/api/ping")
        d = json.loads(c.getresponse().read().decode("utf-8"))
        c.close()
        return d
    except Exception:
        return None


def free_run(n):
    """The first of n consecutive ports that are all free."""
    for base in range(8900, 9900, n):
        socks = []
        try:
            for port in range(base, base + n):
                s = socket.socket()
                s.bind(("127.0.0.1", port))
                socks.append(s)
            return base
        except OSError:
            continue
        finally:
            for s in socks:
                s.close()
    raise RuntimeError("no free ports")


class ServePort(unittest.TestCase):
    def setUp(self):
        self.procs, self.socks = [], []

    def tearDown(self):
        for p in self.procs:
            p.kill()
            p.communicate()
        for s in self.socks:
            s.close()

    def serve(self, port):
        p = subprocess.Popen([sys.executable, "-B", APP, "serve", "--port", str(port)],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.procs.append(p)
        return p

    def wait_for(self, port):
        for _ in range(50):
            d = ping(port)
            if d:
                return d
            time.sleep(0.1)
        return None

    def test_default_port_is_not_the_anontranscripts_one(self):
        with open(APP, encoding="utf-8") as f:
            src = f.read()
        self.assertIn("DEFAULT_PORT = 8791", src)
        self.assertNotIn("default=8765", src)

    def test_starts_on_the_port_asked_for(self):
        base = free_run(3)
        self.serve(base)
        d = self.wait_for(base)
        self.assertEqual((d or {}).get("app"), "Qualcite")

    def test_moves_on_when_another_program_has_the_port(self):
        base = free_run(3)
        other = socket.socket()                    # stands in for the AnonTranscripts UI
        other.bind(("127.0.0.1", base))
        other.listen(1)
        self.socks.append(other)
        self.serve(base)
        d = self.wait_for(base + 1)
        self.assertEqual((d or {}).get("app"), "Qualcite")

    def test_second_start_finds_the_first_and_stops(self):
        base = free_run(3)
        self.serve(base)
        self.assertIsNotNone(self.wait_for(base))
        second = self.serve(base)
        out, _ = second.communicate(timeout=20)
        self.assertEqual(second.returncode, 0)
        self.assertIn("running already", out)
        self.assertIsNone(ping(base + 1))          # it did not start a second copy next door


if __name__ == "__main__":
    unittest.main()
