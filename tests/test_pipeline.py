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
                     if not any(os.sep + kept + os.sep in p for kept in ("upstream", "scratch", "dist"))]   # dist: the
            # production copy tools/make_release.py builds (4.0.2), git-ignored; it failed this check once built
            self.assertEqual(found, [os.path.join(PIPE, name)])

    def test_no_built_in_participant_groups(self):
        # docs/DESIGN-history.md section 8: GenIFER's four cohorts are not built in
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
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)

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


class SpeakerOnItsOwnLine(unittest.TestCase):
    """Transcripts where the speaker is the line immediately below the timing (0.15.1)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qc-lines-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name, turns, arrow=True, colon=False):
        out = ["WEBVTT", ""]
        for i, (who, words) in enumerate(turns):
            out.append(str(i + 1))
            out.append("00:00:%02d.080 --> 00:00:%02d.900" % (i, i) if arrow else "00:00:%02d.080" % i)
            out += ["%s: %s" % (who, words)] if colon else ([who, words] if who else [words])
            out.append("")
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(out))
        return path

    TURNS = [("Speaker1", "Good"), ("Speaker2", "we're recording. And can I ask you: who are you?"),
             ("Speaker1", "Yes. I lead a school."), ("", "And I have for ten years."),
             ("Speaker2", "Thank you."), ("Speaker1", "My pleasure.")]

    def test_each_different_line_below_the_timing_is_a_speaker(self):
        cues = anon_table.read_vtt(self.write("a.vtt", self.TURNS))
        self.assertEqual([c["speaker"] for c in cues],
                         ["Speaker1", "Speaker2", "Speaker1", "Speaker1", "Speaker2", "Speaker1"])
        self.assertEqual(cues[0]["text"], "Good")
        self.assertEqual(cues[1]["text"], "we're recording. And can I ask you: who are you?")
        self.assertEqual(cues[3]["text"], "And I have for ten years.")

    def test_who_speaks_first_makes_no_difference(self):
        swapped = [("Speaker2" if w == "Speaker1" else "Speaker1" if w else "", t) for w, t in self.TURNS]
        a = anon_table.read_vtt(self.write("a.vtt", self.TURNS))
        b = anon_table.read_vtt(self.write("b.vtt", swapped))
        self.assertEqual({c["speaker"] for c in a}, {c["speaker"] for c in b})
        self.assertEqual([c["text"] for c in a], [c["text"] for c in b])

    def test_names_as_speakers_and_the_start_time_alone(self):
        turns = [(syn.R1 if w == "Speaker2" else "Vesna Okonkwo-Hale" if w else "", t) for w, t in self.TURNS]
        cues = anon_table.read_vtt(self.write("a.vtt", turns, arrow=False))
        self.assertEqual(len(cues), 6)
        self.assertEqual({c["speaker"] for c in cues}, {syn.R1, "Vesna Okonkwo-Hale"})
        self.assertEqual(cues[0]["end"], cues[1]["start"])
        self.assertEqual(cues[-1]["end"], cues[-1]["start"])

    def test_zooms_own_layout_is_read_as_before(self):
        turns = [(w or "Speaker1", t) for w, t in self.TURNS]
        cues = anon_table.read_vtt(self.write("a.vtt", turns, colon=True))
        self.assertEqual([c["speaker"] for c in cues],
                         ["Speaker1", "Speaker2", "Speaker1", "Speaker1", "Speaker2", "Speaker1"])
        self.assertEqual(cues[1]["text"], "we're recording. And can I ask you: who are you?")

    def test_wrapped_text_in_zooms_layout_is_not_a_speaker(self):
        path = os.path.join(self.tmp, "w.vtt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("WEBVTT\n\n" + "\n\n".join(
                "%d\n00:00:%02d.000 --> 00:00:%02d.900\n%s: line one of what was said,\nand line two of it %d."
                % (i + 1, i, i, ("Ana Bell", "Col Dow")[i % 2], i) for i in range(8)) + "\n")
        cues = anon_table.read_vtt(path)
        self.assertEqual({c["speaker"] for c in cues}, {"Ana Bell", "Col Dow"})

    def test_written_out_in_zooms_layout(self):
        cues = anon_table.read_vtt(self.write("a.vtt", self.TURNS, arrow=False))
        out = os.path.join(self.tmp, "o.vtt")
        anon_table.write_vtt(out, cues)
        again = anon_table.read_vtt(out)
        self.assertEqual([(c["speaker"], c["text"], c["start"]) for c in cues],
                         [(c["speaker"], c["text"], c["start"]) for c in again])


if __name__ == "__main__":
    unittest.main()
