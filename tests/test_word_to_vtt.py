#!/usr/bin/env python3
"""Tests on tools/word_to_vtt.py (2.9.29; asked for on Governance, 2026-12-13: a second
interview that exists as a Word transcript and an audio file, with no Zoom .vtt). The Word
file here is invented, in the layout of Word's Transcribe.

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


if __name__ == "__main__":
    unittest.main()
