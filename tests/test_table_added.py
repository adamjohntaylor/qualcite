#!/usr/bin/env python3
"""Tests on tools/table_added.py: what a change added to the Anonymisation Table, said in
numbers and yes/no, with no wording printed.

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
        cls.p = syn.build(os.path.join(cls.tmp, "study"), "table", quiet=True)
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

    def test_4_no_such_backup_is_said(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = table_added.main([self.p["root"], "--machine", self.p["machine"], "--back", "5"])
        self.assertEqual(code, 1)
        self.assertIn("no such backup", out.getvalue())


if __name__ == "__main__":
    unittest.main()
