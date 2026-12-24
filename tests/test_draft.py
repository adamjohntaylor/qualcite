#!/usr/bin/env python3
"""test_draft.py - build step 2 of version 3 (docs/DESIGN-history.md section 16): the table drafted by
the language model on this computer.

The model is the scripted fake (tests/fake_model.py), so what is tested here is everything that
is NOT the model: what code does with a model's answers. Whether the real model finds what it
should is measured on the laptop (tools/measure_draft.py), not here.

Run on the synthetic study with its two harder interviews (every name invented):

    python -B -m unittest discover -s tests -p "test_draft.py"
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for sub in ("tests", "tools", os.path.join("app", "pipeline"), "app"):
    sys.path.insert(0, os.path.join(ROOT, sub))

import anon_table                        # noqa: E402
import draft                             # noqa: E402
import handover                          # noqa: E402
import localmodel as lm                  # noqa: E402
import make_synthetic_study as syn       # noqa: E402
import model                             # noqa: E402
from fake_model import Fake              # noqa: E402
from study import Study                  # noqa: E402
from test_app import Server              # noqa: E402

LEO = "GMT20260316-020000_Recording.transcript.vtt"
KINDS = {"Wattlebrook Community Garden": "organisation", "Wattlebrook": "organisation",
         "Kestrel Ridge Neighbourhood House": "organisation", "Kestrel Ridge": "organisation",
         "Quillfeather Shire Council": "organisation", "Quillfeather": "organisation",
         "Quillfeather Gardens Alliance": "organisation", "QGA": "organisation", "Qga": "organisation",
         "Lower Marrowby": "place", "Pennywhistle Creek": "place", "Tarragon Lane": "place",
         "Walter Brook": "organisation", "Wattle Brooke": "organisation"}
FINDS = [("Alistair Fennick", "person", "g-alasdair", "Alasdair Fenwick", False),
         ("David Attenborough", "person", "g-da", "David Attenborough", True),
         ("United Nations", "organisation", "g-un", "United Nations", True),
         ("ottoline", "person", "g-ott", "ottoline", False), ("grace", "person", "g-grace", "grace", False),
         ("saltbush collective", "organisation", "g-salt", "saltbush collective", False),
         ("oh four nine one, five seven oh, one five six", "contact", "g-ph", "", False),
         ("the only beekeeper on the committee", "role", "g-bee", "", False),
         ("dorothea.p@wattlebrook.example", "contact", "g-mail", "", False),
         ("council", "organisation", "g-quillfeather", "Quillfeather Shire Council", False)]
MISHEARD = [("Walter Brook", "Wattlebrook", False, ""), ("Wattle Brooke", "Wattlebrook", False, ""),
            ("Heather", "Quillfeather", True, "letter"), ("Qga", "QGA", False, ""),
            ("hoogle culture", "hugelkultur", False, "")]


def setup(tmp, full_table):
    """The harder study, a table (the speakers only, or the whole key), and a fake model with a key."""
    p = syn.copy_of(os.path.join(tmp, "study"), "table", quiet=True, hard=True, speakers_only=not full_table)
    cfg = lm.Config(os.path.join(os.path.dirname(p["machine"]), "model.json"))
    fake = Fake("good", mishearings=MISHEARD, finds=FINDS, kinds=KINDS)
    cfg.setup(fake.url)
    fake.key = cfg.key
    project = model.Project(p["root"])
    prep = model.Prepare(project, model.Machine(p["machine"]))
    return p, cfg, fake, prep


def cue(path, n):
    return [c for c in anon_table.read_vtt(path) if c["n"] == n][0]["text"]


class FromNothing(unittest.TestCase):
    """The table holds the speakers and nothing else. The model's finds go to the list; nothing goes
    into the table until the researcher accepts it."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-draft-")
        cls.p, cls.cfg, cls.fake, cls.prep = setup(cls.tmp, False)
        cls.r = draft.run(cls.prep, cls.cfg, pause=0)
        cls.rows = {r["term"]: r for r in draft.rows(cls.p["locked"]) if not r["only"]}
        cls.limited = {r["term"]: r for r in draft.rows(cls.p["locked"]) if r["only"]}

    @classmethod
    def tearDownClass(cls):
        cls.fake.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_it_ran_and_said_only_numbers(self):
        self.assertTrue(self.r["ok"])
        for k, v in self.r["counts"].items():
            self.assertIsInstance(v, int, k)
        self.assertEqual(self.r["counts"]["transcripts"], 6)
        text = json.dumps(self.r)
        for leak in syn.LEAKS + syn.HARD_LEAKS:
            self.assertNotIn(leak, text)

    def test_02_every_question_went_with_the_key_at_temperature_0(self):
        asked = self.fake.asked
        self.assertTrue(asked)
        self.assertEqual(self.fake.refused, 1)                  # the one request sent without it, to see it refused
        self.assertEqual({(b["temperature"], b["seed"]) for b in asked}, {(0, lm.SEED)})
        jobs = {b["messages"][0]["content"].split("\n")[0] for b in asked}
        self.assertEqual(jobs, {"JOB: find", "JOB: mishear"})
        mis = [b for b in asked if b["messages"][0]["content"].startswith("JOB: mishear")][0]
        self.assertIn("meant", json.dumps(mis["response_format"]))
        names = mis["response_format"]["json_schema"]["schema"]["properties"]["items"]["items"]["properties"]["meant"]["enum"]
        self.assertIn("Wattlebrook", names)                     # a name the first pass found, from another interview
        self.assertIn("hugelkultur", names)                     # a term the researcher keeps right
        self.assertNotIn("rafael.okl", names)                   # a user name is not a name to hear

    def test_03_what_a_scan_cannot_see_is_on_the_list(self):
        for term in ("ottoline", "grace", "saltbush collective", "Tarragon Lane",
                     "oh four nine one, five seven oh, one five six", "the only beekeeper on the committee"):
            self.assertIn(term, self.rows, term)
        self.assertEqual(self.rows["oh four nine one, five seven oh, one five six"]["substitution"],
                         "[phone number redacted]")
        self.assertEqual(self.rows["dorothea.p@wattlebrook.example"]["substitution"], "[email address redacted]")
        role = self.rows["the only beekeeper on the committee"]
        self.assertEqual((role["sheet"], role["substitution"]), ("Roles and descriptions", ""))
        self.assertIn("say what replaces it", role["why"])

    def test_04_forms_of_one_thing_share_one_replacement_written_by_code(self):
        a, b = self.rows["Wattlebrook Community Garden"], self.rows["Wattlebrook"]
        self.assertEqual((a["sheet"], a["substitution"]), ("Organisations", b["substitution"]))
        self.assertRegex(a["substitution"], r"^\[organisation [A-Z]\]$")
        self.assertEqual(a["same_as"], b["same_as"])
        self.assertTrue(a["same_as"])
        self.assertEqual(b["normal"], "Wattlebrook Community Garden")
        c = self.rows["Quillfeather Shire Council"]
        self.assertRegex(c["substitution"], r"^\[council [A-Z]\]$")
        self.assertRegex(self.rows["Pennywhistle Creek"]["substitution"], r"^\[creek [A-Z]\]$")
        fen = [self.rows[t] for t in ("Alasdair Fenwick", "Alasdair", "Fenwick")]
        self.assertEqual(len({r["substitution"] for r in fen}), 1)
        self.assertRegex(fen[0]["substitution"], r"^\[third party \d+\]$")

    def test_05_two_people_or_things_never_share_a_replacement(self):
        by = {}
        for r in list(self.rows.values()) + list(self.limited.values()):
            if r["substitution"].startswith("[") and "redacted" not in r["substitution"]:
                by.setdefault(r["substitution"], set()).add(r["same_as"] or r["id"])
        for sub, who in by.items():
            self.assertEqual(len(who), 1, sub)
        self.assertNotEqual(self.rows["Ingrid Vasquez-Moreau"]["substitution"], self.rows["Marguerite"]["substitution"])
        self.assertNotEqual(self.rows["Quillfeather Shire Council"]["substitution"],
                            self.rows["Quillfeather Gardens Alliance"]["substitution"])

    def test_06_no_replacement_is_a_name(self):
        real = {w.lower() for w in syn.LEAKS + syn.HARD_LEAKS}
        for r in list(self.rows.values()) + list(self.limited.values()):
            if r["sheet"] == "Retained verbatim" or not r["substitution"]:
                continue
            self.assertTrue(r["substitution"].startswith("["), r["substitution"])
            for w in re.findall(r"[A-Za-z]+", r["substitution"]):
                self.assertNotIn(w.lower(), real)

    def test_07_speakers_names_are_left_to_the_speakers_sheet_and_public_names_are_kept(self):
        self.assertNotIn("council", self.rows)                 # a general word is not a name, whatever it was tied to
        for term in ("Dorothea", "Dorothea Pemberton", "Miriam", "Tobias Ng", "Leopold"):
            self.assertNotIn(term, self.rows, term)
        self.assertGreater(self.r["counts"]["forms your table already holds"]
                           + self.r["counts"]["speakers' names (left to the Speakers sheet)"], 5)
        da = self.rows["David Attenborough"]
        self.assertEqual((da["sheet"], da["substitution"]), ("Retained verbatim", "David Attenborough"))

    def test_08_a_mishearing_is_listed_with_the_name_it_belongs_to(self):
        w = self.rows["Wattlebrook"]
        for wrong in ("Walter Brook", "Wattle Brooke"):
            r = self.rows[wrong]                               # nowhere else in the study: replaced everywhere
            self.assertEqual((r["substitution"], r["same_as"], r["only"]), (w["substitution"], w["same_as"], ""))
            self.assertIn('a mishearing of "Wattlebrook"', r["why"])
        af = self.rows["Alistair Fennick"]                     # named by the first pass itself
        self.assertEqual(af["substitution"], self.rows["Alasdair Fenwick"]["substitution"])
        self.assertEqual(af["normal"], "Alasdair Fenwick")

    def test_09_a_wording_that_is_also_a_name_is_limited_to_where_it_was_found(self):
        person, wrong = self.rows["Heather"], self.limited["Heather"]
        self.assertRegex(person["substitution"], r"^\[third party \d+\]$")
        # "Quillfeather" alone could be the council or the alliance, so code ties it to neither
        self.assertEqual(wrong["substitution"], self.rows["Quillfeather"]["substitution"])
        self.assertNotIn(self.rows["Quillfeather"]["substitution"],
                         (self.rows["Quillfeather Shire Council"]["substitution"],
                          self.rows["Quillfeather Gardens Alliance"]["substitution"]))
        self.assertEqual(wrong["only"], LEO + "#8")
        self.assertNotEqual(person["id"], wrong["id"])
        self.assertIn("only where it was found", wrong["why"])

    def test_10_capitals_alone_are_counted_and_need_no_row(self):
        self.assertEqual(self.r["counts"]["of them wrong only in capitals or spacing"], 1)
        self.assertNotIn("Qga", self.limited)
        self.assertIn("QGA", self.rows)

    def test_11_a_term_that_is_not_a_name_is_listed_with_its_right_form_and_no_replacement(self):
        r = self.rows["hoogle culture"]                        # a mishearing of the one right form the table held
        self.assertEqual((r["sheet"], r["substitution"], r["normal"]), ("Normal forms", "", "hugelkultur"))
        self.assertIn("which your table holds", r["why"])
        t = anon_table.Table(self.p["table"], ["COORD", "VOL"])
        self.assertEqual(t.model_rows(False), [])              # nothing is written into the table by drafting
        self.assertEqual(handover.n_unreviewed(Study(self.p["root"])), 0)

    def test_12_nothing_of_it_is_in_the_project_folder(self):
        for d, _dirs, files in os.walk(self.p["root"]):
            for f in files:
                with open(os.path.join(d, f), encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
                for leak in syn.LEAKS + syn.HARD_LEAKS:
                    self.assertNotIn(leak, text, "%s in %s" % (leak, f))
        self.assertTrue(os.path.isfile(os.path.join(self.p["locked"], "draft", "suggestions.json")))

    def test_13_a_transcript_already_read_is_not_read_again(self):
        before = len(self.fake.asked)
        r = draft.run(self.prep, self.cfg, pause=0)
        self.assertEqual(len(self.fake.asked), before)
        self.assertEqual(r["counts"]["transcripts read before (not read again)"], 6)
        self.assertEqual({x["term"]: x["substitution"] for x in draft.rows(self.p["locked"]) if not x["only"]},
                         {k: v["substitution"] for k, v in self.rows.items()})
        run = draft.last_run(self.p["locked"])
        self.assertEqual((run["find prompt"], run["mishear prompt"], run["seed"]), ("find-1", "mishear-2", lm.SEED))


    def test_14_the_measuring_program_scores_a_run_against_the_key(self):
        import measure_draft
        with open(self.p["key"], encoding="utf-8") as f:
            key = json.load(f)
        S, detail = measure_draft.score(self.p, key, anon_table)
        self.assertEqual((S["mishearings in the key"], S["of them found"], S["of them tied to the right name"]),
                         (6, 6, 6), detail["mishearings"])
        self.assertEqual(S["one is also an ordinary name: limited to its own cue"], 1)
        self.assertEqual(S["the neighbour who bears that name keeps a row of her own"], 1)
        self.assertEqual(S["of them wrongly given one replacement"], 0)
        self.assertEqual(S["of them kept as they are"], 2)
        self.assertGreaterEqual(S["what a scan cannot see: found"], 6)
        # the fake lists no dates; the scan does, and they are still in the review workbook
        self.assertEqual(detail["terms missed"], ["14th of March 2025", "2nd of February 2026"])
        self.assertGreater(self.r["counts"]["listed by the scan and not by the model (still in the review workbook)"], 0)


class ThroughThePage(unittest.TestCase):
    """The same, as the researcher meets it: started from the Workflow page, the rows in step 2's
    list, accepted there, and step 3 run."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-draft-page-")
        cls.p, cls.cfg, cls.fake, cls.prep = setup(cls.tmp, False)
        cls.s = Server(cls.p["machine"])
        cls.P = "/api/p/%s/" % model.Project(cls.p["root"]).id

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        cls.fake.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def wait(self):
        for _ in range(600):
            d = self.s.get(self.P + "prep/draft")
            if not d["running"]:
                return d
            time.sleep(0.1)
        self.fail("the model did not finish")

    def test_1_started_from_the_page_it_reports_counts_and_nothing_else(self):
        d = self.s.post(self.P + "prep/draft", {"action": "start"})
        self.assertTrue(d["running"] or d["counts"])
        d = self.wait()
        self.assertEqual(d["error"], "")
        self.assertGreater(d["counts"]["suggestions on the list"], 20)
        text = json.dumps(d)
        for leak in syn.LEAKS + syn.HARD_LEAKS:
            self.assertNotIn(leak, text)

    def test_2_the_rows_are_in_the_list_step_2_already_has(self):
        st = self.s.get(self.P + "prep/status")
        rows = {r["term"]: r for r in st["suggestions"]["rows"] if not r.get("only")}
        self.assertEqual(st["suggestions"]["local"], len(st["suggestions"]["rows"]))
        self.assertEqual(rows["Wattlebrook"]["origin"], "local")
        self.assertNotIn("needs_raw", rows["Wattlebrook"])       # read from the raw transcripts: it is raw wording (4.2.3)
        self.assertEqual(rows["Wattlebrook"]["group"], 4)       # two forms and two mishearings of one garden
        self.assertEqual(rows["0491 570 156"]["sheet"], "Contacts")             # whatever the model called it
        for junk in ("When", "I'm", "There", "March", "I'm Miriam Halloran", "At Wattlebrook Community Garden"):
            self.assertNotIn(junk, rows, junk)                  # ordinary words are not names
        self.assertTrue(rows["Wattlebrook"]["bulk"])
        self.assertFalse(rows["the only beekeeper on the committee"]["eff_sub"])
        self.assertEqual((st["made"], st["unreviewed"]), ([], 0))
        self.assertTrue(rows["hoogle culture"]["bulk"])         # kept, with its right form: needs no replacement
        c = rows["Walter Brook"]["context"][0]                  # each row in the sentence it stands in
        self.assertEqual(c["before"] + c["hit"] + c["after"], "When I started at Walter Brook nobody explained the roster.")
        lim = [r for r in st["suggestions"]["rows"] if r.get("only")][0]
        self.assertEqual((lim["term"], lim["places"], lim["context"][0]["before"]), ("Heather", 1, "The letter from "))
        self.assertEqual(rows["Heather"]["places"], 2)          # the neighbour's row counts both; her own cue first
        self.assertTrue(rows["Heather"]["context"][0]["before"].startswith("My neighbour"))

    def test_3_one_rejected_one_edited_the_rest_accepted_together(self):
        st = self.s.get(self.P + "prep/status")
        rows = {r["term"]: r for r in st["suggestions"]["rows"] if not r.get("only")}
        self.s.post(self.P + "prep/suggest", {"id": rows["Marguerite"]["id"], "action": "reject"})
        r = self.s.post(self.P + "prep/suggest", {"id": rows["the only beekeeper on the committee"]["id"],
                                                  "action": "edit", "substitution": "[a committee member]"})
        self.assertEqual(r["edited"], 1)
        st = self.s.get(self.P + "prep/status")
        shown = [{"id": r["id"], "sheet": r["sheet"], "substitution": r["substitution"]}
                 for r in st["suggestions"]["rows"]]
        r = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": shown})
        self.assertTrue(r["ok"], r.get("out"))
        self.assertEqual(r["counts"]["left on the list"], 0, r.get("out"))
        t = anon_table.Table(self.p["table"], ["COORD", "VOL"])
        by = {}
        for e in t.entries:
            by.setdefault(e["term"], []).append(e)
        self.assertNotIn("Marguerite", by)
        self.assertEqual(by["the only beekeeper on the committee"][0]["repl"], "[a committee member]")
        w = by["Walter Brook"][0]
        self.assertEqual((w["source"], w["reviewed"], w["normal"], w["only"]),
                         ("local model", True, "Wattlebrook Community Garden", None))
        self.assertEqual(sorted((e["only"] is None) for e in by["Heather"]), [False, True])
        self.assertEqual(self.s.get(self.P + "prep/status")["unreviewed"], 0)     # accepting a row is its review
        self.assertEqual([(n["term"], n["normal"], n["reviewed"]) for n in t.normals if n["source"] == "local model"],
                         [("hoogle culture", "hugelkultur", True)])
        with open(os.path.join(self.p["audit"], model.DECISIONS_NAME), encoding="utf-8-sig") as f:
            log = f.read()
        self.assertIn("accepted with the rest (found by the local model)", log)
        self.assertIn("rejected (found by the local model)", log)

    def test_4_step_3_replaces_the_mishearing_where_it_was_found_and_the_name_elsewhere(self):
        self.assertTrue(self.s.post(self.P + "prep/apply")["ok"])
        path = os.path.join(self.p["root"], "anonymised", "VOL_Edwin_anon.vtt")
        t = anon_table.Table(self.p["table"], ["COORD", "VOL"])
        repl = {}
        for e in t.entries:
            repl.setdefault((e["term"], e["only"] is None), e["repl"])
        garden, council, heather = repl[("Wattlebrook", True)], repl[("Heather", False)], repl[("Heather", True)]
        self.assertEqual(council, repl[("Quillfeather", True)])
        self.assertEqual(cue(path, 5), "When I started at %s nobody explained the roster." % garden)
        self.assertEqual(cue(path, 6), "The people at %s are kind, though." % garden)
        self.assertIn("My neighbour %s waters my plot" % heather, cue(path, 4))
        self.assertIn("The letter from %s said the lease was safe" % council, cue(path, 8))
        self.assertNotEqual(council, heather)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for leak in ("Walter", "Brooke", "Heather", "Wattlebrook", "Quillfeather"):
            self.assertNotIn(leak, text)

    def test_5_nothing_goes_out_to_be_coded_while_a_model_made_row_is_unreviewed(self):
        # drafting no longer makes such a row; the unattended tidying run will, and the rule is kept for it
        self.prep.add("Organisations", "Kessel Rich", "[organisation A]", draft.FORM_MISHEARD, normal="Kestrel Ridge",
                      source="local model")
        d = self.s.post(self.P + "ai/export", {}, ok=400)
        self.assertIn("still needs checking", json.dumps(d))
        made = self.s.get(self.P + "prep/status")["made"]
        r = self.s.post(self.P + "prep/made", {"id": made[0]["id"], "action": "review"})
        self.assertEqual((self.s.get(self.P + "prep/status")["made"], r["unreviewed"]), ([], 0))
        self.s.post(self.P + "prep/finish", {"mode": "zoom"})
        self.assertIn("sources", self.s.post(self.P + "ai/export", {}))


class IntoATableThatHoldsTheNames(unittest.TestCase):
    """The table already holds the study's names. A mishearing of one of them is a suggestion like any
    other, beside that name (2.9.5): nothing goes into the table until it is accepted."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-draft-table-")
        cls.p, cls.cfg, cls.fake, cls.prep = setup(cls.tmp, True)
        cls.prep.add("Normal forms", "hugelkultur", "", "a term to keep right", normal="hugelkultur")
        cls.r = draft.run(cls.prep, cls.cfg, pause=0)
        cls.s = Server(cls.p["machine"])
        cls.P = "/api/p/%s/" % model.Project(cls.p["root"]).id

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        cls.fake.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def listed(self):
        return {r["term"]: r for r in self.s.get(self.P + "prep/status")["suggestions"]["rows"]}

    def test_1_the_mishearings_are_on_the_list_and_the_table_is_untouched(self):
        rows = self.listed()
        self.assertEqual({t for t, r in rows.items() if "a mishearing of" in r["why"]},
                         {"Walter Brook", "Wattle Brooke", "Heather", "hoogle culture"})
        self.assertEqual((rows["Walter Brook"]["substitution"], rows["Walter Brook"]["sheet"], rows["Walter Brook"]["only"]),
                         ("[community garden A]", "Organisations", ""))
        self.assertEqual(rows["Walter Brook"]["same_as"], rows["Wattle Brooke"]["same_as"])
        self.assertEqual(rows["Walter Brook"]["group"], 2)
        self.assertEqual((rows["Heather"]["substitution"], rows["Heather"]["only"]), ("[local council A]", LEO + "#8"))
        self.assertEqual(rows["Heather"]["in_table"], "")      # the neighbour's own row is no clash with a limited one
        self.assertTrue(all(rows[t]["bulk"] for t in ("Walter Brook", "Wattle Brooke", "Heather", "hoogle culture")))
        self.assertEqual(self.r["counts"]["mishearings on the list, of a name your table holds"], 4)
        self.assertEqual(self.r["counts"]["of them limited to the cues where they were found"], 1)
        self.assertNotIn("Alistair Fennick", rows)             # in the table already, by the researcher's own row
        self.assertEqual(anon_table.Table(self.p["table"], ["COORD", "VOL"]).model_rows(False), [])
        self.assertEqual(handover.n_unreviewed(Study(self.p["root"])), 0)

    def test_1z_a_decision_answers_at_once_and_the_last_three_can_be_taken_back(self):
        rows = self.listed()
        r = self.s.post(self.P + "prep/suggest", {"id": rows["Wattle Brooke"]["id"], "action": "reject", "quick": True})
        self.assertNotIn("suggestions", r)                     # the page keeps its own list: nothing is worked out again
        self.assertEqual([(u["term"], u["action"]) for u in r["undo"]], [("Wattle Brooke", "rejected")])
        w = rows["Walter Brook"]
        r = self.s.post(self.P + "prep/suggest", {"id": w["id"], "action": "accept", "sheet": w["sheet"],
                                                  "substitution": w["substitution"], "quick": True})
        self.assertTrue(r["ok"], r.get("out"))
        self.assertEqual([(u["term"], u["action"]) for u in r["undo"]],
                         [("Walter Brook", "accepted"), ("Wattle Brooke", "rejected")])
        self.assertEqual({m["term"] for m in anon_table.Table(self.p["table"], ["COORD", "VOL"]).model_rows(False)},
                         {"Walter Brook"})
        self.assertNotIn("Walter Brook", self.listed())
        r = self.s.post(self.P + "prep/suggest", {"id": w["id"], "action": "undo"})     # out of the table, back on the list
        self.assertEqual((r["ok"], r["undone"]), (True, "accepted"))
        self.assertEqual(anon_table.Table(self.p["table"], ["COORD", "VOL"]).model_rows(False), [])
        self.assertEqual(r["suggestions"]["rows"][0]["term"], "Walter Brook")
        r = self.s.post(self.P + "prep/suggest", {"id": rows["Wattle Brooke"]["id"], "action": "undo"})
        self.assertEqual(r["undone"], "rejected")
        self.assertEqual(r["suggestions"]["undo"], [])
        back = self.listed()
        self.assertEqual({t for t, x in back.items() if "a mishearing of" in x["why"]},
                         {"Walter Brook", "Wattle Brooke", "Heather", "hoogle culture"})
        self.assertEqual(back["Walter Brook"]["substitution"], "[community garden A]")
        with open(os.path.join(self.p["audit"], model.DECISIONS_NAME), encoding="utf-8-sig") as f:
            log = f.read()
        self.assertIn("taken back: accepted (found by the local model)", log)
        self.assertIn("taken back: rejected (found by the local model)", log)

    def test_2_one_rejected_the_rest_accepted_and_step_3_applies_them(self):
        rows = self.listed()
        self.s.post(self.P + "prep/suggest", {"id": rows["Wattle Brooke"]["id"], "action": "reject"})
        shown = [{"id": r["id"], "sheet": r["sheet"], "substitution": r["substitution"]}
                 for r in self.listed().values() if "a mishearing of" in r["why"]]
        r = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": shown})
        self.assertTrue(r["ok"], r.get("out"))
        t = anon_table.Table(self.p["table"], ["COORD", "VOL"])
        kept, conflicts, _shared = t.conflicts()
        self.assertEqual(conflicts, [])
        self.assertEqual(kept["heather"]["repl"], "[neighbour]")
        self.assertEqual({m["term"] for m in t.model_rows(False)}, {"Walter Brook", "Heather", "hoogle culture"})
        self.assertEqual(t.model_rows(), [])                   # accepted is reviewed: the export does not wait
        r = self.prep.apply()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual(r["counts"][model.UNREVIEWED_COUNT], 0)
        path = os.path.join(self.p["root"], "anonymised", "VOL_Edwin_anon.vtt")
        self.assertIn("My neighbour [neighbour] waters", cue(path, 4))
        self.assertIn("The letter from [local council A] said", cue(path, 8))
        self.assertIn("at [community garden A] nobody", cue(path, 5))
        self.assertIn("Wattle Brooke", cue(path, 6))           # rejected: left as Zoom wrote it

    def test_3_what_was_rejected_is_not_offered_again(self):
        r = draft.run(self.prep, self.cfg, pause=0)
        self.assertEqual(r["counts"]["removed by you before (not made again)"], 1)
        self.assertNotIn("Wattle Brooke", self.listed())

    def test_4_met_at_another_cue_the_limited_row_gains_the_cue(self):
        r = self.prep.add("Organisations", "Heather", "[local council A]", "x", normal="Quillfeather",
                          source="local model", only=LEO + "#11")
        self.assertTrue(r["ok"], r["out"])
        lim = anon_table.Table(self.p["table"], ["COORD", "VOL"]).limited()["heather"]
        self.assertEqual(len(lim), 1)
        self.assertEqual(lim[0]["only"], frozenset({(LEO.casefold(), 8), (LEO.casefold(), 11)}))


class ReviewingWhatTheModelPutIn(unittest.TestCase):
    """Step 2's list of rows the model put into the table: each shown in its sentence; Remove
    without a question; the last three removes can be undone (Adam, 2026-12-08)."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-draft-review-")
        cls.p, cls.cfg, cls.fake, cls.prep = setup(cls.tmp, True)
        cls.prep.add("Normal forms", "hugelkultur", "", "a term to keep right", normal="hugelkultur")
        # rows as an earlier version left them in a table, and as the tidying run will make them
        for sheet, term, sub, normal, only in (
                ("Organisations", "Walter Brook", "[community garden A]", "Wattlebrook", ""),
                ("Organisations", "Wattle Brooke", "[community garden A]", "Wattlebrook", ""),
                ("Organisations", "Heather", "[local council A]", "Quillfeather", LEO + "#8"),
                ("Normal forms", "hoogle culture", "", "hugelkultur", "")):
            assert cls.prep.add(sheet, term, sub, draft.FORM_MISHEARD, normal=normal, source="local model",
                                only=only)["ok"]
        cls.s = Server(cls.p["machine"])
        cls.P = "/api/p/%s/" % model.Project(cls.p["root"]).id

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        cls.fake.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def made(self):
        return {m["term"]: m for m in self.s.get(self.P + "prep/status")["made"]}

    def test_1_each_row_is_shown_in_the_sentence_it_stands_in(self):
        made = self.made()
        self.assertEqual(set(made), {"Walter Brook", "Wattle Brooke", "Heather", "hoogle culture"})
        c = made["Walter Brook"]["context"][0]
        self.assertEqual(c["before"] + c["hit"] + c["after"], "When I started at Walter Brook nobody explained the roster.")
        self.assertEqual((c["hit"], c["speaker"], c["file"]), ("Walter Brook", "Leopold Marchetti", LEO))
        h = made["Heather"]                                    # limited to one cue: the neighbour's cue is not shown
        self.assertEqual((h["places"], len(h["context"]), h["cues"]), (1, 1, 1))
        self.assertEqual(h["context"][0]["before"], "The letter from ")
        self.assertTrue(h["context"][0]["after"].startswith(" said the lease was safe"))
        self.assertNotIn("neighbour", json.dumps(h["context"]))

    def test_2_a_sentence_broken_across_cues_is_joined(self):
        cues = [{"text": "and so we went"}, {"text": "to see Grace about it. Then"}, {"text": "we left."}]
        self.assertEqual(draft.in_context(cues, 1, 7, 12), ("and so we went to see ", "Grace", " about it."))
        self.assertEqual(draft.in_context(cues, 2, 0, 2), ("Then ", "we", " left."))

    def test_3_remove_asks_nothing_and_the_last_three_can_be_undone(self):
        made = self.made()
        for term in ("Walter Brook", "Wattle Brooke", "Heather", "hoogle culture"):
            r = self.s.post(self.P + "prep/made", {"id": made[term]["id"], "action": "remove"})
            self.assertTrue(r["ok"], r.get("out"))
            self.assertNotIn("made", r)                        # one row: the page keeps its own list, for speed
        self.assertEqual(self.made(), {})
        self.assertEqual([u["term"] for u in r["undo"]], ["hoogle culture", "Heather", "Wattle Brooke"])
        r = self.s.post(self.P + "prep/made", {"id": made["Heather"]["id"], "action": "undo"})
        self.assertTrue(r["ok"], r.get("out"))
        self.assertEqual([u["term"] for u in r["undo"]], ["hoogle culture", "Wattle Brooke"])
        back = {m["term"]: m for m in r["made"]}["Heather"]
        self.assertEqual((back["substitution"], back["normal"], back["cues"], back["only"].casefold()),
                         ("[local council A]", made["Heather"]["normal"], 1, (LEO + "#8").casefold()))
        r = self.s.post(self.P + "prep/made", {"id": made["hoogle culture"]["id"], "action": "undo"})
        self.assertEqual({m["term"] for m in r["made"]}, {"Heather", "hoogle culture"})
        self.assertEqual(r["unreviewed"], 2)
        again = draft.run(self.prep, self.cfg, pause=0)        # what was put back is not "removed by you" any more
        self.assertEqual(again["counts"]["removed by you before (not made again)"], 2)
        self.assertEqual({r["term"] for r in draft.rows(self.p["locked"]) if "a mishearing of" in r["why"]}, set())
        with open(os.path.join(self.p["audit"], model.DECISIONS_NAME), encoding="utf-8-sig") as f:
            self.assertIn("put back (a row made by the local model)", f.read())


class WhenTheModelIsNotToBeTrusted(unittest.TestCase):
    longMessage = False

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-draft-bad-")
        self.p, self.cfg, self.fake, self.prep = setup(self.tmp, False)

    def tearDown(self):
        self.fake.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_server_without_a_key_is_given_nothing(self):
        self.fake.key = ""
        with self.assertRaises(lm.Refused):
            draft.run(self.prep, self.cfg, pause=0)
        self.assertEqual(self.fake.asked, [])

    def test_answers_that_are_not_json_add_nothing_and_are_counted(self):
        self.fake.mode = "junk"
        r = draft.run(self.prep, self.cfg, pause=0)
        self.assertTrue(r["ok"])
        self.assertGreater(r["counts"]["answers that could not be used"], 0)
        self.assertEqual(draft.rows(self.p["locked"]), [])

    def test_what_is_not_in_the_transcript_as_written_is_left_out(self):
        self.fake.finds.append(("Zebedee Quince", "person", "g-z", "Zebedee Quince", False))
        self.fake.mishearings.append(("Lower Marrowby", "Zebedee Quince", False, ""))
        orig = __import__("fake_model").find

        def lying(user, bad, more=(), kinds=None):
            d = orig(user, bad, more, kinds)
            d["items"].append({"text": "Zebedee Quince", "kind": "person", "group": "g-z",
                               "normal_form": "Zebedee Quince", "public": False})
            return d
        __import__("fake_model").find = lying
        try:
            r = draft.run(self.prep, self.cfg, pause=0)
        finally:
            __import__("fake_model").find = orig
        self.assertGreater(r["counts"]["not in the transcript as written (left out)"], 0)
        self.assertNotIn("Zebedee Quince", {x["term"] for x in draft.rows(self.p["locked"])})
        self.assertNotIn("Zebedee", json.dumps(draft.rows(self.p["locked"])))

    def test_it_can_be_stopped_and_keeps_what_it_read(self):
        n = [0]

        def stop():
            n[0] += 1
            return n[0] > 3
        r = draft.run(self.prep, self.cfg, stop=stop, pause=0)
        self.assertTrue(r["stopped"])
        asked = len(self.fake.asked)
        self.assertEqual(asked, 3)
        r = draft.run(self.prep, self.cfg, pause=0)
        self.assertTrue(r["ok"])
        self.assertEqual(r["counts"]["transcripts read before (not read again)"], 3)


class ARerunAfterTheListChanges(unittest.TestCase):
    """3.5.6: when the names in the table change, the second pass asks the model about the names new
    to the list only, and only about passages where something sounds like one of them; what was
    found for names still on the list is kept, and what was found for names gone from it dropped."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-draft-rerun-")
        cls.p, cls.cfg, cls.fake, cls.prep = setup(cls.tmp, True)
        cls.fake.mishearings.append(("Walter Brook", "Waterbrook Estate", False, ""))
        cls.d = draft.folder(cls.p["locked"])

    @classmethod
    def tearDownClass(cls):
        cls.fake.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def kept(self):
        out = {}
        for f in draft.raw_files(self.prep):
            d = draft._json(os.path.join(self.d, "read", f + ".mishear.json"), {})
            out[f] = sorted((it["cue"], it["text"], it["meant"]) for it in d.get("items", []))
        return out

    def asked_about(self, n):
        return [b["messages"][1]["content"] for b in self.fake.asked[n:] if b["messages"][0]["content"].startswith("JOB: mishear")]

    def test_1_first_read_in_full_then_nothing_asked(self):
        r = draft.mishear_pass(self.prep, self.cfg, pause=0)
        n = r["counts"]["transcripts"]
        self.assertEqual(r["counts"]["transcripts read in full"], n)
        at = len(self.fake.asked)
        r = draft.mishear_pass(self.prep, self.cfg, pause=0)
        self.assertEqual(len(self.fake.asked), at)
        self.assertEqual(r["counts"]["transcripts read before (not read again)"], n)

    def test_2_a_name_added_asks_about_it_alone_and_only_where_something_sounds_like_it(self):
        before = self.kept()
        self.assertTrue(self.prep.add("Organisations", "Waterbrook Estate", "[estate Z]", "added for the test",
                                      source="local model", reviewed=True)["ok"])
        at = len(self.fake.asked)
        r = draft.mishear_pass(self.prep, self.cfg, pause=0)
        c = r["counts"]
        asked = self.asked_about(at)
        self.assertTrue(asked)
        for user in asked:                           # the new name alone, never the whole list
            self.assertEqual([l for l in user.split("\n") if l.startswith("- ")], ["- Waterbrook Estate"])
        self.assertEqual(c["transcripts asked about names new to the list only"], c["transcripts"])
        self.assertNotIn("transcripts read in full", c)
        self.assertGreater(c["passages asked about for names new to the list"], 0)
        after = self.kept()
        for f in after:                              # what was found before is all kept
            self.assertTrue(set(before[f]) <= set(after[f]), f)
        added = {x for f in after for x in after[f]} - {x for f in before for x in before[f]}
        self.assertTrue(added)
        self.assertEqual({x[2] for x in added}, {"Waterbrook Estate"})
        self.__class__.delta = after

    def test_3_the_same_as_reading_everything_again(self):
        for f in os.listdir(os.path.join(self.d, "read")):
            if f.endswith(".mishear.json"):
                os.remove(os.path.join(self.d, "read", f))
        r = draft.mishear_pass(self.prep, self.cfg, pause=0)
        self.assertEqual(r["counts"]["transcripts read in full"], r["counts"]["transcripts"])
        self.assertEqual(self.kept(), self.delta)

    def test_4_a_name_gone_from_the_list_drops_what_was_found_for_it_and_asks_nothing(self):
        self.assertTrue(self.prep.remove_row("Organisations", "Waterbrook Estate")["ok"])
        for _ in range(5):                                       # and the mishearing the last pass made of it
            rows = [r for r in self.prep.table_object().model_rows() if r["normal"] == "Waterbrook Estate"]
            if not rows:
                break
            self.assertTrue(self.prep.remove_row(rows[0]["sheet"], rows[0]["term"])["ok"])
        self.assertNotIn("Waterbrook Estate", draft.known_names(self.prep._pipeline(), self.prep.table_object(), {}))
        self.fake.mishearings.pop()                              # so that it is not found again by test 5
        at = len(self.fake.asked)
        r = draft.mishear_pass(self.prep, self.cfg, pause=0)
        self.assertEqual(self.asked_about(at), [])
        self.assertGreater(r["counts"].get("mishearings dropped: of names no longer on the list", 0), 0, r["counts"])
        self.assertNotIn("Waterbrook Estate", json.dumps(self.kept()))

    def test_4b_a_name_like_nothing_in_any_passage_asks_nothing(self):
        self.assertTrue(self.prep.add("Organisations", "Zyzzyvax", "[thing Z]", "added for the test",
                                      source="local model", reviewed=True)["ok"])
        at = len(self.fake.asked)
        r = draft.mishear_pass(self.prep, self.cfg, pause=0)
        self.assertEqual(self.asked_about(at), [])
        self.assertGreater(r["counts"]["passages passed over: nothing in them like a name new to the list"], 0)
        self.assertNotIn("passages asked about for names new to the list", r["counts"])
        self.assertTrue(self.prep.remove_row("Organisations", "Zyzzyvax")["ok"])

    def test_5_kept_answers_from_before_3_5_6_are_used_when_the_list_is_the_same(self):
        draft.mishear_pass(self.prep, self.cfg, pause=0)        # the list as it stands now
        for f in os.listdir(os.path.join(self.d, "read")):
            if f.endswith(".mishear.json"):
                path = os.path.join(self.d, "read", f)
                d = draft._json(path, {})
                draft._save(path, {"sig": d["sig"], "items": d["items"]})     # as 3.5.5 kept them
        at = len(self.fake.asked)
        r = draft.mishear_pass(self.prep, self.cfg, pause=0)
        self.assertEqual(len(self.fake.asked), at)
        self.assertEqual(r["counts"]["transcripts read before (not read again)"], r["counts"]["transcripts"])
        self.assertTrue(all("names" in draft._json(os.path.join(self.d, "read", f), {})
                            for f in os.listdir(os.path.join(self.d, "read")) if f.endswith(".mishear.json")))


class TheScreenPassesOverNothingThatCouldBeKept(unittest.TestCase):
    """sounds_like is true wherever some run of whole words is alike enough to a name for work_out
    to keep it: checked against every run of words, by brute force, on random wordings."""

    def test_against_every_run_of_words(self):
        import random
        rnd = random.Random(7)
        nk = anon_table.norm_key
        names = ["Wattlebrook", "Quillfeather Shire Council", "QGA", "Lower Marrowby", "Jo", "The Saltbush Collective"]
        pool = ("walter brook wattle brooke quill feather shire counsel q g a lower marrow be low "
                "the a and of salt bush collect if jo joe so we went there garden").split()
        for _ in range(400):
            words = [rnd.choice(pool) for _ in range(rnd.randint(1, 14))]
            text = " ".join(w.capitalize() if rnd.random() < .3 else w for w in words)
            for name in names:
                right = nk(name)
                truth = any(draft.alike(nk(" ".join(words[i:j])), right) >= draft.ALIKE
                            for i in range(len(words)) for j in range(i + 1, len(words) + 1))
                if truth:
                    self.assertTrue(draft.sounds_like([name], nk)(text), (text, name))

    def test_it_does_pass_over_what_is_nothing_like_the_name(self):
        test = draft.sounds_like(["Quillfeather Shire Council"], anon_table.norm_key)
        self.assertFalse(test("so we went there and it was good"))
        self.assertTrue(test("the quill feather shire counsel said no"))


class TheRuleForOneWordingInTwoRows(unittest.TestCase):
    """anon_table.py and anonymise_vtt.py: a row limited to certain cues stands beside any other row
    for the same wording, comes first at its cues, and is nothing anywhere else."""

    def test_parse_and_format(self):
        self.assertIsNone(anon_table.parse_only(""))
        self.assertEqual(anon_table.parse_only("A.vtt#3; a.vtt#12"), frozenset({("a.vtt", 3), ("a.vtt", 12)}))
        self.assertEqual(anon_table.parse_only("nonsense"), frozenset())      # unreadable: applied nowhere
        self.assertEqual(anon_table.format_only([("a.vtt", 3), ("A.vtt", 3), ("a.vtt", 9)]), "a.vtt#3; a.vtt#9")

    def test_markers_never_give_one_twice(self):
        m = draft.Markers(anon_table, ["[council A]", "[third party 7]", "[place AB]"], first_third=3)
        self.assertEqual(m.make("organisation", "Some Shire Council"), "[council B]")
        self.assertEqual(m.make("person", "x"), "[third party 8]")
        self.assertEqual(m.make("place", "Nowhere"), "[place AC]")
        self.assertEqual(m.make("organisation", "Acme"), "[organisation A]")
        self.assertEqual(m.make("role", "the only one"), "")
        self.assertEqual(draft.letters(0) + draft.letters(25) + draft.letters(26), "AZAA")


if __name__ == "__main__":
    unittest.main()
