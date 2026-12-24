#!/usr/bin/env python3
"""Version 2 (docs/DESIGN-history.md section 15): step 3 keeps a record of what it replaced,
in the locked store, and the spoken wording is put back from it for the site.

    python -B -m unittest tests.test_restore
"""
import filecmp
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("app", "tools", "tests"):
    sys.path.insert(0, os.path.join(ROOT, sub))

import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
import restore                          # noqa: E402
import sitebuild                        # noqa: E402
import sources                          # noqa: E402
from study import Study                 # noqa: E402
from test_app import leaks_in           # noqa: E402

APPLY = os.path.join(ROOT, "app", "pipeline", "anonymise_vtt.py")


class TheRecord(unittest.TestCase):
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-restore-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        with open(cls.p["key"], encoding="utf-8") as f:
            cls.key = json.load(f)
        cls.st = Study(cls.p["root"])
        sources.bring_in(cls.st)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def apply(self, out, *more):
        table = os.path.join(self.p["locked"], model.TABLE_NAME)
        r = subprocess.run([sys.executable, "-B", APPLY, self.p["raw"], "--table", table, "--out", out,
                            "--audit", os.path.join(self.tmp, "audit-" + os.path.basename(out)),
                            "--name-by-pseudonym", "--groups", "COORD,VOL"] + list(more),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_the_anonymised_transcripts_are_byte_for_byte_what_they_were(self):
        a, b = os.path.join(self.tmp, "with"), os.path.join(self.tmp, "without")
        said = self.apply(a, "--restore", os.path.join(self.tmp, "rec"))
        self.apply(b)
        names = sorted(n for n in os.listdir(b) if n.endswith("_anon.vtt"))
        self.assertEqual(len(names), 4)
        self.assertEqual(filecmp.cmpfiles(a, b, names, shallow=False)[1:], ([], []))
        for name in names:                           # and what the project already holds
            self.assertTrue(filecmp.cmp(os.path.join(a, name), self.st.p.path("anonymised", name), shallow=False))
        self.assertEqual(sorted(os.listdir(os.path.join(self.tmp, "rec"))), [n + ".json" for n in names])
        for leak in self.key["leaks"]:               # what it prints is still counts and anonymised names
            self.assertNotIn(leak, said)

    def test_the_record_is_in_the_locked_store_and_never_in_the_project(self):
        kept = sorted(os.listdir(os.path.join(self.p["locked"], "restore")))
        self.assertEqual(kept, sorted(s["file"] + ".json" for s in self.st.sources))
        with open(os.path.join(self.p["locked"], "restore", kept[0]), encoding="utf-8") as f:
            d = json.load(f)
        self.assertTrue(d["_about"].startswith("IDENTIFIABLE"))
        self.assertTrue(any(c["subs"] for c in d["cues"]))
        self.assertEqual(leaks_in(self.p["root"], self.key["leaks"]), [])
        self.assertFalse([n for _d, _s, files in os.walk(self.p["root"]) for n in files if n.endswith("_anon.vtt.json")])
        out = os.path.join(self.tmp, "refused")
        r = subprocess.run([sys.executable, "-B", APPLY, self.p["raw"], "--table",
                            os.path.join(self.p["locked"], model.TABLE_NAME), "--out", out,
                            "--restore", os.path.join(out, "restore")], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)         # never beside the anonymised transcripts
        self.assertIn("--restore must not be", r.stderr)

    def test_every_interview_comes_back_as_it_was_spoken(self):
        pic, maps, counts, _mark = sitebuild.restored(self.st, self.p["locked"])
        self.assertEqual((counts["not restored"], counts["interviews without a record"]), (0, 0))
        self.assertGreater(counts["restored"], 40)
        m = sources.nb()
        for s in pic["sources"]:
            src = self.st.source(s["id"])
            raw = next(i["raw"] for i in self.key["interviews"] if src["name"].endswith(i["pseudonym"]))
            spoken = m.read_vtt(os.path.join(self.p["raw"], raw))
            rows, _e, _w = m.validate(spoken, m.mechanical_rows(spoken))
            # the same turns made straight from the raw transcript: the restored text is that, word for word
            from text import as_text
            self.assertEqual(s["text"], as_text(rows), src["name"])
            self.assertNotIn("[Researcher", s["text"])

    def test_the_map_is_exact_both_ways(self):
        pic, maps, _c, _m = sitebuild.restored(self.st, self.p["locked"])
        rng = random.Random(7)
        for s in pic["sources"]:
            anon, real, m = self.st.text(self.st.source(s["id"])), s["text"], maps[s["id"]]
            self.assertEqual((m.a_len, m.r_len), (len(anon), len(real)))
            at_a = at_r = 0
            for a0, a1, r0, r1, same in m.pieces:    # end to end in both texts, and equal where it says so
                self.assertEqual((a0, r0), (at_a, at_r))
                if same:
                    self.assertEqual(anon[a0:a1], real[r0:r1])
                else:
                    self.assertNotEqual(anon[a0:a1], real[r0:r1])
                at_a, at_r = a1, r1
            self.assertEqual((at_a, at_r), (len(anon), len(real)))
            for _ in range(300):                     # any selection on the page and back takes it in whole
                a = rng.randrange(len(real) - 1)
                b = rng.randrange(a + 1, min(len(real), a + 200) + 1)
                x, y = m.span_to_anon(a, b)
                self.assertTrue(0 <= x < y <= len(anon))
                ra, rb = m.span_to_rest(x, y)
                self.assertTrue(ra <= a and rb >= b)
                self.assertEqual(m.span_to_anon(ra, rb), (x, y))     # and it is stable from then on

    def test_a_site_is_out_of_date_when_a_record_changes(self):
        site = model.site_place(self.p["locked"])
        sitebuild.build(self.st, site, locked=self.p["locked"])
        self.assertFalse(sitebuild.status(self.st, site, self.p["locked"])["stale"])
        path = restore.record_path(self.p["locked"], self.st.sources[0]["file"])
        with open(path, encoding="utf-8") as f:
            was = f.read()
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(was.replace("IDENTIFIABLE", "IDENTIFIABLE "))
            self.assertTrue(sitebuild.status(self.st, site, self.p["locked"])["stale"])
            os.remove(path)                          # a transcript anonymised before 2.0.0 has none
            d = sitebuild.status(self.st, site, self.p["locked"])
            self.assertEqual(d["no_record"], 1)
            pic, _maps, counts, _mark = sitebuild.restored(self.st, self.p["locked"])
            self.assertEqual(counts["interviews without a record"], 1)
            sid = self.st.sources[0]["id"]           # it is shown as it is in the project, never guessed
            self.assertEqual(next(s["text"] for s in pic["sources"] if s["id"] == sid),
                             self.st.text(self.st.sources[0]))
        finally:
            with open(path, "w", encoding="utf-8") as f:
                f.write(was)


class Matching(unittest.TestCase):
    """One turn, with tidying having had its way with the markers."""
    longMessage = False

    CUES = [{"start": "00:00:01.000", "text": "I asked [third party 1] and then Nathan about Grace."},
            {"start": "00:00:05.000", "text": "[third party 1] said Nathan knew, by the grace of it."}]
    REC = [{"start": "00:00:01.000", "speaker": "Jo Real", "subs": [[8, "Priya", "[third party 1]"], [33, "Matt", "Nathan"]]},
           {"start": "00:00:05.000", "speaker": "Jo Real", "subs": [[0, "Anil", "[third party 1]"], [21, "Matthew", "Nathan"]]}]

    def body(self, text):
        rec = restore.Record(self.REC, self.CUES)
        new, pieces, done, left = rec.body(text, 0, 1)
        m = restore.Map(pieces, len(text), len(new))
        return new, done, left, m

    def test_in_order_each_marker_gets_its_own_words_back(self):
        new, done, left, _m = self.body("I asked [third party 1] and then Nathan about Grace. [third party 1] said Nathan "
                                        "knew, by the grace of it.")
        self.assertEqual(new, "I asked Priya and then Matt about Grace. Anil said Matthew knew, by the grace of it.")
        self.assertEqual((done, left), (4, 0))

    def test_a_possessive_and_a_word_spoken_as_itself(self):
        new, done, left, _m = self.body("I asked [third party 1]'s friend and Nathan about Grace. [third party 1] said "
                                        "Nathan's lot knew.")
        self.assertEqual(new, "I asked Priya's friend and Matt about Grace. Anil said Matthew's lot knew.")
        self.assertEqual(left, 0)

    def test_a_marker_tidying_added_is_left_and_counted_not_guessed(self):
        text = "I asked [third party 1], yes [third party 1], and then Nathan. [third party 1] said Nathan knew."
        new, done, left, m = self.body(text)
        self.assertEqual(left, 1)                    # one marker stands for two people here: it is not guessed
        self.assertEqual(new.count("[third party 1]"), 1)
        self.assertIn("Priya", new)
        self.assertIn("Anil said Matthew knew", new)
        a = new.index("[third party 1]")             # and what is left is the same in both wordings
        self.assertEqual(text[slice(*m.span_to_anon(a, a + 15))], "[third party 1]")

    def test_a_marker_that_always_stood_for_one_thing_comes_back_wherever_it_is(self):
        cues = [{"start": "00:00:01.000", "text": "We met at [place A]."}, {"start": "00:00:03.000", "text": "Yes."}]
        rec = restore.Record([{"start": "00:00:01.000", "speaker": "A", "subs": [[10, "Carlton", "[place A]"]]},
                              {"start": "00:00:03.000", "speaker": "B", "subs": []}], cues)
        new, _pieces, done, left = rec.body("Yes, at [place A].", 1, 1)       # moved into a turn it was not said in
        self.assertEqual((new, done, left), ("Yes, at Carlton.", 1, 0))

    def test_an_end_inside_a_name_moves_out_to_the_whole_name(self):
        text = "I asked [third party 1] and then Nathan about Grace. [third party 1] said Nathan knew."
        new, _d, _l, m = self.body(text)
        a = new.index("Priya")
        self.assertEqual(text[slice(*m.span_to_anon(a + 2, a + 4))], "[third party 1]")
        self.assertEqual(text[slice(*m.span_to_anon(0, a + 1))], "I asked [third party 1]")
        self.assertEqual(new[slice(*m.span_to_rest(10, 12))], "Priya")


if __name__ == "__main__":
    unittest.main()
