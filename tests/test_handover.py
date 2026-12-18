#!/usr/bin/env python3
"""Tests on handing work over to an AI (roadmap Phase 7): the report of what is
waiting, the Claude route (the sentences and the instructions), the second look
as a file, and the copy-and-paste route for tidying and coding.

    python -B -m unittest discover -s tests -v

Everything runs on the synthetic study. Nothing here reads a real study, and
no AI is called: the replies an AI would give are written by the tests.
"""
import csv
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app", "qualcite.py")
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
import make_synthetic_study as syn      # noqa: E402
import handover                         # noqa: E402
import model                            # noqa: E402
import paste                            # noqa: E402
import sources                          # noqa: E402
from study import Study                 # noqa: E402
from test_app import Server, leaks_in, no_made_ids   # noqa: E402

NAMES = ["COORD_Helena", "COORD_Sylvia", "VOL_Agnes", "VOL_Julian"]


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def n_of(report):
    return {k: v["n"] for k, v in report["waiting"].items()}


def identifiable_strings(p):
    """Everything that must never be shown or printed: the invented real names, the name
    of every file in the locked store, and where the locked store is."""
    out = [x for x in syn.LEAKS if x != "Qualcite-locked"] + ["Qualcite-locked", p["locked"], p["onedrive"]]
    for d, _dirs, files in os.walk(p["locked"]):
        out += [f for f in files if f not in ("qualcite-store.json",)]
    return out


def turns_as_rows(cues, first=None, last=None, change=None):
    """Stands in for an AI tidying a piece: one row for each run of cues by one speaker."""
    rows, prev = [], None
    for c in cues:
        if (first and c["n"] < first) or (last and c["n"] > last):
            continue
        if c["speaker"] != prev:
            rows.append({"cue": c["n"], "content": c["text"]})
        else:
            rows[-1]["content"] += " " + c["text"]
        prev = c["speaker"]
    for r in rows:
        r["content"] = re.sub(r"\b(\w+) \1\b", r"\1", r["content"])
        if change:
            r["content"] = change(r["content"])
    return rows


class HandOver(unittest.TestCase):
    """One study taken from raw Zoom files to coded interviews, with the report read at each stage."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-handover-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "raw", quiet=True)
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id
        cls.P = "/api/p/%s/" % cls.pid
        cls.bad = identifiable_strings(cls.p)

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # -- helpers ---------------------------------------------------------
    def report(self):
        r = self.s.get(self.P + "handover")
        text = no_made_ids(json.dumps(r))         # a source's id is twelve random hex digits and can hold "0491" (2.9.38)
        for leak in self.bad:
            self.assertNotIn(leak, text.replace("\\\\", "\\"))
        return r

    def study(self):
        return Study(self.p["root"])

    def sid(self, name):
        return next(x["id"] for x in self.s.get(self.P + "summary")["sources"] if x["name"] == name)

    def cues(self, name):
        with open(os.path.join(self.p["root"], "work", "tidy", name + "_anon", "cues.json"), encoding="utf-8") as f:
            return json.load(f)["cues"]

    def anonymise(self):
        s = self.s
        self.assertTrue(s.post(self.P + "prep/scan")["ok"])
        syn.fill_review(self.p["review"])
        self.assertTrue(s.post(self.P + "prep/build")["ok"])
        for sheet, term, sub in syn.REPLACE:
            s.post(self.P + "prep/add", {"sheet": sheet, "term": term, "substitution": sub})
        for term in syn.KEEP:
            s.post(self.P + "prep/add", {"sheet": "Retained verbatim", "term": term, "substitution": term})
        self.assertTrue(s.post(self.P + "prep/apply")["ok"])

    # -- the report, stage by stage --------------------------------------------
    def test_01_before_anything_is_anonymised(self):
        r = self.report()
        self.assertEqual((r["interviews"], r["for_ai"]), (0, 0))
        self.assertEqual(r["raw_without"], 4)                 # a number, and the only thing from the locked store
        self.assertTrue(all(v == 0 for v in n_of(r).values()))

    def test_02_anonymised_and_nothing_else(self):
        self.anonymise()
        r = self.report()
        self.assertEqual(r["raw_without"], 0)
        self.assertEqual(n_of(r), {"not_reviewed": 4, "not_ready": 4, "to_tidy": 0, "tidy_part": 0, "tidy_again": 0,
                                   "not_built": 4, "changed": 0, "not_coded": 0, "no_group": 0})
        self.assertEqual(r["waiting"]["not_reviewed"]["names"], NAMES)        # anonymised names, and only those
        self.assertEqual((r["interviews"], r["for_ai"], r["review"]["n"], r["tidy"]["n"], r["code"]["n"]), (4, 4, 4, 4, 0))
        self.assertFalse(r["review"]["ready"] or r["tidy"]["ready"] or r["code"]["ready"])
        # the Prepare page knows that neither instruction file is there, so it offers neither sentence
        self.assertEqual(self.s.get(self.P + "prep/status")["ready"], {"review": False, "tidy": False})

    def test_03_a_raw_transcript_with_no_anonymised_one_is_counted_not_named(self):
        stray = os.path.join(self.p["raw"], "GMT20260401-020000_Recording.transcript.vtt")
        with open(stray, "w", encoding="utf-8") as f:
            f.write("WEBVTT\n\n1\n00:00:01.000 --> 00:00:03.000\nOrla Fenwick: Hello there.\n")
        try:
            r = self.report()
            self.assertEqual(r["raw_without"], 1)
            self.assertNotIn("GMT20260401", json.dumps(r))
            self.assertNotIn("Fenwick", json.dumps(r))
        finally:
            os.remove(stray)
        self.assertEqual(self.report()["raw_without"], 0)

    def test_04_the_sentences_name_the_project_folder_and_nothing_identifiable(self):
        r = self.report()
        for job, start in (("review", "Review the anonymised transcripts"), ("tidy", "Tidy the transcripts"),
                           ("code", "Code the AI export")):
            say = r["say"][job]
            self.assertTrue(say.startswith(start), say)                       # the words the skills answer to
            self.assertIn(self.p["root"], say)
            self.assertNotIn("Qualcite-locked", say)
            self.assertNotIn(self.p["onedrive"], say)
            self.assertNotIn(self.p["locked"], say)
            m = re.search(r"Follow the file (\S+) in that folder", say)
            self.assertTrue(m, say)
            for text in (r["writes"][job], r["then"][job]):
                self.assertNotIn("locked", text.lower())
        self.assertEqual(self.s.get(self.P + "summary")["say"], r["say"])     # the same sentences on every page

    def test_04b_step_4_of_prepare_makes_the_second_look_ready_itself(self):
        """Found on Governance (0.15.3): step 4 gave the sentence, and the file it names was written
        only by a button on the Hand-over page. Step 4 now writes it, with no visit to that page."""
        brief = os.path.join(self.p["root"], "work", "review", "HOW-TO-REVIEW.md")
        self.assertFalse(os.path.exists(brief))
        r = self.s.post(self.P + "prep/review-ready")
        self.assertTrue(r["ok"])
        self.assertEqual(r["counts"], {"transcripts to read": 4, "guidance files": 4})
        text = read(brief)
        for name in NAMES:
            self.assertIn("- " + name, text)
        for leak in self.bad:
            self.assertNotIn(leak, text)
        self.assertEqual(len(os.listdir(os.path.join(self.p["root"], "work", "review", "guidance"))), 4)
        self.assertEqual(self.s.get(self.P + "prep/status")["ready"], {"review": True, "tidy": False})
        self.assertTrue(self.report()["review"]["ready"])               # and the Hand-over page agrees
        shutil.rmtree(os.path.join(self.p["root"], "work", "review", "guidance"))
        os.remove(brief)                                                # the next check starts from nothing, as before

    def test_04c_a_sentence_is_offered_only_when_its_file_is_there_and_each_job_in_one_place(self):
        with open(os.path.join(ROOT, "app", "ui", "app.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn("function sentence(jobId, ready, notYet)", js)
        self.assertIn("if (!ready) return", js)
        # since 2.9.16 (version 3, step 6) the only job of an outside AI is coding: the outside second
        # look and tidying by an outside AI are no longer on the page
        self.assertEqual(js.count('data-act="review-ready"'), 0)
        self.assertEqual(js.count('data-act="tidy-prepare"'), 0)
        self.assertEqual(js.count('data-act="ai-export"'), 1)           # the job is made ready in one place only
        self.assertNotIn("esc(st.say.review)", js)                      # the sentences are drawn in one place only
        self.assertNotIn("esc(st.say.tidy)", js)
        self.assertNotIn("First make it ready for Claude on the", js)   # no step of Prepare sends you to another page first

    def test_05_made_ready_for_the_second_look(self):
        r = self.s.post(self.P + "handover/ready", {"what": "review"})
        self.assertEqual(r["counts"], {"transcripts to read": 4, "guidance files": 4})
        self.assertTrue(r["report"]["review"]["ready"])
        brief = os.path.join(self.p["root"], "work", "review", "HOW-TO-REVIEW.md")
        text = read(brief)
        for name in NAMES:
            self.assertIn("- " + name, text)
        self.assertIn("work/review/suggestions.json", text)
        self.assertIn("Never ask for another folder", text)
        self.assertEqual(len(os.listdir(os.path.join(self.p["root"], "work", "review", "guidance"))), 4)
        for leak in self.bad:
            self.assertNotIn(leak, text)

    def test_06_the_second_look_comes_back_as_a_file(self):
        path = os.path.join(self.p["root"], "work", "review", "suggestions.json")
        claude = {"reviewed": ["COORD_Helena", "COORD_Sylvia", "VOL_Julian"], "suggestions": [
            {"term": "post office", "sheet": "Roles and descriptions", "substitution": "[former workplace]",
             "where": "VOL_Julian 00:00:21 Julian", "certain": False, "why": "a former employer in a small suburb"},
            {"term": "seventy-three", "sheet": "roles and descriptions", "substitution": "[age]", "where": "VOL_Agnes"},
            {"term": "[suburb A] hall", "sheet": "Places", "substitution": "[hall A]", "where": "COORD_Sylvia"},
            {"term": "", "sheet": "Places"}, "not a row"]}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(claude, f)
        st = self.s.get(self.P + "prep/status")
        rows = {r["term"]: r for r in st["suggestions"]["rows"]}
        self.assertEqual(sorted(rows), ["[suburb A] hall", "post office", "seventy-three"])   # what is not a row is left out
        self.assertEqual(rows["seventy-three"]["sheet"], "Roles and descriptions")
        self.assertTrue(rows["[suburb A] hall"]["marker"])
        self.assertEqual(rows["post office"]["found_in"], 1)
        self.assertFalse(rows["post office"]["certain"])
        r = self.report()
        self.assertEqual(r["waiting"]["not_reviewed"]["names"], ["VOL_Agnes"])        # the one Claude did not list
        self.assertEqual(r["review"]["suggestions"], 3)
        # a phrase holding a replacement is not the raw wording, and cannot go into the table
        e = self.s.post(self.P + "prep/suggest", {"id": rows["[suburb A] hall"]["id"], "action": "accept"}, ok=400)
        self.assertIn("square brackets", e["error"])
        # reject one: it leaves the file, and is not offered again when Claude writes it again
        self.s.post(self.P + "prep/suggest", {"id": rows["seventy-three"]["id"], "action": "reject"})
        self.assertNotIn("seventy-three", read(path))
        # accept one, with the replacement changed first. It is ordinary words with no capital letter, so
        # Qualcite first says how often the raw transcripts have it (0.16.0), and adds nothing until answered
        r = self.s.post(self.P + "prep/suggest", {"id": rows["post office"]["id"], "action": "accept",
                                                  "substitution": "[former employer]"})
        self.assertEqual((r["ok"], r["need"]), (False, "checked"))
        self.assertIn("once, in 1 of the 4 raw transcripts", r["text"])
        self.assertIn("post office", read(path))
        r = self.s.post(self.P + "prep/suggest", {"id": rows["post office"]["id"], "action": "accept",
                                                  "substitution": "[former employer]", "checked": True})
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["counts"], {"rows added": 1})
        left = json.loads(read(path))
        self.assertEqual([x["term"] for x in left["suggestions"] if isinstance(x, dict) and x.get("term")], ["[suburb A] hall"])
        self.assertEqual(left["reviewed"], claude["reviewed"])
        with open(path, "w", encoding="utf-8") as f:
            json.dump(claude, f)                                               # Claude writes the same rows again
        sg = self.s.get(self.P + "prep/status")["suggestions"]
        self.assertEqual(sg["rejected_before"], 1)
        self.assertNotIn("seventy-three", [x["term"] for x in sg["rows"]])
        self.assertEqual(sg["accepted"], 1)
        self.s.post(self.P + "prep/suggest", {"id": rows["[suburb A] hall"]["id"], "action": "reject"})
        self.s.post(self.P + "prep/suggest", {"id": rows["post office"]["id"], "action": "reject"})
        # the record in the project folder holds fingerprints and numbers, never a phrase
        rec = read(os.path.join(self.p["root"], "records", "review.json"))
        for term in ("post office", "seventy-three", "hall"):
            self.assertNotIn(term, rec)
        # each decision, with its phrase, is recorded in the locked store and nowhere in the project folder
        with open(os.path.join(self.p["audit"], model.DECISIONS_NAME), encoding="utf-8-sig", newline="") as f:
            kept = list(csv.DictReader(f))
        self.assertEqual([(k["decision"], k["phrase"], k["replace with"]) for k in kept],
                         [("rejected", "seventy-three", "[age]"), ("accepted", "post office", "[former employer]"),
                          ("rejected", "[suburb A] hall", "[hall A]"), ("rejected", "post office", "[former workplace]")])
        self.assertEqual((kept[0]["sheet"], kept[1]["judgement call"], kept[0]["decided by"]),
                         ("Roles and descriptions", "yes", "Researcher"))
        self.assertTrue(all(k["when"] for k in kept))
        self.assertEqual(self.s.get(self.P + "prep/status")["decisions"], 4)
        for d, _dirs, files in os.walk(self.p["root"]):
            self.assertNotIn(model.DECISIONS_NAME, files)

    def test_06b_no_decision_without_its_record(self):
        path = os.path.join(self.p["root"], "work", "review", "suggestions.json")
        before = read(path)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"reviewed": [], "suggestions": [
                {"term": "=cmd|' /C calc'!A0", "sheet": "Places", "substitution": "[x]"},
                {"term": "Tuesdays", "sheet": "Dates", "substitution": "[weekday]"}]}, f)
        rows = {r["term"]: r for r in self.s.get(self.P + "prep/status")["suggestions"]["rows"]}
        record = os.path.join(self.p["audit"], model.DECISIONS_NAME)
        held = record + ".held"
        os.rename(record, held)
        os.mkdir(record)                                   # stands in for the record being open in Excel
        try:
            for action in ("reject", "accept"):
                e = self.s.post(self.P + "prep/suggest", {"id": rows["Tuesdays"]["id"], "action": action}, ok=400)
                self.assertIn("could not be written", e["error"])
                self.assertNotIn(self.p["locked"], e["error"])
            self.assertIn("Tuesdays", read(path))                              # nothing was decided
            self.assertNotIn("Tuesdays", subprocess.run(
                [sys.executable, "-B", "-c", "import openpyxl,sys;wb=openpyxl.load_workbook(sys.argv[1]);"
                 "print([c.value for ws in wb for r in ws.iter_rows() for c in r if c.value])", self.p["table"]],
                capture_output=True, text=True).stdout)
        finally:
            os.rmdir(record)
            os.rename(held, record)
        # a phrase that a spreadsheet would read as a formula is written so that it is not
        self.s.post(self.P + "prep/suggest", {"id": next(r["id"] for t, r in rows.items() if t.startswith("=")),
                                              "action": "reject"})
        self.s.post(self.P + "prep/suggest", {"id": rows["Tuesdays"]["id"], "action": "reject"})
        with open(record, encoding="utf-8-sig", newline="") as f:
            kept = list(csv.DictReader(f))
        self.assertEqual(len(kept), 6)
        self.assertTrue(kept[4]["phrase"].startswith("'="))
        with open(path, "w", encoding="utf-8") as f:
            f.write(before)
        self.s.get(self.P + "prep/status")                 # taken in now, as it was before this check

    def test_06c_accept_all_takes_every_row_left_on_the_list(self):
        """Asked for by Adam on Governance (0.15.4): reject the rows that are wrong one by one,
        then accept the rest together. Each goes in exactly as Accept adds it, and is recorded."""
        path = os.path.join(self.p["root"], "work", "review", "suggestions.json")
        record = os.path.join(self.p["audit"], model.DECISIONS_NAME)
        before = read(path)

        def decided():
            with open(record, encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))
        n0 = len(decided())
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"reviewed": [], "suggestions": [
                {"term": "Zebulon Works", "sheet": "Organisations", "substitution": "[organisation Z]", "certain": True},
                {"term": syn.REPLACE[0][1], "sheet": syn.REPLACE[0][0], "substitution": "[something else]"},
                {"term": "Marrowby Lane", "sheet": "Places", "substitution": "[street M]", "where": "VOL_Agnes"},
                {"term": "Fennimore", "sheet": "Places", "substitution": "[town F]"},
                {"term": "[suburb A] oval", "sheet": "Places", "substitution": "[oval A]"},
                {"term": "Brindlewick", "sheet": "", "substitution": "[x]"},
                {"term": "Osterbury", "sheet": "Places", "substitution": ""},
                {"term": "Kettlesing", "sheet": "Places", "substitution": "[town K]"}]}, f)
        rows = {r["term"]: r for r in self.s.get(self.P + "prep/status")["suggestions"]["rows"]}
        self.assertEqual(len(rows), 8)
        # nothing is accepted unless the page says which rows it was showing
        e = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": []}, ok=400)
        self.assertIn("nothing on the list", e["error"])
        self.assertEqual(len(decided()), n0)
        # the researcher rejects one, then accepts the rest; Kettlesing was written after the page was loaded
        self.s.post(self.P + "prep/suggest", {"id": rows["Fennimore"]["id"], "action": "reject"})
        shown = [{"id": r["id"], "sheet": r["sheet"], "substitution": r["substitution"]}
                 for t, r in rows.items() if t not in ("Fennimore", "Kettlesing")]
        next(x for x in shown if x["id"] == rows["Marrowby Lane"]["id"])["substitution"] = "[street A]"   # changed in its box
        r = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": shown})
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["counts"], {"added to the table": 2, "already in the table": 0, "left on the list": 5})
        self.assertEqual(sorted(x["term"] for x in r["suggestions"]["rows"]),
                         sorted(["Brindlewick", "Kettlesing", "Osterbury", "[suburb A] oval", syn.REPLACE[0][1]]))
        for words in ("square brackets", "no sheet chosen", "nothing to be replaced with", "after this page was loaded",
                      "already in your table with a different replacement"):   # seen beforehand, and not tried (0.18.0)
            self.assertIn(words, r["out"])
        kept = decided()[n0:]
        self.assertEqual([(k["decision"], k["phrase"], k["sheet"], k["replace with"]) for k in kept],
                         [("rejected", "Fennimore", "Places", "[town F]"),
                          ("accepted with the rest", "Zebulon Works", "Organisations", "[organisation Z]"),
                          ("accepted with the rest", "Marrowby Lane", "Places", "[street A]")])
        self.assertTrue(all(k["decided by"] == "Researcher" and k["when"] for k in kept))
        self.assertEqual([(k["where it was seen"], k["why it was suggested"]) for k in kept[1:]],
                         [("", ""), ("VOL_Agnes", "")])              # an empty cell is left empty
        left = [x["term"] for x in json.loads(read(path))["suggestions"]]
        self.assertNotIn("Zebulon Works", left)                     # a decided row leaves the file, as with Accept
        self.assertNotIn("Marrowby Lane", left)
        # a row the table already holds is counted as such, and still recorded
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"reviewed": [], "suggestions": [
                {"term": "Zebulon Works", "sheet": "Organisations", "substitution": "[organisation Z]"}]}, f)
        row = self.s.get(self.P + "prep/status")["suggestions"]["rows"][0]
        r = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": [{"id": row["id"]}]})
        self.assertEqual(r["counts"], {"added to the table": 0, "already in the table": 1, "left on the list": 0})
        self.assertEqual(decided()[-1]["decision"], "accepted with the rest (already in the table)")
        # with the record open in Excel nothing is accepted
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"reviewed": [], "suggestions": [{"term": "Pellwater", "sheet": "Places", "substitution": "[x]"}]}, f)
        row = self.s.get(self.P + "prep/status")["suggestions"]["rows"][0]
        held = record + ".held"
        os.rename(record, held)
        os.mkdir(record)                                             # stands in for a file that cannot be written
        try:
            e = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": [{"id": row["id"]}]}, ok=400)
            self.assertIn("could not be written", e["error"])
        finally:
            os.rmdir(record)
            os.rename(held, record)
        self.assertEqual(len(self.s.get(self.P + "prep/status")["suggestions"]["rows"]), 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(before)
        self.s.get(self.P + "prep/status")                 # taken in now, as it was before this check

    def test_07_anonymising_again_puts_a_transcript_back_for_its_second_look(self):
        self.assertTrue(self.s.post(self.P + "prep/apply")["ok"])
        vtt = read(os.path.join(self.p["anonymised"], "VOL_Julian_anon.vtt"))
        self.assertIn("[former employer]", vtt)
        self.assertNotIn("post office", vtt)
        r = self.report()
        self.assertEqual(r["waiting"]["not_reviewed"]["names"], ["VOL_Agnes", "VOL_Julian"])
        # the instructions already in the folder were written again by step 3: they list those two and no others
        brief = read(os.path.join(self.p["root"], "work", "review", "HOW-TO-REVIEW.md"))
        to_read = brief.split("## Transcripts to read")[1].split("All the anonymised transcripts")[0]
        self.assertIn("- VOL_Agnes", to_read)
        self.assertIn("- VOL_Julian", to_read)
        self.assertNotIn("- COORD_Helena", to_read)
        self.assertNotIn("- COORD_Sylvia", to_read)
        # Qualcite's own rewriting of the file (a rejection) is not a second look by anyone
        path = os.path.join(self.p["root"], "work", "review", "suggestions.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"reviewed": [], "suggestions": [{"term": "bless him", "sheet": "Places", "substitution": "[x]"}]}, f)
        row = self.s.get(self.P + "prep/status")["suggestions"]["rows"][0]
        self.s.post(self.P + "prep/suggest", {"id": row["id"], "action": "reject"})
        self.assertEqual(self.report()["waiting"]["not_reviewed"]["names"], ["VOL_Agnes", "VOL_Julian"])
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"reviewed": ["VOL_Julian_anon.vtt", "VOL_Agnes"], "suggestions": []}, f)
        self.assertEqual(self.report()["waiting"]["not_reviewed"]["n"], 0)

    def test_08_made_ready_for_tidying(self):
        r = self.s.post(self.P + "handover/ready", {"what": "tidy"})
        self.assertEqual(r["counts"], {"transcripts made ready": 4})
        w = n_of(r["report"])
        self.assertEqual((w["not_ready"], w["to_tidy"], w["tidy_part"]), (0, 4, 0))
        self.assertTrue(r["report"]["tidy"]["ready"])
        self.assertTrue(self.s.get(self.P + "prep/status")["ready"]["tidy"])
        text = read(os.path.join(self.p["root"], "work", "tidy", "HOW-TO-TIDY.md"))
        self.assertIn("rows-NN.json", text)
        for name in NAMES:
            self.assertIn("- " + name, text)
        for leak in self.bad:
            self.assertNotIn(leak, text)
        # the instructions sit beside the pieces and do not disturb the check
        self.assertEqual(self.s.post(self.P + "prep/tidy-check")["counts"]["not tidied yet"], 4)

    def test_09_tidying_by_copy_and_paste(self):
        sid = self.sid("VOL_Agnes")
        piece = self.s.get(self.P + "paste/tidy?source=" + sid)
        self.assertEqual((piece["k"], piece["of"], piece["first"], piece["saved"], piece["ai"]), (1, 1, 1, False, "Spark"))
        self.assertIn("[1] 00:00:", piece["text"])
        self.assertIn("Reply with a JSON list of rows", piece["text"])
        for leak in self.bad:                                   # what is pasted into the AI is anonymised text only
            self.assertNotIn(leak, piece["text"])
        cues = self.cues("VOL_Agnes")
        good = turns_as_rows(cues, change=lambda t: t.replace("You feel like it's yours.", "You feel as though it's yours."))
        P = self.P + "paste/tidy"
        # nothing to read
        r = self.s.post(P, {"source": sid, "k": 1, "reply": "I'm sorry, I can't help with that."})
        self.assertFalse(r["saved"])
        self.assertIn("No complete list of rows", r["errors"][0])
        # an error: a replacement in square brackets dropped. Not saved, and a request for correction is offered
        broken = json.loads(json.dumps(good))
        at = next(i for i, x in enumerate(broken) if "[" in x["content"])
        broken[at]["content"] = re.sub(r"\[[^\]]+\]", "someone", broken[at]["content"])
        r = self.s.post(P, {"source": sid, "k": 1, "reply": json.dumps(broken)})
        self.assertFalse(r["saved"])
        self.assertTrue(any("dropped anonymisation marker" in e for e in r["errors"]), r)
        self.assertIn("Return the complete corrected JSON", r["fix"])
        r = self.s.post(P, {"source": sid, "k": 1, "reply": json.dumps(broken), "accept": True})
        self.assertFalse(r["saved"])                            # an error cannot be accepted
        # a warning: a name the transcript does not hold. Not saved until accepted
        named = json.loads(json.dumps(good))
        named[-1]["content"] += " Thanks, Marguerite."
        r = self.s.post(P, {"source": sid, "k": 1, "reply": json.dumps(named)})
        self.assertFalse(r["saved"])
        self.assertEqual(r["errors"], [])
        self.assertTrue(any("new capitalised word" in w for w in r["warnings"]), r)
        self.assertFalse(os.path.exists(os.path.join(self.p["root"], "work", "tidy", "VOL_Agnes_anon", "rows-01.json")))
        # a good reply, with the AI's own words around the answer
        reply = "Here are the rows.\n```json\n%s\n```\nNOTES: nothing looked like a name.\n" % json.dumps(good, indent=1)
        r = self.s.post(P, {"source": sid, "k": 1, "reply": reply})
        self.assertTrue(r["saved"], r)
        self.assertEqual((r["left"], r["notes"]), (0, "nothing looked like a name."))
        # what came back passes the check Claude's work passes, and is used the same way
        chk = self.s.post(self.P + "prep/tidy-check")
        self.assertEqual((chk["counts"]["errors"], chk["counts"]["not tidied yet"]), (0, 3))
        w = n_of(self.report())
        self.assertEqual((w["to_tidy"], w["tidy_part"]), (3, 0))
        fin = self.s.post(self.P + "prep/finish", {"mode": "auto"})
        self.assertEqual(fin["counts"]["new"], 4)
        st = {f["name"]: f["wording"] for f in self.s.get(self.P + "prep/status")["files"]}
        self.assertEqual((st["VOL_Agnes"], st["VOL_Julian"]), ("tidied", "zoom"))
        v = self.s.get(self.P + "source/" + sid)
        self.assertIn("You feel as though it's yours.", " ".join(b["text"] for b in v["blocks"]))

    def test_10_pieces_are_done_in_order_and_part_done_is_reported(self):
        st = self.study()
        sources.run_turns(st, "prepare", ["--chunk-words", "40"])          # shorter pieces, so a transcript has several
        sid = self.sid("VOL_Julian")
        piece = self.s.get(self.P + "paste/tidy?source=" + sid)
        self.assertGreater(piece["of"], 1)
        cues = self.cues("VOL_Julian")
        two = self.s.get(self.P + "paste/tidy?source=%s&k=2" % sid)
        r = self.s.post(self.P + "paste/tidy", {"source": sid, "k": 2,
                                                "reply": json.dumps(turns_as_rows(cues, two["first"], two["last"]))}, ok=400)
        self.assertIn("done in order", r["error"])
        r = self.s.post(self.P + "paste/tidy", {"source": sid, "k": 1,
                                                "reply": json.dumps(turns_as_rows(cues, piece["first"], piece["last"]))})
        self.assertTrue(r["saved"], r)
        self.assertEqual(r["left"], piece["of"] - 1)
        rep = self.report()
        self.assertIn("VOL_Julian", rep["waiting"]["tidy_part"]["names"])
        row = next(x for x in rep["paste"]["tidy"] if x["name"] == "VOL_Julian")
        self.assertEqual((row["stage"], row["saved"]), ("pieces", [1]))
        self.assertEqual(self.s.get(self.P + "paste/tidy?source=" + sid)["k"], 2)        # carries on from the next piece
        self.assertEqual(self.s.post(self.P + "paste/tidy/clear", {"source": sid, "k": 1})["cleared"], 1)
        self.assertIn("VOL_Julian", self.report()["waiting"]["to_tidy"]["names"])

    def test_11_built_in_and_waiting_to_be_coded(self):
        r = self.report()
        w = n_of(r)
        self.assertEqual((w["not_built"], w["not_coded"]), (0, 4))
        self.assertEqual(r["code"], {"n": 4, "export": "none", "ready": False, "returned": False})
        made = self.s.post(self.P + "handover/ready", {"what": "code"})
        self.assertEqual(made["counts"]["sources"], 4)
        self.assertEqual(made["report"]["code"]["export"], "current")
        out = os.path.join(self.p["root"], "ai_export")
        text = read(os.path.join(out, "HOW-TO-CODE.md"))
        self.assertIn("ai_export/codings.json", text)
        for name in NAMES:
            self.assertIn("- " + name, text)
        self.assertEqual(leaks_in(out, [x for x in syn.LEAKS if x != "Qualcite-locked"]), [])
        code = self.s.post(self.P + "code", {"name": "Council", "description": "dealings with the council"})["id"]
        self.assertEqual(self.report()["code"]["export"], "behind")            # the codebook has changed since
        self.s.post(self.P + "code/delete", {"id": code})
        self.assertEqual(self.s.post(self.P + "ai/export")["sources"], 4)      # the AI coding page writes the same thing
        self.assertEqual(self.report()["code"]["export"], "current")

    def test_12_coding_by_copy_and_paste(self):
        sid = self.sid("COORD_Helena")
        self.s.post(self.P + "code", {"name": "Council", "description": "dealings with the council"})
        sec = self.s.get(self.P + "paste/code?source=" + sid)
        self.assertEqual((sec["k"], sec["of"], sec["saved"]), (1, 1, False))
        self.assertIn("EXISTING CODEBOOK (1 codes)", sec["text"])
        self.assertIn("- Council: dealings with the council", sec["text"])
        self.assertIn("INTERVIEW COORD_Helena, section 1 of 1", sec["text"])
        for leak in self.bad:
            self.assertNotIn(leak, sec["text"])
        v = self.s.get(self.P + "source/" + sid)
        turn = next(b for b in v["blocks"] if "Well, nobody" in b["text"])
        researcher = next(b for b in v["blocks"] if b["researcher"])
        good = {"t": turn["ts"], "from": "Well, nobody", "to": "what they want", "codes": ["Council > Uncertainty"],
                "note": "not knowing the criteria"}
        elsewhere = {"t": turn["ts"], "quote": "these words are not in that turn", "codes": ["Council"]}
        theirs = {"t": researcher["ts"], "whole": True, "codes": ["Council"]}
        misspelt = {"t": turn["ts"], "whole": True, "codes": ["Counsil"]}
        reply = "Sure.\n" + json.dumps({"codebook": [{"code": "Council > Uncertainty", "description": "not knowing"},
                                                     {"code": "Never used", "description": "x"}],
                                        "codings": [good, elsewhere, theirs, misspelt]}) + "\nNOTES\nUnsure of the second."
        P = self.P + "paste/code"
        r = self.s.post(P, {"source": sid, "k": 1, "reply": reply})
        self.assertFalse(r["saved"])
        self.assertEqual((r["placed"], len(r["refused"])), (1, 3))
        why = " | ".join(x["why"] for x in r["refused"])
        self.assertIn("text not found in the turn", why)
        self.assertIn("researcher's", why)
        self.assertIn("not in the codebook: Counsil", why)
        self.assertIn("copied character for character", r["fix"])
        # the same codings, given to the import the Claude route uses, are refused for the same reasons
        spec = {"codebook": [], "codings": [dict(c, source="COORD_Helena") for c in (elsewhere, theirs, misspelt)]}
        direct = self.s.post(self.P + "ai/import", {"json": spec, "user": "check"})
        self.assertEqual((direct["added"], len(direct["failures"])), (0, 3))
        both = " | ".join(direct["failures"])
        for reason in ("text not found in the turn", "researcher's", "is not in the codebook"):
            self.assertIn(reason, both)
        # keep what could be placed
        r = self.s.post(P, {"source": sid, "k": 1, "reply": reply, "drop": True})
        self.assertTrue(r["saved"], r)
        self.assertEqual([c["code"] for c in r["new"]], ["Council > Uncertainty"])     # a code no kept coding uses is not proposed
        kept = self.s.get(self.P + "paste/code/kept?source=" + sid)
        self.assertEqual((kept["codings"], [c["code"] for c in kept["new"]]), (1, ["Council > Uncertainty"]))
        row = next(x for x in self.report()["paste"]["code"] if x["name"] == "COORD_Helena")
        self.assertEqual((row["stage"], row["saved"], row["codings"]), ("ready", [1], 0))
        done = self.s.post(self.P + "paste/code/import", {"source": sid})
        self.assertEqual((done["added"], done["failures"], done["user"]), (1, [], "Spark (auto)"))
        s = self.s.get(self.P + "summary")
        self.assertIn("Spark (auto)", s["users"])
        self.assertIn("Uncertainty", [c["name"] for c in s["codes"]])
        self.assertEqual(self.s.post(self.P + "paste/code/import", {"source": sid})["added"], 0)     # twice adds nothing
        rep = self.report()
        self.assertEqual(n_of(rep)["not_coded"], 3)
        self.assertNotIn("COORD_Helena", rep["waiting"]["not_coded"]["names"])
        # the coding is where the words are
        v = self.s.get(self.P + "source/" + sid)
        c = v["codings"][0]
        b = next(b for b in v["blocks"] if b["o"] <= c["start"] < b["o"] + len(b["text"]))
        said = b["text"][c["start"] - b["o"]:c["end"] - b["o"]]
        self.assertTrue(said.startswith("Well, nobody") and said.endswith("what they want"), said)

    def test_13_a_proposed_code_can_be_left_out_and_the_ai_can_be_renamed(self):
        self.s.post(self.P + "settings", {"paste_ai": "  Another   AI "})
        sid = self.sid("COORD_Sylvia")
        sec = self.s.get(self.P + "paste/code?source=" + sid)
        self.assertEqual(sec["ai"], "Another AI")
        v = self.s.get(self.P + "source/" + sid)
        turns = [b for b in v["blocks"] if not b["researcher"]]
        reply = json.dumps({"codebook": [{"code": "Tools", "description": "a"}, {"code": "Unwanted", "description": "b"}],
                            "codings": [{"t": turns[0]["ts"], "whole": True, "codes": ["Tools", "Unwanted"]},
                                        {"t": turns[1]["ts"], "whole": True, "codes": ["Unwanted"]}]})
        self.assertTrue(self.s.post(self.P + "paste/code", {"source": sid, "k": 1, "reply": reply})["saved"])
        done = self.s.post(self.P + "paste/code/import", {"source": sid, "drop_codes": ["Unwanted"]})
        self.assertEqual((done["added"], done["user"], done["dropped_codes"]), (1, "Another AI (auto)", 1))
        self.assertNotIn("Unwanted", [c["name"] for c in self.s.get(self.P + "summary")["codes"]])
        self.s.post(self.P + "settings", {"paste_ai": ""})
        self.assertEqual(self.s.get(self.P + "summary")["paste_ai"], "Spark")

    def test_14_anonymised_again_after_tidying(self):
        self.s.post(self.P + "prep/add", {"sheet": "Roles and descriptions", "term": "seventy-three", "substitution": "[age]"})
        self.assertTrue(self.s.post(self.P + "prep/apply")["ok"])
        r = self.report()
        self.assertIn("VOL_Agnes", r["waiting"]["tidy_again"]["names"])
        self.assertIn("VOL_Agnes", r["waiting"]["changed"]["names"])
        self.assertIn("VOL_Agnes", r["waiting"]["not_reviewed"]["names"])
        self.assertFalse(r["tidy"]["ready"])
        e = self.s.get(self.P + "paste/tidy?source=" + self.sid("VOL_Agnes"), ok=400)
        self.assertIn("anonymised again", e["error"])          # wording tidied before is not taken by this route either
        self.s.post(self.P + "prep/finish", {"mode": "auto"})
        # the sections cut for coding follow the text: codings kept for an earlier wording are set aside
        sid = self.sid("VOL_Agnes")
        self.assertEqual(self.s.get(self.P + "paste/code?source=" + sid)["saved"], False)

    def test_15_skipped_steps_and_missing_groups(self):
        self.s.post(self.P + "prep/set", {"skip": [4, 5]})
        r = self.report()
        self.assertEqual((r["skip"], r["review"]["n"], r["tidy"]["n"]), ([4, 5], 0, 0))
        self.assertEqual(r["for_ai"], r["code"]["n"])
        self.s.post(self.P + "prep/set", {"skip": []})
        project = model.Project(self.p["root"])
        next(s for s in project.sources if s["name"] == "VOL_Julian")["group"] = None
        project.save()
        r = self.report()
        self.assertEqual(r["waiting"]["no_group"]["names"], ["VOL_Julian"])

    def test_16_the_command_line_prints_counts_and_no_names(self):
        out = subprocess.run([sys.executable, "-B", APP, "--machine", self.p["machine"], "handover", self.p["root"]],
                             capture_output=True, text=True).stdout
        self.assertTrue(out.startswith("Hand-over: {"), out)
        counts = json.loads(out[len("Hand-over: "):])
        self.assertEqual(counts["interviews anonymised"], 4)
        self.assertEqual(counts["raw transcripts with no anonymised transcript"], 0)
        self.assertIn("waiting for an AI", counts)
        self.assertTrue(all(isinstance(v, int) for v in counts.values()))
        for word in NAMES + ["Helena", "Julian"] + self.bad:
            self.assertNotIn(word, out)

    def test_17_without_the_locked_store_the_report_still_works(self):
        other = Server(os.path.join(self.tmp, "elsewhere", "projects.json"))
        try:
            other.post("/api/onedrive", {"folder": self.p["onedrive"]})
            pid = other.post("/api/projects/open", {"folder": self.p["root"]})["id"]
            r = other.get("/api/p/%s/handover" % pid)
            self.assertIsNone(r["raw_without"])
            self.assertFalse(r["locked_known"])
            self.assertEqual(r["interviews"], 4)
            row = other.get("/api/p/%s/prep/status" % pid)["suggestions"]
            self.assertEqual(row["rows"], [])
            # a suggestion cannot be decided here: its record belongs in the locked store
            path = os.path.join(self.p["root"], "work", "review", "suggestions.json")
            before = read(path) if os.path.isfile(path) else None
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"reviewed": [], "suggestions": [{"term": "allotment", "sheet": "Places",
                                                            "substitution": "[x]"}]}, f)
            row = other.get("/api/p/%s/prep/status" % pid)["suggestions"]["rows"][0]
            for action in ("reject", "accept"):
                e = other.post("/api/p/%s/prep/suggest" % pid, {"id": row["id"], "action": action}, ok=400)
                self.assertIn("locked store", e["error"])
            self.assertIn("allotment", read(path))
            if before is None:
                os.remove(path)
            else:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(before)
        finally:
            other.stop()

    def test_17b_the_name_on_claudes_codings_and_the_address_of_the_other_ai_are_settings(self):
        s = self.s
        got = s.get(self.P + "summary")
        self.assertEqual((got["ai_user"], got["paste_url"]), ("Claude (auto)", ""))
        v = s.get(self.P + "source/" + self.sid("COORD_Helena"))
        turns = [b for b in v["blocks"] if not b["researcher"]]
        spec = lambda b: {"codebook": [{"code": "Named", "description": "for this check"}],          # noqa: E731
                          "codings": [{"source": "COORD_Helena", "n": b["n"], "whole": True, "codes": ["Named"]}]}
        s.post(self.P + "settings", {"ai_user": "  Claude   for A. Researcher "})
        self.assertEqual(s.get(self.P + "summary")["ai_user"], "Claude for A. Researcher")
        r = s.post(self.P + "ai/import", {"json": spec(turns[0])})
        self.assertEqual((r["added"], r["user"]), (1, "Claude for A. Researcher"))
        r = s.post(self.P + "ai/import", {"json": spec(turns[1]), "user": "One import only"})   # the box on the page
        self.assertEqual((r["added"], r["user"]), (1, "One import only"))
        s.post(self.P + "settings", {"ai_user": ""})                                          # empty: back to the default
        r = s.post(self.P + "ai/import", {"json": spec(turns[2])})
        self.assertEqual((r["added"], r["user"]), (1, "Claude (auto)"))
        code = next(c["id"] for c in s.get(self.P + "summary")["codes"] if c["name"] == "Named")
        s.post(self.P + "code/delete", {"id": code})
        # the address: a link for the researcher to click, or nothing
        for bad in ("spark.example.edu", "javascript:alert(1)", "file:///C:/x", "https://a.example/ b",
                    'https://a.example/"onmouseover="x', "https://a.example/<script>", "ftp://a.example/"):
            e = s.post(self.P + "settings", {"paste_url": bad, "coder": "Never Saved"}, ok=400)
            self.assertIn("https://", e["error"])
        got = s.get(self.P + "summary")
        self.assertEqual((got["paste_url"], got["coder"]), ("", "Researcher"))               # a refusal saves nothing
        s.post(self.P + "settings", {"paste_url": "  https://ai.example.edu/chat?x=1 "})
        self.assertEqual(s.get(self.P + "summary")["paste_url"], "https://ai.example.edu/chat?x=1")
        self.assertEqual(self.report()["interviews"], 4)                                    # and nothing asks for it
        s.post(self.P + "settings", {"paste_url": ""})
        self.assertEqual(s.get(self.P + "summary")["paste_url"], "")

    def test_18_nothing_identifiable_is_in_the_project_folder_after_all_of_it(self):
        self.assertEqual(leaks_in(self.p["root"], [x for x in syn.LEAKS if x != "Qualcite-locked"]), [])
        self.assertEqual(model.find_identifiable(self.p["root"]), {})
        for d, _dirs, files in os.walk(self.p["root"]):
            for name in files:
                with open(os.path.join(d, name), encoding="utf-8", errors="replace") as f:
                    text = f.read()
                self.assertNotIn("Qualcite-locked", text, name)
                self.assertNotIn(os.path.basename(self.tmp), text.replace(self.p["root"], ""), name)


class PeopleAreKeptApart(unittest.TestCase):
    """The second look, 0.16.0. Found on Governance: an AI cannot see the table, so it cannot name a
    pseudonym, and it gave one general placeholder to many different people. Accepting those rows would
    have turned different people into one. Step 4 now refuses that, keeps the transcript's wording word
    for word as the original, and asks before it adds an ordinary or very short word."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-people-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "raw", quiet=True)
        cls.s = Server(cls.p["machine"])
        cls.P = "/api/p/%s/" % model.Project(cls.p["root"]).id
        cls.bad = identifiable_strings(cls.p)
        cls.path = os.path.join(cls.p["root"], "work", "review", "suggestions.json")
        cls.record = os.path.join(cls.p["audit"], model.DECISIONS_NAME)
        s = cls.s
        assert s.post(cls.P + "prep/scan")["ok"]
        syn.fill_review(cls.p["review"])
        assert s.post(cls.P + "prep/build")["ok"]
        for sheet, term, sub in syn.REPLACE:
            s.post(cls.P + "prep/add", {"sheet": sheet, "term": term, "substitution": sub})
        assert s.post(cls.P + "prep/apply")["ok"]

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def write(self, rows):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"reviewed": [], "suggestions": rows}, f)
        return self.rows()

    def rows(self):
        st = self.s.get(self.P + "prep/status")
        text = json.dumps(st["suggestions"])
        for leak in self.bad:                       # the judging of each row gives away nothing from the locked store
            self.assertNotIn(leak, text.replace("\\\\", "\\"))
        return {r["term"]: r for r in st["suggestions"]["rows"]}

    def do(self, row, action="accept", ok=200, **more):
        return self.s.post(self.P + "prep/suggest", dict({"id": row["id"], "action": action}, **more), ok=ok)

    def table(self, sheet):
        """The rows of one sheet of the table, as {heading: value}. The test may open the table; Qualcite's
        pages and an AI never do."""
        import openpyxl
        wb = openpyxl.load_workbook(self.p["table"])
        ws = next(w for w in wb.worksheets if w.title.strip().lower() == sheet.lower())
        cells = [[c if c is not None else "" for c in r] for r in ws.iter_rows(values_only=True)]
        head = [str(h).lower() for h in cells[0]]
        return [dict(zip(head, r)) for r in cells[1:]]

    def decided(self):
        if not os.path.isfile(self.record):
            return []
        with open(self.record, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def test_1_a_general_placeholder_goes_in_as_the_indefinite_marker(self):
        rows = self.write([
            {"term": "Zachariah", "sheet": "Third parties", "substitution": "[name]", "same_as": "tp1"},
            {"term": "Octavia", "sheet": "Third parties", "substitution": "[name]", "same_as": "tp2"},
            {"term": "Thaddeus", "sheet": "Third parties", "substitution": "a pseudonym"},
            {"term": "Wisteria Lane", "sheet": "Places", "substitution": "[street A]", "why": "a street"}])
        # 0.16.0 refused these. Adam's decision (0.17.0): they go in under the indefinite marker, [a name],
        # which does not say who and so does not say that two people are one
        for term in ("Zachariah", "Octavia", "Thaddeus"):
            self.assertEqual((rows[term]["indefinite"], rows[term]["substitution"], rows[term]["eff_sub"],
                              rows[term]["block"], rows[term]["ask"], rows[term]["bulk"]),
                             (True, "[a name]", "[a name]", "", "", True), term)
        self.assertFalse(rows["Wisteria Lane"]["indefinite"])
        for words in ("[person]", "[Name]", "[third party]", "someone", "[a person's name]", "XXX", ""):
            self.assertTrue(handover.is_generic(words), words)
        for words in ("[third party 12]", "[person B]", "Rosalind", "[former coordinator]", "[spouse]"):
            self.assertFalse(handover.is_generic(words), words)
        shown = [{"id": r["id"], "sheet": r["sheet"], "substitution": r["substitution"]} for r in rows.values()]
        r = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": shown})
        self.assertEqual(r["counts"], {"added to the table": 4, "already in the table": 0, "left on the list": 0})
        self.assertEqual(r["out"], "")
        got = {x["name in transcripts"]: x["substitution"] for x in self.table("Third parties")}
        self.assertEqual([got[t] for t in ("Zachariah", "Octavia", "Thaddeus")], ["[a name]"] * 3)
        # accepted one at a time it is the same, with no question, whatever general words the box holds
        rows = self.write([{"term": "Ignatius", "sheet": "Third parties", "substitution": "[name]"},
                           {"term": "Cornelius", "sheet": "Third parties", "substitution": "[third party 30]"}])
        self.assertTrue(self.do(rows["Ignatius"])["ok"])
        self.assertTrue(self.do(rows["Cornelius"], substitution="[person]")["ok"])
        got = {x["name in transcripts"]: x["substitution"] for x in self.table("Third parties")}
        self.assertEqual((got["Ignatius"], got["Cornelius"]), ("[a name]", "[a name]"))
        self.assertEqual([k["replace with"] for k in self.decided()[-2:]], ["[a name]"] * 2)
        self.assertNotIn("[a name]", read(os.path.join(self.p["root"], "records", "review.json")))   # it is nobody's
        # the same words on another sheet are not a person, and are left as they are
        row = self.write([{"term": "Fernleigh", "sheet": "Places", "substitution": "[name]"}])["Fernleigh"]
        self.assertEqual((row["indefinite"], row["eff_sub"], row["block"]), (False, "[name]", ""))

    def test_2_one_replacement_is_never_shared_by_two_people(self):
        rows = self.write([
            {"term": "Zebedee", "sheet": "Third parties", "substitution": "[name]", "same_as": "tp1",
             "why": "a first name; the same person as Zebedy"},
            {"term": "Zebedy", "sheet": "Third parties", "substitution": "[third party 1]", "same_as": "TP1",
             "why": "probably a mishearing of Zebedee"},
            {"term": "Quentin", "sheet": "Third parties", "substitution": "[third party 1]", "same_as": "tp9"},
            {"term": "Barnaby", "sheet": "Third parties", "substitution": "[third party 5]"},
            {"term": "Barney", "sheet": "Third parties", "substitution": "[third party 5]"}])
        self.assertEqual(list(rows)[:2], ["Zebedee", "Zebedy"])              # one person's rows stand together
        self.assertEqual((rows["Zebedee"]["group"], rows["Quentin"]["group"], rows["Barney"]["group"]), (2, 1, 1))
        # two rows the AI marked as different people share a replacement: neither can be accepted
        for a, b in (("Zebedy", "Quentin"), ("Quentin", "Zebedy")):
            self.assertIn('also the replacement for "%s", which the AI marked as a different person' % b, rows[a]["block"])
            self.assertIn("two people must not share", self.do(rows[a], ok=400)["error"])
        # two rows share a replacement and nothing says whether they are one person: Qualcite asks
        self.assertIn('also the replacement for "Barney"', rows["Barnaby"]["ask"])
        self.assertTrue(rows["Barnaby"]["bulk"])       # Accept all would take it unasked (0.16.1); one by one, it asks
        self.assertEqual([rows[t]["bulk"] for t in ("Zebedee", "Zebedy", "Quentin")], [True, False, False])
        n0 = len(self.decided())
        # the researcher swaps the placeholder for a pseudonym: Qualcite offers it to the person's other row
        r = self.do(rows["Zebedee"], "edit", substitution="Rosalind")
        self.assertEqual((r["edited"], r["others"]), (1, 1))
        r = self.do(rows["Zebedee"], "edit", substitution="Rosalind", group=True)
        self.assertEqual((r["edited"], r["others"]), (1, 0))
        rows = {x["term"]: x for x in r["suggestions"]["rows"]}
        self.assertEqual((rows["Zebedee"]["substitution"], rows["Zebedy"]["substitution"]), ("Rosalind", "Rosalind"))
        self.assertEqual((rows["Zebedy"]["block"], rows["Quentin"]["block"]), ("", ""))   # no longer shared
        self.assertTrue(rows["Zebedy"]["bulk"])
        self.assertEqual([(k["decision"], k["phrase"], k["replace with"]) for k in self.decided()[n0:]],
                         [("replacement changed (was: [name])", "Zebedee", "Rosalind"),
                          ("replacement changed (was: [third party 1])", "Zebedy", "Rosalind")])
        self.assertIn("no longer in the file", self.s.post(self.P + "prep/suggest", {"id": "nope", "action": "edit",
                      "substitution": "x"}, ok=400)["error"])                            # an unknown row is refused
        # accepted: the phrase is in the table word for word, with where it came from and the AI's reason
        for term in ("Zebedee", "Zebedy", "Quentin"):
            self.assertTrue(self.do(rows[term])["ok"], term)
        got = {x["name in transcripts"]: x for x in self.table("Third parties")}
        self.assertEqual((got["Zebedy"]["substitution"], got["Zebedy"]["form"], got["Zebedy"]["notes"]),
                         ("Rosalind", "AI second look: the transcript's wording (may be a mishearing)",
                          "probably a mishearing of Zebedee"))
        self.assertEqual((got["Zebedee"]["substitution"], got["Quentin"]["substitution"]), ("Rosalind", "[third party 1]"))
        # one person or two? nothing is added until the researcher has said
        r = self.do(rows["Barnaby"])
        self.assertEqual((r["ok"], r["need"]), (False, "same_person"))
        self.assertNotIn("Barnaby", [x["name in transcripts"] for x in self.table("Third parties")])
        self.assertTrue(self.do(rows["Barnaby"], same_person=True)["ok"])
        r = self.do(rows["Barney"])                    # the other row left: its replacement is now in the table
        self.assertEqual(r["need"], "same_person")
        self.assertIn("already been accepted as the replacement for another phrase", r["text"])
        self.assertTrue(self.do(rows["Barney"], same_person=True)["ok"])
        # later, an AI gives a replacement already accepted to somebody new: Accept asks. Accept all does not
        # (0.16.1): the researcher has read the list, where the row says so, and it goes in with the rest
        rows = self.write([
            {"term": "Peregrine", "sheet": "Third parties", "substitution": "[third party 1]", "same_as": "tp77"},
            {"term": "Zebby", "sheet": "Third parties", "substitution": "Rosalind", "same_as": "tp1"}])
        self.assertIn("already been accepted", rows["Peregrine"]["ask"])
        self.assertEqual((rows["Zebby"]["ask"], rows["Zebby"]["bulk"]), ("", True))      # the same person: no question
        shown = [{"id": r["id"], "sheet": r["sheet"], "substitution": r["substitution"]} for r in rows.values()]
        r = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": shown})
        self.assertEqual(r["counts"], {"added to the table": 2, "already in the table": 0, "left on the list": 0})
        self.assertEqual(r["out"], "")
        self.assertEqual([k["decision"] for k in self.decided()[-2:]], ["accepted with the rest"] * 2)
        # a replacement typed into the table by hand is noticed too
        rows = self.write([{"term": "Cuthbert", "sheet": "Third parties", "substitution": "[spouse]"}])
        self.assertIn("already a replacement on the Third parties sheet of your table", rows["Cuthbert"]["ask"])
        # what the project folder keeps of all this is fingerprints: no phrase, and no key an AI wrote
        rec = read(os.path.join(self.p["root"], "records", "review.json"))
        for word in ("Zebed", "Quentin", "Barn", "Peregrine", "tp1", "tp9", "tp77"):
            self.assertNotIn(word, rec)
        self.assertIn("[third party 5]", rec)

    def test_3_a_phrase_that_holds_a_pseudonym_is_not_raw_wording(self):
        rows = self.write([
            {"term": "Julian Thistlewood", "sheet": "Third parties", "substitution": "[third party 8]"},
            {"term": "[suburb A] hall", "sheet": "Places", "substitution": "[hall A]"},
            {"term": "Juliana", "sheet": "Third parties", "substitution": "[third party 9]"},
            {"term": "Hollis (the younger)", "sheet": "Third parties", "substitution": "[third party 10]"}])
        self.assertEqual((rows["Julian Thistlewood"]["needs_raw"], rows["Julian Thistlewood"]["pseudonym"]),
                         ("pseudonym", "Julian"))
        self.assertEqual((rows["[suburb A] hall"]["needs_raw"], rows["Juliana"]["needs_raw"]), ("marker", ""))
        self.assertIn("more than one term", rows["Hollis (the younger)"]["block"])
        self.assertEqual(self.s.get(self.P + "prep/status")["suggestions"]["stay"],
                         {"pseudonym": 1, "marker": 1, "split": 1})          # the reasons, counted for the page
        e = self.do(rows["Julian Thistlewood"], ok=400)
        self.assertIn("contains a pseudonym from your table", e["error"])
        self.assertIn("square brackets", self.do(rows["[suburb A] hall"], ok=400)["error"])
        shown = [{"id": r["id"], "sheet": r["sheet"], "substitution": r["substitution"]} for r in rows.values()]
        r = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": shown})
        self.assertEqual(r["counts"], {"added to the table": 1, "already in the table": 0, "left on the list": 3})
        self.assertIn("Left on the list: 2 that contain a replacement", r["out"])
        # the raw wording is asked for, and must be raw wording that the raw transcripts have
        for typed, words in (("Julian Smith", "contains a pseudonym"), ("[x] hall", "bracket"),
                             ("Thistlewood", "not in the raw transcripts as typed")):
            self.assertIn(words, self.do(rows["Julian Thistlewood"], ok=400, raw_term=typed)["error"])
        r = self.do(rows["Julian Thistlewood"], raw_term="trowel", checked=True)
        self.assertTrue(r["ok"], r)
        got = {x["name in transcripts"]: x for x in self.table("Third parties")}
        self.assertNotIn("Julian Thistlewood", got)
        self.assertEqual((got["trowel"]["substitution"], got["trowel"]["form"]),
                         ("[third party 8]", "AI second look: raw wording entered by the researcher"))
        self.assertEqual(self.decided()[-1]["decision"], "accepted (raw wording entered by the researcher)")
        self.assertEqual(self.decided()[-1]["phrase"], "Julian Thistlewood")

    def test_4_an_ordinary_or_very_short_word_is_counted_in_the_raw_transcripts_first(self):
        rows = self.write([
            {"term": "shed", "sheet": "Places", "substitution": "[building A]"},
            {"term": "Scones", "sheet": "Roles and descriptions", "substitution": "[food]"},
            {"term": "Bramblewick Road", "sheet": "Places", "substitution": "[road A]"},
            {"term": "Ng", "sheet": "Retained verbatim", "substitution": ""}])
        self.assertEqual(rows["shed"]["occurs"], {"n": 3, "files": 2, "lower": 0, "of": 4})
        self.assertIn("Very short; ordinary words, with no capital letter", rows["shed"]["check"])
        self.assertIn("Your table would replace it 3 times, in 2 of the 4 raw transcripts.", rows["shed"]["check"])
        self.assertIn("once in lower case, as an ordinary word", rows["Scones"]["check"])
        self.assertEqual((rows["Bramblewick Road"]["check"], rows["Ng"]["check"]), ("", ""))   # kept, not replaced
        # one by one, Accept asks first and adds nothing until answered
        r = self.do(rows["shed"])
        self.assertEqual((r["ok"], r["need"]), (False, "checked"))
        self.assertNotIn("shed", [x["name in transcripts"] for x in self.table("Places")])
        self.assertTrue(self.do(rows["shed"], checked=True)["ok"])
        self.assertIn("shed", [x["name in transcripts"] for x in self.table("Places")])
        # Accept all asks nothing (0.16.1): the flagged word goes in with the rest
        self.assertTrue(rows["Scones"]["bulk"])
        shown = [{"id": r["id"], "sheet": r["sheet"], "substitution": r["substitution"]} for r in rows.values()]
        r = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": shown})
        self.assertEqual(r["counts"], {"added to the table": 3, "already in the table": 0, "left on the list": 0})
        self.assertEqual(r["out"], "")
        self.assertIn("Scones", [x["name in transcripts"] for x in self.table("Roles and descriptions")])

    def test_6_a_pseudonym_in_use_is_not_taken_for_a_real_name(self):
        """Found on Governance (0.17.2): an earlier round had put a pseudonym into the table as a term, and
        from then on the table refused that pseudonym as a replacement, calling it a real name."""
        self.s.post(self.P + "prep/add", {"sheet": "Roles and descriptions", "term": "Julian", "substitution": "[x]"})
        with open(self.path, "w", encoding="utf-8") as f:      # the second row names a real name, as a slip would
            json.dump({"reviewed": [], "suggestions": [
                {"term": "Applegarth", "sheet": "Third parties", "substitution": "Julian"},
                {"term": "Hawthornden", "sheet": "Third parties", "substitution": "Marguerite"}]}, f)
        rows = {r["term"]: r for r in self.s.get(self.P + "prep/status")["suggestions"]["rows"]}
        r = self.do(rows["Applegarth"])
        self.assertTrue(r["ok"], r.get("out"))
        got = {x["name in transcripts"]: x["substitution"] for x in self.table("Third parties")}
        self.assertEqual(got["Applegarth"], "Julian")
        r = self.do(rows["Hawthornden"])                 # a real name that is nobody's replacement is still refused
        self.assertFalse(r["ok"])
        self.assertIn("is a real name in the table", r["out"])

    def test_7_rows_already_in_the_table_are_rejected_together(self):
        """Asked for on Governance (0.18.0): Accept all stopped part-way on rows the table already held."""
        have = [(s, t) for s, t, _sub in syn.REPLACE[:7]]
        with open(self.path, "w", encoding="utf-8") as f:      # these terms are real names: the file stands in for a slip
            json.dump({"reviewed": [], "suggestions": [{"term": t.lower(), "sheet": s, "substitution": "[other]"}
                                                       for s, t in have]
                       + [{"term": "Quillon Street", "sheet": "Places", "substitution": "[street Q]"},
                          {"term": have[0][1], "sheet": have[0][0], "substitution": syn.REPLACE[0][2]}]}, f)
        sg = self.s.get(self.P + "prep/status")["suggestions"]
        self.assertEqual(sg["stay"], {"table": 7})
        self.assertEqual(sorted(r["in_table"] for r in sg["rows"]), [""] + ["other"] * 7 + ["same"])
        shown = [{"id": r["id"], "sheet": r["sheet"], "substitution": r["substitution"]} for r in sg["rows"]]
        n0 = len(self.decided())
        r = self.s.post(self.P + "prep/suggest", {"action": "accept-all", "rows": shown})
        self.assertTrue(r["ok"])                                 # seven would have stopped it at the fifth
        self.assertEqual(r["counts"], {"added to the table": 1, "already in the table": 1, "left on the list": 7})
        self.assertIn("Left on the list: 7 that are already in your table with a different replacement", r["out"])
        r = self.s.post(self.P + "prep/suggest", {"action": "reject-in-table", "rows": shown})
        self.assertEqual(r["counts"], {"rejected, being in the table already": 7, "left on the list": 0})
        self.assertEqual([k["decision"] for k in self.decided()[n0 + 2:]], ["rejected (already in the table)"] * 7)
        got = {x["name in transcripts"]: x["substitution"] for x in self.table(have[0][0])}
        self.assertEqual(got[have[0][1]], syn.REPLACE[0][2])     # the table kept its own

    def test_5_the_instructions_tell_the_ai_how_to_mark_people(self):
        self.write([{"term": "Leopold", "sheet": "Third parties", "substitution": "[third party 41]", "same_as": "tp41"}])
        self.assertTrue(self.s.post(self.P + "prep/review-ready")["ok"])
        text = read(os.path.join(self.p["root"], "work", "review", "HOW-TO-REVIEW.md"))
        for words in ('write the indefinite marker [a name]', 'Qualcite turns each of those into [a name]', "Start at [third party 42].",
                      "Every form of the same person gets the same marker", "Two different people never share a numbered marker",
                      '"same_as" is optional', "go on from the highest number in it",
                      "do not correct the spelling", "it covers a pseudonym", "list the surname alone",
                      "You cannot see the researcher's table"):
            self.assertIn(words, " ".join(text.split()), words)
        for leak in self.bad:
            self.assertNotIn(leak, text)
        block = re.search(r"```json\n(.*?)```", text, re.S).group(1)          # the example is valid, and passes
        example = json.loads(block)["suggestions"]
        self.assertEqual({x["same_as"] for x in example if "same_as" in x}, {"tp42"})
        self.assertFalse(any(handover.is_generic(x["substitution"]) for x in example))


class OnThisComputerOnly(unittest.TestCase):
    """Qualcite never calls an AI: both routes are things the researcher does."""

    def test_no_request_leaves_this_computer(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-handover-net-")
        real = (socket.socket.connect, socket.create_connection, socket.getaddrinfo)
        tried = []

        def refuse(*a, **k):
            tried.append(a)
            raise AssertionError("a network connection was attempted")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True)
            socket.socket.connect, socket.create_connection, socket.getaddrinfo = refuse, refuse, refuse
            st = Study(p["root"])
            handover.report(st, 0)
            handover.ready_review(st, "test")
            handover.ready_tidy(st, "test")
            sid = st.sources[0]["id"]
            piece = paste.tidy_piece(st, sid)
            with open(os.path.join(p["root"], "work", "tidy", st.sources[0]["name"] + "_anon", "cues.json"), encoding="utf-8") as f:
                rows = turns_as_rows(json.load(f)["cues"])
            self.assertTrue(paste.tidy_reply(st, sid, piece["k"], json.dumps(rows))["saved"])
            sources.bring_in(st, "auto")
            handover.ready_code(st, "test")
            sec = paste.code_piece(st, sid)
            turn = next(t for t in paste.parse_turns(st.text(st.sources[0])) if not t["researcher"])
            reply = json.dumps({"codebook": [{"code": "A", "description": "a"}],
                                "codings": [{"t": turn["ts"], "whole": True, "codes": ["A"]}]})
            self.assertTrue(paste.code_reply(st, sid, sec["k"], reply)["saved"])
            self.assertEqual(paste.code_import(st, sid)["added"], 1)
            handover.report(st, 0)
            self.assertEqual(tried, [])
        finally:
            socket.socket.connect, socket.create_connection, socket.getaddrinfo = real
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_two_modules_hold_nothing_that_could_send(self):
        for name in ("handover.py", "paste.py"):
            with open(os.path.join(ROOT, "app", name), encoding="utf-8") as f:
                text = f.read()
            for word in ("import socket", "urllib", "http.client", "http.server", "webbrowser", "subprocess", "ctypes",
                         "powershell", "requests", "smtplib", "ftplib", "https://", "http://"):
                self.assertNotIn(word, text, "%s in %s" % (word, name))

    def test_the_report_cannot_open_the_locked_store(self):
        # handover.py and paste.py work on the project folder: neither asks where the locked store is
        for name in ("handover.py", "paste.py"):
            with open(os.path.join(ROOT, "app", name), encoding="utf-8") as f:
                text = f.read()
            for word in ("locked_for", "Machine(", "DESK", "import media", "TABLE_NAME", "REVIEW_NAME", "manifest",
                         '"raw"', "LOCKED_", "check_store", "Prepare("):
                self.assertNotIn(word, text, "%s in %s" % (word, name))

    def test_the_interface_names_no_address_outside_this_computer(self):
        with open(os.path.join(ROOT, "app", "ui", "app.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertEqual(re.findall(r"https?://(?!localhost)[^\s'\"<]+", js), [])


class NoGroupsOfAnotherStudy(unittest.TestCase):
    WORDS = ("cohort", "GenIFER", "Strong Beginnings", "pre-service teacher", "beginning teacher", "mentor teacher",
             "ITE educator", "Adam Taylor")
    CODES = ("PST", "BT", "MT", "ITE")

    def test_nothing_of_genifer_was_carried_in(self):
        found = []
        for rel in ("app/handover.py", "app/paste.py", "app/ui/app.js", "app/ui/wording.txt", "app/ui/help.txt"):
            with open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8") as f:
                text = f.read()
            found += ["%s in %s" % (w, rel) for w in self.WORDS if w.lower() in text.lower()]
            found += ["%s in %s" % (c, rel) for c in self.CODES if re.search(r"(?<![A-Za-z])%s(?![A-Za-z])" % c, text)]
        self.assertEqual(found, [])

    def test_a_project_without_groups_hands_over_like_any_other(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-handover-nogroups-")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True, groups=False)
            st = Study(p["root"])
            r = handover.report(st, 0)
            self.assertFalse(r["groups"])
            self.assertEqual((r["interviews"], r["waiting"]["no_group"]["n"]), (4, 0))
            self.assertEqual(r["waiting"]["not_reviewed"]["names"], ["Agnes", "Helena", "Julian", "Sylvia"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
