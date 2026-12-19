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
FROM_AI = "AI second look: the transcript's wording (may be a mishearing)"
FROM_AI_RAW = "AI second look: raw wording entered by the researcher"
CODE_BRIEF = ("ai_export", "HOW-TO-CODE.md")
SUGGESTIONS = ("work", "review", "suggestions.json")
EXPORT_RECORD = ("ai_export", "export.json")
RECORD = ("records", "review.json")
MAX_ROWS = 500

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


def skipped(study, n):
    return n in (study.settings.get("skip") or [])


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
    d.setdefault("reviewed", {})
    d.setdefault("rejected", [])
    d.setdefault("accepted", 0)
    if not isinstance(d.get("markers"), dict):
        d["markers"] = {}                      # a Third parties replacement in use -> a fingerprint of whose it is
    return d


def _stamp(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return [st.st_mtime_ns, st.st_size]


def _read_suggestions(study):
    """(data, problem). data is None when there is no file, or it cannot be read."""
    path = study.p.path(*SUGGESTIONS)
    if not os.path.isfile(path):
        return None, ""
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None, "The file of suggestions (work/review/suggestions.json) could not be read: it is not valid JSON."
    if isinstance(d, list):
        d = {"reviewed": [], "suggestions": d}
    if not isinstance(d, dict) or not isinstance(d.get("suggestions", []), list):
        return None, "The file of suggestions (work/review/suggestions.json) is not in the form Qualcite asks for."
    d.setdefault("suggestions", [])
    if not isinstance(d.get("reviewed"), list):
        d["reviewed"] = []
    return d, ""


def take_in(study):
    """Note which transcripts the file says were read, with the fingerprint each has now.
    Done once for each writing of the file by someone other than Qualcite. A transcript
    anonymised after the file was written is not counted: that wording was not the one read."""
    path = study.p.path(*SUGGESTIONS)
    stamp = _stamp(path)
    rec = _record(study)
    if stamp is None or rec.get("file") == stamp:
        return rec
    d, _problem = _read_suggestions(study)
    rec["file"] = stamp
    if d is not None:
        named = {str(n).strip().lower() for n in d["reviewed"]}
        for s in study.sources:
            if s.get("missing"):
                continue
            vtt = sources.vtt_of(study, s)
            if not os.path.isfile(vtt):
                continue
            if {s["name"].lower(), s["file"].lower(), sources.stem(s).lower()} & named \
                    and os.path.getmtime(vtt) <= os.path.getmtime(path) + 2:
                rec["reviewed"][s["id"]] = {"vtt": sha(vtt), "when": model.now()}
    model.write_json(study.p.path(*RECORD), rec)
    return rec


def reviewed_ids(study, rec=None):
    """Sources whose present anonymised wording has had its second look."""
    rec = rec or _record(study)
    out = set()
    for s in study.sources:
        mark = rec["reviewed"].get(s["id"])
        vtt = sources.vtt_of(study, s)
        if mark and os.path.isfile(vtt) and mark.get("vtt") == sha(vtt):
            out.add(s["id"])
    return out


def _row_id(sheet, term):
    return hashlib.sha1(("%s|%s" % (sheet.strip().lower(), " ".join(term.split()))).encode("utf-8")).hexdigest()[:12]


def _clean_row(r):
    if not isinstance(r, dict):
        return None
    term = " ".join(str(r.get("term") or "").split())
    if not term or len(term) > 200:
        return None
    sheet = next((x for x in SHEETS if x.lower() == str(r.get("sheet") or "").strip().lower()), "")
    return {"term": term, "sheet": sheet, "substitution": " ".join(str(r.get("substitution") or "").split())[:200],
            "where": " ".join(str(r.get("where") or "").split())[:200],
            "why": " ".join(str(r.get("why") or "").split())[:400],
            "same_as": " ".join(str(r.get("same_as") or "").split()).casefold()[:60],
            "certain": bool(r.get("certain")), "id": _row_id(sheet, term)}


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
    transcripts, in the file of suggestions and among the replacements already accepted."""
    seen = list(_record(study)["markers"])
    for s in study.sources:
        vtt = sources.vtt_of(study, s)
        if not s.get("missing") and os.path.isfile(vtt):
            with open(vtt, encoding="utf-8-sig", errors="replace") as f:
                seen.append(f.read())
    d, _problem = _read_suggestions(study)
    for r in (d or {}).get("suggestions", []):
        if isinstance(r, dict):
            seen.append(str(r.get("substitution") or ""))
    return 1 + max([int(n) for text in seen for n in NUMBERED_RX.findall(text)] or [0])


def suggestions(study):
    """What step 2 of the workflow shows: the rows waiting for a decision. All of it is
    anonymised text from the project root."""
    rec = take_in(study)
    d, problem = _read_suggestions(study)
    out = {"file": "/".join(SUGGESTIONS), "exists": d is not None, "problem": problem, "rows": [],
           "rejected_before": 0, "accepted": rec.get("accepted", 0), "sheets": LIST_SHEETS}
    if d is None:
        return out
    texts = []
    for s in study.sources:
        vtt = sources.vtt_of(study, s)
        if not s.get("missing") and os.path.isfile(vtt):
            with open(vtt, encoding="utf-8-sig", errors="replace") as f:
                texts.append(" ".join(f.read().split()))
    seen = set()
    for r in d["suggestions"][:MAX_ROWS]:
        row = _clean_row(r)
        if row is None or row["id"] in seen:
            continue
        seen.add(row["id"])
        if row["id"] in rec["rejected"]:
            out["rejected_before"] += 1
            continue
        row["marker"] = bool(MARKER_RX.search(row["term"]))
        row["found_in"] = len([1 for t in texts if row["term"] in t])
        out["rows"].append(row)
    # rows the AI marked as one person are listed together, where the first of them stands
    first, groups = {}, Counter(r["same_as"] for r in out["rows"] if r["same_as"])
    for i, r in enumerate(out["rows"]):
        first.setdefault(r["same_as"] or r["id"], i)
        r["group"] = groups.get(r["same_as"], 1) if r["same_as"] else 1
    out["rows"].sort(key=lambda r: first[r["same_as"] or r["id"]])
    return out


def _times(n):
    return "once" if n == 1 else "%d times" % n


def table_key(text):
    """A phrase as the table compares phrases (anon_table.norm_key)."""
    s = " ".join(str(text or "").replace("\u2019", "'").split()).casefold()
    return s[4:] if s.startswith("the ") and len(s) > 4 else s


def annotate(study, sg, shown=None, pseudonyms=None, third=None, counts=None, terms=None):
    """Judge each waiting row before it can be accepted. `shown` is what the researcher has
    in a row's boxes ({id: {sheet, substitution}}); without it the file's own values count.
    `pseudonyms`, `third` and `counts` come from the table and the raw transcripts by way of
    model.Prepare (None where the locked store is not known here). Sets on each row:

        eff_sheet, eff_sub   the sheet and the replacement it would be accepted with
        needs_raw            "marker" or "pseudonym": the phrase is not raw wording
        block                why it cannot be accepted as it stands (the replacement must change)
        indefinite           a person with a general replacement: it goes in as [a name]
        ask                  the replacement is in use for another phrase: one person, or two?
        check                an ordinary or very short word, with how often the raw transcripts have it
        in_table             "other": the table already holds the phrase with another replacement, and
                             will keep its own; "same": it holds it with this one
        bulk                 True when Accept all takes it: every row but needs_raw, block and in_table "other"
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
        row.update(needs_raw="", pseudonym="", block="", ask="", check="", occurs=None, in_table="")
        if terms is not None and table_key(term) in terms and not row.get("only"):
            # (a row limited to certain cues stands beside any other row for the same wording)
            # the table already holds this phrase: with the same replacement ("same"), or with another ("other")
            row["in_table"] = "same" if terms[table_key(term)] == table_key(sub) else "other"
        if row.get("origin") == "local":
            pass                                       # read from the raw transcripts: it is raw wording
        elif row["marker"]:
            row["needs_raw"] = "marker"
        else:
            for w in pseudonyms or []:
                if re.search(r"(?<![\w@])%s(?![\w@])" % re.escape(w), term):
                    row["needs_raw"], row["pseudonym"] = "pseudonym", w
                    break
        if not row["needs_raw"] and re.search(r"[;()]", term):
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
        if not sheet.lower().startswith("retained") and not row["needs_raw"]:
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
        row["bulk"] = not (row["needs_raw"] or row["block"] or row["in_table"] == "other")
        # why a row stays on the list after Accept all, as one word, so the page can count the reasons
        row["stay"] = ("table" if row["in_table"] == "other" else row["needs_raw"] or ("" if not row["block"] else "shared" if "different person" in row["block"] else "split"))
    sg["stay"] = dict(Counter(r["stay"] for r in sg["rows"] if r["stay"]))
    return sg


def _some(terms, most=4):
    return ", ".join('"%s"' % t for t in terms[:most]) + (" and %d more" % (len(terms) - most) if len(terms) > most else "")


def edit(study, row_id, substitution, group=False):
    """Change the replacement of one waiting row in the file, or of every row the AI marked
    as the same person. Returns (the rows changed, as they were; how many others of the same
    person still have a different replacement). Qualcite's own writing of the file is not a
    new second look."""
    row = find_row(study, row_id)
    path = study.p.path(*SUGGESTIONS)
    d, _problem = _read_suggestions(study)
    changed, others = [], 0
    for r in d["suggestions"]:
        c = _clean_row(r)
        if c is None:
            continue
        same = bool(row["same_as"]) and c["same_as"] == row["same_as"] and c["id"] != row_id
        if c["id"] == row_id or (group and same):
            if c["substitution"] != substitution:
                r.setdefault("suggested", c["substitution"])       # what the AI wrote, kept beside the change
                r["substitution"] = substitution
                changed.append(c)
        elif same and c["substitution"] != substitution:
            others += 1
    if changed:
        model.write_json(path, d)
        rec = _record(study)
        rec["file"] = _stamp(path)
        model.write_json(study.p.path(*RECORD), rec)
    return changed, others


def _drop_row(study, row_id):
    """Take one row out of the file, so that a phrase which has been dealt with does not
    stay behind in it. Qualcite's own writing of the file is not a new second look."""
    path = study.p.path(*SUGGESTIONS)
    d, _problem = _read_suggestions(study)
    if d is None:
        return
    keep = []
    for r in d["suggestions"]:
        row = _clean_row(r)
        if row is None or row["id"] != row_id:
            keep.append(r)
    d["suggestions"] = keep
    model.write_json(path, d)
    rec = _record(study)
    rec["file"] = _stamp(path)
    model.write_json(study.p.path(*RECORD), rec)


def find_row(study, row_id):
    for row in suggestions(study)["rows"]:
        if row["id"] == row_id:
            return row
    raise ValueError("That suggestion is no longer in the file. Reload the page.")


def reject(study, row_id):
    find_row(study, row_id)
    rec = _record(study)
    if row_id not in rec["rejected"]:
        rec["rejected"].append(row_id)
    model.write_json(study.p.path(*RECORD), rec)
    _drop_row(study, row_id)


def accepted(study, row_id, sheet="", substitution="", key=""):
    """Call after the row has gone into the table. A Third parties replacement is noted as
    in use, with a fingerprint of whose it is: never the phrase."""
    rec = _record(study)
    rec["accepted"] = int(rec.get("accepted", 0)) + 1
    if is_third(sheet) and substitution and key and not is_generic(substitution):     # [a name] is nobody's
        rec["markers"].setdefault(substitution.casefold(), _mark(key))
    model.write_json(study.p.path(*RECORD), rec)
    _drop_row(study, row_id)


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
    rec = take_in(study)
    seen = reviewed_ids(study, rec)
    files = {f["name"]: f for f in sources.files_status(study)}
    coded = Counter(c["source"] for c in study.codings)
    lists = {k: [] for k in ("not_reviewed", "not_ready", "to_tidy", "tidy_part", "tidy_again", "not_built",
                             "changed", "not_coded", "no_group")}
    n = 0
    for s in study.sources:
        f = files.get(s["name"])
        if s.get("missing") or f is None or not os.path.isfile(sources.vtt_of(study, s)):
            continue
        n += 1
        name = s["name"]
        if s["id"] not in seen:
            lists["not_reviewed"].append(name)
        if f["outdated"]:
            lists["tidy_again"].append(name)
        elif not f["chunks"]:
            lists["not_ready"].append(name)
        elif not f["rows"]:
            lists["to_tidy"].append(name)
        elif not f["tidied"]:
            lists["tidy_part"].append(name)
        if not f["in_project"]:
            lists["not_built"].append(name)
        else:
            if f["stale"]:
                lists["changed"].append(name)
            if not coded[s["id"]]:
                lists["not_coded"].append(name)
        if study.p.groups and not s.get("group"):
            lists["no_group"].append(name)
    skip = [k for k in (4, 5) if skipped(study, k)]
    review = [] if 4 in skip else lists["not_reviewed"]
    tidy = [] if 5 in skip else lists["not_ready"] + lists["tidy_again"] + lists["to_tidy"] + lists["tidy_part"]
    for_ai = set(review) | set(tidy) | set(lists["not_coded"])
    sug = suggestions(study)
    return {
        "folder": study.root, "interviews": n, "skip": skip, "groups": bool(study.p.groups),
        "waiting": {k: {"n": len(v), "names": v} for k, v in lists.items()},
        "raw_without": raw_without,
        "for_ai": len(for_ai),
        "for_you": (raw_without or 0) + len(lists["no_group"]) + len(set(lists["not_built"]) | set(lists["changed"])),
        "review": {"n": len(review), "suggestions": len(sug["rows"]), "problem": sug["problem"]},
        "tidy": {"n": len(tidy)},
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
