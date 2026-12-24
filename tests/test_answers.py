#!/usr/bin/env python3
"""Gatehouse, steps 3 and 4 of five: what comes back, and the Themes page (docs/DESIGN-history.md
section 18; app/answers.py, the Themes pages in app/sitebuild.py, archive in app/siteserve.py).

The paste box, the three return forms, the codebook changes with their dated copy, Roll back,
and the Themes page of the site, on the invented study, through Qualcite's own routes and the
site's own program.

    python -B -m unittest tests.test_answers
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
for sub in ("app", "tools", "tests"):
    sys.path.insert(0, os.path.join(ROOT, sub))

import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
from test_app import Server, leaks_in   # noqa: E402

THEMES = {"qualcite": "themes-1", "entries": [
    {"kind": "theme", "heading": "Trust is earned slowly", "summary": "Volunteers speak of trust built over time.",
     "body": "First paragraph.\n\nSecond paragraph.",
     "passages": [{"participant": "VOL1", "time": "00:01:07", "quote": "an invented quote"},
                  {"participant": "COORD2", "time": "0:02:10", "quote": "another"}]},
    {"kind": "memo", "heading": "A memo", "summary": "Short.", "body": "", "passages": []}]}


def kept_prompt(root, kind, form, stamp="20261216-100001", when=1797400000):
    did = "20261216-100000-%s" % kind
    folder = os.path.join(root, "gatehouse", "dialogues", did)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "prompt-%s.json" % stamp), "w", encoding="utf-8") as f:
        json.dump({"dialogue": did, "stamp": stamp, "kind": kind, "form": form, "written": when,
                   "body": "An invented prompt.\n", "edited": False}, f)
    return did, stamp, folder


class WhatComesBack(unittest.TestCase):
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-answers-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id
        cls.P = "/api/p/%s/" % cls.pid
        cls.s.post(cls.P + "prep/finish", {"mode": "auto"})
        cls.s.post(cls.P + "ai/export")
        cls.root = cls.p["root"]

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def paste(self, did, stamp, d, ok=200):
        text = d if isinstance(d, str) else "Here it is.\n\n```json\n" + json.dumps(d, indent=1) + "\n```\n"
        return self.s.post(self.P + "answers/read", {"dialogue": did, "stamp": stamp, "text": text}, ok=ok)

    def project(self):
        with open(os.path.join(self.root, "qualcite-project.json"), encoding="utf-8") as f:
            return json.load(f)

    def a_coding_spec(self, code="Invented > Code", turn_from=0):
        """A coding the import can place: the first words of a participant's turn in the export."""
        ex = os.path.join(self.root, "ai_export", "turns")
        name = sorted(os.listdir(ex))[0]
        with open(os.path.join(ex, name), encoding="utf-8") as f:
            text = f.read()
        source = text.splitlines()[0][len("SOURCE "):]
        turns = re.findall(r"^#(\d+) \S+ P [^:]+: (\S+ \S+ \S+)", text, re.M)
        n, words = turns[turn_from]
        return {"codebook": [{"code": code, "description": "invented"}],
                "codings": [{"source": source, "n": int(n), "quote": words, "codes": [code]}]}

    def test_1_themes_are_kept_beside_their_prompt_and_what_does_not_fit_is_refused(self):
        did, stamp, folder = kept_prompt(self.root, "themes", "themes")
        got = self.s.get(self.P + "answers")
        mine = [p for p in got["prompts"] if p["dialogue"] == did]
        self.assertEqual([(p["stamp"], p["kind"], p["form"], p["answers"]) for p in mine], [(stamp, "themes", "themes", 0)])
        before = sorted(os.listdir(folder))
        for bad, words in (
                ("not json at all", "could not read the answer as JSON"),
                ("```json\n{}\n```\n```json\n{}\n```", "2 blocks of JSON"),
                ({"qualcite": "codebook-1", "changes": [{"change": "new", "code": "X", "description": "y"}]},
                 "This prompt asked for themes"),
                ({"qualcite": "themes-9", "entries": []}, "not in any of Qualcite's return forms"),
                ({"qualcite": "themes-1", "entries": []}, "no entries"),
                ({"qualcite": "themes-1", "entries": [dict(THEMES["entries"][0], kind="essay")]}, "theme, memo or note"),
                ({"qualcite": "themes-1", "entries": [dict(THEMES["entries"][0], heading="")]}, "the heading is missing"),
                ({"qualcite": "themes-1", "entries": [dict(THEMES["entries"][0], passages=[
                    {"participant": "Dorothea Pemberton", "time": "00:01:07", "quote": "x"}])]}, "must be a code"),
                ({"qualcite": "themes-1", "entries": [dict(THEMES["entries"][0], passages=[
                    {"participant": "P1", "time": "1:07", "quote": "x"}])]}, "hh:mm:ss")):
            r = self.paste(did, stamp, bad, ok=400)
            self.assertIn(words, r["error"], (bad, r))
        self.assertEqual(sorted(os.listdir(folder)), before)                     # nothing was kept
        self.assertIn("Choose the prompt", self.paste("", "", THEMES, ok=400)["error"])
        self.assertIn("Choose the prompt", self.paste("../../records", stamp, THEMES, ok=400)["error"])
        r = self.paste(did, stamp, THEMES)
        self.assertEqual((r["form"], r["entries"], r["themes"], r["memos"], r["notes"], r["passages"]),
                         ("themes", 2, 1, 1, 0, 2))
        kept = os.path.join(folder, r["kept as"])
        with open(kept, encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual((d["form"], d["prompt"], d["dialogue"]), ("themes", stamp, did))
        self.assertEqual(d["entries"][0]["passages"][1]["time"], "00:02:10")            # the time as the transcript gives it
        self.assertEqual(d["entries"][0]["passages"][0]["quote"], "an invented quote")   # quoted as pasted, not checked
        self.assertTrue(r["kept as"].startswith("returned-%s-" % stamp))
        self.assertEqual([p["answers"] for p in r["prompts"] if p["dialogue"] == did], [1])

    def test_2_codebook_changes_are_applied_at_once_after_a_copy_and_none_removes_a_coding(self):
        self.s.post(self.P + "answers/read", {"dialogue": "x", "stamp": "y", "text": "{}"}, ok=400)
        spec = self.a_coding_spec("Council > Uncertainty")
        spec["codings"].append(dict(spec["codings"][0], codes=["Council > Doubt"], note="from the doubt code"))
        spec["codebook"].append({"code": "Council > Doubt", "description": "doubt"})
        spec["codebook"].append({"code": "Council > Unused", "description": "nothing"})
        did0, st0, _f = kept_prompt(self.root, "coding", "coding", stamp="20261216-100003")
        r = self.paste(did0, st0, spec)
        self.assertEqual((r["form"], r["added"], r["failures"]), ("coding", 2, 0))
        n_before = len(self.project()["codings"])
        did, stamp, folder = kept_prompt(self.root, "codebook", "codebook", stamp="20261216-100002")
        copies_before = len(self.s.get(self.P + "answers")["copies"])
        # one bad change among good ones: nothing is applied, no copy is kept, nothing is kept
        bad = {"qualcite": "codebook-1", "changes": [
            {"change": "describe", "code": "Council > Uncertainty", "description": "a new description"},
            {"change": "rename", "code": "Council > Nowhere", "to": "X"}]}
        r = self.paste(did, stamp, bad, ok=400)
        self.assertIn("Change 2", r["error"])
        self.assertIn("no code", r["error"])
        self.assertEqual(len(self.s.get(self.P + "answers")["copies"]), copies_before)
        codes = {c["name"]: c for c in self.project()["codebook"]}
        self.assertNotEqual(codes["Uncertainty"].get("description"), "a new description")
        self.assertEqual([n for n in os.listdir(folder) if n.startswith("returned-")], [])
        good = {"qualcite": "codebook-1", "changes": [
            {"change": "new", "code": "Council > Worry", "description": "worry about the council"},
            {"change": "describe", "code": "Council > Uncertainty", "description": "a new description"},
            {"change": "merge", "code": "Council > Doubt", "into": "Council > Uncertainty"},
            {"change": "rename", "code": "Council > Unused", "to": "Spare"},
            {"change": "move", "code": "Council > Spare", "under": ""}]}
        r = self.paste(did, stamp, good)
        self.assertEqual((r["changes"], r["made new"], r["made describe"], r["made merge"], r["made rename"],
                          r["made move"], r["joined"]), (5, 1, 1, 1, 1, 1, 1))
        self.assertEqual((r["codings before"], r["codings after"]), (n_before, n_before - 1))
        proj = self.project()
        paths = set()
        by_id = {c["id"]: c for c in proj["codebook"]}
        for c in proj["codebook"]:
            parts, x = [], c
            while x:
                parts.append(x["name"])
                x = by_id.get(x.get("parent"))
            paths.add(" > ".join(reversed(parts)))
        self.assertTrue({"Council > Worry", "Council > Uncertainty", "Spare"} <= paths, paths)
        self.assertNotIn("Council > Doubt", paths)
        unc = [c for c in proj["codebook"] if c["name"] == "Uncertainty"][0]
        self.assertEqual(unc["description"], "a new description")
        kept = [c for c in proj["codings"] if c["code"] == unc["id"]]
        self.assertEqual(len(kept), 1)                                    # the passage keeps one coding...
        self.assertIn("Also coded to Council > Doubt", kept[0]["note"])   # ...and the other's note
        self.assertIn("from the doubt code", kept[0]["note"])
        # the copy: dated, of the codebook and codings as they were, never deleted
        cps = self.s.get(self.P + "answers")["copies"]
        self.assertEqual(len(cps), copies_before + 1)
        self.assertEqual(cps[0]["name"], r["copy"])
        with open(os.path.join(self.root, "backups", "codebook", r["copy"]), encoding="utf-8") as f:
            cp = json.load(f)
        self.assertEqual(len(cp["codings"]), n_before)
        self.assertIn("Doubt", [c["name"] for c in cp["codebook"]])
        self.assertTrue(os.path.isfile(os.path.join(folder, r["kept as"])))
        self.assertEqual(leaks_in(self.root, syn.LEAKS), [])

    def test_3_roll_back_restores_a_copy_carries_later_coding_and_keeps_the_present(self):
        did, stamp, folder = kept_prompt(self.root, "codebook", "codebook", stamp="20261216-100004")
        did0, st0, _f = kept_prompt(self.root, "coding", "coding", stamp="20261216-100005")
        self.paste(did0, st0, self.a_coding_spec("Rollback > Kept", turn_from=1))
        r = self.paste(did, stamp, {"qualcite": "codebook-1", "changes": [
            {"change": "new", "code": "Rollback > Made by the change", "description": "new"},
            {"change": "rename", "code": "Rollback > Kept", "to": "Renamed"}]})
        copy_name = r["copy"]
        # coding by hand after the change: one on a code the copy has, one on a code the change made
        spec = self.a_coding_spec("Rollback > Renamed", turn_from=2)
        spec["codings"].append(dict(self.a_coding_spec("Rollback > Made by the change", turn_from=3)["codings"][0]))
        self.paste(did0, st0, spec)
        n_now = len(self.project()["codings"])
        n_copies = len(self.s.get(self.P + "answers")["copies"])
        self.assertIn("Choose a copy", self.s.post(self.P + "answers/rollback", {"name": "../x.json"}, ok=400)["error"])
        b = self.s.post(self.P + "answers/rollback", {"name": copy_name})
        self.assertEqual((b["carried over"], b["not carried (their code is not in the copy)"]), (1, 1))
        self.assertEqual(b["codings"], n_now - 1)
        names = [c["name"] for c in self.project()["codebook"]]
        self.assertIn("Kept", names)
        self.assertNotIn("Renamed", names)
        self.assertNotIn("Made by the change", names)
        cps = self.s.get(self.P + "answers")["copies"]
        self.assertEqual(len(cps), n_copies + 1)                          # the present was kept first
        self.assertEqual(cps[0]["name"], b["kept the present as"])
        self.assertEqual(cps[0]["codings"], n_now)
        # and that copy undoes the roll back
        c = self.s.post(self.P + "answers/rollback", {"name": b["kept the present as"]})
        self.assertEqual(c["codings"], n_now)
        self.assertIn("Renamed", [x["name"] for x in self.project()["codebook"]])

    def test_4_a_merge_on_the_site_removes_no_coding_either(self):
        sys.path.insert(0, os.path.join(ROOT, "app"))
        import study as study_module
        st = study_module.Study(self.root)
        with st.lock:
            a = st.add_code("Merge A")
            b = st.add_code("Merge B")
            src = st.readable()[0]
            st.add_codings(src["id"], 0, 5, [a], note="note of A", user="Coder one")
            st.add_codings(src["id"], 0, 5, [b], note="", user="Coder two")
            st.add_codings(src["id"], 6, 9, [a])
            n = len(st.codings)
            joined = st.merge_code(a, b)
        self.assertEqual(joined, 1)
        self.assertEqual(len(st.codings), n - 1)
        on_b = [c for c in st.codings if c["code"] == b]
        self.assertEqual(len(on_b), 2)
        self.assertIn("Also coded to Merge A by Coder one: note of A", [c for c in on_b if c["start"] == 0][0]["note"])



class TheThemesPage(unittest.TestCase):
    """Step 4: a landing page, a page for each entry, links to turns, archive and restore."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-themes-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id
        cls.P = "/api/p/%s/" % cls.pid
        cls.s.post(cls.P + "prep/finish", {"mode": "auto"})
        did, stamp, cls.folder = kept_prompt(cls.p["root"], "themes", "themes")
        cls.quote = "Hi [Researcher 2]."                      # as the AI gave it, from the anonymised turn
        answer = {"qualcite": "themes-1", "entries": [
            {"kind": "theme", "heading": "Greetings matter", "summary": "Everyone says hello first.",
             "body": "## A heading in the body\nA paragraph.\n\n- one\n- two",
             "passages": [{"participant": "Helena", "time": "00:00:12", "quote": cls.quote},
                          {"participant": "Helena", "time": "00:00:13", "quote": "under way"},
                          {"participant": "Nobody1", "time": "00:00:12", "quote": "no such participant"},
                          {"participant": "COORD_Helena", "time": "00:00:10", "quote": "by the interview's name"},
                          {"participant": "helena", "time": "09:00:00", "quote": "a time not in it"}]},
            {"kind": "note", "heading": "A note to archive", "summary": "To be archived.", "body": "", "passages": []}]}
        cls.r = cls.s.post(cls.P + "answers/read", {"dialogue": did, "stamp": stamp, "text": json.dumps(answer)})
        cls.site = cls.s.site(cls.pid)

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def page(self, name):
        status, _h, body = self.site.raw("GET", "/" + name, headers={"Cookie": self.site.cookie})
        return status, body.decode("utf-8")

    def test_1_the_landing_page_lists_each_entry_with_its_summary_and_the_nav_names_it(self):
        status, page = self.page("themes.html")
        self.assertEqual(status, 200)
        self.assertIn("Greetings matter", page)
        self.assertIn("Everyone says hello first.", page)
        self.assertIn("A note to archive", page)
        self.assertIn('href="themes/Greetings-matter.html"', page)
        self.assertIn("have not been checked", page)
        self.assertIn('href="themes.html">Themes</a>', self.page("index.html")[1])

    def test_2_a_page_for_each_with_its_body_passages_linked_by_code_and_time_and_its_prompt(self):
        status, page = self.page("themes/Greetings-matter.html")
        self.assertEqual(status, 200)
        self.assertIn("<h2>A heading in the body</h2>", page)
        self.assertIn("<li>one</li>", page)
        links = re.findall(r'href="\.\./sources/([\w-]+)\.html#ts-([0-9-]+)">([^<]+)</a>', page)
        self.assertEqual([(a, b[:8], c) for a, b, c in links],
                         [("COORD-Helena", "00-00-12", "Helena, 00:00:12"), ("COORD-Helena", "00-00-12", "Helena, 00:00:13"),
                          ("COORD-Helena", "00-00-10", "COORD_Helena, 00:00:10")])     # 3.3.1: by the interview's name
        self.assertIn("no interview or participant of that name was found", page)
        self.assertIn('<a href="../sources/COORD-Helena.html">helena, 09:00:00</a>', page)    # the interview, where the time is not
        self.assertIn("the link opens the interview", page)
        self.assertIn(">Hi [Researcher 2].<", page.replace("&#x27;", "'"))       # as pasted: nothing put back into it
        self.assertIn("The prompt it answers", page)
        self.assertIn("An invented prompt.", page)
        # the link lands on a turn that is on the interview's page
        anchor = re.search(r"#(ts-[0-9-]+)", page).group(1)
        self.assertIn('id="%s"' % anchor, self.page("sources/COORD-Helena.html")[1])

    def test_3_archive_and_restore_from_the_site_keep_the_entry_and_survive_a_rebuild(self):
        keys = re.findall(r'data-archive="([^"]+)"', self.page("themes.html")[1])
        self.assertEqual(len(keys), 2)
        note = [k for k in keys if k.endswith("/1")][0]
        self.site.post("theme/archive", {"key": note, "archived": True})
        page = self.page("themes.html")[1]
        self.assertEqual(len(re.findall(r'data-archive="', page)), 1)
        self.assertIn('data-restore="%s"' % note, page)
        self.assertIn("Archive (1)", page)
        self.assertEqual(self.page("themes/A-note-to-archive.html")[0], 200)           # kept, and still its page
        with open(os.path.join(self.p["root"], "qualcite-project.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["themes"]["archived"], [note])
        self.s.post(self.P + "site/build")                                              # built again: still archived
        self.assertIn('data-restore="%s"' % note, self.page("themes.html")[1])
        self.site.post("theme/archive", {"key": note, "archived": False})
        self.assertEqual(len(re.findall(r'data-archive="', self.page("themes.html")[1])), 2)
        self.assertIn("not in the project", self.site.post("theme/archive", {"key": "x/y/0", "archived": True}, ok=400)["error"])
        self.assertEqual(leaks_in(self.p["root"], syn.LEAKS), [])                       # the project folder: anonymised only


if __name__ == "__main__":
    unittest.main()
