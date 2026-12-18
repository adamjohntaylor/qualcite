#!/usr/bin/env python3
"""Tests on tools/table_added.py: what a change added to the Anonymisation Table, said in
numbers and yes/no, with no wording printed; and on the fault it found in the build (2.9.22).

    python -B -m unittest tests.test_table_added -v

The study is the synthetic one; every name in it is invented. Needs openpyxl.
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(ROOT, "tools"), os.path.join(ROOT, "app"), os.path.join(ROOT, "app", "pipeline")):
    if d not in sys.path:
        sys.path.insert(0, d)
import make_synthetic_study as syn      # noqa: E402
import table_added                      # noqa: E402

NEW = "Zebulon Quarterstaff"
NEW_SUB = "[a visiting speaker]"
THERE = "Alasdair Fenwick"              # on the sheet Third parties in the key's table
OTHER_SUB = "[someone else entirely]"


class WhatWasAdded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import openpyxl
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-added-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True)
        table = cls.p["table"]
        backups = os.path.join(cls.p["locked"], "backups")
        os.makedirs(backups, exist_ok=True)
        for f in os.listdir(backups):                    # the set-up's own backups are not the subject
            if os.path.isfile(os.path.join(backups, f)):
                os.remove(os.path.join(backups, f))
        cls.backup = os.path.join(backups, "Anonymisation_Table.20261212-101500.xlsx")
        shutil.copy2(table, cls.backup)
        wb = openpyxl.load_workbook(table)
        names = wb.sheetnames
        cls.third = names.index("Third parties") + 1
        cls.other = names.index("Organisations") + 1
        ws = wb["Organisations"]
        cls.first_new = ws.max_row + 1
        ws.append([NEW, "", NEW_SUB])                    # a row that is new everywhere
        ws.append([THERE, "", OTHER_SUB])                # a wording another sheet already holds, replaced differently
        cls.participants = names.index("Participants") + 1
        for _ in range(3):                               # what the build wrote until 2.9.22: rows with nothing in them
            wb["Participants"].append([""])
        wb.save(table)
        wb.close()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_1_the_two_rows_are_found_by_sheet_and_row(self):
        r = table_added.compare(self.p["table"], self.backup)
        self.assertEqual((r["rows added"], r["rows gone"]), (2, 0))
        self.assertEqual(r["rows now"], r["rows in the backup"] + 2)
        self.assertEqual([(x["sheet"], x["row"]) for x in r["added"]],
                         [(self.other, self.first_new), (self.other, self.first_new + 1)])

    def test_2_a_new_row_and_one_another_sheet_held_are_told_apart(self):
        new, dup = table_added.compare(self.p["table"], self.backup)["added"]
        self.assertFalse(new["same wording was on another sheet"])
        self.assertTrue(dup["same wording was on another sheet"])
        self.assertEqual(dup["sheets it was on"], [self.third])
        self.assertFalse(dup["its substitution there is the same"])
        self.assertTrue(new["has a substitution"] and dup["has a substitution"])

    def test_3_nothing_printed_is_wording(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = table_added.main([self.p["root"], "--machine", self.p["machine"]])
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        self.assertIn("added 2; gone 0", text)
        self.assertIn("sheet %d, row %d" % (self.other, self.first_new), text)
        for word in (NEW, "Zebulon", NEW_SUB, THERE, "Fenwick", OTHER_SUB, "former coordinator",
                     "Third parties", "Organisations"):
            self.assertNotIn(word, text)

    def test_5_empty_rows_on_a_sheet_that_cannot_hold_a_replacement_are_counted(self):
        r = table_added.compare(self.p["table"], self.backup)
        g = {x["sheet"]: x for x in r["sheets that changed"]}
        self.assertEqual(sorted(g), sorted([self.other, self.participants]))
        part = g[self.participants]
        self.assertEqual(part["empty rows now"] - part["empty rows in the backup"], 3)
        self.assertEqual(part["rows now"] - part["rows in the backup"], 3)
        self.assertFalse(part["takes a replacement"])
        self.assertTrue(g[self.other]["takes a replacement"])
        self.assertEqual(g[self.other]["empty rows now"], g[self.other]["empty rows in the backup"])

    def test_4_no_such_backup_is_said(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = table_added.main([self.p["root"], "--machine", self.p["machine"], "--back", "5"])
        self.assertEqual(code, 1)
        self.assertIn("no such backup", out.getvalue())


if __name__ == "__main__":
    unittest.main()


class TheBuildAndASheetThatCannotHoldAReplacement(unittest.TestCase):
    """A candidate marked 'replace' whose Sheet cell names Participants, Retained verbatim or
    Summary. Until 2.9.22 the build added an empty row there every time, counted it as a
    replacement, and the wording was replaced by nothing (seen on a real study, 2026-12-12)."""

    def test_it_is_counted_as_skipped_and_no_row_is_written_however_often(self):
        import openpyxl
        import model
        tmp = tempfile.mkdtemp(prefix="qualcite-sheet-")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "table", quiet=True)
            prep = model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))
            rv = openpyxl.load_workbook(p["review"])
            ws = rv["Candidates"]
            hdr = [c.value for c in ws[1]]
            di, shi = hdr.index("Decision") + 1, hdr.index("Sheet") + 1
            wrong = ["Participants", "Retained verbatim", "Summary"]
            for r in range(2, ws.max_row + 1):
                if (ws.cell(r, di).value or "").lower() == "replace" and wrong:
                    ws.cell(r, shi).value = wrong.pop()
            rv.save(p["review"])
            self.assertEqual(wrong, [])

            def shape():
                wb = openpyxl.load_workbook(p["table"])
                return {w.title: w.max_row for w in wb.worksheets}
            before = shape()
            for _ in range(2):
                r = prep.build()
                self.assertTrue(r["ok"], r.get("out"))
                # Retained verbatim and Summary cannot hold it; on Participants the wording, which the
                # table already holds on another sheet, is counted as already there (2.9.23)
                self.assertEqual(r["counts"].get("replacements on a sheet that cannot hold one (skipped)"), 2)
                self.assertNotIn("replacements", r["counts"])
                self.assertEqual(shape(), before)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class ACandidateThatIsAFormOfAParticipantsName(unittest.TestCase):
    """The scan offers the sheet Participants, and the participant's code as the substitution,
    for a wording that is like a participant's name. Marked 'replace' as offered, it becomes
    one of that participant's name forms (2.9.23)."""

    def test_it_joins_the_participants_name_forms_once_and_is_replaced_by_the_code(self):
        import openpyxl
        import anon_table as at
        import model
        tmp = tempfile.mkdtemp(prefix="qualcite-form-")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "table", quiet=True)
            prep = model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))
            wb = openpyxl.load_workbook(p["table"])
            ws = wb["Participants"]
            hr, header = at.find_header(ws)
            ci_ps, ci_var = at.col_index(header, "pseudonym"), at.col_index(header, "real-name variants")
            code = at._cell(ws.cell(hr + 1, ci_ps + 1).value)
            was = at._cell(ws.cell(hr + 1, ci_var + 1).value)
            rows_before = ws.max_row
            wb.close()
            self.assertTrue(code and was)
            rv = openpyxl.load_workbook(p["review"])
            rv["Candidates"].append(["Zebulon Quartersteff", "replace", code, "Participants"])
            rv["Candidates"].append(["Nobody Atall", "replace", "[no such participant]", "Participants"])
            # filled in before the change-over to codes: a pseudonym the table no longer has, and
            # the scan's note of which name the wording is like
            word = [w for w in was.replace(";", " ").split() if len(w) >= 5][0]
            rv["Candidates"].append(["Quillon Oldname", "replace", "Bartholomew", "Participants",
                                     "similar to %s (Participants)" % word.lower()])
            rv["Candidates"].append(["Quillon Noname", "replace", "Bartholomew", "Participants",
                                     "similar to nobodysname (Participants)"])
            rv.save(p["review"])

            r = prep.build()
            self.assertTrue(r["ok"], r.get("out"))
            self.assertEqual(r["counts"].get("participant name forms added"), 2)
            self.assertEqual(r["counts"].get("replacements on a sheet that cannot hold one (skipped)"), 2)
            self.assertNotIn("replacements", r["counts"])
            wb = openpyxl.load_workbook(p["table"])
            ws = wb["Participants"]
            self.assertEqual(ws.max_row, rows_before)
            self.assertEqual(at._cell(ws.cell(hr + 1, ci_var + 1).value), was + "; Zebulon Quartersteff; Quillon Oldname")
            wb.close()
            table = at.Table(p["table"])
            hit = [e for e in table.entries if at.norm_key(e["term"]) == at.norm_key("Zebulon Quartersteff")]
            self.assertTrue(hit and all(e["repl"] == code for e in hit))

            r = prep.build()                               # again: nothing more
            self.assertNotIn("participant name forms added", r["counts"])
            wb = openpyxl.load_workbook(p["table"])
            self.assertEqual(at._cell(wb["Participants"].cell(hr + 1, ci_var + 1).value),
                             was + "; Zebulon Quartersteff; Quillon Oldname")
            wb.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
