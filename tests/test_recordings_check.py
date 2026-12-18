#!/usr/bin/env python3
"""Tests on tools/recordings_check.py (2.9.30; asked on Governance, 2026-12-13: 36 videos
and 32 transcripts, which videos have no transcript?). The invented study only.

    python -B -m unittest tests.test_recordings_check
"""
import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(ROOT, "app"), os.path.join(ROOT, "app", "pipeline"), os.path.join(ROOT, "tools")):
    if d not in sys.path:
        sys.path.insert(0, d)
import make_synthetic_study as syn      # noqa: E402
import media                            # noqa: E402
import model                            # noqa: E402
import recordings_check as rc           # noqa: E402


class RecordingsCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-recs-")
        self.p = syn.copy_of(os.path.join(self.tmp, "s"), "anonymised", quiet=True)
        self.L = self.p["locked"]

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, sub, name):
        with open(os.path.join(self.L, sub, name), "wb") as f:
            f.write(b"0")

    def test_it_says_which_recordings_go_with_no_transcript_and_which_are_second_ones(self):
        counts, loose, many, none = rc.check(self.L)
        self.assertEqual((counts["transcripts (.vtt in raw)"], counts["recordings: audio"], len(loose), len(many), len(none)),
                         (4, 4, 0, 0, 0))
        self.put("recordings", "GMT20260302-010512_Recording_1920x1080.mp4")      # the video of an interview that has audio
        self.put("recordings", "GMT20260302-010512_Recording_gallery_1280x720.mp4")   # Zoom's second view of the same
        self.put("recordings", "GMT20260401-000000_Recording_640x360.mp4")        # a meeting with no transcript
        os.remove(os.path.join(self.L, "audio", "MC20260309_Recording.m4a"))
        counts, loose, many, none = rc.check(self.L)
        self.assertEqual(loose, ["recordings/GMT20260401-000000_Recording_640x360.mp4"])
        self.assertEqual(none, ["MC20260309_Recording.transcript.vtt"])
        self.assertEqual(len(many), 1)
        vtt, hits = many[0]
        self.assertEqual(vtt, "GMT20260302-010512_Recording.transcript.vtt")
        self.assertEqual(len(hits), 3)
        self.assertEqual(counts["recordings: video"], 3)
        self.assertEqual(counts["recordings that go with no transcript"], 1)
        self.assertEqual(counts["recordings beyond the first, for those transcripts"], 2)
        # the one marked as played is the one the site plays
        project = model.Project(self.p["root"])
        media.build_record(project, self.L)
        played = set(model.read_json(os.path.join(self.L, "audit", media.RECORD))["sources"].values())
        self.assertIn(hits[0], played)
        self.assertTrue(hits[0].startswith("recordings/"))                         # a video before the audio

    def test_the_counts_come_first_and_hold_no_file_name(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = rc.main([self.p["root"], "--machine", self.p["machine"]])
        self.assertEqual(code, 0)
        top = out.getvalue().split("BELOW: FILE NAMES")[0]
        self.assertIn("transcripts (.vtt in raw)", top)
        self.assertNotIn("GMT", top)
        self.assertNotIn(".vtt\n", top)


if __name__ == "__main__":
    unittest.main()
