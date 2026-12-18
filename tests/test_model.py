#!/usr/bin/env python3
"""Tests on the project model, app/model.py (roadmap Phase 3).

    python -B -m unittest discover -s tests -v

Run on the synthetic study and on empty temporary folders only.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402


def participants(table):
    import openpyxl
    wb = openpyxl.load_workbook(table)
    ws = wb["Participants"]
    rows = [[("" if v is None else str(v)) for v in r] for r in ws.iter_rows(values_only=True)]
    lists = [dv.formula1 for dv in ws.data_validations.dataValidation if dv.type == "list"]
    wb.close()
    return [dict(zip(rows[0], r)) for r in rows[1:] if any(r)], lists


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-model-")
        self.od = os.path.join(self.tmp, "OneDrive")
        os.makedirs(self.od)
        self.machine = model.Machine(os.path.join(self.tmp, "projects.json"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def new(self, root="research/Study", name="Study", groups=None):
        return model.create_project(os.path.join(self.tmp, root), name, groups, self.machine, self.od)


class Places(Temp):
    def test_drive_map_puts_a_subst_drive_back(self):
        m = {"O:": "D:\\OneDrive - The University"}
        self.assertEqual(model.apply_drive_map("O:\\Research\\X", m), "D:\\OneDrive - The University\\Research\\X")
        self.assertEqual(model.apply_drive_map("o:\\", m), "D:\\OneDrive - The University\\")
        self.assertEqual(model.apply_drive_map("C:\\Users", m), "C:\\Users")

    def test_new_project_makes_both_places(self):
        project, locked = self.new()
        self.assertEqual(os.path.normcase(locked), os.path.normcase(os.path.join(self.od, "Qualcite-locked", "Study")))
        for d in model.ROOT_DIRS:
            self.assertTrue(os.path.isdir(project.path(d)), d)
        for d in model.LOCKED_DIRS:
            self.assertTrue(os.path.isdir(os.path.join(locked, d)), d)
        self.assertEqual(self.machine.locked_for(project), os.path.abspath(locked))

    def refused(self, root, name="Study"):
        with self.assertRaises(model.ModelError):
            model.create_project(root, name, None, self.machine, self.od)
        self.assertFalse(os.path.exists(os.path.join(root, model.PROJECT_FILE)))

    def test_root_cannot_be_the_onedrive_folder(self):
        self.refused(self.od)

    def test_root_cannot_be_in_or_at_the_locked_stores(self):
        self.refused(os.path.join(self.od, "Qualcite-locked"))
        self.refused(os.path.join(self.od, "Qualcite-locked", "Study"))
        self.refused(os.path.join(self.od, "Qualcite-locked", "Other", "deeper"))

    def test_root_cannot_contain_the_locked_stores(self):
        self.refused(self.tmp)

    def test_root_elsewhere_in_onedrive_is_fine(self):
        project, locked = model.create_project(os.path.join(self.od, "Research", "Study"), "Study", None,
                                               self.machine, self.od)
        self.assertFalse(model.inside(locked, project.root))

    def test_a_symlink_does_not_hide_the_same_place(self):
        link = os.path.join(self.tmp, "shortcut")
        try:
            os.symlink(os.path.join(self.od, "Qualcite-locked"), link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("links are not available here")
        os.makedirs(os.path.join(self.od, "Qualcite-locked"), exist_ok=True)
        self.refused(os.path.join(link, "Study"))

    def test_no_onedrive_no_project(self):
        with self.assertRaises(model.ModelError):
            model.create_project(os.path.join(self.tmp, "r"), "Study", None, self.machine,
                                 os.path.join(self.tmp, "missing"))

    def test_local_disk_is_not_a_locked_store(self):
        with self.assertRaises(model.ModelError):
            model.check_places(os.path.join(self.tmp, "r"), os.path.join(self.tmp, "local", "Study"), self.od)

    def test_folder_with_raw_files_is_refused(self):
        root = os.path.join(self.tmp, "research", "Study")
        os.makedirs(root)
        with open(os.path.join(root, "GMT20260101-000000_Recording.transcript.vtt"), "w") as f:
            f.write("WEBVTT\n")
        self.refused(root)

    def test_old_project_is_recognised_refused_and_untouched(self):
        root = os.path.join(self.tmp, "old")
        os.makedirs(root)
        with open(os.path.join(root, "project.json"), "w") as f:
            f.write('{"name": "old"}')
        before = sorted(os.listdir(root))
        with self.assertRaises(model.ModelError) as cm:
            model.Project(root)
        self.assertIn("0.6.2", str(cm.exception))
        self.refused(root)
        self.assertEqual(sorted(os.listdir(root)), before)

    def test_project_file_says_nothing_about_the_locked_store(self):
        project, _locked = self.new()
        with open(project.file, encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("Qualcite-locked", text)
        self.assertNotIn("OneDrive", text)

    def test_two_projects_cannot_share_a_store(self):
        self.new("research/A", "Study")
        with self.assertRaises(model.ModelError):
            self.new("research/B", "Study")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "research", "B", model.PROJECT_FILE)))

    def test_second_computer_confirms_the_store_once(self):
        project, locked = self.new()
        other = model.Machine(os.path.join(self.tmp, "other-computer.json"))
        other.set_onedrive_root(self.od)                   # that computer's own OneDrive folder, not this one's
        self.assertEqual(other.locked_for(project), "")
        with self.assertRaises(model.ModelError):          # reading and coding work; Prepare does not
            model.Prepare(project, other)
        with self.assertRaises(model.ModelError):          # some other folder is not accepted
            other.confirm_locked(project, os.path.join(self.od, "Qualcite-locked", "Elsewhere"))
        other.confirm_locked(project, locked)
        self.assertEqual(other.locked_for(project), os.path.abspath(locked))


class Groups(Temp):
    def test_groups_are_the_projects_own(self):
        project, _ = self.new(groups=[{"code": "PRIN", "label": "Principals"}, {"code": "CHAIR"}])
        self.assertEqual(project.group_codes(), ["PRIN", "CHAIR"])
        self.assertEqual(project.groups[1], {"code": "CHAIR", "label": "CHAIR", "set": "CHAIR"})

    def test_a_project_may_have_none(self):
        project, _ = self.new()
        self.assertEqual(project.groups, [])
        self.assertEqual(project.ungrouped(), [])

    def test_bad_or_repeated_codes_are_refused(self):
        for bad in ([{"code": "two words"}], [{"code": ""}], [{"code": "A"}, {"code": "a"}], [{"code": "9x"}]):
            with self.assertRaises(model.ModelError):
                model.clean_groups(bad)

    def test_no_group_is_assumed(self):
        project, _ = self.new(groups=[{"code": "A"}, {"code": "B"}])
        project.sync_sources({"Helena_anon.vtt": {"group": None, "pseudonym": "Helena", "cues": 3},
                              "B_Julian_anon.vtt": {"group": "B", "pseudonym": "Julian", "cues": 4},
                              "X_Agnes_anon.vtt": {"group": "X", "pseudonym": "Agnes", "cues": 5}})
        self.assertEqual(sorted(s["name"] for s in project.ungrouped()), ["Helena", "X_Agnes"])
        self.assertEqual(model.Project(project.root).summary()["by_group"], {"": 2, "B": 1})

    def test_a_renamed_source_keeps_its_id(self):
        project, _ = self.new(groups=[{"code": "A"}, {"code": "B"}])
        project.sync_sources({"Helena_anon.vtt": {"group": None, "pseudonym": "Helena", "cues": 3}})
        sid = project.sources[0]["id"]
        counts = project.sync_sources({"A_Helena_anon.vtt": {"group": "A", "pseudonym": "Helena", "cues": 3}})
        self.assertEqual(counts["renamed"], 1)
        self.assertEqual([(s["id"], s["name"], s["group"]) for s in project.sources], [(sid, "A_Helena", "A")])

    def test_a_group_in_use_cannot_be_removed(self):
        project, _ = self.new(groups=[{"code": "A"}, {"code": "B"}])
        project.sync_sources({"A_Helena_anon.vtt": {"group": "A", "pseudonym": "Helena", "cues": 3}})
        with self.assertRaises(model.ModelError):
            project.set_groups([{"code": "B"}])
        project.set_groups([{"code": "A"}, {"code": "C"}])
        self.assertEqual(project.group_codes(), ["A", "C"])


class PreparedStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-model-study-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        cls.machine = model.Machine(cls.p["machine"])
        cls.project = model.Project(cls.p["root"])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_sources_carry_group_and_pseudonym(self):
        got = sorted((s["name"], s["group"], s["pseudonym"]) for s in self.project.sources)
        self.assertEqual(got, [("COORD_Helena", "COORD", "Helena"), ("COORD_Sylvia", "COORD", "Sylvia"),
                               ("VOL_Agnes", "VOL", "Agnes"), ("VOL_Julian", "VOL", "Julian")])
        self.assertEqual(self.project.summary()["no_group"], 0)

    def test_table_and_workbook_are_in_the_locked_store_only(self):
        self.assertTrue(os.path.isfile(os.path.join(self.p["locked"], "Anonymisation_Table.xlsx")))
        self.assertTrue(os.path.isfile(os.path.join(self.p["locked"], "Anonymisation_Review.xlsx")))
        self.assertEqual(model.find_identifiable(self.p["root"]), {})

    def test_table_drop_down_is_built_from_the_projects_groups(self):
        _rows, lists = participants(self.p["table"])
        self.assertEqual(lists, ['"COORD,VOL"'])

    def test_records_in_the_root_hold_numbers_only(self):
        rec = os.path.join(self.p["root"], "records")
        names = [f for f in os.listdir(rec) if f != "sources.json"]
        self.assertTrue(any(f.endswith("_apply.json") for f in names))
        for f in names:
            with open(os.path.join(rec, f), encoding="utf-8") as fh:
                d = json.load(fh)
            self.assertEqual(sorted(d), ["counts", "ok", "step", "when"])
            for k, v in d["counts"].items():
                self.assertIsInstance(v, int, k)

    def test_nothing_in_the_root_points_at_the_locked_store(self):
        for d, _dirs, files in os.walk(self.p["root"]):
            for f in files:
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    text = fh.read()
                self.assertNotIn("Qualcite-locked", text, f)
                self.assertNotIn(os.path.basename(self.tmp), text, f)

    def test_running_again_keeps_names_and_ids(self):
        before = [(s["id"], s["file"]) for s in model.Project(self.p["root"]).sources]
        r = model.Prepare(model.Project(self.p["root"]), self.machine).apply()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual(r["sources"], {"added": 0, "updated": 0, "renamed": 0, "missing": 0})
        self.assertEqual([(s["id"], s["file"]) for s in model.Project(self.p["root"]).sources], before)

    def test_a_raw_file_in_the_root_stops_the_step(self):
        stray = os.path.join(self.p["root"], "anonymised", "GMT20260101-000000_Recording.transcript.vtt")
        with open(stray, "w") as f:
            f.write("WEBVTT\n")
        try:
            with self.assertRaises(model.ModelError) as cm:
                model.Prepare(self.project, self.machine).apply()
            self.assertIn("1 raw transcripts", str(cm.exception))
        finally:
            os.remove(stray)

    def test_command_line_prints_counts_only(self):
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "app", "qualcite.py"), "--machine",
                            self.p["machine"], "status", self.p["root"]], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('"sources": 4', r.stdout)
        for leak in syn.LEAKS + ["Helena", "Sylvia", "Agnes", "Julian"]:
            self.assertNotIn(leak, r.stdout)


class GroupChanges(unittest.TestCase):
    """What happens to the table and the sources as groups come and go."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-model-groups-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_project_without_groups_has_no_group_anywhere(self):
        p = syn.copy_of(os.path.join(self.tmp, "s"), "anonymised", quiet=True, groups=False)
        rows, lists = participants(p["table"])
        self.assertNotIn("Group", rows[0])
        self.assertEqual(lists, [])
        self.assertEqual(sorted(f for f in os.listdir(p["anonymised"]) if f.endswith(".vtt")),
                         ["Agnes_anon.vtt", "Helena_anon.vtt", "Julian_anon.vtt", "Sylvia_anon.vtt"])
        project = model.Project(p["root"])
        self.assertEqual([s["group"] for s in project.sources], [None] * 4)
        self.assertEqual(project.ungrouped(), [])

    def test_groups_added_later_are_blank_until_the_researcher_fills_them(self):
        import openpyxl
        p = syn.copy_of(os.path.join(self.tmp, "s"), "anonymised", quiet=True, groups=False)
        machine, project = model.Machine(p["machine"]), model.Project(p["root"])
        ids = {s["pseudonym"]: s["id"] for s in project.sources}
        project.set_groups(syn.GROUPS)
        prep = model.Prepare(project, machine)
        r = prep.build()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual(r["counts"].get("participants with no group"), 4)      # reported, not assumed
        rows, lists = participants(p["table"])
        self.assertEqual([x["Group"] for x in rows], [""] * 4)
        self.assertEqual(lists, ['"COORD,VOL"'])
        # the researcher fills in one participant's group in the table, in Excel
        wb = openpyxl.load_workbook(p["table"])
        ws = wb["Participants"]
        hdr = [c.value for c in ws[1]]
        row = next(r for r in range(2, ws.max_row + 1) if ws.cell(r, hdr.index("Pseudonym (first name)") + 1).value == "Helena")
        ws.cell(row, hdr.index("Group") + 1).value = "COORD"
        wb.save(p["table"])
        r = prep.apply()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual(r["counts"].get("renamed"), 1)
        self.assertEqual(r["no_group"], 3)
        names = sorted(f for f in os.listdir(p["anonymised"]) if f.endswith(".vtt"))
        self.assertEqual(names, ["Agnes_anon.vtt", "COORD_Helena_anon.vtt", "Julian_anon.vtt", "Sylvia_anon.vtt"])
        after = {s["pseudonym"]: s["id"] for s in model.Project(p["root"]).sources}
        self.assertEqual(after, ids)                    # same sources, so codings would stay attached

    def _relabel(self, p, new_label):
        """Change the participant's speaker label in the first raw transcript. Returns
        (prepare, the file's text as it was, its path)."""
        import glob
        sys.path.insert(0, os.path.join(ROOT, "app", "pipeline"))
        from anon_table import Table, read_vtt
        machine, project = model.Machine(p["machine"]), model.Project(p["root"])
        prep = model.Prepare(project, machine)
        raw = sorted(glob.glob(os.path.join(prep.raw, "*.vtt")))[0]
        table = Table(p["table"], [g["code"] for g in syn.GROUPS])
        labels = {c["speaker"] for c in read_vtt(raw) if c["speaker"]}
        label = next(l for l in labels if any(l in rec["forms"] for rec in table.participants.values()))
        with open(raw, encoding="utf-8") as f:
            was = f.read()
        with open(raw, "w", encoding="utf-8") as f:
            f.write(was.replace(label + ":", new_label(label) + ":"))
        return prep, was, raw

    def test_a_speaker_label_that_holds_the_participants_name_still_gives_the_group(self):
        p = syn.copy_of(os.path.join(self.tmp, "s"), "anonymised", quiet=True)
        names = sorted(f for f in os.listdir(p["anonymised"]) if f.endswith(".vtt"))
        ids = {s["file"]: s["id"] for s in model.Project(p["root"]).sources}
        prep, _was, _raw = self._relabel(p, lambda label: label + " (she/her)")
        r = prep.apply()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual((r["no_group"], r["not_identified"]), (0, 0))
        self.assertNotIn("interviewee not identified", r["out"])
        self.assertEqual(sorted(f for f in os.listdir(p["anonymised"]) if f.endswith(".vtt")), names)
        self.assertEqual({s["file"]: s["id"] for s in model.Project(p["root"]).sources}, ids)

    def test_an_interview_not_matched_to_a_participant_is_counted_apart_and_keeps_its_source(self):
        p = syn.copy_of(os.path.join(self.tmp, "s"), "anonymised", quiet=True)
        names = sorted(f for f in os.listdir(p["anonymised"]) if f.endswith(".vtt"))
        before = sorted(s["id"] for s in model.Project(p["root"]).sources)
        prep, was, raw = self._relabel(p, lambda label: "Speaker 2")      # a label Zoom gives; no name in it
        r = prep.apply()
        self.assertTrue(r["ok"], r["out"])
        self.assertEqual((r["no_group"], r["not_identified"]), (1, 1))      # every participant has a group in the table
        self.assertEqual(r["counts"].get("interviewee not identified"), 1)
        self.assertIn("Interview_anon.vtt", os.listdir(p["anonymised"]))
        project = model.Project(p["root"])
        self.assertEqual(sorted(s["id"] for s in project.sources), before)          # the same source under its new name
        self.assertEqual(project.summary()["not_identified"], 1)
        with open(raw, "w", encoding="utf-8") as f:                                 # the label is put right
            f.write(was)
        r = model.Prepare(project, model.Machine(p["machine"])).apply()
        self.assertEqual((r["no_group"], r["not_identified"]), (0, 0))
        self.assertEqual(sorted(f for f in os.listdir(p["anonymised"]) if f.endswith(".vtt")), names)
        self.assertEqual(sorted(s["id"] for s in model.Project(p["root"]).sources), before)
        self.assertEqual(r["sources"], {"added": 0, "updated": 0, "renamed": 1, "missing": 0})

    def test_a_reused_table_with_a_cohort_column(self):
        import openpyxl
        p = syn.copy_of(os.path.join(self.tmp, "s"), "table", quiet=True, groups=False)
        wb = openpyxl.load_workbook(p["table"])         # a table from elsewhere, with someone else's codes
        ws = wb["Participants"]
        col = ws.max_column + 1
        ws.cell(1, col).value = "Cohort"
        for r, code in zip(range(2, 6), ("VOL", "PST", "coord", "")):
            ws.cell(r, col).value = code
        wb.save(p["table"])
        machine, project = model.Machine(p["machine"]), model.Project(p["root"])
        project.set_groups(syn.GROUPS)
        prep = model.Prepare(project, machine)
        self.assertTrue(prep.build()["ok"])
        rows, _lists = participants(p["table"])
        self.assertNotIn("Group", rows[0])              # the existing column is used, not doubled
        self.assertEqual([x["Cohort"] for x in rows], ["VOL", "PST", "coord", ""])      # no row is changed
        r = prep.apply()
        self.assertTrue(r["ok"], r["out"])
        groups = sorted(str(s["group"]) for s in model.Project(p["root"]).sources)
        self.assertEqual(groups, ["COORD", "None", "None", "VOL"])      # only the project's own codes count
        self.assertEqual(r["no_group"], 2)


if __name__ == "__main__":
    unittest.main()
