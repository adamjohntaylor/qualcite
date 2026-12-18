#!/usr/bin/env python3
"""Tests on participant codes (2.9.11): a participant is known by the code of their group
and a number (P1, SL2), not by a pseudonym.

    python -B -m unittest tests.test_codes -v

Run on the synthetic study. Every name in it is invented. Needs openpyxl.
"""
import os
import shutil
import sys
import tempfile
import unittest
from collections import defaultdict

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(ROOT, "tools"), os.path.join(ROOT, "app"), os.path.join(ROOT, "app", "pipeline")):
    if d not in sys.path:
        sys.path.insert(0, d)
import make_synthetic_study as syn      # noqa: E402
import anon_table as at                 # noqa: E402
import anonymise_vtt as av              # noqa: E402
import model                            # noqa: E402

PSEUDONYMS = ("Helena", "Julian", "Sylvia", "Agnes", "Edwin")


def participants(table):
    """[(group, interview date, code)] from the Participants sheet."""
    import openpyxl
    wb = openpyxl.load_workbook(table, read_only=True)
    ws = wb["Participants"]
    rows = [[at._cell(v) for v in r] for r in ws.iter_rows(values_only=True)]
    wb.close()
    h = next(i for i, r in enumerate(rows) if "participant code" in [v.lower() for v in r])
    head = [v.lower() for v in rows[h]]
    ps, when, group = (at.col_index(head, x) for x in ("pseudonym", "interview date", "group"))
    return [(r[group], r[when], r[ps]) for r in rows[h + 1:] if r[ps]]


class Codes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-codes-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def prep(self, p):
        return model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))

    def in_order(self, table):
        by = defaultdict(list)
        for group, when, code in participants(table):
            by[group].append((when, code))
        self.assertTrue(by)
        for group, rows in by.items():
            self.assertEqual([c for _w, c in sorted(rows)], ["%s%d" % (group, n) for n in range(1, len(rows) + 1)])
        return by

    def test_01_build_gives_each_participant_the_code_of_their_group_in_the_order_of_the_interviews(self):
        import openpyxl
        p = syn.copy_of(os.path.join(self.tmp, "s"), "raw", quiet=True, hard=True)
        prep = self.prep(p)
        self.assertTrue(prep.scan()["ok"])
        syn.fill_review(p["review"], True)
        wb = openpyxl.load_workbook(p["review"])
        ws = wb["Speakers"]
        col = {c.value: c.column for c in ws[1]}
        blanked = 0
        for r in range(2, ws.max_row + 1):
            if ws.cell(r, col["Role"]).value == "participant":
                ws.cell(r, col["Pseudonym or code"]).value = None
                blanked += 1
        wb.save(p["review"])
        r = prep.build()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual(r["counts"]["participants given a code"], blanked)
        self.assertEqual(r["counts"]["participants"], blanked)
        by = self.in_order(p["table"])
        self.assertEqual(sorted(by), ["COORD", "VOL"])
        # a second build gives nobody a second code
        r = prep.build()
        self.assertNotIn("participants given a code", r["counts"])
        self.assertEqual(sum(len(v) for v in self.in_order(p["table"]).values()), blanked)
        # the anonymised transcripts are named by the code alone, and the code stands bare in the text
        a = prep.apply()
        self.assertTrue(a["ok"], a["out"])
        names = sorted(n for n in os.listdir(p["anonymised"]) if n.endswith("_anon.vtt"))
        # (the interview whose speakers Zoom did not name has no participant, and keeps its plain name)
        self.assertEqual(names, sorted(["Interview_anon.vtt"] + ["%s_anon.vtt" % c for rows in by.values() for _w, c in rows]))
        text = "\n".join(open(os.path.join(p["anonymised"], n), encoding="utf-8").read() for n in names)
        self.assertIn("\nCOORD1: ", text)
        self.assertNotIn("[COORD1]", text)
        for w in PSEUDONYMS + tuple(syn.LEAKS):
            self.assertNotIn(w, text)
        self.assertEqual(sorted(os.listdir(os.path.join(p["locked"], "normalised"))),
                         [n.replace("_anon", "_norm") for n in names])

    def test_02_a_table_made_with_pseudonyms_is_given_codes_once_and_step_3_renames(self):
        p = syn.copy_of(os.path.join(self.tmp, "s"), "anonymised", quiet=True)
        prep = self.prep(p)
        before = sorted(os.listdir(p["anonymised"]))
        self.assertIn("COORD_Helena_anon.vtt", before)
        r = prep.add("Third parties", "Dorothy Pemberton", "Helena", "a mishearing of a participant")
        self.assertTrue(r["ok"], r["out"])
        # one participant with two rows that share the pseudonym, as a table built from two speaker
        # labels has it: one person, so one code (2.9.11 gave each row its own)
        import openpyxl
        wb = openpyxl.load_workbook(p["table"])
        at.append_row(wb["Participants"], {"canonical real name": "Dot Pemberton", "real-name variants": "Dot Pemberton",
                                           "pseudonym": "Helena", "interview date": "2026-09-09", "group": "COORD"})
        wb.save(p["table"])
        import time
        time.sleep(1.1)                                  # backups are named to the second
        r = prep.codes()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual(r["counts"]["participants given a code"], 4)
        self.assertEqual(r["counts"]["rows of the Participants sheet given a code"], 5)
        self.assertEqual(r["counts"]["participants with more than one row"], 1)
        self.assertEqual(r["counts"]["substitutions on other sheets changed to the code"], 1)
        t = av.Turns(p["table"], [g["code"] for g in syn.GROUPS])
        self.assertEqual({e["repl"] for e in t.table.entries if e["term"] == "Dot Pemberton"},
                         {e["repl"] for e in t.table.entries if e["term"] == "Dorothea Pemberton"})
        coded = sorted(c for _g, _w, c in participants(p["table"]))
        self.assertEqual(len(set(coded)), 4)
        # undone: the table as it was before any code was given, however often codes has been run since
        self.assertEqual(prep.codes()["counts"]["participants given a code"], 0)
        u = prep.codes(undo=True)
        self.assertTrue(u["ok"], u["out"])
        self.assertEqual(u["counts"]["participant codes in the table now"], 0)
        self.assertIn("Helena", [c for _g, _w, c in participants(p["table"])])
        r = prep.codes()
        self.assertEqual(sorted(c for _g, _w, c in participants(p["table"])), coded)
        wb = openpyxl.load_workbook(p["table"])
        ws = wb["Participants"]
        hr, header = at.find_header(ws)                  # (the second row is not part of what follows;
        ci = at.col_index(header, "canonical")           #  since 2.9.24 the sheet is in order of real name,
        dot = [r for r in range(hr + 1, ws.max_row + 1)  #  so it is found by its name, not by being last)
               if at._cell(ws.cell(r, ci + 1).value) == "Dot Pemberton"]
        self.assertEqual(len(dot), 1)
        ws.delete_rows(dot[0])
        wb.save(p["table"])
        self.assertTrue(all(isinstance(v, int) for v in r["counts"].values()))
        self.assertNotIn("Helena", r["out"])
        by = self.in_order(p["table"])
        t = av.Turns(p["table"], [g["code"] for g in syn.GROUPS])
        self.assertEqual({e["repl"] for e in t.table.entries if e["term"] == "Dorothy Pemberton"},
                         {e["repl"] for e in t.table.entries if e["term"] == "Dorothea Pemberton"})
        self.assertEqual(t.table.normal_clashes(), [])
        self.assertTrue(os.listdir(os.path.join(p["locked"], "backups")))
        a = prep.apply()
        self.assertTrue(a["ok"], a["out"])
        self.assertEqual(a["counts"]["renamed"], 4)
        names = sorted(n for n in os.listdir(p["anonymised"]) if n.endswith("_anon.vtt"))
        self.assertEqual(names, sorted("%s_anon.vtt" % c for rows in by.values() for _w, c in rows))
        text = "\n".join(open(os.path.join(p["anonymised"], n), encoding="utf-8").read() for n in names)
        for w in PSEUDONYMS:
            self.assertNotIn(w, text)
        # once: a second time changes nothing
        r = prep.codes()
        self.assertEqual((r["counts"]["participants given a code"], r["counts"]["participants who had a code already"]),
                         (0, 4))
        self.assertTrue(all(isinstance(v, int) for v in r["counts"].values()))

    def test_03_a_number_is_never_given_twice_and_a_project_without_groups_uses_P(self):
        used = defaultdict(set, {"SL": {1, 3}})
        self.assertEqual(at.next_participant_code("SL", used), "SL4")
        self.assertEqual(at.next_participant_code("SL", used), "SL5")
        self.assertEqual(at.next_participant_code("", used), "P1")
        self.assertEqual(av.source_base({"group": "SL", "pseudonym": "SL4"}), "SL4")
        self.assertEqual(av.source_base({"group": "P", "pseudonym": "P12"}), "P12")
        self.assertEqual(av.source_base({"group": "", "pseudonym": "P1"}), "P1")
        self.assertEqual(av.source_base({"group": "COORD", "pseudonym": "Helena"}), "COORD_Helena")
        p = syn.copy_of(os.path.join(self.tmp, "n"), "anonymised", quiet=True, groups=False)
        r = self.prep(p).codes()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual(sorted(c for _g, _w, c in participants_no_group(p["table"])), ["P1", "P2", "P3", "P4"])

    def test_04_a_participant_moved_to_another_group_is_given_that_groups_next_code_everywhere(self):
        """Asked on Governance, 2026-12-13: a participant given P14 whose group was then set to O
        (the interviews were named O_P14). 'codes' gives the next code of the new group, on every
        row of that participant and wherever the old code stood as a substitution, and to no one else."""
        p = syn.copy_of(os.path.join(self.tmp, "m"), "anonymised", quiet=True)
        prep = self.prep(p)
        self.assertTrue(prep.codes()["ok"])
        before = participants(p["table"])
        codes = [g["code"] for g in syn.GROUPS]
        t = av.Turns(p["table"], codes)
        old = next(e["repl"] for e in t.table.entries if e["term"] == "Dorothea Pemberton")
        was = next(g for g, _w, c in before if c == old)
        to = next(c for c in codes if c != was)
        self.assertTrue(prep.add("Third parties", "Dorothy Pemberton", old, "a mishearing of a participant")["ok"])
        import openpyxl
        wb = openpyxl.load_workbook(p["table"])
        ws = wb["Participants"]
        hr, header = at.find_header(ws)
        ci_ps, ci_gr = at.col_index(header, "pseudonym"), at.col_index(header, "group")
        rows = [r for r in range(hr + 1, ws.max_row + 1) if at._cell(ws.cell(r, ci_ps + 1).value) == old]
        self.assertEqual(len(rows), 1)
        ws.cell(rows[0], ci_gr + 1).value = to
        wb.save(p["table"])
        self.assertEqual(av.source_base({"group": to, "pseudonym": old}), "%s_%s" % (to, old))   # what he saw
        import time
        time.sleep(1.1)
        r = prep.codes()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual(r["counts"]["participants given a code"], 1)
        self.assertEqual(r["counts"]["substitutions on other sheets changed to the code"], 1)
        self.assertTrue(all(isinstance(v, int) for v in r["counts"].values()))
        after = participants(p["table"])
        top = max(int(c[len(to):]) for g, _w, c in before if g == to)
        new = "%s%d" % (to, top + 1)                     # the next number of that group, never one used
        self.assertIn(new, [c for g, _w, c in after if g == to])
        self.assertNotIn(old, [c for _g, _w, c in after])
        self.assertEqual(sorted(c for _g, _w, c in after if c != new), sorted(c for _g, _w, c in before if c != old))
        t = av.Turns(p["table"], codes)
        self.assertEqual({e["repl"] for e in t.table.entries if e["term"] in ("Dorothea Pemberton", "Dorothy Pemberton")}, {new})
        self.assertEqual(prep.codes()["counts"]["participants given a code"], 0)      # once
        a = prep.apply()
        self.assertTrue(a["ok"], a["out"])
        names = os.listdir(p["anonymised"])
        self.assertIn(new + "_anon.vtt", names)
        self.assertFalse([n for n in names if n.startswith(("%s_anon" % old, "%s_%s" % (to, old)))])


def participants_no_group(table):
    import openpyxl
    wb = openpyxl.load_workbook(table, read_only=True)
    rows = [[at._cell(v) for v in r] for r in wb["Participants"].iter_rows(values_only=True)]
    wb.close()
    h = next(i for i, r in enumerate(rows) if "participant code" in [v.lower() for v in r])
    ps = at.col_index([v.lower() for v in rows[h]], "pseudonym")
    return [("", "", r[ps]) for r in rows[h + 1:] if r[ps]]


if __name__ == "__main__":
    unittest.main()
