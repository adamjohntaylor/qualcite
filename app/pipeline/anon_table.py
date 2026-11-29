#!/usr/bin/env python3
"""anon_table.py - STEP 1 of the transcript pipeline: build and maintain
Anonymisation_Table.xlsx from the raw Zoom .vtt transcripts. No AI.

    anon_table.py scan  <vtt_folder> [--table T] [--review R] [--ner] [--groups A,B]
    anon_table.py build [--table T] [--review R] [--groups A,B]
    anon_table.py check [--table T]
    anon_table.py add   --sheet S --term X --substitution Y [--form F] [--table T]

scan   reads every .vtt in the folder and writes a review workbook
       (Anonymisation_Review.xlsx) listing every speaker and every candidate
       identifier not already in the table: capitalised names, contact
       details, dates, user-name-like tokens, near-misspellings of names
       already in the table, and (with --ner, if spaCy is installed) named
       entities. Decisions already made in an earlier review workbook are
       kept, so re-running only adds what is new.
build  copies the decisions made in the review workbook into the table,
       creating it if needed. Existing table rows are never changed.
check  reports conflicts in the table (one term, two substitutions) and
       pseudonym collisions.
add    adds one row to the table (used after the step-2 review).

The table and the review workbook hold real names. Nothing this script
prints contains transcript text or a name from the transcripts: only counts
and file paths (and, for `add`, the term it was given). Details go to files
under _anonymisation/. That is what lets Claude run it without reading
identifiable data.

The table layout is the one process_corpus.py (version 2) used, so existing
tables carry over:
  Researchers        Name in transcripts | Form | Canonical name | Anonymised code
  Participants       Participant code | Canonical real name |
                     Real-name variants in transcripts (';'-separated) |
                     Pseudonym (first name) | Interview date [| Group]
  any other sheet    Name in transcripts | Form | Substitution (or Descriptor)
  Retained verbatim  Name | Rationale   (a sheet with no substitution column
                     protects its terms: they are never changed)
  Summary            ignored
The header row is found automatically; title rows above it are ignored.

Interview date is filled in by build from the date in the transcript's file
name (Zoom: GMT20261117-..., a date in GMT), when every file listed for the
speaker carries the same date. A date already in the table is never changed.

Group is optional. Participant groups belong to the project: none is built
in, and a project may have none (docs/DESIGN.md section 8). When --groups
gives the project's group codes, scan adds a Group column to the Speakers
sheet with a drop-down of those codes, and build keeps a Group column in the
Participants sheet. Each participant has at most one group. A blank cell
stays blank: nothing is assumed, and build reports how many participants
have no group. A group already in the table is never changed. Without
--groups there is no Group column and no question. A table from elsewhere
that has a Cohort column is read as if that column were Group, and a code
in it counts only if it is one of the project's groups. A group is not an
identifier.

This is Qualcite's copy (app/pipeline), the only one Qualcite uses. It began
as version 2.0.0 of the anonymise-transcripts skill.

Needs openpyxl (pip install openpyxl). spaCy is optional (--ner).
"""
import argparse
import datetime as _dt
import difflib
import glob
import os
import re
import shutil
import sys
import unicodedata
from collections import Counter, defaultdict

VERSION = "2.5.0"
TABLE_NAME = "Anonymisation_Table.xlsx"
REVIEW_NAME = "Anonymisation_Review.xlsx"

# --------------------------------------------------------------------------
# Reading Zoom .vtt files
# --------------------------------------------------------------------------
TIME_RE = re.compile(r"^\s*((?:\d+:)?\d{1,2}:\d{2}[.,]\d{1,3})\s*-->\s*((?:\d+:)?\d{1,2}:\d{2}[.,]\d{1,3})(.*)$")
SPEAKER_RE = re.compile(r"^([^:\n]{1,80}?):\s+(.*)$", re.S)


def norm_time(t):
    """'1:02.5' / '00:01:02,500' -> '00:01:02.500'."""
    t = t.replace(",", ".")
    hms, frac = t.split(".")
    parts = [int(p) for p in hms.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    return "%02d:%02d:%02d.%s" % (parts[0], parts[1], parts[2], (frac + "000")[:3])


def time_ms(t):
    h, m, s = t.split(":")
    sec, ms = s.split(".")
    return ((int(h) * 60 + int(m)) * 60 + int(sec)) * 1000 + int(ms)


def ms_time(ms):
    s, ms = divmod(int(ms), 1000)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return "%02d:%02d:%02d.%03d" % (h, m, s, ms)


def looks_like_name(s):
    words = s.split()
    if not 1 <= len(words) <= 5 or re.search(r"[?!,;\"]", s):
        return False
    return all(w[:1].isupper() or re.match(r"^[\w]+[._][\w.]+$", w) or w.lower() in ("van", "de", "von", "da", "-")
               for w in words)


def read_vtt(path):
    """Return a list of cues: {n, id, start, end, timing, speaker, text}.

    Zoom writes the speaker as a 'Name: ' prefix on the cue text. A prefix is
    taken as a speaker if it starts at least two cues in the file, or if it
    looks like a name (up to five words, each capitalised or a user name such
    as 'zara.quill'); a cue without one continues the previous speaker.
    """
    with open(path, encoding="utf-8-sig") as f:
        raw = f.read().replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n\s*\n", raw)
    cues = []
    for b in blocks:
        lines = [l for l in b.split("\n") if l.strip() != ""]
        if not lines:
            continue
        ti = next((i for i, l in enumerate(lines) if TIME_RE.match(l)), None)
        if ti is None:
            continue  # WEBVTT header, NOTE, STYLE
        m = TIME_RE.match(lines[ti])
        cid = lines[ti - 1].strip() if ti > 0 else ""
        text = " ".join(l.strip() for l in lines[ti + 1:])
        cues.append({"id": cid, "start": norm_time(m.group(1)), "end": norm_time(m.group(2)),
                     "settings": m.group(3), "text": text})
    prefixes = Counter()
    for c in cues:
        sm = SPEAKER_RE.match(c["text"])
        if sm:
            prefixes[sm.group(1).strip()] += 1
    prev = ""
    for i, c in enumerate(cues):
        c["n"] = i + 1
        sm = SPEAKER_RE.match(c["text"])
        if sm and (prefixes[sm.group(1).strip()] >= 2 or looks_like_name(sm.group(1).strip())):
            c["speaker"] = sm.group(1).strip()
            c["text"] = sm.group(2).strip()
        else:
            c["speaker"] = prev
        prev = c["speaker"]
    return cues


def write_vtt(path, cues):
    out = ["WEBVTT", ""]
    for c in cues:
        if c.get("id"):
            out.append(c["id"])
        out.append("%s --> %s%s" % (c["start"], c["end"], c.get("settings", "")))
        out.append(("%s: %s" % (c["speaker"], c["text"])) if c["speaker"] else c["text"])
        out.append("")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))


def list_vtt(folder, pattern="*.vtt"):
    return sorted(p for p in glob.glob(os.path.join(folder, pattern))
                  if not os.path.basename(p).startswith("~$")
                  and not os.path.basename(p).lower().endswith("_anon.vtt"))


GENERIC_SPEAKER = re.compile(r"^(speaker|participant|guest|unknown)\s*\d*$", re.I)


def participant_code_from_filename(path):
    """'AR20260331_Recording.vtt' -> 'AR'. Zoom's own 'GMT2026...' gives ''."""
    m = re.match(r"^([A-Z]{2,4})[-_ ]?\d", os.path.basename(path))
    if m and m.group(1) != "GMT":
        return m.group(1)
    return ""


# --------------------------------------------------------------------------
# Reading the table
# --------------------------------------------------------------------------
PRECEDENCE = {"retained": 0, "researcher": 1, "participant": 2, "other": 3}


def parse_groups(value):
    """'COORD, VOL' -> ['COORD', 'VOL']. The codes come from the project; none is built in."""
    out = []
    for g in re.split(r"[,;]", str(value or "")):
        g = " ".join(g.split())
        if g and g.lower() not in [x.lower() for x in out]:
            out.append(g)
    return out


def norm_group(value, groups):
    """The project's own spelling of a group code, or '' if the value is not one of them."""
    v = " ".join(str(value or "").split()).lower()
    for g in groups:
        if g.lower() == v:
            return g
    return ""


def need_openpyxl():
    try:
        import openpyxl  # noqa: F401
        return openpyxl
    except ImportError:
        sys.exit("openpyxl is not installed: pip install openpyxl")


def _cell(v):
    if v is None:
        return ""
    if isinstance(v, (_dt.date, _dt.datetime)):
        return v.strftime("%Y-%m-%d")
    return " ".join(str(v).split())


def find_header(ws, maxrow=15):
    for r in range(1, min(ws.max_row, maxrow) + 1):
        vals = [_cell(ws.cell(r, c).value).lower() for c in range(1, ws.max_column + 1)]
        if any(v in ("name in transcripts", "participant code", "name", "term") for v in vals):
            return r, vals
    return None, []


def col_index(header, *starts):
    for s in starts:
        for i, h in enumerate(header):
            if h == s or h.startswith(s):
                return i
    return None


def expand_term(cell):
    """One table cell -> the term forms it stands for.

    ';' separates several terms. A parenthetical starting in lower case is an
    annotation and is dropped ("Hemet (transcription variant of Hamilton)").
    One starting in upper case is part of the name and yields every word
    prefix ("Hester (Hornbrook Academy)" -> Hester Hornbrook Academy,
    Hester Hornbrook, Hester).
    """
    forms = []
    for part in str(cell).split(";"):
        part = " ".join(part.split())
        if not part:
            continue
        m = re.search(r"\(([^)]*)\)", part)
        if m and m.group(1)[:1].islower():
            part = " ".join(re.sub(r"\s*\([^)]*\)", "", part).split())
            if part:
                forms.append(part)
        elif m:
            joined = " ".join(re.sub(r"[()]", " ", part).split())
            words = joined.split()
            forms.extend(" ".join(words[:k]) for k in range(len(words), 0, -1))
        else:
            forms.append(part)
    seen, out = set(), []
    for f in forms:
        if f.lower() not in seen:
            seen.add(f.lower())
            out.append(f)
    return out


def norm_key(s):
    s = " ".join(s.replace("\u2019", "'").split()).casefold()
    if s.startswith("the ") and len(s) > 4:
        s = s[4:]
    return s


AFTER_A_NAME = ("phd", "dphil", "edd", "md", "jr", "snr", "sr", "ii", "iii", "am", "ao", "ac", "oam", "obe",
                "mbe", "cbe", "kc", "qc", "sc", "sj", "op", "rsm", "fms", "cfc", "esq")


def natural_order(name):
    """'Castellanos, Miriam' -> 'Miriam Castellanos'. Anything else is returned as it is.

    Only a name with exactly one comma is turned round, and not when what
    follows the comma is a post-nominal ('Miriam Castellanos, PhD').
    """
    name = " ".join(str(name).split())
    if name.count(",") != 1:
        return name
    head, tail = (x.strip() for x in name.split(","))
    if not head or not tail or tail.split()[0].rstrip(".").lower() in AFTER_A_NAME:
        return name
    return "%s %s" % (tail, head)


def first_name(name):
    name = natural_order(name)
    words = [w.strip(",;") for w in re.sub(r"[()]", " ", name).split()
             if w.rstrip(".").lower() not in ("dr", "prof", "professor", "mr", "mrs", "ms", "miss", "rev", "fr", "sr", "br", "a/prof")]
    words = [w for w in words if w]
    return words[0] if words else ""


def canonical_forms(cell):
    """The term forms of a Canonical name cell: as expand_term, and a name
    written surname first also stands for the name in its spoken order."""
    forms = expand_term(cell)
    seen = {f.lower() for f in forms}
    for f in list(forms):
        n = natural_order(f)
        if n.lower() not in seen:
            seen.add(n.lower())
            forms.append(n)
    return forms


class Table:
    """The anonymisation table, read into entries.

    entry: {term, repl, kind, sheet, derived, any_case, person}
    person: for researchers/participants, a key identifying the person
    (the researcher's code, or the participant code), used to resolve
    shared first names by speaker.
    """

    def __init__(self, path, groups=()):
        self.path = path
        self.groups = list(groups)
        self.entries = []
        self.participants = {}   # code -> {canonical, pseudonym, forms}
        self.researchers = {}    # code -> set(forms)
        self.sheets = []
        if path and os.path.exists(path):
            self._read()

    def _add(self, term, repl, kind, sheet, derived=False, person=None):
        term = " ".join(term.split())
        if not term or len(term) < 2:
            return
        self.entries.append({"term": term, "repl": repl, "kind": kind, "sheet": sheet,
                             "derived": derived, "person": person,
                             "any_case": derived or not term[:1].isupper()})

    def _read(self):
        openpyxl = need_openpyxl()
        wb = openpyxl.load_workbook(self.path, data_only=True, read_only=True)
        for ws in wb.worksheets:
            title = ws.title.strip()
            tl = title.lower()
            self.sheets.append(title)
            if tl == "summary":
                continue
            ws = wb[title]
            hr, header = find_header(ws)
            if hr is None:
                continue
            rows = [[_cell(c) for c in row] for row in ws.iter_rows(min_row=hr + 1, values_only=True)]
            if tl.startswith("researcher"):
                ci_name = col_index(header, "name in transcripts", "name")
                ci_can = col_index(header, "canonical")
                ci_code = col_index(header, "anonymised code", "code", "substitution")
                for r in rows:
                    get = lambda i: r[i] if i is not None and i < len(r) else ""
                    code = get(ci_code)
                    if not code:
                        continue
                    forms = self.researchers.setdefault(code, set())
                    for col in (ci_name, ci_can):
                        for t in (canonical_forms if col == ci_can else expand_term)(get(col)):
                            self._add(t, code, "researcher", title, person=code)
                            forms.add(t)
                    fn = first_name(get(ci_can) or get(ci_name))
                    if fn:
                        self._add(fn, code, "researcher", title, derived=True, person=code)
                        forms.add(fn)
            elif tl.startswith("participant"):
                ci_code = col_index(header, "participant code", "code")
                ci_can = col_index(header, "canonical")
                ci_var = col_index(header, "real-name variants", "variants", "name in transcripts")
                ci_ps = col_index(header, "pseudonym", "substitution")
                ci_gr = col_index(header, "group", "cohort")
                for r in rows:
                    get = lambda i: r[i] if i is not None and i < len(r) else ""
                    code, ps = get(ci_code), get(ci_ps)
                    if not ps:
                        continue
                    key = code or get(ci_can)
                    rec = self.participants.setdefault(key, {"canonical": get(ci_can), "pseudonym": ps, "forms": set(),
                                                             "group": norm_group(get(ci_gr), self.groups)})
                    for col in (ci_can, ci_var):
                        for t in (canonical_forms if col == ci_can else expand_term)(get(col)):
                            self._add(t, ps, "participant", title, person=key)
                            rec["forms"].add(t)
                    fn = first_name(get(ci_can))
                    if fn:
                        self._add(fn, ps, "participant", title, derived=True, person=key)
                        rec["forms"].add(fn)
            else:
                ci_name = col_index(header, "name in transcripts", "name", "term")
                ci_sub = col_index(header, "substitution", "descriptor", "replacement", "pseudonym", "anonymised")
                for r in rows:
                    get = lambda i: r[i] if i is not None and i < len(r) else ""
                    name = get(ci_name)
                    if not name:
                        continue
                    if ci_sub is None:
                        for t in expand_term(name):
                            self._add(t, t, "retained", title)
                    else:
                        sub = get(ci_sub)
                        if not sub:
                            continue
                        for t in expand_term(name):
                            self._add(t, sub, "other", title)
        wb.close()

    def all_terms(self):
        return {norm_key(e["term"]) for e in self.entries}

    def conflicts(self):
        """Same term, different substitution. Returns (kept, conflicts, shared).

        kept: norm_key -> winning entry (by precedence, then table order).
        shared: norm_key -> {person: entry} for derived first names shared by
        a researcher and a participant; these are resolved per file by speaker
        and are not conflicts.

        A name that belongs to participants only (two participants with the
        same first name) is not a conflict either: in each one's own
        transcript it becomes that participant's pseudonym. It is left out
        of conflicts and kept in self.by_transcript, norm_key -> {person:
        entry}. In any other transcript the first listed is used, which
        anonymise_vtt.py counts as ambiguous.
        """
        self.by_transcript = {}
        by = defaultdict(list)
        for e in self.entries:
            by[norm_key(e["term"])].append(e)
        kept, conflicts, shared = {}, [], {}
        for k, es in by.items():
            es_sorted = sorted(es, key=lambda e: (PRECEDENCE[e["kind"]], e["derived"]))
            win = es_sorted[0]
            kinds = {e["kind"] for e in es}
            people = {e["person"] for e in es if e["kind"] in ("researcher", "participant")}
            if {"researcher", "participant"} <= kinds and len(people) > 1 and \
                    all(e["derived"] or e["kind"] not in ("researcher", "participant") or
                        norm_key(first_name(e["term"])) == k for e in es if e["kind"] in ("researcher", "participant")):
                shared[k] = {e["person"]: e for e in es if e["kind"] in ("researcher", "participant")}
            repls = {e["repl"] for e in es}
            if len(repls) > 1 and k not in shared:
                said = defaultdict(set)
                for e in es:
                    said[e["person"]].add(e["repl"])
                if kinds == {"participant"} and len(said) > 1 and all(len(v) == 1 for v in said.values()):
                    first = {}
                    for e in es_sorted:
                        first.setdefault(e["person"], e)
                    self.by_transcript[k] = first
                else:
                    conflicts.append((k, es_sorted))
            kept[k] = win
        return kept, conflicts, shared


# --------------------------------------------------------------------------
# Matching
# --------------------------------------------------------------------------
def term_pattern(term, any_case):
    words = term.replace("\u2019", "'").split()
    the_opt = len(words) > 1 and words[0].lower() == "the"
    if the_opt:
        words = words[1:]

    def esc_word(w):
        return re.escape(w).replace("'", "['\u2019]")
    body = r"\s+".join(esc_word(w) for w in words)
    if not any_case and words[0][:1].isupper():
        f = words[0][0]
        body = "(?-i:%s)%s" % (re.escape(f), body[len(re.escape(f)):])
    if the_opt:
        body = r"(?:the\s+)?" + body
    return body


def compile_terms(terms_any_case):
    """terms_any_case: iterable of (term, any_case). Longest first, one regex."""
    items = sorted(set(terms_any_case), key=lambda t: (-len(t[0]), t[0]))
    if not items:
        return None
    alt = "|".join(term_pattern(t, a) for t, a in items)
    # whole words; a possessive ("Matt's") still matches "Matt"
    return re.compile(r"(?<![\w@])(?:%s)(?![\w@])" % alt, re.I)


# --------------------------------------------------------------------------
# scan: find candidate identifiers in the raw transcripts
# --------------------------------------------------------------------------
STOP = set("""
i i'm i've i'll i'd im ive ok okay yeah yes no hi hello um uh ah oh mm mhm hmm right so and but
the a an this that these those it it's its we we're you you're they they're he she his her him
there here what when where why how who which well just like really very also now then thank thanks
monday tuesday wednesday thursday friday saturday sunday january february march april may june july
august september october november december christmas easter covid zoom god jesus christ english
australian australia mr mrs ms dr prof professor sir madam miss year years term terms
hey thanks welcome sure honestly yep nope cheers good great sorry please because actually maybe
my our your their me us them before after during since until when while if then than as at in on of
to for from with without about into over under between through again once all any some each every both
either neither not never always often sometimes usually perhaps probably definitely absolutely obviously
basically certainly especially exactly generally hopefully literally normally personally seriously totally
call let let's look see say said tell think know mean guess anyway alright otherwise although however
first second third last next one two three four five six seven eight nine ten lots many much more most
other another same such what's that's there's here's it'd we'd you'd they'd we've you've they've we'll
you'll they'll isn't wasn't aren't weren't don't doesn't didn't can't couldn't won't wouldn't shouldn't
""".split())
CONNECT = {"of", "the", "and", "for", "de", "van", "von", "du", "la", "le", "da", "&", "st", "st."}
ORG_WORDS = re.compile(r"\b(school|college|university|uni|church|parish|diocese|network|council|department|"
                       r"ministry|academy|institute|centre|center|foundation|association|trust|inc|ltd|pty|"
                       r"company|group|hospital|clinic|service|services|program|programme|project|society|"
                       r"club|union|board|commission|agency|office|campus|grammar|tafe)\b", re.I)
PLACE_WORDS = re.compile(r"\b(street|st|road|rd|avenue|ave|highway|hwy|lane|drive|park|beach|valley|bay|"
                         r"heights|hill|hills|creek|river|island|north|south|east|west|city|shire|town)\b", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URL_RE = re.compile(r"\b(?:https?://|www\.)\S+", re.I)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?61[\s-]?|0)[2-478](?:[\s-]?\d){8}(?!\d)|(?<!\d)1[38]00(?:[\s-]?\d){6}(?!\d)")
HANDLE_RE = re.compile(r"\b[a-z]+[._][a-z]+\b")
MONTHS = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
DATE_RE = re.compile(r"\b(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?%s(?:\s+\d{4})?|%s\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?|"
                     r"%s\s+\d{4}|\d{1,2}/\d{1,2}/\d{2,4}|(?:born|birthday)\s+in\s+\d{4})\b" % (MONTHS, MONTHS, MONTHS), re.I)
WORD_RE = re.compile(r"[A-Za-z][\w'\u2019-]*(?:\.[A-Za-z0-9][\w'\u2019-]*)*")


def capital_sequences(text):
    """Yield (phrase, sentence_initial) for runs of capitalised words."""
    toks = [(m.group(0), m.start()) for m in WORD_RE.finditer(text)]
    i = 0
    while i < len(toks):
        w, pos = toks[i]
        if w[0].isupper() and w.rstrip(".").lower() not in ("i",) and not w.isupper() or (w.isupper() and len(w) > 1 and w.lower() not in STOP):
            j = i + 1
            words = [w]
            while j < len(toks):
                nw = toks[j][0]
                gap = text[toks[j - 1][1] + len(toks[j - 1][0]):toks[j][1]]
                if gap.strip() not in ("", "'s"):
                    break
                if nw[0].isupper() and nw.lower() not in STOP:
                    words.append(nw)
                    j += 1
                elif nw.lower() in CONNECT and j + 1 < len(toks) and toks[j + 1][0][0].isupper():
                    words.append(nw)
                    j += 1
                else:
                    break
            k = 0
            while k < len(words) and (words[k].lower() in STOP or words[k].lower() in CONNECT):
                k += 1
            if k and k < len(words):
                pos = toks[i + k][1]
            words = words[k:]
            while words and words[-1].lower() in CONNECT:
                words.pop()
            if not words:
                i = j
                continue
            before = text[:pos].rstrip()
            initial = k == 0 and (before == "" or before[-1] in ".?!:\"'\u201c")
            phrase = " ".join(words).rstrip(".,")
            phrase = re.sub(r"['\u2019]s$", "", phrase)
            yield phrase, initial
            i = j
        else:
            i += 1


def context(text, start, end, width=70):
    a = max(0, start - width)
    b = min(len(text), end + width)
    return ("..." if a else "") + text[a:start] + "<<" + text[start:end] + ">>" + text[end:b] + ("..." if b < len(text) else "")


def cmd_scan(a):
    openpyxl = need_openpyxl()
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.worksheet.datavalidation import DataValidation
    files = list_vtt(a.folder)
    if not files:
        sys.exit("No .vtt files in %s" % a.folder)
    adir = os.path.dirname(os.path.abspath(a.table))
    os.makedirs(adir, exist_ok=True)
    groups = parse_groups(getattr(a, "groups", ""))
    table = Table(a.table, groups)
    known = table.all_terms()
    known_terms = [(e["term"], e) for e in table.entries if e["kind"] != "retained"]

    # earlier decisions
    prev_speakers, prev_cands = {}, {}
    if os.path.exists(a.review):
        wb = openpyxl.load_workbook(a.review)
        if "Speakers" in wb.sheetnames:
            ws = wb["Speakers"]
            hdr = [_cell(c.value) for c in ws[1]]
            for row in ws.iter_rows(min_row=2, values_only=True):
                d = dict(zip(hdr, [_cell(v) for v in row]))
                if d.get("Speaker label"):
                    prev_speakers[d["Speaker label"]] = d
        if "Candidates" in wb.sheetnames:
            ws = wb["Candidates"]
            hdr = [_cell(c.value) for c in ws[1]]
            for row in ws.iter_rows(min_row=2, values_only=True):
                d = dict(zip(hdr, [_cell(v) for v in row]))
                if d.get("Term"):
                    prev_cands[norm_key(d["Term"])] = d
        wb.close()

    speakers = defaultdict(lambda: {"files": set(), "cues": 0, "words": 0, "codes": set()})
    file_words = Counter()
    cands = defaultdict(lambda: {"count": 0, "files": set(), "found": set(), "sheet": Counter(), "example": "", "sub": ""})
    lower_words = Counter()
    cap_mid = Counter()

    nlp = None
    if a.ner:
        try:
            import spacy
            for model in ("en_core_web_md", "en_core_web_sm", "en_core_web_lg"):
                try:
                    nlp = spacy.load(model)
                    break
                except OSError:
                    continue
            if nlp is None:
                print("spaCy has no English model: python -m spacy download en_core_web_sm (continuing without --ner)")
        except ImportError:
            print("spaCy is not installed: pip install spacy (continuing without --ner)")

    def add(term, fname, found, sheet, text, s, e, sub=""):
        term = " ".join(term.split()).strip(" .,;:")
        if len(term) < 2 or norm_key(term) in known:
            return
        c = cands[term]
        c["count"] += 1
        c["files"].add(fname)
        c["found"].add(found)
        if sheet:
            c["sheet"][sheet] += 1
        if not c["example"]:
            c["example"] = context(text, s, e)
        if sub and not c["sub"]:
            c["sub"] = sub

    for path in files:
        fname = os.path.basename(path)
        code = participant_code_from_filename(path)
        cues = read_vtt(path)
        for c in cues:
            sp = speakers[c["speaker"] or "(no speaker label)"]
            sp["files"].add(fname)
            sp["cues"] += 1
            n = len(c["text"].split())
            sp["words"] += n
            file_words[fname] += n
            if code:
                sp["codes"].add(code)
        text_all = "\n".join(c["text"] for c in cues)
        for w in WORD_RE.findall(text_all):
            if w[0].islower():
                lower_words[w.lower()] += 1
        for c in cues:
            t = c["text"]
            for m in EMAIL_RE.finditer(t):
                add(m.group(0), fname, "email", "Contacts", t, m.start(), m.end(), "[email address redacted]")
            for m in URL_RE.finditer(t):
                add(m.group(0).rstrip(".,"), fname, "web address", "Contacts", t, m.start(), m.end(), "[web address redacted]")
            for m in PHONE_RE.finditer(t):
                add(m.group(0), fname, "phone number", "Contacts", t, m.start(), m.end(), "[phone number redacted]")
            for m in DATE_RE.finditer(t):
                add(m.group(0), fname, "date", "Dates", t, m.start(), m.end())
            for m in HANDLE_RE.finditer(t):
                if not EMAIL_RE.search(t[max(0, m.start() - 40):m.end() + 40]) and not URL_RE.search(t[max(0, m.start() - 60):m.end() + 5]):
                    add(m.group(0), fname, "user-name form", "Third parties", t, m.start(), m.end())
            pos = 0
            for phrase, initial in capital_sequences(t):
                s = t.find(phrase, pos)
                if s < 0:
                    s = t.find(phrase)
                e = s + len(phrase)
                pos = max(pos, e)
                low = phrase.lower()
                if low in STOP or all(w.lower() in STOP for w in phrase.split()):
                    continue
                if not initial:
                    cap_mid[phrase] += 1
                sheet = "Organisations" if ORG_WORDS.search(phrase) else "Places" if PLACE_WORDS.search(phrase) else ""
                add(phrase, fname, "capitalised" + (" (sentence start)" if initial else ""), sheet, t, s, e)
        if nlp is not None:
            sheet_for = {"PERSON": "Third parties", "ORG": "Organisations", "GPE": "Places", "LOC": "Places",
                         "FAC": "Places", "DATE": "Dates", "NORP": ""}
            for c in cues:
                for ent in nlp(c["text"]).ents:
                    if ent.label_ in sheet_for and ent.label_ != "DATE" or (ent.label_ == "DATE" and re.search(r"\d", ent.text)):
                        add(ent.text, fname, "NER " + ent.label_, sheet_for[ent.label_], c["text"], ent.start_char, ent.end_char)

    # speaker labels that are not in the table are candidates too (as speakers)
    # drop capitalised words that are mostly ordinary words, unless another
    # method also found them
    for term in list(cands):
        c = cands[term]
        only_cap = all(f.startswith("capitalised") for f in c["found"])
        if only_cap:
            if term not in cap_mid and len(term.split()) == 1:
                # only ever at the start of a sentence: keep it only if the
                # word never appears in lower case (so it may be a name, as in
                # "Mark from the office helps")
                if lower_words[term.lower()] or term.lower() in STOP:
                    del cands[term]
                    continue
                c["found"] = {"capitalised (sentence start only)"}
            if len(term.split()) == 1 and lower_words[term.lower()] >= max(2, cap_mid[term]):
                del cands[term]          # used more often as an ordinary word
                continue
    # parts of speaker labels (a speaker's name said in the text)
    label_words = {}
    for label in speakers:
        for w in re.split(r"[\s._]+", label):
            if len(w) > 1:
                label_words.setdefault(w.lower(), label)
    for term, c in cands.items():
        hit = [label_words[w.lower()] for w in re.split(r"[\s._]+", term) if w.lower() in label_words]
        if hit:
            c["found"].add("speaker's name")
            c["speaker"] = hit[0]
    # near-misses of names already in the table (misheard variants)
    known_list = [(t, e) for t, e in known_terms if len(t) >= 4]
    # single words of multi-word terms too ("Wollumai" ~ "Wallamai Network")
    for t, e in list(known_terms):
        for w in t.split():
            if len(w) >= 5 and w.lower() not in STOP and not ORG_WORDS.fullmatch(w) and not PLACE_WORDS.fullmatch(w):
                known_list.append((w, e))
    known_lower = [t.lower() for t, e in known_list]
    for term, c in cands.items():
        tl = term.lower()
        if len(tl) < 4:
            continue
        best = difflib.get_close_matches(tl, known_lower, n=1, cutoff=0.75)
        if best:
            t, e = known_list[known_lower.index(best[0])]
            c["found"].add("similar to a table term")
            c["sheet"][e["sheet"]] += 3
            if not c["sub"]:
                c["sub"] = e["repl"]
            c["similar"] = "%s (%s)" % (t, e["sheet"])

    # ---------------- write the review workbook ----------------
    backup(a.review)
    wb = openpyxl.Workbook()
    bold = Font(bold=True)
    fill = PatternFill("solid", fgColor="FFF2CC")
    wrap = Alignment(wrap_text=True, vertical="top")

    ws = wb.active
    ws.title = "Read me"
    readme = [
        "Anonymisation review workbook (step 1). IDENTIFIABLE: keep it in _anonymisation/ and never share it or open it with an AI.",
        "",
        "1. Speakers sheet: for every speaker label, set Role to researcher, participant, other or generic.",
        "   researcher: Code is filled in automatically ([Researcher 1], [Researcher 2]...) unless you type one.",
        "   participant: give the Participant code (from the file name, e.g. AR) and the Pseudonym.",
        "   other: give the Pseudonym (substitution) for this speaker.",
        "   generic: labels like 'Speaker 1' that identify nobody; left as they are.",
        "   Same person as: the person's full real name, when the label is a user name or partial name.",
        "2. Candidates sheet: for every row set Decision to",
        "   replace (and give the Substitution and the Sheet it belongs on),",
        "   keep    (it is not identifying, or is a public figure; it goes on 'Retained verbatim' and is protected),",
        "   ignore  (an ordinary word; not added to the table, and not suggested again).",
        "   Rows found by 'similar to a table term' are probable misheard spellings of a name already in the table;",
        "   the suggested Substitution is that name's.",
        "3. Save, then run:  python anon_table.py build",
        "",
        "Re-running scan keeps every decision you have made here and adds only new rows.",
        "Generated %s by anon_table.py %s." % (_dt.datetime.now().strftime("%Y-%m-%d %H:%M"), VERSION),
    ]
    for line in readme:
        ws.append([line])
    if groups:
        ws.append([""])
        ws.append(["Group (Speakers sheet): for each participant choose one of: %s. Leave it blank if you do "
                   "not know yet; nothing is assumed, and build tells you how many are blank." % ", ".join(groups)])
    ws.column_dimensions["A"].width = 120

    # speakers
    ws = wb.create_sheet("Speakers")
    hdr = ["Speaker label", "In table as", "Files", "Cues", "Share of words", "Suggested role",
           "Role", "Same person as", "Participant code", "Pseudonym or code"] + (["Group"] if groups else []) + ["Notes"]
    ws.append(hdr)
    kept, _, _ = table.conflicts()
    n_new_speakers = 0
    for label in sorted(speakers, key=lambda s: -speakers[s]["words"]):
        sp = speakers[label]
        in_table = kept.get(norm_key(label))
        share = sum(sp["words"] for _ in [0]) / max(1, sum(file_words[f] for f in sp["files"]))
        if GENERIC_SPEAKER.match(label) or label == "(no speaker label)":
            sugg = "generic"
        elif len(sp["files"]) > 1 and share < 0.45:
            sugg = "researcher"
        elif share >= 0.45:
            sugg = "participant"
        else:
            sugg = ""
        p = prev_speakers.get(label, {})
        if not in_table and not p.get("Role"):
            n_new_speakers += 1
        ws.append([label, ("%s (%s)" % (in_table["repl"], in_table["sheet"])) if in_table else "",
                   "; ".join(sorted(sp["files"])), sp["cues"], "%d%%" % round(100 * share), sugg,
                   p.get("Role", ""), p.get("Same person as", ""),
                   p.get("Participant code", "") or ("; ".join(sorted(sp["codes"])) if sugg == "participant" else ""),
                   p.get("Pseudonym or code", "")]
                  + ([norm_group(p.get("Group", ""), groups)] if groups else []) + [p.get("Notes", "")])
    for c in ws[1]:
        c.font = bold
    for col, w in zip("ABCDEFGHIJKL", (28, 26, 40, 7, 9, 12, 12, 26, 11, 22) + ((10,) if groups else ()) + (30,)):
        ws.column_dimensions[col].width = w
    dv = DataValidation(type="list", formula1='"researcher,participant,other,generic"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add("G2:G%d" % max(2, ws.max_row))
    if groups:
        dvg = DataValidation(type="list", formula1='"%s"' % ",".join(groups), allow_blank=True)
        ws.add_data_validation(dvg)
        dvg.add("K2:K%d" % max(2, ws.max_row))
    for r in range(2, ws.max_row + 1):
        for col in "GHIJK" if groups else "GHIJ":
            ws["%s%d" % (col, r)].fill = fill
    ws.freeze_panes = "B2"

    # candidates
    ws = wb.create_sheet("Candidates")
    hdr = ["Term", "Decision", "Substitution", "Sheet", "Form / notes", "Found by", "Count", "Files", "Example"]
    ws.append(hdr)
    rows = []
    for term, c in cands.items():
        p = prev_cands.get(norm_key(term), {})
        sheet = p.get("Sheet") or (c["sheet"].most_common(1)[0][0] if c["sheet"] else "")
        notes = p.get("Form / notes") or (("similar to " + c["similar"]) if c.get("similar") else
                                          ("name of speaker '%s'" % c["speaker"]) if c.get("speaker") else "")
        rows.append([term, p.get("Decision", ""), p.get("Substitution", "") or c["sub"], sheet, notes,
                     ", ".join(sorted(c["found"])), c["count"], "; ".join(sorted(c["files"])), c["example"]])
    # earlier decisions about terms no longer found are kept, so nothing is lost
    for k, p in prev_cands.items():
        if not any(norm_key(r[0]) == k for r in rows) and p.get("Decision"):
            rows.append([p["Term"], p.get("Decision", ""), p.get("Substitution", ""), p.get("Sheet", ""),
                         p.get("Form / notes", ""), p.get("Found by", ""), p.get("Count", ""),
                         p.get("Files", ""), p.get("Example", "")])
    undecided = [r for r in rows if not r[1]]
    decided = [r for r in rows if r[1]]
    undecided.sort(key=lambda r: (0 if "speaker" in r[5] else 1 if "similar" in r[5] or "email" in r[5] or "phone" in r[5]
                                  else 3 if "start only" in r[5] else 2,
                                  -(r[6] if isinstance(r[6], int) else 0), r[0].lower()))
    decided.sort(key=lambda r: r[0].lower())
    for r in undecided + decided:
        ws.append(r)
    for c in ws[1]:
        c.font = bold
    for col, w in zip("ABCDEFGHI", (30, 10, 32, 16, 28, 24, 7, 30, 90)):
        ws.column_dimensions[col].width = w
    dv = DataValidation(type="list", formula1='"replace,keep,ignore"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add("B2:B%d" % max(2, ws.max_row))
    dv2 = DataValidation(type="list", formula1='"Third parties,Organisations,Places,Dates,Contacts,Other identifiers"', allow_blank=True)
    ws.add_data_validation(dv2)
    dv2.add("D2:D%d" % max(2, ws.max_row))
    for r in range(2, ws.max_row + 1):
        for col in "BCDE":
            ws["%s%d" % (col, r)].fill = fill
        ws["I%d" % r].alignment = wrap
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = "A1:I%d" % ws.max_row
    wb.save(a.review)

    print("Scanned %d transcript(s): %d speaker labels, %d candidate identifiers (%d still to decide)."
          % (len(files), len(speakers), len(rows), len(undecided)))
    print("Speaker labels still to decide: %d" % n_new_speakers)
    print("Review workbook: %s" % a.review)
    print("It holds real names. Open it yourself in Excel; do not open it with an AI.")
    print("When it is filled in:  python anon_table.py build --table \"%s\" --review \"%s\"" % (a.table, a.review))


# --------------------------------------------------------------------------
# build: copy review decisions into the table
# --------------------------------------------------------------------------
STD_HEADERS = {
    "Researchers": ["Name in transcripts", "Form", "Canonical name", "Anonymised code"],
    "Participants": ["Participant code", "Canonical real name", "Real-name variants in transcripts (';'-separated)",
                     "Pseudonym (first name)", "Interview date"],
    "Retained verbatim": ["Name", "Rationale"],
}
OTHER_HEADER = ["Name in transcripts", "Form", "Substitution"]


def _sheet(wb, name):
    for ws in wb.worksheets:
        if ws.title.strip().lower() == name.lower():
            return ws
    ws = wb.create_sheet(name)
    ws.append(STD_HEADERS.get(name, OTHER_HEADER))
    from openpyxl.styles import Font
    for c in ws[1]:
        c.font = Font(bold=True)
    return ws


def _sheet_terms(ws):
    hr, header = find_header(ws)
    if hr is None:
        return set(), None, header
    ci = col_index(header, "name in transcripts", "name", "term", "participant code")
    terms = set()
    for row in ws.iter_rows(min_row=hr + 1, values_only=True):
        if ci is not None and ci < len(row) and row[ci]:
            for t in expand_term(_cell(row[ci])):
                terms.add(norm_key(t))
    return terms, hr, header


def append_row(ws, values_by_header):
    hr, header = find_header(ws)
    row = [""] * max(len(header), 1)
    for key, val in values_by_header.items():
        ci = col_index(header, key.lower())
        if ci is not None:
            row[ci] = val
    ws.append(row)


def backup(path):
    if os.path.exists(path):
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        b = os.path.join(os.path.dirname(path), "backups")
        os.makedirs(b, exist_ok=True)
        shutil.copy2(path, os.path.join(b, os.path.basename(path)[:-5] + ".%s.xlsx" % stamp))


def interview_date(files_cell):
    """'2026-11-17 (GMT, from filename)' when every file listed for a speaker carries the
    same date in its name (Zoom: GMT20261117-...; otherwise any 8-digit date), else ''."""
    dates = set()
    for name in str(files_cell or "").split(";"):
        m = re.search(r"(GMT)?(20\d\d)(\d\d)(\d\d)(?!\d)", name)
        if m and 1 <= int(m.group(3)) <= 12 and 1 <= int(m.group(4)) <= 31:
            dates.add(("%s-%s-%s" % m.group(2, 3, 4), bool(m.group(1))))
    if len(dates) != 1:
        return ""
    day, gmt = dates.pop()
    return "%s (%s)" % (day, "GMT, from filename" if gmt else "from filename")


def ensure_group_column(ws_p):
    """The 0-based index of the Participants sheet's Group column, adding one if there is
    none. A column headed Cohort (a table from elsewhere) is used as it stands."""
    hr, header = find_header(ws_p)
    ci = col_index(header, "group", "cohort")
    if ci is not None:
        return ci, False
    col = len(header) + 1
    while col > 1 and not header[col - 2]:      # straight after the last named column
        col -= 1
    cell = ws_p.cell(hr, col)
    cell.value = "Group"
    try:
        from copy import copy
        cell.font = copy(ws_p.cell(hr, 1).font)
    except Exception:
        pass
    return col - 1, True


def ensure_group_dropdown(ws_p, hr, ci, groups):
    """Give the Group column a drop-down of the project's group codes, replacing a list
    that offers anything else. Returns True if the sheet was changed."""
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    letter = get_column_letter(ci + 1)
    formula = '"%s"' % ",".join(groups)
    here = re.compile(r"(^|[ :$])%s\$?\d" % letter)
    keep, same = [], False
    for dv in ws_p.data_validations.dataValidation:
        if dv.type == "list" and here.search(str(dv.sqref)):
            if dv.formula1 == formula:
                same = True
                keep.append(dv)
        else:
            keep.append(dv)
    if same and len(keep) == len(ws_p.data_validations.dataValidation):
        return False
    ws_p.data_validations.dataValidation = keep
    if not same:
        dv = DataValidation(type="list", formula1=formula, allow_blank=True, showDropDown=False)
        dv.errorTitle, dv.error, dv.showErrorMessage = "Group", "Choose one of: %s." % ", ".join(groups), True
        ws_p.add_data_validation(dv)
        dv.add("%s%d:%s%d" % (letter, hr + 1, letter, max(ws_p.max_row, hr) + 500))
    return True


def cmd_build(a):
    openpyxl = need_openpyxl()
    if not os.path.exists(a.review):
        sys.exit("No review workbook at %s: run scan first." % a.review)
    rv = openpyxl.load_workbook(a.review, data_only=True)
    if os.path.exists(a.table):
        backup(a.table)
        wb = openpyxl.load_workbook(a.table)
    else:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Summary"
        ws.append(["Anonymisation table"])
        ws.append(["IDENTIFIABLE: real names. Keep in _anonymisation/, never share, never open with an AI."])
        ws.append(["Created %s by anon_table.py %s" % (_dt.date.today().isoformat(), VERSION)])
    groups = parse_groups(getattr(a, "groups", ""))
    table = Table(a.table, groups) if os.path.exists(a.table) else Table(None, groups)
    counts = Counter()

    # --- speakers
    ws_r = _sheet(wb, "Researchers")
    ws_p = _sheet(wb, "Participants")
    r_terms, _, _ = _sheet_terms(ws_r)
    existing_codes = [int(m.group(1)) for code in table.researchers for m in [re.match(r"\[Researcher (\d+)\]", code)] if m]
    canon_code = {}
    for code, forms in table.researchers.items():
        for f in forms:
            canon_code[norm_key(f)] = code
    next_n = max(existing_codes or [0]) + 1
    # participants already in the table
    hr, header = find_header(ws_p)
    p_rows = {}
    ci_code = col_index(header, "participant code")
    ci_can = col_index(header, "canonical")
    ci_var = col_index(header, "real-name variants", "variants")
    ci_date = col_index(header, "interview date")
    ci_gr = None
    if groups:
        ci_gr, added_col = ensure_group_column(ws_p)
        if added_col:
            counts["group column added"] += 1
            hr, header = find_header(ws_p)
        if ensure_group_dropdown(ws_p, hr, ci_gr, groups):
            counts["group drop-down list set"] += 1
    p_labels = {}        # a name form of a participant already in the table -> that row
    for r in range(hr + 1, ws_p.max_row + 1):
        code = _cell(ws_p.cell(r, ci_code + 1).value) if ci_code is not None else ""
        can = _cell(ws_p.cell(r, ci_can + 1).value) if ci_can is not None else ""
        if code or can:
            p_rows[(code or can).lower()] = r
            var = _cell(ws_p.cell(r, ci_var + 1).value) if ci_var is not None else ""
            for form in expand_term(can) + expand_term(var):
                p_labels.setdefault(norm_key(form), r)
    all_known = table.all_terms()
    if "Speakers" in rv.sheetnames:
        ws = rv["Speakers"]
        hdr = [_cell(c.value) for c in ws[1]]
        for row in ws.iter_rows(min_row=2, values_only=True):
            d = dict(zip(hdr, [_cell(v) for v in row]))
            label, role = d.get("Speaker label", ""), d.get("Role", "").lower()
            if not label:
                continue
            if not role:
                if norm_key(label) not in all_known:
                    counts["speakers undecided"] += 1
                continue
            if role == "generic":
                continue
            same = d.get("Same person as", "") or label
            val = d.get("Pseudonym or code", "")
            if role == "researcher":
                if norm_key(label) in r_terms:
                    counts["already in table"] += 1
                    continue
                code = val or canon_code.get(norm_key(same))
                if not code:
                    code = "[Researcher %d]" % next_n
                    next_n += 1
                canon_code[norm_key(same)] = code
                append_row(ws_r, {"name in transcripts": label, "form": "Zoom speaker label",
                                  "canonical name": same, "anonymised code": code})
                r_terms.add(norm_key(label))
                counts["researchers"] += 1
            elif role == "participant":
                pcode = d.get("Participant code", "").split(";")[0].strip()
                if not val:
                    counts["participants without a pseudonym (skipped)"] += 1
                    continue
                key = (pcode or same).lower()
                if key not in p_rows and norm_key(label) in p_labels:
                    # the same speaker label as a participant already in the table: the same person,
                    # unless the two rows carry different participant codes
                    r = p_labels[norm_key(label)]
                    rcode = _cell(ws_p.cell(r, ci_code + 1).value) if ci_code is not None else ""
                    if not pcode or not rcode or pcode.lower() == rcode.lower():
                        key = "row %d" % r
                        p_rows[key] = r
                when = interview_date(d.get("Files", ""))
                group = norm_group(d.get("Group", ""), groups)
                if groups and d.get("Group", "") and not group:
                    counts["groups not recognised (left blank)"] += 1
                if key in p_rows:
                    r = p_rows[key]
                    # "Same person as" filled in after the participant went into the table: the full
                    # name replaces a speaker label standing in for it. A name is never replaced.
                    full = d.get("Same person as", "")
                    cur_can = _cell(ws_p.cell(r, ci_can + 1).value) if ci_can is not None else ""
                    if ci_can is not None and full and norm_key(full) != norm_key(cur_can):
                        stand_ins = {norm_key(label)} | {norm_key(x) for x in expand_term(
                            _cell(ws_p.cell(r, ci_var + 1).value) if ci_var is not None else "")}
                        if not cur_can or norm_key(cur_can) in stand_ins:
                            ws_p.cell(r, ci_can + 1).value = full
                            counts["participant full names filled in"] += 1
                        else:
                            counts["participant full names that differ (table kept)"] += 1
                    # a blank group is filled in; a group already there is never changed
                    if ci_gr is not None and group and not _cell(ws_p.cell(r, ci_gr + 1).value):
                        ws_p.cell(r, ci_gr + 1).value = group
                        counts["groups added"] += 1
                    # a blank interview date is filled in; a date already there is never changed
                    if ci_date is not None and when and not _cell(ws_p.cell(r, ci_date + 1).value):
                        ws_p.cell(r, ci_date + 1).value = when
                        counts["interview dates added"] += 1
                    cur = _cell(ws_p.cell(r, ci_var + 1).value)
                    forms = [x.strip() for x in cur.split(";") if x.strip()]
                    if label.lower() not in [x.lower() for x in forms]:
                        forms.append(label)
                        ws_p.cell(r, ci_var + 1).value = "; ".join(forms)
                        counts["participant name forms added"] += 1
                    else:
                        counts["already in table"] += 1
                else:
                    append_row(ws_p, {"participant code": pcode, "canonical real name": same,
                                      "real-name variants": label, "pseudonym": val,
                                      "interview date": when})
                    if ci_gr is not None and group:
                        ws_p.cell(ws_p.max_row, ci_gr + 1).value = group
                    p_rows[key] = ws_p.max_row
                    p_labels.setdefault(norm_key(label), ws_p.max_row)
                    counts["participants"] += 1
            elif role == "other":
                if not val:
                    counts["other speakers without a pseudonym (skipped)"] += 1
                    continue
                ws_t = _sheet(wb, "Third parties")
                if norm_key(label) in _sheet_terms(ws_t)[0]:
                    counts["already in table"] += 1
                    continue
                append_row(ws_t, {"name in transcripts": label, "form": "Zoom speaker label", "substitution": val})
                counts["third parties"] += 1

    # --- candidates
    if "Candidates" in rv.sheetnames:
        ws = rv["Candidates"]
        hdr = [_cell(c.value) for c in ws[1]]
        for row in ws.iter_rows(min_row=2, values_only=True):
            d = dict(zip(hdr, [_cell(v) for v in row]))
            term, dec = d.get("Term", ""), d.get("Decision", "").lower()
            if not term or dec in ("", "ignore"):
                if not dec:
                    counts["candidates undecided"] += 1
                continue
            if dec == "keep":
                ws_k = _sheet(wb, "Retained verbatim")
                if norm_key(term) in _sheet_terms(ws_k)[0]:
                    counts["already in table"] += 1
                    continue
                append_row(ws_k, {"name": term, "rationale": d.get("Form / notes", "") or "kept at review"})
                counts["retained verbatim"] += 1
            elif dec == "replace":
                sub, sheet = d.get("Substitution", ""), d.get("Sheet", "") or "Other identifiers"
                if not sub:
                    counts["replacements without a substitution (skipped)"] += 1
                    continue
                ws_s = _sheet(wb, sheet)
                if norm_key(term) in _sheet_terms(ws_s)[0]:
                    counts["already in table"] += 1
                    continue
                append_row(ws_s, {"name in transcripts": term, "form": d.get("Form / notes", ""),
                                  "substitution": sub, "descriptor": sub})
                counts["replacements"] += 1
    if ci_gr is not None:
        for r in range(hr + 1, ws_p.max_row + 1):
            named = any(_cell(ws_p.cell(r, ci + 1).value) for ci in (ci_code, ci_can) if ci is not None)
            if named and not norm_group(ws_p.cell(r, ci_gr + 1).value, groups):
                counts["participants with no group"] += 1
    wb.save(a.table)
    print("Table: %s" % a.table)
    for k in ("group column added", "group drop-down list set", "groups added", "groups not recognised (left blank)",
              "participants with no group",
              "researchers", "participants", "participant name forms added", "participant full names filled in",
              "participant full names that differ (table kept)", "interview dates added",
              "third parties", "replacements",
              "retained verbatim", "already in table", "speakers undecided", "candidates undecided",
              "participants without a pseudonym (skipped)", "other speakers without a pseudonym (skipped)",
              "replacements without a substitution (skipped)"):
        if counts[k]:
            print("  %-48s %d" % (k, counts[k]))
    if not any(counts.values()):
        print("  nothing to add")
    a.quiet = True
    cmd_check(a)


# --------------------------------------------------------------------------
# check / add
# --------------------------------------------------------------------------
def audit_dir(table_path):
    d = os.path.join(os.path.dirname(os.path.abspath(table_path)), "audit")
    os.makedirs(d, exist_ok=True)
    return d


def cmd_check(a):
    if not os.path.exists(a.table):
        sys.exit("No table at %s" % a.table)
    table = Table(a.table)
    kept, conflicts, shared = table.conflicts()
    # pseudonym collisions: one pseudonym standing for two different people
    person_of = defaultdict(set)
    for e in table.entries:
        if e["kind"] in ("participant", "researcher"):
            person_of[e["repl"]].add(("P:" if e["kind"] == "participant" else "R:") + str(e["person"]))
        elif e["kind"] == "other" and not e["repl"].startswith("["):
            person_of[e["repl"]].add("T:" + norm_key(e["term"]).split()[0])
    collisions = {ps: ids for ps, ids in person_of.items()
                  if len({i for i in ids if i[:2] in ("P:", "R:")}) > 1}
    real = table.all_terms()
    leaky = sorted({e["repl"] for e in table.entries if e["kind"] != "retained" and norm_key(e["repl"]) in real
                    and norm_key(e["repl"]) != norm_key(e["term"])})
    path = os.path.join(audit_dir(a.table), "table_check.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Table check, %s\n\nIDENTIFIABLE.\n\n" % _dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
        f.write("## Conflicts (one term, several substitutions)\n\nPrecedence: Retained > Researchers > Participants > other sheets; the first listed wins.\n\n")
        for k, es in conflicts:
            f.write("- **%s**: " % k + "; ".join("%s -> %s (%s%s)" % (e["term"], e["repl"], e["sheet"], ", derived first name" if e["derived"] else "") for e in es) + "\n")
        f.write("\n## Shared first names (researcher and participant), resolved by speaker\n\n")
        for k, by in shared.items():
            f.write("- **%s**: " % k + "; ".join("%s -> %s" % (p, e["repl"]) for p, e in by.items()) + "\n")
        f.write("\n## Names shared by participants, resolved by transcript\n\n"
                "Not conflicts. In each participant's own transcript the name becomes that participant's "
                "pseudonym. In any other transcript the first listed here is used, and each such place is "
                "counted as ambiguous and listed in that transcript's audit. Where one of these people is "
                "named in another's interview, add the fuller form of the name to the table.\n\n")
        for k, by in table.by_transcript.items():
            f.write("- **%s**: " % k + "; ".join("%s -> %s" % (p, e["repl"]) for p, e in by.items()) + "\n")
        f.write("\n## One pseudonym for several people\n\n")
        for ps, ids in collisions.items():
            f.write("- %s: %s\n" % (ps, ", ".join(sorted(ids))))
        f.write("\n## Substitutions that are themselves real names in the table\n\n")
        for s in leaky:
            f.write("- %s\n" % s)
    print("Table check: %d term(s), %d conflict(s), %d shared first name(s), %d name(s) shared by participants "
          "(resolved by transcript), %d pseudonym collision(s), "
          "%d substitution(s) that are also real names in the table."
          % (len(kept), len(conflicts), len(shared), len(table.by_transcript), len(collisions), len(leaky)))
    print("Details (identifiable): %s" % path)


def cmd_add(a):
    openpyxl = need_openpyxl()
    if not os.path.exists(a.table):
        sys.exit("No table at %s" % a.table)
    table = Table(a.table)
    kept, _, _ = table.conflicts()
    k = norm_key(a.term)
    if k in kept:
        e = kept[k]
        if e["repl"] == a.substitution:
            print("Already in the table: %s" % a.term)
            return
        sys.exit("Not added: '%s' is already in the table with a different substitution (sheet %s). "
                 "Edit the table by hand if it should change." % (a.term, e["sheet"]))
    if norm_key(a.substitution) in table.all_terms() and not a.substitution.startswith("["):
        sys.exit("Not added: the substitution '%s' is a real name in the table." % a.substitution)
    backup(a.table)
    wb = openpyxl.load_workbook(a.table)
    ws = _sheet(wb, a.sheet)
    if a.sheet.lower().startswith("retained"):
        append_row(ws, {"name": a.term, "rationale": a.form or "added after review"})
    else:
        append_row(ws, {"name in transcripts": a.term, "form": a.form or "added after review",
                        "substitution": a.substitution, "descriptor": a.substitution})
    wb.save(a.table)
    print("Added to %s: %s -> %s" % (a.sheet, a.term, a.substitution))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, review=True):
        sp.add_argument("--table", default=os.path.join("_anonymisation", TABLE_NAME),
                        help="default: _anonymisation/%s" % TABLE_NAME)
        if review:
            sp.add_argument("--review", default=None, help="default: %s beside the table" % REVIEW_NAME)
    s = sub.add_parser("scan", help="list speakers and candidate identifiers for review")
    s.add_argument("folder", help="folder of raw Zoom .vtt transcripts")
    common(s)
    s.add_argument("--ner", action="store_true", help="also use spaCy named-entity recognition, if installed")
    s.add_argument("--pattern", default="*.vtt")
    s.add_argument("--groups", default="", help="the project's participant group codes, comma-separated; "
                   "adds a Group column to the Speakers sheet. Default: no groups")
    b = sub.add_parser("build", help="copy review decisions into the table")
    common(b)
    b.add_argument("--groups", default="", help="the project's participant group codes, comma-separated; "
                   "keeps a Group column in the Participants sheet. Default: no groups")
    c = sub.add_parser("check", help="report conflicts and collisions in the table")
    common(c, review=False)
    d = sub.add_parser("add", help="add one row to the table")
    common(d, review=False)
    d.add_argument("--sheet", required=True)
    d.add_argument("--term", required=True)
    d.add_argument("--substitution", required=True, help="for Retained verbatim, repeat the term")
    d.add_argument("--form", default="")
    a = p.parse_args(argv)
    if getattr(a, "review", "x") is None:
        a.review = os.path.join(os.path.dirname(os.path.abspath(a.table)), REVIEW_NAME)
    if a.cmd == "scan":
        list_vtt.__defaults__ = (a.pattern,)
    {"scan": cmd_scan, "build": cmd_build, "check": cmd_check, "add": cmd_add}[a.cmd](a)


if __name__ == "__main__":
    main()
