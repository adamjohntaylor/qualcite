#!/usr/bin/env python3
"""Tests on step 5 of the build of version 3 (docs/DESIGN-history.md section 16, "Step 5 as built"):
the anonymised twin made from the tidied wording, its exact map, and the project built
from twins.

    python -B -m unittest tests.test_twin -v

Run on the synthetic study with its two harder interviews and the one with long turns.
Every name in it is invented. The model is the scripted stand-in. Needs openpyxl.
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
import edits                            # noqa: E402
import localmodel as lm                 # noqa: E402
import model                            # noqa: E402
import qualcite                         # noqa: E402
import restore                          # noqa: E402
import sitebuild                        # noqa: E402
import sources                          # noqa: E402
import tidy                             # noqa: E402
import tidying                          # noqa: E402
import twin                             # noqa: E402
from fake_model import Fake             # noqa: E402
from study import Study                 # noqa: E402
from text import as_text, parse_turns   # noqa: E402

LEO = "GMT20260316-020000_Recording.transcript.vtt"
LONG = "GMT20260420-030000_Recording.transcript.vtt"
GARDEN, COUNCIL = "[community garden A]", "[local council A]"
# the second harder interview holds what a scan cannot see, and the key's table does not hold it either
LEAKS = syn.LEAKS + syn.LONG_LEAKS + ["Leopold", "Marchetti", "Walter Brook", "Wattle Brooke"]


class Twins(unittest.TestCase):
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-twin-")
        cls.p = p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True, hard=True, long=True)
        cls.machine = model.Machine(p["machine"])
        cls.prep = prep = model.Prepare(model.Project(p["root"]), cls.machine)
        for sheet, term, sub, kw in (
                ("Organisations", "Walter Brook", GARDEN, {"normal": "Wattlebrook"}),
                ("Organisations", "Wattle Brooke", GARDEN, {"normal": "Wattlebrook"}),
                ("Organisations", "Heather", COUNCIL, {"normal": "Quillfeather", "only": LEO + "#8",
                                                       "source": "local model", "reviewed": True}),
                ("Normal forms", "hoogle culture", "", {"normal": "hugelkultur"})):
            r = prep.add(sheet, term, sub, "test", **kw)
            assert r["ok"] and r["counts"]["rows added"] == 1, r["out"]
        assert prep.apply()["ok"]
        cls.fake = Fake("faithful", key="k")
        cls.cfg = lm.Config(os.path.join(cls.tmp, "model.json"))
        cls.cfg.setup(cls.fake.url)
        cls.cfg.d["key"] = "k"
        cls.cfg.save()
        assert tidying.run(prep, cls.cfg)["ok"]
        cls.made = twin.make(prep)
        cls.st = Study(p["root"])
        cls.built = sources.bring_in(cls.st)
        cls.L = p["locked"]

    @classmethod
    def tearDownClass(cls):
        cls.fake.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def src(self, name):
        return next(s for s in self.st.sources if s["name"].endswith(name))

    def restored(self, name):
        pic, maps, counts, _mark = sitebuild.restored(self.st, self.L)
        s = self.src(name)
        return next(x for x in pic["sources"] if x["id"] == s["id"])["text"], maps[s["id"]], counts

    # ---- what is made
    def test_01_a_twin_for_every_interview_and_only_numbers_come_back(self):
        c = self.made["counts"]
        self.assertTrue(self.made["ok"])
        self.assertEqual((c["transcripts"], c["twins written"], c["possible leftovers"]), (7, 7, 0))
        self.assertEqual(c["rows as the model tidied them"] + 5, c["rows"])      # five pieces under four words
        for k, v in c.items():
            self.assertIsInstance(v, int, k)
        recs = [f for f in os.listdir(os.path.join(self.p["root"], "records")) if f.endswith("_twin.json")]
        d = model.read_json(os.path.join(self.p["root"], "records", recs[0]))
        self.assertEqual(sorted(d), ["counts", "ok", "step", "when"])

    def test_02_the_project_is_built_from_its_twins(self):
        self.assertEqual(self.built["counts"]["new"], 7)
        for s in self.st.sources:
            self.assertEqual(s["built"]["mode"], "model", s["name"])
            self.assertTrue(s["built"]["twin"])
        self.assertEqual({f["wording"] for f in sources.files_status(self.st)}, {"model"})
        self.assertFalse(any(f["stale"] for f in sources.files_status(self.st)))
        text = self.st.text(self.src("Ambrose"))
        self.assertIn("when [local council A] closed it in nineteen ninety eight", text)
        self.assertIn("[former coordinator], who you'll have heard about", text)
        self.assertNotIn(" um ", text)

    def test_02a_an_old_skip_setting_does_not_stop_the_build_from_twins(self):
        """4.2.2. A project last set up when tidying by an outside AI could be skipped (before 2.9.16) holds
        "skip": [5]. Until now the build read that as "use Zoom's turns", at every run, whatever twins there were."""
        st = Study(self.p["root"])
        st.settings["skip"] = [5]
        r = qualcite.prep_do(st, "finish", {})
        self.assertEqual((r["counts"]["unchanged"], r["counts"]["replaced"], r["counts"]["new"]), (7, 0, 0))
        self.assertEqual({s["built"]["mode"] for s in st.sources}, {"model"})

    def test_03_nothing_identifying_is_in_the_project_folder(self):
        self.assertEqual(model.find_identifiable(self.p["root"]), {})
        for d, _dirs, files in os.walk(self.p["root"]):
            for name in files:
                with open(os.path.join(d, name), "rb") as f:
                    data = f.read().decode("utf-8", "replace")
                for leak in LEAKS:
                    self.assertNotIn(leak, data, "%s in %s" % (leak, name))
        self.assertTrue(os.path.isdir(os.path.join(self.L, "twin")))

    # ---- the map is exact
    def test_04_the_real_wording_restored_is_the_tidied_wording_word_for_word(self):
        pic, _maps, counts, _mark = sitebuild.restored(self.st, self.L)
        self.assertEqual((counts["not restored"], counts["interviews without a record"]), (0, 0))
        self.assertEqual(counts["restored"], self.made["counts"]["substitutions"])
        for s in pic["sources"]:
            rows = restore.load_twin(self.L, self.st.source(s["id"])["file"])
            want = as_text([{"time": r["time"], "speaker": r["speaker"], "content": r["text"]} for r in rows])
            self.assertEqual(s["text"], want, s["name"])
        raw = next(f for f in tidying.raw_files(self.prep) if f == LONG)
        tidied = tidying.load(self.L, raw)["rows"]
        mine = restore.load_twin(self.L, self.src("Ambrose")["file"])
        self.assertEqual([r["text"] for r in mine], [r["text"] for r in tidied])     # every row was kept here

    def test_04a_the_corpus_page_names_each_participant_from_the_table(self):
        # 3.5.2 (Adam): "the real name labels ... alongside each code in each card on the corpus page"
        pic, _maps, _counts, _mark = sitebuild.restored(self.st, self.L)
        real = {s["name"]: s["real"] for s in pic["sources"]}
        self.assertEqual(real["COORD_Ambrose"], ["Cornelius Thistlewood"])
        self.assertEqual(real["VOL_Agnes"], ["Bronwyn Achterberg"])        # the table's name, not Zoom's label
        self.assertEqual(real["Interview"], [])                            # nobody the table knows: no name
        page = sitebuild.Site(pic, "0").page_sources()
        self.assertIn('<a href="sources/VOL-Agnes.html">VOL_Agnes</a><span class="source-real" title="Real name, '
                      'from the Participants sheet of the table">Bronwyn Achterberg</span>', page)
        self.assertIn('<a href="sources/Interview.html">Interview</a><span class="source-meta">', page)
        self.assertEqual(page.count('class="source-real"'), 6)
        self.assertNotIn("iPad", page)
        copy = sitebuild.Site(pic, "0", bundle={"approval": "HREC 1", "holders": "A. Reader"}).page_sources()
        self.assertEqual(copy.count('class="source-real"'), 6)             # in a copy for a co-researcher too
        # the names are the table's and nowhere in the project: its own picture has none
        self.assertNotIn("real", sitebuild.picture(self.st)["sources"][0])
        # no table to read: the pages are made, without names
        self.assertEqual(sitebuild.real_names(self.st, os.path.join(self.tmp, "no-such-store")), {})
        for s in pic["sources"]:
            s.pop("real")
        self.assertNotIn("source-real", sitebuild.Site(pic, "0").page_sources())

    def test_05_a_passage_chosen_in_real_wording_lands_on_the_same_words_in_the_project(self):
        real, m, _c = self.restored("Ambrose")
        anon = self.st.text(self.src("Ambrose"))
        for phrase in ("he went to every single council meeting for a year", "We had forty dollars",
                       "she came down with a plumber she knew"):
            a = real.index(phrase)
            x, y = m.span_to_anon(a, a + len(phrase))
            self.assertEqual(anon[x:y], phrase)
            self.assertEqual(m.span_to_rest(x, y), (a, a + len(phrase)))
        a = real.index("Alasdair Fenwick, who you'll")                 # a passage that starts inside a name
        x, y = m.span_to_anon(a + 3, a + 30)
        self.assertTrue(anon[x:y].startswith("[former coordinator]"))
        self.assertEqual(real[slice(*m.span_to_rest(x, y))][:16], "Alasdair Fenwick")

    def test_06_a_mishearing_reads_right_on_the_site_and_is_replaced_in_the_twin(self):
        real, _m, _c = self.restored("Edwin")
        anon = self.st.text(self.src("Edwin"))
        self.assertNotIn("Walter Brook", real)
        self.assertIn("When I started at Wattlebrook nobody explained the roster", real)
        self.assertIn("When I started at %s nobody explained the roster" % GARDEN, anon)
        self.assertIn("hugelkultur bed is the best", anon)             # a kept term: its normal form, and nothing replaces it
        self.assertNotIn("hoogle", anon)

    def test_07_a_row_limited_to_its_cue_is_not_applied_a_second_time(self):
        real, _m, _c = self.restored("Edwin")
        anon = self.st.text(self.src("Edwin"))
        self.assertIn("My neighbour Heather waters my plot", real)      # the neighbour is still Heather
        self.assertIn("The letter from Quillfeather said the lease was safe", real)
        self.assertIn("My neighbour [neighbour] waters my plot", anon)
        self.assertIn("The letter from %s said the lease was safe" % COUNCIL, anon)

    # ---- a turn corrected on the site, on a source built from its twin
    def test_08_a_turn_can_be_corrected_and_the_correction_crosses_through_the_table(self):
        s = self.src("Ambrose")
        t = next(t for t in parse_turns(self.st.text(s)) if "forty dollars" in self.st.text(s)[t["body"]:t["end"]])
        real = self.restored("Ambrose")[0]
        shown = next(real[x["body"]:x["end"]] for x in parse_turns(real) if x["tsf"] == t["tsf"])
        self.assertIn("My part was the boring part", shown)
        self.assertNotIn("[", shown)
        typed = shown.replace("We had forty dollars", "Alasdair Fenwick said we had forty dollars")
        r = edits.correct(self.st, self.L, s["id"], t["tsf"], typed, "A")
        self.assertEqual(r["state"], "crossed", r)
        now = self.st.text(s)
        self.assertIn("[former coordinator] said we had forty dollars", now)
        self.assertNotIn("Fenwick", now)
        after, _m, counts = self.restored("Ambrose")
        self.assertIn("Alasdair Fenwick said we had forty dollars", after)
        self.assertEqual(counts["turns edited"], 1)
        self.assertEqual(edits.info(self.st, self.L, s["id"], t["tsf"])["original"], shown)   # from the twin's map
        edits.undo(self.st, self.L, s["id"], t["tsf"])
        self.assertNotIn("said we had forty dollars", self.st.text(s))
        self.assertEqual(self.restored("Ambrose")[0], real)

    # ---- when things change
    def test_09_a_row_whose_tidying_was_not_kept_is_cleaned_as_zooms_turns_are(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-twin2-")
        self.addCleanup(shutil.rmtree, tmp, True)
        p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True, long=True)
        prep = model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))
        bad = Fake("name", key="k")
        self.addCleanup(bad.stop)
        cfg = lm.Config(os.path.join(tmp, "model.json"))
        cfg.setup(bad.url)
        cfg.d["key"] = "k"
        cfg.save()
        r = tidying.run(prep, cfg)
        self.assertEqual(r["counts"].get("pieces kept", 0), 0)
        c = twin.make(prep)["counts"]
        self.assertEqual((c["transcripts"], c["rows as the model tidied them"], c["possible leftovers"]), (5, 0, 0))
        st = Study(p["root"])
        sources.bring_in(st)
        text = st.text(next(s for s in st.sources if s["name"].endswith("Ambrose")))
        self.assertIn("along the creek and we used to walk", text)          # the stutter is out
        self.assertNotIn("Zebedee", text)
        self.assertNotIn("Fenwick", text)
        self.assertIn("[former coordinator]", text)

    def test_10_a_twin_made_for_an_earlier_anonymised_transcript_is_not_used(self):
        s = self.src("Julian")
        vtt = self.st.p.path("anonymised", s["file"])
        with open(vtt, encoding="utf-8") as f:
            was = f.read()
        self.addCleanup(lambda: open(vtt, "w", encoding="utf-8", newline="\n").write(was))
        with open(vtt, "w", encoding="utf-8", newline="\n") as f:
            f.write(was.replace("Julian", "Julian ", 1))
        self.assertEqual(twin.rows_for(self.st, s), (None, ""))
        rows, how, _notes = sources.rows_for(self.st, s, "auto")
        self.assertEqual(how, "zoom")
        self.assertTrue(next(f for f in sources.files_status(self.st) if f["name"] == s["name"])["stale"])

    def test_11_no_twin_where_the_wording_is_not_tidied_or_the_raw_transcript_has_changed(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-twin3-")
        self.addCleanup(shutil.rmtree, tmp, True)
        p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True)
        prep = model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))
        r = twin.make(prep)
        self.assertFalse(r["ok"])
        self.assertEqual(r["counts"], {"transcripts not tidied yet (no twin made)": 4})
        fake = Fake("faithful", key="k")
        self.addCleanup(fake.stop)
        cfg = lm.Config(os.path.join(tmp, "model.json"))
        cfg.setup(fake.url)
        cfg.d["key"] = "k"
        cfg.save()
        tidying.run(prep, cfg)
        raw = os.path.join(p["raw"], tidying.raw_files(prep)[0])
        with open(raw, "a", encoding="utf-8") as f:
            f.write("\n")
        c = twin.make(prep)["counts"]
        self.assertEqual((c["transcripts"], c["transcripts changed since they were tidied (no twin made)"]), (3, 1))

    def test_12_making_them_again_changes_nothing_and_says_so(self):
        c = twin.make(self.prep)["counts"]
        self.assertEqual((c.get("twins written", 0), c["twins unchanged"]), (0, 7))
        self.assertFalse(any(f["stale"] for f in sources.files_status(self.st)))

    def test_13_the_command_line_makes_the_twins_and_builds_the_project_and_prints_counts_only(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = qualcite.main(["--machine", self.p["machine"], "twin", self.p["root"]])
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        self.assertIn("[ok] twin:", text)
        self.assertIn("[ok] sources:", text)
        for leak in LEAKS:
            self.assertNotIn(leak, text, leak)

    def test_14_no_token_reaches_a_twin(self):
        for s in self.st.sources:
            self.assertEqual(tidy.CODE_RX.findall(self.st.text(s)), [])


if __name__ == "__main__":
    unittest.main()
