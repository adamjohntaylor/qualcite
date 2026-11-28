#!/usr/bin/env python3
"""Tests on the .qdpx file (roadmap Phase 5): the one writer, the fixed file
that follows every change of substance, and the narrow reading back.

    python -B -m unittest discover -s tests -v

Everything here is invented text in temporary folders, or the synthetic study.
The checks against the schema need the package lxml and are skipped without it.
"""
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
import zipfile

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app", "qualcite.py")
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_synthetic_study as syn      # noqa: E402
import exchange                         # noqa: E402
import model                            # noqa: E402
import qdpx                             # noqa: E402
from study import Study                 # noqa: E402
from test_app import Server, leaks_in   # noqa: E402

NS = "{urn:QDA-XML:project:1.0}"
HAVE_LXML = qdpx.validator().available()
# Accented letters, and two characters outside the Basic Multilingual Plane (a seedling
# and a musical clef), which JavaScript and UTF-16 count as two each.
ZOE = ("[00:00:01.000] [Researcher 1]: Tell me about the caf\u00e9 by the garden.\n\n"
       "[00:00:05.000] Zo\u00eb: The na\u00efve plan \U0001F331 grew, d\u00e9j\u00e0 vu \U0001D11E every week. "
       "Nobody asked us first.\n\n"
       "[00:00:12.000] [Researcher 1]: And after that?\n\n"
       "[00:00:15.000] Zo\u00eb: We wrote to the council. They never replied.\n")
OMAR = ("[00:00:01.000] [Researcher 1]: How did you come to the garden?\n\n"
        "[00:00:04.000] Omar: Through a neighbour. I stayed for the tomatoes.\n\n"
        "[00:00:09.000] [Researcher 1]: Do you feel consulted?\n\n"
        "[00:00:11.000] Omar: Not once. The roster just appears.\n")
LOOSE = ("[00:00:01.000] [Researcher 1]: Anything to add?\n\n"
         "[00:00:03.000] Petra: Only that the shed leaks.\n\n"
         "[00:00:06.000] [Researcher 1]: Thank you.\n")
GROUPS = [{"code": "COORD", "label": "Coordinators", "set": "Garden coordinators"},
          {"code": "VOL", "label": "Volunteers", "set": "Volunteers"}]


def make(tmp, groups=GROUPS, texts=None):
    """A small project with hand-written anonymised texts; no pipeline is run."""
    od = os.path.join(tmp, "OneDrive")
    os.makedirs(od, exist_ok=True)
    machine = model.Machine(os.path.join(tmp, "config", "projects.json"))
    project, _locked = model.create_project(os.path.join(tmp, "research", "Plot"), "Plot Study", groups, machine, od)
    g = bool(groups)
    texts = texts or {"COORD_Zoe": ("COORD", ZOE), "VOL_Omar": ("VOL", OMAR), "Petra": (None, LOOSE)}
    project.sync_sources({name + "_anon.vtt": {"group": grp if g else None, "pseudonym": name.split("_")[-1], "cues": 4}
                          for name, (grp, _t) in texts.items()})
    st = Study(project.root)
    for s in st.sources:
        s["text"] = "work/text/%s.txt" % s["id"]
        os.makedirs(os.path.dirname(st.text_path(s)), exist_ok=True)
        with open(st.text_path(s), "w", encoding="utf-8", newline="\n") as f:
            f.write(texts[s["name"]][1])
    st.save()
    return st


def sid(st, name):
    return next(s["id"] for s in st.sources if s["name"] == name)


def code_passage(st, name, words, code, note="", user=None):
    text = st.text(st.source(sid(st, name)))
    a = text.index(words)
    st.add_codings(sid(st, name), a, a + len(words), [code], note, user)
    return a, a + len(words)


def opened(path):
    """(root element, {name in the file: text})"""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("project.qde"))
        texts = {n: z.read(n).decode("utf-8") for n in z.namelist() if n.startswith("Sources/")}
    return root, texts


def the_file(st):
    return st.p.path("qdpx", qdpx.file_name(st.p))


def guids(root):
    out = {}
    for kind in ("User", "Code", "TextSource", "PlainTextSelection", "Coding", "Set"):
        out[kind] = sorted(e.get("guid") for e in root.iter(NS + kind))
    return out


def altered(src, dst, change):
    """Copy a .qdpx with its project description, and optionally its texts, changed:
    change(root, texts) edits them in place. Stands in for work done in another program."""
    with zipfile.ZipFile(src) as z:
        root = ET.fromstring(z.read("project.qde"))
        texts = {n: z.read(n).decode("utf-8") for n in z.namelist() if n != "project.qde"}
    change(root, texts)
    ET.register_namespace("", NS[1:-1])
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("project.qde", ET.tostring(root, encoding="utf-8", xml_declaration=True))
        for n, t in texts.items():
            z.writestr(n, t.encode("utf-8"))
    return dst


class Writer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-qdpx-")
        self.st = make(self.tmp)
        st = self.st
        self.top = st.add_code("Consultation", description="Being asked, or not, before decisions", color="#bfdbfe")
        self.kid = st.add_code("Not consulted", parent=self.top, description="Decisions made without them")
        self.other = st.add_code("The council")
        self.spans = {
            "asked": code_passage(st, "COORD_Zoe", "Nobody asked us first.", self.kid, "plain statement"),
            "clef": code_passage(st, "COORD_Zoe", "d\u00e9j\u00e0 vu \U0001D11E every week", self.top),
            "council": code_passage(st, "COORD_Zoe", "They never replied.", self.other, user="Claude (auto)"),
            "roster": code_passage(st, "VOL_Omar", "The roster just appears.", self.kid)}
        st.add_codings(sid(st, "COORD_Zoe"), self.spans["asked"][0], self.spans["asked"][1], [self.other])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, **kw):
        return qdpx.write(self.st, "test", **kw)

    @unittest.skipUnless(HAVE_LXML, "needs the package lxml")
    def test_the_file_is_valid_refi_qda(self):
        r = self.write()
        self.assertEqual((r["validated"], r["n_problems"], r["changed"]), ("valid", 0, True))
        with zipfile.ZipFile(the_file(self.st)) as z:
            self.assertEqual(qdpx.validator().check(z.read("project.qde"))["state"], "valid")
        self.assertEqual(r["counts"]["codings"], 5)
        self.assertEqual(r["counts"]["passages"], 4)           # two codes on one passage make one selection

    @unittest.skipUnless(HAVE_LXML, "needs the package lxml")
    def test_a_project_with_nothing_in_it_is_still_valid(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-qdpx-empty-")
        try:
            st = make(tmp, groups=None, texts={"Petra": (None, LOOSE)})
            st.d["sources"] = []
            st.save()
            r = qdpx.write(st, "test")
            self.assertEqual(r["validated"], "valid")
            root, texts = opened(the_file(st))
            self.assertEqual((texts, root.find(NS + "Sources"), root.find(NS + "CodeBook"), root.find(NS + "Sets")),
                             ({}, None, None, None))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @unittest.skipUnless(HAVE_LXML, "needs the package lxml")
    def test_the_schema_check_catches_a_file_that_is_wrong(self):
        with zipfile.ZipFile(self.write() and the_file(self.st)) as z:
            qde = z.read("project.qde")
        bad = qde.replace(b'isCodable="true"', b'isCodable="perhaps"', 1)
        r = qdpx.validator().check(bad)
        self.assertEqual(r["state"], "invalid")
        self.assertTrue(r["problems"])
        self.assertEqual(qdpx.validator().check(b"<Project")["state"], "invalid")

    def test_without_the_package_the_file_is_written_and_says_it_was_not_validated(self):
        v = qdpx.validator()
        real = v.available
        v.available = lambda: False
        try:
            r = self.write()
        finally:
            v.available = real
        self.assertEqual(r["validated"], "not validated")
        self.assertIn("lxml is not installed", r["problems"][0])
        self.assertTrue(os.path.isfile(the_file(self.st)))
        self.assertEqual(qdpx.record(self.st.p)["validated"], "not validated")
        root, texts = opened(the_file(self.st))
        self.assertEqual(len(texts), 3)

    def test_the_app_itself_uses_only_the_standard_library(self):
        for name in os.listdir(os.path.join(ROOT, "app")):
            if name.endswith(".py"):
                with open(os.path.join(ROOT, "app", name), encoding="utf-8") as f:
                    text = f.read()
                self.assertIsNone(re.search(r"^\s*(import|from)\s+(lxml|xmlschema|openpyxl)\b", text, re.M), name)

    def test_one_set_for_each_group_holding_that_groups_sources(self):
        self.write()
        root, _ = opened(the_file(self.st))
        names = {s.get("guid"): s.get("name") for s in root.iter(NS + "TextSource")}
        sets = {s.get("name"): sorted(names[m.get("targetGUID")] for m in s.findall(NS + "MemberSource"))
                for s in root.find(NS + "Sets")}
        self.assertEqual(sets, {"Garden coordinators": ["COORD_Zoe"], "Volunteers": ["VOL_Omar"]})
        self.assertIn("Petra", names.values())                 # the source with no group is in the file, in no Set
        self.assertEqual([e.tag[len(NS):] for e in root], ["Users", "CodeBook", "Sources", "Sets"])

    def test_a_project_without_groups_writes_no_sets(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-qdpx-nogroups-")
        try:
            st = make(tmp, groups=None, texts={"Zoe": (None, ZOE), "Omar": (None, OMAR)})
            qdpx.write(st, "test")
            root, texts = opened(the_file(st))
            self.assertIsNone(root.find(NS + "Sets"))
            self.assertEqual(len(texts), 2)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_identities_are_the_same_from_one_writing_to_the_next(self):
        self.write()
        first = guids(opened(the_file(self.st))[0])
        self.write(force=True)
        self.assertEqual(guids(opened(the_file(self.st))[0]), first)
        # a new coding elsewhere, a renamed code and a renamed project change no existing identity
        code_passage(self.st, "VOL_Omar", "I stayed for the tomatoes.", self.top)
        self.st.update_code({"id": self.kid, "name": "Not asked"})
        self.st.set_settings({"name": "Plot Study 2"})
        self.assertTrue(self.write()["changed"])
        again = guids(opened(the_file(self.st))[0])
        for kind in first:
            self.assertTrue(set(first[kind]) <= set(again[kind]), kind)
        self.assertEqual(len(again["PlainTextSelection"]), len(first["PlainTextSelection"]) + 1)
        # and a study opened afresh from the project file writes the same identities
        tmp_copy = Study(self.st.root)
        self.assertEqual(guids(ET.fromstring(qdpx.build(qdpx.picture(tmp_copy), "test")[0])), again)
        self.assertEqual(len(set(sum(again.values(), []))), len(sum(again.values(), [])))      # none used twice

    def test_every_time_in_the_file_is_in_utc_and_says_so(self):
        self.assertEqual(qdpx.stamp("2026-11-28T08:49:31Z", "x"), "2026-11-28T08:49:31Z")
        self.assertEqual(qdpx.stamp("2026-11-28T19:46:48+11:00", "x"), "2026-11-28T19:46:48+11:00")
        self.assertEqual(qdpx.stamp("not a time", "x"), "x")
        local = qdpx.stamp("2026-11-28T19:46:48", "x")              # no zone: this computer's local time
        want = datetime.datetime(2026, 11, 28, 19, 46, 48).astimezone(datetime.timezone.utc)
        self.assertEqual(local, want.strftime("%Y-%m-%dT%H:%M:%SZ"))
        self.write()
        with zipfile.ZipFile(the_file(self.st)) as z:
            qde = z.read("project.qde").decode("utf-8")
        times = re.findall(r'(?:creationDateTime|modifiedDateTime)="([^"]+)"', qde)
        self.assertGreater(len(times), 10)
        self.assertEqual([t for t in times if not t.endswith("Z")], [])

    def test_codes_keep_their_tree_descriptions_and_colours(self):
        self.write()
        root, _ = opened(the_file(self.st))
        top = [c for c in root.find(NS + "CodeBook").find(NS + "Codes")]
        self.assertEqual([c.get("name") for c in top], ["Consultation", "The council"])
        kid = top[0].find(NS + "Code")
        self.assertEqual((kid.get("name"), kid.get("guid"), kid.find(NS + "Description").text),
                         ("Not consulted", self.kid, "Decisions made without them"))
        self.assertEqual((top[0].get("color"), kid.get("color")), ("#bfdbfe", "#bfdbfe"))     # the colour shown in Qualcite
        users = sorted(u.get("name") for u in root.find(NS + "Users"))
        self.assertEqual(users, ["Claude (auto)", "Researcher"])

    def test_positions_count_code_points_for_accented_and_astral_characters(self):
        self.write()
        root, texts = opened(the_file(self.st))
        src = next(s for s in root.iter(NS + "TextSource") if s.get("name") == "COORD_Zoe")
        text = texts["Sources/%s.txt" % src.get("guid")]
        self.assertEqual(text, ZOE)
        found = {}
        for sel in src.findall(NS + "PlainTextSelection"):
            a, b = int(sel.get("startPosition")), int(sel.get("endPosition"))
            found[text[a:b]] = (a, b)
        self.assertEqual(set(found), {"Nobody asked us first.", "d\u00e9j\u00e0 vu \U0001D11E every week",
                                      "They never replied."})
        # the positions are those of the project file, and they are not UTF-16 or byte positions
        self.assertEqual(found["Nobody asked us first."], self.spans["asked"])
        a, b = found["Nobody asked us first."]
        units = text.encode("utf-16-le")
        self.assertNotEqual(units[2 * a:2 * b].decode("utf-16-le", "replace"), "Nobody asked us first.")
        self.assertNotEqual(text.encode("utf-8")[a:b], b"Nobody asked us first.")
        self.assertEqual(len(ZOE.encode("utf-16-le")) // 2 - len(ZOE), 2)        # two characters count double there

    def test_forbidden_control_characters_are_stripped_and_positions_follow(self):
        s = self.st.source(sid(self.st, "VOL_Omar"))
        dirty = OMAR.replace("Through a", "Through\x0c a\x00").replace("Not once.", "Not\x0b once.")
        with open(self.st.text_path(s), "w", encoding="utf-8", newline="\n") as f:
            f.write(dirty)
        self.st._texts.clear()
        self.st.d["codings"] = [c for c in self.st.codings if c["source"] != s["id"]]
        a, b = code_passage(self.st, "VOL_Omar", "The roster just appears.", self.kid)
        code_passage(self.st, "VOL_Omar", "Not\x0b once.", self.top)
        r = self.write()
        self.assertEqual(r["counts"]["characters removed"], 3)
        root, texts = opened(the_file(self.st))
        src = next(x for x in root.iter(NS + "TextSource") if x.get("name") == "VOL_Omar")
        text = texts["Sources/%s.txt" % src.get("guid")]
        self.assertEqual(text, OMAR)
        self.assertIsNone(qdpx.BAD_XML.search(text))
        got = sorted(text[int(x.get("startPosition")):int(x.get("endPosition"))]
                     for x in src.findall(NS + "PlainTextSelection"))
        self.assertEqual(got, ["Not once.", "The roster just appears."])
        if HAVE_LXML:
            self.assertEqual(r["validated"], "valid")
        # read back, the passages land where they are in the project's own text
        back = qdpx.read_back(self.st, the_file(self.st))
        self.assertEqual((back["sources"]["matched"], back["codings"]["new"], back["codings"]["already in the project"]),
                         (3, 0, 6))

    def test_it_is_rewritten_only_when_something_of_substance_changes(self):
        self.assertTrue(self.write()["changed"])
        before = os.stat(the_file(self.st)).st_mtime_ns
        self.st.settings["skip"] = [4]                           # not of substance
        self.st.save()
        self.assertFalse(self.write()["changed"])
        self.assertEqual(os.stat(the_file(self.st)).st_mtime_ns, before)
        changes = [lambda: code_passage(self.st, "VOL_Omar", "Through a neighbour.", self.other),      # a coding
                   lambda: self.st.update_code({"id": self.other, "description": "Letters and replies"}),
                   lambda: self.st.note_coding(self.st.codings[0]["id"], "a second thought"),
                   lambda: self.st.delete_codings([self.st.codings[-1]["id"]]),
                   lambda: self.st.p.set_groups(GROUPS + [{"code": "NEW", "label": "Newcomers"}]),
                   lambda: self.st.set_settings({"coder": "A. Researcher"})]
        for i, change in enumerate(changes):
            change()
            self.assertTrue(self.write()["changed"], i)
            self.assertFalse(self.write()["changed"], i)

    def test_a_changed_text_rewrites_the_file(self):
        self.write()
        s = self.st.source(sid(self.st, "Petra"))
        with open(self.st.text_path(s), "w", encoding="utf-8", newline="\n") as f:
            f.write(LOOSE.replace("the shed leaks", "the [building] leaks"))
        self.st._texts.clear()
        self.assertTrue(self.write()["changed"])
        _, texts = opened(the_file(self.st))
        self.assertIn("the [building] leaks", texts["Sources/%s.txt" % qdpx.source_guid(s["id"])])

    def test_there_is_one_file_never_a_half_written_one(self):
        self.write()
        self.st.set_settings({"name": "Plot Study renamed"})
        self.write()
        self.assertEqual(os.listdir(self.st.p.path("qdpx")), ["Plot_Study_renamed.qdpx"])
        rec = model.read_json(self.st.p.path("records", "qdpx.json"))
        self.assertEqual(sorted(rec), ["counts", "error", "file", "fingerprint", "n_problems", "validated",
                                       "version", "written"])
        self.assertTrue(all(isinstance(v, int) for v in rec["counts"].values()))       # numbers only

    def test_a_file_that_cannot_be_replaced_is_reported_and_tried_again(self):
        self.write()
        code_passage(self.st, "VOL_Omar", "Through a neighbour.", self.other)
        real, real_sleep, calls = os.replace, time.sleep, []

        def refuse(a, b):
            if str(b).endswith(".qdpx"):
                calls.append(b)
                raise PermissionError("in use")
            return real(a, b)
        os.replace, qdpx.time.sleep = refuse, lambda s: None
        try:
            r = self.write()
        finally:
            os.replace, qdpx.time.sleep = real, real_sleep
        self.assertIn("could not be replaced", r["error"])
        self.assertEqual(len(calls), 4)
        self.assertEqual(os.listdir(self.st.p.path("qdpx")), ["Plot_Study.qdpx"])       # the old one, whole
        self.assertEqual(len(list(opened(the_file(self.st))[0].iter(NS + "Coding"))), 5)
        r = self.write()                                          # next time it goes through
        self.assertTrue(r["changed"])
        self.assertEqual(r["error"], "")
        self.assertEqual(len(list(opened(the_file(self.st))[0].iter(NS + "Coding"))), 6)


class ReadingBack(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-qdpx-back-")
        self.st = make(self.tmp)
        st = self.st
        self.top = st.add_code("Consultation", description="Being asked, or not")
        self.kid = st.add_code("Not consulted", parent=self.top)
        code_passage(st, "COORD_Zoe", "Nobody asked us first.", self.kid, "plain statement")
        code_passage(st, "COORD_Zoe", "d\u00e9j\u00e0 vu \U0001D11E every week", self.top)
        code_passage(st, "VOL_Omar", "The roster just appears.", self.kid)
        qdpx.write(st, "test")
        self.file = the_file(st)
        self.out = os.path.join(self.tmp, "from-elsewhere.qdpx")
        self.before = json.dumps(st.d, sort_keys=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def unchanged(self):
        return json.dumps(Study(self.st.root).d, sort_keys=True) == self.before

    def add_elsewhere(self, root, texts):
        """What a colleague did in another program: a new code under an existing one,
        a new top-level code, and two new codings, one on each."""
        codes = root.find(NS + "CodeBook").find(NS + "Codes")
        top = next(c for c in codes if c.get("name") == "Consultation")
        ET.SubElement(top, NS + "Code", {"guid": "AAAAAAAA-0000-4000-8000-000000000001", "name": "Asked too late",
                                         "isCodable": "true"})
        new = ET.SubElement(codes, NS + "Code", {"guid": "{aaaaaaaa-0000-4000-8000-000000000002}", "name": "Produce",
                                                 "isCodable": "true", "color": "#00ff00"})
        ET.SubElement(new, NS + "Description").text = "What is grown"
        ET.SubElement(root.find(NS + "Users"), NS + "User", {"guid": "bbbbbbbb-0000-4000-8000-000000000001",
                                                             "name": "A. Colleague"})
        for name, words, code in (("COORD_Zoe", "They never replied.", "aaaaaaaa-0000-4000-8000-000000000001"),
                                  ("VOL_Omar", "I stayed for the tomatoes.", "aaaaaaaa-0000-4000-8000-000000000002")):
            src = next(s for s in root.iter(NS + "TextSource") if s.get("name") == name)
            a = texts["Sources/%s.txt" % src.get("guid")].index(words)
            sel = ET.Element(NS + "PlainTextSelection", {"guid": "cccccccc-0000-4000-8000-%012d" % a,
                                                         "startPosition": str(a), "endPosition": str(a + len(words))})
            ET.SubElement(sel, NS + "Description").text = "from elsewhere"
            cod = ET.SubElement(sel, NS + "Coding", {"guid": "dddddddd-0000-4000-8000-%012d" % a,
                                                     "creatingUser": "BBBBBBBB-0000-4000-8000-000000000001",
                                                     "creationDateTime": "2026-12-01T09:00:00Z"})
            ET.SubElement(cod, NS + "CodeRef", {"targetGUID": code})
            src.insert(1 + len(src.findall(NS + "PlainTextSelection")), sel)

    def test_an_export_read_back_into_the_same_project_adds_nothing(self):
        r = qdpx.read_back(self.st, self.file)
        self.assertEqual(r["sources"]["matched"], 3)
        self.assertEqual((r["codes"]["new"], r["codes"]["already in the project"]), (0, 2))
        self.assertEqual((r["codings"]["new"], r["codings"]["already in the project"], r["codings"]["not placed"]),
                         (0, 3, 0))
        r = qdpx.read_back(self.st, self.file, apply=True)
        self.assertEqual(r["added"], {"codes": 0, "codings": 0, "codes used": 0})
        self.st.d.pop("saved", None)
        d = Study(self.st.root).d
        d.pop("saved", None)
        before = json.loads(self.before)
        before.pop("saved", None)
        self.assertEqual(d, before)

    def test_checking_changes_nothing_and_import_backs_up_first(self):
        altered(self.file, self.out, self.add_elsewhere)
        backups = set(os.listdir(self.st.p.path("backups")))
        r = qdpx.read_back(self.st, self.out)
        self.assertFalse(r["applied"])
        self.assertEqual((r["codes"]["new"], r["codings"]["new"]), (2, 2))
        self.assertEqual(r["new_codes"], ["Consultation > Asked too late", "Produce"])
        self.assertTrue(self.unchanged())
        self.assertEqual(set(os.listdir(self.st.p.path("backups"))), backups)
        time.sleep(1.1)                                           # backups are named to the second
        r = qdpx.read_back(self.st, self.out, apply=True)
        self.assertEqual(r["added"], {"codes": 2, "codings": 2, "codes used": 2})
        new = set(os.listdir(self.st.p.path("backups"))) - backups
        self.assertEqual(len(new), 1)
        with open(self.st.p.path("backups", new.pop()), encoding="utf-8") as f:
            self.assertEqual(json.dumps(json.load(f), sort_keys=True), self.before)

    def test_codings_added_elsewhere_come_in(self):
        altered(self.file, self.out, self.add_elsewhere)
        qdpx.read_back(self.st, self.out, apply=True)
        st = Study(self.st.root)
        late = next(c for c in st.codes if c["name"] == "Asked too late")
        produce = next(c for c in st.codes if c["name"] == "Produce")
        self.assertEqual((late["parent"], late["id"]), (self.top, "aaaaaaaa-0000-4000-8000-000000000001"))
        self.assertEqual((produce["parent"], produce["description"], produce["color"]), (None, "What is grown", "#00ff00"))
        got = {(st.source(c["source"])["name"], st.text(st.source(c["source"]))[c["start"]:c["end"]], c["user"],
                c["note"], c["created"]) for c in st.codings if c["code"] in (late["id"], produce["id"])}
        self.assertEqual(got, {("COORD_Zoe", "They never replied.", "A. Colleague", "from elsewhere", "2026-12-01T09:00:00Z"),
                               ("VOL_Omar", "I stayed for the tomatoes.", "A. Colleague", "from elsewhere",
                                "2026-12-01T09:00:00Z")})
        self.assertEqual(len(st.codings), 5)
        again = qdpx.read_back(st, self.out, apply=True)          # a second time, nothing more
        self.assertEqual(again["added"], {"codes": 0, "codings": 0, "codes used": 0})
        self.assertEqual(len(Study(self.st.root).codings), 5)
        if HAVE_LXML:                                             # and what Qualcite then writes is valid
            self.assertEqual(qdpx.write(Study(self.st.root), "test")["validated"], "valid")

    def test_a_source_whose_text_differs_is_refused_and_counted(self):
        def change(root, texts):
            self.add_elsewhere(root, texts)
            src = next(s for s in root.iter(NS + "TextSource") if s.get("name") == "VOL_Omar")
            key = "Sources/%s.txt" % src.get("guid")
            texts[key] = texts[key].replace("tomatoes", "potatoes")          # same length, one letter different
        altered(self.file, self.out, change)
        r = qdpx.read_back(self.st, self.out, apply=True)
        self.assertEqual((r["sources"]["matched"], r["sources"]["refused: text differs"]), (2, 1))
        self.assertEqual((r["codings"]["new"], r["codings"]["on interviews not matched"]), (1, 2))
        st = Study(self.st.root)
        omar = sid(st, "VOL_Omar")
        self.assertEqual(len([c for c in st.codings if c["source"] == omar]), 1)       # only what was there before
        self.assertEqual(st.text(st.source(omar)), OMAR)                              # the project's text is untouched
        self.assertEqual(leaks_in(st.root, ["potatoes"]), [])

    def as_nvivo_exports(self, root, texts):
        """What NVivo 15 was seen to do to a Qualcite file on its way back (28 November
        2026): a new GUID for every source, code, passage and coding; each text with a
        byte-order mark and with line ends written as two characters, both counted in
        the positions; its own colours; no names on the passages."""
        n = [0]

        def fresh():
            n[0] += 1
            return "12345678-0000-4000-8000-%012d" % n[0]
        for c in list(root.iter(NS + "Code")):
            old, new = c.get("guid"), fresh()
            c.set("guid", new)
            c.set("color", "#199BD8")
            for ref in root.iter(NS + "CodeRef"):
                if qdpx.as_guid(ref.get("targetGUID")) == qdpx.as_guid(old):
                    ref.set("targetGUID", new)
        for src in list(root.iter(NS + "TextSource")):
            old, new = src.get("guid"), fresh()
            text = texts.pop("Sources/%s.txt" % old)
            src.set("guid", new)
            src.set("plainTextPath", "internal://%s.txt" % new)
            src.set("richTextPath", "internal://%s.docx" % new)
            texts["Sources/%s.docx" % new] = "not read"
            texts["Sources/%s.txt" % new] = "\ufeff" + text.replace("\n", "\r\n")
            for m in root.iter(NS + "MemberSource"):
                if m.get("targetGUID") == old:
                    m.set("targetGUID", new)
            for sel in src.findall(NS + "PlainTextSelection"):
                sel.set("guid", fresh())
                sel.set("name", "")
                for key in ("startPosition", "endPosition"):
                    at = int(sel.get(key))
                    sel.set(key, str(at + text[:at].count("\n")))
                for cod in sel.findall(NS + "Coding"):
                    cod.set("guid", fresh())

    def test_a_file_as_nvivo_exports_it_is_recognised_and_adds_nothing(self):
        altered(self.file, self.out, self.as_nvivo_exports)
        r = qdpx.read_back(self.st, self.out, apply=True)
        self.assertEqual((r["sources"]["matched"], r["sources"]["matched by their text"],
                          r["sources"]["refused: text differs"], r["sources"]["not in the project"]), (0, 3, 0, 0))
        self.assertEqual((r["codes"]["new"], r["codes"]["already in the project"],
                          r["codes"]["differing (Qualcite's kept)"]), (0, 2, 0))
        self.assertEqual((r["codings"]["new"], r["codings"]["already in the project"], r["codings"]["not placed"],
                          r["codings"]["in the project but not in the file"]), (0, 3, 0, 0))
        self.assertEqual(len(Study(self.st.root).codings), 3)
        self.assertIsNone(Study(self.st.root).code(self.top).get("color"))       # Qualcite's own is kept

    def test_codings_made_in_nvivo_land_on_the_words_they_were_made_on(self):
        def change(root, texts):
            self.add_elsewhere(root, texts)
            self.as_nvivo_exports(root, texts)
        altered(self.file, self.out, change)
        r = qdpx.read_back(self.st, self.out, apply=True)
        self.assertEqual(r["added"], {"codes": 2, "codings": 2, "codes used": 2})
        st = Study(self.st.root)
        said = sorted(st.text(st.source(c["source"]))[c["start"]:c["end"]] for c in st.codings)
        self.assertEqual(said, ["I stayed for the tomatoes.", "Nobody asked us first.", "The roster just appears.",
                                "They never replied.", "d\u00e9j\u00e0 vu \U0001D11E every week"])
        for s in st.sources:                                        # and no text was touched: no CR, no BOM
            raw = open(st.text_path(s), "rb").read()
            self.assertNotIn(b"\r", raw)
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(qdpx.read_back(st, self.out, apply=True)["added"], {"codes": 0, "codings": 0, "codes used": 0})

    def test_a_source_of_the_same_name_with_other_words_is_refused_not_called_unknown(self):
        def change(root, texts):
            self.as_nvivo_exports(root, texts)
            src = next(s for s in root.iter(NS + "TextSource") if s.get("name") == "VOL_Omar")
            key = "Sources/%s.txt" % src.get("guid")
            texts[key] = texts[key].replace("tomatoes", "potatoes")
        altered(self.file, self.out, change)
        r = qdpx.read_back(self.st, self.out)
        self.assertEqual((r["sources"]["matched by their text"], r["sources"]["refused: text differs"],
                          r["sources"]["not in the project"]), (2, 1, 0))

    def test_a_source_the_project_does_not_have_is_never_added(self):
        def change(root, texts):
            g = "eeeeeeee-0000-4000-8000-000000000001"
            src = ET.SubElement(root.find(NS + "Sources"), NS + "TextSource",
                                {"guid": g, "name": "Stranger", "plainTextPath": "internal://%s.txt" % g})
            texts["Sources/%s.txt" % g] = "[00:00:01] Xanthippe: brought in from somewhere else entirely.\n"
            sel = ET.SubElement(src, NS + "PlainTextSelection", {"guid": "eeeeeeee-0000-4000-8000-000000000002",
                                                                 "startPosition": "0", "endPosition": "20"})
            cod = ET.SubElement(sel, NS + "Coding", {"guid": "eeeeeeee-0000-4000-8000-000000000003"})
            ET.SubElement(cod, NS + "CodeRef", {"targetGUID": self.kid})
            ET.SubElement(root.find(NS + "Sources"), NS + "PDFSource", {"guid": "eeeeeeee-0000-4000-8000-000000000004",
                                                                        "name": "A report"})
        altered(self.file, self.out, change)
        r = qdpx.read_back(self.st, self.out, apply=True)
        self.assertEqual((r["sources"]["not in the project"], r["sources"]["other kinds, not read"],
                          r["sources"]["matched"]), (1, 1, 3))
        self.assertEqual((r["codings"]["new"], r["codings"]["on interviews not matched"]), (0, 1))
        st = Study(self.st.root)
        self.assertEqual(sorted(s["name"] for s in st.sources), ["COORD_Zoe", "Petra", "VOL_Omar"])
        self.assertEqual(len(os.listdir(st.p.path("work", "text"))), 3)
        self.assertEqual(leaks_in(st.root, ["Xanthippe", "Stranger"]), [])             # none of its text or its name
        self.assertEqual(len(st.codings), 3)

    def test_a_code_renamed_elsewhere_keeps_qualcites_version_and_is_shown(self):
        def change(root, texts):
            codes = root.find(NS + "CodeBook").find(NS + "Codes")
            top = next(c for c in codes if c.get("name") == "Consultation")
            kid = top.find(NS + "Code")
            kid.set("name", "Left out of decisions")
            ET.SubElement(kid, NS + "Description").text = "A new description"
            top.remove(kid)
            codes.append(kid)                                     # and moved to the top level
        altered(self.file, self.out, change)
        r = qdpx.read_back(self.st, self.out, apply=True)
        self.assertEqual((r["codes"]["new"], r["codes"]["differing (Qualcite's kept)"]), (0, 1))
        self.assertEqual(r["differing"], [{"qualcite": "Consultation > Not consulted", "file": "Left out of decisions",
                                           "what": ["name", "description", "place"]}])
        self.assertEqual(r["codings"]["already in the project"], 3)      # its codings are still recognised
        kid = Study(self.st.root).code(self.kid)
        self.assertEqual((kid["name"], kid["parent"], kid["description"]), ("Not consulted", self.top, ""))

    def test_a_coding_removed_elsewhere_is_counted_and_never_removed(self):
        def change(root, texts):
            src = next(s for s in root.iter(NS + "TextSource") if s.get("name") == "VOL_Omar")
            src.remove(src.find(NS + "PlainTextSelection"))
        altered(self.file, self.out, change)
        r = qdpx.read_back(self.st, self.out, apply=True)
        self.assertEqual(r["codings"]["in the project but not in the file"], 1)
        self.assertEqual(len(Study(self.st.root).codings), 3)

    def test_codes_without_the_same_identity_match_by_name_and_place(self):
        def change(root, texts):
            for i, c in enumerate(root.iter(NS + "Code")):
                old, new = c.get("guid"), "ffffffff-0000-4000-8000-%012d" % i
                c.set("guid", new)
                for ref in root.iter(NS + "CodeRef"):
                    if ref.get("targetGUID") == old:
                        ref.set("targetGUID", new)
            for i, s in enumerate(root.iter(NS + "TextSource")):       # and sources given new identities too
                old, new = s.get("guid"), "ffffffff-1111-4000-8000-%012d" % i
                s.set("guid", new)
                s.set("plainTextPath", "internal://%s.txt" % new)
                texts["Sources/%s.txt" % new] = texts.pop("Sources/%s.txt" % old)
        altered(self.file, self.out, change)
        r = qdpx.read_back(self.st, self.out, apply=True)
        self.assertEqual((r["sources"]["matched"], r["sources"]["matched by their text"]), (0, 3))
        self.assertEqual((r["codes"]["new"], r["codes"]["already in the project"]), (0, 2))
        self.assertEqual((r["codings"]["new"], r["codings"]["already in the project"]), (0, 3))

    def test_white_space_at_the_ends_of_a_passage_is_not_kept(self):
        def change(root, texts):
            src = next(s for s in root.iter(NS + "TextSource") if s.get("name") == "VOL_Omar")
            text = texts["Sources/%s.txt" % src.get("guid")]
            a = text.index(" I stayed for the tomatoes.")
            sel = ET.SubElement(src, NS + "PlainTextSelection", {"guid": qdpx.new_id(), "startPosition": str(a),
                                                                 "endPosition": str(a + 29)})       # to the blank line
            cod = ET.SubElement(sel, NS + "Coding", {"guid": qdpx.new_id()})
            ET.SubElement(cod, NS + "CodeRef", {"targetGUID": self.top})
        altered(self.file, self.out, change)
        self.assertEqual(qdpx.read_back(self.st, self.out, apply=True)["added"]["codings"], 1)
        st = Study(self.st.root)
        c = st.codings[-1]
        self.assertEqual(st.text(st.source(c["source"]))[c["start"]:c["end"]], "I stayed for the tomatoes.")
        self.assertEqual(qdpx.read_back(st, self.out)["codings"]["new"], 0)

    def test_a_passage_outside_the_text_or_with_an_unknown_code_is_not_placed(self):
        def change(root, texts):
            src = next(s for s in root.iter(NS + "TextSource") if s.get("name") == "Petra")
            for a, b, code in ((5, 10 ** 6, self.kid), (9, 9, self.kid), (3, 12, "99999999-0000-4000-8000-000000000000")):
                sel = ET.SubElement(src, NS + "PlainTextSelection", {"guid": qdpx.new_id(), "startPosition": str(a),
                                                                     "endPosition": str(b)})
                cod = ET.SubElement(sel, NS + "Coding", {"guid": qdpx.new_id()})
                ET.SubElement(cod, NS + "CodeRef", {"targetGUID": code})
        altered(self.file, self.out, change)
        r = qdpx.read_back(self.st, self.out, apply=True)
        self.assertEqual((r["codings"]["not placed"], r["codings"]["new"]), (3, 0))

    def test_what_is_not_a_plain_qdpx_is_refused(self):
        bad = os.path.join(self.tmp, "bad.qdpx")
        with open(bad, "w") as f:
            f.write("not a zip")
        for path, words in ((bad, "not a .qdpx file"), (os.path.join(self.tmp, "nowhere.qdpx"), "No file")):
            with self.assertRaises(ValueError) as e:
                qdpx.read_back(self.st, path)
            self.assertIn(words, str(e.exception))
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("project.qde", '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]>'
                                      '<Project xmlns="urn:QDA-XML:project:1.0" name="x">&a;</Project>')
        with self.assertRaises(ValueError) as e:
            qdpx.read_back(self.st, bad)
        self.assertIn("not plain REFI-QDA", str(e.exception))
        self.assertTrue(self.unchanged())


class AiImport(unittest.TestCase):
    def test_a_code_the_file_does_not_declare_is_reported_not_made(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-qdpx-ai-")
        try:
            st = make(tmp)
            st.add_code("Consultation")
            spec = {"codebook": [{"code": "Consultation > Not consulted", "description": "left out"},
                                 {"code": "Never used"}],
                    "codings": [{"source": "VOL_Omar", "n": 4, "whole": True,
                                 "codes": ["Consultation > Not consulted", "Consultation", "Consultaton > Typo"]}]}
            r = exchange.ai_import(st, spec)
            self.assertEqual((r["added"], len(r["failures"])), (2, 1))
            self.assertIn("is not in the codebook", r["failures"][0])
            self.assertEqual(r["unused"], ["Never used"])
            self.assertNotIn("Typo", [c["name"] for c in Study(st.root).codes])
            self.assertNotIn("Consultaton", [c["name"] for c in Study(st.root).codes])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class OverHttp(unittest.TestCase):
    """The fixed file kept current by the running app, the download, Check and Import."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-qdpx-http-")
        cls.p = syn.build(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        subprocess.run([sys.executable, "-B", APP, "--machine", cls.p["machine"], "sources", cls.p["root"]],
                       check=True, capture_output=True)
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id
        cls.P = "/api/p/%s/" % cls.pid
        cls.file = os.path.join(cls.p["root"], "qdpx", "Shared-Ground.qdpx")

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def settled(self):
        for _ in range(150):
            d = self.s.get(self.P + "qdpx/status")
            if not d["pending"]:
                return d
            time.sleep(0.2)
        self.fail("the .qdpx file was still being written after 30 seconds")

    def digest(self):
        with open(self.file, "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()

    def passage(self, sid_, words):
        for b in self.s.get(self.P + "source/" + sid_)["blocks"]:
            i = b["text"].find(words)
            if i >= 0:
                return b["o"] + i, b["o"] + i + len(words)
        self.fail("%r is not in the text" % words)

    def test_1_the_file_follows_a_code_a_coding_and_a_code_edit(self):
        d = self.settled()
        self.assertTrue(d["exists"])
        self.assertEqual((d["file"], d["counts"]["sources"], d["counts"]["sets"]), ("Shared-Ground.qdpx", 4, 2))
        self.assertEqual(d["validated"], "valid" if HAVE_LXML else "not validated")
        self.assertEqual(d["package"], HAVE_LXML)
        self.assertNotIn("fingerprint", d)
        seen = [self.digest()]
        code = self.s.post(self.P + "code", {"name": "Not consulted", "description": "decisions made without them"})["id"]
        self.assertTrue(self.s.get(self.P + "qdpx/status")["pending"])          # the request did not wait for the file
        self.assertEqual(self.settled()["counts"]["codes"], 1)
        seen.append(self.digest())
        sid_ = next(x["id"] for x in self.s.get(self.P + "summary")["sources"] if x["name"] == "VOL_Julian")
        a, b = self.passage(sid_, "The roster comes out and nobody asked us.")
        self.s.post(self.P + "coding", {"source": sid_, "start": a, "end": b, "codes": [code], "note": "first"})
        self.assertEqual(self.settled()["counts"]["codings"], 1)
        seen.append(self.digest())
        self.s.post(self.P + "code/update", {"id": code, "name": "Not asked"})
        self.settled()
        seen.append(self.digest())
        self.assertEqual(len(set(seen)), 4)                                     # rewritten each time
        root, texts = opened(self.file)
        sel = next(root.iter(NS + "PlainTextSelection"))
        src = next(s for s in root.iter(NS + "TextSource") if s.get("name") == "VOL_Julian")
        text = texts["Sources/%s.txt" % src.get("guid")]
        self.assertEqual(text[int(sel.get("startPosition")):int(sel.get("endPosition"))],
                         "The roster comes out and nobody asked us.")
        self.assertEqual(next(root.iter(NS + "Code")).get("name"), "Not asked")
        self.s.post(self.P + "prep/set", {"skip": [4]})                         # not of substance
        self.settled()
        self.assertEqual(self.digest(), seen[-1])
        self.assertEqual([n for n in os.listdir(os.path.dirname(self.file))], ["Shared-Ground.qdpx"])

    def test_2_download_gives_the_same_file(self):
        self.settled()
        status, head, body = self.s.raw("GET", self.P + "export.qdpx?k=" + self.s.key)
        self.assertEqual(status, 200)
        self.assertIn("Shared-Ground.qdpx", head.get("Content-Disposition", ""))
        with open(self.file, "rb") as f:
            self.assertEqual(body, f.read())
        self.assertEqual(self.s.raw("GET", self.P + "export.qdpx")[0], 403)     # not without the key
        # a download straight after a change does not wait for the timer: it is brought up to date first
        self.s.post(self.P + "code", {"name": "Made just before a download"})
        _s, _h, body = self.s.raw("GET", self.P + "export.qdpx?k=" + self.s.key)
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            self.assertIn("Made just before a download", z.read("project.qde").decode("utf-8"))

    def test_3_check_then_import_through_the_app(self):
        self.settled()
        out = os.path.join(self.tmp, "from-nvivo.qdpx")

        def change(root, texts):
            codes = root.find(NS + "CodeBook").find(NS + "Codes")
            ET.SubElement(codes, NS + "Code", {"guid": "aaaaaaaa-0000-4000-8000-0000000000aa", "name": "Tools",
                                               "isCodable": "true"})
            src = next(s for s in root.iter(NS + "TextSource") if s.get("name") == "COORD_Sylvia")
            a = texts["Sources/%s.txt" % src.get("guid")].index("tool budget")
            sel = ET.Element(NS + "PlainTextSelection", {"guid": "aaaaaaaa-0000-4000-8000-0000000000ab",
                                                         "startPosition": str(a), "endPosition": str(a + 11)})
            cod = ET.SubElement(sel, NS + "Coding", {"guid": "aaaaaaaa-0000-4000-8000-0000000000ac"})
            ET.SubElement(cod, NS + "CodeRef", {"targetGUID": "aaaaaaaa-0000-4000-8000-0000000000aa"})
            src.insert(1, sel)
        altered(self.file, out, change)
        before = self.s.get(self.P + "summary")
        r = self.s.post(self.P + "qdpx/check", {"path": out})
        self.assertEqual((r["applied"], r["codes"]["new"], r["codings"]["new"], r["sources"]["matched"]), (False, 1, 1, 4))
        after = self.s.get(self.P + "summary")
        self.assertEqual((len(after["codes"]), sum(x["codings"] for x in after["sources"])),
                         (len(before["codes"]), sum(x["codings"] for x in before["sources"])))
        r = self.s.post(self.P + "qdpx/import", {"path": out})
        self.assertEqual(r["added"], {"codes": 1, "codings": 1, "codes used": 1})
        s = self.s.get(self.P + "summary")
        self.assertIn("Tools", [c["name"] for c in s["codes"]])
        self.assertIn("Imported", s["users"])                                   # the file named no coder
        self.assertEqual(len(s["sources"]), 4)
        d = self.settled()                                                      # and the project's own file follows
        self.assertEqual(d["counts"]["codings"], sum(x["codings"] for x in s["sources"]))
        self.assertIn("Choose the .qdpx file", self.s.post(self.P + "qdpx/check", {}, ok=400)["error"])
        self.assertIn("No file", self.s.post(self.P + "qdpx/import", {"path": out + ".missing"}, ok=400)["error"])

    def test_4_the_command_line_prints_counts_only(self):
        self.settled()
        out = subprocess.run([sys.executable, "-B", APP, "--machine", self.p["machine"], "import-qdpx", self.p["root"],
                              self.file, "--check"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("checked only; nothing was changed", out.stdout)
        self.assertIn('"matched": 4', out.stdout)
        for word in ["Helena", "Sylvia", "Agnes", "Julian", "COORD", "Tools", "roster"] + list(syn.LEAKS):
            self.assertNotIn(word, out.stdout.replace("Qualcite-locked", ""))
        out = subprocess.run([sys.executable, "-B", APP, "--machine", self.p["machine"], "export-qdpx", self.p["root"],
                              os.path.join(self.tmp, "copy.qdpx")], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("schema check: %s" % ("valid" if HAVE_LXML else "not validated"), out.stdout)
        self.assertTrue(zipfile.is_zipfile(os.path.join(self.tmp, "copy.qdpx")))

    def test_5_nothing_written_holds_an_invented_real_name(self):
        self.settled()
        self.assertEqual(leaks_in(self.p["root"], [x for x in syn.LEAKS if x != "Qualcite-locked"]), [])
        self.assertEqual(model.find_identifiable(self.p["root"]), {})


if __name__ == "__main__":
    unittest.main()
