#!/usr/bin/env python3
"""tidying.py - the wording tidied by the language model on this computer (docs/DESIGN.md
section 16, build step 4).

For each raw transcript in the locked store:

  1. the table is applied as step 3 applies it: every wording of the table is set to its
     normal form (anonymise_vtt.normalise_cues), so what is tidied is the normalised
     wording, real names and all;
  2. the cues are made into pieces by code: a piece is one speaker's, is about
     PIECE_WORDS long where the turn is longer than that, and ends at the end of a
     sentence wherever Zoom's cues allow;
  3. in each piece every wording of the table goes behind a token (tidy.hide), so the
     model cannot respell or drop what the researcher has settled;
  4. the model is given one piece at a time (app/prompts/tidy-N.txt), told which tokens
     the piece holds, and returns plain wording;
  5. the answer is put to every check in app/tidy.py. Where all pass, the tokens are put
     back and the model's wording stands. Where any fails, the piece stands exactly as
     the normalised transcript has it. The model's wording is never partly used.

The tokens are numbered within a piece (@@M1@@ is the first wording hidden in it). The
model is shown one piece at a time and remembers nothing between them, so a numbering
carried through the transcript would tell it nothing; and it would mean that one new row
in the table changed the number of every later token, and every later piece was asked
again. One token still stands for one wording, and two wordings never share one.

A piece of fewer than four words is not sent. A piece that already holds something
written like a token is not sent either, and is counted.

EVERYTHING HERE IS IDENTIFIABLE. The tidied wording is written to the locked store
(<locked>/tidied/<raw file name>.json) and nowhere else; what goes to the project folder
is numbers. The model's answers are kept there as well (<locked>/tidied/read), against the
exact words that were asked, the prompt and the model file: a piece already answered is
not asked again, so a run that was stopped takes up where it left off, and after a change
to the table only the pieces the change touched are asked again.

This module makes no connection itself: it asks through app/localmodel.py, which speaks
to this computer only. Nothing in the workflow reads the tidied wording yet: the twin and
the project are made from it in step 5, the site in step 8.
"""
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
from collections import Counter

sys.dont_write_bytecode = True
APP_DIR = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.join(APP_DIR, "pipeline")

import draft                               # noqa: E402  (prompt, awake, Stopped, _json, _save)
import localmodel                          # noqa: E402
import model                               # noqa: E402
import tidy                                # noqa: E402

PROMPT = "tidy-2"                          # the working prompt: a file, and a new file for each change
PIECE_WORDS = 40                           # measured 2026-12-08 (section 16, "Step 4 measured"): 40, 80 and 150 took the
                                           # same time, and a failed check costs the piece, so the smaller loses less
LEAVE = 4                                  # a piece of fewer words than this is not sent (Phase 0)
SMALL_TAIL = 8                             # the end of a turn shorter than this stays with the piece before it
SAVE_EVERY = 10                            # answers are written to disk at least this often
SENTENCE_END = re.compile(r"[.?!][\"')\]]*$")
NOT_HIDDEN = "wording written like a placeholder"
MARK = "outside the model's reach unchanged"
_AV = []


def av():
    """app/pipeline/anonymise_vtt.py, loaded as a module (it needs openpyxl, as step 3 does)."""
    if not _AV:
        if PIPE not in sys.path:
            sys.path.insert(0, PIPE)
        spec = importlib.util.spec_from_file_location("qualcite_anonymise", os.path.join(PIPE, "anonymise_vtt.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _AV.append(mod)
    return _AV[0]


def sha(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Pieces: by code, never by the model
# --------------------------------------------------------------------------
def pieces_of(cues, budget=PIECE_WORDS):
    """[(first, last)]: the cues of a transcript in pieces, as positions in `cues` (last
    included). A piece never crosses a change of speaker. Within one speaker's turn a
    piece is closed at the first cue that ends a sentence once it holds `budget` words;
    if no sentence ends, it is closed at twice that. What is left of a turn, if it is
    under SMALL_TAIL words, stays with the piece before it, so that a turn does not end
    in a scrap."""
    out, start, n = [], 0, 0
    for i, c in enumerate(cues):
        n += len(c["text"].split())
        last_of_turn = i + 1 == len(cues) or cues[i + 1]["speaker"] != c["speaker"]
        full = n >= budget and SENTENCE_END.search(c["text"].strip())
        if last_of_turn or full or n >= 2 * budget:
            if last_of_turn and n < SMALL_TAIL and out and out[-1][1] + 1 == start and \
                    cues[start - 1]["speaker"] == c["speaker"]:
                out[-1] = (out[-1][0], i)                  # the scrap at the end of a turn
            else:
                out.append((start, i))
            start, n = i + 1, 0
    return out


def tokens_line(tokens_in_order):
    """What the model is told before a passage: the tokens it holds and how many times."""
    count = Counter(tokens_in_order)
    seen = list(dict.fromkeys(tokens_in_order))
    return "Tokens in this passage: " + (", ".join("%s (%d)" % (t, count[t]) for t in seen) if seen else "none")


def question(hidden_text):
    return "%s\nPassage: %s" % (tokens_line(tidy.CODE_RX.findall(hidden_text)), hidden_text)


# --------------------------------------------------------------------------
# The locked store's folder for this work
# --------------------------------------------------------------------------
def folder(locked):
    d = os.path.join(locked, "tidied")
    os.makedirs(os.path.join(d, "read"), exist_ok=True)
    note = os.path.join(d, "READ-ME.txt")
    if not os.path.isfile(note):
        with open(note, "w", encoding="utf-8") as f:
            f.write("IDENTIFIABLE: real names. Each interview as tidied by the language model on this computer,\n"
                    "piece by piece, with what each check decided; and the model's answers, kept so that a piece\n"
                    "already answered is not asked again. Made by Qualcite (app/tidying.py).\n"
                    "Keep in the locked store; never share; never open with an AI.\n")
    return d


def tidied_path(locked, raw_name):
    return os.path.join(folder(locked), raw_name + ".json")


def load(locked, raw_name):
    """The tidied wording of one raw transcript, or None. IDENTIFIABLE."""
    d = draft._json(os.path.join(locked, "tidied", raw_name + ".json"), {})
    return d if isinstance(d.get("rows"), list) else None


def record(locked):
    d = draft._json(os.path.join(folder(locked), "record.json"), {})
    if not isinstance(d.get("runs"), list):
        d["runs"] = []
    return d


def last_run(locked):
    """Facts about the last run, and nothing from a transcript."""
    runs = record(locked)["runs"] if locked else []
    return runs[-1] if runs else None


# --------------------------------------------------------------------------
# One transcript
# --------------------------------------------------------------------------
class Tidier:
    """Tidies the pieces of transcripts by asking the model. A call that gets no answer is
    tried once more after a pause; if that fails too the run stops where it is (Refused),
    and what was answered is kept."""

    def __init__(self, server, stamp, budget=PIECE_WORDS, pause=10, stop=None, prompt_name=PROMPT):
        self.server, self.stamp, self.budget, self.pause = server, stamp, budget, pause
        self.stop = stop or (lambda: False)
        self.tell = None                       # tell(done, of): pieces of the transcript in hand
        self.prompt_name = prompt_name
        self.system = draft.prompt(prompt_name)
        self.facts = Counter()

    def key(self, user):
        return sha("%s|%s|%s" % (self.prompt_name, self.stamp, user))

    def ask(self, user, n_words):
        if self.stop():
            raise draft.Stopped()
        limit = int(n_words * 2.5) + 64                # an answer may be up to two and a half times the passage
        try:
            reply, rec = self.server.ask(self.system, user, None, "", "none", limit, cache=True)
        except localmodel.Refused:
            time.sleep(self.pause)
            reply, rec = self.server.ask(self.system, user, None, "", "none", limit, cache=True)
        self.facts["questions asked"] += 1
        self.facts["seconds answering"] += rec.get("wall", 0)
        return re.sub(r"^Reply:\s*", "", reply), rec.get("finish") or "stop"

    def transcript(self, cues, marks, answers, save=None):
        """`cues` and `marks` are a transcript normalised (anonymise_vtt.normalise_cues).
        `answers` ({key: [reply, why the model stopped]}) holds what was answered before and
        is added to; `save()` is called now and then so that a stopped run loses little.

        Returns the rows: [{cue, last, start, speaker, text, kept, sent, fails, words, same}],
        `cue` and `last` being cue numbers as Zoom numbered them, `text` the wording that
        stands (tokens put back)."""
        rows, used, since = [], set(), 0
        pieces = list(pieces_of(cues, self.budget))
        for j, (a, b) in enumerate(pieces):
            if self.tell:
                self.tell(j, len(pieces))
            part = cues[a:b + 1]
            source = " ".join(c["text"] for c in part)
            row = {"cue": part[0]["n"], "last": part[-1]["n"], "start": part[0]["start"],
                   "speaker": part[0]["speaker"], "text": source, "kept": False, "sent": False, "fails": [],
                   "words": len(tidy.words(source)), "same": 0}
            rows.append(row)
            self.facts["pieces"] += 1
            self.facts["words"] += row["words"]
            try:
                hidden, tokens = tidy.hide(part, marks[a:b + 1])   # numbered within the piece: see the note above
            except ValueError:
                self.facts["pieces left as they were: %s" % NOT_HIDDEN] += 1
                continue
            shown = " ".join(c["text"] for c in hidden)
            if len(shown.split()) < LEAVE:
                self.facts["pieces left as they were: under four words"] += 1
                continue
            user = question(shown)
            k = self.key(user)
            used.add(k)
            before = tidy.mark_of(hidden)
            if k in answers:
                reply, finish = answers[k]
                self.facts["pieces answered before (not asked again)"] += 1
            else:
                reply, finish = self.ask(user, len(shown.split()))
                answers[k] = [reply, finish]
                since += 1
                if save and since >= SAVE_EVERY:
                    save()
                    since = 0
            row["sent"] = True
            self.facts["pieces sent"] += 1
            r = tidy.check_turn(hidden, reply, finish)
            fails = list(r["fails"])
            if tidy.mark_of(hidden) != before:
                fails.append(MARK)
            text = tidy.show(r["text"], tokens) if not fails else None
            if not fails and text is None:                 # a token it was not given: never used
                fails.append("placeholders intact")
            self.facts["longest run of new words: %s" % ("0" if not r["run"] else "1" if r["run"] == 1 else
                                                         "2 or 3" if r["run"] <= tidy.RUN else "4 or more")] += 1
            if fails:
                row["fails"] = fails
                self.facts["pieces reverted"] += 1
                for f in fails:
                    self.facts["reverted by: %s" % f] += 1
                continue
            row.update(text=text, kept=True, same=r["same"])
            self.facts["pieces kept"] += 1
            self.facts["words in kept pieces"] += row["words"]
            self.facts["words unchanged in kept pieces"] += r["same"]
        for k in [k for k in answers if k not in used]:    # the transcript or the table has changed since
            del answers[k]
        return rows


def raw_files(prep):
    return sorted(f for f in os.listdir(prep.raw) if f.lower().endswith(".vtt")
                  and not f.lower().endswith("_anon.vtt") and not model.is_chat(f))


def run(prep, config=None, say=None, stop=None, budget=PIECE_WORDS, pause=10, only=None, piece=None):
    """Tidy every raw transcript with the model on this computer. Returns counts only.
    `say(done, of, what)` is told how far it has got; `stop()` true ends it between
    questions, keeping what has been answered. `only` limits it to those raw file names.
    `piece(done, of)` is told how far it is through the pieces of the transcript in hand
    (two numbers, for the page's progress bar)."""
    say = say or (lambda *a: None)
    config = config or localmodel.Config()
    state = localmodel.ready(config)                   # Refused, in plain words, unless it may be given real wording
    server = config.server(timeout=1800)
    if not os.path.isfile(prep.table):
        raise model.ModelError("There is no Anonymisation Table yet: build it in step 3 first.")
    files = [f for f in raw_files(prep) if only is None or f in only]
    if not files:
        raise model.ModelError("There are no Zoom .vtt transcripts in the locked store's 'raw' folder yet.")
    a = av()
    turns = a.Turns(prep.table, prep.p.group_codes())
    locked = prep.locked
    d = folder(locked)
    tidier = Tidier(server, "%s|%s" % (state["model_file"], budget), budget, pause, stop)
    tidier.tell = piece
    facts, t0, stopped, why = Counter(), time.time(), False, ""
    with draft.awake():
        for i, f in enumerate(files):
            say(i, len(files), "tidying")
            path = os.path.join(prep.raw, f)
            cues = a.read_vtt(path)
            code = a.participant_code_from_filename(path)
            if a.anonymise_cues(cues, code, turns.table, turns.kept, turns.shared, turns.regex, turns.terms_any,
                                f)["skipped"]:
                facts["transcripts not tidied: a speaker label is not in the table"] += 1
                continue
            normal = turns.normalise(cues, code, f)
            kept_path = os.path.join(d, "read", f + ".json")
            kept = draft._json(kept_path, {})
            answers = kept.get("answers") if isinstance(kept.get("answers"), dict) else {}

            def save(answers=answers, kept_path=kept_path):
                draft._save(kept_path, {"_about": "IDENTIFIABLE: the model's own wording. Never open with an AI.",
                                        "answers": answers})
            try:
                rows = tidier.transcript(normal["cues"], normal["marks"], answers, save)
            except draft.Stopped:
                save()
                stopped = True
                break
            except localmodel.Refused as err:
                save()
                stopped, why = True, str(err)
                break
            save()
            draft._save(tidied_path(locked, f), {
                "_about": "IDENTIFIABLE: real names. One interview, tidied piece by piece. Never open with an AI.",
                "raw": f, "raw sha": localmodel.sha256_of(path), "made": model.now(), "prompt": PROMPT, "model file": state["model_file"],
                "piece words": budget, "rows": rows})
            facts["transcripts"] += 1
    facts.update(tidier.facts)
    facts["seconds"] = int(time.time() - t0)
    counts = {k: int(v) for k, v in facts.items()}
    rec = record(locked)
    rec["runs"] = (rec["runs"] + [{
        "when": model.now(), "stopped": stopped, "model file": state["model_file"],
        "chosen in Phase 0": state["chosen"], "context": state["context"], "build": state["build"],
        "tidy prompt": PROMPT, "seed": localmodel.SEED, "temperature": 0, "piece words": budget,
        "bounds": {"shrinkage": tidy.SHRINK, "alignment": tidy.ALIGN, "a share is judged from (words)":
                   tidy.LONG_ENOUGH, "new words in a row": tidy.RUN, "new words in a short passage": tidy.SHORT_NEW,
                   "not sent under (words)": LEAVE},
        "counts": counts}])[-50:]
    draft._save(os.path.join(d, "record.json"), rec)
    result = {"step": "tidy", "ok": not stopped, "counts": counts}
    stamp = time.strftime("%Y%m%d-%H%M%S")
    model.write_json(prep.p.path("records", "%s_tidy.json" % stamp), dict(result, when=model.now()))
    return dict(result, stopped=stopped, why=why)


def state(prep):
    """Numbers for the page: how many raw transcripts have tidied wording that is still
    current (made by this prompt, from a raw transcript and a table not changed since)."""
    files = raw_files(prep) if os.path.isdir(prep.raw) else []
    have = 0
    try:
        table_time = os.path.getmtime(prep.table)
    except OSError:
        table_time = 0
    for f in files:
        p = os.path.join(prep.locked, "tidied", f + ".json")
        try:
            if os.path.getmtime(p) >= max(table_time, os.path.getmtime(os.path.join(prep.raw, f))):
                have += 1
        except OSError:
            pass
    return {"raw transcripts": len(files), "tidied and current": have}
