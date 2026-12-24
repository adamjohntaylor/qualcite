#!/usr/bin/env python3
"""answers.py - what comes back from an outside AI by paste, for a prompt Gatehouse wrote
(docs/DESIGN-history.md section 18, step 3; Adam's decisions 9, 10, 11 and 14).

This is the main program's, not Gatehouse's. It never calls an AI and connects to nothing.
It reads and writes in the project root only, which holds anonymised material only.

THE KEPT PROMPTS. Gatehouse keeps each dialogue in <project>/gatehouse/dialogues/<id>/, with
each prompt written from it as prompt-<stamp>.json and .md. They are read here as files:
the two programs never call each other.

THE PASTE BOX reads one answer, for one kept prompt, in one of three return forms:

  themes-1    themes, memos and notes (kind, heading, summary, body, cited passages of
              participant code, time and the words quoted). Kept as they are: the words
              quoted are not checked (decision 11). The Themes page shows them (step 4).
  codebook-1  codebook changes: new, rename, describe, move, merge. Applied at once, all or
              none, after a dated copy of the codebook and its codings is kept (decision 14).
  codings     the form the coding import already reads (ai_export/codings.json), imported by
              exchange.ai_import, as Import codings does it.

What does not fit is refused with a plain reason and nothing is changed or kept. What fits is
kept as a dated file beside the prompt that produced it: returned-<prompt stamp>-<when>.json
(decision 10).

THE COPIES of the codebook and codings are in <project>/backups/codebook/<when>.json, and are
never deleted. *Roll back* restores one (Adam, 2026-12-16: "Carry later coding over"): first a
copy of the present is kept, so a roll back can itself be undone; then the codebook and
codings are those of the copy, and a coding made after the copy was taken is carried over if
its code is in the copy; the rest are counted, and are in the copy of the present.

Standard library only.
"""
import copy
import datetime
import json
import os
import re
import sys
import time

sys.dont_write_bytecode = True

from study import SEP, new_id, now       # noqa: E402

KINDS = ("theme", "memo", "note")
CHANGES = ("new", "rename", "describe", "move", "merge")
DIALOGUE_RE = re.compile(r"^[0-9]{8}-[0-9]{6}-[a-z]+$")
STAMP_RE = re.compile(r"^[0-9]{8}-[0-9]{6}$")
COPY_RE = re.compile(r"^([0-9]{8}-[0-9]{6})(?:-([0-9]+))?\.json$")
TIME_RE = re.compile(r"^\d{1,2}:\d{2}:\d{2}$")
PARTICIPANT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,23}$")      # one word, as a transcript names a speaker
PASTE_LIMIT = 2000000                   # characters
FORM_NAMES = {"themes": "themes, memos and notes", "codebook": "codebook changes", "coding": "codings"}


class NotRead(ValueError):
    """The answer does not fit its form. Plain words; nothing was changed or kept."""


def dialogues_folder(study):
    return study.p.path("gatehouse", "dialogues")


def copies_folder(study):
    return study.p.path("backups", "codebook")


def _stamp():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def _read_json(path):
    with open(path, encoding="utf-8") as f:
        st = os.fstat(f.fileno())                        # 6.4.0: a file of the project's own, known by one name
        if st.st_nlink > 1:
            raise OSError("not a file of the project's own")
        return json.load(f)


def _write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part"
    if os.path.lexists(tmp):                             # 6.4.0: a link put there is taken away, never written through
        os.remove(tmp)
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


# --------------------------------------------------------------------------
# the kept prompts, read from Gatehouse's folder
# --------------------------------------------------------------------------
def prompts(study):
    """Every kept prompt, newest first: its dialogue, stamp, kind, form, when written, and
    how many answers have been kept for it. Whole numbers and names only."""
    out = []
    root = dialogues_folder(study)
    try:
        names = os.listdir(root)
    except OSError:
        return []
    for did in names:
        if not DIALOGUE_RE.match(did):
            continue
        folder = study.p.path("gatehouse", "dialogues", did)
        try:
            files = os.listdir(folder)
        except OSError:
            continue
        for n in files:
            m = re.match(r"^prompt-([0-9]{8}-[0-9]{6})\.json$", n)
            if not m:
                continue
            try:
                p = _read_json(os.path.join(folder, n))
            except (OSError, ValueError):
                continue
            stamp = m.group(1)
            out.append({"dialogue": did, "stamp": stamp, "kind": str(p.get("kind") or did.split("-")[-1]),
                        "form": str(p.get("form") or ""), "written": int(p.get("written") or 0),
                        "edited": bool(p.get("edited")),
                        "answers": len([x for x in files if x.startswith("returned-%s-" % stamp)])})
    out.sort(key=lambda p: (p["written"], p["stamp"]), reverse=True)
    return out


def the_prompt(study, did, stamp):
    if not DIALOGUE_RE.match(str(did or "")) or not STAMP_RE.match(str(stamp or "")):
        raise NotRead("Choose the prompt this answer is for.")
    path = study.p.path("gatehouse", "dialogues", did, "prompt-%s.json" % stamp)
    if not os.path.isfile(path):
        raise NotRead("That prompt is not kept in this project. Choose another.")
    p = _read_json(path)
    return {"dialogue": did, "stamp": stamp, "form": str(p.get("form") or ""), "kind": p.get("kind")}


# --------------------------------------------------------------------------
# reading a pasted answer
# --------------------------------------------------------------------------
def parse(text):
    """The JSON of a pasted answer: the whole text, or the one ```json block in it."""
    text = str(text or "").strip()
    if not text:
        raise NotRead("Nothing was pasted.")
    if len(text) > PASTE_LIMIT:
        raise NotRead("That is longer than Qualcite reads in one paste (%d characters)." % PASTE_LIMIT)
    blocks = re.findall(r"```(?:json)?\s*\n(.*?)\n\s*```", text, re.S)
    if len(blocks) > 1:
        raise NotRead("The answer holds %d blocks of JSON. Paste only the one the return form asked for."
                      % len(blocks))
    body = blocks[0] if blocks else text
    try:
        d = json.loads(body)
    except RecursionError:                               # brackets inside brackets, thousands deep (6.4.0)
        raise NotRead("Qualcite could not read the answer: it is nested far more deeply than any return form. "
                      "Paste the block exactly as the AI gave it, from the first { to the last }.")
    except ValueError as err:
        raise NotRead("Qualcite could not read the answer as JSON (%s, line %d). Paste the block exactly as "
                      "the AI gave it, from the first { to the last }." % (err.msg, err.lineno))
    if not isinstance(d, dict):
        raise NotRead("The answer is not in the return form: it should begin with { and end with }.")
    return d


def form_of(d):
    if d.get("qualcite") == "themes-1":
        return "themes"
    if d.get("qualcite") == "codebook-1":
        return "codebook"
    if "codings" in d and "qualcite" not in d:
        return "coding"
    raise NotRead("The answer is not in any of Qualcite's return forms. It should hold \"qualcite\": "
                  "\"themes-1\" or \"codebook-1\", or be codings.")


def _text(v, what, n, limit, empty=False):
    if not isinstance(v, str) or (not empty and not v.strip()):
        raise NotRead("Entry %d: %s is missing or empty." % (n, what))
    if len(v) > limit:
        raise NotRead("Entry %d: %s is longer than %d characters." % (n, what, limit))
    return v.strip()


def check_themes(d):
    entries = d.get("entries")
    if not isinstance(entries, list) or not entries:
        raise NotRead("The answer has no entries: \"entries\" should be a list of themes, memos or notes.")
    out = []
    for n, e in enumerate(entries, 1):
        if not isinstance(e, dict):
            raise NotRead("Entry %d is not in the form." % n)
        kind = str(e.get("kind") or "").strip().lower()
        if kind not in KINDS:
            raise NotRead("Entry %d: \"kind\" must be theme, memo or note, not %r." % (n, str(e.get("kind"))[:30]))
        ps = e.get("passages", [])
        if not isinstance(ps, list):
            raise NotRead("Entry %d: \"passages\" should be a list." % n)
        passages = []
        for k, p in enumerate(ps, 1):
            if not isinstance(p, dict):
                raise NotRead("Entry %d, passage %d is not in the form." % (n, k))
            who = str(p.get("participant") or "").strip()
            if not PARTICIPANT_RE.match(who):
                raise NotRead("Entry %d, passage %d: the participant must be a code as the transcript gives it, "
                              "one word (such as P3 or SL2), not %r." % (n, k, who[:30]))
            t = str(p.get("time") or "").strip()
            if not TIME_RE.match(t):
                raise NotRead("Entry %d, passage %d: the time must be as the transcript gives it, hh:mm:ss, not %r."
                              % (n, k, t[:20]))
            quote = p.get("quote")
            if not isinstance(quote, str) or not quote.strip():
                raise NotRead("Entry %d, passage %d: the words quoted are missing." % (n, k))
            h, m, s = (int(x) for x in t.split(":"))
            passages.append({"participant": who, "time": "%02d:%02d:%02d" % (h, m, s), "quote": quote.strip()[:5000]})
        out.append({"kind": kind, "heading": _text(e.get("heading"), "the heading", n, 300),
                    "summary": _text(e.get("summary"), "the summary", n, 2000),
                    "body": _text(e.get("body", ""), "the body", n, 100000, empty=True),
                    "passages": passages})
    return out


# --------------------------------------------------------------------------
# codebook changes
# --------------------------------------------------------------------------
def _path(study, cid):
    return study.code_path(cid)


def _find(study, path, n):
    path = SEP.join(p.strip() for p in str(path or "").split(SEP.strip()) if p.strip())
    if not path:
        raise NotRead("Change %d: no code is named." % n)
    for c in study.codes:
        if _path(study, c["id"]) == path:
            return c
    raise NotRead("Change %d: there is no code %r in the codebook." % (n, path[:120]))


def _clash(study, name, parent, me, n):
    if any(c["name"].lower() == name.lower() and c.get("parent") == parent and c["id"] != me for c in study.codes):
        raise NotRead("Change %d: there is already a code called %r there." % (n, name[:80]))


def check_changes(d):
    ch = d.get("changes")
    if not isinstance(ch, list) or not ch:
        raise NotRead("The answer has no changes: \"changes\" should be a list.")
    for n, c in enumerate(ch, 1):
        if not isinstance(c, dict) or c.get("change") not in CHANGES:
            raise NotRead("Change %d: \"change\" must be new, rename, describe, move or merge." % n)
    return ch


def apply_changes(study, changes):
    """Every change, in order, on the project as it is in memory. Raises NotRead at the first
    that cannot be made; the caller puts the codebook and codings back."""
    done = {k: 0 for k in CHANGES}
    joined = 0
    for n, c in enumerate(changes, 1):
        kind = c["change"]
        if kind == "new":
            path = SEP.join(p.strip() for p in str(c.get("code") or "").split(SEP.strip()) if p.strip())
            if not path:
                raise NotRead("Change %d: the new code has no name." % n)
            if any(_path(study, x["id"]) == path for x in study.codes):
                raise NotRead("Change %d: the code %r is in the codebook already." % (n, path[:120]))
            desc = str(c.get("description") or "").strip()
            if not desc:
                raise NotRead("Change %d: the new code %r needs a description." % (n, path[:120]))
            cid = study.ensure_code_path(path)
            study.code(cid)["description"] = desc[:4000]
        elif kind == "rename":
            code = _find(study, c.get("code"), n)
            to = str(c.get("to") or "").strip()
            if not to or SEP.strip() in to:
                raise NotRead("Change %d: \"to\" is the new last part of the name only, with no \" > \"." % n)
            _clash(study, to, code.get("parent"), code["id"], n)
            code["name"] = to[:200]
        elif kind == "describe":
            code = _find(study, c.get("code"), n)
            desc = str(c.get("description") or "").strip()
            if not desc:
                raise NotRead("Change %d: the description is empty." % n)
            code["description"] = desc[:4000]
        elif kind == "move":
            code = _find(study, c.get("code"), n)
            under = str(c.get("under") or "").strip()
            parent = _find(study, under, n)["id"] if under else None
            if parent and parent in study.descendants(code["id"]):
                raise NotRead("Change %d: a code cannot be moved under itself." % n)
            _clash(study, code["name"], parent, code["id"], n)
            code["parent"] = parent
        elif kind == "merge":
            code = _find(study, c.get("code"), n)
            into = _find(study, c.get("into"), n)
            try:
                joined += study.merge_code(code["id"], into["id"], save=False)
            except ValueError:
                raise NotRead("Change %d: %s cannot be merged into %s, which is itself or one of its own codes."
                              % (n, _path(study, code["id"])[:80], _path(study, into["id"])[:80]))
        done[kind] += 1
    return done, joined


def keep_copy(study, why):
    """A dated copy of the codebook and its codings, never deleted. Returns its name."""
    folder = copies_folder(study)
    os.makedirs(folder, exist_ok=True)
    base = _stamp()
    name, k = base + ".json", 1
    while os.path.exists(os.path.join(folder, name)):
        k += 1
        name = "%s-%d.json" % (base, k)
    _write_json(os.path.join(folder, name), {"made": now(), "why": why, "codebook": study.codes,
                                             "codings": study.codings})
    return name


def copies(study):
    """The copies kept, newest first: name, when, why, and how many codes and codings."""
    out = []
    try:
        names = os.listdir(copies_folder(study))
    except OSError:
        return []
    for n in names:
        if not COPY_RE.match(n):
            continue
        try:
            d = _read_json(os.path.join(copies_folder(study), n))
        except (OSError, ValueError):
            continue
        out.append({"name": n, "made": d.get("made") or "", "why": str(d.get("why") or ""),
                    "codes": len(d.get("codebook") or []), "codings": len(d.get("codings") or [])})
    def order(x):
        m = COPY_RE.match(x["name"])
        return (m.group(1), int(m.group(2) or 1))
    out.sort(key=order, reverse=True)
    return out


def roll_back(study, name):
    """Restore a copy (decision 14). The present is kept as a copy first; codings made after
    the copy was taken are carried over where their code is in it (Adam, 2026-12-16)."""
    if not COPY_RE.match(str(name or "")):
        raise NotRead("Choose a copy to go back to.")
    path = os.path.join(copies_folder(study), name)
    try:
        d = _read_json(path)
    except (OSError, ValueError):
        raise NotRead("That copy cannot be read.")
    if not isinstance(d.get("codebook"), list) or not isinstance(d.get("codings"), list):
        raise NotRead("That copy cannot be read.")
    made = str(d.get("made") or "")
    present = keep_copy(study, "the codebook as it was before going back to the copy of %s" % name[:15])
    codes = copy.deepcopy(d["codebook"])
    ids = {c["id"] for c in codes}
    had = {c["id"] for c in d["codings"]}
    later = [c for c in study.codings if c["id"] not in had and str(c.get("created") or "") >= made]
    carried = [c for c in later if c["code"] in ids]
    study.d["codebook"] = codes
    study.d["codings"] = copy.deepcopy(d["codings"]) + carried
    study.save()
    return {"restored": name, "kept the present as": present, "codes": len(codes),
            "codings": len(study.codings), "carried over": len(carried),
            "not carried (their code is not in the copy)": len(later) - len(carried)}


# --------------------------------------------------------------------------
# the paste box
# --------------------------------------------------------------------------
def read_answer(study, did, stamp, text, import_codings):
    """Read one pasted answer for one kept prompt. Refuses, with the reason and nothing
    changed, what does not fit; keeps beside the prompt what does. `import_codings` is the
    present import (exchange.ai_import with the project's name for an AI's codings)."""
    p = the_prompt(study, did, stamp)
    d = parse(text)
    form = form_of(d)
    if p["form"] and form != p["form"]:
        raise NotRead("This prompt asked for %s, and the answer pasted is %s. Choose the prompt it belongs "
                      "to, or paste the right answer." % (FORM_NAMES.get(p["form"], p["form"]), FORM_NAMES[form]))
    result = {"form": form}
    if form == "themes":
        entries = check_themes(d)
        result.update(entries=len(entries), passages=sum(len(e["passages"]) for e in entries),
                      **{k + "s": len([e for e in entries if e["kind"] == k]) for k in KINDS})
        kept = {"entries": entries}
    elif form == "codebook":
        changes = check_changes(d)
        before = (copy.deepcopy(study.codes), copy.deepcopy(study.codings))
        n_codings = len(study.codings)
        try:
            done, joined = apply_changes(study, changes)
        except NotRead:
            study.d["codebook"], study.d["codings"] = before
            raise
        after = (study.codes, study.codings)
        study.d["codebook"], study.d["codings"] = before          # the copy is of the codebook before the change
        name = keep_copy(study, "before the codebook changes pasted for the prompt of %s" % stamp)
        study.d["codebook"], study.d["codings"] = after
        study.save()
        result.update(copy=name, changes=len(changes), joined=joined, **{"made " + k: v for k, v in done.items()})
        result["codings before"], result["codings after"] = n_codings, len(study.codings)
        kept = {"changes": changes}
    else:
        if not isinstance(d.get("codings"), list):
            raise NotRead("\"codings\" should be a list.")
        r = import_codings(d)
        result.update(added=r["added"], duplicates=r["duplicates"], failures=len(r["failures"]),
                      unused=len(r["unused"]))
        result["failures_listed"] = r["failures"][:50]
        kept = {"codebook": d.get("codebook") or [], "codings": d["codings"]}
    when = _stamp()
    folder = study.p.path("gatehouse", "dialogues", did)
    name = "returned-%s-%s.json" % (stamp, when)
    k = 1
    while os.path.exists(os.path.join(folder, name)):
        k += 1
        name = "returned-%s-%s-%d.json" % (stamp, when, k)
    _write_json(os.path.join(folder, name), dict(kept, form=form, prompt=stamp, dialogue=did, pasted=int(time.time()),
                                                 id=new_id(), result={k: v for k, v in result.items()
                                                                      if k != "failures_listed"}))
    result["kept as"] = name
    return result


def themes(study):
    """Every theme, memo and note pasted back, newest first, for the Themes page (step 4)."""
    out = []
    root = dialogues_folder(study)
    try:
        dids = sorted(os.listdir(root))
    except OSError:
        return []
    for did in dids:
        if not DIALOGUE_RE.match(did):
            continue
        folder = study.p.path("gatehouse", "dialogues", did)
        for n in sorted(os.listdir(folder)):
            if not (n.startswith("returned-") and n.endswith(".json")):
                continue
            try:
                d = _read_json(os.path.join(folder, n))
            except (OSError, ValueError):
                continue
            if d.get("form") != "themes":
                continue
            for i, e in enumerate(d.get("entries") or []):
                out.append(dict(e, key="%s/%s/%d" % (did, n[:-5], i), dialogue=did, prompt=d.get("prompt"),
                                pasted=int(d.get("pasted") or 0)))
    out.sort(key=lambda e: (e["pasted"], e["key"]), reverse=True)
    return out


# --------------------------------------------------------------------------
# the Themes page (step 4): what is archived, and what the site needs to know
# --------------------------------------------------------------------------
def archived(study):
    """The keys of the themes, memos and notes the researcher has archived. Kept in the
    project file (decision 13), as a coding is: so the mark survives the site being built
    again, and is written by the site's own program as a coding is (siteserve.Desk.change)."""
    keep = (study.d.get("themes") or {}).get("archived") or []
    return [str(k) for k in keep if isinstance(k, str)]


def set_archived(study, key, on):
    """Archive or restore one entry. Nothing is deleted: an archived entry is only left off
    the Themes page's list, and kept."""
    key = str(key or "")
    if key not in {e["key"] for e in themes(study)}:
        raise NotRead("That theme, memo or note is not in the project.")
    keep = [k for k in archived(study) if k != key]
    if on:
        keep.append(key)
    study.d["themes"] = dict(study.d.get("themes") or {}, archived=sorted(keep))
    study.save()
    return {"archived": bool(on), "key": key}


def prompt_text(study, did, stamp):
    """The prompt an answer was pasted for, as it was copied (with its return form), or ''."""
    if not DIALOGUE_RE.match(str(did or "")) or not STAMP_RE.match(str(stamp or "")):
        return ""
    folder = study.p.path("gatehouse", "dialogues", did)
    try:
        with open(os.path.join(folder, "prompt-%s.md" % stamp), encoding="utf-8") as f:
            return f.read()
    except OSError:
        pass
    try:                                                 # the .md is the prompt whole; its parts are in the .json
        return str(_read_json(os.path.join(folder, "prompt-%s.json" % stamp)).get("body") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def stamp_of_themes(study):
    """What tells one state of the pasted answers from the next, for a site's own program
    that keeps its pages until something changes: names and times of the files, no text."""
    out = []
    root = dialogues_folder(study)
    try:
        dids = sorted(os.listdir(root))
    except OSError:
        return ()
    for did in dids:
        folder = study.p.path("gatehouse", "dialogues", did)
        try:
            for n in sorted(os.listdir(folder)):
                if n.startswith("returned-") or n.startswith("prompt-"):
                    out.append((did, n, os.path.getmtime(os.path.join(folder, n))))
        except OSError:
            continue
    return tuple(out)
