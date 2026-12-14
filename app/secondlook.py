#!/usr/bin/env python3
"""secondlook.py - the second look at the anonymised twins, by the language model on this
computer (docs/DESIGN.md section 16, build step 7).

Before a twin is written out for an outside AI to code, the model on this computer reads
the twin itself and lists anything in it that could still identify someone. It takes the
place of the second look an outside AI used to take (decision 8: the only job of an
outside AI is coding), and everything stays on this computer.

  1. Each current twin (<root>/work/twin/<name>_anon.json: anonymised wording only) is read
     a piece at a time with the finding prompt of drafting, a note put before it
     (app/prompts/twin-note-1.txt: the transcript is already anonymised; list only what was
     missed).
  2. WHAT QUALCITE ITSELF WROTE IS TAKEN OFF THE LIST by code, before anything is shown: a
     replacement in square brackets or any part of one, a participant's code, a
     researcher's label, and every replacement the table holds. In Phase 0 sixteen of the
     seventeen things the model listed in a twin were replacements the program had made.
  3. What is left is looked up in the raw transcript, at the cues the twin's row was made
     from. Found there as written, it is a wording the table can hold: it goes to the list
     step 2 already has, as a suggestion like any other of the model's, with a replacement
     written by Qualcite (draft.work_out, the code drafting uses). Nothing goes into the
     table until the researcher accepts it.
  4. What cannot be found in the raw transcript as written (tidying reworded it) cannot be a
     row of the table as it stands. It is counted, and listed, in anonymised wording, in
     <root>/work/twin/second-look.json, for the researcher to find in the transcript.
  5. Which twins have been read in their present wording is kept (<root>/work/twin/
     looked.json: file names and digests). The export for outside coding is refused for an
     interview built from a twin that has not been read in its present wording (gate).

What the model returned for a twin is kept in the locked store (<locked>/draft/read),
against the twin's digest, the prompts and the model file, so a twin that has not changed
is not read again and a run that was stopped takes up where it left off.

The suggestions hold the wording of the raw transcripts, so they are kept in the locked
store with drafting's (<locked>/draft/suggestions.json). What crosses to the project
folder is numbers, and anonymised wording the twin already holds. This module makes no
connection itself: it asks through app/localmodel.py.
"""
import os
import re
import sys
import time
from collections import Counter

sys.dont_write_bytecode = True

import draft                               # noqa: E402
import localmodel                          # noqa: E402
import model                               # noqa: E402
import twin                                # noqa: E402

NOTE = "twin-note-1"                       # put before the finding prompt (app/prompts)
MARKER_RX = re.compile(r"\[[^\]\n]{1,80}\]")
WHY = "found by the model on this computer, reading the anonymised twin"
NOT_LOOKED = "Not written yet."                # how the gate's refusal starts (qualcite.export_do)
RECORD = "twinlook.json"                   # in the project's records: numbers


def looked_path(project):
    return project.path("work", "twin", "looked.json")


def unplaced_path(project):
    return project.path("work", "twin", "second-look.json")


def from_twins(study):
    """[(source, rows, digest)] for every interview whose twin is current."""
    out = []
    for src in study.sources:
        if src.get("missing"):
            continue
        rows, digest = twin.rows_for(study, src)
        if rows:
            out.append((src, rows, digest))
    return out


def state(study):
    """Numbers for the page and the gate: twins, and how many have had a second look in
    their present wording."""
    looked = draft._json(looked_path(study.p), {})
    twins = from_twins(study)
    done = len([1 for src, _rows, digest in twins if looked.get(src["file"]) == digest])
    left = draft._json(unplaced_path(study.p), {})
    return {"twins": len(twins), "looked at in their present wording": done,
            "left for you to find in the transcript": len(left.get("items") or [])}


def gate(study):
    """Raises while a twin has not been read by the model on this computer in its present
    wording. Until 2.9.37 the export for outside coding called this and waited; since 2.9.38
    the second look is the researcher's choice and nothing calls it but the tests."""
    looked = draft._json(looked_path(study.p), {})
    n = 0
    for src in study.sources:
        if src.get("missing") or (src.get("built") or {}).get("mode") != twin.HOW:
            continue
        _rows, digest = twin.rows_for(study, src)
        if not digest or looked.get(src["file"]) != digest:
            n += 1
    if n:
        raise ValueError("%s %d interview%s not had a second look by the local model since %s wording last "
                         "changed. On the Workflow page, the button under 'Coding by an outside AI' takes the second look "
                         "first; from the command line, run 'look'." % (NOT_LOOKED, n, " has" if n == 1 else "s have",
                                                                  "its" if n == 1 else "their"))


def own_words(table):
    """What Qualcite itself writes into a twin, lower case: every replacement the table
    holds (markers, codes, pseudonyms of an older table) and the researchers' labels."""
    out = set()
    for e in (table.entries if table else []):
        if e.get("repl") and e["kind"] != "retained":
            out.add(" ".join(str(e["repl"]).split()).casefold())
    for rec in (table.participants.values() if table else []):
        for k in ("pseudonym", "code"):
            if rec.get(k):
                out.add(str(rec[k]).casefold())
    return out


def is_own(text, row_text, own):
    """True if `text` is something Qualcite wrote: a replacement of the table, a marker in
    square brackets, or a part of one."""
    t = text.casefold().strip()
    if t in own or t.strip("[]") in {o.strip("[]") for o in own}:
        return True
    if MARKER_RX.fullmatch(text.strip()):
        return True
    for m in MARKER_RX.finditer(row_text):             # inside a marker, or overlapping one
        inner = m.group(0)[1:-1].casefold()
        if t.strip("[]") and (t.strip("[]") in inner or inner in t):
            return True
    return False


def last_run(locked):
    """Facts about the last second look, and nothing from a transcript."""
    runs = [r for r in (draft.record(locked)["runs"] if locked else []) if r.get("pass") == "second look at the twins"]
    return runs[-1] if runs else None


def run(prep, study, config=None, say=None, stop=None, first_third=1, budget=draft.PIECE_WORDS, pause=10):
    """Read every current twin. Returns counts only. Raises draft.Stopped, or
    localmodel.Refused if the server stops answering; what was read is kept."""
    say = say or (lambda *a: None)
    config = config or localmodel.Config()
    state_ = localmodel.ready(config)                  # Refused, in plain words, unless it may be given wording
    server = config.server(timeout=1800)
    at = prep._pipeline()
    locked = prep.locked
    d = draft.folder(locked)
    table = prep.table_object()
    if table is None:
        raise model.ModelError("There is no Anonymisation Table yet.")
    twins = from_twins(study)
    if not twins:
        raise model.ModelError("There is no twin to read yet. Start the run (step 4) first: it makes them.")
    try:
        manifest = model.read_json(os.path.join(prep.audit, "manifest.json"))
    except (OSError, ValueError):
        manifest = {}
    raw_of = {k: os.path.basename(str(v.get("raw", "")).replace("\\", "/"))
              for k, v in (manifest.items() if isinstance(manifest, dict) else ()) if isinstance(v, dict)}
    own = own_words(table)
    system = draft.prompt(NOTE) + "\n\n" + draft.prompt(draft.FIND)
    reader = draft.Reader(server, budget, pause, stop, at)
    stamp = "%s|%s" % (state_["model_file"], budget)
    facts, t0 = Counter(), time.time()
    looked = draft._json(looked_path(study.p), {})
    looked = {k: v for k, v in looked.items() if isinstance(v, str)}
    texts = {f: at.read_vtt(os.path.join(prep.raw, f)) for f in draft.raw_files(prep)}
    found, unplaced = {}, []
    with draft.awake():
        for i, (src, rows, digest) in enumerate(twins):
            say(i, len(twins), "second look")
            name = src["file"]
            raw = raw_of.get(name, "")
            cues = [{"n": k, "speaker": r.get("speaker") or "", "text": r.get("content") or ""} for k, r in enumerate(rows)]
            sig = draft.sha("%s|%s|%s|%s" % (digest, draft.FIND, NOTE, stamp))
            kept_path = os.path.join(d, "read", (raw or name) + ".twin.json")
            kept = draft._json(kept_path, {})
            if kept.get("sig") == sig:
                items = kept["items"]
                facts["twins read before (not read again)"] += 1
            else:
                items = reader.find(cues, system)
                draft._save(kept_path, {"sig": sig, "items": items})
            facts["twins read"] += 1
            by_n = {c["n"]: c for c in texts.get(raw, [])}
            for it in items:
                if it.get("label") and not it.get("cues"):
                    facts["a speaker's label (Qualcite wrote it: taken off)"] += 1
                    continue
                where = [k for k in it["cues"] if 0 <= k < len(rows)]
                if all(is_own(it["text"], cues[k]["text"], own) for k in where):
                    facts["replacements Qualcite itself made (taken off)"] += 1
                    continue
                facts["items left after Qualcite's own replacements were taken off"] += 1
                at_raw = []
                for k in where:
                    span = range(int(rows[k].get("cue") or 0), int(rows[k].get("last") or rows[k].get("cue") or 0) + 1)
                    at_raw += [n for n in span if n in by_n and it["text"] in by_n[n]["text"]] or \
                              [n for n in span if n in by_n and it["text"].casefold() in by_n[n]["text"].casefold()]
                if not at_raw:
                    facts["not in the raw transcript as written (listed for you to find)"] += 1
                    unplaced.append({"twin": os.path.splitext(name)[0], "time": rows[where[0]].get("time", "") if where
                                     else "", "text": it["text"], "kind": it["kind"]})
                    continue
                found.setdefault(raw, []).append(dict(it, cues=sorted(set(at_raw)), group="twin|" + str(it.get("group"))))
            looked[name] = digest
    facts.update(reader.facts)
    rec = draft.record(locked)
    path = draft.suggestions_path(locked)
    was = draft._json(path, {})
    have = [r for r in was.get("rows", []) if isinstance(r, dict)]
    old = {r["id"]: r for r in have if r.get("id")}
    rows_new, _now, more = draft.work_out(at, table, texts, found, {}, old, set(rec["rejected"]), set(rec["removed"]),
                                          (), first_third)
    for k in ("forms your table already holds", "rejected before (not offered again)"):
        if more.get(k):
            facts[k] = more[k]
    added = 0
    for r in rows_new:
        if r["id"] in old:
            continue
        r["why"] = WHY + r["why"][len("found by the model on this computer"):] \
            if r["why"].startswith("found by the model on this computer") else WHY + "; " + r["why"]
        have.append(r)
        added += 1
    if added:
        draft._save(path, {"_about": "IDENTIFIABLE: real names. Suggestions of the language model on this computer, "
                                     "waiting for the researcher. Never open with an AI.",
                           "made": model.now(), "rows": have})
    facts["suggestions added to the list in step 3"] = added
    # what stays in the project folder: file names, digests, numbers, and anonymised wording the twin already holds
    current = {src["file"] for src, _r, _d in twins}
    os.makedirs(os.path.dirname(looked_path(study.p)), exist_ok=True)
    draft._save(looked_path(study.p), {k: v for k, v in looked.items() if k in current})
    draft._save(unplaced_path(study.p), {
        "_about": "Wording the model on this computer pointed to in an anonymised twin, that Qualcite could not find "
                  "in the raw transcript as written. Anonymised text only. Look at the place in the transcript; if "
                  "it identifies someone, add the raw wording to the table (step 3, a row of your own).",
        "made": model.now(), "items": unplaced})
    facts["seconds"] = int(time.time() - t0)
    counts = {k: int(v) for k, v in facts.items()}
    rec = draft.record(locked)
    rec["runs"].append({"when": model.now(), "stopped": False, "pass": "second look at the twins",
                        "model file": state_["model_file"], "chosen in Phase 0": state_["chosen"],
                        "context": state_["context"], "build": state_["build"], "find prompt": draft.FIND,
                        "twin note": NOTE, "seed": localmodel.SEED, "temperature": 0, "piece words": budget,
                        "counts": counts})
    draft.save_record(locked, rec)
    result = {"step": "twinlook", "ok": True, "counts": counts}
    model.write_json(study.p.path("records", "%s_twinlook.json" % time.strftime("%Y%m%d-%H%M%S")),
                     dict(result, when=model.now()))
    return result
