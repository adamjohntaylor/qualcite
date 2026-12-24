#!/usr/bin/env python3
"""paste.py - the copy-and-paste route to an AI (a university's own AI service, or any
AI the researcher is allowed to use that has no access to folders).

One job goes this way, an interview at a time: a first pass at coding. (Tidying
went this way too until 2.9.16, when the model on this computer took it over;
that code was removed in 4.2.1.) For each section Qualcite prepares the text to
paste (the rules, then the section), and takes back what the AI replied when the
researcher pastes it into the page. Nothing is sent anywhere by Qualcite: the text leaves this
computer only in the researcher's own clipboard.

What comes back passes the checks the Claude route's results pass:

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
from study import SEP                      # noqa: E402
from text import parse_turns               # noqa: E402

DEFAULT_AI = "Outside AI"                  # until 6.4.3 "Spark", one university's service; a name only
SECTION_WORDS = 2500
MAX_REPLY = 2000000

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


# --------------------------------------------------------------------------
# coding
# --------------------------------------------------------------------------
def _code_wd(study, src):
    return study.p.path("work", "paste", src["id"])


def _text(study, src):
    text = study.text(src)
    if text is None:
        raise ValueError("This interview has not been built into the project yet (start the run, step 4 of the workflow), so there is "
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
    return {"ai": ai_name(study), "user": ai_user(study), "code": code_list(study)}
