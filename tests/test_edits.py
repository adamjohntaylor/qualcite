#!/usr/bin/env python3
"""Version 2, stage 4 (docs/DESIGN-history.md section 15): a turn corrected on the site,
beside its recording. What was typed stays in the locked store; the project is
given only what step 3's own function makes of it.

    python -B -m unittest tests.test_edits
"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("app", "tools", "tests"):
    sys.path.insert(0, os.path.join(ROOT, sub))

import edits                            # noqa: E402
import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
import sitebuild                        # noqa: E402
import sources                          # noqa: E402
from study import Study                 # noqa: E402
from test_app import Server, Site, leaks_in   # noqa: E402
from text import as_text, parse_turns   # noqa: E402

TIME = "00:00:22.940"                   # Helena, on how she came to the garden
WAS = ("Sure. So I started as a volunteer in, um, twenty nineteen. My neighbour, Alasdair Fenwick, he basically "
       "dragged me along one Saturday. And Alasdair was the coordinator then, so when he stepped back on the 14th "
       "of March 2025, the committee asked me.")
TYPED = ("Sure. I started as a volunteer in twenty nineteen. My neighbour, Alasdair Fenwick, he basically dragged "
         "me along one Saturday morning. Alasdair was the coordinator then, and when he stepped back the committee "
         "asked me.")
CROSSED = ("Sure. I started as a volunteer in twenty nineteen. My neighbour, [former coordinator], he basically "
           "dragged me along one Saturday morning. [former coordinator] was the coordinator then, and when he "
           "stepped back the committee asked me.")
NEW = ["Brunswick", "Zebedee", "Mallory"]          # invented, and in no transcript: they must never reach the project


class Base(unittest.TestCase):
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-edits-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        with open(cls.p["key"], encoding="utf-8") as f:
            cls.key = json.load(f)
        cls.L = cls.p["locked"]
        cls.st = Study(cls.p["root"])
        sources.bring_in(cls.st)
        cls.src = next(s for s in cls.st.sources if s["name"].endswith("Helena"))
        cls.sid = cls.src["id"]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def text(self):
        return self.st.text(self.src)

    def turn(self, time=TIME, text=None):
        text = self.text() if text is None else text
        t = next(t for t in parse_turns(text) if t["tsf"] == time)
        return text[t["body"]:t["end"]]

    def shown(self, time=TIME):
        pic = sitebuild.restored(self.st, self.L)[0]
        s = next(s for s in pic["sources"] if s["id"] == self.sid)
        return self.turn(time, s["text"]), s.get("edited") or {}, s.get("aside") or []

    def built(self):
        return as_text(sources.rows_for(self.st, self.src, "auto")[0])

    def no_leak(self):
        self.assertEqual(leaks_in(self.p["root"], self.key["leaks"] + NEW), [])

    def code(self, words, name="Arrival"):
        """Code a passage as a reader would: selected in the real wording, on the page."""
        pic, maps, _c, _m = sitebuild.restored(self.st, self.L)
        real = next(s for s in pic["sources"] if s["id"] == self.sid)["text"]
        a = real.index(words)
        x, y = maps[self.sid].span_to_anon(a, a + len(words))
        cid = next((c["id"] for c in self.st.codes if c["name"] == name), None) or self.st.add_code(name)
        self.st.add_codings(self.sid, x, y, [cid], "")

    def coded(self):
        return sorted(self.text()[c["start"]:c["end"]] for c in self.st.codings if c["source"] == self.sid)


class ATurnCorrected(Base):
    def test_01_the_same_function_as_step_3(self):
        """Every turn of every interview, restored and put to the table as a correction
        would be, comes back as the anonymised turn the project already has."""
        pic = sitebuild.restored(self.st, self.L)[0]
        n = exact = 0
        for s in pic["sources"]:
            src = self.st.source(s["id"])
            anon = self.st.text(src)
            for t, r in zip(parse_turns(anon), parse_turns(s["text"])):
                pl = edits.Place(self.st, self.L, s["id"], t["tsf"])
                got = edits.table_of(self.st, self.L).turn(pl.labels, pl.code, pl.speaker, t["tsf"],
                                                           s["text"][r["body"]:r["end"]])
                # a name Zoom split across two cues was replaced twice by step 3, a cue at a time;
                # in the turn it is one name, and is replaced once
                once = re.sub(r"(\[[^\]]+\])(?: \1)+", r"\1", anon[t["body"]:t["end"]])
                self.assertEqual(got["text"], once, "%s %s" % (src["name"], t["tsf"]))
                n += 1
                exact += got["text"] == anon[t["body"]:t["end"]]
        self.assertGreater(n, 50)
        self.assertGreaterEqual(exact, n - 1)

    def test_02_it_shows_at_once_and_the_project_has_its_anonymised_form(self):
        self.code("Alasdair Fenwick, he basically dragged me along")
        self.code("the committee asked me")
        self.code("day to day")                      # in another turn: it must keep its exact words
        self.assertEqual(self.shown()[0], WAS)
        mark = sitebuild.restored(self.st, self.L)[3]
        r = edits.correct(self.st, self.L, self.sid, TIME, "  " + TYPED.replace(" morning", "\n morning") + " ", "A")
        self.assertEqual((r["state"], r["words"], r["kept"], r["lost"]), ("crossed", [], 2, []))
        self.assertEqual(self.turn(), CROSSED)       # the project: anonymised by the table
        words, edited, _aside = self.shown()
        self.assertEqual(words, TYPED)               # the site: as typed, with the real names
        self.assertEqual(edited, {TIME: "crossed"})
        self.assertNotEqual(sitebuild.restored(self.st, self.L)[3], mark)    # the pages in the folder are out of date
        self.assertEqual(self.coded(), ["[former coordinator], he basically dragged me along", "day to day",
                                        "the committee asked me"])
        kept = os.listdir(os.path.join(self.L, "edits"))
        self.assertEqual(kept, [self.sid + ".json"])
        with open(os.path.join(self.L, "edits", kept[0]), encoding="utf-8") as f:
            self.assertTrue(json.load(f)["_about"].startswith("IDENTIFIABLE"))
        self.no_leak()

    def test_03_the_map_of_a_corrected_turn_is_exact(self):
        pic, maps, _c, _m = sitebuild.restored(self.st, self.L)
        real, m, anon = next(s for s in pic["sources"] if s["id"] == self.sid)["text"], maps[self.sid], self.text()
        at_a = at_r = 0
        for a0, a1, r0, r1, same in m.pieces:
            self.assertEqual((a0, r0), (at_a, at_r))
            self.assertEqual(anon[a0:a1] == real[r0:r1], bool(same))
            at_a, at_r = a1, r1
        self.assertEqual((at_a, at_r), (len(anon), len(real)))
        a = real.index("Saturday morning")
        self.assertEqual(anon[slice(*m.span_to_anon(a, a + 16))], "Saturday morning")
        a = real.index("Alasdair was the coordinator")
        self.assertEqual(anon[slice(*m.span_to_anon(a + 3, a + 12))], "[former coordinator] was")

    def test_04_it_survives_building_into_the_project(self):
        r = sources.bring_in(self.st)
        self.assertEqual(r["counts"]["unchanged"], 4)
        self.assertEqual(r["counts"]["corrections kept"], 1)
        self.assertEqual(self.turn(), CROSSED)
        os.remove(self.st.text_path(self.src))       # even made again from nothing
        self.st._texts.clear()
        r = sources.bring_in(self.st)
        self.assertEqual(self.turn(), CROSSED)
        self.assertEqual(self.shown()[0], TYPED)
        with open(sources.corrections_path(self.st, self.src), encoding="utf-8") as f:
            kept = json.load(f)
        self.assertEqual(kept["turns"][TIME]["now"], CROSSED)
        self.no_leak()

    def test_05_a_new_capitalised_word_holds_the_correction(self):
        before = self.text()
        typed = TYPED + " We met at Brunswick Hall, near Zebedee's place. Unusually early, in March."
        r = edits.correct(self.st, self.L, self.sid, TIME, typed, "A")
        self.assertEqual((r["state"], r["words"]), ("held", ["Brunswick Hall", "Zebedee", "Unusually"]))
        self.assertEqual(self.text(), before)        # nothing has crossed
        words, edited, _aside = self.shown()
        self.assertEqual((words, edited), (typed, {TIME: "held"}))
        self.assertEqual([(h["source"], h["time"], h["word"]) for h in edits.held(self.st, self.L)],
                         [("COORD_Helena", "00:00:22", w) for w in ("Brunswick Hall", "Zebedee", "Unusually")])
        self.assertEqual(sources.bring_in(self.st)["counts"]["unchanged"], 4)
        self.assertEqual(self.text(), before)
        self.no_leak()

    def test_06_it_crosses_only_after_its_decision(self):
        prep = model.Prepare(self.st.p, model.Machine(self.p["machine"]))
        sheet = {"Brunswick Hall": ("Places", "[hall A]"), "Zebedee": ("Third parties", "[neighbour]")}

        def add(word):
            return prep.add(sheet[word][0], word, sheet[word][1], edits.FORM)
        rows = {h["word"]: h["id"] for h in edits.held(self.st, self.L)}
        r = edits.decide(self.st, self.L, rows["Brunswick Hall"], "replace", add)
        self.assertEqual(r["counts"]["corrections still held"], 1)
        self.assertEqual(self.turn(), CROSSED)
        r = edits.decide(self.st, self.L, rows["Unusually"], "keep", add)
        self.assertEqual([h["word"] for h in edits.held(self.st, self.L)], ["Zebedee"])
        r = edits.decide(self.st, self.L, rows["Zebedee"], "replace", add)
        self.assertEqual(r["counts"]["corrections now in the project"], 1)
        self.assertEqual(edits.held(self.st, self.L), [])
        self.assertEqual(self.turn(), CROSSED + " We met at [hall A], near [neighbour]'s place. Unusually early, "
                                                "in March.")
        words, edited, _aside = self.shown()
        self.assertIn("Brunswick Hall, near Zebedee's place", words)
        self.assertEqual(edited, {TIME: "crossed"})
        self.assertEqual(self.coded(), ["[former coordinator], he basically dragged me along", "day to day",
                                        "the committee asked me"])
        with self.assertRaises(ValueError):          # decided once
            edits.decide(self.st, self.L, rows["Zebedee"], "keep", add)
        self.no_leak()

    def test_07_a_coding_that_cannot_be_placed_is_listed_not_dropped(self):
        n = len(self.st.codings)
        r = edits.correct(self.st, self.L, self.sid, TIME, "Sure. I started as a volunteer in twenty nineteen, "
                          "and later the committee asked me.", "A")
        self.assertEqual((r["state"], r["kept"]), ("crossed", 1))
        self.assertEqual([c["code"] for c in r["lost"]], ["Arrival"])
        self.assertEqual(len(self.st.codings), n - 1)
        self.assertEqual(self.coded(), ["day to day", "the committee asked me"])
        listed = [f for f in os.listdir(self.st.p.path("backups")) if f.startswith("lost-codings-")]
        self.assertEqual(len(listed), 1)
        with open(self.st.p.path("backups", listed[0]), encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual(d["codings"][0]["text"], "[former coordinator], he basically dragged me along")
        self.no_leak()

    def test_08_back_to_the_wording_before_any_correction(self):
        info = edits.info(self.st, self.L, self.sid, TIME)
        self.assertEqual((info["state"], info["original"]), ("crossed", WAS))
        r = edits.undo(self.st, self.L, self.sid, TIME)
        self.assertEqual((r["state"], r["lost"]), ("", []))
        self.assertEqual(self.text(), self.built())  # the text is exactly what its rows give
        self.assertEqual(self.shown(), (WAS, {}, []))
        self.assertEqual(self.coded(), ["day to day", "the committee asked me"])
        self.assertFalse(os.path.exists(sources.corrections_path(self.st, self.src)))
        r = edits.correct(self.st, self.L, self.sid, TIME, TYPED, "A")
        r = edits.correct(self.st, self.L, self.sid, TIME, WAS, "A")     # typed back by hand: the same thing
        self.assertEqual(r["state"], "")
        self.assertEqual(self.text(), self.built())

    def test_09_a_correction_the_table_cannot_tell_apart_changes_only_the_site(self):
        before = self.text()
        typed = WAS.replace("And Alasdair was", "And Alistair Fennick was")
        r = edits.correct(self.st, self.L, self.sid, TIME, typed, "A")
        self.assertEqual(r["state"], "crossed")
        self.assertEqual(self.text(), before)        # both are [former coordinator] to the project
        self.assertEqual(self.shown()[:2], (typed, {TIME: "crossed"}))
        self.assertFalse(os.path.exists(sources.corrections_path(self.st, self.src)))
        edits.undo(self.st, self.L, self.sid, TIME)
        self.assertEqual(self.shown(), (WAS, {}, []))

    def test_10_ignored_it_stays_on_the_site_only(self):
        before = self.text()
        typed = WAS + " Then ask Zebedee."
        r = edits.correct(self.st, self.L, self.sid, TIME, typed, "A")
        self.assertEqual(r["state"], "crossed")      # Zebedee is in the table by now (test 06)
        self.assertIn("Then ask [neighbour].", self.turn())
        typed = WAS + " Then ask Mallory."
        r = edits.correct(self.st, self.L, self.sid, TIME, typed, "A")
        self.assertEqual(r["state"], "held")
        before = self.text()
        rows = edits.held(self.st, self.L)
        r = edits.decide(self.st, self.L, rows[0]["id"], "ignore")
        self.assertEqual(edits.held(self.st, self.L), [])
        self.assertEqual(self.text(), before)
        self.assertEqual(self.shown()[:2], (typed, {TIME: "ignored"}))
        self.assertEqual(edits.retry(self.st, self.L)["corrections now in the project"], 0)
        self.no_leak()
        edits.undo(self.st, self.L, self.sid, TIME)

    def test_11_what_may_be_typed(self):
        for bad in ("", "   \n "):
            with self.assertRaises(ValueError):
                edits.correct(self.st, self.L, self.sid, TIME, bad, "A")
        with self.assertRaises(ValueError):
            edits.correct(self.st, self.L, self.sid, TIME, "x" * (edits.LIMIT + 1), "A")
        with self.assertRaises(ValueError):
            edits.correct(self.st, self.L, self.sid, "00:59:59.000", "No such turn.", "A")
        r = edits.correct(self.st, self.L, self.sid, TIME, "One line.\n\n[00:00:23.000] Mallory: a second turn?", "A")
        self.assertEqual(r["state"], "held")         # Mallory is new; and it is one paragraph whatever was typed
        self.assertEqual(len(parse_turns(self.text())), len(parse_turns(self.built())))
        edits.undo(self.st, self.L, self.sid, TIME)
        self.assertEqual(self.text(), self.built())


class AnonymisedAgain(Base):
    """Step 3 run again after the table has changed."""

    def apply(self):
        prep = model.Prepare(self.st.p, model.Machine(self.p["machine"]))
        self.assertTrue(prep.apply()["ok"])
        self.st.fresh()
        return edits.recross(self.st, self.L)

    def test_1_a_term_added_since_is_replaced_in_a_correction_too(self):
        # "Saturday" is in the interview already, so a correction may bring it in again
        typed = "Hi Tobias. Hi Miriam. Happy to be here this Saturday."
        r = edits.correct(self.st, self.L, self.sid, "00:00:12.630", typed, "A")
        self.assertEqual(r["state"], "crossed")
        self.assertEqual(self.turn("00:00:12.630"), "Hi [Researcher 2]. Hi [Researcher 1]. Happy to be here this "
                                                    "Saturday.")
        r = edits.correct(self.st, self.L, self.sid, TIME, TYPED, "A")
        prep = model.Prepare(self.st.p, model.Machine(self.p["machine"]))
        self.assertTrue(prep.add("Dates", "Saturday", "[a day]", "test")["ok"])
        n = self.apply()
        self.assertEqual(n["corrections anonymised again"], 2)
        self.assertNotIn("Saturday", self.turn("00:00:12.630"))
        self.assertNotIn("Saturday", self.turn())
        r = sources.bring_in(self.st)
        # the first turn was built without the word, so its correction is put back, in its new form;
        # the second was built with it and has changed, so its correction is set aside and counted
        self.assertEqual((r["counts"].get("corrections kept"), r["counts"].get("corrections set aside")), (1, 1))
        self.assertEqual(self.turn("00:00:12.630"), "Hi [Researcher 2]. Hi [Researcher 1]. Happy to be here this "
                                                    "[a day].")
        self.assertIn("one [a day]. And", self.turn())
        self.assertEqual(leaks_in(self.p["root"], self.key["leaks"] + NEW + ["Saturday"]), [])
        words, edited, aside = self.shown()
        self.assertIn("one Saturday. And", words)    # the site shows the turn as the project has it now
        self.assertEqual((edited, aside), ({"00:00:12.630": "crossed"}, [TIME]))
        info = edits.info(self.st, self.L, self.sid, TIME)
        self.assertEqual((info["state"], info["earlier"]), ("aside", TYPED))
        r = edits.correct(self.st, self.L, self.sid, TIME, TYPED, "A")     # used again, on the new wording
        self.assertEqual(r["state"], "crossed")
        self.assertIn("one [a day] morning", self.turn())
        self.assertEqual(self.shown()[1], {"00:00:12.630": "crossed", TIME: "crossed"})

    def test_2_never_put_back_into_a_transcript_anonymised_since(self):
        """Without the table to hand, step 4c cannot anonymise a correction again. So it
        puts one back only into the transcript it was anonymised for."""
        with open(sources.corrections_path(self.st, self.src), encoding="utf-8") as f:
            d = json.load(f)
        d["turns"][TIME]["vtt"] = "an earlier writing of the transcript"
        model.write_json(sources.corrections_path(self.st, self.src), d)
        text, put, aside = sources.with_corrections(self.st, self.src, self.built())
        self.assertEqual((put, aside), (1, 1))
        self.assertNotIn("morning", text)


class OverHttp(unittest.TestCase):
    """The site's own program takes the correction; step 2 of the Workflow decides what is held."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-edits-http-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        with open(cls.p["key"], encoding="utf-8") as f:
            cls.key = json.load(f)
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id
        cls.P = "/api/p/%s/" % cls.pid
        cls.s.post(cls.P + "prep/finish", {})
        cls.site = cls.s.site(cls.pid)
        st = Study(cls.p["root"])
        cls.sid = next(s["id"] for s in st.sources if s["name"].endswith("Helena"))

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def page(self):
        status, _h, body = self.site.raw("GET", "/sources/COORD-Helena.html", headers={"Cookie": self.site.cookie})
        self.assertEqual(status, 200)
        return body.decode("utf-8")

    def test_1_only_the_site_s_own_page_may_correct(self):
        body = {"source": self.sid, "time": TIME, "text": TYPED}
        status, _h, _b = self.site.raw("POST", "/_qualcite/turn", body, {"X-From-Site": "1"})
        self.assertEqual(status, 403)                # no pass
        status, _h, _b = self.site.raw("POST", "/_qualcite/turn", body, {"Cookie": self.site.cookie})
        self.assertEqual(status, 403)                # a form on another website cannot send the header
        status, _h, _b = self.site.raw("GET", "/_qualcite/turn/%s?t=%s" % (self.sid, TIME))
        self.assertEqual(status, 403)
        self.assertEqual(self.site.get("state")["edit_why"], "")

    def test_2_corrected_on_the_page_shown_at_once(self):
        d = self.site.get("turn/%s?t=%s" % (self.sid, TIME))
        self.assertEqual((d["text"], d["state"]), (WAS, ""))
        self.assertIn('data-tsf="%s"' % TIME, self.page())
        r = self.site.post("turn", {"source": self.sid, "time": TIME, "text": TYPED})
        self.assertEqual((r["state"], r["lost"]), ("crossed", []))
        page = self.page()
        self.assertIn("one Saturday morning. Alasdair was the coordinator then", page)
        self.assertIn('<span class="edtag crossed"', page)
        d = self.site.get("turn/%s?t=%s" % (self.sid, TIME))
        self.assertEqual((d["text"], d["state"], d["original"]), (TYPED, "crossed", WAS))
        st = Study(self.p["root"])
        self.assertIn(CROSSED, st.text(st.source(self.sid)))
        self.assertTrue(self.site.get("state")["stale"])     # the pages in the folder are older now
        self.site.desk._timer.join(30)                       # the .qdpx follows
        self.assertEqual(leaks_in(self.p["root"], self.key["leaks"] + NEW), [])

    def test_3_held_listed_in_step_2_with_the_word_and_decided_there(self):
        typed = TYPED + " We met at Brunswick Hall."
        r = self.site.post("turn", {"source": self.sid, "time": TIME, "text": typed})
        self.assertEqual((r["state"], r["words"]), ("held", ["Brunswick Hall"]))
        self.assertIn('<span class="edtag held"', self.page())
        self.assertIn("We met at Brunswick Hall.", self.page())
        held = self.s.get(self.P + "prep/status")["held"]
        self.assertEqual([(h["source"], h["time"], h["word"]) for h in held], [("COORD_Helena", "00:00:22",
                                                                               "Brunswick Hall")])
        self.assertEqual(leaks_in(self.p["root"], self.key["leaks"] + NEW), [])
        self.s.post(self.P + "prep/held", {"id": held[0]["id"], "action": "replace", "sheet": "Places"}, ok=400)
        r = self.s.post(self.P + "prep/held", {"id": held[0]["id"], "action": "replace", "sheet": "Places",
                                               "substitution": "[hall A]"})
        self.assertTrue(r["ok"])
        self.assertEqual((r["held"], r["counts"]["corrections now in the project"]), ([], 1))
        st = Study(self.p["root"])
        self.assertIn("We met at [hall A].", st.text(st.source(self.sid)))
        page = self.page()
        self.assertIn("We met at Brunswick Hall.", page)
        self.assertIn('<span class="edtag crossed"', page)
        self.assertEqual(leaks_in(self.p["root"], self.key["leaks"] + NEW), [])

    def test_4_step_3_again_takes_corrections_through_the_table_again(self):
        r = self.s.post(self.P + "prep/apply", {})
        self.assertTrue(r["ok"])
        r = self.s.post(self.P + "prep/finish", {})
        self.assertEqual(r["counts"].get("corrections kept"), 1)
        st = Study(self.p["root"])
        self.assertIn("We met at [hall A].", st.text(st.source(self.sid)))
        self.assertEqual(leaks_in(self.p["root"], self.key["leaks"] + NEW), [])

    def test_5_undone_from_the_page(self):
        r = self.site.post("turn/undo", {"source": self.sid, "time": TIME})
        self.assertEqual(r["state"], "")
        page = self.page()
        self.assertIn("one Saturday. And Alasdair was the coordinator then", page)
        self.assertNotIn('<span class="edtag crossed"', page)
        st = Study(self.p["root"])
        self.assertNotIn("morning", st.text(st.source(self.sid)))


if __name__ == "__main__":
    unittest.main()
