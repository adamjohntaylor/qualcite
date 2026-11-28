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


if __name__ == "__main__":
    unittest.main()
