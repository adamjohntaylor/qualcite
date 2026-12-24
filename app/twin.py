#!/usr/bin/env python3
"""twin.py - the anonymised twin of each interview, made from its tidied wording
(docs/DESIGN-history.md section 16, build step 5).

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
import edits                               # noqa: E402  (turns corrected on the site)
import localmodel                          # noqa: E402  (sha256_of: no connection is made here)
import model                               # noqa: E402
from model import ModelError               # noqa: E402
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


def exact(anon, subs, real):
    """True if the real wording is exactly the anonymised wording with each replacement
    taken back: the condition a correction has always had to meet before it crosses."""
    out, at = [], 0
    for pos, found, written in sorted(subs, key=lambda s: s[0]):
        if pos < at or anon[pos:pos + len(written)] != written:
            return False
        out.append(anon[at:pos] + found)
        at = pos + len(written)
    return "".join(out) + anon[at:] == real


def set_row(study, locked, src, time, real=None, anon=None, subs=None):
    """A turn corrected on the site is written into its twin: the row at `time` takes the
    typed wording (`real`), its anonymised form and what was replaced, and keeps the tidied
    wording it replaced under 'tidied'. With `real` None the tidied wording is put back.
    The project's copy of the twin gets the anonymised wording only. A correction made by
    the researcher from the recording does not send the twin back for its second look
    (docs/DESIGN-history.md section 15, choice d), so that mark is carried to the twin's new digest.
    Returns False where the twin has no such row."""
    path = restore.twin_path(locked, src["file"])
    d = draft._json(path, {})
    row = next((r for r in d.get("rows") or [] if isinstance(r, dict) and r.get("time") == time), None)
    if row is None:
        return False
    if real is None:
        was = row.pop("tidied", None)
        row.pop("edited", None)
        if not isinstance(was, dict):
            return True
        row.update(text=was["text"], anon=was["anon"], subs=was["subs"])
    else:
        row.setdefault("tidied", {"text": row.get("text") or "", "anon": row.get("anon") or "",
                                  "subs": row.get("subs") or []})
        row.update(text=real, anon=anon, subs=subs, edited=True)
    draft._save(path, d)
    mine = project_path(study.p, src["file"])
    p = draft._json(mine, {})
    theirs = next((r for r in p.get("rows") or [] if isinstance(r, dict) and r.get("time") == time), None)
    if theirs is None or theirs.get("content") == row["anon"]:
        return True
    before = file_sha(mine)
    theirs["content"] = row["anon"]
    draft._save(mine, p)
    after = file_sha(mine)
    if (src.get("built") or {}).get("twin") == before:
        src["built"]["twin"] = after
        study.save()
    import secondlook                              # here, not above: secondlook reads this module
    looked = draft._json(secondlook.looked_path(study.p), {})
    if looked.get(src["file"]) == before:
        looked[src["file"]] = after
        draft._save(secondlook.looked_path(study.p), looked)
    return True


def corrections_for(prep, sid, rows, when, cues):
    """The turns of one interview that the researcher corrected on the site and that have
    crossed, placed on the rows as tidying has cut them now: {row: (time, entry)}. A
    correction belongs to the row that begins at its time and, where the correction knows
    them, is made of the same cues. One that fits no row is counted and left out: the site
    marks that turn and offers the typed wording again. IDENTIFIABLE."""
    out, aside, entries = {}, 0, edits.load(prep.locked, sid) if sid else {"turns": {}}
    at = {t: i for i, t in enumerate(when)}
    for time, e in entries["turns"].items():
        if e.get("state") != "crossed" or not e.get("text"):
            continue
        i = at.get(time)
        if i is None or e.get("cue") not in (None, rows[i]["cue"]) or \
                e.get("last") not in (None, rows[i]["last"]):
            aside += 1
            continue
        out[i] = (time, e)
    return out, aside, entries


def _tidied_text(row, nb):
    return row["text"] if row.get("kept") else nb.mechanical_text([row["text"]])


def keep_in_step(prep, sid, entries, fixed, mine, when):
    """After a twin is made: each correction's own record says how its turn now reads in
    anonymised form (which is what the site asks before it shows the typed wording), and a
    correction that is held or kept on the site only stays on the turn it was typed for.
    The project's older note of a correction (work/edits) is dropped for a turn the twin
    now carries."""
    changed = False
    for i, (time, e) in fixed.items():
        new = {"anon": edits.sha(mine[i]["anon"]), "pieces": [list(p) for p in
                                                             restore.pieces_from(mine[i]["anon"], mine[i]["subs"])],
               "cue": mine[i]["cue"], "last": mine[i]["last"]}
        if any((e.get(k) if k != "pieces" else [list(p) for p in e.get(k) or []]) != v for k, v in new.items()):
            e.update(new)
            changed = True
    at = {t: i for i, t in enumerate(when)}
    for time, e in entries["turns"].items():
        i = at.get(time)
        if e.get("state") in ("held", "ignored") and i is not None and \
                e.get("cue") in (None, mine[i]["cue"]) and e.get("last") in (None, mine[i]["last"]):
            base = edits.sha(mine[i]["anon"])
            if e.get("base") != base:
                e["base"] = base
                changed = True
    if changed:
        edits.save(prep.locked, sid, entries)
    note = prep.p.path("work", "edits", sid + ".json")
    d = draft._json(note, {})
    if isinstance(d.get("turns"), dict) and any(time in d["turns"] for time, _e in fixed.values()):
        for time, _e in fixed.values():
            d["turns"].pop(time, None)
        if d["turns"] or d.get("aside"):
            draft._save(note, d)
        else:
            os.remove(note)


def make(prep, each=None):
    """Make the twin of every raw transcript that has tidied wording. Returns counts only.
    A turn the researcher corrected on the site takes the place of its tidied wording here,
    and goes through the table with the rest, so a correction outlives every making of
    the twin (docs/DESIGN-history.md section 16, "Step 8 as built")."""
    a = tidying.av()
    nb = tidying.tidy.nb()
    if not os.path.isfile(prep.table):
        raise model.ModelError("There is no Anonymisation Table yet: build it in step 3 first.")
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
        ids = {s.get("file"): s["id"] for s in model.Project(prep.p.root).sources if s.get("file")}
    except (ModelError, OSError, ValueError, KeyError):
        ids = {}
    try:
        table_time = os.path.getmtime(prep.table)
    except OSError:
        table_time = 0
    files = tidying.raw_files(prep)
    for at, f in enumerate(files):
        if each:
            each(at, len(files))                       # 3.1.0: how far, for the page's bar; numbers only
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
            facts["transcripts not anonymised yet (no twin made)"] += 1
            continue
        try:
            if os.path.getmtime(tidying.tidied_path(prep.locked, f)) < table_time:
                facts["transcripts tidied before the table last changed"] += 1
        except OSError:
            pass
        rows = t["rows"]
        cues = [{"start": r["start"], "end": r["start"], "speaker": r["speaker"],
                 "text": r["text"] if r.get("kept") else nb.mechanical_text([r["text"]])} for r in rows]
        code = a.participant_code_from_filename(raw)

        def through(these):
            return a.anonymise_cues(these, code, turns.table, turns.kept, turns.shared, turns.regex,
                                    turns.terms_any, "")
        plain = r = through(cues)                      # the tidied wording, as it is without any correction
        if r["skipped"]:
            facts["transcripts with a speaker label the table does not cover (no twin made)"] += 1
            continue
        when = times([c["start"] for c in cues])
        sid = ids.get(out_name)
        fixed, aside, entries = corrections_for(prep, sid, rows, when, cues)
        while fixed:                                   # the same rows with the corrected turns in their place
            mended = [dict(c, text=fixed[i][1]["text"]) if i in fixed else c for i, c in enumerate(cues)]
            r = through(mended)
            bad = [i for i in fixed if r["skipped"] or
                   not exact(r["cues"][i]["text"], r["restore"][i]["subs"], mended[i]["text"])]
            if not bad:
                cues = mended
                break
            for i in bad:                              # not exact: it does not cross, as at the time it was typed
                del fixed[i]
                aside += 1
            r = plain
        if aside:
            facts["corrections set aside (the turn is no longer cut where it was)"] += aside
        facts["corrections kept"] += len(fixed)
        mine, theirs = [], []
        for i, (row, cue, anon, rec, time) in enumerate(zip(rows, cues, r["cues"], r["restore"], when)):
            mine.append({"cue": row["cue"], "last": row["last"], "time": time, "speaker": cue["speaker"],
                         "anon_speaker": anon["speaker"], "text": cue["text"], "anon": anon["text"],
                         "subs": rec["subs"], "kept": bool(row.get("kept"))})
            if i in fixed:
                mine[-1].update(edited=True, tidied={"text": _tidied_text(rows[i], nb),
                                                     "anon": plain["cues"][i]["text"],
                                                     "subs": plain["restore"][i]["subs"]})
            theirs.append({"cue": row["cue"], "last": row["last"], "time": time, "speaker": anon["speaker"],
                           "content": anon["text"]})
        if sid:
            keep_in_step(prep, sid, entries, fixed, mine, when)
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
