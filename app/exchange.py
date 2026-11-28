#!/usr/bin/env python3
"""exchange.py - what leaves the project and what comes back: the AI export, the
import of an AI's codings, and the REFI-QDA (.qdpx) export.

All of it is anonymised text from the project root. Standard library only.
"""
import json
import os
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict

sys.dont_write_bytecode = True

from study import AI_USER, SEP, new_id, now, safe_file     # noqa: E402
from text import parse_turns                               # noqa: E402

QDA_NS = "urn:QDA-XML:project:1.0"
SOURCE_NS = uuid.UUID("6f1d5b0e-7a51-4d0e-9a57-51a1c17e0001")     # makes a source's GUID from its id


# -- AI coding ---------------------------------------------------------------
def ai_export(study, version=""):
    out = study.p.path("ai_export")
    tdir = os.path.join(out, "turns")
    os.makedirs(tdir, exist_ok=True)
    for x in os.listdir(tdir):
        try:
            os.remove(os.path.join(tdir, x))
        except OSError:
            pass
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
                "them in Qualcite (AI coding page) or with: qualcite.py ai-import <project folder> <file>\n")
    template = {"codebook": [{"code": "Parent" + SEP + "Child", "description": "what belongs here"}],
                "codings": [{"source": "source name", "t": "00:01:15", "from": "first words of the passage",
                             "to": "its last words", "codes": ["Parent" + SEP + "Child"],
                             "note": "optional reason"}]}
    with open(os.path.join(out, "codings.template.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(template, f, indent=1)
    return {"folder": "ai_export", "sources": n, "not_built_yet": skipped, "codes": len(study.codes)}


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
    for entry in spec.get("codebook", []):
        study.ensure_code_path(entry["code"], entry.get("description"))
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
    return {"added": added, "duplicates": dupes, "failures": failures, "user": user,
            "codes": [{"code": p, "codings": per_code[p], "sources": len(per_code_src[p])}
                      for p in sorted(per_code)], "n_sources": len(srcs)}


# -- REFI-QDA (.qdpx) --------------------------------------------------------
def export_qdpx(study, out, version=""):
    """Write the anonymised sources, the codebook and the codings as a REFI-QDA project.
    Returns the number of sources written."""
    ET.register_namespace("", QDA_NS)

    def q(t):
        return "{%s}%s" % (QDA_NS, t)
    root = ET.Element(q("Project"), {"name": study.p.name, "origin": ("Qualcite " + version).strip(),
                                     "creationDateTime": now()})
    users = ET.SubElement(root, q("Users"))
    uid = {}
    for name in sorted({c["user"] for c in study.codings} | {study.coder()}):
        uid[name] = new_id()
        ET.SubElement(users, q("User"), {"guid": uid[name], "name": name})
    codes = ET.SubElement(ET.SubElement(root, q("CodeBook")), q("Codes"))

    def add_codes(parent_el, parent_id):
        for c in study.codes:
            if c.get("parent") == parent_id:
                attrs = {"guid": c["id"], "name": c["name"], "isCodable": "true"}
                if c.get("color"):
                    attrs["color"] = c["color"]
                el = ET.SubElement(parent_el, q("Code"), attrs)
                if c.get("description"):
                    ET.SubElement(el, q("Description")).text = c["description"]
                add_codes(el, c["id"])
    add_codes(codes, None)
    sources = ET.SubElement(root, q("Sources"))
    files, n = {}, 0
    for s in study.sources:
        text = study.text(s)
        if text is None:
            continue
        guid = str(uuid.uuid5(SOURCE_NS, s["id"]))
        files["Sources/%s.txt" % guid] = text
        el = ET.SubElement(sources, q("TextSource"), {"guid": guid, "name": s["name"],
                                                      "plainTextPath": "internal://%s.txt" % guid})
        spans = defaultdict(list)
        for c in study.codings:
            if c["source"] == s["id"]:
                spans[(c["start"], c["end"])].append(c)
        for (a, b), cs in sorted(spans.items()):
            sel = ET.SubElement(el, q("PlainTextSelection"), {
                "guid": new_id(), "name": text[a:b][:60].replace("\n", " "),
                "startPosition": str(a), "endPosition": str(b),
                "creatingUser": uid[cs[0]["user"]], "creationDateTime": cs[0].get("created") or now()})
            notes = [c["note"] for c in cs if c.get("note")]
            if notes:
                ET.SubElement(sel, q("Description")).text = " | ".join(notes)
            for c in cs:
                cod = ET.SubElement(sel, q("Coding"), {"guid": c["id"], "creatingUser": uid[c["user"]],
                                                       "creationDateTime": c.get("created") or now()})
                ET.SubElement(cod, q("CodeRef"), {"targetGUID": c["code"]})
        n += 1
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("project.qde", ET.tostring(root, encoding="utf-8", xml_declaration=True))
        for name, text in files.items():
            z.writestr(name, text)
    return n
