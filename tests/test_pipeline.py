#!/usr/bin/env python3
"""Tests on the one pipeline in app/pipeline (roadmap Phase 2).

    python -B -m unittest discover -s tests -v

Run on the synthetic study only. Needs openpyxl.
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIPE = os.path.join(ROOT, "app", "pipeline")
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, PIPE)
import make_synthetic_study as syn      # noqa: E402
import anon_table                       # noqa: E402

STRANGER = "Cordelia Quartermaine"      # an invented speaker who is not in the table


def run(script, *args):
    return subprocess.run([sys.executable, "-B", os.path.join(PIPE, script)] + list(args),
                          capture_output=True, text=True)


def participants(table):
    import openpyxl
    wb = openpyxl.load_workbook(table, data_only=True)
    ws = wb["Participants"]
    rows = [[("" if v is None else str(v)) for v in r] for r in ws.iter_rows(values_only=True)]
    wb.close()
    hdr = next(i for i, r in enumerate(rows) if r and r[0] == "Participant code")
    return [dict(zip(rows[hdr], r)) for r in rows[hdr + 1:] if any(r)]


class OneCopy(unittest.TestCase):
    def test_pipeline_scripts_exist_once_outside_upstream(self):
        for name in ("anon_table.py", "anonymise_vtt.py", "nvivo_build.py"):
            found = [p for p in glob.glob(os.path.join(ROOT, "**", name), recursive=True)
                     if os.sep + "upstream" + os.sep not in p and os.sep + "scratch" + os.sep not in p]
            self.assertEqual(found, [os.path.join(PIPE, name)])

    def test_no_built_in_participant_groups(self):
        # docs/DESIGN.md section 8: GenIFER's four cohorts are not built in
        for name in ("anon_table.py", "anonymise_vtt.py"):
            with open(os.path.join(PIPE, name), encoding="utf-8") as f:
                src = f.read()
            for word in ("COHORTS", '"PST"', '"BT"', '"MT"', '"ITE"', "_cohorts.json", "GenIFER"):
                self.assertNotIn(word, src, "%s in %s" % (word, name))

    def test_scripts_are_ascii(self):
        for path in glob.glob(os.path.join(PIPE, "*.py")):
            with open(path, "rb") as f:
                f.read().decode("ascii")


class InterviewDate(unittest.TestCase):
    def test_zoom_name_gives_a_gmt_date(self):
        self.assertEqual(anon_table.interview_date("GMT20261117-012345_Recording.transcript.vtt"),
                         "2026-11-17 (GMT, from filename)")

    def test_other_name_with_a_date(self):
        self.assertEqual(anon_table.interview_date("MC20260309_Recording.transcript.vtt"),
                         "2026-03-09 (from filename)")

    def test_no_date_two_dates_or_nonsense(self):
        self.assertEqual(anon_table.interview_date("interview-one.vtt"), "")
        self.assertEqual(anon_table.interview_date("GMT20261117-1.vtt; GMT20261118-1.vtt"), "")
        self.assertEqual(anon_table.interview_date("X20261399.vtt"), "")
        self.assertEqual(anon_table.interview_date(""), "")

    def test_same_date_in_two_files_is_one_date(self):
        self.assertEqual(anon_table.interview_date("GMT20261117-010000_a.vtt; GMT20261117-020000_b.vtt"),
                         "2026-11-17 (GMT, from filename)")


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-pipeline-")
        cls.p = syn.build(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_interview_dates_are_in_the_table(self):
        rows = participants(self.p["table"])
        self.assertEqual(len(rows), 4)
        dates = sorted(r["Interview date"] for r in rows)
        self.assertEqual(dates, ["2026-03-02 (GMT, from filename)", "2026-03-05 (GMT, from filename)",
                                 "2026-03-09 (from filename)", "2026-03-12 (GMT, from filename)"])

    def test_table_has_the_projects_groups_and_no_cohort(self):
        rows = participants(self.p["table"])
        self.assertNotIn("Cohort", rows[0])
        self.assertEqual(sorted(r["Group"] for r in rows), ["COORD", "COORD", "VOL", "VOL"])

    def test_building_again_changes_nothing(self):
        before = participants(self.p["table"])
        r = run("anon_table.py", "build", "--table", self.p["table"], "--review", self.p["review"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(participants(self.p["table"]), before)

    def test_a_date_already_in_the_table_is_never_changed(self):
        import openpyxl
        work = os.path.join(self.tmp, "date")
        os.makedirs(work)
        table, review = (shutil.copy(self.p[k], work) for k in ("table", "review"))
        wb = openpyxl.load_workbook(table)
        ws = wb["Participants"]
        hdr = [c.value for c in ws[1]]
        col = hdr.index("Interview date") + 1
        ws.cell(2, col).value = "entered by hand"
        ws.cell(3, col).value = None
        wb.save(table)
        r = run("anon_table.py", "build", "--table", table, "--review", review)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("interview dates added", r.stdout)
        dates = [x["Interview date"] for x in participants(table)]
        self.assertEqual(dates[0], "entered by hand")
        self.assertRegex(dates[1], r"^2026-03-\d\d \(")

    def stranger_study(self, name):
        """A copy of the raw folder with one more transcript, whose speaker is not in the table."""
        raw = os.path.join(self.tmp, name, "raw")
        shutil.copytree(self.p["raw"], raw)
        syn.write_vtt(os.path.join(raw, "GMT20260320-040000_Recording.transcript.vtt"),
                      syn.timed([(syn.R1, "Thanks for joining."), (STRANGER, "Glad to be here."),
                                 (syn.R1, "Shall we start?"), (STRANGER, "Yes.")]))
        return raw, os.path.join(self.tmp, name, "anonymised"), os.path.join(self.tmp, name, "audit")

    def test_unknown_speaker_stops_that_transcript_only(self):
        raw, out, audit = self.stranger_study("some")
        r = run("anonymise_vtt.py", raw, "--table", self.p["table"], "--out", out, "--audit", audit)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(glob.glob(os.path.join(out, "*_anon.vtt"))), 4)
        self.assertIn("1 TRANSCRIPT(S) WERE NOT ANONYMISED", r.stdout)

    def test_nothing_written_is_reported_as_failure(self):
        raw, out, audit = self.stranger_study("none")
        r = run("anonymise_vtt.py", raw, "--table", self.p["table"], "--out", out, "--audit", audit,
                "--pattern", "GMT20260320*.vtt")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(glob.glob(os.path.join(out, "*_anon.vtt")), [])

    def test_console_never_names_a_speaker(self):
        raw, out, audit = self.stranger_study("quiet")
        r = run("anonymise_vtt.py", raw, "--table", self.p["table"], "--out", out, "--audit", audit)
        said = r.stdout + r.stderr
        # file names and folders may be shown on the researcher's screen; names of people may not
        shown = ("GMT2026", "MC2026", "_Recording", "Qualcite-locked")
        for name in ("Quartermaine", "Cordelia") + tuple(x for x in syn.LEAKS if x not in shown):
            self.assertNotIn(name, said)


CORIN_A, CORIN_B, THIRD = "Corin Abernethy", "corin.vt", "Ottoline Fairweather"   # invented
CORIN_B_FULL = "Corin Vasquez-Thorne"


class NamesInTheTable(unittest.TestCase):
    """Build and the table check on an invented study of its own: two participants with the
    same first name (one under a user name), and a third who names one of them."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-names-")
        self.raw = os.path.join(self.tmp, "raw")
        os.makedirs(self.raw)
        self.table = os.path.join(self.tmp, "Anonymisation_Table.xlsx")
        self.review = os.path.join(self.tmp, "Anonymisation_Review.xlsx")
        talk = lambda who: [(syn.R1, "Thanks for joining, Corin."), (who, "Glad to be here."),
                            (syn.R1, "Where do you garden?"), (who, "Mostly at the far beds, and I like it there."),
                            (syn.R1, "And the others?"), (who, "They come on the weekend, most of them do.")]
        syn.write_vtt(os.path.join(self.raw, "GMT20260401-010000_Recording.transcript.vtt"), syn.timed(talk(CORIN_A)))
        syn.write_vtt(os.path.join(self.raw, "GMT20260402-010000_Recording.transcript.vtt"), syn.timed(talk(CORIN_B)))
        syn.write_vtt(os.path.join(self.raw, "GMT20260403-010000_Recording.transcript.vtt"), syn.timed(
            [(syn.R1, "Thanks for joining."), (THIRD, "Glad to be here. I heard about it from Corin."),
             (syn.R1, "Where do you garden?"), (THIRD, "Mostly at the near beds, and I like it there."),
             (syn.R1, "And the others?"), (THIRD, "They come on the weekend, most of them do.")]))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def scan(self):
        r = run("anon_table.py", "scan", self.raw, "--table", self.table, "--review", self.review)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def build(self, **cells):
        """Fill in the Speakers sheet and build. cells: column name -> {speaker label: value}."""
        import openpyxl
        wb = openpyxl.load_workbook(self.review)
        ws = wb["Speakers"]
        hdr = [c.value for c in ws[1]]
        pseud = {CORIN_A: "Agnes", CORIN_B: "Julian", THIRD: "Sylvia"}
        for r in range(2, ws.max_row + 1):
            label = ws.cell(r, 1).value
            ws.cell(r, hdr.index("Role") + 1).value = "participant" if label in pseud else "researcher"
            if label in pseud:
                ws.cell(r, hdr.index("Pseudonym or code") + 1).value = pseud[label]
            for col, by_label in cells.items():
                if label in by_label:
                    ws.cell(r, hdr.index(col) + 1).value = by_label[label]
        wb.save(self.review)
        r = run("anon_table.py", "build", "--table", self.table, "--review", self.review)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def candidates(self):
        import openpyxl
        self.scan()
        wb = openpyxl.load_workbook(self.review, data_only=True)
        terms = [str(r[0]) for r in wb["Candidates"].iter_rows(min_row=2, values_only=True) if r[0]]
        wb.close()
        return terms

    def apply(self):
        out, audit = os.path.join(self.tmp, "anonymised"), os.path.join(self.tmp, "audit")
        r = run("anonymise_vtt.py", self.raw, "--table", self.table, "--out", out, "--audit", audit)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        texts = {}
        for f in sorted(glob.glob(os.path.join(out, "*_anon.vtt"))):
            with open(f, encoding="utf-8") as fh:
                texts[os.path.basename(f)[:11]] = fh.read()
        return r.stdout, texts

    # -- "Same person as" filled in after the participant is in the table
    def test_a_full_name_given_later_reaches_the_table(self):
        for codes in ({}, {CORIN_B: "CV"}):
            with self.subTest(code=bool(codes)):
                self.setUp()
                self.scan()
                self.build(**{"Participant code": codes})
                said = self.build(**{"Participant code": codes, "Same person as": {CORIN_B: CORIN_B_FULL}})
                self.assertIn("participant full names filled in", said)
                rows = participants(self.table)
                self.assertEqual(len(rows), 3, "a second row was added for the same person")
                row = next(r for r in rows if r["Pseudonym (first name)"] == "Julian")
                self.assertEqual(row["Canonical real name"], CORIN_B_FULL)
                self.assertIn(CORIN_B, row["Real-name variants in transcripts (';'-separated)"])
                self.tearDown()

    def test_first_name_leaves_the_candidates_once_the_full_name_is_given(self):
        import openpyxl
        self.scan()
        self.build()
        # take the other Corin out, so that only the user name stands for this first name
        wb = openpyxl.load_workbook(self.table)
        ws = wb["Participants"]
        for r in range(2, ws.max_row + 1):
            if ws.cell(r, 4).value == "Agnes":
                ws.delete_rows(r)
                break
        wb.save(self.table)
        self.assertIn("Corin", self.candidates())
        self.build(**{"Same person as": {CORIN_B: CORIN_B_FULL}})
        self.assertNotIn("Corin", self.candidates())

    def test_a_name_already_in_the_table_is_never_replaced(self):
        import openpyxl
        self.scan()
        self.build(**{"Same person as": {CORIN_B: CORIN_B_FULL}})
        said = self.build(**{"Same person as": {CORIN_B: "Corin Somebody-Else"}})
        self.assertIn("participant full names that differ (table kept)", said)
        row = next(r for r in participants(self.table) if r["Pseudonym (first name)"] == "Julian")
        self.assertEqual(row["Canonical real name"], CORIN_B_FULL)

    def test_building_twice_is_the_same_as_building_once(self):
        self.scan()
        self.build(**{"Same person as": {CORIN_B: CORIN_B_FULL}})
        before = participants(self.table)
        said = self.build(**{"Same person as": {CORIN_B: CORIN_B_FULL}})
        self.assertNotIn("filled in", said)
        self.assertEqual(participants(self.table), before)

    # -- a name written surname first
    def test_surname_first_is_read_in_spoken_order(self):
        self.assertEqual(anon_table.first_name("Vasquez-Thorne, Corin"), "Corin")
        self.assertEqual(anon_table.first_name("Dr Corin Vasquez-Thorne"), "Corin")
        self.assertEqual(anon_table.first_name("Corin Vasquez-Thorne, PhD"), "Corin")
        self.assertEqual(anon_table.natural_order("Abernethy, Corin, and others"), "Abernethy, Corin, and others")
        self.scan()
        self.build(**{"Same person as": {CORIN_B: "Vasquez-Thorne, Corin"}})
        t = anon_table.Table(self.table)
        mine = {e["term"]: e for e in t.entries if e["repl"] == "Julian"}
        self.assertIn("Corin Vasquez-Thorne", mine)
        self.assertTrue(mine["Corin"]["derived"])

    # -- the table check
    def test_a_first_name_shared_by_participants_is_not_a_conflict(self):
        self.scan()
        said = self.build(**{"Same person as": {CORIN_B: CORIN_B_FULL}})
        self.assertIn(" 0 conflict(s)", said)
        self.assertIn("1 name(s) shared by participants (resolved by transcript)", said)
        with open(os.path.join(self.tmp, "audit", "table_check.md"), encoding="utf-8") as f:
            check = f.read()
        shared = check.split("## Names shared by participants, resolved by transcript")[1].split("\n## ")[0]
        self.assertIn("**corin**", shared)
        self.assertNotIn("**corin**", check.split("## Shared first names")[0])

    def test_a_participant_and_someone_else_with_one_name_is_still_a_conflict(self):
        self.scan()
        self.build(**{"Same person as": {CORIN_B: CORIN_B_FULL}})
        import openpyxl
        wb = openpyxl.load_workbook(self.table)
        ws = wb.create_sheet("Third parties")
        ws.append(["Name in transcripts", "Form", "Substitution"])
        ws.append(["Corin", "a neighbour, not a participant", "[neighbour A]"])
        wb.save(self.table)
        r = run("anon_table.py", "check", "--table", self.table)
        self.assertIn(" 1 conflict(s)", r.stdout)
        self.assertIn(" 0 name(s) shared by participants", r.stdout)

    def test_each_transcript_gets_its_own_participants_pseudonym(self):
        self.scan()
        self.build(**{"Same person as": {CORIN_B: CORIN_B_FULL}})
        said, texts = self.apply()
        self.assertEqual(len(texts), 3)
        a, b, c = (texts[k] for k in sorted(texts))
        self.assertIn("Thanks for joining, Agnes.", a)
        self.assertIn("Thanks for joining, Julian.", b)
        self.assertNotIn("Corin", a + b + c)
        # in the third transcript the name is neither's own: the first listed is used, and it is counted
        self.assertIn("I heard about it from Agnes.", c)
        self.assertRegex(said, r"(?m)^Substitutions \d+, ambiguous 1,")


if __name__ == "__main__":
    unittest.main()
