#!/usr/bin/env python3
"""Tests on step 10 of the build of version 3 (docs/DESIGN-history.md section 16, "Step 10 as built"):
a study built again as a NEW project from an older project's locked store, with its table
kept, and the thinning of the table's backups.

    python -B -m unittest tests.test_carry -v

The older study is the synthetic one, given the shape of a real table that has been worked
on: participants changed over to codes, two rows for one participant, a row limited to its
cues, a sheet of normal forms, the four columns of 2.9.1, several hundred rows, a run behind
it, a row of the model's removed and the rest reviewed. Every name in it is invented. The
model is the scripted stand-in. Needs openpyxl.
"""
import datetime
import json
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
import anon_table as at                 # noqa: E402
import draft                            # noqa: E402
import model                            # noqa: E402
import modelserver                      # noqa: E402
import qualcite                         # noqa: E402
from study import Study                 # noqa: E402
from test_run import Env, MISHEARD, STAND_IN, config_at    # noqa: E402

OLD = "_2026-12-09_v2"
PADDING = 320


def cells(table):
    """Every cell of every sheet, as text: {sheet: [[...], ...]} with empty rows left out."""
    import openpyxl
    wb = openpyxl.load_workbook(table, read_only=True)
    out = {}
    for ws in wb.worksheets:
        rows = [[at._cell(v) for v in r] for r in ws.iter_rows(values_only=True)]
        out[ws.title] = [[v for v in r] for r in rows if any(r)]
    wb.close()
    return out


def strip(rows):
    return [[v for v in r if v] for r in rows]


def codes_in(table):
    import openpyxl
    wb = openpyxl.load_workbook(table)
    used = at.participant_codes_used(wb["Participants"])
    return sorted("%s%d" % (k, n) for k, ns in used.items() for n in ns)


class BuiltAgain(unittest.TestCase):
    """One older study and the new project made from it, in order."""

    @classmethod
    def setUpClass(cls):
        import openpyxl
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-carry-")
        cls.p = p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True, hard=True, long=True)
        cls.before = list(modelserver.BEFORE)
        modelserver.BEFORE[:] = [STAND_IN]
        cls.old_machine = qualcite.DESK.machine_file
        qualcite.DESK.machine_file = p["machine"]
        qualcite.DESK.__init__(p["machine"])
        cls.cfg = config_at(os.path.dirname(p["machine"]))
        cls.env = Env(QUALCITE_FAKE_SERVER_LOG=os.path.join(cls.tmp, "started.jsonl"),
                      QUALCITE_FAKE_SERVER_MISHEARINGS=json.dumps(MISHEARD))
        cls.env.__enter__()
        machine = model.Machine(p["machine"])
        prep = model.Prepare(model.Project(p["root"]), machine)
        # -- the older table, as a real one stands after some weeks of work
        assert prep.codes()["ok"]
        wb = openpyxl.load_workbook(p["table"])
        ws = wb["Participants"]
        hr, header = at.find_header(ws)
        first = [ws.cell(hr + 1, c + 1).value for c in range(len(header))]
        ci = {k: at.col_index(header, k) for k in ("participant code", "canonical", "real-name variants")}
        second = list(first)
        second[ci["participant code"]] = None
        second[ci["canonical"]] = "%s (second device)" % first[ci["canonical"]]
        second[ci["real-name variants"]] = "Zz Second Device Label"
        ws.append(second)                                   # one participant, two rows, one code
        wb.save(p["table"])
        r = prep.add_many([{"sheet": "Third parties", "term": "Zzqx Person %03d" % n,
                            "substitution": "[third party %d]" % (500 + n), "normal": "", "only": "",
                            "form": "padding", "source": "researcher"} for n in range(PADDING)])
        assert r["ok"] and r["counts"]["rows added"] == PADDING, r
        assert prep.add("Normal forms", "Kestrel Programme", "", "a term to keep right", normal="Kestrel Programme")["ok"]
        cls.st_old = Study(p["root"])
        r = qualcite.run_now(cls.st_old)
        assert r["ok"], r
        prep = model.Prepare(model.Project(p["root"]), machine)
        row = next(x for x in prep.table_object().model_rows() if x["term"] == "Wattle Brooke")
        assert prep.remove_row(row["sheet"], row["term"])["ok"]
        draft.removed(p["locked"], row["term"], row["normal"])
        assert prep.review_row(everything=True)["ok"]
        cls.old_cells = cells(p["table"])
        cls.old_codes = codes_in(p["table"])
        r = qualcite.run_now(Study(p["root"]))              # the older project as it finally stood
        assert r["ok"], r
        cls.old_cells = cells(p["table"])
        cls.old_names = sorted(n for n in os.listdir(p["anonymised"]) if n.endswith("_anon.vtt"))
        cls.old_backups = len(os.listdir(os.path.join(p["locked"], "backups")))
        # -- the older project and its store are renamed with a date, and a new project takes the name
        cls.old_locked, cls.old_root = p["locked"] + OLD, p["root"] + OLD
        os.rename(p["locked"], cls.old_locked)
        os.rename(p["root"], cls.old_root)
        cls.project, cls.locked = model.create_project(p["root"], syn.PROJECT, syn.GROUPS, machine, p["onedrive"])
        cls.results = {}

    @classmethod
    def tearDownClass(cls):
        cls.env.__exit__()
        modelserver.BEFORE[:] = cls.before
        qualcite.DESK.__init__(cls.old_machine)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def prep(self):
        return model.Prepare(model.Project(self.p["root"]), model.Machine(self.p["machine"]))

    def test_01_what_is_brought_and_what_is_left(self):
        with self.assertRaises(model.ModelError):
            model.carry(self.prep(), os.path.join(self.tmp, "study"))          # not a locked store
        r = model.carry(self.prep(), self.old_locked)
        c = r["counts"]
        self.assertTrue(r["ok"], c)
        self.assertEqual((c["raw transcripts copied"], c["table copied"], c["review workbook copied"]), (7, 1, 1))
        self.assertEqual(c["audio files moved"], 7)
        self.assertGreater(c["files of the model's reading copied"], 7)
        L, O = self.locked, self.old_locked
        self.assertEqual(len(os.listdir(os.path.join(O, "raw"))), 7)           # the older store keeps its own
        self.assertTrue(os.path.isfile(os.path.join(O, model.TABLE_NAME)))
        self.assertEqual(len(os.listdir(os.path.join(O, "backups"))), self.old_backups)
        self.assertEqual(os.listdir(os.path.join(O, "audio")), [])
        for made in ("audit", "restore", "normalised", "tidied", "twin", "web", "nvivo", "backups", "run"):
            self.assertEqual([f for f in os.listdir(os.path.join(L, made))] if os.path.isdir(os.path.join(L, made)) else [],
                             [], made)
        self.assertEqual(cells(os.path.join(L, model.TABLE_NAME)), self.old_cells)
        # what crossed to the project folder is numbers
        rec = [f for f in os.listdir(os.path.join(self.p["root"], "records")) if f.endswith("_carry.json")]
        d = json.load(open(os.path.join(self.p["root"], "records", rec[0]), encoding="utf-8"))
        self.assertEqual(sorted(d), ["counts", "ok", "step", "when"])
        self.assertTrue(all(isinstance(v, int) for v in d["counts"].values()))
        with self.assertRaises(model.ModelError):                              # never a second time over a table
            model.carry(self.prep(), self.old_locked)

    def test_02_the_scan_asks_about_nothing_again(self):
        r = self.prep().scan()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual(r["counts"]["transcripts"], 7)
        self.assertEqual(r["counts"]["speaker labels still to decide"], 0)
        self.assertEqual(r["counts"]["candidates still to decide"], 0)

    def test_03_build_loses_nothing_adds_nothing_and_gives_nobody_a_second_code(self):
        r = self.prep().build()
        self.assertTrue(r["ok"], r["out"])
        for k in ("participants", "participants given a code", "researchers", "replacements", "third parties",
                  "retained verbatim", "speakers undecided", "candidates undecided"):
            self.assertNotIn(k, r["counts"], k)
        now = cells(os.path.join(self.locked, model.TABLE_NAME))
        self.assertEqual(sorted(now), sorted(self.old_cells))
        for sheet in now:
            self.assertEqual(strip(now[sheet]), strip(self.old_cells[sheet]), sheet)
        self.assertEqual(codes_in(os.path.join(self.locked, model.TABLE_NAME)), self.old_codes)
        self.assertGreater(sum(len(v) for v in now.values()), PADDING)

    def test_04_the_run_goes_end_to_end_and_the_model_reads_nothing_twice(self):
        r = self.results["run"] = qualcite.run_now(Study(self.p["root"]))
        self.assertTrue(r["ok"], r)
        m = r["parts"]["mishearings"]
        self.assertEqual(m["transcripts read before (not read again)"], m["transcripts"])
        self.assertEqual(m.get("into your table: rows added", 0), 0)
        self.assertEqual(r["parts"]["twins"]["transcripts"], 7)
        self.assertTrue(os.path.isfile(os.path.join(self.locked, "web", "index.html")))

    def test_05_a_row_removed_in_the_older_project_is_not_made_again_and_the_limit_still_fits(self):
        rows = {x["term"]: x for x in self.prep().table_object().model_rows(unreviewed_only=False)}
        self.assertEqual(set(rows), {"Walter Brook", "Heather"})
        self.assertTrue(all(x["reviewed"] for x in rows.values()))
        self.assertEqual(len(rows["Heather"]["only"]), 1)                       # file#cue: the same file, the same cue
        twins = os.path.join(self.p["root"], "work", "twin")
        text = "\n".join(open(os.path.join(twins, f), encoding="utf-8").read() for f in os.listdir(twins))
        for leak in ("Walter Brook", "Wattlebrook", "Heather", "Quillfeather"):
            self.assertNotIn(leak, text)
        self.assertEqual(self.results["run"]["report"].get("possible leftovers", 0), 0)

    def test_06_the_interviews_have_the_names_they_had_and_nothing_real_is_in_the_project_folder(self):
        names = sorted(n for n in os.listdir(self.p["anonymised"]) if n.endswith("_anon.vtt"))
        self.assertEqual(names, self.old_names)
        leaks = syn.LEAKS + syn.LONG_LEAKS + ["Leopold", "Marchetti", "Walter Brook", "Heather"]
        # ("Wattle Brooke" stands: its row was removed in the older project, and it is not made again)
        for d, _dirs, files in os.walk(self.p["root"]):
            for f in files:
                with open(os.path.join(d, f), "rb") as fh:
                    text = fh.read().decode("utf-8", "replace")
                for leak in leaks:
                    self.assertNotIn(leak, text, "%s in %s" % (leak, os.path.join(d, f)))

    def test_07_without_the_review_workbook_what_was_ignored_would_be_asked_again(self):
        machine = model.Machine(self.p["machine"])
        root = os.path.join(self.tmp, "study", "research", "Table-only")
        project, locked = model.create_project(root, "Table-only", syn.GROUPS, machine, self.p["onedrive"])
        prep = model.Prepare(project, machine)
        self.assertTrue(model.carry(prep, self.old_locked)["ok"])
        os.remove(prep.review)
        r = prep.scan()
        self.assertTrue(r["ok"], r["out"])
        # the table knows every speaker but the two labels that name nobody ('generic' is in the workbook alone)
        self.assertEqual(r["counts"]["speaker labels still to decide"], 2)
        self.assertGreater(r["counts"]["candidates still to decide"], 0)        # 'ignore' is in the workbook alone


class Backups(unittest.TestCase):
    def test_older_backups_are_moved_to_the_archive_and_none_is_deleted(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-backups-")
        try:
            b = os.path.join(tmp, "backups")
            os.makedirs(b)
            today = datetime.date(2026, 12, 9)
            names = []
            for days, times in ((0, 5), (3, 4), (7, 3), (8, 6), (40, 5), (41, 1), (120, 4), (125, 2), (200, 3)):
                day = today - datetime.timedelta(days=days)
                for i in range(times):
                    for stem in ("Anonymisation_Table", "Anonymisation_Review")[:1 if days == 41 else 2]:
                        names.append("%s.%s-%02d0000.xlsx" % (stem, day.strftime("%Y%m%d"), 9 + i))
            names.append("Anonymisation_Table.before-undo-20260101-090000.xlsx")
            names.append("desktop.ini")
            for n in names:
                open(os.path.join(b, n), "w").close()
            c = model.thin_backups(tmp, today)
            kept = set(os.listdir(b)) - {"archive"}
            moved = set(os.listdir(os.path.join(b, "archive")))
            self.assertEqual(kept | moved, set(names))                          # nothing is gone
            self.assertFalse(kept & moved)
            table = sorted(n for n in kept if n.startswith("Anonymisation_Table.2"))
            # last 7 days: all 12; days 8, 40, 41: the last of each; 120 and 125 days are one month
            # (August 2026), 200 another (May): the last of each
            self.assertEqual(len(table), 5 + 4 + 3 + 1 + 1 + 1 + 1 + 1)
            self.assertIn("Anonymisation_Table.%s-140000.xlsx" % (today - datetime.timedelta(days=8)).strftime("%Y%m%d"), kept)
            self.assertIn("Anonymisation_Table.before-undo-20260101-090000.xlsx", kept)
            self.assertIn("desktop.ini", kept)
            self.assertEqual(c["backups kept"], len(kept) - 2)
            self.assertEqual(c["backups moved to the archive"], len(moved))
            self.assertEqual(model.thin_backups(tmp, today)["backups moved to the archive"], 0)     # and again: nothing
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
