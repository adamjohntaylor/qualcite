#!/usr/bin/env python3
"""Tests on a bundle for a co-researcher (3.4.0, bundle.py): a read-only copy of the
site, with its recordings, that opens from its own folder on another computer.

    python -B -m unittest discover -s tests -v

Everything here is the synthetic study, in temporary folders. That a bundle's page
plays its recording from its own folder, and shows no control that cannot work, is
also checked in a browser by tests/browser_check.py.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
import unittest
import zipfile

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_synthetic_study as syn      # noqa: E402
import bundle                           # noqa: E402
import model                            # noqa: E402
from test_app import Server, leaks_in   # noqa: E402

# Every control and every word that belongs only to the site started with Open-site.
NEVER = ["Open-site", "open-site", "locked store", "localhost", "127.0.0.1", "_qualcite", "code.js",
         'id="coding"', 'id="codebook-edit"', 'id="qc-note"', "th-act", "data-archive", "data-restore",
         "Archive and Restore", "Correct", "edtag", "Update the pages"]


def everything(folder):
    out = {}
    for d, _dirs, names in os.walk(folder):
        for n in names:
            p = os.path.join(d, n)
            out[os.path.relpath(p, folder).replace(os.sep, "/")] = p
    return out


class ABundle(unittest.TestCase):
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-bundle-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        with open(cls.p["key"], encoding="utf-8") as f:
            cls.key = json.load(f)
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id
        cls.P = "/api/p/%s/" % cls.pid
        cls.s.post(cls.P + "prep/finish", {})
        srcs = {x["name"]: x["id"] for x in cls.s.get(cls.P + "summary")["sources"]}
        code = cls.s.post(cls.P + "code", {"name": "Not consulted"})["id"]
        view = cls.s.get(cls.P + "source/" + srcs["VOL_Julian"])
        block = next(b for b in view["blocks"] if "nobody asked us" in b["text"])
        at = block["o"] + block["text"].index("The roster")
        cls.s.post(cls.P + "coding", {"source": srcs["VOL_Julian"], "start": at, "end": at + 41, "codes": [code]})
        cls.s.post(cls.P + "site/build", {})
        cls.out = os.path.join(cls.tmp, "for co-researchers")
        os.makedirs(cls.out)
        cls.s.post(cls.P + "settings", {"approval": "  HREC   2026-00001 "})       # typed on the Settings page (4.2.9)
        r = cls.s.post(cls.P + "bundle/write", {"holders": "Jo Bloggs and Sam Lee",
                                                "folder": cls.out, "zip": True})
        for _ in range(600):
            r = cls.s.get(cls.P + "bundle/status")
            if not r["running"]:
                break
            time.sleep(0.1)
        cls.status = r
        cls.rec = r["last"]
        cls.folder = cls.rec["folder"]
        cls.files = everything(cls.folder)

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def read(self, rel):
        with open(self.files[rel], encoding="utf-8") as f:
            return f.read()

    def test_it_is_written_with_its_counts(self):
        self.assertEqual(self.status["error"], "")
        c = self.rec["counts"]
        self.assertEqual((c["interviews"], c["with a recording"], c["without a recording"], c["codes"],
                          c["coded passages"]), (4, 4, 0, 1, 1))
        self.assertEqual((c["video"], c["audio"]), (0, 4))           # the invented recordings are audio only
        self.assertEqual(os.path.dirname(self.folder), self.out)
        self.assertTrue(re.match(r"Qualcite-.+-\d{4}-\d\d-\d\d$", os.path.basename(self.folder)))

    def test_it_holds_the_pages_the_recordings_and_nothing_else_of_the_study(self):
        top = sorted(n for n in os.listdir(self.folder))
        self.assertEqual(top, ["LAUNCH.cmd", "README.txt", "bundle.json", "qualcite.ico", "site"])
        for rel in self.files:
            self.assertTrue(rel in ("LAUNCH.cmd", "README.txt", "bundle.json", "qualcite.ico") or
                            rel.startswith(("site/sources/", "site/codes/", "site/assets/", "site/search/",
                                            "site/media/")) or re.match(r"site/[a-z]+\.html$", rel), rel)
        self.assertFalse([r for r in self.files if r.endswith((".vtt", ".xlsx", ".qdpx", ".csv"))])
        self.assertNotIn("site/assets/code.js", self.files)
        media = [r for r in self.files if r.startswith("site/media/")]
        self.assertEqual(len(media), 4)
        recorded = {i["recording"] for i in self.key["interviews"]}
        for r in media:                                  # named by the neutral id, never by Zoom's file name
            self.assertNotIn(os.path.basename(r), recorded)

    def test_every_recording_is_the_recording_byte_for_byte(self):
        made = sorted(os.path.getsize(p) for r, p in self.files.items() if r.startswith("site/media/"))
        kept = sorted(os.path.getsize(os.path.join(self.p["recordings"], i["recording"])) for i in self.key["interviews"])
        self.assertEqual(made, kept)

    def test_every_page_says_who_may_hold_it_and_under_what_approval(self):
        for rel in self.files:
            if rel.endswith(".html"):
                page = self.read(rel)
                self.assertIn("HREC 2026-00001", page, rel)
                self.assertIn("Jo Bloggs and Sam Lee", page, rel)
                self.assertIn('assets/bundle.js"></script>', page, rel)

    def test_nothing_that_cannot_work_is_in_any_page(self):
        for rel in self.files:
            if rel.endswith(".html"):
                page = self.read(rel)
                for word in NEVER:
                    self.assertNotIn(word, page, "%s: %s" % (rel, word))

    def test_the_site_itself_still_offers_coding(self):
        site = os.path.join(self.p["locked"], "web")
        with open(os.path.join(site, "sources", "VOL-Julian.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn('id="coding"', page)
        self.assertIn("code.js", page)

    def test_bundle_js_gives_each_interview_its_own_file(self):
        js = self.read("site/assets/bundle.js")
        data = json.loads(js[js.index("{"):js.rindex("}") + 1])
        self.assertTrue(data["bundle"])
        self.assertEqual(len(data["files"]), 4)
        for sid, rel in data["files"].items():
            self.assertIn("site/" + rel, self.files)
            self.assertEqual(data["sources"][sid]["state"], "ok")
            self.assertEqual(data["sources"][sid]["kind"], "audio")

    def test_the_bundle_holds_no_path_of_this_computer(self):
        for rel, p in self.files.items():
            if rel.endswith((".html", ".js", ".json", ".txt", ".cmd")):
                with open(p, encoding="utf-8", errors="replace") as f:
                    text = f.read()
                for place in (self.tmp, self.p["locked"], self.p["root"], model.PROGRAM):
                    self.assertNotIn(place, text, rel)

    def test_the_checksums_match(self):
        import hashlib
        info = json.loads(self.read("bundle.json"))
        self.assertEqual(set(info["sha256"]), set(self.files) - {"bundle.json"})
        for rel, digest in info["sha256"].items():
            with open(self.files[rel], "rb") as f:
                self.assertEqual(hashlib.sha256(f.read()).hexdigest(), digest, rel)
        self.assertEqual((info["approval"], info["holders"]), ("HREC 2026-00001", "Jo Bloggs and Sam Lee"))

    def test_launch_opens_the_first_page_and_makes_the_shortcut(self):
        with open(self.files["LAUNCH.cmd"], "rb") as f:
            raw = f.read()
        self.assertIn(b"\r\n", raw)
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))         # CRLF throughout
        raw.decode("ascii")
        text = raw.decode("ascii")
        self.assertIn('start "" "%QCB%site\\index.html"', text)
        self.assertIn("CreateShortcut", text)
        # 5.1.0: the shortcut opens the page in a window of its own, maximised (Edge's app mode),
        # and is the page itself where Edge is not found; LAUNCH opens the page by the shortcut
        self.assertIn("App Paths\\msedge.exe", text)
        self.assertIn("'--app=' + ([Uri]$page).AbsoluteUri", text)
        self.assertIn("$env:LOCALAPPDATA + '\\Qualcite\\window-package'", text)    # an Edge of its own, so it is maximised (6.1.0)
        self.assertIn("--disable-features=msImplicitSignin,msEdgeImplicitSignin --start-maximized'", text)
        self.assertIn("else { $s.TargetPath = $page; $s.Arguments = '' }", text)
        self.assertIn('if exist "%QCB%%QCL%.lnk" (start "" "%QCB%%QCL%.lnk")', text)
        self.assertIn("qualcite.ico", text)
        self.assertNotIn("python", text.lower())
        self.assertNotIn("siteserve", text)

    def test_the_icon_is_an_icon(self):
        with open(self.files["qualcite.ico"], "rb") as f:
            self.assertEqual(f.read(4), b"\x00\x00\x01\x00")

    def test_the_zip_holds_the_folder(self):
        z = self.rec["zip"]
        self.assertTrue(os.path.isfile(z))
        with zipfile.ZipFile(z) as f:
            names = set(f.namelist())
            self.assertIsNone(f.testzip())
        base = os.path.basename(self.folder)
        self.assertEqual(names, {base + "/" + r for r in self.files})

    def test_the_record_is_in_the_locked_store_and_not_the_project_folder(self):
        self.assertTrue(os.path.isfile(os.path.join(self.p["locked"], "audit", bundle.RECORD)))
        self.assertEqual(self.status["written"][0]["holders"], "Jo Bloggs and Sam Lee")
        # The holders' names stay out of the project folder. The approval reference is a setting of the
        # project since 4.2.9 (typed on the Settings page), so it is in the project file and nowhere else there.
        self.assertFalse(leaks_in(self.p["root"], ["Jo Bloggs", "Sam Lee"]))
        self.assertEqual(leaks_in(self.p["root"], ["HREC 2026-00001"]), ["HREC 2026-00001 in qualcite-project.json"])
        self.assertFalse(leaks_in(self.p["root"], self.key["leaks"]))

    def test_a_second_bundle_never_writes_over_the_first(self):
        r = self.s.post(self.P + "bundle/write", {"approval": "HREC 2026-00001", "holders": "Jo Bloggs",
                                                  "folder": self.out, "zip": False})
        for _ in range(600):
            r = self.s.get(self.P + "bundle/status")
            if not r["running"]:
                break
            time.sleep(0.1)
        self.assertNotEqual(r["last"]["folder"], self.folder)
        self.assertTrue(r["last"]["folder"].endswith("-2"))
        self.assertEqual(r["last"]["zip"], "")
        self.assertEqual(everything(self.folder), self.files)

    def test_the_approval_and_the_holders_are_required(self):
        self.assertEqual(self.s.get(self.P + "summary")["approval"], "HREC 2026-00001")
        self.assertIn("is not written without it", self.s.post(self.P + "bundle/write", {"holders": "  ", "folder": self.out}, ok=400)["error"])
        # The reference is the project's, from the Settings page: one sent with the request is not read (4.2.9).
        self.s.post(self.P + "settings", {"approval": ""})
        try:
            err = self.s.post(self.P + "bundle/write", {"approval": "HREC 1", "holders": "Jo", "folder": self.out}, ok=400)["error"]
        finally:
            self.s.post(self.P + "settings", {"approval": "HREC 2026-00001"})
        self.assertIn("is not written without it", err)
        self.assertIn("Settings page", err)

    def test_it_is_never_written_into_the_project_the_site_or_qualcite(self):
        for place in (self.p["root"], os.path.join(self.p["root"], "anonymised"), os.path.join(self.p["locked"], "web"),
                      model.PROGRAM):
            if not os.path.isdir(place):
                continue
            err = self.s.post(self.P + "bundle/write", {"approval": "A", "holders": "B", "folder": place}, ok=400)["error"]
            self.assertIn("cannot be written into", err, place)
        self.assertIn("not there", self.s.post(self.P + "bundle/write", {"approval": "A", "holders": "B",
                                                                         "folder": os.path.join(self.tmp, "nowhere")},
                                               ok=400)["error"])


class TheProgressOfABundle(unittest.TestCase):
    """3.4.1: the card's bar is fed stage by stage, and the recordings and the zip fill by bytes."""

    def test_it_goes_forward_through_its_stages_to_full(self):
        from study import Study
        tmp = tempfile.mkdtemp(prefix="qualcite-bundle-bar-")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True)
            s = Server(p["machine"])
            try:
                pid = model.Project(p["root"]).id
                s.post("/api/p/%s/prep/finish" % pid, {})
            finally:
                s.stop()
            out = os.path.join(tmp, "out")
            os.makedirs(out)
            seen = []
            bundle.CHUNK, chunk = 4096, bundle.CHUNK          # small chunks, so a recording reports more than once
            try:
                rec = bundle.write(Study(p["root"]), p["locked"], out, "HREC 1", "Jo", each=lambda i: seen.append(dict(i)))
            finally:
                bundle.CHUNK = chunk
            self.assertEqual(seen[0]["stages"], ["pages", "recordings", "zip"])
            order = [(i["stage"], i["fill"]) for i in seen]
            self.assertEqual(order, sorted(order))              # never goes back
            self.assertEqual([i["stage"] for i in seen][-1], 2)
            self.assertAlmostEqual(seen[-1]["fill"], 1.0)
            copying = [i for i in seen if i["stage"] == 1]
            self.assertGreater(len(copying), 4)
            self.assertEqual(copying[-1]["bytes"], copying[-1]["of_bytes"])
            self.assertEqual(copying[-1]["of_bytes"], sum(os.path.getsize(os.path.join(p["recordings"], n))
                                                           for n in os.listdir(p["recordings"])))
            self.assertIn("copying recording 4 of 4", copying[-1]["what"])
            for i in seen:                                       # numbers and the stage's name only
                self.assertEqual(set(i), {"stage", "stages", "fill", "what", "bytes", "of_bytes", "item", "items"})
                self.assertNotIn(tmp, json.dumps(i))
            with zipfile.ZipFile(rec["zip"]) as z:
                self.assertIsNone(z.testzip())
            with open(os.path.join(rec["folder"], "bundle.json"), encoding="utf-8") as f:
                info = json.load(f)
            import hashlib
            for rel, digest in info["sha256"].items():            # checksums made while copying are right
                with open(os.path.join(rec["folder"], *rel.split("/")), "rb") as f:
                    self.assertEqual(hashlib.sha256(f.read()).hexdigest(), digest, rel)
            seen.clear()
            bundle.write(Study(p["root"]), p["locked"], out, "HREC 1", "Jo", make_zip=False, each=lambda i: seen.append(dict(i)))
            self.assertEqual(seen[-1]["stages"], ["pages", "recordings"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class AProjectWithNoInterviewsYet(unittest.TestCase):
    def test_no_bundle_is_written(self):
        from study import Study
        tmp = tempfile.mkdtemp(prefix="qualcite-bundle-empty-")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True)
            out = os.path.join(tmp, "out")
            os.makedirs(out)
            with self.assertRaises(ValueError) as cm:
                bundle.write(Study(p["root"]), p["locked"], out, "HREC 1", "Jo")
            self.assertIn("no interviews in it yet", str(cm.exception))
            self.assertEqual(os.listdir(out), [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class AnInterviewWithoutARecording(unittest.TestCase):
    def test_its_page_says_so_and_nothing_else_is_missing(self):
        files = {"s1": "media/s1.mp4"}
        js = bundle.bundle_js(files, {"s1": ("ok", "video", "x"), "s2": ("none", None, None)}, {"s1": "A", "s2": "B"})
        data = json.loads(js[js.index("{"):js.rindex("}") + 1])
        self.assertEqual(data["sources"]["s2"], {"state": "none", "kind": None, "slug": "B",
                                                 "why": "No recording came with this interview."})
        self.assertEqual(data["sources"]["s1"]["kind"], "video")


if __name__ == "__main__":
    unittest.main()
