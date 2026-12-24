#!/usr/bin/env python3
"""Tests on step 4 of the build of version 3 (docs/DESIGN-history.md section 16, "Step 4 as built"):
the wording tidied by the model on this computer, a piece at a time, with its checks.

    python -B -m unittest tests.test_tidying -v

Run on the synthetic study with its two harder interviews and the one with long turns.
Every name in it is invented. The model is the scripted stand-in (tests/fake_model.py): these
tests show what Qualcite does with a model's answers, not whether a real model gives good
ones (tools/measure_tidy.py is for that). Needs openpyxl.
"""
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIPE = os.path.join(ROOT, "app", "pipeline")
for d in (os.path.join(ROOT, "tools"), os.path.join(ROOT, "app"), PIPE, os.path.join(ROOT, "tests")):
    if d not in sys.path:
        sys.path.insert(0, d)
import make_synthetic_study as syn      # noqa: E402
import anon_table as at                 # noqa: E402
import draft                            # noqa: E402
import localmodel as lm                 # noqa: E402
import model                            # noqa: E402
import qualcite                         # noqa: E402
import tidy                             # noqa: E402
import tidying                          # noqa: E402
from fake_model import Fake             # noqa: E402

LEO = "GMT20260316-020000_Recording.transcript.vtt"
LONG = "GMT20260420-030000_Recording.transcript.vtt"
DOT = "GMT20260302-010512_Recording.transcript.vtt"
GARDEN = "[community garden A]"
# what Qwen3.5-9B wrote in Phase 0 when it was given the interviewer's question "What would you
# change?" (docs/PHASE-0.md section 5): it answered the question instead of tidying it
ANSWERED = ("I would change nothing. The passage contains no errors, hesitations, filler phrases, or formatting "
            "issues requiring correction. It is already a complete, grammatically correct sentence with proper "
            "capitalization and punctuation.")


def cues_of(text, speaker="A"):
    return [{"n": 1, "start": "00:00:01.000", "speaker": speaker, "text": text}]


def cue_list(*parts):
    """[(speaker, text)] as cues."""
    return [{"n": i, "start": "00:00:%02d.000" % i, "speaker": s, "text": t} for i, (s, t) in enumerate(parts, 1)]


class Pieces(unittest.TestCase):
    """The pieces are made by code, never by the model."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-pieces-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "raw", quiet=True, long=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def words(self, cues, piece):
        return sum(len(c["text"].split()) for c in cues[piece[0]:piece[1] + 1])

    def test_1_a_piece_never_crosses_a_change_of_speaker_and_every_cue_is_in_one(self):
        cues = at.read_vtt(os.path.join(self.p["raw"], LONG))
        for budget in (20, 40, 80, 150, 1000):
            ps = tidying.pieces_of(cues, budget)
            self.assertEqual([i for a, b in ps for i in range(a, b + 1)], list(range(len(cues))), budget)
            for a, b in ps:
                self.assertEqual(len({c["speaker"] for c in cues[a:b + 1]}), 1)

    def test_2_a_long_turn_is_cut_at_the_end_of_a_sentence(self):
        cues = at.read_vtt(os.path.join(self.p["raw"], LONG))
        whole = tidying.pieces_of(cues, 1000)
        ps = tidying.pieces_of(cues, 80)
        self.assertGreater(max(self.words(cues, p) for p in whole), 250)        # the study does have long turns
        self.assertGreater(len(ps), len(whole))
        self.assertLess(max(self.words(cues, p) for p in ps), 160)              # never more than twice the size
        for a, b in ps:
            inside_a_turn = b + 1 < len(cues) and cues[b + 1]["speaker"] == cues[b]["speaker"]
            if inside_a_turn and self.words(cues, (a, b)) < 160:
                self.assertRegex(cues[b]["text"], r"[.?!]$")

    def test_3_with_no_sentence_end_a_piece_is_closed_at_twice_its_size(self):
        cues = cue_list(*[("A", "and then we went on and on and on")] * 30)
        ps = tidying.pieces_of(cues, 40)
        self.assertGreater(len(ps), 3)
        self.assertLessEqual(max(self.words(cues, p) for p in ps), 88)

    def test_4_a_scrap_at_the_end_of_a_turn_stays_with_the_piece_before(self):
        cues = cue_list(("A", " ".join(["word"] * 39) + " end."), ("A", "Yes it did."), ("B", "Right."))
        self.assertEqual(tidying.pieces_of(cues, 40), [(0, 1), (2, 2)])
        cues = cue_list(("A", " ".join(["word"] * 39) + " end."), ("A", " ".join(["more"] * 9) + "."), ("B", "Right."))
        self.assertEqual(tidying.pieces_of(cues, 40), [(0, 0), (1, 1), (2, 2)])

    def test_5_the_model_is_told_which_tokens_the_passage_holds_or_that_it_holds_none(self):
        self.assertEqual(tidying.question("so we we went"), "Tokens in this passage: none\nPassage: so we we went")
        self.assertEqual(tidying.question("@@M5@@ told @@M1@@ and @@M5@@ laughed"),
                         "Tokens in this passage: @@M5@@ (2), @@M1@@ (1)\nPassage: @@M5@@ told @@M1@@ and @@M5@@ laughed")

    def test_6_the_prompt_is_a_file_and_its_rules_carry_no_token_to_copy(self):
        text = draft.prompt(tidying.PROMPT)
        self.assertTrue(text.startswith("JOB: turn"))
        rules, examples = text.split("Examples (invented).")
        self.assertEqual(tidy.CODE_RX.findall(rules), [])                        # nothing in the rules to copy
        self.assertIn("Tokens in this passage:", rules)
        self.assertIn("never put a token in its place", rules)
        self.assertIn("tidy it, never answer it", rules)
        self.assertIn("Tokens in this passage: none", examples)
        for block in re.findall(r"Tokens in this passage: ([^\n]*)\nPassage: ([^\n]*)\nReply: ([^\n]*)", examples):
            line, passage, reply = block                                        # each example obeys its own rule
            self.assertEqual("Tokens in this passage: " + line, tidying.tokens_line(tidy.CODE_RX.findall(passage)))
            self.assertEqual(sorted(tidy.CODE_RX.findall(passage)), sorted(tidy.CODE_RX.findall(reply)))
            self.assertEqual(tidy.check_turn(cues_of(passage), reply)["fails"], [], passage)
        with open(os.path.join(ROOT, "app", "prompts", "README.md"), encoding="utf-8") as f:
            self.assertIn("`%s.txt`" % tidying.PROMPT, f.read())


class NewChecks(unittest.TestCase):
    """The two checks added in step 4 for what a share cannot see (section 16, "Found in
    building step 1, for step 4")."""
    LONG_PASSAGE = ("so we started the roster in march and it never really worked because nobody had the time "
                    "and the council kept changing the rules on us every single year without telling anybody at "
                    "all so in the end we gave up on it and went back to the old way of doing things which was a "
                    "sheet of paper on the shed door that people signed when they felt like it and mostly they "
                    "did not feel like it but at least it was honest and it cost us nothing to keep going with")

    def test_1_a_sentence_added_to_a_long_passage_is_caught_by_the_run_of_new_words(self):
        self.assertGreater(len(self.LONG_PASSAGE.split()), 90)
        added = self.LONG_PASSAGE + " and then we all went home and had a cup of tea"
        r = tidy.check_turn(cues_of(self.LONG_PASSAGE), added)
        self.assertEqual(r["fails"], [tidy.NEW_RUN])              # under a quarter new: no share sees it
        self.assertFalse(r["kept"])
        self.assertEqual(r["text"], self.LONG_PASSAGE)

    def test_2_a_word_or_two_changed_is_not_a_run(self):
        light = self.LONG_PASSAGE.replace("gave up on it", "abandoned it").replace("so we started", "So we began")
        r = tidy.check_turn(cues_of(self.LONG_PASSAGE), light)
        self.assertEqual(r["fails"], [])
        self.assertLessEqual(r["run"], tidy.RUN)

    def test_3_the_question_the_model_answered_in_phase_0_is_caught(self):
        r = tidy.check_turn(cues_of("What would you change?"), ANSWERED)
        self.assertIn(tidy.NEW_RUN, r["fails"])
        self.assertIn(tidy.SHORT, r["fails"])
        self.assertEqual(r["text"], "What would you change?")
        # and a short answer to a short question, which brings no name, number or negation with it
        r = tidy.check_turn(cues_of("what would you change"), "you would change what")
        self.assertEqual(r["fails"], [tidy.SHORT])

    def test_4_a_short_passage_tidied_is_kept(self):
        for said, tidied in (("um yeah so I I think so", "Yeah, so I think so."),
                             ("what would you change", "What would you change?"),
                             ("Have you volunteered anywhere it was different?",
                              "Have you volunteered anywhere that was different?")):
            self.assertEqual(tidy.check_turn(cues_of(said), tidied)["fails"], [], said)

    def test_5_the_new_checks_have_names_the_report_counts_by(self):
        self.assertIn(tidy.NEW_RUN, tidy.CHECKS)
        self.assertIn(tidy.SHORT, tidy.CHECKS)


class Run(unittest.TestCase):
    """The whole of step 4 on the invented study, with the table as a researcher would have
    it after step 2."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-tidying-")
        cls.p = p = syn.copy_of(os.path.join(cls.tmp, "study"), "table", quiet=True, hard=True, long=True)
        cls.machine = model.Machine(p["machine"])
        cls.prep = prep = model.Prepare(model.Project(p["root"]), cls.machine)
        for sheet, term, sub, kw in (("Organisations", "Walter Brook", GARDEN, {"normal": "Wattlebrook"}),
                                     ("Organisations", "Wattle Brooke", GARDEN, {"normal": "Wattlebrook"}),
                                     ("Normal forms", "hoogle culture", "", {"normal": "hugelkultur"})):
            r = prep.add(sheet, term, sub, "test", **kw)
            assert r["ok"] and r["counts"]["rows added"] == 1, r["out"]
        cls.fake = Fake("faithful", key="k")
        cls.cfg = lm.Config(os.path.join(cls.tmp, "model.json"))
        cls.cfg.setup(cls.fake.url)
        cls.cfg.d["key"] = "k"
        cls.cfg.save()
        cls.first = tidying.run(prep, cls.cfg)
        cls.asked_first = len(cls.fake.asked)

    @classmethod
    def tearDownClass(cls):
        cls.fake.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def fresh(self, mode="faithful", **kw):
        """A locked store with no answers kept, and a scripted model of its own."""
        shutil.rmtree(os.path.join(self.p["locked"], "tidied"), ignore_errors=True)
        fake = Fake(mode, key="k", **kw)
        cfg = lm.Config(os.path.join(self.tmp, "model-%s.json" % mode))
        cfg.setup(fake.url)
        cfg.d["key"] = "k"
        cfg.save()
        self.addCleanup(fake.stop)
        return fake, cfg

    def rows(self, f):
        return tidying.load(self.p["locked"], f)["rows"]

    def normal(self, f):
        a = tidying.av()
        t = a.Turns(self.p["table"], [g["code"] for g in syn.GROUPS])
        return t.normalise(at.read_vtt(os.path.join(self.p["raw"], f)), at.participant_code_from_filename(f), f)

    # ---- the careful model
    def test_01_every_transcript_is_tidied_and_only_numbers_come_back(self):
        r = self.first
        self.assertTrue(r["ok"])
        c = r["counts"]
        self.assertEqual(c["transcripts"], 7)
        self.assertEqual(c["pieces"], c["pieces sent"] + c["pieces left as they were: under four words"])
        self.assertEqual(c["pieces kept"], c["pieces sent"])
        self.assertEqual(c["questions asked"], c["pieces sent"])
        self.assertEqual(self.asked_first, c["pieces sent"])
        self.assertNotIn("pieces reverted", c)
        for k, v in c.items():
            self.assertIsInstance(v, int, k)
            for leak in syn.LEAKS + syn.HARD_LEAKS + syn.LONG_LEAKS:
                self.assertNotIn(leak.lower(), k.lower())

    def test_02_the_rows_cover_every_cue_once_and_hold_the_real_wording_with_no_token_left(self):
        for f in tidying.raw_files(self.prep):
            cues = at.read_vtt(os.path.join(self.p["raw"], f))
            rows = self.rows(f)
            self.assertEqual([n for r in rows for n in range(r["cue"], r["last"] + 1)], [c["n"] for c in cues], f)
            for r in rows:
                self.assertEqual(tidy.CODE_RX.findall(r["text"]), [], f)
                self.assertEqual(r["start"], cues[r["cue"] - 1]["start"])
                self.assertEqual(r["speaker"], cues[r["cue"] - 1]["speaker"])   # the label as Zoom gave it
                self.assertEqual(len({c["speaker"] for c in cues[r["cue"] - 1:r["last"]]}), 1)
        text = " ".join(r["text"] for r in self.rows(LONG))
        self.assertIn("Alasdair Fenwick", text)                 # real names: this is the locked store
        self.assertIn("Quillfeather Shire Council", text)
        self.assertNotIn(" um ", text)
        self.assertNotIn("the the", text)

    def test_03_what_is_tidied_is_the_normalised_wording(self):
        text = " ".join(r["text"] for r in self.rows(LEO))
        self.assertNotIn("Walter Brook", text)
        self.assertNotIn("Wattle Brooke", text)
        self.assertEqual(text.count("Wattlebrook"), 4)
        self.assertIn("hugelkultur bed is the best", text)
        self.assertIn("the QGA wrote back", text)               # "Qga", put right by its row

    def test_04_the_model_never_saw_a_name_the_table_holds(self):
        sent = "\n".join(q["messages"][1]["content"] for q in self.fake.asked[:self.asked_first])
        for name in ("Alasdair", "Fenwick", "Wattlebrook", "Quillfeather", "Marrowby", "Cornelius", "Dorothea",
                     "Ingrid", "Marguerite", "Kestrel", "hoogle", "0491 570", "570 156"):
            self.assertNotIn(name, sent, name)
        self.assertIn("@@M1@@", sent)
        for q in self.fake.asked[:self.asked_first]:
            user = q["messages"][1]["content"]
            line, passage = user.split("\nPassage: ")
            self.assertEqual(line, tidying.tokens_line(tidy.CODE_RX.findall(passage)))
            self.assertEqual((q["temperature"], q["seed"], q["cache_prompt"]), (0, lm.SEED, True))
            self.assertTrue(q["messages"][0]["content"].startswith("JOB: turn"))

    def test_05_one_token_for_one_wording_through_a_transcript(self):
        norm = self.normal(LONG)
        codes, seen = {}, {}
        for a, b in tidying.pieces_of(norm["cues"]):
            _hidden, tokens = tidy.hide(norm["cues"][a:b + 1], norm["marks"][a:b + 1], codes)
            for token, wording in tokens.items():
                self.assertEqual(seen.setdefault(token, wording), wording)
        self.assertEqual(len(set(seen.values())), len(seen))
        self.assertGreater(len(seen), 5)

    def test_06_nothing_of_it_is_in_the_project_folder_but_numbers(self):
        self.assertEqual(model.find_identifiable(self.p["root"]), {})
        recs = [f for f in os.listdir(os.path.join(self.p["root"], "records")) if f.endswith("_tidy.json")]
        self.assertTrue(recs)
        for name in recs:
            d = model.read_json(os.path.join(self.p["root"], "records", name))
            self.assertEqual(sorted(d), ["counts", "ok", "step", "when"])
            self.assertEqual(d["step"], "tidy")
            for k, v in d["counts"].items():
                self.assertIsInstance(v, int)
        for d, _dirs, files in os.walk(self.p["root"]):
            for name in files:
                with open(os.path.join(d, name), "rb") as f:
                    data = f.read().decode("utf-8", "replace")
                for leak in ("Thistlewood", "Fenwick", "Wattlebrook", "tidied"):
                    self.assertNotIn(leak, data, name)
        self.assertTrue(os.path.isfile(os.path.join(self.p["locked"], "tidied", "READ-ME.txt")))

    def test_07_the_record_of_the_run_says_what_made_it(self):
        run = tidying.last_run(self.p["locked"])
        self.assertEqual((run["tidy prompt"], run["seed"], run["temperature"], run["piece words"]),
                         (tidying.PROMPT, lm.SEED, 0, tidying.PIECE_WORDS))
        self.assertEqual(run["model file"], "fake.gguf")
        self.assertEqual(run["bounds"]["new words in a row"], tidy.RUN)
        self.assertEqual(tidying.state(self.prep), {"raw transcripts": 7, "tidied and current": 7})

    # ---- each fault of the scripted model, on real pieces
    def test_08_every_fault_sends_its_piece_back_to_the_wording_as_it_was(self):
        norm = {f: self.normal(f) for f in (LONG, DOT)}
        for mode in ("paraphrase", "dropped", "doubled", "name", "added", "empty", "long", "refusal", "obeys", "token"):
            fake, cfg = self.fresh(mode)
            r = tidying.run(self.prep, cfg, only=[LONG, DOT])
            c = r["counts"]
            for f in (LONG, DOT):
                cues = {x["n"]: x["text"] for x in norm[f]["cues"]}
                for row in self.rows(f):
                    as_it_was = " ".join(cues[n] for n in range(row["cue"], row["last"] + 1))
                    if not row["kept"]:
                        self.assertEqual(row["text"], as_it_was, mode)           # exactly, real names and all
                    self.assertEqual(tidy.CODE_RX.findall(row["text"]), [], mode)
                    self.assertEqual(bool(row["fails"]), row["sent"] and not row["kept"], mode)
            if mode in ("dropped", "doubled"):                  # only a piece that holds a token can go wrong so
                self.assertGreater(c["reverted by: placeholders intact"], 5, mode)
                self.assertGreater(c["pieces kept"], 0, mode)
            elif mode == "paraphrase":                          # in a short passage the stand-in swaps a word at most
                self.assertGreater(c["pieces reverted"], 2 * c["pieces kept"], mode)
                for f in (LONG, DOT):
                    for row in self.rows(f):
                        self.assertTrue(row["words"] < 13 or not row["kept"], row["words"])
            else:
                self.assertEqual(c.get("pieces kept", 0), 0, mode)
                self.assertEqual(c["pieces reverted"], c["pieces sent"], mode)
            self.assertEqual(c["pieces reverted"], len([1 for f in (LONG, DOT) for x in self.rows(f) if x["fails"]]))

    def test_09_one_piece_gone_wrong_costs_that_piece_and_no_other(self):
        fake, cfg = self.fresh(script={"somebody put a padlock on it": "Somebody put a padlock on the tap and "
                                       "everyone was upset about it for weeks afterwards.",
                                       "What would you say to someone starting a garden now?": ANSWERED})
        r = tidying.run(self.prep, cfg, only=[LONG])
        rows = self.rows(LONG)
        bad = [x for x in rows if x["fails"]]
        self.assertEqual(len(bad), 2)
        self.assertEqual(r["counts"]["pieces reverted"], 2)
        self.assertEqual(r["counts"]["pieces kept"], r["counts"]["pieces sent"] - 2)
        turn = [x for x in rows if x["speaker"] == bad[0]["speaker"] and abs(x["cue"] - bad[0]["cue"]) < 14]
        self.assertGreater(len([x for x in turn if x["kept"]]), 0)               # the rest of that long turn stands
        self.assertIn("I won't say who", bad[0]["text"])
        self.assertEqual(bad[1]["text"], "What would you say to someone starting a garden now?")
        self.assertIn(tidy.NEW_RUN, bad[1]["fails"])

    def test_10_a_run_that_is_stopped_takes_up_where_it_left_off(self):
        fake, cfg = self.fresh()
        r = tidying.run(self.prep, cfg, stop=lambda: len(fake.asked) >= 30)
        self.assertFalse(r["ok"])
        self.assertTrue(r["stopped"])
        self.assertEqual(len(fake.asked), 30)
        self.assertLess(r["counts"].get("transcripts", 0), 7)
        r = tidying.run(self.prep, cfg)
        self.assertTrue(r["ok"])
        self.assertEqual(len(fake.asked), self.asked_first)                       # nothing asked twice
        self.assertEqual(r["counts"]["pieces answered before (not asked again)"], 30)
        r = tidying.run(self.prep, cfg)
        self.assertEqual(len(fake.asked), self.asked_first)                       # and a third run asks nothing
        self.assertNotIn("questions asked", r["counts"])

    def test_17_after_a_change_to_the_table_only_the_pieces_it_touches_are_asked_again(self):
        fake, cfg = self.fresh()
        tidying.run(self.prep, cfg)
        n = len(fake.asked)
        r = self.prep.add("Third parties", "the grade fours", "[a class]", "test")
        self.assertTrue(r["ok"], r["out"])
        r = tidying.run(self.prep, cfg)
        self.assertEqual(len(fake.asked), n + 1)
        self.assertNotIn("the grade fours", fake.asked[-1]["messages"][1]["content"])
        self.assertIn("the grade fours", " ".join(x["text"] for x in self.rows(LONG)))

    def test_12_a_server_that_stops_answering_stops_the_run_and_what_was_answered_is_kept(self):
        fake, cfg = self.fresh()
        real_server, n = cfg.server, [0]

        def dying(timeout=1800):
            server = real_server(timeout)
            ask = server.ask

            def maybe(*a, **kw):
                n[0] += 1
                if n[0] > 12:
                    raise lm.Refused("No answer from the model server.")
                return ask(*a, **kw)
            server.ask = maybe
            return server
        cfg.server = dying
        r = tidying.run(self.prep, cfg, pause=0)
        self.assertFalse(r["ok"])
        self.assertIn("No answer", r["why"])
        cfg.server = real_server
        r = tidying.run(self.prep, cfg)
        self.assertTrue(r["ok"])
        self.assertEqual(r["counts"]["pieces answered before (not asked again)"], 12)

    def test_13_a_server_without_a_key_is_given_nothing(self):
        shutil.rmtree(os.path.join(self.p["locked"], "tidied"), ignore_errors=True)
        open_fake = Fake("faithful")
        self.addCleanup(open_fake.stop)
        cfg = lm.Config(os.path.join(self.tmp, "model-open.json"))
        cfg.setup(open_fake.url)
        with self.assertRaises(lm.Refused):
            tidying.run(self.prep, cfg)
        self.assertEqual(open_fake.asked, [])

    def test_14_wording_written_like_a_token_is_not_sent_and_is_counted(self):
        fake, cfg = self.fresh()
        t = tidying.Tidier(cfg.server(), "x")
        cues = cue_list(("A", "so the the code on the box said @@M3@@ which meant nothing to me at all"),
                        ("B", "and and what did you do about it then"))
        rows = t.transcript(cues, [[], []], {})
        self.assertEqual(len(fake.asked), 1)
        self.assertEqual((rows[0]["sent"], rows[0]["kept"], rows[0]["text"]), (False, False, cues[0]["text"]))
        self.assertTrue(rows[1]["kept"])
        self.assertEqual(t.facts["pieces left as they were: %s" % tidying.NOT_HIDDEN], 1)

    def test_15_an_answer_with_a_token_it_was_not_given_is_never_used(self):
        fake, cfg = self.fresh(script={"the committee asked me": "When he stepped back, the committee asked @@M77@@."})
        tidying.run(self.prep, cfg, only=[DOT])
        row = next(x for x in self.rows(DOT) if "the committee asked me" in x["text"])
        self.assertIn("placeholders intact", row["fails"])
        self.assertFalse(row["kept"])
        self.assertEqual(tidy.show("asked @@M77@@", {"@@M1@@": "x"}), None)

    def test_16_the_command_line_prints_counts_only(self):
        fake, cfg = self.fresh()
        old = qualcite.model_config
        qualcite.model_config = lambda: cfg
        self.addCleanup(setattr, qualcite, "model_config", old)
        out = io.StringIO()
        with redirect_stdout(out):
            code = qualcite.main(["--machine", self.p["machine"], "tidy", self.p["root"]])
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        self.assertIn("pieces kept", text)
        self.assertIn("[ok] tidied wording is in the locked store", text)
        for leak in syn.LEAKS + syn.HARD_LEAKS + syn.LONG_LEAKS:
            self.assertNotIn(leak, text, leak)


if __name__ == "__main__":
    unittest.main()
