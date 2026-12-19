#!/usr/bin/env python3
"""handover.py - what is waiting for an AI in a project, and what to do about it.

    report        what is waiting, worked out from the project root alone: counts and
                  anonymised names. The one thing that comes from the locked store is a
                  number, handed in by the caller (model.Prepare.n_not_anonymised).
    ready_code    make coding ready for an AI: write, in the project root, the plain
                  instructions an AI is told to follow. (The briefs for the outside second
                  look and for tidying by an outside AI, off the page since 2.9.16, were
                  removed in 4.2.1.)
    suggestions   a second look by Claude came back as a file in the project root
                  (work/review/suggestions.json). Where a project still holds one, its rows
                  are listed in step 3 beside the local model's and judged the same way; the
                  researcher accepts or rejects each row, and an accepted row goes into the
                  table through model.Prepare.add.

Two routes lead from here. Claude is given the project folder and one sentence;
the sentence names an instruction file this module wrote, so nothing depends on
what a skill believes about where things are. The other route is copy and paste
(paste.py). Qualcite itself never calls an AI and sends nothing anywhere.

Everything read and written here is in the project root. Standard library only.

Drawn from handover.py 1.2.0 of AnonTranscripts (app/pipeline/README.md says
what was taken and what was left). Groups are the project's own; nothing here
names a group.
"""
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

SHEETS = ["Organisations", "Places", "Third parties", "Roles and descriptions", "Dates", "Contacts",
          "Retained verbatim"]
LIST_SHEETS = SHEETS + ["Normal forms"]    # on step 2's list: also a wording that is kept, with its right form
MARKER_RX = re.compile(r"\[[^\]\n]{1,80}\]")
THIRD = "Third parties"
NUMBERED_RX = re.compile(r"\[third party (\d{1,5})\]", re.I)
# A replacement made only of these words could stand for anybody.
GENERIC_WORDS = set("""a an the name names first last full sur surname forename given family person persons
people pseudonym pseudonyms third party parties someone somebody anyone individual individuals anonymised
anonymized anonymous redacted removed unknown unnamed real other another placeholder tbc tbd x xx xxx xxxx
insert here goes s of this that some any""".split())
INDEFINITE = "[a name]"         # the indefinite marker: a person, not said which. It may stand for many people.
CODE_BRIEF = ("ai_export", "HOW-TO-CODE.md")
EXPORT_RECORD = ("ai_export", "export.json")
RECORD = ("records", "review.json")

# Since 4.2.1 the one job an outside AI is given is coding. The briefs for the outside second look
# and for tidying by an outside AI, off the page since 2.9.16, and the code that wrote them, are gone.
WRITES = {
    "code": "Claude writes one file, ai_export/codings.json: any codes it proposes, and each passage it coded. "
            "It changes nothing else.",
}
THEN = {
    "code": "Then, on the Workflow page, in the AI Coding card: Import codings.",
}

RULES = """## Rules that do not bend

1. Read only what is in this folder. It is a Qualcite project folder and holds anonymised material only.
   Never ask for another folder to be connected, and never ask the researcher to paste, describe or
   screenshot anything from anywhere else. The raw transcripts, the recordings and the Anonymisation
   Table are kept in another place and are never for an AI.
2. Write only the file or files named below. Do not run Qualcite, do not edit the project file
   (qualcite-project.json), and do not edit a transcript.
3. Where a skill or an earlier instruction says something different about where files are or what
   to run, this file is right: it was written by the copy of Qualcite the researcher is using.
4. Anonymised is not the same as unidentifiable. Whether anonymised text may go to an AI is a matter
   for the study's ethics approval. If the researcher has not said it is covered, ask once.
"""


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def say(study, job):
    """The sentence to give Claude. It names the project folder and the instruction file."""
    what = {"code": ("Code the AI export", CODE_BRIEF)}[job]
    return ('%s in the Qualcite project folder "%s". Follow the file %s in that folder: where a skill says '
            'otherwise, that file is right.' % (what[0], study.root, "/".join(what[1])))


# --------------------------------------------------------------------------
# the record of the second look (numbers and fingerprints only)
# --------------------------------------------------------------------------
def _record(study):
    try:
        d = model.read_json(study.p.path(*RECORD))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("accepted", 0)
    if not isinstance(d.get("markers"), dict):
        d["markers"] = {}                      # a Third parties replacement in use -> a fingerprint of whose it is
    return d


def is_third(sheet):
    return str(sheet or "").strip().lower().startswith("third")


def is_generic(substitution):
    """True for a replacement that could stand for anybody: "[name]", "[person]", "a pseudonym"."""
    text = str(substitution or "").strip()
    if re.search(r"\w+\s+(\d+|[A-Z]{1,2}\d*)\s*\]?$", text):
        return False                           # numbered or lettered: [third party 7], [person B]
    words = re.findall(r"[a-z0-9]+", text.lower())
    return not words or all(w in GENERIC_WORDS for w in words)


def person_key(row):
    """Whose row this is: the AI's "same_as" key, or failing that the row alone."""
    return "s:" + row["same_as"] if row.get("same_as") else "r:" + row["id"]


def _mark(key):
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def next_marker(study):
    """The first free number for [third party N]: one more than the highest in the anonymised
    transcripts and among the replacements already accepted."""
    seen = list(_record(study)["markers"])
    for s in study.sources:
        vtt = sources.vtt_of(study, s)
        if not s.get("missing") and os.path.isfile(vtt):
            with open(vtt, encoding="utf-8-sig", errors="replace") as f:
                seen.append(f.read())
    return 1 + max([int(n) for text in seen for n in NUMBERED_RX.findall(text)] or [0])


def waiting(study):
    """The list step 3 of the workflow shows, before its rows are put in: the rows are the local
    model's and come from the locked store (draft.rows), by way of qualcite.suggestions_view.
    Until 4.2.3 the rows of a second look by Claude, read from work/review/suggestions.json in the
    project folder, stood on the same list; no page had asked Claude for one since 2.9.16."""
    return {"rows": [], "accepted": _record(study).get("accepted", 0), "sheets": LIST_SHEETS}


def _times(n):
    return "once" if n == 1 else "%d times" % n


def table_key(text):
    """A phrase as the table compares phrases (anon_table.norm_key)."""
    s = " ".join(str(text or "").replace("\u2019", "'").split()).casefold()
    return s[4:] if s.startswith("the ") and len(s) > 4 else s


def annotate(study, sg, shown=None, third=None, counts=None, terms=None):
    """Judge each waiting row before it can be accepted. `shown` is what the researcher has
    in a row's boxes ({id: {sheet, substitution}}); without it the row's own values count.
    `third` and `counts` come from the table and the raw transcripts by way of
    model.Prepare (None where the locked store is not known here). Sets on each row:

        eff_sheet, eff_sub   the sheet and the replacement it would be accepted with
        block                why it cannot be accepted as it stands (the replacement must change)
        indefinite           a person with a general replacement: it goes in as [a name]
        ask                  the replacement is in use for another phrase: one person, or two?
        check                an ordinary or very short word, with how often the raw transcripts have it
        in_table             "other": the table already holds the phrase with another replacement, and
                             will keep its own; "same": it holds it with this one
        bulk                 True when Accept all takes it: every row but block and in_table "other"
    """
    shown = shown or {}
    rec = _record(study)
    for row in sg["rows"]:
        e = shown.get(row["id"]) or {}
        sheet = next((x for x in LIST_SHEETS if x.lower() == str(e.get("sheet") or row["sheet"]).strip().lower()), "")
        sub = " ".join(str(e["substitution"] if e.get("substitution") is not None else row["substitution"]).split())
        if sheet.lower().startswith("retained"):
            sub = row["term"]
        row["indefinite"] = is_third(sheet) and is_generic(sub)
        if row["indefinite"]:
            # a general replacement for a person ([name], [person], "a pseudonym") goes in as the indefinite
            # marker. It does not say who, so it does not say that two people are one (Adam, 0.17.0)
            sub = INDEFINITE
            if e.get("substitution") is None:
                row["substitution"] = INDEFINITE         # what the row's box shows
        row["eff_sheet"], row["eff_sub"] = sheet, sub
    for row in sg["rows"]:
        term, sheet, sub = row["term"], row["eff_sheet"], row["eff_sub"]
        row.update(block="", ask="", check="", occurs=None, in_table="")
        if terms is not None and table_key(term) in terms and not row.get("only"):
            # (a row limited to certain cues stands beside any other row for the same wording)
            # the table already holds this phrase: with the same replacement ("same"), or with another ("other")
            row["in_table"] = "same" if terms[table_key(term)] == table_key(sub) else "other"
        if re.search(r"[;()]", term):                  # (every row is raw wording: the local model read the raw transcripts)
            row["block"] = ("This phrase contains a semicolon or a bracket, which your table reads as more than one "
                            "term, so it cannot be kept word for word. Add the wording yourself with the boxes below, "
                            "then reject this row.")
        if is_third(sheet) and not row["block"] and not row["indefinite"]:
            mine = person_key(row)
            if True:
                others = [o for o in sg["rows"] if o["id"] != row["id"] and is_third(o["eff_sheet"])
                          and o["eff_sub"].casefold() == sub.casefold() and person_key(o) != mine]
                named = [o for o in others if o["same_as"]]
                if row["same_as"] and named:
                    row["block"] = ('"%s" is also the replacement for %s, which the AI marked as a different person. '
                                    "Change one of them: two people must not share a replacement."
                                    % (sub, _some([o["term"] for o in named])))
                elif others:
                    row["ask"] = ('"%s" is also the replacement for %s, and nothing says they are the same person.'
                                  % (sub, _some([o["term"] for o in others])))
                elif rec["markers"].get(sub.casefold(), _mark(mine)) != _mark(mine):
                    row["ask"] = ('"%s" has already been accepted as the replacement for another phrase, and nothing '
                                  "says this is the same person." % sub)
                elif third is not None and sub.casefold() in third and sub.casefold() not in rec["markers"]:
                    row["ask"] = ('"%s" is already a replacement on the Third parties sheet of your table, for another '
                                  "phrase." % sub)
        if not sheet.lower().startswith("retained"):
            c = (counts or {}).get(term)
            row["occurs"] = c
            why = []
            if len(re.findall(r"[^\W_]", term)) <= 4:
                why.append("very short")
            if term == term.lower() and re.fullmatch(r"[a-z][a-z' \u2019-]*", term):
                why.append("ordinary words, with no capital letter, so your table replaces it however it is written")
            elif c and c["lower"]:
                why.append("also in the raw transcripts %s in lower case, as an ordinary word" % _times(c["lower"]))
            if why:
                row["check"] = "%s. %s" % ("; ".join(why).capitalize(), (
                    "Your table would replace it %s, in %d of the %d raw transcripts."
                    % (_times(c["n"]), c["files"], c["of"])) if c else
                    "How often the raw transcripts have it cannot be counted on this computer.")
        # Accept all comes after the researcher has read the list: it takes every row that can go
        # into the table as it stands, with no further question (Adam, 0.16.1)
        row["bulk"] = not (row["block"] or row["in_table"] == "other")
        # why a row stays on the list after Accept all, as one word, so the page can count the reasons
        row["stay"] = ("table" if row["in_table"] == "other" else ("" if not row["block"] else "shared" if "different person" in row["block"] else "split"))
    sg["stay"] = dict(Counter(r["stay"] for r in sg["rows"] if r["stay"]))
    return sg


def _some(terms, most=4):
    return ", ".join('"%s"' % t for t in terms[:most]) + (" and %d more" % (len(terms) - most) if len(terms) > most else "")


# --------------------------------------------------------------------------
# the report
# --------------------------------------------------------------------------
def export_state(study):
    """'none', 'current' or 'behind': the AI export against the project as it is now."""
    try:
        rec = model.read_json(study.p.path(*EXPORT_RECORD))
    except (OSError, ValueError):
        return "none"
    return "current" if isinstance(rec, dict) and rec.get("fingerprint") == export_fingerprint(study) else "behind"


def export_fingerprint(study):
    h = hashlib.sha1()
    for s in sorted(study.readable(), key=lambda s: s["id"]):
        h.update(("%s|%s|%s\n" % (s["id"], s["name"], hashlib.sha1(study.text(s).encode("utf-8")).hexdigest()))
                 .encode("utf-8"))
    for c in sorted(study.codes, key=lambda c: study.code_path(c["id"])):
        h.update(("%s|%s\n" % (study.code_path(c["id"]), c.get("description") or "")).encode("utf-8"))
    return h.hexdigest()


def report(study, raw_without=None):
    """What is waiting, from the project root alone. `raw_without` is the one number
    that comes from the locked store (None where the store is not known here)."""
    files = {f["name"]: f for f in sources.files_status(study)}
    coded = Counter(c["source"] for c in study.codings)
    lists = {k: [] for k in ("not_built", "changed", "not_coded", "no_group")}
    n = 0
    for s in study.sources:
        f = files.get(s["name"])
        if s.get("missing") or f is None or not os.path.isfile(sources.vtt_of(study, s)):
            continue
        n += 1
        name = s["name"]
        if not f["in_project"]:
            lists["not_built"].append(name)
        else:
            if f["stale"]:
                lists["changed"].append(name)
            if not coded[s["id"]]:
                lists["not_coded"].append(name)
        if study.p.groups and not s.get("group"):
            lists["no_group"].append(name)
    for_ai = set(lists["not_coded"])
    return {
        "folder": study.root, "interviews": n, "groups": bool(study.p.groups),
        "waiting": {k: {"n": len(v), "names": v} for k, v in lists.items()},
        "raw_without": raw_without,
        "for_ai": len(for_ai),
        "for_you": (raw_without or 0) + len(lists["no_group"]) + len(set(lists["not_built"]) | set(lists["changed"])),
        "code": {"n": len(lists["not_coded"]), "export": export_state(study),
                 "ready": export_state(study) == "current" and os.path.isfile(study.p.path(*CODE_BRIEF)),
                 "returned": os.path.isfile(study.p.path("ai_export", "codings.json"))},
        "say": {"code": say(study, "code")},
        "writes": WRITES, "then": THEN,
    }


def counts(r):
    """The report as counts only: what the command line prints."""
    out = {k.replace("_", " "): v["n"] for k, v in r["waiting"].items()}
    out["interviews anonymised"] = r["interviews"]
    out["waiting for an AI"] = r["for_ai"]
    if r["raw_without"] is not None:
        out["raw transcripts with no anonymised transcript"] = r["raw_without"]
    return out


# --------------------------------------------------------------------------
# making a job ready: the instructions an AI is told to follow
# --------------------------------------------------------------------------
def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _listing(names, none="(none)"):
    return "\n".join("- %s" % n for n in names) if names else none


def n_unreviewed(study):
    """How many rows made by the local model wait for the researcher's review: a number
    the Workflow steps write into the project's records (model.Prepare.note_unreviewed)."""
    try:
        return int(model.read_json(study.p.path("records", model.UNREVIEWED_NAME))["counts"][model.UNREVIEWED_COUNT])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def export_gate(study):
    """Nothing goes out to be coded while the anonymised text depends on a row the local
    model made and the researcher has not reviewed (Adam, 2026-12-07). The site does not wait."""
    n = n_unreviewed(study)
    if n:
        raise ValueError("Not written. %d row%s the local model added to the table still need%s checking. "
                         "In step 3, mark each as Reviewed or Remove it. If you remove any, start the run again."
                         % (n, "" if n == 1 else "s", "s" if n == 1 else ""))


def ready_code(study, version=""):
    """Write the AI export, the instructions beside it, and the record that says whether
    the export still matches the project."""
    export_gate(study)
    r = exchange.ai_export(study, version)
    coded = Counter(c["source"] for c in study.codings)
    todo = [s["name"] for s in study.readable() if not coded[s["id"]]]
    done = [s["name"] for s in study.readable() if coded[s["id"]]]
    text = """# Coding the AI export (instructions for an AI)

Written by Qualcite %s for the project "%s". Your job is a first pass at thematic coding of interview
transcripts. Everything in this folder is anonymised text.

%s
## What to read

- ai_export/codebook.md: the codes the project has, with their descriptions and how often each is used.
- ai_export/turns/<name>.txt for each interview listed under "Interviews to code", in full. Each turn
  is numbered and marked P (a participant) or R (a researcher). Do not sample, skim or search for
  keywords: a code that was not looked for cannot be found that way.

## Interviews to code

These have no coding yet:

%s

These are coded already. Leave them unless the researcher asks for them:

%s

## How to code

- Start from the existing codebook. Where a passage fits a code as its description defines it, use
  that code. Do not rename, merge or redefine the researcher's codes.
- Add a code where the data does not fit: a short noun-phrase name and a one-sentence description of
  what belongs in it, under a fitting parent. Two levels; a number of codes a person can hold in mind.
- With no codebook, note candidate codes while reading, then settle a two-level codebook before
  placing any coding.
- The unit is a passage inside one participant turn: the sentences that carry the meaning, usually
  one to four. Not whole long turns, and not single words. A passage may take several codes.
- Code participants' words only. Researchers' turns are context, and a coding placed in one is refused.
  Where a participant merely agrees with the interviewer's wording, do not code it; where they take up
  the interviewer's term and say more, code what they add and say so in the note.
- Code disagreement, and flag it in the note as a contrasting case.
- Stay at the level of what is said: no inference about what kind of person a participant is.
- Leave consent and housekeeping exchanges uncoded.

## What to write

Write one file, ai_export/codings.json, and nothing else (codings.template.json shows the form):

```json
{
 "codebook": [
  {"code": "Parent > Child", "description": "what belongs here"}
 ],
 "codings": [
  {"source": "<interview name>", "t": "00:08:28", "from": "first words of the passage",
   "to": "its last words", "codes": ["Parent > Child"], "note": "optional reason, or a flag"}
 ]
}
```

- "code" is the full path, levels joined by " > ". Every code used must be in the project's codebook
  already or be listed in "codebook" here: any other is refused, so that a misspelt code is not
  quietly made into a new one.
- A passage is found by its turn ("t", the turn's time, or "n", its number) and its words: "from" and
  "to" are its first and last few words, copied exactly from that turn; or "quote" is the whole
  passage when it is short; or "whole": true takes the whole turn. Choose words that occur once in
  the turn.
- Qualcite places every coding on its passage when the file is imported, and refuses any whose words
  it cannot find in the turn named.

## When you have finished

Tell the researcher: the codebook as a table (code, description, codings, interviews); what is common
and what rests on one or two interviews; contrasting cases; codes that follow an interviewer's prompt;
what you were unsure of. Do not call codes themes. Then say that the next step is theirs: on
Qualcite's Workflow page, in the AI Coding card, "Import codings". The codings are recorded under the name the researcher
has set for an AI's codings in Qualcite.
""" % (version, study.p.name, RULES, _listing(todo, "(none: every interview has some coding)"), _listing(done))
    _write(study.p.path(*CODE_BRIEF), text)
    model.write_json(study.p.path(*EXPORT_RECORD), {"written": model.now(), "fingerprint": export_fingerprint(study),
                                                    "sources": r["sources"], "codes": r["codes"]})
    return r


def ready(study, job, version=""):
    if job == "code":
        return ready_code(study, version)
    raise KeyError(job)
