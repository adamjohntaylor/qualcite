#!/usr/bin/env python3
"""measure_run.py - build steps 6 and 7 of version 3 (docs/DESIGN-history.md section 16), tried with
the real model: the unattended run from a settled table to a built site, and then the second
look at the twins, on the synthetic study with its two harder interviews and the one with
long turns (every name is invented).

    python -B tools/measure_run.py --label NAME

The tests (tests/test_run.py, tests/test_look.py) use a scripted stand-in for the model and
for the server's program. This program uses the real ones, with the code the app runs
(app/unattended.py, app/modelserver.py, app/secondlook.py), and so shows what the tests
cannot:

    the server    whether Qualcite starts llama.cpp's server itself from the two places given
                  on the Settings page, how long the model takes to load, and whether it is
                  stopped at the end. For that, start this with NO model server running. If one
                  is running it is used as found and left running, and that is reported too.
    mishearings   which of the key's six mishearings the model made a row for when given only
                  the names the table holds, how many rows it made that the key does not have,
                  and how many were limited to their cues.
    the run       every part's counts and time, and the report.
    second look   what the model listed in the twins, how much of it was Qualcite's own
                  replacements, and what was left.

It uses this computer's own config/model.json (the key is never read out or printed). On
screen: counts only. The full record goes to scratch/run/<label>-<time>.json, which git
ignores; the study is invented, so that record may be read by anyone.
"""
import argparse
import datetime
import json
import os
import re
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for sub in (os.path.join("app", "pipeline"), "app", "tools"):
    sys.path.insert(0, os.path.join(ROOT, sub))

import draft                              # noqa: E402
import handover                           # noqa: E402
import localmodel                         # noqa: E402
import make_synthetic_study as syn        # noqa: E402
import model                              # noqa: E402
import modelserver                        # noqa: E402
import qualcite                           # noqa: E402
import secondlook                         # noqa: E402
import unattended                         # noqa: E402
from study import Study                   # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Try the unattended run and the second look with the real model.")
    ap.add_argument("--label", required=True, help="a short name for this run, used in the record's file name")
    ap.add_argument("--config", default=None, help=argparse.SUPPRESS)      # for the tests: another model.json
    ap.add_argument("--out", default=os.path.join(ROOT, "scratch", "run"), help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", a.label):
        sys.exit("--label: letters, digits, dot, dash and underscore only.")
    cfg = localmodel.Config(a.config) if a.config else localmodel.Config()
    before = localmodel.status(cfg)
    print("Before: a model server is %s. Qualcite %s." % (
        "already answering (it will be used as found, and left running)" if before["answering"] else "not running",
        "can start one itself" if not modelserver.can_start(cfg) else "cannot start one itself: " + modelserver.can_start(cfg)),
        flush=True)
    p = syn.build(os.path.join(a.out, "study"), "table", quiet=True, hard=True, long=True)
    old = qualcite.DESK.machine_file
    qualcite.DESK.__init__(p["machine"])
    try:
        st = Study(p["root"])
        prep = model.Prepare(st.p, model.Machine(p["machine"]))

        def say(done, of, what):
            print("  part %d of %d: %s" % (done + 1, of, what), flush=True)
        t0 = time.time()
        r = unattended.run(prep, cfg, qualcite.run_parts(st), say, None, qualcite.VERSION)
        after = localmodel.status(cfg)
        last = unattended.last_run(p["locked"]) or {}
        table = prep.table_object()
        made = table.model_rows() if table else []
        key = {(w, m) for _f, _n, w, m, _o in syn.MISHEARINGS}
        wrong_words = {w for w, _m in key}
        S = {"the run finished": int(bool(r["ok"])),
             "the server was started by Qualcite": int(bool(last.get("server started by Qualcite"))),
             "the server was started again during the run": int(last.get("server started again") or 0),
             "a server is answering after the run (0 if Qualcite started it and stopped it)": int(bool(after["answering"])),
             "seconds for the whole run": int(time.time() - t0),
             "mishearings in the key": len(key),
             "rows the model made for mishearings": len(made),
             "of them for a wording the key calls a mishearing": len([x for x in made if x["term"] in wrong_words]),
             "of them for a wording the key does not have": len([x for x in made if x["term"] not in wrong_words]),
             "of them limited to the cues where they were found": len([x for x in made if x.get("only")])}
        look, look_why, suggestions = {}, "", []
        if r["ok"]:
            try:
                with modelserver.Running(cfg):
                    look = secondlook.run(prep, Study(p["root"]), cfg,
                                          lambda i, of, what: print("  second look: %d of %d" % (i + 1, of), flush=True),
                                          None, handover.next_marker(st))["counts"]
                suggestions = draft.rows(p["locked"])
            except (localmodel.Refused, model.ModelError) as err:
                look_why = str(err)
    finally:
        qualcite.DESK.__init__(old)
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "%s-%s.json" % (a.label, datetime.datetime.now().strftime("%Y%m%d-%H%M%S")))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"label": a.label, "summary": S, "run": r, "record of the run": last,
                   "rows the model made": [{k: (sorted(map(list, x[k])) if k == "only" and x.get(k) else x.get(k))
                                            for k in ("sheet", "term", "normal", "substitution", "only")} for x in made],
                   "the key's mishearings": syn.MISHEARINGS, "second look": look, "second look stopped": look_why,
                   "suggestions after the second look": suggestions}, f, indent=1, ensure_ascii=True, default=str)
    print("RUN MEASURE  label=%s  model=%s" % (a.label, last.get("model file", "")))
    for k, v in S.items():
        print("  %-82s %s" % (k, v))
    if r["why"]:
        print("  The run said: %s" % r["why"])
    print("The report:")
    for k, v in r["report"].items():
        print("  %-82s %s" % (k, v))
    print("Seconds for each part: %s" % json.dumps(last.get("seconds for each part", {})))
    print("The second look at the twins:" + ("" if look else " not done. %s" % look_why))
    for k in sorted(look):
        print("  %-82s %s" % (k, look[k]))
    print("Full record: scratch/run/%s (synthetic study; invented names)" % os.path.basename(path))
    return 0 if r["ok"] and look else 1


if __name__ == "__main__":
    sys.exit(main())
