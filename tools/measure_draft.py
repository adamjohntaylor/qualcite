#!/usr/bin/env python3
"""measure_draft.py - build step 2 of version 3 (docs/DESIGN-history.md section 16), measured: what the
language model on this computer adds when it drafts the table, on the synthetic study with
its two harder interviews (every name in it is invented).

    python -B tools/measure_draft.py --label NAME

The tests (tests/test_draft.py) use a scripted stand-in for the model, so they show what
Qualcite does with a model's answers, not whether a real model gives good ones. This program
asks the real one: it builds the study afresh in scratch/draft/study with a table that
holds the speakers and nothing else, runs the same code the Workflow page runs
(app/draft.py), and scores what comes out against the study's key:

    identifiers    how many of the key's terms are on the list or in the table
    harder         of the 7 things a scan cannot see, how many
    grouping       forms of one person or thing given one replacement; different ones kept apart
    mishearings    of the 6 in the key: found, tied to the right name, and limited to its cue
                   where the wording is also an ordinary name
    false alarms   rows the key does not have

It talks only to the model server on this computer, through app/localmodel.py, with the key
Qualcite made (config/model.json). On screen: counts only. The full record, rows and all,
goes to scratch/draft/<label>-<time>.json, which git ignores; the study is invented, so that
record may be read by anyone.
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

import draft                              # noqa: E402
import localmodel                         # noqa: E402
import make_synthetic_study as syn        # noqa: E402
import model                              # noqa: E402


def nk(s):
    s = " ".join(str(s).replace("\u2019", "'").split()).casefold().strip(" .,;:")
    return re.sub(r"'s$", "", s)


def near(x, t):
    """True if what was listed (x) is the key's term (t), or most of it."""
    def inside(a, b):
        return bool(a) and re.search(r"(?<![\w@])%s(?![\w@])" % re.escape(a), b) is not None
    return (inside(x, t) or inside(t, x)) and len(x.split()) * 2 >= len(t.split())


def score(p, key, at):
    """Counts, and the detail behind them, from what the run left in the locked store."""
    listed = draft.rows(p["locked"])
    table = at.Table(p["table"], [g["code"] for g in key["groups"]])
    made = table.model_rows(unreviewed_only=False)
    rows = [{"term": r["term"], "substitution": r["substitution"], "sheet": r["sheet"], "normal": r["normal"],
             "only": r["only"], "where": "list"} for r in listed] + \
           [{"term": r["term"], "substitution": r["repl"], "sheet": r["sheet"], "normal": r["normal"],
             "only": at.format_only(sorted(r["only"])) if r["only"] is not None else "", "where": "table"} for r in made]
    general = {}
    for r in rows:
        if not r["only"]:
            general.setdefault(nk(r["term"]), r)
    speakers = {nk(w) for label, v in key["speakers"].items() for w in re.split(r"[\s._]+", (v[1] or label))}
    S, detail = {}, {}

    # identifiers of the four interviews and the harder two
    terms = [(sheet, t, sub) for sheet, t, sub in key["replace"]]
    got = [t for _s, t, _sub in terms if nk(t) in general]
    S["identifying terms in the key"] = len(terms)
    S["of them on the list or in the table"] = len(got)
    detail["terms missed"] = sorted(t for _s, t, _sub in terms if nk(t) not in general)
    hard = [t for t, _e in key["hard"]]
    hit = [t for t in hard if any(near(nk(r["term"]), nk(t)) for r in rows)]
    S["what a scan cannot see: in the key"] = len(hard)
    S["what a scan cannot see: found"] = len(hit)
    detail["hard missed"] = sorted(set(hard) - set(hit))

    # grouping: by the key's own replacements
    same = diff = same_ok = diff_bad = 0
    found = [(t, sub) for s, t, sub in terms if nk(t) in general and s in ("Third parties", "Organisations", "Places")]
    for i, (t1, s1) in enumerate(found):
        for t2, s2 in found[i + 1:]:
            one = general[nk(t1)]["substitution"] == general[nk(t2)]["substitution"]
            if s1 == s2:
                same += 1
                same_ok += one
            else:
                diff += 1
                diff_bad += one
    S["pairs of forms that are one person or thing"] = same
    S["of them given one replacement"] = same_ok
    S["pairs that are different people or things"] = diff
    S["of them wrongly given one replacement"] = diff_bad

    # public names
    S["public names to keep"] = len(key["keep"])
    S["of them kept as they are"] = len([k for k in key["keep"] if nk(k) in general
                                         and general[nk(k)]["sheet"].lower().startswith("retained")])

    # mishearings
    S["mishearings in the key"] = len(key["mishearings"])
    found_m = tied = limited_ok = 0
    detail["mishearings"] = []
    counts = draft.last_run(p["locked"])["counts"]
    for f, n, wrong, right, ordinary in key["mishearings"]:
        cands = [r for r in rows if nk(r["term"]) == nk(wrong)
                 and (not ordinary or r["only"])]
        note = "not found"
        if wrong.casefold() == right.casefold():
            ok = counts.get("of them wrong only in capitals or spacing", 0) > 0
            found_m += ok
            tied += ok
            note = "counted as wrong only in its capitals" if ok else note
        elif cands:
            r = cands[0]
            found_m += 1
            home = general.get(nk(right))
            is_tied = nk(r["normal"]) == nk(right) or (home is not None and r["substitution"] == home["substitution"]) \
                or near(nk(right), nk(r["normal"]))
            tied += is_tied
            note = "found" + (", tied to the right name" if is_tied else ", NOT tied to the right name")
            if ordinary:
                right_cue = r["only"].casefold() == ("%s#%d" % (f, n)).casefold()
                limited_ok += right_cue
                note += ", limited to its cue" if right_cue else ", NOT limited to its cue alone"
        detail["mishearings"].append([wrong, right, note])
    S["of them found"] = found_m
    S["of them tied to the right name"] = tied
    S["one is also an ordinary name: limited to its own cue"] = limited_ok
    S["the neighbour who bears that name keeps a row of her own"] = int("heather" in general)

    # false alarms: rows that are nothing in the key
    known = {nk(t) for _s, t, _sub in terms} | {nk(k) for k in key["keep"]} | {nk(t) for t in hard} | \
        {nk(m[2]) for m in key["mishearings"]} | {nk(t) for t in key["terms"]}
    alarms = sorted({r["term"] for r in rows if not any(near(nk(r["term"]), k) for k in known)
                     and not all(w in speakers for w in re.split(r"[\s._]+", nk(r["term"])))})
    S["rows the key does not have (false alarms)"] = len(alarms)
    detail["false alarms"] = alarms
    detail["rows"] = rows
    return S, detail


def main(argv=None):
    ap = argparse.ArgumentParser(description="Measure the drafting of the table by the model on this computer.")
    ap.add_argument("--label", required=True, help="a short name for this run, used in the record's file name")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", a.label):
        sys.exit("--label: letters, digits, dot, dash and underscore only.")
    folder = os.path.join(ROOT, "scratch", "draft")
    p = syn.build(os.path.join(folder, "study"), "table", quiet=True, hard=True, speakers_only=True)
    with open(p["key"], encoding="utf-8") as f:
        key = json.load(f)
    prep = model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))

    def say(done, of, what):
        print("  %d of %d (%s)" % (done, of, what), flush=True)
    try:
        r = draft.run(prep, localmodel.Config(), say)
    except localmodel.Refused as err:
        print("Not done. %s" % err)
        return 2
    at = prep._pipeline()
    S, detail = score(p, key, at)
    run = draft.last_run(p["locked"])
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(folder, "%s-%s.json" % (a.label, stamp))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"label": a.label, "run": run, "score": S, "detail": detail}, f, indent=1, ensure_ascii=True)
    print("DRAFT MEASURE  label=%s  find=%s  mishear=%s  model=%s" % (a.label, draft.FIND, draft.MISHEAR,
                                                                      run["model file"]))
    print("what the run counted")
    for k in sorted(r["counts"]):
        print("  %-78s %d" % (k, r["counts"][k]))
    print("against the study's key")
    for k, v in S.items():
        print("  %-78s %d" % (k, v))
    print("Full record: scratch/draft/%s (synthetic study; invented names)" % os.path.basename(path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
