#!/usr/bin/env python3
"""Tests on tools/word_to_vtt.py, both jobs. Job B (2.9.29; asked for on Governance,
2026-12-13: a second interview that exists as a Word transcript and an audio file, with no
Zoom .vtt): a Word transcript to a .vtt; the Word file here is invented, in the layout of
Word's Transcribe; with --keep-names and --all (2.9.32) the labels the researcher gave
the speakers in Word stand as their names, and every Word transcript in raw is converted
in one go. Job A (2.9.31): an audio file for each video that has no transcript, with a
stand-in for the program ffmpeg. The help the tool prints names all three commands (2.9.33).

    python -B -m unittest tests.test_word_to_vtt
"""
import io
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(ROOT, "app"), os.path.join(ROOT, "app", "pipeline"), os.path.join(ROOT, "tools")):
    if d not in sys.path:
        sys.path.insert(0, d)
import anon_table as at                 # noqa: E402
import media                            # noqa: E402
import word_to_vtt as w2v               # noqa: E402

PARAS = ["Audio file", "Second_Interview.transcript.mp3", "", "Transcript",
         "00:00:00 Speaker 1", "Is it all right to record this?",
         "00:00:05 Speaker 1", "Thank you.",
         "00:00:05 Speaker 1", "Go ahead.",
         "00:00:06 Speaker 2", "It began at 10:30 on a Tuesday.", "We met in the hall.",
         "00:00:08 Speaker 1", "",
         "01:02:03 Speaker 2", "10:30 was early for us."]


def docx(path, paras):
    body = "".join('<w:p><w:r><w:t xml:space="preserve">%s</w:t></w:r></w:p>' % p for p in paras)
    xml = ('<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
           'wordprocessingml/2006/main"><w:body>%s</w:body></w:document>' % body)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


class WordToVtt(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-word-")
        self.docx = os.path.join(self.tmp, "Second_Interview.transcript.docx")
        self.vtt = os.path.join(self.tmp, "Second_Interview.transcript.vtt")
        docx(self.docx, PARAS)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_it(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = w2v.main([self.docx] + list(args))
        return code, out.getvalue()

    def test_1_without_names_nothing_is_written_and_the_labels_are_listed(self):
        code, said = self.run_it()
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(self.vtt))
        self.assertIn("Speaker 1", said)
        self.assertIn("Speaker 2", said)
        code, said = self.run_it("--speaker", "Speaker 1=Miriam Halloran")
        self.assertEqual(code, 2)
        self.assertNotIn("    Speaker 1", said)
        self.assertFalse(os.path.exists(self.vtt))

    def test_2_the_vtt_is_one_qualcite_reads_as_it_reads_a_zoom_file(self):
        code, said = self.run_it("--speaker", "Speaker 1=Miriam Halloran", "--speaker", "Speaker 2=Rafael Okonkwo")
        self.assertEqual(code, 0, said)
        self.assertNotIn("Rafael", said)                              # numbers only once it is written
        self.assertNotIn("Miriam", said)
        cues = at.read_vtt(self.vtt)
        self.assertEqual([(c["speaker"], c["text"]) for c in cues], [
            ("Miriam Halloran", "Is it all right to record this?"),
            ("Miriam Halloran", "Thank you."),
            ("Miriam Halloran", "Go ahead."),
            ("Rafael Okonkwo", "It began at 10:30 on a Tuesday. We met in the hall."),   # two paragraphs, one turn
            ("Rafael Okonkwo", "10:30 was early for us.")])           # speech that begins with a time is speech
        self.assertEqual([c["start"] for c in cues],
                         ["00:00:00.000", "00:00:05.000", "00:00:05.500", "00:00:06.000", "01:02:03.000"])
        self.assertEqual([c["end"] for c in cues][:4], [c["start"] for c in cues][1:])
        self.assertEqual(cues[-1]["end"], "01:02:08.000")
        text = open(self.vtt, encoding="utf-8").read()
        self.assertTrue(text.startswith("WEBVTT\n\n1\n00:00:00.000 --> 00:00:05.000\nMiriam Halloran: "))
        self.assertNotIn("Audio file", text)                          # what stands before the first turn is left out
        self.assertNotIn("Speaker 1", text)
        # the audio file of the same name is this transcript's recording
        self.assertEqual(media.name_key("Second_Interview.transcript.mp3"), media.name_key(os.path.basename(self.vtt)))

    def test_3_an_existing_vtt_is_never_replaced(self):
        open(self.vtt, "w").write("WEBVTT\n")
        with self.assertRaises(SystemExit) as e:
            self.run_it("--speaker", "Speaker 1=A B", "--speaker", "Speaker 2=C D")
        self.assertIn("already", str(e.exception))
        self.assertEqual(open(self.vtt).read(), "WEBVTT\n")

    def test_4_a_file_with_no_turn_writes_nothing(self):
        docx(self.docx, ["Notes of a meeting.", "Nothing here has a time."])
        with self.assertRaises(SystemExit) as e:
            self.run_it()
        self.assertIn("No turn was found", str(e.exception))
        self.assertFalse(os.path.exists(self.vtt))


class WhatItSaysOfItself(unittest.TestCase):
    def test_help_names_the_three_commands_whichever_is_asked_for(self):
        for argv in (["--help"], ["--audio", "x", "--help"], ["--all", "x", "--help"]):
            out = io.StringIO()
            with redirect_stdout(out), self.assertRaises(SystemExit):
                w2v.main(argv)
            said = out.getvalue()
            for word in ("--audio", "--all", "--speaker", "HOWTO-word-transcript.md"):
                self.assertIn(word, said, argv)


class SpeakersRenamedInWord(unittest.TestCase):
    """2.9.32 (Adam, 2026-12-13: "I have done all the speaker renaming already"): the labels are
    the names, and every Word transcript in raw is converted in one go."""

    def setUp(self):
        import make_synthetic_study as syn
        self.tmp = tempfile.mkdtemp(prefix="qualcite-word-all-")
        self.p = syn.copy_of(os.path.join(self.tmp, "s"), "anonymised", quiet=True)
        self.raw = os.path.join(self.p["locked"], "raw")
        named = [p.replace("Speaker 1", "Miriam Halloran").replace("Speaker 2", "Rafael Okonkwo") for p in PARAS]
        docx(os.path.join(self.raw, "Second_Interview.docx"), named)
        docx(os.path.join(self.raw, "Half_Named.docx"), [p.replace("Speaker 1", "Miriam Halloran") for p in PARAS])
        docx(os.path.join(self.raw, "Notes.docx"), ["Notes of a meeting."])
        docx(os.path.join(self.raw, "Done_Before.docx"), named)
        with open(os.path.join(self.raw, "Done_Before.vtt"), "w") as f:
            f.write("WEBVTT\n")
        with open(os.path.join(self.raw, "~$cond_Interview.docx"), "w") as f:     # Word's own lock file
            f.write("x")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_every_word_transcript_with_names_is_converted_and_the_rest_are_said(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = w2v.main(["--all", self.p["root"], "--machine", self.p["machine"]])
        said = out.getvalue()
        self.assertEqual(code, 3, said)
        vtts = sorted(f for f in os.listdir(self.raw) if f.endswith(".vtt") and not f.startswith("GMT") and not f.startswith("MC"))
        self.assertEqual(vtts, ["Done_Before.vtt", "Second_Interview.vtt"])
        with open(os.path.join(self.raw, "Done_Before.vtt")) as f:
            self.assertEqual(f.read(), "WEBVTT\n")                       # never replaced
        cues = at.read_vtt(os.path.join(self.raw, "Second_Interview.vtt"))
        self.assertEqual({c["speaker"] for c in cues}, {"Miriam Halloran", "Rafael Okonkwo"})
        tail = said.split("COUNTS (numbers only)")[1]
        for line in ("Word transcripts in raw                              4", "of those, with a .vtt already                        1",
                     ".vtt files written                                   1", "not written: a speaker's label is not a name         1",
                     "not written: not in the layout, or not readable      1"):
            self.assertIn(line, tail)
        self.assertNotIn("Miriam", tail)
        self.assertNotIn("Interview", tail)
        self.assertIn("Speaker 2", said.split("COUNTS")[0])               # the label that is not a name is shown
        out = io.StringIO()                                               # again: nothing is made twice
        with redirect_stdout(out):
            w2v.main(["--all", self.p["root"], "--machine", self.p["machine"]])
        self.assertIn(".vtt files written                                   0", out.getvalue())

    def test_one_file_with_keep_names(self):
        f = os.path.join(self.raw, "Half_Named.docx")
        out = io.StringIO()
        with redirect_stdout(out):
            code = w2v.main([f, "--keep-names"])
        self.assertEqual(code, 2)                                         # Speaker 2 is not a name
        with redirect_stdout(out):
            code = w2v.main([f, "--keep-names", "--speaker", "Speaker 2=Rafael Okonkwo"])
        self.assertEqual(code, 0)
        cues = at.read_vtt(os.path.join(self.raw, "Half_Named.vtt"))
        self.assertEqual({c["speaker"] for c in cues}, {"Miriam Halloran", "Rafael Okonkwo"})


FAKE_FFMPEG = """import sys
a = sys.argv[1:]
src, dst = a[a.index('-i') + 1], a[-1]
data = open(src, 'rb').read()
if data.startswith(b'bad'):
    sys.exit(1)
open(dst, 'wb').write(b'mp3 of ' + data)
"""


class AudioForVideosWithNoTranscript(unittest.TestCase):
    """2.9.31 (Adam, 2026-12-13): for each video that has no transcript, offer to make an audio
    file in the store's audio folder. ffmpeg is stood in for by a few lines of Python."""

    def setUp(self):
        import make_synthetic_study as syn
        self.tmp = tempfile.mkdtemp(prefix="qualcite-word-audio-")
        self.p = syn.copy_of(os.path.join(self.tmp, "s"), "anonymised", quiet=True)
        self.L = self.p["locked"]
        fake = os.path.join(self.tmp, "ffmpeg_stand_in.py")
        with open(fake, "w") as f:
            f.write(FAKE_FFMPEG)
        self.ffmpeg = [sys.executable, "-B", fake]
        self.put("GMT20260302-010512_Recording_1920x1080.mp4")        # has a transcript: never offered
        self.put("GMT20260401-000000_Recording_1920x1080.mp4")        # no transcript
        self.put("GMT20260401-000000_Recording_gallery_1280x720.mp4")  # Zoom's second video of that meeting
        self.put("Second_Interview_640x360.mp4")                      # no transcript
        self.put("GMT20260501-000000_Recording_640x360.mp4", b"bad")  # no transcript; cannot be read

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, name, data=b"video"):
        with open(os.path.join(self.L, "recordings", name), "wb") as f:
            f.write(data)

    def run_it(self, answers, yes=False):
        out, it = io.StringIO(), iter(answers)
        with redirect_stdout(out):
            code = w2v.audio_main(self.p["root"], yes, self.ffmpeg, lambda _q: next(it), self.p["machine"])
        return code, out.getvalue()

    def audio(self):
        return sorted(f for f in os.listdir(os.path.join(self.L, "audio")) if f.endswith((".mp3", ".part")))

    def test_1_each_video_with_no_transcript_is_offered_once_and_only_what_is_agreed_is_made(self):
        todo, counts = w2v.without_transcript(self.L)
        self.assertEqual(todo, ["GMT20260401-000000_Recording_1920x1080.mp4", "GMT20260501-000000_Recording_640x360.mp4",
                                "Second_Interview_640x360.mp4"])
        self.assertEqual((counts["videos"], counts["videos with no transcript"],
                          counts["of those, further videos of a meeting already listed"]), (5, 4, 1))
        before = {n: open(os.path.join(self.L, "recordings", n), "rb").read() for n in os.listdir(os.path.join(self.L, "recordings"))}
        code, said = self.run_it(["y", "n", "y"])
        self.assertEqual(code, 0, said)
        self.assertEqual(self.audio(), ["GMT20260401-000000_Recording.mp3", "Second_Interview.mp3"])   # no size label
        self.assertEqual(open(os.path.join(self.L, "audio", "Second_Interview.mp3"), "rb").read(), b"mp3 of video")
        self.assertEqual(before, {n: open(os.path.join(self.L, "recordings", n), "rb").read() for n in before})   # read only
        tail = said.split("COUNTS (numbers only)")[1]
        self.assertIn("audio files made                                     2", tail)
        self.assertIn("left for another time                                1", tail)
        self.assertNotIn("GMT", tail)
        self.assertNotIn("Second_Interview", tail)
        # what has an audio file is not offered again; a transcript of that name is its recording's
        todo, counts = w2v.without_transcript(self.L)
        self.assertEqual(todo, ["GMT20260501-000000_Recording_640x360.mp4"])
        self.assertEqual(counts["of those, with an audio file already"], 3)
        self.assertEqual(media.name_key("Second_Interview.vtt"), media.name_key("Second_Interview.mp3"))

    def test_2_a_video_that_cannot_be_read_leaves_nothing_behind_and_yes_asks_nothing(self):
        code, said = self.run_it([], yes=True)
        self.assertEqual(code, 3, said)
        self.assertEqual(self.audio(), ["GMT20260401-000000_Recording.mp3", "Second_Interview.mp3"])
        self.assertIn("NOT made", said)
        self.assertIn("not made (ffmpeg could not)                          1", said)

    def test_3_q_stops_and_a_file_already_there_is_never_replaced(self):
        with open(os.path.join(self.L, "audio", "GMT20260401-000000_Recording.mp3.part"), "wb") as f:
            f.write(b"left by a run that was stopped")                 # not an audio file: it is offered still
        code, said = self.run_it(["q"])
        self.assertEqual(code, 0)
        self.assertEqual([f for f in self.audio() if f.endswith(".mp3")], [])
        self.assertIn("left for another time                                3", said)
        dst = os.path.join(self.L, "audio", "x.mp3")
        open(dst, "wb").write(b"mine")
        self.assertIn("already", w2v.make_audio(os.path.join(self.L, "recordings", "Second_Interview_640x360.mp4"), dst, self.ffmpeg))
        self.assertEqual(open(dst, "rb").read(), b"mine")

    def test_4_without_ffmpeg_it_says_how_to_get_it_and_writes_nothing(self):
        import unittest.mock as mock
        out = io.StringIO()
        with mock.patch("shutil.which", return_value=None), redirect_stdout(out):
            code = w2v.audio_main(self.p["root"], True, None, None, self.p["machine"])
        self.assertEqual(code, 2)
        self.assertIn("winget install Gyan.FFmpeg", out.getvalue())
        self.assertEqual(self.audio(), [])


if __name__ == "__main__":
    unittest.main()
