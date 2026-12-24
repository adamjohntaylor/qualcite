#!/usr/bin/env python3
"""measure_tidy.py - build step 4 of version 3 (docs/DESIGN-history.md section 16), measured: the
language model on this computer tidying the wording a piece at a time, on the synthetic
study with its two harder interviews and the one with long turns (every name is invented).

    python -B tools/measure_tidy.py --label NAME [--sizes 40,80,150]

The tests (tests/test_tidying.py) use a scripted stand-in for the model, so they show what
Qualcite does with a model's answers, not whether a real model gives good ones. This
program asks the real one, with the code the app runs (app/tidying.py), and reports:

    for each size of piece   pieces sent, kept and reverted, and by which check; the share
                             of the words that ended in kept pieces; the share of words
                             changed in them; the time, and an estimate of the minutes an
                             hour of interview would take;
    the longest run of new words in each answer (the bound of the new check is 3);
    names in plain sight     the same study with a table that holds the speakers and nothing
                             else, so every other name stands unhidden: how often the model
                             wrote a token that was not in the passage (docs/PHASE-0.md
                             section 7), which the checks must catch every time.

It talks only to the model server on this computer, through app/localmodel.py, with the key
Qualcite made (config/model.json). On screen: counts only. The full record, every piece
asked and answered, goes to scratch/tidy/<label>-<time>.json, which git ignores; the study
is invented, so that record may be read by anyone.
"""
import argparse
import datetime
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for sub in (os.path.join("app", "pipeline"), "app", "tools"):
    sys.path.insert(0, os.path.join(ROOT, sub))

import localmodel                         # noqa: E402
import make_synthetic_study as syn        # noqa: E402
import model                              # noqa: E402
import tidy                               # noqa: E402
import tidying                            # noqa: E402

WORDS_PER_HOUR = 9000                     # an hour of interview at about 150 words a minute


def one(folder, name, budget, speakers_only=False):
    """Build the study afresh and tidy it at one size of piece. Returns (summary, detail)."""
    p = syn.build(os.path.join(folder, "study"), "table", quiet=True, hard=True, long=True,
                  speakers_only=speakers_only)
    prep = model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))

    def say(done, of, what):
        print("  %s: %d of %d" % (name, done, of), flush=True)
    r = tidying.run(prep, localmodel.Config(), say, None, budget)
    c = r["counts"]
    S = dict(c)
    S["share of the words in kept pieces"] = round(c.get("words in kept pieces", 0) / float(max(1, c.get("words", 0))), 3)
    S["share of words changed in kept pieces"] = round(
        1 - c.get("words unchanged in kept pieces", 0) / float(max(1, c.get("words in kept pieces", 0))), 3)
    S["minutes for an hour of interview (estimate)"] = round(
        c.get("seconds", 0) / float(max(1, c.get("words", 0))) * WORDS_PER_HOUR / 60.0, 1)
    detail = []
    for f in tidying.raw_files(prep):
        d = tidying.load(p["locked"], f) or {"rows": []}
        with open(os.path.join(p["locked"], "tidied", "read", f + ".json"), encoding="utf-8") as fh:
            answers = list(json.load(fh)["answers"].values())
        detail.append({"transcript": f, "rows": d["rows"], "answers as written": answers})
    S["tokens the model wrote that were not in the passage (reverted pieces)"] = sum(
        1 for t in detail for row in t["rows"] if "placeholders intact" in row["fails"])
    S["tokens left in the wording that stands (must be 0)"] = sum(
        len(tidy.CODE_RX.findall(row["text"])) for t in detail for row in t["rows"])
    return S, detail, r


def main(argv=None):
    ap = argparse.ArgumentParser(description="Measure tidying by the model on this computer.")
    ap.add_argument("--label", required=True, help="a short name for this run, used in the record's file name")
    ap.add_argument("--sizes", default="40,80,150", help="sizes of piece to try, in words (default 40,80,150)")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", a.label):
        sys.exit("--label: letters, digits, dot, dash and underscore only.")
    try:
        sizes = [max(20, int(x)) for x in a.sizes.split(",") if x.strip()]
    except ValueError:
        sys.exit("--sizes: whole numbers with commas between them, as in 40,80,150.")
    folder = os.path.join(ROOT, "scratch", "tidy")
    runs = [("pieces of %d words" % n, n, False) for n in sizes] + \
           [("names in plain sight, pieces of %d words" % tidying.PIECE_WORDS, tidying.PIECE_WORDS, True)]
    out, state = {}, None
    try:
        state = localmodel.ready(localmodel.Config())
        for name, budget, bare in runs:
            S, detail, r = one(folder, name, budget, bare)
            out[name] = {"summary": S, "detail": detail}
            if not r["ok"]:
                print("Stopped part-way: %s" % (r["why"] or "stopped"))
                break
    except localmodel.Refused as err:
        print("Not done. %s" % err)
        return 2
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(folder, "%s-%s.json" % (a.label, stamp))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"label": a.label, "prompt": tidying.PROMPT, "model file": state["model_file"], "seed": localmodel.SEED,
                   "runs": out}, f, indent=1, ensure_ascii=True)
    print("TIDY MEASURE  label=%s  prompt=%s  model=%s" % (a.label, tidying.PROMPT, state["model_file"]))
    for name in out:
        print(name)
        S = out[name]["summary"]
        for k in sorted(S):
            print("  %-74s %s" % (k, S[k]))
    print("Full record: scratch/tidy/%s (synthetic study; invented names)" % os.path.basename(path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
