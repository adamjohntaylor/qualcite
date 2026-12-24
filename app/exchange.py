#!/usr/bin/env python3
"""exchange.py - AI coding: the export an AI is asked to code, and the import of
the codings it writes back.

All of it is anonymised text from the project root. Standard library only.
The .qdpx file is written, and read back, by qdpx.py.

This is Qualcite's one route for AI coding. It does on the project file what
auto_code.py 1.0.0 (AnonTranscripts kit and the qdpx-auto-code skill) does on
a .qdpx: the same export, the same way of finding a passage, and the same two
safeguards on import (app/pipeline/README.md says what was and was not taken).
"""
import json
import os
import sys
import time
from collections import Counter, defaultdict

sys.dont_write_bytecode = True

import model                                               # noqa: E402
from study import AI_USER, SEP, new_id, now, safe_file     # noqa: E402
from text import parse_turns                               # noqa: E402


# -- AI coding ---------------------------------------------------------------
def ai_export(study, version=""):
    out = study.p.path("ai_export")
    tdir = study.p.path("ai_export", "turns")        # refused where either is a link to another place (6.4.0)
    for src in study.sources:                        # and before anything is written, every text is looked at:
        study.text(src)                              # one that is not the project's own stops the whole export
    os.makedirs(tdir, exist_ok=True)
    for x in os.listdir(tdir):                       # 6.4.0: one that cannot be taken away stops the export,
        os.remove(os.path.join(tdir, x))             # for it would be written over, and it may be a link
    for name in ("codebook.md", "README.txt", "about.json", "codings.template.json"):
        model.clear(os.path.join(out, name))         # taken away first: a link there is not written through
    per_code = Counter(c["code"] for c in study.codings)
    n = skipped = 0
    for src in study.sources:
        text = study.text(src)
        if text is None:
            skipped += 1
            continue
        turns = parse_turns(text, study.researchers())
        with open(os.path.join(tdir, safe_file(src["name"]) + ".txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("SOURCE %s\nEach line: #turn  time  P (participant) or R (researcher)  "
                    "speaker: what was said\n\n" % src["name"])
            for t in turns:
                f.write("#%d %s %s %s: %s\n\n" % (t["n"], t["ts"], "R" if t["researcher"] else "P",
                                                 t["speaker"], text[t["body"]:t["end"]]))
            if not turns:
                f.write(text)
        n += 1
    with open(os.path.join(out, "codebook.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# Existing codebook\n\n")
        if not study.codes:
            f.write("(no codes yet)\n")
        for c in sorted(study.codes, key=lambda c: study.code_path(c["id"])):
            f.write("- **%s** (%d codings)%s\n" % (study.code_path(c["id"]), per_code[c["id"]],
                                                  ": " + c["description"] if c.get("description") else ""))
    with open(os.path.join(out, "README.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("Qualcite AI export. This folder holds anonymised text: the transcripts in turns/ and the\n"
                "codebook. The project folder it sits in holds anonymised material only.\n\n"
                "Write your codings to ai_export/codings.json (see codings.template.json), then import\n"
                "them in Qualcite (Workflow page, the AI Coding card) or with: qualcite.py ai-import <project folder> <file>\n")
    about_for_gatehouse(study, out)
    template = {"codebook": [{"code": "Parent" + SEP + "Child", "description": "what belongs here"}],
                "codings": [{"source": "source name", "t": "00:01:15", "from": "first words of the passage",
                             "to": "its last words", "codes": ["Parent" + SEP + "Child"],
                             "note": "optional reason"}]}
    with open(os.path.join(out, "codings.template.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(template, f, indent=1)
    return {"folder": "ai_export", "sources": n, "not_built_yet": skipped, "codes": len(study.codes)}


def about_for_gatehouse(study, out):
    """ai_export/about.json, for Gatehouse (docs/DESIGN-history.md section 18, step 2): what it
    needs that the rest of the export does not hold, all of it anonymised and from the project
    root. Each interview's group; the project's groups; and each code with the passages
    coded to it (interview, turn, time and the words). The Gatehouse is given no other path,
    so what it needs of the project is written here when the export is written."""
    by_src = defaultdict(list)
    for c in study.codings:
        by_src[c["source"]].append(c)
    passages = defaultdict(list)
    interviews = []
    for src in study.sources:
        text = study.text(src)
        if text is None:
            continue
        interviews.append({"name": src["name"], "group": src.get("group") or ""})
        turns = parse_turns(text, study.researchers()) if by_src.get(src["id"]) else []
        for c in sorted(by_src.get(src["id"], []), key=lambda c: (c["start"], c["end"])):
            turn = next((t for t in turns if t["start"] <= c["start"] < max(t["end"], t["start"] + 1)), None)
            passages[c["code"]].append({"source": src["name"], "n": turn["n"] if turn else 0,
                                        "t": turn["ts"] if turn else "", "text": text[c["start"]:c["end"]]})
    codes = [{"code": study.code_path(c["id"]), "description": c.get("description") or "",
              "passages": passages.get(c["id"], [])}
             for c in sorted(study.codes, key=lambda c: study.code_path(c["id"]))]
    with open(os.path.join(out, "about.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"about": "Written by Qualcite with the AI export, for Gatehouse. Anonymised text only.",
                   "interviews": interviews,
                   "groups": [{"code": g["code"], "label": g.get("label") or ""} for g in study.p.groups],
                   "codes": codes}, f, ensure_ascii=False, indent=1)


HOLDS = "holds.json"


def note_holds(study, rows, suggestions):
    """ai_export/holds.json: whether transcript text may be sent from Gatehouse (decision 5),
    as two whole numbers. Written by the main program whenever it works the two numbers out
    (the export, step 3's list, Gatehouse being started); written only where the AI export
    is, and only when a number has changed."""
    out = study.p.path("ai_export")
    if not os.path.isdir(out):
        return False
    d = {"rows not reviewed": int(rows), "suggestions not decided": int(suggestions)}
    path = os.path.join(out, HOLDS)
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
        if {k: old.get(k) for k in d} == d:
            return False
    except (OSError, ValueError, AttributeError):
        pass
    d["when"] = int(time.time())
    model.clear(path + ".part")                      # 6.4.0: a link put there is taken away, never written through
    with open(path + ".part", "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f)
    os.replace(path + ".part", path)
    return True


def find_ci(hay, needle, start=0):
    i = hay.find(needle, start)
    return i if i >= 0 else hay.lower().find(needle.lower(), start)


def locate(text, turns, c):
    if "n" in c:
        cands = [t for t in turns if t["n"] == int(c["n"])]
    else:
        cands = [t for t in turns if t["ts"] == str(c.get("t", ""))[:8]]
    if not cands:
        raise ValueError("no turn there")
    cands = [t for t in cands if not t["researcher"]]
    if not cands:
        raise ValueError("that turn is a researcher's; only participants' words are coded")
    if c.get("whole"):
        return cands[0]["body"], cands[0]["end"]
    first = c.get("quote") or c.get("from")
    if not first:
        raise ValueError("needs 'quote', 'from' (+ 'to') or 'whole'")
    for t in cands:
        body = text[t["body"]:t["end"]]
        i = find_ci(body, first)
        if i < 0:
            continue
        j = i + len(first)
        if c.get("to") and not c.get("quote"):
            k = find_ci(body, c["to"], i)
            if k < 0:
                raise ValueError("'to' text not found after 'from' in the turn")
            j = max(j, k + len(c["to"]))
        return t["body"] + i, t["body"] + j
    raise ValueError("text not found in the turn: %r" % first[:50])


def ai_import(study, spec, user=AI_USER):
    # A code must be declared in the file's codebook or be in the project already: a
    # misspelt code is then reported, not quietly made into a new one (from auto_code.py).
    known = {study.code_path(c["id"]) for c in study.codes}
    described = [" > ".join(p.strip() for p in entry["code"].split(SEP.strip()) if p.strip())
                 for entry in spec.get("codebook", [])]
    for entry in spec.get("codebook", []):
        study.ensure_code_path(entry["code"], entry.get("description"))
    known |= set(described)
    srcs = {s["name"]: s for s in study.readable()}
    failures, added, dupes = [], 0, 0
    per_code, per_code_src = Counter(), defaultdict(set)
    cache = {}
    for i, c in enumerate(spec.get("codings", []), 1):
        src = srcs.get(c.get("source"))
        if src is None:
            failures.append("coding %d: no source named %r" % (i, c.get("source")))
            continue
        if src["id"] not in cache:
            text = study.text(src)
            cache[src["id"]] = (text, parse_turns(text, study.researchers()))
        text, turns = cache[src["id"]]
        try:
            start, end = locate(text, turns, c)
        except ValueError as err:
            failures.append("coding %d (%s %s): %s" % (i, c["source"], c.get("n", c.get("t")), err))
            continue
        for path in c.get("codes", []):
            path = " > ".join(p.strip() for p in path.split(SEP.strip()) if p.strip())
            if path not in known:
                failures.append("coding %d (%s): the code %r is not in the codebook" % (i, c["source"], path[:80]))
                continue
            cid = study.ensure_code_path(path)
            if any(x["source"] == src["id"] and x["code"] == cid and x["start"] == start
                   and x["end"] == end for x in study.codings):
                dupes += 1
                continue
            study.codings.append({"id": new_id(), "source": src["id"], "start": start, "end": end,
                                  "code": cid, "user": user, "created": now(), "note": c.get("note", "")})
            added += 1
            per_code[path] += 1
            per_code_src[path].add(src["id"])
    study.save()
    parents = {" > ".join(p.split(" > ")[:k]) for p in per_code for k in range(1, len(p.split(" > ")))}
    unused = sorted(set(described) - set(per_code) - parents)        # declared, never used (from auto_code.py)
    return {"added": added, "duplicates": dupes, "failures": failures, "user": user, "unused": unused,
            "codes": [{"code": p, "codings": per_code[p], "sources": len(per_code_src[p])}
                      for p in sorted(per_code)], "n_sources": len(srcs)}
