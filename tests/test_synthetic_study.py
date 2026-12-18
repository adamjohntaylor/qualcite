#!/usr/bin/env python3
"""Tests on the synthetic study (tools/make_synthetic_study.py).

    python -B -m unittest discover -s tests -v

Builds the study in a temporary folder, runs the pipeline in app/pipeline
over it, and checks the properties Qualcite depends on. Needs openpyxl.
Nothing here reads a real study.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import make_synthetic_study as syn      # noqa: E402

TIME = re.compile(r"^\d\d:\d\d:\d\d\.\d{3} --> \d\d:\d\d:\d\d\.\d{3}", re.M)


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


class SyntheticStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-synthetic-")
        cls.p = syn.build(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        with open(cls.p["key"], encoding="utf-8") as f:
            cls.key = json.load(f)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def root_files(self):
        for d, _dirs, files in os.walk(self.p["root"]):
            for name in files:
                yield os.path.join(d, name)

    def test_two_places_neither_inside_the_other(self):
        root, locked = os.path.realpath(self.p["root"]), os.path.realpath(self.p["locked"])
        self.assertFalse((locked + os.sep).startswith(root + os.sep))
        self.assertFalse((root + os.sep).startswith(locked + os.sep))
        self.assertEqual(os.path.basename(os.path.dirname(locked)), "Qualcite-locked")

    def test_locked_store_holds_the_identifiable_material(self):
        n = len(self.key["interviews"])
        self.assertEqual(len([f for f in os.listdir(self.p["raw"]) if f.endswith(".vtt")]), n)
        self.assertEqual(len(os.listdir(self.p["recordings"])), n)
        self.assertTrue(os.path.isfile(self.p["table"]))
        for iv in self.key["interviews"]:
            self.assertGreater(os.path.getsize(os.path.join(self.p["recordings"], iv["recording"])), 1000)

    def test_one_anonymised_transcript_for_each_interview(self):
        anon = [f for f in os.listdir(self.p["anonymised"]) if f.endswith("_anon.vtt")]
        self.assertEqual(len(anon), len(self.key["interviews"]))

    def test_no_invented_real_name_reaches_the_project_root(self):
        found = []
        for path in self.root_files():
            text = read(path)
            for leak in self.key["leaks"]:
                if re.search(r"(?<![A-Za-z])%s(?![a-z])" % re.escape(leak), text, re.I):
                    found.append("%s in %s" % (leak, os.path.basename(path)))
                if leak.lower() in os.path.basename(path).lower():
                    found.append("%s in a file name" % leak)
        self.assertEqual(found, [])

    def test_only_anonymised_kinds_of_file_in_the_project_root(self):
        for path in self.root_files():
            name = os.path.basename(path).lower()
            self.assertFalse(name.endswith((".xlsx", ".mp4", ".m4a", ".wav")), name)
            if name.endswith(".vtt"):
                self.assertTrue(name.endswith("_anon.vtt"), name)

    def test_times_and_cue_counts_are_unchanged(self):
        for iv in self.key["interviews"]:
            a = "%s_%s_anon.vtt" % (iv["group"], iv["pseudonym"])
            self.assertEqual(TIME.findall(read(os.path.join(self.p["raw"], iv["raw"]))),
                             TIME.findall(read(os.path.join(self.p["anonymised"], a))), a)

    def test_sources_are_named_from_the_project_not_the_raw_file(self):
        anon = sorted(f for f in os.listdir(self.p["anonymised"]) if f.endswith("_anon.vtt"))
        self.assertEqual(anon, ["COORD_Helena_anon.vtt", "COORD_Sylvia_anon.vtt",
                                "VOL_Agnes_anon.vtt", "VOL_Julian_anon.vtt"])

    def test_pseudonyms_codes_and_kept_names_are_present(self):
        text = "\n".join(read(p) for p in self.root_files() if p.endswith("_anon.vtt"))
        for iv in self.key["interviews"]:
            self.assertIn(iv["pseudonym"] + ":", text)
        for want in ("[Researcher 1]:", "[Researcher 2]:", "[community garden A]", "[local council A]",
                     "[email address]", "[phone number]", "[date]", "David Attenborough", "United Nations"):
            self.assertIn(want, text)

    def test_shared_first_name_is_decided_by_who_says_it(self):
        # the interview whose participant shares a first name with a researcher
        text = "\n".join(read(p) for p in self.root_files() if p.endswith("_anon.vtt"))
        self.assertIn("[Researcher 2]: We're recording. Thanks for joining, Sylvia.", text)
        self.assertIn("Sylvia: We do. Thanks for having me, [Researcher 1].", text)

    def test_a_copy_names_its_own_folder_and_never_the_one_it_was_copied_from(self):
        # copy_of builds each kind of study once a run, and the checks use copies (3.6.3)
        a = syn.copy_of(os.path.join(self.tmp, "copy-a"), "raw", quiet=True)
        b = syn.copy_of(os.path.join(self.tmp, "copy-b"), "raw", quiet=True)
        once = syn._built[("raw", True, False, False, False)]
        for p in (a, b):
            with open(p["machine"], encoding="utf-8") as f:
                machine = f.read()
            self.assertIn(json.dumps(p["locked"])[1:-1], machine)
            for folder, _, files in os.walk(p["out"]):
                for name in files:
                    with open(os.path.join(folder, name), "rb") as f:
                        data = f.read().lower()
                    self.assertNotIn(once.lower().encode("utf-8"), data, name)
                    self.assertNotIn(json.dumps(once.lower())[1:-1].encode("utf-8"), data, name)
        self.assertEqual(sorted(os.listdir(a["raw"])), sorted(os.listdir(b["raw"])))

    def test_rebuild_refuses_a_folder_it_did_not_make(self):
        other = os.path.join(self.tmp, "not-ours")
        os.makedirs(other)
        with open(os.path.join(other, "keep.txt"), "w") as f:
            f.write("x")
        with self.assertRaises(SystemExit):
            syn.build(other, "raw", quiet=True)
        self.assertTrue(os.path.exists(os.path.join(other, "keep.txt")))


if __name__ == "__main__":
    unittest.main()
