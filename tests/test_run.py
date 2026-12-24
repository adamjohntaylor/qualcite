#!/usr/bin/env python3
"""Tests on step 6 of the build of version 3 (docs/DESIGN-history.md section 16, "Step 6 as built"):
Qualcite starting and stopping the model server itself, the mishearing pass that writes its
rows into the table, and the unattended run from a settled table to a built site.

    python -B -m unittest tests.test_run -v

Run on the synthetic study. Every name in it is invented. The model is the scripted
stand-in, and the server's PROGRAM is a stand-in too (tests/fake_server.py), since no real
one is in a session's workspace: Python is named as the program and the script's path is put
in modelserver.BEFORE, which is empty in use. Needs openpyxl.
"""
import io
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIPE = os.path.join(ROOT, "app", "pipeline")
for d in (os.path.join(ROOT, "tools"), os.path.join(ROOT, "app"), PIPE, os.path.join(ROOT, "tests")):
    if d not in sys.path:
        sys.path.insert(0, d)
import make_synthetic_study as syn      # noqa: E402
import draft                            # noqa: E402
import handover                         # noqa: E402
import localmodel as lm                 # noqa: E402
import model                            # noqa: E402
import modelserver                      # noqa: E402
import qualcite                         # noqa: E402
import unattended                       # noqa: E402
from fake_model import Fake             # noqa: E402
from study import Study                 # noqa: E402

STAND_IN = os.path.join(ROOT, "tests", "fake_server.py")
LEO = "GMT20260316-020000_Recording.transcript.vtt"
MISHEARD = [["Walter Brook", "Wattlebrook Community Garden", False, ""],
            ["Wattle Brooke", "Wattlebrook Community Garden", False, ""],
            ["Heather", "Quillfeather", True, "letter"]]


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def config_at(folder, port=None, paths=True):
    """A model.json in `folder` whose server is the stand-in program."""
    cfg = lm.Config(os.path.join(folder, "model.json"))
    gguf = os.path.join(folder, "stand-in.gguf")
    with open(gguf, "w") as f:
        f.write("not a model")
    cfg.setup("http://127.0.0.1:%d" % (port or free_port()), server=sys.executable if paths else "",
              model_file=gguf if paths else "")
    return cfg


class Env:
    """Environment variables for the stand-in, put back afterwards."""

    def __init__(self, **kw):
        self.kw = kw

    def __enter__(self):
        self.old = {k: os.environ.get(k) for k in self.kw}
        for k, v in self.kw.items():
            os.environ[k] = str(v)

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class TheServer(unittest.TestCase):
    """Qualcite starts the model server itself, and stops only what it started."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-server-")
        self.before = list(modelserver.BEFORE)
        modelserver.BEFORE[:] = [STAND_IN]
        self.cfg = config_at(self.tmp)

    def tearDown(self):
        modelserver.BEFORE[:] = self.before
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_1_in_use_nothing_stands_between_the_program_and_its_words(self):
        self.assertEqual(self.before, [])

    def test_2_the_command_holds_the_words_that_shut_the_server_in_and_never_the_key(self):
        modelserver.BEFORE[:] = []
        cmd = modelserver.command(self.cfg)
        self.assertEqual(cmd[0], sys.executable)
        for word in ("--offline", "--no-webui", "--no-slots"):
            self.assertIn(word, cmd)
        self.assertEqual(cmd[cmd.index("--host") + 1], "127.0.0.1")
        self.assertEqual(cmd[cmd.index("--port") + 1], str(lm.loopback_address(self.cfg.url)[1]))
        self.assertEqual(cmd[cmd.index("--api-key-file") + 1], self.cfg.key_file())
        self.assertEqual(cmd[cmd.index("-np") + 1], "1")
        self.assertTrue(self.cfg.key)
        self.assertNotIn(self.cfg.key, " ".join(cmd))
        self.assertNotIn(self.cfg.key, modelserver.shown(self.cfg))
        for word in cmd:                                   # nothing that reaches the network is asked for
            self.assertNotIn(word, ("-hf", "-mu", "-dr", "--connect", "--ui-mcp-proxy", "--api-key"))

    def test_3_no_server_running_so_one_is_started_and_stopped_when_the_run_ends(self):
        log = os.path.join(self.tmp, "started.jsonl")
        self.assertFalse(lm.status(self.cfg)["answering"])
        with Env(QUALCITE_FAKE_SERVER_LOG=log):
            with modelserver.Running(self.cfg, wait=60, poll=0.1) as server:
                st = lm.ready(self.cfg)                    # set up, answering, takes the key, refuses without it
                self.assertTrue(server.facts["started by Qualcite"])
                self.assertEqual(st["model_file"], "stand-in.gguf")
                self.assertNotIn(self.cfg.key, server.facts["command"])
        self.assertFalse(lm.status(self.cfg)["answering"])  # stopped: it was Qualcite's
        with open(log, encoding="utf-8") as f:
            argv = json.loads(f.readline())["argv"]
        self.assertNotIn(self.cfg.key, " ".join(argv))     # the stand-in was never handed the key on its command line

    def test_4_a_server_already_running_is_used_as_found_and_never_stopped(self):
        fake = Fake("good", key=self.cfg.key, port=lm.loopback_address(self.cfg.url)[1])
        try:
            with modelserver.Running(self.cfg, wait=30, poll=0.1) as server:
                self.assertFalse(server.facts["started by Qualcite"])
                self.assertEqual(server.facts["command"], "")
                fake.httpd.shutdown()                      # it falls over: not Qualcite's to start again
                fake.httpd.server_close()
                self.assertFalse(server.again())
                self.assertIsNone(server.proc)
        finally:
            try:
                fake.stop()
            except Exception:
                pass

    def test_5_a_server_found_running_without_a_key_is_not_used_and_not_replaced(self):
        fake = Fake("good", key="", port=lm.loopback_address(self.cfg.url)[1])
        try:
            with self.assertRaises(lm.Refused) as e:
                with modelserver.Running(self.cfg, wait=30, poll=0.1):
                    pass
            self.assertIn("without a key", str(e.exception))
            self.assertTrue(lm.status(self.cfg)["answering"])     # still there: Qualcite did not touch it
        finally:
            fake.stop()

    def test_6_a_server_qualcite_started_that_falls_over_is_started_again(self):
        with modelserver.Running(self.cfg, wait=60, poll=0.1) as server:
            server.proc.kill()
            server.proc.wait(15)
            self.assertFalse(lm.status(self.cfg)["answering"])
            self.assertTrue(server.again())
            self.assertEqual(server.facts["started again"], 1)
            lm.ready(self.cfg)
        self.assertFalse(lm.status(self.cfg)["answering"])

    def test_7_neither_file_may_be_in_a_onedrive_folder_and_both_must_be_there(self):
        od = os.path.join(self.tmp, "OneDrive - A University")
        os.makedirs(od)
        inside = os.path.join(od, "model.gguf")
        shutil.copyfile(self.cfg.model_file, inside)
        with Env(OneDrive=od):
            self.assertEqual(modelserver.can_start(self.cfg), "")
            self.cfg.setup(model_file=inside)
            self.assertIn("OneDrive", modelserver.can_start(self.cfg))
            with self.assertRaises(lm.Refused):
                modelserver.Running(self.cfg, wait=5).start()
            self.assertFalse(lm.status(self.cfg)["answering"])
        self.cfg.setup(model_file=os.path.join(self.tmp, "gone.gguf"))
        self.assertIn("is not at the place", modelserver.can_start(self.cfg))
        self.cfg.setup(model_file="")
        self.assertIn("does not say where", modelserver.can_start(self.cfg))

    def test_8_a_program_that_stops_at_once_is_said_plainly(self):
        self.cfg.setup(url="http://127.0.0.1:%d" % free_port())
        modelserver.BEFORE[:] = [STAND_IN, "--not-a-word-the-server-knows"]
        with self.assertRaises(lm.Refused) as e:
            modelserver.Running(self.cfg, wait=30, poll=0.1).start()
        self.assertIn("stopped as soon as it was started", str(e.exception))

    @unittest.skipUnless(os.name == "nt", "Windows' number for a missing file")
    def test_8a_a_program_that_lacks_a_file_of_windows_is_said_plainly_and_at_once(self):
        # 6.1.0: on a new Windows llama-server lacked MSVCP140.dll; Windows showed a box and Qualcite waited five minutes
        self.cfg.setup(url="http://127.0.0.1:%d" % free_port())
        modelserver.BEFORE[:] = ["-c", "import ctypes; ctypes.windll.kernel32.ExitProcess(0xC0000135)"]
        t0 = time.time()
        with self.assertRaises(lm.Refused) as e:
            modelserver.Running(self.cfg, wait=60, poll=0.1).start()
        self.assertIn("Visual C++ runtime", str(e.exception))
        self.assertIn("Setup.cmd", str(e.exception))
        self.assertLess(time.time() - t0, 30)

    def test_8b_the_command_line_says_what_a_test_of_the_model_found(self):
        out = io.StringIO()
        with redirect_stdout(out):
            good = qualcite.model_tested({"ok": True, "why": "", "checks": {
                "answering": True, "key_accepted": True, "asks_for_key": True, "chosen": True, "digest": "matches"}})
            bad = qualcite.model_tested({"ok": False, "why": modelserver.NO_RUNTIME, "checks": None})
        self.assertEqual((good, bad), (0, 1))
        self.assertIn("The model works.", out.getvalue())
        self.assertIn("does NOT work", out.getvalue())
        self.assertIn("Visual C++ runtime", out.getvalue())

    def test_9_the_settings_keep_the_two_paths_and_the_page_is_told_whether_qualcite_can_start_it(self):
        old = qualcite.DESK.machine_file
        qualcite.DESK.machine_file = os.path.join(self.tmp, "projects.json")
        try:
            modelserver.BEFORE[:] = []
            st = qualcite.model_setup({"server": sys.executable, "model_file": self.cfg.model_file})
            self.assertEqual(st["can_start"], "")
            self.assertIn("--no-slots", st["start_command"])
            self.assertNotIn(lm.Config(os.path.join(self.tmp, "model.json")).key, json.dumps(st))
            with self.assertRaises(model.ModelError):
                qualcite.model_setup({"model_file": os.path.join(self.tmp, "nowhere.gguf")})
            st = qualcite.model_setup({"server": ""})
            self.assertIn("does not say where", st["can_start"])
        finally:
            qualcite.DESK.machine_file = old

    def test_9a_how_the_last_start_went_is_kept_for_the_settings_page(self):
        # 5.0.0: the server is seldom running when the Settings page looks, so what the page says is how its last use went
        self.assertIsNone(modelserver.last(self.cfg))
        with modelserver.Running(self.cfg, wait=60, poll=0.1, purpose="a run"):
            pass
        rec = modelserver.last(self.cfg)
        self.assertEqual((rec["for"], rec["ok"], rec["started by Qualcite"], rec["why"]), ("a run", True, True, ""))
        self.assertRegex(rec["when"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")
        self.assertFalse(lm.status(self.cfg)["answering"])
        modelserver.BEFORE[:] = [STAND_IN, "--not-a-word-the-server-knows"]       # a program that stops at once
        with self.assertRaises(lm.Refused):
            modelserver.Running(self.cfg, wait=30, poll=0.1, purpose="a run").start()
        rec = modelserver.last(self.cfg)
        self.assertEqual((rec["for"], rec["ok"]), ("a run", False))
        self.assertTrue(rec["why"])
        with open(modelserver.last_path(self.cfg), encoding="utf-8") as f:
            self.assertNotIn(self.cfg.key, f.read())

    def test_9b_test_the_model_now_starts_it_asks_what_it_is_and_stops_it(self):
        old = qualcite.DESK.machine_file
        qualcite.DESK.machine_file = os.path.join(self.tmp, "projects.json")
        try:
            st = qualcite.model_test()
            self.assertFalse(st["answering"])                  # stopped again: Qualcite started it
            rec = st["last"]
            self.assertEqual((rec["for"], rec["started by Qualcite"]), ("a test", True))
            self.assertEqual((rec["checks"]["answering"], rec["checks"]["key_accepted"], rec["checks"]["asks_for_key"]), (True, True, True))
            self.assertFalse(rec["ok"])                        # the stand-in is not the model Qualcite was measured with
            self.assertNotEqual(rec["checks"]["digest"], "matches")
            self.assertNotIn(self.cfg.key, json.dumps(st))
            self.assertEqual(qualcite.model_status()["last"], rec)
            modelserver.BEFORE[:] = [STAND_IN, "--not-a-word-the-server-knows"]       # it cannot be started: said, kept, nothing left running
            st = qualcite.model_test()
            self.assertEqual((st["last"]["for"], st["last"]["ok"], st["answering"]), ("a test", False, False))
            self.assertIn("stopped as soon as it was started", st["last"]["why"])
        finally:
            qualcite.DESK.machine_file = old


class TheRun(unittest.TestCase):
    """One study, in order: a run stopped part-way, taken up to the end, then run again."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-run-")
        cls.p = p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True, hard=True, long=True)
        cls.before = list(modelserver.BEFORE)
        modelserver.BEFORE[:] = [STAND_IN]
        cls.old_machine = qualcite.DESK.machine_file
        qualcite.DESK.machine_file = p["machine"]
        qualcite.DESK.__init__(p["machine"])
        cls.cfg = config_at(os.path.dirname(p["machine"]))
        cls.log = os.path.join(cls.tmp, "started.jsonl")
        cls.env = Env(QUALCITE_FAKE_SERVER_LOG=cls.log, QUALCITE_FAKE_SERVER_MISHEARINGS=json.dumps(MISHEARD))
        cls.env.__enter__()
        cls.st = Study(p["root"])
        cls.L = p["locked"]
        cls.results = {}

    @classmethod
    def tearDownClass(cls):
        cls.env.__exit__()
        modelserver.BEFORE[:] = cls.before
        qualcite.DESK.__init__(cls.old_machine)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def prep(self):
        return model.Prepare(model.Project(self.p["root"]), model.Machine(self.p["machine"]))

    def test_01_stopped_part_way_it_says_so_and_stops_the_server_it_started(self):
        seen = {"tidy": 0}

        def say(done, of, what):
            if what.startswith("tidying the wording, 3 of"):
                seen["tidy"] += 1
        r = qualcite.run_now(self.st, say, lambda: seen["tidy"] > 0)
        self.assertFalse(r["ok"])
        self.assertTrue(r["stopped"])
        self.assertEqual(r["at"], "tidy")
        self.assertFalse(lm.status(self.cfg)["answering"])
        self.assertIn("mishearings", r["parts"])
        self.assertNotIn("site", r["parts"])
        last = unattended.last_run(self.L)
        self.assertTrue(last["stopped"])
        self.assertEqual(last["stopped at"], "tidy")

    def test_02_run_again_it_takes_up_where_it_stopped_and_ends_with_a_built_site(self):
        seen = []                                   # 2.9.36: the four numbers the page's progress bar is drawn from
        said = []                                   # 3.1.0: every part says how far it is, for its own bar
        r = self.results["full"] = qualcite.run_now(self.st, say=lambda *a: said.append(a),
                                                    within=lambda *a: seen.append(a))
        self.assertTrue(r["ok"], r)
        for i, name in enumerate(unattended.PARTS):
            self.assertTrue([a for a in said if a[0] == i and a[2].startswith(unattended.SAYS[name] + ", ")
                             and a[2].endswith(" of %s" % a[2].rsplit(" ", 1)[1])], (name, said[:12]))
        steps = {a[2] for a in said}
        self.assertIn("%s, 4 of 4" % unattended.SAYS["site"], steps)                  # the site's four steps
        self.assertIn("%s, 4 of 4" % unattended.SAYS["qdpx"], steps)
        self.assertIn("%s, 3 of 3" % unattended.SAYS["the model"], steps)
        self.assertIn("%s, 7 of 7" % unattended.SAYS["apply"], steps)                 # transcript by transcript
        self.assertIn("%s, 7 of 7" % unattended.SAYS["twins"], steps)
        self.assertIn("%s, 7 of 7" % unattended.SAYS["project"], steps)
        self.assertTrue(all(len(a) == 4 and all(isinstance(v, int) for v in a) for a in seen), seen[:5])
        self.assertGreaterEqual(seen.count((0, 0, 0, 0)), len(unattended.PARTS))      # each part starts empty
        of = max(a[1] for a in seen)
        self.assertGreater(of, 1)                                                     # interview by interview
        self.assertTrue(all(0 <= a[0] < a[1] for a in seen if a[1]), seen[:5])
        self.assertIn((of - 1, of, 0, 0), seen)                                       # as far as the last one
        self.assertTrue(any(a[3] for a in seen))                                      # and piece by piece in tidying
        self.assertTrue(all(0 <= a[2] < a[3] for a in seen if a[3]), seen[:5])
        self.assertEqual(list(r["parts"]), list(unattended.PARTS))
        m, t = r["parts"]["mishearings"], r["parts"]["tidy"]
        self.assertEqual(m["transcripts read before (not read again)"], m["transcripts"])   # read in the first run
        self.assertEqual(m.get("into your table: rows added", 0), 0)                        # and written then
        self.assertGreater(t["pieces answered before (not asked again)"], 0)
        self.assertEqual(t["transcripts"], 7)
        self.assertEqual(r["parts"]["twins"]["transcripts"], 7)
        self.assertTrue(os.path.isfile(os.path.join(self.L, "web", "index.html")))
        self.assertFalse(lm.status(self.cfg)["answering"])
        st = Study(self.p["root"])
        self.assertEqual({s["built"]["mode"] for s in st.sources if not s.get("missing")}, {"model"})
        self.assertTrue(any(f.endswith(".qdpx") for f in os.listdir(os.path.join(self.p["root"], "qdpx"))))

    def test_03_the_mishearings_went_into_the_table_unreviewed_within_the_limits(self):
        rows = self.prep().table_object().model_rows()
        by = {r["term"]: r for r in rows}
        self.assertEqual(set(by), {"Walter Brook", "Wattle Brooke", "Heather"})
        self.assertEqual(by["Walter Brook"]["normal"], "Wattlebrook Community Garden")
        self.assertFalse(by["Walter Brook"].get("only"))
        self.assertTrue(by["Heather"]["only"])                    # limit 1: an ordinary name, only where it was found
        self.assertEqual(set(by["Heather"]["only"]), {(LEO.casefold(), 8)})
        self.assertEqual(handover.n_unreviewed(Study(self.p["root"])), 3)

    def test_04_the_export_for_outside_coding_waits_on_the_review_and_the_site_did_not(self):
        with self.assertRaises(ValueError) as e:
            qualcite.export_gate(Study(self.p["root"]))
        self.assertIn("still need checking", str(e.exception))
        self.assertTrue(os.path.isfile(os.path.join(self.L, "web", "index.html")))

    def test_05_the_twin_reads_the_mishearing_as_the_name_it_was_and_the_neighbour_keeps_hers(self):
        twins = os.path.join(self.p["root"], "work", "twin")
        text = "\n".join(open(os.path.join(twins, f), encoding="utf-8").read() for f in os.listdir(twins))
        for leak in ("Walter Brook", "Wattle Brooke", "Wattlebrook", "Heather", "Quillfeather"):
            self.assertNotIn(leak, text)

    def test_06_the_report_and_the_record_say_what_was_done_and_what_made_it(self):
        r = self.results["full"]
        rep = r["report"]
        self.assertEqual(rep["interviews tidied"], 7)
        self.assertEqual(rep["twins made"], 7)
        self.assertEqual(rep["pieces as the model tidied them (kept)"] +
                         rep["pieces put back to the wording as it was (reverted)"] +
                         rep["pieces not sent (under four words, or written like a placeholder)"], rep["pieces"])
        self.assertIn("share of words changed in kept pieces (%)", rep)
        self.assertEqual(rep[model.UNREVIEWED_COUNT], 3)
        last = unattended.last_run(self.L)
        self.assertTrue(last["ok"])
        self.assertEqual(last["model file"], "stand-in.gguf")
        self.assertEqual(last["model file sha256"], lm.sha256_of(self.cfg.model_file))
        self.assertTrue(last["server started by Qualcite"])
        cmd = last["server command (the key is read from a file and is not in it)"]
        self.assertIn("--offline", cmd)
        self.assertIn("--api-key-file", cmd)
        self.assertNotIn(self.cfg.key, json.dumps(last))
        self.assertEqual(last["prompts"], {"mishearings": draft.MISHEAR, "tidy": qualcite.tidying.PROMPT})
        self.assertEqual(last["seed"], lm.SEED)
        self.assertEqual(last["piece words"], qualcite.tidying.PIECE_WORDS)
        self.assertIn("new words in a row", last["bounds"])
        self.assertEqual(set(last["seconds for each part"]), set(unattended.PARTS))

    def test_07_what_crossed_to_the_project_folder_is_numbers_and_no_name(self):
        rec = os.path.join(self.p["root"], "records")
        runs = [f for f in os.listdir(rec) if f.endswith("_run.json")]
        self.assertTrue(runs)
        for f in os.listdir(rec):
            if not re.match(r"\d{8}-\d{6}_|unreviewed", f):
                continue                                   # sources.json and qdpx.json are older and have their own shape
            with open(os.path.join(rec, f), encoding="utf-8") as fh:
                d = json.load(fh)
            self.assertEqual(sorted(d), ["counts", "ok", "step", "when"], f)
            for k, v in d["counts"].items():
                self.assertIsInstance(v, int, "%s: %s" % (f, k))
        leaks = syn.LEAKS + syn.LONG_LEAKS + ["Leopold", "Marchetti", "Walter Brook", "Wattle Brooke", "Heather"]
        for d, _dirs, files in os.walk(self.p["root"]):
            for f in files:
                with open(os.path.join(d, f), "rb") as fh:
                    text = fh.read().decode("utf-8", "replace")
                for leak in leaks:
                    self.assertNotIn(leak, text, "%s in %s" % (leak, os.path.join(d, f)))

    def test_08_run_a_third_time_nothing_is_asked_and_nothing_changes(self):
        twins = os.path.join(self.p["root"], "work", "twin")
        was = {f: open(os.path.join(twins, f), "rb").read() for f in os.listdir(twins)}
        r = qualcite.run_now(self.st)
        self.assertTrue(r["ok"])
        t = r["parts"]["tidy"]
        self.assertEqual(t.get("questions asked", 0), 0)
        self.assertEqual(t["pieces answered before (not asked again)"], t["pieces sent"])
        self.assertEqual(r["parts"]["mishearings"].get("into your table: rows added", 0), 0)
        self.assertEqual(r["parts"]["twins"].get("twins written", 0), 0)
        self.assertEqual(r["parts"]["project"]["unchanged"], 7)
        self.assertEqual(was, {f: open(os.path.join(twins, f), "rb").read() for f in os.listdir(twins)})
        self.assertEqual(len(self.prep().table_object().model_rows()), 3)

    def test_09_a_row_the_researcher_removed_is_not_made_again(self):
        prep = self.prep()
        row = next(r for r in prep.table_object().model_rows() if r["term"] == "Wattle Brooke")
        self.assertTrue(prep.remove_row(row["sheet"], row["term"])["ok"])
        draft.removed(self.L, row["term"], row["normal"])
        r = qualcite.run_now(self.st)
        self.assertTrue(r["ok"])
        self.assertEqual({x["term"] for x in self.prep().table_object().model_rows()}, {"Walter Brook", "Heather"})
        self.assertEqual(r["parts"]["mishearings"]["removed by you before (not made again)"], 1)

    def test_09b_one_part_by_itself_is_done_as_the_run_would_and_is_not_a_run(self):
        runs = len(unattended.record(self.L)["runs"])
        last = unattended.last_run(self.L)
        r = qualcite.run_now(self.st, only="twins")                   # no model is asked for a part that needs none
        self.assertTrue(r["ok"], r)
        self.assertEqual(list(r["parts"]), ["twins"])
        self.assertEqual(r["only"], "twins")
        r = qualcite.run_now(self.st, only="tidy")                    # the server is started for it, and stopped after
        self.assertTrue(r["ok"], r)
        self.assertEqual(list(r["parts"]), ["tidy"])
        self.assertEqual(r["parts"]["tidy"].get("questions asked", 0), 0)
        self.assertEqual(lm.status(self.cfg)["answering"], False)
        for name in ("the model", "apply", "project", "qdpx", "site"):
            r = qualcite.run_now(self.st, only=name)
            self.assertTrue(r["ok"], (name, r))
            self.assertEqual(list(r["parts"]), [name])
        self.assertEqual(len(unattended.record(self.L)["runs"]), runs)          # the report is that of the last whole run
        self.assertEqual(unattended.last_run(self.L)["when"], last["when"])
        with self.assertRaises(ValueError):
            qualcite.run_now(self.st, only="everything")
        made = [f for f in os.listdir(os.path.join(self.p["root"], "records")) if f.endswith("_part.json")]
        self.assertTrue(made)
        for f in made:                                                # numbers only crossed to the project folder
            text = open(os.path.join(self.p["root"], "records", f), encoding="utf-8").read()
            for leak in syn.LEAKS + ["Leopold", "Walter Brook", "Heather", self.cfg.key]:
                self.assertNotIn(leak, text)

    def test_09c_one_part_from_the_page_reports_its_counts_and_leaves_the_report_alone(self):
        last = unattended.last_run(self.L)
        r = qualcite.RUNNING.start(self.st, "site")
        self.assertEqual(r["only"], "site")
        qualcite.RUNNING.wait(self.st, 300)
        s = qualcite.RUNNING.status(self.st)
        self.assertFalse(s["running"])
        self.assertEqual(s["error"], "")
        self.assertEqual((s["one"]["part"], s["one"]["ok"]), ("site", True))
        self.assertTrue(s["one"]["counts"])
        self.assertEqual(s["last"]["when"], last["when"])
        self.assertNotIn(self.cfg.key, json.dumps(s))
        out = io.StringIO()
        with redirect_stdout(out):
            code = qualcite.main(["--machine", self.p["machine"], "run", self.p["root"], "--only", "qdpx"])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("done by itself", out.getvalue())

    def test_10_the_command_line_prints_counts_only(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = qualcite.main(["--machine", self.p["machine"], "run", self.p["root"]])
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        self.assertIn("the run is finished and the site is built", text)
        for leak in syn.LEAKS + ["Leopold", "Walter Brook", "Heather", self.cfg.key]:
            self.assertNotIn(leak, text)


class WhenItGoesWrong(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-run2-")
        self.p = syn.copy_of(os.path.join(self.tmp, "study"), "table", quiet=True)
        self.before = list(modelserver.BEFORE)
        modelserver.BEFORE[:] = [STAND_IN]
        self.old_machine = qualcite.DESK.machine_file
        qualcite.DESK.__init__(self.p["machine"])
        self.st = Study(self.p["root"])

    def tearDown(self):
        modelserver.BEFORE[:] = self.before
        qualcite.DESK.__init__(self.old_machine)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_1_the_server_falls_over_mid_run_is_started_again_and_the_run_finishes(self):
        cfg = config_at(os.path.dirname(self.p["machine"]))
        died = os.path.join(self.tmp, "died")
        with Env(QUALCITE_FAKE_SERVER_DIE=12, QUALCITE_FAKE_SERVER_DIED=died):
            r = unattended.run(model.Prepare(self.st.p, model.Machine(self.p["machine"])), cfg,
                               qualcite.run_parts(self.st), version="test", pause=0.2, wait=60)
        self.assertTrue(os.path.exists(died))
        self.assertTrue(r["ok"], r)
        last = unattended.last_run(self.p["locked"])
        self.assertEqual(last["server started again"], 1)
        self.assertFalse(lm.status(cfg)["answering"])
        self.assertTrue(os.path.isfile(os.path.join(self.p["locked"], "web", "index.html")))

    def test_2_no_server_and_nowhere_to_find_one_nothing_is_done_and_it_says_why(self):
        config_at(os.path.dirname(self.p["machine"]), paths=False)
        with self.assertRaises(model.ModelError) as e:
            qualcite.run_now(self.st)
        self.assertIn("does not say where", str(e.exception))
        self.assertFalse(os.path.isfile(os.path.join(self.p["locked"], "tidied", "record.json")))

    def test_3_a_server_someone_else_started_that_stops_answering_ends_the_run_and_is_not_started(self):
        cfg = config_at(os.path.dirname(self.p["machine"]))
        fake = Fake("good", key=cfg.key, port=lm.loopback_address(cfg.url)[1])
        state = {"n": 0}

        def say(done, of, what):
            if what.startswith("tidying") and not state["n"]:
                state["n"] = 1
                fake.httpd.shutdown()
                fake.httpd.server_close()
        r = unattended.run(model.Prepare(self.st.p, model.Machine(self.p["machine"])), cfg,
                           qualcite.run_parts(self.st), say, version="test", pause=0.2, wait=20)
        self.assertFalse(r["ok"])
        self.assertIn("could not be started again", r["why"])
        self.assertEqual(r["at"], "tidy")
        last = unattended.last_run(self.p["locked"])
        self.assertFalse(last["server started by Qualcite"])
        self.assertEqual(last["server started again"], 0)

    def test_4_while_the_model_drafts_the_table_the_run_does_not_start_and_the_other_way_round(self):
        cfg = config_at(os.path.dirname(self.p["machine"]))
        fake = Fake("good", key=cfg.key, port=lm.loopback_address(cfg.url)[1])
        try:
            qualcite.RUNNING.jobs[self.st.p.id] = {"running": True}
            with self.assertRaises(ValueError):
                qualcite.DRAFTING.start(self.st)
            qualcite.RUNNING.jobs.pop(self.st.p.id)
            qualcite.DRAFTING.jobs[self.st.p.id] = {"running": True}
            with self.assertRaises(ValueError):
                qualcite.RUNNING.start(self.st)
        finally:
            qualcite.DRAFTING.jobs.pop(self.st.p.id, None)
            qualcite.RUNNING.jobs.pop(self.st.p.id, None)
            fake.stop()

    def test_5_started_from_the_page_it_runs_in_the_background_and_reports(self):
        cfg = config_at(os.path.dirname(self.p["machine"]))
        r = qualcite.RUNNING.start(self.st)
        self.assertTrue(r["running"])
        qualcite.RUNNING.wait(self.st, 300)
        s = qualcite.RUNNING.status(self.st)
        self.assertFalse(s["running"])
        self.assertEqual(s["error"], "")
        self.assertEqual(s["what"], "finished")
        self.assertTrue(s["last"]["ok"])
        self.assertEqual(s["last"]["report"]["twins made"], 4)
        self.assertNotIn(cfg.key, json.dumps(s))
        self.assertIn("run", qualcite.prep_status(self.st))


class TheMeasuringTool(unittest.TestCase):
    def test_measure_run_goes_through_with_the_stand_in_and_prints_counts_only(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import measure_run
        tmp = tempfile.mkdtemp(prefix="qualcite-measure-")
        before = list(modelserver.BEFORE)
        modelserver.BEFORE[:] = [STAND_IN]
        try:
            cfg = config_at(tmp)
            out = io.StringIO()
            with Env(QUALCITE_FAKE_SERVER_MISHEARINGS=json.dumps(MISHEARD)), redirect_stdout(out):
                code = measure_run.main(["--label", "test", "--config", cfg.path, "--out", os.path.join(tmp, "out")])
            text = out.getvalue()
            self.assertEqual(code, 0, text)
            self.assertIn("the server was started by Qualcite", text)
            self.assertIn("twins read", text)
            self.assertNotIn(cfg.key, text)
            for leak in syn.LEAKS + ["Leopold", "Walter Brook"]:
                self.assertNotIn(leak, text)
            rec = [f for f in os.listdir(os.path.join(tmp, "out")) if f.endswith(".json")]
            self.assertEqual(len(rec), 1)
            d = json.load(open(os.path.join(tmp, "out", rec[0]), encoding="utf-8"))
            self.assertEqual(d["summary"]["rows the model made for mishearings"], 3)
            self.assertEqual(d["summary"]["a server is answering after the run (0 if Qualcite started it and stopped it)"], 0)
            self.assertNotIn(cfg.key, json.dumps(d))
        finally:
            modelserver.BEFORE[:] = before
            shutil.rmtree(tmp, ignore_errors=True)


class ManyRows(unittest.TestCase):
    def test_rows_go_into_the_table_together_with_one_backup_and_the_same_refusals(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-many-")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "table", quiet=True)
            prep = model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))
            backups = os.path.join(p["locked"], "backups")
            n0 = len(os.listdir(backups)) if os.path.isdir(backups) else 0
            have = next(e for e in prep.table_object().entries if e["kind"] == "other" and not e["derived"])
            r = prep.add_many([
                {"sheet": "Organisations", "term": "Zebra Finch Hall", "substitution": "[hall A]", "form": "test",
                 "normal": "Zebrafinch Hall", "source": "local model"},
                {"sheet": "Places", "term": "Quoll Street", "substitution": "[street A]", "form": "test"},
                {"sheet": have["sheet"], "term": have["term"], "substitution": "[something else]", "form": "test"},
                {"sheet": have["sheet"], "term": have["term"], "substitution": have["repl"], "form": "test"}])
            self.assertTrue(r["ok"], r["out"])
            self.assertEqual(r["counts"], {"rows added": 2, "rows already there given more cues": 0,
                                           "rows already in the table": 1, "rows not added (a clash with the table)": 1})
            self.assertNotIn("Zebra", r["out"])                    # counts only are printed
            self.assertLessEqual(len(os.listdir(backups)) - n0, 1)
            self.assertFalse(os.path.exists(os.path.join(p["locked"], "draft", "rows-to-add.json")))
            self.assertEqual([x["term"] for x in prep.table_object().model_rows()], ["Zebra Finch Hall"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
