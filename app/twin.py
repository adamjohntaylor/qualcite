#!/usr/bin/env python3
"""twin.py - the anonymised twin of each interview, made from its tidied wording
(docs/DESIGN.md section 16, build step 5).

Until version 3 the order was: anonymise Zoom's wording, tidy the anonymised text, and
put the real wording back at the site by matching. Now the real wording is tidied first
(app/tidying.py, in the locked store), and the twin is made from it afterwards:

    <locked>/tidied/<raw file name>.json       the tidied wording, real names and all
            |
            |  anonymise_vtt.anonymise_cues: step 3's own function, one row at a time
            v
    <root>/work/twin/<name>_anon.json          the twin: anonymised wording only
    <locked>/twin/<name>_anon.vtt.json         its map: for each row the real wording, the
                                               anonymised wording, the speaker as Zoom
                                               labelled them, and exactly what was replaced
                                               and where

Because the twin is made by replacing, and every replacement is written down as it is
made, the map between the two wordings is exact: nothing is matched afterwards and
nothing is guessed (app/restore.py, Twin). The project's text of an interview is then
built from its twin (app/sources.py), and the site shows the tidied wording restored
through the map.

A row whose tidying was not kept is cleaned as Zoom's turns always were (a word repeated
straight away taken out, a capital, a full stop) before it is anonymised.

A row of the table that is limited to certain cues is not applied here: the tidied
wording was normalised first, and at those cues the wording already reads as its normal
form, which the table replaces by its ordinary row (step 3 as built). So a twin's rows are
anonymised with no file name and no cue number, as a turn corrected on the site is.

What crosses into the project folder is anonymised wording and numbers. Nothing here
speaks to a model. Needs openpyxl, as step 3 does.
"""
import hashlib
import os
import sys
from collections import Counter

sys.dont_write_bytecode = True

import draft                               # noqa: E402  (_json, _save)
import localmodel                          # noqa: E402  (sha256_of: no connection is made here)
import model                               # noqa: E402
import restore                             # noqa: E402
import tidying                             # noqa: E402

HOW = "model"                              # the wording of a source built from a twin (sources.rows_for)


def project_path(project, anon_name):
    """Where a twin's rows are kept in the project folder."""
    return project.path("work", "twin", os.path.splitext(anon_name)[0] + ".json")


def file_sha(path):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def rows_for(study, src):
    """(rows, digest of the twin's file) for a source whose twin is current: made for the
    anonymised transcript as it is now. (None, '') otherwise. Anonymised wording only."""
    if not src.get("file"):
        return None, ""
    path = project_path(study.p, src["file"])
    vtt = study.p.path("anonymised", src["file"])
    d = draft._json(path, {})
    if not isinstance(d.get("rows"), list) or not d["rows"] or not os.path.isfile(vtt) or d.get("vtt") != file_sha(vtt):
        return None, ""
    return d["rows"], file_sha(path)


def times(starts):
    """A time for each row, a tenth of a second at least after the one before, as the
    turns of a source have always been given (nvivo_build.validate)."""
    nb = tidying.tidy.nb()
    out, prev = [], -1
    for s in starts:
        ms = max(nb.time_ms(s), prev + 100)
        out.append(nb.ms_time(ms))
        prev = ms
    return out


def make(prep):
    """Make the twin of every raw transcript that has tidied wording. Returns counts only."""
    a = tidying.av()
    nb = tidying.tidy.nb()
    if not os.path.isfile(prep.table):
        raise model.ModelError("There is no Anonymisation Table yet: build it in step 2 first.")
    turns = a.Turns(prep.table, prep.p.group_codes())
    try:
        manifest = model.read_json(os.path.join(prep.audit, "manifest.json"))
    except (OSError, ValueError):
        manifest = {}
    name_of = {os.path.basename(str(v.get("raw", "")).replace("\\", "/")): k
               for k, v in (manifest.items() if isinstance(manifest, dict) else ()) if isinstance(v, dict)}
    os.makedirs(os.path.join(prep.locked, restore.TWIN), exist_ok=True)
    note = os.path.join(prep.locked, restore.TWIN, "READ-ME.txt")
    if not os.path.isfile(note):
        with open(note, "w", encoding="utf-8") as f:
            f.write("IDENTIFIABLE: real names. For each anonymised twin: the real wording of each row, the\n"
                    "anonymised wording, and exactly what was replaced and where. It is what puts the real\n"
                    "wording back on the site. Made by Qualcite (app/twin.py).\n"
                    "Keep in the locked store; never share; never open with an AI.\n")
    facts = Counter()
    try:
        table_time = os.path.getmtime(prep.table)
    except OSError:
        table_time = 0
    for f in tidying.raw_files(prep):
        raw = os.path.join(prep.raw, f)
        t = tidying.load(prep.locked, f)
        if t is None:
            facts["transcripts not tidied yet (no twin made)"] += 1
            continue
        if t.get("raw sha") != localmodel.sha256_of(raw):
            facts["transcripts changed since they were tidied (no twin made)"] += 1
            continue
        out_name = name_of.get(f)
        anon_vtt = os.path.join(prep.anon, out_name) if out_name else ""
        if not out_name or not os.path.isfile(anon_vtt):
            facts["transcripts not anonymised yet in step 3 (no twin made)"] += 1
            continue
        try:
            if os.path.getmtime(tidying.tidied_path(prep.locked, f)) < table_time:
                facts["transcripts tidied before the table last changed"] += 1
        except OSError:
            pass
        rows = t["rows"]
        cues = [{"start": r["start"], "end": r["start"], "speaker": r["speaker"],
                 "text": r["text"] if r.get("kept") else nb.mechanical_text([r["text"]])} for r in rows]
        r = a.anonymise_cues(cues, a.participant_code_from_filename(raw), turns.table, turns.kept, turns.shared,
                             turns.regex, turns.terms_any, "")
        if r["skipped"]:
            facts["transcripts with a speaker label the table does not cover (no twin made)"] += 1
            continue
        when = times([c["start"] for c in cues])
        mine, theirs = [], []
        for row, cue, anon, rec, time in zip(rows, cues, r["cues"], r["restore"], when):
            mine.append({"cue": row["cue"], "last": row["last"], "time": time, "speaker": cue["speaker"],
                         "anon_speaker": anon["speaker"], "text": cue["text"], "anon": anon["text"],
                         "subs": rec["subs"], "kept": bool(row.get("kept"))})
            theirs.append({"cue": row["cue"], "last": row["last"], "time": time, "speaker": anon["speaker"],
                           "content": anon["text"]})
        draft._save(restore.twin_path(prep.locked, out_name), {
            "_about": "IDENTIFIABLE: real names. One twin's map. Never open with an AI.",
            "raw": f, "made": model.now(), "rows": mine})
        path = project_path(prep.p, out_name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        new = {"_about": "The anonymised twin of one interview: its tidied wording with every name replaced by "
                         "the Anonymisation Table. Made by Qualcite on the researcher's computer; anonymised "
                         "text only.", "vtt": file_sha(anon_vtt), "rows": theirs}
        old = draft._json(path, {})
        if old.get("rows") != theirs or old.get("vtt") != new["vtt"]:
            draft._save(path, new)
            facts["twins written"] += 1
        else:
            facts["twins unchanged"] += 1
        facts["transcripts"] += 1
        facts["rows"] += len(rows)
        facts["rows as the model tidied them"] += len([1 for x in rows if x.get("kept")])
        facts["substitutions"] += len(r["log"])
        facts["possible leftovers"] += len(r["leftovers"])
        facts["ambiguous"] += len(r["ambiguous"])
    counts = {k: int(v) for k, v in facts.items()}
    result = {"step": "twin", "ok": facts["transcripts"] > 0, "counts": counts}
    import time as _time
    model.write_json(prep.p.path("records", "%s_twin.json" % _time.strftime("%Y%m%d-%H%M%S")),
                     dict(result, when=model.now()))
    return result
