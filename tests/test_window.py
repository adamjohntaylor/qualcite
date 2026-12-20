#!/usr/bin/env python3
"""Checks of Qualcite in a window of its own (5.1.0; app/window.py and the start in
app/qualcite.py). No window is opened and no browser is started by these checks: Edge is
never run here. What the window looks like is checked by eye.

    python -B -m unittest tests.test_window
"""
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
import qualcite                         # noqa: E402
import window                           # noqa: E402
from test_app import Server             # noqa: E402


class TheCommand(unittest.TestCase):
    def test_edge_is_started_in_app_mode_with_qualcites_own_profile_and_no_sign_in(self):
        c = window.command("X:\\msedge.exe", "http://localhost:8791/", "P:\\profile")
        self.assertEqual(c[:3], ["X:\\msedge.exe", "--app=http://localhost:8791/", "--user-data-dir=P:\\profile"])
        for switch in ("--start-maximized", "--disable-sync", "--no-first-run"):
            self.assertIn(switch, c)
        self.assertTrue(any(s.startswith("--disable-features=") and "msImplicitSignin" in s for s in c))

    def test_the_profile_is_not_in_qualcites_folder_nor_a_project(self):
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": "L:\\local"}):
            os.environ.pop("QUALCITE_WINDOW_PROFILE", None)
            self.assertEqual(window.profile(), os.path.join("L:\\local", "Qualcite", "window"))
        self.assertFalse(os.path.abspath(window.profile()).lower().startswith(ROOT.lower() + os.sep))

    def test_no_edge_is_said_plainly(self):
        with mock.patch.dict(os.environ, {"QUALCITE_WINDOW_BROWSER": ""}):
            self.assertIsNone(window.find())
            self.assertFalse(window.Window().open("http://localhost:1/"))

    def test_a_window_is_open_while_edges_mark_is_in_the_profile(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-window-")
        try:
            with mock.patch.dict(os.environ, {"QUALCITE_WINDOW_PROFILE": tmp}):
                w = window.Window()
                self.assertFalse(w.alive())
                with open(os.path.join(tmp, "lockfile"), "w"):
                    pass
                self.assertTrue(w.alive())
                self.assertEqual(w.pid(), 0)             # not an Edge this run started
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_module_connects_to_nothing(self):
        with open(os.path.join(ROOT, "app", "window.py"), encoding="utf-8") as f:
            text = f.read()
        for word in ("http.client", "urllib", "socket", "webbrowser", "https://"):
            self.assertNotIn(word, text, word)


class Closing(unittest.TestCase):
    """Closing the window stops Qualcite, but never while it is working."""

    def tearDown(self):
        qualcite.IN_HAND["n"] = 0
        qualcite.RUNNING.jobs.pop("check", None)

    def test_busy_is_a_job_under_way_or_a_change_in_hand(self):
        self.assertFalse(qualcite.busy())
        qualcite.IN_HAND["n"] = 1
        self.assertTrue(qualcite.busy())
        qualcite.IN_HAND["n"] = 0
        qualcite.RUNNING.jobs["check"] = {"running": True}
        self.assertTrue(qualcite.busy())
        qualcite.RUNNING.jobs["check"] = {"running": False}
        self.assertFalse(qualcite.busy())

    def watch(self, alive, busy_for):
        """Run watch_window against a stand-in server; returns how many looks it took."""
        class Httpd:
            stopped = threading.Event()

            def shutdown(self):
                self.stopped.set()
        looks = {"n": 0}

        def busy():
            looks["n"] += 1
            return looks["n"] <= busy_for
        httpd, real = Httpd(), time.sleep
        with mock.patch.object(qualcite.WINDOW, "alive", alive), mock.patch.object(qualcite, "busy", busy), \
                mock.patch.object(qualcite.time, "sleep", lambda s: real(0.005)):
            t = threading.Thread(target=qualcite.watch_window, args=(httpd, ), daemon=True)
            t.start()
            stopped = httpd.stopped.wait(3)
        return stopped, looks["n"]

    def test_a_closed_window_stops_qualcite(self):
        stopped, _n = self.watch(lambda: False, 0)
        self.assertTrue(stopped)

    def test_an_open_window_does_not(self):
        stopped, _n = self.watch(lambda: True, 0)
        self.assertFalse(stopped)

    def test_work_under_way_is_never_cut_short_and_qualcite_stops_when_it_is_done(self):
        stopped, n = self.watch(lambda: False, 20)
        self.assertTrue(stopped)
        self.assertGreater(n, 20)                        # it waited for every one of the busy looks

    def test_started_with_no_console_it_can_still_print(self):
        nowhere = []
        with mock.patch.object(sys, "stdout", None), mock.patch.object(sys, "stderr", None), \
                mock.patch.dict(qualcite.QUIET, {"on": False}):
            qualcite.quiet_start()
            self.assertTrue(qualcite.QUIET["on"])
            print("said to nobody")
            sys.stdout.flush()
            nowhere = [sys.stdout, sys.stderr]
        for f in nowhere:
            f.close()


class TheRunningProgram(unittest.TestCase):
    """A Qualcite not started in a window of its own opens no window and no browser for anyone."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-window-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True)
        cls.s = Server(cls.p["machine"])
        cls.P = "/api/p/%s/" % model.Project(cls.p["root"]).id

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_a_second_start_is_told_there_is_no_window(self):
        said = qualcite.qualcite_on(self.s.port, show=True)
        self.assertEqual((said["app"], said["window"], said["pid"]), ("Qualcite", False, 0))
        self.assertIsNone(qualcite.qualcite_on(1))       # nothing there

    def test_links_out_and_gatehouses_window_are_refused(self):
        self.assertEqual(self.s.post("/api/outside", {"href": "https://creativecommons.org/"}), {"opened": False})
        self.assertEqual(self.s.post(self.P + "gatehouse/window", {}), {"opened": False})

    def test_only_a_website_may_be_opened_outside(self):
        self.assertTrue("https://creativecommons.org/".startswith(qualcite.OUTSIDE))
        for href in ("file:///C:/Windows/win.ini", "http://example.org/", "C:\\Windows\\notepad.exe", ""):
            self.assertFalse(href.startswith(qualcite.OUTSIDE), href)


class TheLauncher(unittest.TestCase):
    def test_qualcite_cmd_starts_it_with_no_console_and_keeps_the_old_way(self):
        with open(os.path.join(ROOT, "Qualcite.cmd"), "rb") as f:
            raw = f.read()
        text = raw.decode("ascii")
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        self.assertIn('start "" pyw -3 -B app\\qualcite.py serve --window', text)
        self.assertIn('start "" pythonw -B app\\qualcite.py serve --window', text)
        self.assertIn('if /i "%~1"=="console" goto console', text)
        self.assertIn("serve --open", text)


if __name__ == "__main__":
    unittest.main()
