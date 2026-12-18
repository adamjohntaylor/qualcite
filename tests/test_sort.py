#!/usr/bin/env python3
"""Tests on the alphabetical order of the Anonymisation Table's sheets (2.9.24; Adam,
2026-12-12): every time Qualcite writes the table each sheet is sorted by its wording (the
Participants sheet by real name), and the table says exactly what it said before.

    python -B -m unittest tests.test_sort -v

The study is the synthetic one; every name in it is invented. Needs openpyxl.
"""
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
import anon_table as at                 # noqa: E402
import model                            # noqa: E402


def sheets(table):
    """{sheet: [the rows under the heading, each a tuple of its cells as text]}"""
    import openpyxl
    wb = openpyxl.load_workbook(table)
    out = {}
    for ws in wb.worksheets:
        hr, _h = at.find_header(ws)
        if hr is None:
            continue
        out[ws.title] = [tuple(at._cell(c.value) for c in row) for row in ws.iter_rows(min_row=hr + 1)]
    wb.close()
    return out


def keys(table, title):
    import openpyxl
    wb = openpyxl.load_workbook(table)
    ws = wb[title]
    hr, header = at.find_header(ws)
    ci = at.col_index(header, "canonical") if title == "Participants" else \
        at.col_index(header, "name in transcripts", "name", "term")
    out = [at._sort_key(ws.cell(r, ci + 1).value) for r in range(hr + 1, ws.max_row + 1)]
    wb.close()
    return out


def anonymised(p):
    out = {}
    for n in sorted(os.listdir(p["anonymised"])):
        with open(os.path.join(p["anonymised"], n), encoding="utf-8") as f:
            out[n] = f.read()
    return out


class TheTableInAlphabeticalOrder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-sort-")
        self.p = syn.copy_of(os.path.join(self.tmp, "study"), "anonymised", quiet=True, hard=True)
        self.prep = model.Prepare(model.Project(self.p["root"]), model.Machine(self.p["machine"]))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def scramble(self):
        """Put every sheet's rows in reverse order of their wording, mark one row with a colour,
        and leave two quite empty rows on the Participants sheet, as builds before 2.9.22 did."""
        import openpyxl
        from openpyxl.styles import PatternFill
        table = self.p["table"]
        wb = openpyxl.load_workbook(table)
        for ws in wb.worksheets:
            hr, header = at.find_header(ws)
            if hr is None:
                continue
            ci = at.col_index(header, "name in transcripts", "name", "term", "participant code")
            rows = [[c.value for c in row] for row in ws.iter_rows(min_row=hr + 1)]
            rows.sort(key=lambda r: at._sort_key(r[ci]), reverse=True)
            for i, vals in enumerate(rows):
                for c, v in enumerate(vals, 1):
                    ws.cell(hr + 1 + i, c).value = v
        ws = wb["Third parties"]
        hr, header = at.find_header(ws)
        self.marked = at._cell(ws.cell(hr + 1, 1).value)
        ws.cell(hr + 1, 1).fill = PatternFill("solid", fgColor="FFFF00")
        wb["Participants"].append([""])
        wb["Participants"].append([""])
        wb.save(table)
        wb.close()

    def test_1_a_build_sorts_every_sheet_and_the_table_says_what_it_said(self):
        import openpyxl
        self.scramble()
        was = sheets(self.p["table"])
        reading = at._reading(self.p["table"])
        self.assertTrue(self.prep.apply()["ok"])
        text = anonymised(self.p)
        r = self.prep.build()
        self.assertTrue(r["ok"], r.get("out"))
        now = sheets(self.p["table"])
        self.assertEqual(sorted(now), sorted(was))
        for title in now:
            self.assertEqual(sorted(x for x in was[title] if any(x)), sorted(now[title]), title)   # every row, whole
            ks = [k for k in keys(self.p["table"], title) if k]
            self.assertEqual(ks, sorted(ks), title)
        self.assertEqual(at._reading(self.p["table"]), reading)
        self.assertEqual(len(now["Participants"]), len([x for x in was["Participants"] if any(x)]))  # the empty rows are gone
        wb = openpyxl.load_workbook(self.p["table"])
        ws = wb["Third parties"]
        hr, _h = at.find_header(ws)
        colours = {at._cell(ws.cell(r, 1).value): ws.cell(r, 1).fill.fgColor.rgb for r in range(hr + 1, ws.max_row + 1)}
        wb.close()
        self.assertTrue(colours[self.marked].endswith("FFFF00"))                # the colour went with its row
        self.assertEqual(len([c for c in colours.values() if str(c).endswith("FFFF00")]), 1)
        self.assertTrue(self.prep.apply()["ok"])
        self.assertEqual(anonymised(self.p), text)                              # and nothing is replaced differently

    def test_2_a_row_added_takes_its_place_and_a_second_build_moves_nothing(self):
        self.assertTrue(self.prep.build()["ok"])
        r = self.prep.add("Third parties", "Aaron Aardvarkson", "[a first speaker]")
        self.assertTrue(r["ok"], r.get("out"))
        ks = keys(self.p["table"], "Third parties")
        self.assertEqual(ks, sorted(ks))
        self.assertEqual(ks[0], "aaron aardvarkson")
        was = sheets(self.p["table"])
        self.assertTrue(self.prep.build()["ok"])
        self.assertEqual(sheets(self.p["table"]), was)

    def test_3_two_rows_that_disagree_keep_their_order_and_the_same_one_wins(self):
        import openpyxl
        table = self.p["table"]
        wb = openpyxl.load_workbook(table)
        ws = wb["Organisations"]
        ws.append(["Zenith Works", "", "[a second workshop]"])
        ws.append(["zenith works", "", "[a first workshop]"])           # the same wording, said differently, listed second
        wb.save(table)
        wb.close()
        won = at.Table(table).conflicts()[0][at.norm_key("Zenith Works")]["repl"]
        self.assertTrue(self.prep.build()["ok"])
        self.assertEqual(at.Table(table).conflicts()[0][at.norm_key("Zenith Works")]["repl"], won)
        rows = [x[2] for x in sheets(table)["Organisations"] if at.norm_key(x[0]) == "zenith works"]
        self.assertEqual(rows, ["[a second workshop]", "[a first workshop]"])

    def test_4_a_sheet_whose_order_decides_is_left_and_the_rest_are_sorted(self):
        import openpyxl
        table = self.p["table"]
        wb = openpyxl.load_workbook(table)
        ws = wb["Organisations"]
        # one cell with two wordings, listed after a row for the second of them: sorted, the
        # cell would come first and its substitution would win for "Yonder Mill"
        ws.append(["Yonder Mill", "", "[the mill]"])
        ws.append(["Abbey Yard; Yonder Mill", "", "[the yard]"])
        wb.save(table)
        wb.close()
        won = at.Table(table).conflicts()[0][at.norm_key("Yonder Mill")]["repl"]
        org = sheets(table)["Organisations"]
        r = self.prep.build()
        self.assertTrue(r["ok"], r.get("out"))
        self.assertIn("Sheets left in the order they had", r["out"])
        self.assertEqual(sheets(table)["Organisations"], org)            # left exactly as it stood
        self.assertEqual(at.Table(table).conflicts()[0][at.norm_key("Yonder Mill")]["repl"], won)
        ks = keys(table, "Third parties")
        self.assertEqual(ks, sorted(ks))                                 # the others are in order
        self.assertFalse([f for f in os.listdir(self.p["locked"]) if ".sorting.tmp" in f])


if __name__ == "__main__":
    unittest.main()
