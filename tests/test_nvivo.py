#!/usr/bin/env python3
"""Tests on step 9 of the build of version 3 (docs/DESIGN-history.md section 16, "Step 9 as built"):
the identifiable NVivo file with synchronised recordings, written in the locked store.

    python -B -m unittest tests.test_nvivo -v

Run on the synthetic study with its harder interviews and the one with long turns. Every
name in it is invented. The model is the scripted stand-in. Needs openpyxl; the check
against the schema is skipped without lxml.
"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIPE = os.path.join(ROOT, "app", "pipeline")
for d in (os.path.join(ROOT, "tools"), os.path.join(ROOT, "app"), PIPE, os.path.join(ROOT, "tests")):
    if d not in sys.path:
        sys.path.insert(0, d)
import make_synthetic_study as syn      # noqa: E402
import edits                            # noqa: E402
import localmodel as lm                 # noqa: E402
import media                            # noqa: E402
import model                            # noqa: E402
import nvivo                            # noqa: E402
import qdpx                             # noqa: E402
import qualcite                         # noqa: E402
import sitebuild                        # noqa: E402
import sources                          # noqa: E402
import tidying                          # noqa: E402
import twin                             # noqa: E402
from fake_model import Fake             # noqa: E402
from study import Study                 # noqa: E402
from text import parse_turns            # noqa: E402

NS = {"q": qdpx.NS}
MONEY = "00:01:31.130"


def has(name):
    try:
        __import__(name)
        return True
    except ImportError:
        return False


class TheNVivoFile(unittest.TestCase):
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-nvivo-")
        cls.p = p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True, hard=True, long=True)
        cls.prep = prep = model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))
        assert prep.apply()["ok"]
        cls.fake = Fake("faithful", key="k")
        cfg = lm.Config(os.path.join(cls.tmp, "model.json"))
        cfg.setup(cls.fake.url)
        cfg.d["key"] = "k"
        cfg.save()
        assert tidying.run(prep, cfg)["ok"]
        assert twin.make(prep)["ok"]
        cls.L = p["locked"]
        cls.st = st = Study(p["root"])
        sources.bring_in(st)
        media.build_record(st.p, cls.L)
        cls.s = next(s for s in st.sources if s["name"].endswith("Ambrose"))
        # a code with a child; a passage inside one turn, with a note; a passage across two turns
        top = st.add_code("Beginnings", None, "How it started", "#3366cc")
        kid = st.add_code("Money", top, "", None)
        text = st.text(cls.s)
        a = text.index("We had forty dollars")
        st.add_codings(cls.s["id"], a, a + len("We had forty dollars in the first account."), [kid], "the first sum")
        t = [x for x in parse_turns(text)][1:3]
        st.add_codings(cls.s["id"], text.index("There were", t[0]["body"]), t[1]["body"] + 30, [top], "")
        # a turn corrected on the site, so that the file can be seen to carry it
        real = next(x for x in sitebuild.restored(st, cls.L)[0]["sources"] if x["id"] == cls.s["id"])["text"]
        shown = next(real[x["body"]:x["end"]] for x in parse_turns(real) if x["tsf"] == MONEY)
        r = edits.correct(st, cls.L, cls.s["id"], MONEY, shown.replace("I did the forms", "I filled in the forms"), "A")
        assert r["state"] == "crossed", r
        cls.out = nvivo.write(st, cls.L, "9.9.9")
        cls.path = os.path.join(cls.L, "nvivo", nvivo.file_name(st.p))
        with zipfile.ZipFile(cls.path) as z:
            cls.names = z.namelist()
            cls.qde = z.read("project.qde")
            cls.files = {n: z.read(n) for n in cls.names}
        cls.root = ET.fromstring(cls.qde)

    @classmethod
    def tearDownClass(cls):
        cls.fake.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def find(self, path):
        return self.root.findall(path, NS)

    def test_01_it_is_in_the_locked_store_and_only_numbers_come_back(self):
        self.assertTrue(os.path.isfile(self.path))
        self.assertTrue(os.path.isfile(os.path.join(self.L, "nvivo", "READ-ME.txt")))
        for k, v in self.out["counts"].items():
            self.assertIsInstance(v, int, k)
        recs = [f for f in os.listdir(os.path.join(self.p["root"], "records")) if f.endswith("_nvivo.json")]
        d = model.read_json(os.path.join(self.p["root"], "records", recs[0]))
        self.assertEqual(sorted(d), ["counts", "ok", "step", "when"])
        # nothing of it in the project folder: no file, and none of the names the table replaces
        for folder, _dirs, files in os.walk(self.p["root"]):
            for f in files:
                self.assertFalse(f.lower().endswith("identifiable.qdpx"), f)
                if f.endswith((".json", ".txt", ".md", ".vtt")):
                    with open(os.path.join(folder, f), encoding="utf-8", errors="replace") as fh:
                        got = fh.read()
                    for leak in syn.LEAKS:
                        self.assertNotIn(leak, got, "%s in %s" % (leak, f))

    def test_02_every_interview_is_its_recording_with_a_transcript_beside_it(self):
        c = self.out["counts"]
        vids = self.find("q:Sources/q:VideoSource") + self.find("q:Sources/q:AudioSource")
        self.assertEqual((len(vids), c["interviews"], c["interviews with a recording"]), (7, 7, 7))
        self.assertEqual(self.find("q:Sources/q:TextSource"), [])
        for v in vids:
            path = v.get("path")
            self.assertTrue(path.startswith("absolute://"), path)
            self.assertEqual(path, v.get("currentPath"))
            rec = path[len("absolute://"):]
            self.assertTrue(os.path.isfile(rec), rec)
            self.assertTrue(os.path.abspath(rec).startswith(os.path.abspath(self.L)), rec)   # linked, not copied
            self.assertTrue(v.findall("q:Transcript", NS))
        self.assertFalse([n for n in self.names if n.lower().endswith((".mp4", ".m4a", ".mp3"))])

    def test_03_the_rows_are_tied_to_their_times_and_hold_the_real_tidied_wording(self):
        real = next(x for x in sitebuild.restored(self.st, self.L)[0]["sources"] if x["id"] == self.s["id"])["text"]
        v = next(v for v in self.find("q:Sources/*") if v.get("name") == self.s["name"])
        T = v.find("q:Transcript", NS)
        text = self.files["Sources/" + T.get("plainTextPath").split("//")[1]].decode("utf-8-sig")
        self.assertIn("Sources/" + T.get("richTextPath").split("//")[1], self.names)
        points = [(int(p.get("timeStamp")), int(p.get("position"))) for p in T.findall("q:SyncPoint", NS)]
        self.assertEqual(points, sorted(points))
        self.assertEqual(len({p[0] for p in points}), len(points))
        self.assertEqual(points[-1][1], len(text))
        lines = text.split("\n")[:-1]
        self.assertEqual(len(points), len(lines) + 1)
        starts = [0]
        for ln in lines:
            starts.append(starts[-1] + len(ln) + 1)
        self.assertEqual([p[1] for p in points], starts)
        # the first row of each turn opens with its speaker and begins at the turn's own time
        turns = parse_turns(real)
        self.assertEqual(points[0][0], int(round(turns[0]["t"] * 1000)))
        self.assertTrue(lines[0].startswith(turns[0]["speaker"] + ": "))
        joined = " ".join(lines)
        self.assertIn("Alasdair Fenwick", joined)                 # the real wording, put back
        self.assertIn("I filled in the forms", joined)            # the turn as corrected on the site
        self.assertNotIn("[former coordinator]", joined)

    def test_04_codings_are_on_whole_rows_cut_where_a_passage_begins_and_ends(self):
        c = self.out["counts"]
        self.assertEqual((c["passages"], c["codings"], c["passages not placed"], c["passages across rows"]),
                         (2, 2, 0, 1))
        v = next(v for v in self.find("q:Sources/*") if v.get("name") == self.s["name"])
        T = v.find("q:Transcript", NS)
        text = self.files["Sources/" + T.get("plainTextPath").split("//")[1]].decode("utf-8-sig")
        at = {p.get("guid"): int(p.get("position")) for p in T.findall("q:SyncPoint", NS)}
        sels = T.findall("q:TranscriptSelection", NS)
        self.assertEqual(len(sels), c["coded rows"])
        codes = {c.get("guid"): c.get("name") for c in self.root.iter("{%s}Code" % qdpx.NS)}
        got = {}
        for s in sels:
            words = text[at[s.get("fromSyncPoint")]:at[s.get("toSyncPoint")]].strip()
            name = codes[s.find("q:Coding/q:CodeRef", NS).get("targetGUID")]
            got.setdefault(name, []).append(words)
        self.assertEqual(got["Money"], ["We had forty dollars in the first account."])
        self.assertEqual(len(got["Beginnings"]), 2)
        self.assertTrue(got["Beginnings"][0].startswith("There were"))
        real = next(x for x in sitebuild.restored(self.st, self.L)[0]["sources"] if x["id"] == self.s["id"])["text"]
        self.assertTrue(got["Beginnings"][1].startswith(parse_turns(real)[2]["speaker"] + ": "))   # a whole row: the
        t = parse_turns(real)[2]                                   # passage ends inside the turn, and so does the row
        self.assertLess(len(got["Beginnings"][1]), len(real[t["body"]:t["end"]]))
        self.assertIn("Alasdair Fenwick", got["Beginnings"][1])    # whole, though the passage ended inside the name's place
        # the note on a coding is in a memo for its interview
        memo = [n for n in self.find("q:Notes/q:Note") if n.get("name").startswith("Coding notes")]
        self.assertEqual(len(memo), 1)
        self.assertIn("the first sum", memo[0].find("q:PlainTextContent", NS).text)
        self.assertIn("Beginnings > Money", memo[0].find("q:PlainTextContent", NS).text)

    def test_05_a_case_for_each_interview_with_its_group_and_a_set_for_each_group(self):
        cases = self.find("q:Cases/q:Case")
        self.assertEqual(len(cases), 7)
        ids = {v.get("guid") for v in self.find("q:Sources/*")}
        for case in cases:
            self.assertIn(case.find("q:SourceRef", NS).get("targetGUID"), ids)
            self.assertEqual(len(case.findall("q:VariableValue", NS)), 2)
        groups = [g for g in self.st.p.groups if any(s.get("group") == g["code"] for s in self.st.sources)]
        sets = self.find("q:Sets/q:Set")
        self.assertEqual(len(sets), len(groups))
        self.assertEqual(sum(len(s.findall("q:MemberSource", NS)) for s in sets),
                         len([s for s in self.st.sources if s.get("group")]))

    @unittest.skipUnless(has("lxml"), "lxml is not installed")
    def test_06_it_is_valid_against_the_schema(self):
        r = qdpx.validate(self.qde)
        self.assertEqual(r["state"], "valid", r.get("problems"))
        self.assertEqual(self.out["validated"], "valid")

    def test_07_no_part_and_no_memo_is_longer_than_nvivo_takes(self):
        st = Study(self.p["root"])
        with st.lock:
            rpic = sitebuild.restored(st, self.L)[0]
        recs = {s["id"]: ("video", "C:\\x\\%s.mp4" % s["id"]) for s in rpic["sources"]}
        _qde, payload, counts = nvivo.build(rpic, recs, "9", part_chars=2000)
        self.assertGreater(counts["transcript parts"], 7)
        self.assertLessEqual(counts["largest part (characters)"], 2000)
        self.assertEqual(max(len(v.decode("utf-8-sig")) for k, v in payload.items() if k.endswith(".txt")),
                         counts["largest part (characters)"])
        pieces = nvivo.memo_pieces("T", "intro\n\n", ["x" * 5000] * 7)
        self.assertGreater(len(pieces), 1)
        self.assertTrue(all(len(body) <= nvivo.MEMO_CHARS for _t, body in pieces))

    def test_08_an_interview_with_no_recording_is_a_text_coded_by_position(self):
        st = Study(self.p["root"])
        with st.lock:
            rpic = sitebuild.restored(st, self.L)[0]
        qde, payload, counts = nvivo.build(rpic, {}, "9")
        self.assertEqual((counts["interviews without a recording"], counts["interviews with a recording"]), (7, 0))
        root = ET.fromstring(qde)
        src = next(s for s in root.findall("q:Sources/q:TextSource", NS) if s.get("name") == self.s["name"])
        text = payload["Sources/" + src.get("plainTextPath").split("//")[1]].decode("utf-8")
        got = [text[int(x.get("startPosition")):int(x.get("endPosition"))]
               for x in src.findall("q:PlainTextSelection", NS)]
        self.assertIn("We had forty dollars in the first account.", got)
        if has("lxml"):
            r = qdpx.validate(qde.replace(qdpx.MODIFIED.encode("ascii"), b"2026-12-09T00:00:00Z"))
            self.assertEqual(r["state"], "valid", r.get("problems"))

    def test_09_the_same_project_gives_the_same_file_and_the_page_knows_when_it_is_out_of_date(self):
        st = Study(self.p["root"])
        with st.lock:
            rpic = sitebuild.restored(st, self.L)[0]
            d = nvivo.status(st, self.L)
        recs = {s["id"]: ("video", "C:\\x\\%s.mp4" % s["id"]) for s in rpic["sources"]}
        self.assertEqual(nvivo.build(rpic, recs, "9")[:2], nvivo.build(rpic, recs, "9")[:2])
        self.assertTrue(d["exists"] and not d["stale"], d)
        self.assertNotIn("fingerprint", d)
        a = st.text(self.s).index("neighbours with a wheelbarrow")
        st.add_codings(self.s["id"], a, a + 10, [st.codes[0]["id"]], "")
        with st.lock:
            self.assertTrue(nvivo.status(st, self.L)["stale"])

    def test_10_it_refuses_without_a_locked_store_and_from_the_command_line_prints_counts_only(self):
        with self.assertRaises(model.ModelError):
            nvivo.write(self.st, "", "9")
        out = io.StringIO()
        with redirect_stdout(out):
            qualcite.main(["--machine", self.p["machine"], "nvivo", self.p["root"]])
        text = out.getvalue()
        self.assertIn("interviews with a recording: 7", text)
        for leak in syn.LEAKS:
            self.assertNotIn(leak, text)


if __name__ == "__main__":
    unittest.main()
