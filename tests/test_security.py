#!/usr/bin/env python3
"""Tests of four things put right in 6.4.0 (docs/DESIGN-history.md section 24; docs/security).

    1  A site shows nothing without the pass.
    2  The workflow gives its key only to its own window.
    3  A name typed on the site is replaced before it reaches the project.
    4  The project file cannot point outside the project folder.

The checks of 3 and 4 are here; those of 1 and 2 are in tests/test_site.py and tests/test_app.py
(Requests), and Gatehouse's in tests/test_gatehouse.py. Each fails on Qualcite 6.3.1. The invented study only.

    python -B -m unittest tests.test_security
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
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "app"))
import make_synthetic_study as syn      # noqa: E402
import exchange                         # noqa: E402
import model                            # noqa: E402
import sources                          # noqa: E402
from study import Study                 # noqa: E402


def link_folder(link, target):
    """A link at `link` to the folder `target`: a junction on Windows (which any account may
    make), a symbolic link elsewhere. False where it cannot be made."""
    try:
        if os.name == "nt":
            return subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True).returncode == 0
        os.symlink(target, link)
        return True
    except OSError:
        return False


def unlink_folder(link):
    try:
        os.rmdir(link) if os.name == "nt" else os.remove(link)
    except OSError:
        pass


def names_in(folder, leaks):
    """The real names of the invented study found in the files of a folder."""
    found = set()
    for d, _dirs, files in os.walk(folder):
        for name in files:
            with open(os.path.join(d, name), encoding="utf-8", errors="replace") as f:
                text = f.read()
            found |= {leak for leak in leaks if leak in text}
    return sorted(found)


class TheProjectFileCannotPointOutside(unittest.TestCase):
    """Fix 4. The project file is plain text in a folder an AI may be given. One line changed
    in it, or a link put where a text should be, made 'Write the AI export' copy a raw
    transcript out of the locked store (found 2026-12-24)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-sec-")
        self.p = syn.copy_of(os.path.join(self.tmp, "study"), "anonymised", quiet=True)
        self.root = self.p["root"]
        st = Study(self.root)
        sources.bring_in(st, "auto")
        self.file = os.path.join(self.root, model.PROJECT_FILE)
        self.locked = model.Machine(self.p["machine"]).locked_for(st.p)
        raw = sorted(n for n in os.listdir(os.path.join(self.locked, "raw")) if n.endswith(".vtt"))[0]
        self.raw = os.path.join(self.locked, "raw", raw)
        with open(self.raw, "rb") as f:
            self.raw_was = f.read()
        self.export = os.path.join(self.root, "ai_export")

    def tearDown(self):
        unlink_folder(os.path.join(self.root, "ai_export"))
        shutil.rmtree(self.tmp, ignore_errors=True)

    def change(self, **keys):
        with open(self.file, encoding="utf-8") as f:
            d = json.load(f)
        d["sources"][0].update(keys)
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump(d, f)
        return d["sources"][0]

    def nothing_out(self):
        self.assertEqual(names_in(self.export, syn.LEAKS), [])
        with open(self.raw, "rb") as f:
            self.assertEqual(f.read(), self.raw_was)             # and the raw transcript is as it was

    def test_the_export_is_written_from_a_project_as_qualcite_leaves_it(self):
        r = exchange.ai_export(Study(self.root))
        self.assertEqual((r["sources"], r["not_built_yet"]), (4, 0))
        self.nothing_out()

    def test_a_text_that_names_a_raw_transcript_is_refused(self):
        rel = os.path.relpath(self.raw, self.root).replace(os.sep, "/")
        src = self.change(text=rel)
        with self.assertRaises(model.ModelError) as got:
            exchange.ai_export(Study(self.root))
        said = str(got.exception)
        self.assertIn("changed by something other than Qualcite", said)
        self.assertIn(src["name"], said)                         # it names the interview
        self.assertNotIn("Qualcite-locked", said)                # and not the place it was pointed at
        self.nothing_out()

    def test_other_shapes_qualcite_does_not_write_are_refused(self):
        with open(self.file, encoding="utf-8") as f:
            good = f.read()
        was = json.loads(good)["sources"][0]
        for keys in ({"text": "work/text/../../qualcite-project.json"}, {"text": "/etc/passwd"},
                     {"text": "C:/Windows/win.ini"}, {"text": "work\\text\\" + was["id"] + ".txt"},
                     {"text": ["work", "text"]}, {"file": "../x_anon.vtt"}, {"file": "sub/x_anon.vtt"},
                     {"file": "C:x_anon.vtt"}, {"file": "x_anon.vtt:stream"}, {"file": "notes.txt"},
                     {"id": "../../x"}, {"id": "a/b"}, {"id": ""}, {"id": 7}):
            self.change(**keys)
            with self.assertRaises(model.ModelError, msg=str(keys)):
                Study(self.root)
            with open(self.file, "w", encoding="utf-8") as f:
                f.write(good)
        self.assertEqual(len(Study(self.root).sources), 4)       # put back, it opens

    def a_link_at_a_text(self, make):
        st = Study(self.root)
        path = st.text_path(st.sources[0])
        os.remove(path)
        try:
            make(self.raw, path)
        except (OSError, NotImplementedError) as err:
            self.skipTest("this account cannot make that kind of link here (%s)" % type(err).__name__)
        st = Study(self.root)
        with self.assertRaises(model.ModelError) as got:
            exchange.ai_export(st)
        self.assertIn("link", str(got.exception))
        with self.assertRaises(model.ModelError):
            st.text(st.sources[0])
        with self.assertRaises(model.ModelError):                # nor is it written through
            sources.bring_in(Study(self.root), "auto")
        self.nothing_out()
        os.remove(path)

    def test_a_symbolic_link_where_a_text_should_be_is_refused(self):
        self.a_link_at_a_text(os.symlink)

    def test_a_hard_link_where_a_text_should_be_is_refused(self):
        self.a_link_at_a_text(os.link)

    def test_a_link_where_a_transcript_should_be_is_refused(self):
        st = Study(self.root)
        path = sources.vtt_of(st, st.sources[0])
        os.remove(path)
        try:
            os.link(self.raw, path)
        except (OSError, NotImplementedError) as err:
            self.skipTest("this account cannot make a hard link here (%s)" % type(err).__name__)
        with self.assertRaises(model.ModelError):
            sources.bring_in(Study(self.root), "auto")
        self.nothing_out()

    def test_a_folder_of_the_project_that_is_a_link_is_refused(self):
        raw = os.path.join(self.locked, "raw")
        before = sorted(os.listdir(raw))
        for name, act in (("ai_export", exchange.ai_export), ("work", exchange.ai_export),
                          ("anonymised", lambda st: sources.bring_in(st, "auto"))):
            folder = os.path.join(self.root, name)
            aside = folder + "-aside"
            if os.path.isdir(folder):
                os.rename(folder, aside)
            if not link_folder(folder, raw):
                self.skipTest("this account cannot make a link to a folder here")
            try:
                with self.assertRaises(model.ModelError, msg=name) as got:
                    act(Study(self.root))
                self.assertIn("link", str(got.exception))
            finally:
                unlink_folder(folder)
                if os.path.isdir(aside):
                    os.rename(aside, folder)
        self.assertEqual(sorted(os.listdir(raw)), before)        # nothing was written into the place it led to
        self.nothing_out()

    def test_writing_replaces_a_link_and_never_writes_through_it(self):
        target = os.path.join(self.tmp, "elsewhere.txt")
        with open(target, "w", encoding="utf-8") as f:
            f.write("as it was")
        for make in (os.link, os.symlink):
            for name in ("a.txt", "a.txt.tmp"):                  # where the file goes, and where it is written first
                path = os.path.join(self.root, "work", name)
                try:
                    make(target, path)
                except (OSError, NotImplementedError):
                    continue
                model.write_text(os.path.join(self.root, "work", "a.txt"), "new words")
                model.write_json(os.path.join(self.root, "work", "a.txt"), {"new": "words"})
                with open(target, encoding="utf-8") as f:
                    self.assertEqual(f.read(), "as it was", "%s %s" % (make.__name__, name))
                os.remove(os.path.join(self.root, "work", "a.txt"))

    def test_no_writer_in_the_project_folder_writes_through_a_link_put_where_it_writes_first(self):
        """Found by the review of 2026-12-24: writers with a temporary name of their own."""
        import draft
        import handover
        import qdpx
        st = Study(self.root)
        exchange.ai_export(st)
        target = os.path.join(self.tmp, "elsewhere.txt")

        def plant(*parts):
            with open(target, "w", encoding="utf-8") as f:
                f.write("as it was")
            path = os.path.join(self.root, *parts)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if os.path.lexists(path):
                os.remove(path)
            try:
                os.link(target, path)
            except (OSError, NotImplementedError) as err:
                self.skipTest("this account cannot make a hard link here (%s)" % type(err).__name__)

        def unharmed(what):
            with open(target, encoding="utf-8") as f:
                self.assertEqual(f.read(), "as it was", what)
        plant("ai_export", "holds.json.part")
        exchange.note_holds(st, 3, 4)
        unharmed("holds.json")
        plant("qdpx", qdpx.file_name(st.p) + ".writing")
        st.add_code("A code, so that the file is written again")
        qdpx.write(st, "0")
        unharmed("the .qdpx file")
        plant("work", "x.json.tmp")
        draft._save(os.path.join(self.root, "work", "x.json"), {"a": 1})
        unharmed("draft._save")
        plant("ai_export", "HOW-TO-CODE.md")
        plant("ai_export", "codebook.md")
        plant("ai_export", "turns", "planted.txt")
        try:
            handover.ready_code(st, "0")
        except model.ModelError:
            pass                                         # refused outright, where the link is seen first
        unharmed("the export's own files")
        for parts in (("ai_export", "HOW-TO-CODE.md"), ("ai_export", "codebook.md")):
            if os.path.lexists(os.path.join(self.root, *parts)):
                os.remove(os.path.join(self.root, *parts))
        import datetime
        for k in range(3):                               # the next seconds' backups
            when = (datetime.datetime.now() + datetime.timedelta(seconds=k)).strftime("%Y%m%d-%H%M%S")
            with open(target, "w", encoding="utf-8") as f:
                f.write("as it was")
            path = os.path.join(self.root, "backups", "project-%s.json" % when)
            if not os.path.lexists(path):
                os.link(target, path)
        st.backup()
        unharmed("a backup of the project file")

    def test_gatehouse_is_not_started_on_an_old_folder_that_is_a_link(self):
        """Found by the same review: the folder's old name, `workshop`, renamed at the start."""
        st = Study(self.root)
        exchange.ai_export(st)
        elsewhere = os.path.join(self.tmp, "elsewhere")
        os.makedirs(elsewhere)
        if not link_folder(os.path.join(self.root, "workshop"), elsewhere):
            self.skipTest("this account cannot make a link to a folder here")
        try:
            r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "gatehouse", "gatehouse.py"), "--export",
                                self.export, "--own", os.path.join(self.root, "gatehouse"), "--kept-in",
                                os.path.join(self.tmp, "kept"), "--stay"], capture_output=True, text=True, timeout=60,
                               stdin=subprocess.DEVNULL)
            self.assertEqual(os.listdir(elsewhere), [], r.stdout + r.stderr)      # nothing was written where it led
            self.assertFalse(os.path.lexists(os.path.join(self.root, "gatehouse")) and
                             os.path.isdir(os.path.join(self.root, "workshop")) is False)
        finally:
            unlink_folder(os.path.join(self.root, "workshop"))
            unlink_folder(os.path.join(self.root, "gatehouse"))

    def test_gatehouse_is_not_started_on_a_linked_folder(self):
        import gatehousedoor
        st = Study(self.root)
        exchange.ai_export(st)
        self.assertIn(os.path.join(self.root, "ai_export"), gatehousedoor.command(st.p))
        shutil.rmtree(self.export)
        if not link_folder(self.export, os.path.join(self.locked, "raw")):
            self.skipTest("this account cannot make a link to a folder here")
        with self.assertRaises(model.ModelError):
            gatehousedoor.command(st.p)
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "gatehouse", "gatehouse.py"), "--export",
                            self.export, "--own", os.path.join(self.root, "gatehouse"), "--kept-in",
                            os.path.join(self.tmp, "kept")], capture_output=True, text=True, timeout=60,
                           stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("not started", r.stdout)
        self.assertIn("link", r.stdout)


class ANameTypedOnTheSiteIsReplaced(unittest.TestCase):
    """Fix 3. A code's name and description and a coding's note are typed on the site, where
    the interviews are read with real names, and kept in the project file, which is in the
    folder an AI may be given. Until 6.4.0 they were kept as typed (found 2026-12-24)."""
    NAME = "Dorothea Pemberton"                      # a participant of the invented study: the table holds her

    @classmethod
    def setUpClass(cls):
        from test_app import Server
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-sec-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        cls.root = cls.p["root"]
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.root).id
        cls.P = "/api/p/%s/" % cls.pid
        cls.s.post(cls.P + "prep/finish", {"mode": "auto"})
        cls.site = cls.s.site(cls.pid)
        cls.locked = model.Machine(cls.p["machine"]).locked_for(model.Project(cls.root))
        cls.sid = model.Project(cls.root).sources[0]["id"]

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def in_the_project(self, word):
        """The files of the project folder that hold the word (a .qdpx is looked into)."""
        from test_app import everything_in
        timer = self.site.desk._timer
        if timer is not None:
            timer.join(30)                           # the .qdpx file follows a change by a moment
        return sorted(os.path.relpath(path, self.root) for path, text in everything_in(self.root) if word in text)

    def code(self, cid):
        return next(c for c in self.site.get("state")["codes"] if c["id"] == cid)

    def test_a_codes_name_and_description(self):
        r = self.site.post("code", {"name": "What %s said" % self.NAME, "description": "As Dorothea put it."})
        self.assertEqual(r["replaced"], 2)
        c = self.code(r["id"])
        self.assertNotIn("Dorothea", c["name"] + c["description"])
        self.assertTrue(c["name"].startswith("What ") and c["name"].endswith(" said"), c["name"])
        r2 = self.site.post("code/update", {"id": r["id"], "name": "Dorothea again", "description": "about Pemberton? No: Dorothea"})
        self.assertGreaterEqual(r2["replaced"], 2)
        self.assertNotIn("Dorothea", self.code(r["id"])["name"] + self.code(r["id"])["description"])
        self.s.post(self.P + "ai/export")
        self.assertEqual(self.in_the_project("Dorothea"), [])
        self.site.post("code/delete", {"id": r["id"]})

    def test_a_codings_note(self):
        cid = self.site.post("code", {"name": "Notes"})["id"]
        self.assertNotIn("replaced", self.site.post("code", {"name": "No name in this one"}))
        r = self.site.post("coding", {"source": self.sid, "start": 5, "end": 60, "codes": [cid],
                                      "note": "spoken by %s" % self.NAME})
        self.assertEqual((r["added"], r["replaced"]), (1, 1))
        got = self.site.get("source/" + self.sid)["codings"]
        self.assertEqual(len(got), 1)
        self.assertNotIn("Dorothea", got[0]["note"])
        r = self.site.post("coding/update", {"id": got[0]["id"], "note": "Dorothea, again"})
        self.assertEqual(r["replaced"], 1)
        self.assertNotIn("Dorothea", self.site.get("source/" + self.sid)["codings"][0]["note"])
        self.assertEqual(self.in_the_project("Dorothea"), [])
        self.site.post("code/delete", {"id": cid})

    def test_two_codes_in_one_place_are_not_left_with_one_name(self):
        first = self.site.post("code", {"name": "Dorothea"})
        self.assertEqual(first["replaced"], 1)
        became = self.code(first["id"])["name"]
        status, _h, body = self.site.raw("POST", "/_qualcite/code", {"name": "Dorothea Pemberton"},
                                         {"Cookie": self.site.cookie, "X-From-Site": "1"})
        said = json.loads(body.decode("utf-8"))["error"]
        self.assertEqual(status, 400)
        self.assertIn("already a code called that there", said)
        self.assertIn(became, said)
        self.assertNotIn("Dorothea", said)
        other = self.site.post("code", {"name": "Another"})["id"]
        status, _h, body = self.site.raw("POST", "/_qualcite/code/update", {"id": other, "name": "DOROTHEA"},
                                         {"Cookie": self.site.cookie, "X-From-Site": "1"})
        self.assertEqual(status, 400, body)
        self.assertEqual(self.code(other)["name"], "Another")
        for cid in (first["id"], other):
            self.site.post("code/delete", {"id": cid})

    def test_only_what_the_table_holds_is_replaced(self):
        """The limit, as Help says it: a name the table does not hold passes, and a word with a
        capital is not held back, since the names of codes are full of them."""
        r = self.site.post("code", {"name": "Zorblatt Quince and Trust"})
        self.assertNotIn("replaced", r)
        self.assertEqual(self.code(r["id"])["name"], "Zorblatt Quince and Trust")
        self.site.post("code/delete", {"id": r["id"]})

    def test_with_no_table_to_read_nothing_typed_is_kept(self):
        table = os.path.join(self.locked, model.TABLE_NAME)
        os.rename(table, table + ".aside")
        try:
            status, _h, body = self.site.raw("POST", "/_qualcite/code", {"name": "A plain code"},
                                             {"Cookie": self.site.cookie, "X-From-Site": "1"})
            self.assertEqual(status, 400)
            self.assertIn("Anonymisation Table", json.loads(body.decode("utf-8"))["error"])
            self.assertEqual([c for c in self.site.get("state")["codes"] if c["name"] == "A plain code"], [])
        finally:
            os.rename(table + ".aside", table)

    def test_what_was_typed_before_is_replaced_when_the_export_is_written(self):
        from study import Study
        st = Study(self.root)
        cid = st.add_code("Mentioned by Dorothea", description="Dorothea Pemberton's phrase")      # as 6.3.1 kept it
        st.add_codings(self.sid, 5, 60, [cid], note="Dorothea said it")
        self.assertNotEqual(self.in_the_project("Dorothea"), [])
        r = self.s.post(self.P + "ai/export")
        self.assertEqual(r["names_replaced"], 3)
        self.assertEqual(self.in_the_project("Dorothea"), [])
        kept = [n for n in os.listdir(os.path.join(self.locked, "backups")) if n.startswith("codebook-before-names-replaced-")]
        self.assertEqual(len(kept), 1)                            # as it was, in the locked store and nowhere else
        with open(os.path.join(self.locked, "backups", kept[0]), encoding="utf-8") as f:
            self.assertIn("Mentioned by Dorothea", f.read())
        self.assertNotIn("names_replaced", self.s.post(self.P + "ai/export"))     # and nothing more to replace
        self.site.post("code/delete", {"id": cid})

    def test_an_answer_nested_too_deeply_is_refused_in_plain_words(self):
        import answers
        for text in ("[" * 100000, '{"a":' * 100000):
            with self.assertRaises(answers.NotRead) as got:
                answers.parse(text)
            self.assertIn("nested", str(got.exception))


if __name__ == "__main__":
    unittest.main()
