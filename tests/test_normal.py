#!/usr/bin/env python3
"""Tests on step 3 of the build of version 3 (docs/DESIGN-history.md section 16, "Step 3 as built"):
the normal-form column put to use, normalising, and placeholders.

    python -B -m unittest tests.test_normal -v

Run on the synthetic study with its two harder interviews. Every name in it is invented.
Needs openpyxl.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIPE = os.path.join(ROOT, "app", "pipeline")
for d in (os.path.join(ROOT, "tools"), os.path.join(ROOT, "app"), PIPE):
    if d not in sys.path:
        sys.path.insert(0, d)
import make_synthetic_study as syn      # noqa: E402
import anon_table as at                 # noqa: E402
import anonymise_vtt as av              # noqa: E402
import draft                            # noqa: E402
import model                            # noqa: E402
import tidy                             # noqa: E402

LEO = "GMT20260316-020000_Recording.transcript.vtt"
GROUPS = [g["code"] for g in syn.GROUPS]
GARDEN, COUNCIL = "[community garden A]", "[local council A]"


def run(script, *args):
    return subprocess.run([sys.executable, "-B", os.path.join(PIPE, script)] + list(args),
                          capture_output=True, text=True)


class Normalising(unittest.TestCase):
    """The table as a researcher would have it after step 2: the key, and the rows for the
    mishearings of the harder interview, each with its normal form."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-normal-")
        cls.p = p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True, hard=True)
        machine = model.Machine(p["machine"])
        cls.prep = prep = model.Prepare(model.Project(p["root"]), machine)
        for sheet, term, sub, kw in (
                ("Organisations", "Walter Brook", GARDEN, {"normal": "Wattlebrook"}),
                ("Organisations", "Wattle Brooke", GARDEN, {"normal": "Wattlebrook"}),
                ("Organisations", "Heather", COUNCIL, {"normal": "Quillfeather", "only": LEO + "#8",
                                                       "source": "local model", "reviewed": True}),
                ("Normal forms", "hoogle culture", "", {"normal": "hugelkultur"})):
            r = prep.add(sheet, term, sub, "test", **kw)
            assert r["ok"] and r["counts"]["rows added"] == 1, r["out"]
        cls.applied = prep.apply()
        assert cls.applied["ok"], cls.applied["out"]
        cls.turns = av.Turns(p["table"], GROUPS)
        cls.raw = {os.path.basename(f): at.read_vtt(f) for f in at.list_vtt(p["raw"])}
        cls.norm = {f: cls.turns.normalise(c, at.participant_code_from_filename(f), f) for f, c in cls.raw.items()}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def anonymised(self, f, cues):
        t = self.turns
        r = av.anonymise_cues(cues, at.participant_code_from_filename(f), t.table, t.kept, t.shared, t.regex,
                              t.terms_any, f)
        self.assertFalse(r["skipped"])
        return [c["text"] for c in r["cues"]]

    def leo(self):
        return {c["n"]: c["text"] for c in self.norm[LEO]["cues"]}

    # ---- what step 3 of the Workflow writes
    def test_01_apply_writes_a_normalised_transcript_for_each_and_says_only_numbers(self):
        folder = os.path.join(self.p["locked"], "normalised")
        names = sorted(os.listdir(folder))
        self.assertEqual(len(names), len(self.raw))
        self.assertTrue(all(n.endswith("_norm.vtt") for n in names))
        anon = sorted(n[:-len("_anon.vtt")] for n in os.listdir(self.p["anonymised"]) if n.endswith("_anon.vtt"))
        self.assertEqual(sorted(n[:-len("_norm.vtt")] for n in names), anon)
        c = self.applied["counts"]
        self.assertEqual(c["wordings set to their normal form"], sum(r["changed"] for r in self.norm.values()))
        self.assertEqual(c["transcripts with a wording set to its normal form"],
                         len([r for r in self.norm.values() if r["changed"]]))
        self.assertTrue(all(isinstance(v, int) for v in c.values()))
        self.assertEqual(c["normal forms whose own row has a different substitution"], 0)
        k = self.prep.check()
        self.assertTrue(k["ok"], k["out"])
        self.assertEqual(k["counts"]["normal forms whose own row has a different substitution"], 0)
        self.assertGreater(k["counts"]["terms"], 20)
        self.assertFalse([n for n in os.listdir(self.p["root"]) if "norm" in n.lower()])
        self.assertEqual(model.find_identifiable(self.p["root"]), {})

    def test_02_the_file_on_disk_is_the_raw_transcript_with_normal_forms_and_nothing_else_changed(self):
        on_disk = at.read_vtt(os.path.join(self.p["locked"], "normalised", "VOL_Edwin_norm.vtt"))
        raw, norm = self.raw[LEO], self.norm[LEO]["cues"]
        self.assertEqual([c["text"] for c in on_disk], [c["text"] for c in norm])
        self.assertEqual([(c["start"], c["end"], c["speaker"]) for c in on_disk],
                         [(c["start"], c["end"], c["speaker"]) for c in raw])
        changed = [c["n"] for c, d in zip(raw, norm) if c["text"] != d["text"]]
        self.assertEqual(changed, [5, 6, 8, 10])

    def test_01b_opening_the_table_check_writes_it_afresh_from_the_table(self):
        import qualcite
        was = qualcite.DESK.machine_file
        qualcite.DESK.machine_file = self.p["machine"]
        try:
            path = os.path.join(self.p["audit"], "table_check.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write("# Table check, long ago\n")
            st = qualcite.Study(self.p["root"])
            self.assertIn("opened", qualcite.open_here(st, "check"))
            with open(path, encoding="utf-8") as f:
                text = f.read()
            self.assertNotIn("long ago", text)
            self.assertIn("## Normal forms with a row of their own that has a different substitution", text)
        finally:
            qualcite.DESK.machine_file = was

    # ---- the wordings
    def test_03_a_mishearing_is_set_to_the_normal_form_of_its_row(self):
        t = self.leo()
        self.assertEqual(t[5], "When I started at Wattlebrook nobody explained the roster.")
        self.assertEqual(t[6], "The people at Wattlebrook are kind, though.")

    def test_04_a_row_with_no_normal_form_writes_its_own_wording_which_puts_capitals_right(self):
        self.assertIn("so the QGA wrote back", self.leo()[8])
        # ... and a wording whose row has no normal form is otherwise left as it is
        r = self.norm["GMT20260302-010512_Recording.transcript.vtt"]
        self.assertTrue(any("Alistair Fennick" in c["text"] for c in r["cues"]))
        self.assertEqual(r["changed"], 0)

    def test_05_a_row_limited_to_its_cues_is_applied_there_and_nowhere_else(self):
        t = self.leo()
        self.assertTrue(t[8].startswith("The letter from Quillfeather said the lease was safe"))
        self.assertEqual(t[4], "My neighbour Heather waters my plot when I'm away, and she told me about it.")

    def test_06_a_wording_that_is_kept_is_set_to_its_normal_form_and_replaced_by_nothing(self):
        self.assertEqual(self.leo()[10], "The hugelkultur bed is the best thing we ever did.")
        twin = self.anonymised(LEO, self.norm[LEO]["cues"])
        self.assertEqual(twin[9], "The hugelkultur bed is the best thing we ever did.")

    def test_07_normalising_twice_changes_nothing_more(self):
        for f, r in self.norm.items():
            again = self.turns.normalise(r["cues"], at.participant_code_from_filename(f), f)
            self.assertEqual([c["text"] for c in again["cues"]], [c["text"] for c in r["cues"]], f)

    # ---- the twin: the same replacements from the normalised wording as from Zoom's
    def test_08_the_normalised_wording_is_anonymised_to_what_the_raw_wording_is(self):
        n = 0
        for f, raw in self.raw.items():
            a, b = self.anonymised(f, raw), self.anonymised(f, self.norm[f]["cues"])
            for x, y in zip(a, b):
                self.assertEqual(x.replace("hoogle culture", "hugelkultur"), y, f)
                n += 1
        self.assertGreater(n, 60)
        leaks = [w for w in syn.LEAKS + syn.HARD_LEAKS if w not in ("ottoline", "Ottie", "saltbush", "beekeeper",
                                                                    "Tarragon")]
        for f in self.raw:
            text = " ".join(self.anonymised(f, self.norm[f]["cues"]))
            for w in leaks:
                self.assertNotIn(w, text, f)

    def test_09_the_anonymised_transcripts_are_what_they_were_without_normalising(self):
        out = os.path.join(self.tmp, "plain")
        r = run("anonymise_vtt.py", self.p["raw"], "--table", self.p["table"], "--out", out, "--audit",
                os.path.join(self.tmp, "plain-audit"), "--name-by-pseudonym", "--groups", ",".join(GROUPS))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("Normal forms written", r.stdout)
        names = sorted(n for n in os.listdir(out) if n.endswith("_anon.vtt"))
        self.assertEqual(len(names), len(self.raw))
        for n in names:
            with open(os.path.join(out, n), "rb") as a, open(os.path.join(self.p["anonymised"], n), "rb") as b:
                self.assertEqual(a.read(), b.read(), n)

    def test_10_the_audit_lists_what_was_set_to_its_normal_form(self):
        with open(os.path.join(self.p["audit"], LEO[:-4] + "_audit.md"), encoding="utf-8") as f:
            audit = f.read()
        part = audit.split("## Set to its normal form in the normalised transcript")[1].split("##")[0]
        for line in ("'Walter Brook' -> 'Wattlebrook' (1)", "'Heather' -> 'Quillfeather' (1)", "'Qga' -> 'QGA' (1)",
                     "'hoogle culture' -> 'hugelkultur' (1)"):
            self.assertIn(line, part)

    # ---- placeholders
    def test_11_every_wording_of_the_table_goes_behind_a_token_and_comes_back(self):
        t = self.turns
        words = {e["term"] for e in t.table.entries if len(e["term"]) > 3 and e["kind"] != "retained"}
        for f, r in self.norm.items():
            shown, tokens = tidy.hide(r["cues"], r["marks"])
            seen = " ".join(c["text"] for c in shown)
            for w in words:
                self.assertIsNone(re.search(r"(?<!\w)%s(?!\w)" % re.escape(w), seen), "%s in %s" % (w, f))
            self.assertEqual(len(set(tokens.values())), len(tokens))
            for c, d in zip(shown, r["cues"]):
                self.assertEqual(tidy.show(c["text"], tokens), d["text"])
                self.assertEqual((c["n"], c["start"], c["speaker"]), (d["n"], d["start"], d["speaker"]))

    def test_12_one_wording_one_token_and_the_forms_of_a_name_are_one_wording_by_now(self):
        r = self.norm[LEO]
        shown, tokens = tidy.hide(r["cues"], r["marks"])
        by = {v: k for k, v in tokens.items()}
        text = {c["n"]: c["text"] for c in shown}
        garden = by["Wattlebrook"]
        self.assertEqual(text[5], "When I started at %s nobody explained the roster." % garden)
        self.assertEqual(text[6], "The people at %s are kind, though." % garden)
        self.assertIn(garden + "?", text[3])
        self.assertNotEqual(by["Heather"], by["Quillfeather"])        # the neighbour, and the council at cue 8
        self.assertIn(by["Heather"], text[4])
        self.assertIn(by["Quillfeather"], text[8])
        self.assertIn(by["QGA"], text[8])
        self.assertIn(by["hugelkultur"], text[10])                    # a kept term is protected too
        # the numbering carries on through a transcript, a passage at a time
        codes = {}
        a, ta = tidy.hide(r["cues"][:5], r["marks"][:5], codes)
        b, tb = tidy.hide(r["cues"][5:], r["marks"][5:], codes)
        self.assertEqual([c["text"] for c in a + b], [c["text"] for c in shown])
        self.assertEqual(dict(ta, **tb), tokens)

    def test_13_a_tidied_answer_gets_its_names_back_and_a_spoiled_one_is_never_used(self):
        r = self.norm[LEO]
        shown, tokens = tidy.hide(r["cues"], r["marks"])
        cue = [c for c in shown if c["n"] == 8]
        good = cue[0]["text"].replace(", so", ". So")
        got = tidy.check_turn(cue, good)
        self.assertTrue(got["kept"], got["fails"])
        self.assertEqual(tidy.show(got["text"], tokens),
                         "The letter from Quillfeather said the lease was safe. So the QGA wrote back to thank them.")
        dropped = tidy.check_turn(cue, good.replace(next(iter(tidy.CODE_RX.findall(good))), "them"))
        self.assertIn("placeholders intact", dropped["fails"])
        self.assertIsNone(tidy.show("Then @@M999@@ rang.", tokens))
        with self.assertRaises(ValueError):
            tidy.hide([dict(r["cues"][0], text="He said @@M1@@ aloud.")], [[]])

    # ---- the table
    def test_14_a_normal_form_is_a_wording_of_its_row_even_with_no_row_of_its_own(self):
        tmp = os.path.join(self.tmp, "implied.xlsx")
        shutil.copy(self.p["table"], tmp)
        r = run("anon_table.py", "add", "--table", tmp, "--sheet", "Places", "--term", "Tarragon Layne",
                "--substitution", "[lane A]", "--normal", "Tarragon Lane")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        t = av.Turns(tmp, GROUPS)
        e = [e for e in t.table.entries if e["term"] == "Tarragon Lane"]
        self.assertEqual([(x["repl"], x.get("implied")) for x in e], [("[lane A]", True)])
        f = "GMT20260401-000000_Recording.transcript.vtt"
        r = av.anonymise_cues(self.raw[f], "", t.table, t.kept, t.shared, t.regex, t.terms_any, f)
        self.assertIn("or they come by [lane A].", r["cues"][4]["text"])
        self.assertEqual(t.table.model_rows(), [])
        self.assertEqual(self.turns.table.normal_clashes(), [])

    def test_15_check_reports_a_normal_form_whose_own_row_has_another_substitution(self):
        tmp = os.path.join(self.tmp, "clash.xlsx")
        shutil.copy(self.p["table"], tmp)
        r = run("anon_table.py", "add", "--table", tmp, "--sheet", "Organisations", "--term", "Kestrel Bridge",
                "--substitution", "[house B]", "--normal", "Kestrel Ridge")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = run("anon_table.py", "check", "--table", tmp)
        self.assertIn("Normal forms with a row of their own that has a different substitution: 1", r.stdout)
        self.assertNotIn("Kestrel", r.stdout)
        r = run("anon_table.py", "check", "--table", self.p["table"])
        self.assertIn("different substitution: 0", r.stdout)


class Capitals(unittest.TestCase):
    """A row that starts with a capital must match that capital; the rest of it matches in
    any case, and normalising writes it as the table has it."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-capitals-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True, hard=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def cues(self, *texts):
        return [{"n": i, "start": "00:00:%02d.000" % i, "end": "00:00:%02d.900" % i, "speaker": "Speaker 1", "text": t}
                for i, t in enumerate(texts, 1)]

    def test_01_the_rule_on_capitals(self):
        self.assertTrue(at.case_fits("QGA", False, "Qga"))
        self.assertFalse(at.case_fits("QGA", False, "qga"))
        self.assertFalse(at.case_fits("Cross", False, "cross"))
        self.assertTrue(at.case_fits("cross", True, "Cross"))
        self.assertTrue(at.case_fits("The Hub", False, "the Hub"))
        self.assertFalse(at.case_fits("The Hub", False, "the hub"))

    def test_02_what_normalising_writes(self):
        row = {"term": "QGA", "normal": "", "any_case": False, "derived": False}
        self.assertEqual(at.normal_of(row, "Qga"), "QGA")
        self.assertEqual(at.normal_of(dict(row, term="Walter Brook", normal="Wattlebrook"), "Walter brook"), "Wattlebrook")
        self.assertEqual(at.normal_of(dict(row, term="grade six", any_case=True), "Grade Six"), "Grade Six")
        self.assertEqual(at.normal_of(dict(row, term="Miriam", derived=True, any_case=True), "MIRIAM"), "MIRIAM")
        hub = dict(row, term="The Hub")
        self.assertEqual([at.normal_of(hub, w) for w in ("the hub", "The hub", "Hub")], ["the Hub", "The Hub", "Hub"])
        self.assertEqual(at.normal_of(dict(hub, term="The Hubb", normal="The Hub"), "the Hubb"), "the Hub")

    def test_03_a_wording_without_its_rows_capital_is_not_caught_and_can_have_a_row_of_its_own(self):
        tmp = os.path.join(self.tmp, "lower.xlsx")
        shutil.copy(self.p["table"], tmp)
        cues = self.cues("The qga met.", "Then the qga met again, and the Qga wrote.")
        t = av.Turns(tmp, GROUPS)
        r = av.anonymise_cues(cues, "", t.table, t.kept, t.shared, t.regex, t.terms_any, "x.vtt")
        self.assertEqual([c["text"] for c in r["cues"]],
                         ["The qga met.", "Then the qga met again, and the [gardens alliance A] wrote."])
        # limited to one cue: there and nowhere else, though its pattern matches in any case
        r = run("anon_table.py", "add", "--table", tmp, "--sheet", "Organisations", "--term", "qga", "--substitution",
                "[gardens alliance A]", "--normal", "QGA", "--only", "x.vtt#1")
        self.assertIn("Added to Organisations", r.stdout)
        t = av.Turns(tmp, GROUPS)
        r = av.anonymise_cues(cues, "", t.table, t.kept, t.shared, t.regex, t.terms_any, "x.vtt")
        self.assertEqual([c["text"] for c in r["cues"]],
                         ["The [gardens alliance A] met.", "Then the qga met again, and the [gardens alliance A] wrote."])
        n = t.normalise(cues, "", "x.vtt")
        self.assertEqual([c["text"] for c in n["cues"]], ["The QGA met.", "Then the qga met again, and the QGA wrote."])
        # everywhere: a row of its own beside the row it differs from only in its capitals
        r = run("anon_table.py", "add", "--table", tmp, "--sheet", "Organisations", "--term", "qga", "--substitution",
                "[gardens alliance A]", "--normal", "QGA")
        self.assertIn("Added to Organisations", r.stdout)
        r = run("anon_table.py", "add", "--table", tmp, "--sheet", "Organisations", "--term", "Qga", "--substitution",
                "[gardens alliance A]")
        self.assertIn("Already in the table", r.stdout)
        t = av.Turns(tmp, GROUPS)
        self.assertEqual(t.table.conflicts()[1], [])
        n = t.normalise(cues, "", "x.vtt")
        self.assertEqual([c["text"] for c in n["cues"]], ["The QGA met.", "Then the QGA met again, and the QGA wrote."])

    def test_04_drafting_gives_such_a_wording_a_row_and_leaves_alone_one_its_row_already_matches(self):
        table = at.Table(self.p["table"], GROUPS)
        f = "x.vtt"
        texts = {f: self.cues("We sit on the QGA.", "The qga met.", "Then the Qga wrote.",
                              "At wattlebrook community garden, mostly.")}
        misheard = {f: [{"text": "qga", "meant": "QGA", "cue": 2, "ordinary": False},
                        {"text": "Qga", "meant": "QGA", "cue": 3, "ordinary": False},
                        {"text": "wattlebrook community garden", "meant": "Wattlebrook Community Garden", "cue": 4,
                         "ordinary": False}]}
        rows, now, facts = draft.work_out(at, table, texts, {f: []}, misheard)
        self.assertEqual(now, [])
        by = {r["term"]: r for r in rows}
        self.assertEqual(sorted(by), ["qga", "wattlebrook community garden"])
        self.assertEqual((by["qga"]["substitution"], by["qga"]["normal"], by["qga"]["only"]),
                         ("[gardens alliance A]", "QGA", "x.vtt#2"))
        w = by["wattlebrook community garden"]
        self.assertEqual((w["substitution"], w["normal"], w["only"]), (GARDEN, "Wattlebrook Community Garden", ""))
        self.assertEqual(facts["of them wrong only in capitals or spacing"], 2)      # counted by wording
        self.assertEqual(facts["of them without the capital their row must match (given a row of their own)"], 2)


if __name__ == "__main__":
    unittest.main()
