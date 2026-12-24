#!/usr/bin/env python3
"""Tests on step 7 of the build of version 3 (docs/DESIGN-history.md section 16, "Step 7 as built"):
the second look at the anonymised twins by the model on this computer, which takes the
place of the outside second look before an export.

    python -B -m unittest tests.test_look -v

Run on the synthetic study with its harder interviews. Every name in it is invented. The
model is the scripted stand-in. Needs openpyxl.
"""
import io
import json
import os
import shutil
import sys
import tempfile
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
import qualcite                         # noqa: E402
import secondlook                       # noqa: E402
import sources                          # noqa: E402
import tidying                          # noqa: E402
import twin                             # noqa: E402
from fake_model import Fake             # noqa: E402
from study import Study                 # noqa: E402

# what the scripted model "finds" in a twin, beside every capitalised word outside square brackets
FINDS = [("shed meeting", "programme", "g-shed", "shed meeting", False),
         ("saltbush collective", "organisation", "g-salt", "saltbush collective", False),
         ("ottoline", "person", "g-ott", "ottoline", False),
         # tidying took an "um" out of this passage, so the twin's wording is not the raw transcript's
         ("retired from the, the post office", "role", "g-po", "", False)]


class SecondLook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-look-")
        cls.p = p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True, hard=True)
        cls.old_machine = qualcite.DESK.machine_file
        qualcite.DESK.__init__(p["machine"])
        cls.machine = model.Machine(p["machine"])
        cls.prep = prep = model.Prepare(model.Project(p["root"]), cls.machine)
        assert prep.apply()["ok"]
        cls.fake = Fake("good", key="k", finds=FINDS)
        cls.cfg = lm.Config(os.path.join(os.path.dirname(p["machine"]), "model.json"))
        cls.cfg.setup(cls.fake.url)
        cls.cfg.d["key"] = "k"
        cls.cfg.save()
        assert tidying.run(prep, cls.cfg)["ok"]
        assert twin.make(prep)["ok"]
        cls.st = Study(p["root"])
        assert sources.bring_in(cls.st)["ok"]
        cls.L = p["locked"]

    @classmethod
    def tearDownClass(cls):
        cls.fake.stop()
        qualcite.DESK.__init__(cls.old_machine)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_the_look_is_a_choice_the_export_does_not_wait_for_it(self):
        # until 2.9.37 the export refused here; Adam, 2026-12-14: "make it a choice rather than a gate"
        self.assertEqual(secondlook.state(self.st)["looked at in their present wording"], 0)
        qualcite.export_gate(self.st)                      # nothing waits for the researcher, so nothing holds it
        with self.assertRaises(ValueError) as e:           # what used to be asked is still there to ask
            secondlook.gate(self.st)
        self.assertTrue(str(e.exception).startswith(secondlook.NOT_LOOKED))

    def test_02_the_look_reads_every_twin_and_only_numbers_come_back(self):
        r = type(self).r = secondlook.run(self.prep, self.st, self.cfg, first_third=handover.next_marker(self.st))
        self.assertTrue(r["ok"])
        c = r["counts"]
        self.assertEqual(c["twins read"], 6)
        for v in c.values():
            self.assertIsInstance(v, int)
        self.assertEqual(secondlook.state(self.st)["looked at in their present wording"], 6)

    def test_03_what_qualcite_itself_wrote_is_taken_off_the_list(self):
        c = self.r["counts"]
        self.assertGreater(c["replacements Qualcite itself made (taken off)"], 0)
        rows = draft.rows(self.L)
        terms = {r["term"] for r in rows}
        table = self.prep.table_object()
        own = secondlook.own_words(table)
        for t in terms:
            self.assertNotIn(t.casefold(), own)
            self.assertNotIn("[", t)
        for rec in table.participants.values():            # no participant's code or pseudonym is offered as a find
            self.assertNotIn(rec["pseudonym"], terms)

    def test_04_what_was_missed_comes_to_the_list_step_2_already_has_in_the_raw_wording(self):
        rows = {r["term"]: r for r in draft.rows(self.L)}
        for term in ("shed meeting", "saltbush collective", "ottoline"):
            self.assertIn(term, rows)
            self.assertIn("reading the anonymised twin", rows[term]["why"])
            self.assertEqual(rows[term]["origin"], "local")
        self.assertTrue(rows["ottoline"]["substitution"].startswith("[third party "))
        self.assertTrue(rows["saltbush collective"]["substitution"].startswith("["))
        self.assertEqual(self.r["counts"]["suggestions added to the list in step 3"], len(rows))
        self.assertEqual(self.prep.table_object().model_rows(), [])       # nothing went into the table unasked

    def test_05_wording_that_is_not_in_the_raw_transcript_as_written_is_listed_for_the_researcher(self):
        d = json.load(open(secondlook.unplaced_path(self.st.p), encoding="utf-8"))
        self.assertEqual([x["text"] for x in d["items"]], ["retired from the, the post office"])
        self.assertTrue(d["items"][0]["twin"] and d["items"][0]["time"])
        self.assertEqual(self.r["counts"]["not in the raw transcript as written (listed for you to find)"], 1)
        self.assertEqual(secondlook.state(self.st)["left for you to find in the transcript"], 1)

    def test_06_nothing_with_a_real_name_crossed_to_the_project_folder(self):
        leaks = syn.LEAKS + ["Leopold", "Marchetti"]
        for d, _dirs, files in os.walk(self.p["root"]):
            for f in files:
                with open(os.path.join(d, f), "rb") as fh:
                    text = fh.read().decode("utf-8", "replace")
                for leak in leaks:
                    self.assertNotIn(leak, text, "%s in %s" % (leak, f))
        recs = [f for f in os.listdir(os.path.join(self.p["root"], "records")) if f.endswith("_twinlook.json")]
        self.assertEqual(len(recs), 1)
        d = json.load(open(os.path.join(self.p["root"], "records", recs[0]), encoding="utf-8"))
        self.assertEqual(sorted(d), ["counts", "ok", "step", "when"])

    def test_07_after_the_look_the_export_waits_for_what_the_look_found_and_no_longer_for_the_look(self):
        with self.assertRaises(ValueError) as e:           # Adam, 2026-12-13: what it found is decided first
            qualcite.export_gate(self.st)
        self.assertIn("7 suggestions from the local model need a decision", str(e.exception))
        self.assertFalse(str(e.exception).startswith(secondlook.NOT_LOOKED))
        secondlook.gate(self.st)                           # the look itself has been taken
        r = handover.ready_code(self.st, "test")
        self.assertEqual(r["sources"], 6)

    def test_08_a_second_look_reads_nothing_again_and_adds_nothing(self):
        asked = len(self.fake.asked)
        r = secondlook.run(self.prep, self.st, self.cfg, first_third=handover.next_marker(self.st))
        self.assertEqual(len(self.fake.asked), asked)
        self.assertEqual(r["counts"]["twins read before (not read again)"], 6)
        self.assertEqual(r["counts"]["suggestions added to the list in step 3"], 0)

    def test_09_a_row_rejected_is_not_offered_again_and_an_accepted_one_changes_the_twin(self):
        rows = {r["term"]: r for r in draft.rows(self.L)}
        draft.reject(self.L, rows["shed meeting"]["id"])
        o = rows["ottoline"]
        self.assertTrue(self.prep.add(o["sheet"], o["term"], o["substitution"], "test", source="local model",
                                      reviewed=True)["ok"])
        draft.accepted(self.L, o["id"])
        self.assertTrue(self.prep.apply()["ok"])
        self.assertTrue(tidying.run(self.prep, self.cfg)["ok"])
        self.assertTrue(twin.make(self.prep)["ok"])
        st = Study(self.p["root"])
        self.assertTrue(sources.bring_in(st)["ok"])
        s = secondlook.state(st)
        self.assertEqual(s["twins"], 6)
        self.assertLess(s["looked at in their present wording"], 6)     # a twin that changed has not been looked at
        with self.assertRaises(ValueError):
            qualcite.export_gate(st)
        r = secondlook.run(self.prep, st, self.cfg, first_third=handover.next_marker(st))
        self.assertGreater(r["counts"]["twins read before (not read again)"], 0)
        terms = {x["term"] for x in draft.rows(self.L)}
        self.assertNotIn("shed meeting", terms)
        self.assertNotIn("ottoline", terms)
        with self.assertRaises(ValueError) as e:
            qualcite.export_gate(st)
        self.assertIn("need a decision", str(e.exception))
        for x in draft.rows(self.L):                       # every one decided: nothing holds the export now
            draft.reject(self.L, x["id"])
        qualcite.export_gate(st)

    def test_10_an_interview_not_built_from_a_twin_is_not_held_back(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-look2-")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True)
            st = Study(p["root"])
            self.assertTrue(sources.bring_in(st, "zoom")["ok"])
            secondlook.gate(st)                            # Zoom's turns, as before version 3: nothing to wait for
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_11_the_command_line_prints_counts_only(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = qualcite.main(["--machine", self.p["machine"], "look", self.p["root"]])
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        self.assertIn("twins read", text)
        for leak in syn.LEAKS + ["ottoline", "saltbush", "Leopold"]:
            self.assertNotIn(leak, text)
        self.assertTrue(lm.status(self.cfg)["answering"])  # a server found running is left running

    def test_12_write_the_ai_export_writes_at_once_and_says_whether_the_look_was_taken(self):
        st = Study(self.p["root"])
        how = os.path.join(self.p["root"], "ai_export", "HOW-TO-CODE.md")
        os.remove(how)
        os.remove(secondlook.looked_path(st.p))            # as if no twin had had its look
        r = qualcite.export_do(st)                         # one click: written, and no look started
        self.assertIn("sources", r)
        self.assertNotIn("looking", r)
        self.assertEqual(r["second_look"], {"copies": 6, "checked": 0})
        self.assertFalse(qualcite.LOOKING.status(st)["running"])
        self.assertTrue(os.path.isfile(how))
        recs = sorted(f for f in os.listdir(os.path.join(self.p["root"], "records")) if f.endswith("_ai-export.json"))
        d = json.load(open(os.path.join(self.p["root"], "records", recs[-1]), encoding="utf-8"))
        self.assertEqual(d["counts"], {"interviews": 6, "anonymised copies": 6,
                                       "anonymised copies that had had a second look in their present wording": 0})

    def test_13_what_a_look_finds_is_still_decided_before_the_export(self):
        st = Study(self.p["root"])
        rec = draft.record(self.L)
        rec["rejected"] = []                               # as if nothing had been rejected: the look finds it again
        draft.save_record(self.L, rec)
        r = secondlook.run(self.prep, st, self.cfg, first_third=handover.next_marker(st))     # the researcher chose to take it
        self.assertGreater(r["counts"]["suggestions added to the list in step 3"], 0)
        with self.assertRaises(ValueError) as e:           # Adam, 2026-12-13: a suggestion waiting holds the export
            qualcite.export_do(st)
        self.assertIn("need a decision", str(e.exception))
        for x in draft.rows(self.L):
            draft.reject(self.L, x["id"])
        r = qualcite.export_do(st)
        self.assertEqual(r["second_look"], {"copies": 6, "checked": 6})


if __name__ == "__main__":
    unittest.main()
