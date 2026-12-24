#!/usr/bin/env python3
"""Tests on step 8 of the build of version 3 (docs/DESIGN-history.md section 16, "Step 8 as built"):
a turn corrected on the site takes the place of its tidied wording in the twin, and is still
there when the twin is made again after the table has changed.

    python -B -m unittest tests.test_corrections -v

Run on the synthetic study with its harder interviews and the one with long turns. Every
name in it is invented. The model is the scripted stand-in. Needs openpyxl. The tests run
in their order and each builds on the one before.
"""
import os
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIPE = os.path.join(ROOT, "app", "pipeline")
for d in (os.path.join(ROOT, "tools"), os.path.join(ROOT, "app"), PIPE, os.path.join(ROOT, "tests")):
    if d not in sys.path:
        sys.path.insert(0, d)
import make_synthetic_study as syn      # noqa: E402
import draft                            # noqa: E402
import edits                            # noqa: E402
import localmodel as lm                 # noqa: E402
import model                            # noqa: E402
import restore                          # noqa: E402
import secondlook                       # noqa: E402
import sitebuild                        # noqa: E402
import sources                          # noqa: E402
import tidying                          # noqa: E402
import twin                             # noqa: E402
from fake_model import Fake             # noqa: E402
from study import Study                 # noqa: E402
from text import parse_turns            # noqa: E402

MONEY, LETTER = "00:01:31.130", "00:00:43.400"       # two turns of the interview with Ambrose


class ACorrectionOutlivesTheTwin(unittest.TestCase):
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-corr-")
        cls.p = p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True, hard=True, long=True)
        cls.prep = prep = model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))
        assert prep.apply()["ok"]
        cls.fake = Fake("faithful", key="k")
        cls.cfg = lm.Config(os.path.join(cls.tmp, "model.json"))
        cls.cfg.setup(cls.fake.url)
        cls.cfg.d["key"] = "k"
        cls.cfg.save()
        cls.L = p["locked"]
        cls.again()

    @classmethod
    def again(cls):
        """Tidy, make the twins and build the project, as the run does after step 3."""
        assert tidying.run(cls.prep, cls.cfg)["ok"]
        cls.made = twin.make(cls.prep)["counts"]
        cls.st = Study(cls.p["root"])
        cls.built = sources.bring_in(cls.st)["counts"]
        cls.s = next(s for s in cls.st.sources if s["name"].endswith("Ambrose"))

    @classmethod
    def tearDownClass(cls):
        cls.fake.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def body(self, time, text=None):
        text = self.st.text(self.s) if text is None else text
        return next(text[t["body"]:t["end"]] for t in parse_turns(text) if t["tsf"] == time)

    def site(self):
        pic, _maps, counts, _mark = sitebuild.restored(self.st, self.L)
        return next(x for x in pic["sources"] if x["id"] == self.s["id"]), counts

    def twin_row(self, time):
        d = draft._json(twin.project_path(self.st.p, self.s["file"]), {})
        return next(r for r in d["rows"] if r["time"] == time)

    def test_1_a_correction_is_written_into_the_twin(self):
        looked = secondlook.looked_path(self.st.p)
        draft._save(looked, {self.s["file"]: twin.rows_for(self.st, self.s)[1]})     # as after a second look
        shown = self.body(MONEY, self.site()[0]["text"])
        type(self).tidied = shown
        typed = shown.replace("We had forty dollars", "Alasdair Fenwick said we had forty dollars")
        r = edits.correct(self.st, self.L, self.s["id"], MONEY, typed, "A")
        self.assertEqual(r["state"], "crossed", r)
        type(self).typed = typed
        self.assertIn("[former coordinator] said we had forty dollars", self.body(MONEY))
        self.assertEqual(self.twin_row(MONEY)["content"], self.body(MONEY))
        self.assertNotIn("Fenwick", open(twin.project_path(self.st.p, self.s["file"]), encoding="utf-8").read())
        self.assertFalse(os.path.isfile(sources.corrections_path(self.st, self.s)))
        # the project still counts as built from its twin, and the second look is not asked for again
        self.assertFalse(any(f["stale"] for f in sources.files_status(self.st)))
        self.assertEqual(draft._json(looked, {})[self.s["file"]], twin.rows_for(self.st, self.s)[1])
        e = edits.load(self.L, self.s["id"])["turns"][MONEY]
        self.assertTrue(e["cue"] and e["last"] >= e["cue"])

    def test_2_building_and_making_again_change_nothing(self):
        was = self.st.text(self.s)
        c = twin.make(self.prep)["counts"]
        self.assertEqual((c["twins unchanged"], c.get("twins written", 0), c["corrections kept"]), (7, 0, 1))
        st = Study(self.p["root"])
        b = sources.bring_in(st)["counts"]
        self.assertEqual((b["unchanged"], b["replaced"], b.get("corrections set aside", 0)), (7, 0, 0))
        self.assertEqual(st.text(self.s), was)
        shown, counts = self.site()
        self.assertEqual(self.body(MONEY, shown["text"]), self.typed)
        self.assertEqual((counts["turns edited"], counts["corrections set aside"]), (1, 0))

    def test_3_a_correction_waiting_for_a_decision_waits_on(self):
        shown = self.body(LETTER, self.site()[0]["text"])
        type(self).letter = shown.replace("We wrote a letter", "Zebulon Yardley wrote a letter")
        r = edits.correct(self.st, self.L, self.s["id"], LETTER, self.letter, "A")
        self.assertEqual((r["state"], r["words"]), ("held", ["Zebulon Yardley"]))
        self.assertNotIn("Zebulon", self.st.text(self.s))
        self.assertNotIn("Zebulon", self.twin_row(LETTER)["content"])

    def test_4_the_table_changes_under_both_and_both_are_still_there(self):
        for term, sub in (("forty dollars", "[an amount]"), ("eleven months", "[some months]")):
            r = self.prep.add("Organisations", term, sub, "test")
            self.assertTrue(r["ok"] and r["counts"]["rows added"] == 1, r["out"])
        self.assertTrue(self.prep.apply()["ok"])
        self.again()
        self.assertEqual((self.made["corrections kept"], self.made.get(
            "corrections set aside (the turn is no longer cut where it was)", 0)), (1, 0))
        self.assertEqual(self.built.get("corrections set aside", 0), 0)
        # the corrected turn went through the table as it is now: the new row is applied inside it
        self.assertIn("[former coordinator] said we had [an amount] in the first account", self.body(MONEY))
        self.assertIn("it took, [some months] to get an answer", self.body(LETTER).replace("  ", " "))
        text = open(twin.project_path(self.st.p, self.s["file"]), encoding="utf-8").read() + self.st.text(self.s)
        for leak in ("Fenwick", "Zebulon", "forty dollars", "eleven months"):
            self.assertNotIn(leak, text)
        shown, counts = self.site()
        self.assertEqual(self.body(MONEY, shown["text"]), self.typed)
        self.assertEqual(self.body(LETTER, shown["text"]), self.letter)
        self.assertEqual((counts["turns edited"], counts["corrections held"], counts["corrections set aside"]),
                         (2, 1, 0))
        self.assertEqual([h["word"] for h in edits.held(self.st, self.L)], ["Zebulon Yardley"])

    def test_5_the_held_one_crosses_once_decided_and_lands_in_the_twin(self):
        row = edits.held(self.st, self.L)[0]
        r = edits.decide(self.st, self.L, row["id"], "replace",
                         lambda w: self.prep.add("Third parties", w, "[third party 9]", edits.FORM))
        self.assertTrue(r["ok"], r)
        self.assertIn("[third party 9] wrote a letter", self.body(LETTER))
        self.assertIn("[third party 9] wrote a letter", self.twin_row(LETTER)["content"])

    def test_6_undone_the_turn_reads_as_it_is_tidied_now(self):
        self.assertEqual(edits.info(self.st, self.L, self.s["id"], MONEY)["original"], self.tidied)
        edits.undo(self.st, self.L, self.s["id"], MONEY)
        self.assertIn("That's what I tell people anyway", self.body(MONEY).replace("That's that's", "That's"))
        self.assertIn("We had [an amount] in the first account", self.body(MONEY))
        self.assertEqual(self.twin_row(MONEY)["content"], self.body(MONEY))
        rows = restore.load_twin(self.L, self.s["file"])
        self.assertNotIn("tidied", next(r for r in rows if r["time"] == MONEY))
        self.assertEqual(self.body(MONEY, self.site()[0]["text"]), self.tidied)
        c = twin.make(self.prep)["counts"]
        self.assertEqual(c["twins unchanged"], 7)

    def test_7_where_tidying_cuts_the_turn_differently_it_is_set_aside_and_offered_again(self):
        shown = self.body(MONEY, self.site()[0]["text"])
        typed = shown.replace("I did the forms", "I filled in the forms")
        self.assertEqual(edits.correct(self.st, self.L, self.s["id"], MONEY, typed, "A")["state"], "crossed")
        d = edits.load(self.L, self.s["id"])
        d["turns"][MONEY]["last"] += 1                  # as if the turn had since been cut one cue longer
        edits.save(self.L, self.s["id"], d)
        c = twin.make(self.prep)["counts"]
        self.assertEqual((c.get("corrections kept", 0),
                          c["corrections set aside (the turn is no longer cut where it was)"]), (1, 1))
        st = Study(self.p["root"])
        sources.bring_in(st)
        type(self).st = st
        self.assertIn("I did the forms", self.body(MONEY))
        shown, counts = self.site()
        self.assertEqual(counts["corrections set aside"], 1)
        self.assertIn(MONEY, shown["aside"])
        info = edits.info(st, self.L, self.s["id"], MONEY)
        self.assertEqual((info["state"], info["earlier"]), ("aside", typed))


class Order(unittest.TestCase):
    def test_a_number_in_a_name_sorts_as_a_number(self):
        from text import natural
        names = ["P10", "SL10", "P2", "sl9", "P1", "O3", "Interview 12 March", "Interview 3 March"]
        self.assertEqual(sorted(names, key=natural),
                         ["Interview 3 March", "Interview 12 March", "O3", "P1", "P2", "P10", "sl9", "SL10"])


if __name__ == "__main__":
    unittest.main()
