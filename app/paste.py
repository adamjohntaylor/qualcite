#!/usr/bin/env python3
"""paste.py - the copy-and-paste route to an AI (the University's Spark, or any
AI the researcher is allowed to use that has no access to folders).

Two jobs go this way, a transcript at a time: tidying the wording, and a first
pass at coding. For each piece Qualcite prepares the text to paste (the rules,
then the piece), and takes back what the AI replied when the researcher pastes
it into the page. Nothing is sent anywhere by Qualcite: the text leaves this
computer only in the researcher's own clipboard.

What comes back passes the checks the Claude route's results pass:

    tidying   the rows are checked piece by piece as they arrive and are saved as
              work/tidy/<name>/rows-NN.json, the files Claude writes; "Check
              Claude's work" and "Build into the project" then treat them alike.
    coding    every coding is placed on its passage (exchange.locate: the words
              must be found in the turn it names) before it is kept, and the
              import is exchange.ai_import, the one the Claude route uses.

Everything read and written here is anonymised text in the project root.
Standard library only.

Drawn from spark.py 1.2.0 and rows_tool.py of AnonTranscripts
(app/pipeline/README.md says what was taken and what was left).
"""
import glob
import hashlib
import json
import os
import re
import sys
from collections import Counter

sys.dont_write_bytecode = True

import exchange                            # noqa: E402
import model                               # noqa: E402
import sources                             # noqa: E402
from study import SEP                      # noqa: E402
from text import parse_turns               # noqa: E402

DEFAULT_AI = "Spark"
SECTION_WORDS = 2500
MAX_REPLY = 2000000

TIDY_RULES = """You are tidying one piece of an interview transcript. The text is anonymised: anything in square
brackets, such as [Researcher 1] or [community network A], is a replacement and must be kept exactly.

Each line below is one cue: [number] time speaker: text.

Reply with a JSON list of rows and nothing before it:

[
 {"cue": 1, "content": "the tidied words"},
 {"cue": 3, "content": "the tidied words"}
]

- A row starts at a cue and runs to the cue before the next row. The first row starts at the first
  cue of this piece. A row never crosses a change of speaker. Do not write the speaker or the time.
- One row for each speaker turn, or for each natural paragraph of a long turn (break at about 100 to
  150 words, at a change of topic). A sentence that runs across cues goes whole into the row where
  it starts.
- Do: join fragments into flowing sentences; correct punctuation; remove stutters and doubled words;
  correct a misheard word when the context makes the intended word obvious, unless the correction
  would be a name.
- Do not: change the order of words; leave out or summarise anything; add words that were not
  spoken; change anything in square brackets, or a pseudonym; turn a word into a proper noun.
- Mark a word [UNCLEAR] only when it cannot be made out at all.

After the JSON, on a new line, write NOTES and list briefly: anything that looks like a real name or
another detail that could identify someone, and any word you were unsure of. Do not correct a name
in the rows: only report it.
"""

CODE_RULES = """You are making a first pass at thematic coding of one section of an interview. The text is
anonymised. Each line below is one turn: #number time P (participant) or R (researcher) speaker: words.

Reply with one JSON object and nothing before it:

{
 "codebook": [{"code": "Parent > Child", "description": "what belongs here"}],
 "codings": [
  {"t": "00:08:28", "from": "first words of the passage", "to": "its last words",
   "codes": ["Parent > Child"], "note": "optional reason, or a flag"}
 ]
}

- Start from the existing codebook below. Where a passage fits a code as its description defines it,
  use that code, written as its full path with levels joined by " > ". Do not rename or redefine a code.
- Add a code only where the data does not fit: a short noun-phrase name, under a fitting parent, with a
  one-sentence description. List every new code in "codebook". A code that is neither in the existing
  codebook nor listed there is refused.
- The unit is a passage inside one participant (P) turn: the sentences that carry the meaning, usually
  one to four. Not whole long turns, and not single words. A passage may take several codes.
- Code participants' words only. R turns are context. Where a participant merely agrees with the
  interviewer's wording, do not code it; where they say more, code what they add and say so in the note.
- Code disagreement and flag it in the note. Stay at the level of what is said. Leave consent and
  housekeeping exchanges uncoded.
- "t" is the time of the turn, exactly as shown. "from" and "to" are the first and last few words of
  the passage, copied character for character from that turn; or give "quote" with the whole passage
  when it is short; or "whole": true for the whole turn. Choose words that occur once in the turn.

After the JSON, on a new line, write NOTES and say briefly what you were unsure of.
"""


def ai_name(study):
    return " ".join(str(study.settings.get("paste_ai") or DEFAULT_AI).split())[:40] or DEFAULT_AI


def ai_user(study):
    return "%s (auto)" % ai_name(study)


def _source(study, sid):
    src = study.source(sid)
    if not src or src.get("missing"):
        raise KeyError("source")
    return src


# --------------------------------------------------------------------------
# reading a reply
# --------------------------------------------------------------------------
def find_json(text, want):
    """The first complete JSON value of the wanted kind in the reply, and the text after it."""
    dec = json.JSONDecoder()
    for m in re.finditer(r"\[" if want == "rows" else r"\{", text):
        try:
            obj, end = dec.raw_decode(text, m.start())
        except ValueError:
            continue
        if want == "rows" and isinstance(obj, list) and obj and all(isinstance(r, dict) and "cue" in r for r in obj):
            return obj, text[end:]
        if want == "codings" and isinstance(obj, dict) and isinstance(obj.get("codings"), list):
            return obj, text[end:]
    return None, ""


def notes_of(rest):
    s = rest.strip().lstrip("`").strip()
    s = re.sub(r"^NOTES\s*:?\s*", "", s)
    return s[:6000]


def _reply(reply):
    reply = str(reply or "")
    if not reply.strip():
        raise ValueError("Paste the AI's whole reply into the box first.")
    if len(reply) > MAX_REPLY:
        raise ValueError("That is far more text than one reply. Paste the reply to this piece only.")
    return reply.replace("\r\n", "\n")


# --------------------------------------------------------------------------
# tidying
# --------------------------------------------------------------------------
def _tidy_wd(study, src):
    return os.path.join(sources.tidy_dir(study), sources.stem(src))


def _chunks(study, src):
    """[(k, path, first cue, last cue, cue lines)] for the pieces of one transcript."""
    out = []
    for path in sorted(glob.glob(os.path.join(_tidy_wd(study, src), "chunk-[0-9]*.md"))):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        m = re.search(r"cues (\d+)-(\d+)", text.split("\n", 1)[0])
        if not m:
            continue
        lines = [l for l in text.split("\n") if re.match(r"^\[\d+\] ", l)]
        out.append((int(os.path.basename(path)[6:8]), path, int(m.group(1)), int(m.group(2)), lines))
    return out


def _rows_path(study, src, k):
    return os.path.join(_tidy_wd(study, src), "rows-%02d.json" % k)


def _saved_rows(study, src, k):
    try:
        with open(_rows_path(study, src, k), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if isinstance(d, dict):
        d = d.get("rows", [])
    return d if isinstance(d, list) and d else None


def tidy_list(study):
    """Where each transcript stands for tidying by copy and paste. Names and counts."""
    out = []
    for s in study.sources:
        if s.get("missing") or not os.path.isfile(sources.vtt_of(study, s)):
            continue
        t = sources.tidy_state(study, s)
        if t["outdated"]:
            stage = "again"
        elif not t["chunks"]:
            stage = "notready"
        elif t["tidied"]:
            stage = "done"
        else:
            stage = "pieces"
        saved = [k for k, _p, _a, _b, _l in _chunks(study, s) if _saved_rows(study, s, k)] if stage in ("pieces", "done") else []
        out.append({"id": s["id"], "name": s["name"], "stage": stage, "pieces": t["chunks"], "saved": saved})
    return out


def _tidy_ready(study, src):
    t = sources.tidy_state(study, src)
    if t["outdated"]:
        raise ValueError("This transcript has been anonymised again since it was made ready for tidying. "
                         "Click 'Get the transcripts ready' first; its earlier tidied rows are not used.")
    chunks = _chunks(study, src)
    if not chunks:
        raise ValueError("This transcript has not been made ready for tidying yet. Click 'Get the transcripts ready' first.")
    return chunks


def tidy_piece(study, sid, k=None):
    """What to paste for one piece: the rules, then the cues. With no k, the first piece not yet saved."""
    src = _source(study, sid)
    chunks = _tidy_ready(study, src)
    if k is None:
        k = next((c[0] for c in chunks if not _saved_rows(study, src, c[0])), chunks[-1][0])
    c = next((c for c in chunks if c[0] == int(k)), None)
    if c is None:
        raise ValueError("There is no such piece.")
    k, _path, a, b, lines = c
    payload = "%s\nPIECE %d of %d of this interview: cues %d to %d. The first row must start at cue %d.\n\n%s\n" % (
        TIDY_RULES, k, len(chunks), a, b, a, "\n".join(lines))
    notes = ""
    try:
        with open(os.path.join(_tidy_wd(study, src), "notes-%02d.txt" % k), encoding="utf-8") as f:
            notes = f.read()
    except OSError:
        pass
    return {"source": sid, "name": src["name"], "k": k, "of": len(chunks), "first": a, "last": b, "text": payload,
            "saved": bool(_saved_rows(study, src, k)), "notes": notes, "ai": ai_name(study),
            "all_saved": all(_saved_rows(study, src, c[0]) for c in chunks)}


def hard_check(rows, a, b):
    out, prev = [], None
    for i, r in enumerate(rows, 1):
        try:
            n = int(r["cue"])
        except (KeyError, TypeError, ValueError):
            return ["row %d has no whole-number cue" % i]
        if not isinstance(r.get("content"), str) or not r["content"].strip():
            out.append("row at cue %d has no content" % n)
        if n < a or n > b:
            out.append("row at cue %d is outside this piece (cues %d to %d)" % (n, a, b))
        if prev is not None and n <= prev:
            out.append("row at cue %d does not come after cue %d" % (n, prev))
        prev = n
        r["cue"] = n
    if rows and rows[0].get("cue") != a:
        out.insert(0, "the first row starts at cue %s, not at cue %d, the first cue of the piece" % (rows[0].get("cue"), a))
    return out


def _in_piece(messages, a, b):
    keep = []
    for m in messages:
        hit = re.search(r"cue (\d+)", m)
        if not hit or a <= int(hit.group(1)) <= b:
            keep.append(m)
    return keep


def tidy_reply(study, sid, k, reply, accept=False):
    """Read the rows from a pasted reply, check them as "Check Claude's work" would, and
    save them if they pass. Warnings alone can be accepted; errors cannot."""
    src = _source(study, sid)
    chunks = _tidy_ready(study, src)
    c = next((c for c in chunks if c[0] == int(k)), None)
    if c is None:
        raise ValueError("There is no such piece.")
    k, _path, a, b, _lines = c
    earlier = []
    for j, _p, _a, _b, _l in chunks:
        if j >= k:
            break
        got = _saved_rows(study, src, j)
        if not got:
            raise ValueError("Piece %d has not been saved yet. The pieces of a transcript are done in order." % j)
        earlier += got
    rows, rest = find_json(_reply(reply), "rows")
    name = ai_name(study)
    if rows is None:
        return {"ok": False, "saved": False, "rows": 0, "errors": [
            "No complete list of rows was found in what was pasted. If %s stopped part-way, ask it to give "
            "the piece again, and paste the whole reply." % name], "warnings": [], "fix": ""}
    rows = [{"cue": r.get("cue"), "content": r.get("content")} for r in rows]
    errors, warnings = hard_check(rows, a, b), []
    if not errors:
        nb = sources.nb()
        cues = nb.read_vtt(sources.vtt_of(study, src))
        _built, e2, w2 = nb.validate(cues[:b], earlier + rows)
        errors, warnings = _in_piece(e2, a, b), _in_piece(w2, a, b)
    out = {"ok": not errors and (accept or not warnings), "saved": False, "rows": len(rows), "errors": errors,
           "warnings": warnings, "fix": ""}
    if errors or warnings:
        out["fix"] = ("The checking script reports these problems with your rows for this piece (cues %d to %d):\n" % (a, b)
                      + "\n".join("- " + m for m in errors + warnings)
                      + "\n\nKeep every word that was spoken and everything in square brackets. "
                      "Return the complete corrected JSON for the whole piece again, then NOTES.")
    if not out["ok"]:
        return out
    wd = _tidy_wd(study, src)
    with open(_rows_path(study, src, k), "w", encoding="utf-8", newline="\n") as f:
        json.dump(rows, f, indent=0, ensure_ascii=False)
    with open(os.path.join(wd, "notes-%02d.txt" % k), "w", encoding="utf-8", newline="\n") as f:
        f.write(notes_of(rest) + "\n")
    out.update(saved=True, notes=notes_of(rest),
               left=len([1 for c2 in chunks if not _saved_rows(study, src, c2[0])]))
    return out


def tidy_clear(study, sid, k):
    """Set one piece's saved rows aside so that the piece can be done again. Later pieces
    go with it, since each is checked against the ones before."""
    src = _source(study, sid)
    n = 0
    for j, _p, _a, _b, _l in _chunks(study, src):
        if j >= int(k):
            for path in (_rows_path(study, src, j), os.path.join(_tidy_wd(study, src), "notes-%02d.txt" % j)):
                if os.path.isfile(path):
                    os.remove(path)
                    n += path.endswith(".json")
    return {"cleared": n}


# --------------------------------------------------------------------------
# coding
# --------------------------------------------------------------------------
def _code_wd(study, src):
    return study.p.path("work", "paste", src["id"])


def _text(study, src):
    text = study.text(src)
    if text is None:
        raise ValueError("This interview has not been built into the project yet (start the run, step 3 of the workflow), so there is "
                         "nothing to code.")
    return text


def _sections(study, src, save=True):
    """The sections of one interview, cut afresh when its text has changed (codings saved
    for the earlier wording are set aside with it). With save=False nothing is written:
    the answer says how the interview would be cut."""
    text = _text(study, src)
    turns = parse_turns(text, study.researchers())
    if not turns:
        raise ValueError("This interview's text has no turns to code.")
    wd = _code_wd(study, src)
    mark = hashlib.sha1(text.encode("utf-8")).hexdigest()
    try:
        idx = model.read_json(os.path.join(wd, "sections.json"))
    except (OSError, ValueError):
        idx = None
    if not isinstance(idx, dict) or idx.get("text") != mark or idx.get("words") != SECTION_WORDS:
        groups, cur, words = [], [], 0
        for t in turns:
            w = len(text[t["body"]:t["end"]].split())
            if cur and words + w > SECTION_WORDS:
                groups.append(cur)
                cur, words = [], 0
            cur.append(t)
            words += w
        if cur:
            groups.append(cur)
        idx = {"text": mark, "words": SECTION_WORDS, "imported": False, "fresh": True,
               "sections": [{"n": k, "first": g[0]["n"], "last": g[-1]["n"]} for k, g in enumerate(groups, 1)]}
        if save:
            os.makedirs(wd, exist_ok=True)
            for old in glob.glob(os.path.join(wd, "codings-[0-9]*.json")):
                os.remove(old)
            del idx["fresh"]
            model.write_json(os.path.join(wd, "sections.json"), idx)
    return text, turns, idx


def _saved_codings(study, src, k):
    try:
        d = model.read_json(os.path.join(_code_wd(study, src), "codings-%02d.json" % k))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def code_list(study):
    """Where each interview stands for coding by copy and paste. Names and counts."""
    out = []
    coded = Counter(c["source"] for c in study.codings)
    for s in study.sources:
        if s.get("missing"):
            continue
        if study.text(s) is None:
            out.append({"id": s["id"], "name": s["name"], "stage": "notbuilt", "sections": 0, "saved": [],
                        "codings": 0, "imported": False})
            continue
        try:
            _t, _turns, idx = _sections(study, s, save=False)
        except ValueError:
            continue
        saved = [] if idx.get("fresh") else [x["n"] for x in idx["sections"] if _saved_codings(study, s, x["n"])]
        out.append({"id": s["id"], "name": s["name"], "sections": len(idx["sections"]), "saved": saved,
                    "codings": coded[s["id"]], "imported": bool(idx.get("imported")),
                    "stage": "imported" if idx.get("imported") else
                    "ready" if len(saved) == len(idx["sections"]) else "sections"})
    return out


def _codebook_text(study):
    lines = ["- %s%s" % (study.code_path(c["id"]), ": " + c["description"] if c.get("description") else "")
             for c in sorted(study.codes, key=lambda c: study.code_path(c["id"]))]
    return "EXISTING CODEBOOK (%d codes)\n%s\n" % (len(lines), "\n".join(lines) if lines else "(no codes yet)")


def code_piece(study, sid, k=None):
    src = _source(study, sid)
    text, turns, idx = _sections(study, src)
    if k is None:
        k = next((x["n"] for x in idx["sections"] if not _saved_codings(study, src, x["n"])), idx["sections"][-1]["n"])
    sec = next((x for x in idx["sections"] if x["n"] == int(k)), None)
    if sec is None:
        raise ValueError("There is no such section.")
    body = "".join("#%d %s %s %s: %s\n\n" % (t["n"], t["ts"], "R" if t["researcher"] else "P", t["speaker"],
                                           text[t["body"]:t["end"]])
                   for t in turns if sec["first"] <= t["n"] <= sec["last"])
    payload = "%s\n%s\nINTERVIEW %s, section %d of %d: turns #%d to #%d.\n\n%s" % (
        CODE_RULES, _codebook_text(study), src["name"], sec["n"], len(idx["sections"]), sec["first"], sec["last"], body)
    saved = _saved_codings(study, src, sec["n"])
    return {"source": sid, "name": src["name"], "k": sec["n"], "of": len(idx["sections"]), "first": sec["first"],
            "last": sec["last"], "text": payload, "saved": bool(saved), "ai": ai_name(study),
            "notes": (saved or {}).get("notes", ""), "kept": len((saved or {}).get("codings", [])),
            "all_saved": all(_saved_codings(study, src, x["n"]) for x in idx["sections"]),
            "imported": bool(idx.get("imported"))}


def _path(code):
    return SEP.join(p.strip() for p in str(code).split(SEP.strip()) if p.strip())


def check_codings(study, src, text, turns, sec, obj):
    """Place every coding as the import will. Returns (kept, refused, new codes)."""
    known = {study.code_path(c["id"]) for c in study.codes}
    new = {}
    for e in obj.get("codebook") or []:
        if isinstance(e, dict) and e.get("code") and _path(e["code"]) not in known:
            new[_path(e["code"])] = " ".join(str(e.get("description") or "").split())
    inside = [t for t in turns if sec["first"] <= t["n"] <= sec["last"]]
    times = {t["ts"] for t in inside}
    good, bad = [], []
    for c in obj.get("codings") or []:
        if not isinstance(c, dict):
            bad.append({"t": "", "from": "", "why": "not a coding"})
            continue
        c = {k: c[k] for k in ("t", "from", "to", "quote", "whole", "codes", "note") if k in c}
        c["source"] = src["name"]
        c["t"] = str(c.get("t", ""))[:8]
        codes = c.get("codes")
        why = ""
        if c["t"] not in times:
            why = "there is no turn at %s in this section" % (c["t"] or "(no time)")
        elif not isinstance(codes, list) or not codes:
            why = "it names no code"
        else:
            c["codes"] = [_path(x) for x in codes]
            unknown = [x for x in c["codes"] if x not in known and x not in new]
            if unknown:
                why = "not in the codebook: %s" % "; ".join(unknown)
            else:
                try:
                    exchange.locate(text, inside, c)
                except ValueError as err:
                    why = str(err)
        if why:
            bad.append({"t": c.get("t", ""), "from": str(c.get("quote") or c.get("from") or "")[:60], "why": why})
        else:
            good.append(c)
    return good, bad, new


def code_reply(study, sid, k, reply, drop=False):
    """Read the codings from a pasted reply and place each on its passage. With `drop`,
    those that cannot be placed are left out and the rest are kept."""
    src = _source(study, sid)
    text, turns, idx = _sections(study, src)
    sec = next((x for x in idx["sections"] if x["n"] == int(k)), None)
    if sec is None:
        raise ValueError("There is no such section.")
    obj, rest = find_json(_reply(reply), "codings")
    name = ai_name(study)
    if obj is None:
        return {"ok": False, "saved": False, "placed": 0, "refused": [], "new": [], "fix": "", "errors": [
            "No complete set of codings was found in what was pasted. If %s stopped part-way, ask it to give "
            "the section again, and paste the whole reply." % name]}
    good, bad, new = check_codings(study, src, text, turns, sec, obj)
    used = {x for c in good for x in c["codes"]}
    out = {"ok": not bad or bool(drop), "saved": False, "placed": len(good), "refused": bad, "errors": [],
           "new": [{"code": c, "description": d} for c, d in new.items() if c in used], "fix": ""}
    if bad:
        out["fix"] = ("The checking script could not place these codings:\n"
                      + "\n".join('- t %s, from "%s": %s' % (b["t"], b["from"], b["why"]) for b in bad)
                      + '\n\n"from" and "to" (or "quote") must be copied character for character from one participant '
                      'turn of this section, "t" must be that turn\'s time, and every code must be an existing code '
                      'path or be listed in "codebook". Return the complete corrected JSON for this section again, '
                      'then NOTES.')
    if not out["ok"]:
        return out
    model.write_json(os.path.join(_code_wd(study, src), "codings-%02d.json" % sec["n"]),
                     {"codebook": out["new"], "codings": good, "notes": notes_of(rest)})
    idx["imported"] = False
    model.write_json(os.path.join(_code_wd(study, src), "sections.json"), idx)
    out.update(saved=True, notes=notes_of(rest),
               left=len([1 for x in idx["sections"] if not _saved_codings(study, src, x["n"])]))
    return out


def code_clear(study, sid, k):
    src = _source(study, sid)
    path = os.path.join(_code_wd(study, src), "codings-%02d.json" % int(k))
    if os.path.isfile(path):
        os.remove(path)
        return {"cleared": 1}
    return {"cleared": 0}


def code_gathered(study, sid):
    """What has been kept for one interview so far: its codings, and the codes proposed."""
    src = _source(study, sid)
    _text_, _turns, idx = _sections(study, src)
    codebook, codings = {}, []
    for x in idx["sections"]:
        part = _saved_codings(study, src, x["n"]) or {}
        for e in part.get("codebook") or []:
            codebook.setdefault(e["code"], e.get("description") or "")
        codings += part.get("codings") or []
    return src, idx, codebook, codings


def code_import(study, sid, drop_codes=()):
    """Import what has been kept for one interview, through the import the Claude route
    uses. Proposed codes named in `drop_codes` are left out, with any coding that used
    nothing else."""
    src, idx, codebook, codings = code_gathered(study, sid)
    if not codings:
        raise ValueError("No codings have been kept for this interview yet.")
    drop = {_path(c) for c in drop_codes}
    kept = []
    for c in codings:
        codes = [x for x in c["codes"] if x not in drop]
        if codes:
            kept.append(dict(c, codes=codes))
    spec = {"codebook": [{"code": c, "description": d} for c, d in codebook.items() if c not in drop], "codings": kept}
    r = exchange.ai_import(study, spec, ai_user(study))
    idx["imported"] = True
    model.write_json(os.path.join(_code_wd(study, src), "sections.json"), idx)
    r["dropped_codes"] = len(drop & set(codebook))
    return r


def status(study):
    return {"ai": ai_name(study), "user": ai_user(study), "tidy": tidy_list(study), "code": code_list(study)}
