#!/usr/bin/env python3
"""draft.py - the table drafted by the language model on this computer (docs/DESIGN-history.md
section 16, build step 2).

The scan (step 1) lists what a rule can see. Here the model on this computer reads the
raw transcripts and adds to that list; it takes nothing off it. Two passes:

    find      a piece of a transcript at a time: what identifies, what kind of thing it
              is, which forms are one person or thing, and the normal form of a name
              (prompt: app/prompts/find-N.txt).
    mishear   a piece at a time again, this time with the names already known for the
              whole study beside it: which words are mishearings of them (prompt:
              app/prompts/mishear-N.txt). The first pass reads a piece alone, so a right
              form early and a wrong one late may never be seen together; this pass is
              what ties them.

What the model returns is then worked on by code, not by the model:

  - an item is kept only if its words are in the transcript as written;
  - forms are tied into one person or thing where that is safe (the model's own key
    within a transcript; the same normal form; a shorter form that stands in one longer
    form and no other);
  - every replacement is written here, by the conventions in app/pipeline/references:
    one for each person or thing across all interviews, a marker of its own for each,
    never a name;
  - what the table already holds is left out.

WHERE THE RESULTS GO. Everything goes to the one list in step 2 of the Workflow page, as
suggestions for the researcher to accept or reject: a new person or thing with its forms,
and a mishearing beside the name it belongs to, whether that name is new or already in the
table. Nothing is written into the table here. (Until 2.9.5 a mishearing of a name the
table held was written into it at once, unreviewed, by Adam's decision of 2026-12-07 on
correcting names from context. On Governance about a third of those rows were wrong, and
at this stage he reads every row anyway; so on 2026-12-08 he had them moved to the list.
The decision stands for the unattended tidying run, steps 4 and 6, and the code for rows
the model made is kept for it.) Three limits on a mishearing: (1) a wording that is also an ordinary word or
name is limited to the cues where it was found; (2) only a name the study itself attests
can be the right form, which holds by construction here, since the model may only choose
from the names it is given; (3) an export for an outside AI waits while such a row is
unreviewed (model.Prepare.note_unreviewed; handover.export_gate).

EVERYTHING HERE IS IDENTIFIABLE. What is read and written is in the locked store
(<locked>/draft); what goes to the project folder is numbers. This module makes no
connection itself: it asks through app/localmodel.py, which speaks to this computer only.
"""
import difflib
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter

sys.dont_write_bytecode = True
APP_DIR = os.path.dirname(os.path.abspath(__file__))

import localmodel                          # noqa: E402
import model                               # noqa: E402

PROMPTS = os.path.join(APP_DIR, "prompts")
FIND, MISHEAR = "find-1", "mishear-2"      # the working prompts: a file each, a new file for each change
PIECE_WORDS = 1200
MAX_KNOWN = 400
ALIKE = 0.45                               # how alike two wordings must be to be a mishearing of one another
SOURCE = "local model"
FORM_NEW = "Local model: found in the transcript"
FORM_MISHEARD = "Local model: a mishearing, from context"
KINDS = ("person", "organisation", "place", "programme", "contact", "date", "role", "other")
SHEET_OF = {"person": "Third parties", "organisation": "Organisations", "programme": "Organisations",
            "place": "Places", "contact": "Contacts", "date": "Dates", "role": "Roles and descriptions", "other": ""}
NORMAL_SHEET = "Normal forms"              # wordings that are kept, with their normal form and nothing to replace them

FIND_SCHEMA = {"type": "object", "required": ["items"], "additionalProperties": False, "properties": {
    "items": {"type": "array", "items": {
        "type": "object", "required": ["text", "kind", "group", "normal_form", "public"], "additionalProperties": False,
        "properties": {"text": {"type": "string"}, "kind": {"type": "string", "enum": list(KINDS)},
                       "group": {"type": "string"}, "normal_form": {"type": "string"},
                       "public": {"type": "boolean"}}}}}}


def mishear_schema(known):
    """The model may only name what it was given: a right form outside the list cannot be written."""
    return {"type": "object", "required": ["items"], "additionalProperties": False, "properties": {
        "items": {"type": "array", "items": {
            "type": "object", "required": ["cue", "text", "meant", "ordinary"], "additionalProperties": False,
            "properties": {"cue": {"type": "integer"}, "text": {"type": "string"},
                           "meant": {"type": "string", "enum": list(known)}, "ordinary": {"type": "boolean"}}}}}}


def prompt(name):
    with open(os.path.join(PROMPTS, name + ".txt"), encoding="utf-8") as f:
        return f.read().strip("\n")


def sha(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def row_id(term, right=""):
    """The id of a row: for a new name, from its wording; for a mishearing, from its wording
    and the right form, since the same wording may also stand as a name of its own."""
    return "L" + sha("local|" + " ".join(term.split()) + ("|~" + " ".join(right.split()).casefold() if right else ""))[:11]


class awake:
    """Keep Windows from sleeping while the model reads (a first run in Phase 0 was cut
    off when the laptop slept). The screen may still turn off. Elsewhere this does nothing."""

    def _set(self, flags):
        if os.name == "nt":
            try:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(flags)
            except Exception:
                pass

    def __enter__(self):
        self._set(0x80000000 | 0x00000001)             # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
        return self

    def __exit__(self, *a):
        self._set(0x80000000)


# --------------------------------------------------------------------------
# Asking the model, a piece at a time
# --------------------------------------------------------------------------
def pieces_of(cues, budget=PIECE_WORDS):
    """The cues of a transcript in pieces of about `budget` words, each ending at a cue."""
    out, cur, n = [], [], 0
    for c in cues:
        cur.append(c)
        n += len(c["text"].split())
        if n >= budget:
            out.append(cur)
            cur, n = [], 0
    return out + ([cur] if cur else [])


class Reader:
    """Asks the model about pieces of a transcript. A call that gets no answer is tried
    once more after a pause; an answer that is not usable JSON has its piece halved and
    asked again, once."""

    def __init__(self, server, budget=PIECE_WORDS, pause=10, stop=None, at=None):
        self.server, self.budget, self.pause, self.stop = server, budget, pause, stop or (lambda: False)
        self.at = at                                   # the pipeline's anon_table: its ordinary words and patterns
        self.facts = Counter()

    def settle(self, text, kind):
        """What code can put right in an item without the model: a contact detail is one
        whatever the model called it; ordinary words at either end of a name are not part of
        it; and a 'name' made only of ordinary words is not listed at all (returns '')."""
        at = self.at
        if at is None:
            return text, kind
        if at.EMAIL_RE.fullmatch(text) or at.PHONE_RE.fullmatch(text) or at.URL_RE.fullmatch(text):
            return text, "contact"
        if kind in ("person", "organisation", "place", "programme"):
            words = text.split()
            while words and words[0].casefold().strip(".,") in at.STOP:
                words = words[1:]
            while words and words[-1].casefold().strip(".,") in at.STOP:
                words = words[:-1]
            # "council", "the school", "the centre": a general word for a kind of body or place is not a
            # name, and as a row it would be replaced wherever anyone says it (measured, 2026-12-07)
            if kind != "person" and all(at.ORG_WORDS.fullmatch(w) or at.PLACE_WORDS.fullmatch(w)
                                        or w.casefold() in at.CONNECT for w in words):
                words = []
            text = " ".join(words)
        return text, kind

    def _ask(self, system, user, schema, name):
        if self.stop():
            raise Stopped()
        try:
            data, rec = self.server.ask(system, user, schema, name)
        except localmodel.Refused:
            time.sleep(self.pause)
            data, rec = self.server.ask(system, user, schema, name)
        self.facts["questions asked"] += 1
        self.facts["seconds"] += rec.get("wall", 0)
        ok = isinstance(data, dict) and isinstance(data.get("items"), list) and rec.get("finish") != "length"
        return (data["items"] if ok else None)

    def _piece(self, system, shown, head, schema, name, piece, deep=0):
        items = self._ask(system, head + "\n".join(shown(c) for c in piece), schema, name)
        if items is not None:
            return [it for it in items if isinstance(it, dict)]
        if deep or len(piece) < 2:
            self.facts["answers that could not be used"] += 1
            return []
        half = len(piece) // 2
        return self._piece(system, shown, head, schema, name, piece[:half], 1) + \
            self._piece(system, shown, head, schema, name, piece[half:], 1)

    def find(self, cues, system=None):
        """[{text, kind, group, normal_form, public, cues: [n, ...], label: bool}]. `system` is
        the prompt to use in place of the finding prompt alone (the second look at a twin puts
        a note before it: app/secondlook.py)."""
        out = []
        for k, piece in enumerate(pieces_of(cues, self.budget)):
            got = self._piece(system or prompt(FIND), lambda c: ("%s: %s" % (c["speaker"], c["text"])) if c["speaker"]
                              else c["text"], "", FIND_SCHEMA, "identifiers", piece)
            for it in got:
                text = re.sub(r"['\u2019]s$", "", " ".join(str(it.get("text") or "").split()).strip(" .,;:"))
                if len(text) < 2 or len(text) > 200:
                    continue
                self.facts["items the model listed"] += 1
                kind = it.get("kind") if it.get("kind") in KINDS else "other"
                text, kind = self.settle(text, kind)
                if len(text) < 2:
                    self.facts["ordinary words only (left out)"] += 1
                    continue
                at = [c["n"] for c in piece if text in c["text"]] or \
                     [c["n"] for c in piece if text.casefold() in c["text"].casefold()]
                label = not at and any(text.casefold() in (c["speaker"] or "").casefold() for c in piece)
                if not at and not label:
                    self.facts["not in the transcript as written (left out)"] += 1
                    continue
                out.append({"text": text, "kind": kind, "group": "%d|%s" % (k, it.get("group") or ""),
                            "normal_form": " ".join(str(it.get("normal_form") or "").split())[:200],
                            "public": bool(it.get("public")), "cues": at, "label": label})
        return out

    def mishear(self, cues, known, screen=None):
        """[{cue, text, meant, ordinary}] for the names in `known`. With `screen` (3.5.6), a
        piece is asked about only where screen(cue text) is true of one of its cues."""
        if not known:
            return []
        head = "Names known to be right:\n%s\n\nTranscript:\n" % "\n".join("- " + k for k in known)
        out = []
        for piece in pieces_of(cues, self.budget):
            if screen is not None:
                if not any(screen(c["text"]) for c in piece):
                    self.facts["passages passed over: nothing in them like a name new to the list"] += 1
                    continue
                self.facts["passages asked about for names new to the list"] += 1
            got = self._piece(prompt(MISHEAR), lambda c: "[%d] %s: %s" % (c["n"], c["speaker"] or "-", c["text"]),
                              head, mishear_schema(known), "mishearings", piece)
            by_n = {c["n"]: c for c in piece}
            for it in got:
                text = " ".join(str(it.get("text") or "").split())
                meant = " ".join(str(it.get("meant") or "").split())
                if len(text) < 2 or meant not in known:
                    continue
                self.facts["mishearings the model listed"] += 1
                try:
                    n = int(it.get("cue"))
                except (TypeError, ValueError):
                    n = None
                near = [k for k in (n, (n or 0) - 1, (n or 0) + 1) if k in by_n and text in by_n[k]["text"]] or \
                       [c["n"] for c in piece if text in c["text"]]
                if not near:
                    self.facts["not in the transcript as written (left out)"] += 1
                    continue
                out.append({"cue": near[0], "text": text, "meant": meant, "ordinary": bool(it.get("ordinary"))})
        return out


class Stopped(Exception):
    pass


# --------------------------------------------------------------------------
# The second pass on a re-run (3.5.6): only what the change to the list asks
# --------------------------------------------------------------------------
def sounds_like(names, nk):
    """A test on a cue's wording: True if some run of its whole words could be kept by
    work_out as a mishearing of one of `names`, that is, is at least ALIKE to it by letters
    (the same measure, the same order, by `alike`). Runs are of whole words because a row of
    the table matches whole words only (anon_table.compile_terms). No longer run is tried
    than could reach ALIKE: with M letters matched, ratio = 2M / (len(a) + len(b)) and
    M <= len(b), so len(a) <= len(b) * (2 / ALIKE - 1). Nothing that could pass is passed
    over, so a passage passed over is one where nothing the model said could have been kept.
    A name with no letters a to z or digits cannot be screened: every passage is asked."""
    wanted = []
    for name in names:
        b = letters_only(nk(name))
        if not b:
            return lambda text: True
        m = difflib.SequenceMatcher(None, "", b)          # as alike() makes it
        wanted.append((m, int(len(b) * (2.0 / ALIKE - 1)) + 1))

    def test(text):
        words = [letters_only(w) for w in re.findall(r"\w+", text)]
        for i in range(len(words)):
            a = ""
            for j in range(i, len(words)):
                a += words[j]
                if not a:
                    continue
                longest = True
                for m, most in wanted:
                    if len(a) > most:
                        continue
                    longest = False
                    m.set_seq1(a)
                    if m.real_quick_ratio() >= ALIKE and m.quick_ratio() >= ALIKE and m.ratio() >= ALIKE:
                        return True
                if longest:
                    break
        return False
    return test


def read_mishearings(reader, at, path, f, cues, known, stamp, d, facts):
    """The second pass for one transcript, using what was kept from the last time.

    The same transcript, prompt, model and list of names: nothing is asked. The same
    transcript, prompt and model, a different list (3.5.6): what was found for names still on
    the list is kept, what was found for names gone from it is dropped, and the model is
    asked about the names new to the list only, and only about the passages where something
    sounds like one of them (sounds_like). Anything else, or a kept answer that does not say
    which names it was asked about (made before 3.5.6): the whole transcript is read again."""
    digest = localmodel.sha256_of(path)
    base = sha("%s|%s|%s" % (digest, MISHEAR, stamp))
    sig = sha("%s|%s|%s|%s" % (digest, MISHEAR, stamp, sha("\n".join(known))))
    where = os.path.join(d, "read", f + ".mishear.json")
    kept = _json(where, {})
    if kept.get("sig") == sig and isinstance(kept.get("items"), list):
        items = kept["items"]
        facts["transcripts read before (not read again)"] += 1
        if kept.get("names") == list(known):
            return items
    elif kept.get("base") == base and isinstance(kept.get("names"), list) and isinstance(kept.get("items"), list):
        now = set(known)
        before = set(kept["names"])
        added = [n for n in known if n not in before]
        items = [it for it in kept["items"] if isinstance(it, dict) and it.get("meant") in now]
        facts["mishearings dropped: of names no longer on the list"] += len(kept["items"]) - len(items)
        facts["names new to the list"] = max(facts["names new to the list"], len(added))
        if added:
            items = items + reader.mishear(cues, added, sounds_like(added, at.norm_key))
            facts["transcripts asked about names new to the list only"] += 1
        else:
            facts["transcripts read before (not read again)"] += 1
    else:
        items = reader.mishear(cues, known)
        facts["transcripts read in full"] += 1
    _save(where, {"sig": sig, "base": base, "names": list(known), "items": items})
    return items


# --------------------------------------------------------------------------
# The locked store's folder for this work
# --------------------------------------------------------------------------
def folder(locked):
    d = os.path.join(locked, "draft")
    os.makedirs(os.path.join(d, "read"), exist_ok=True)
    note = os.path.join(d, "READ-ME.txt")
    if not os.path.isfile(note):
        with open(note, "w", encoding="utf-8") as f:
            f.write("IDENTIFIABLE: real names. What the language model on this computer found in the raw transcripts,\n"
                    "kept so that a transcript already read is not read again. Made by Qualcite (app/draft.py).\n"
                    "Keep in the locked store; never share; never open with an AI.\n")
    return d


def _json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, type(default)) else default
    except (OSError, ValueError):
        return default


def _save(path, data):
    tmp = path + ".tmp"
    model.clear(tmp)                                   # 6.4.0: a link put there is taken away, never written through
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    for attempt in range(20):                          # the locked store is in OneDrive, which may hold a file a moment
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.5)


def record(locked):
    d = _json(os.path.join(folder(locked), "record.json"), {})
    for k in ("rejected", "removed", "runs", "undo", "undo_list"):
        if not isinstance(d.get(k), list):
            d[k] = []
    d.setdefault("accepted", 0)
    return d


def save_record(locked, rec):
    rec["runs"] = rec["runs"][-50:]
    _save(os.path.join(folder(locked), "record.json"), rec)


def suggestions_path(locked):
    return os.path.join(folder(locked), "suggestions.json")


# --------------------------------------------------------------------------
# From what the model listed to people and things, by code
# --------------------------------------------------------------------------
def letters(n):
    """0 -> A, 25 -> Z, 26 -> AA."""
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


ORG_AS = {"uni": "university", "center": "centre", "program": "programme", "inc": "company", "ltd": "company",
          "pty": "company", "services": "service", "tafe": "college", "grammar": "school"}
PLACE_AS = {"st": "street", "rd": "road", "ave": "avenue", "hwy": "highway", "hills": "hill", "north": "place",
            "south": "place", "east": "place", "west": "place", "city": "place", "town": "place", "shire": "place",
            "heights": "place", "drive": "street", "lane": "street"}
LETTERED_RX = re.compile(r"\[([^\]\n]{1,60}?) ([A-Z]{1,2})\]")
NUMBERED_RX = re.compile(r"\[third party (\d{1,5})\]", re.I)


class Markers:
    """Replacements written by code (app/pipeline/references/pseudonym-conventions.md):
    a person is [third party N]; an organisation, programme or place is a plain
    descriptor and a letter, [council A], [place B]; a contact detail or a date is
    redacted. One marker stands for one person or thing and no other: a number or a
    letter already in use anywhere Qualcite can see is never given again."""

    def __init__(self, at, in_use=(), first_third=1):
        self.at = at
        self.third = max([first_third - 1] + [int(n) for t in in_use for n in NUMBERED_RX.findall(str(t))])
        self.used = Counter()
        for t in in_use:
            for d, letter in LETTERED_RX.findall(str(t)):
                k = 0
                for ch in letter:
                    k = k * 26 + ord(ch) - 64
                self.used[d.lower()] = max(self.used[d.lower()], k)

    def lettered(self, descriptor):
        self.used[descriptor] += 1
        return "[%s %s]" % (descriptor, letters(self.used[descriptor] - 1))

    def make(self, kind, name):
        at = self.at
        if kind == "person":
            self.third += 1
            return "[third party %d]" % self.third
        if kind in ("organisation", "programme"):
            m = at.ORG_WORDS.search(name)
            word = m.group(1).lower() if m else ""
            return self.lettered("programme" if kind == "programme" and not word else ORG_AS.get(word, word)
                                 or "organisation")
        if kind == "place":
            ms = list(at.PLACE_WORDS.finditer(name))
            word = ms[-1].group(1).lower() if ms else ""
            return self.lettered(PLACE_AS.get(word, word) or "place")
        if kind == "contact":
            if at.EMAIL_RE.search(name):
                return "[email address redacted]"
            if at.URL_RE.search(name):
                return "[web address redacted]"
            if re.search(r"\d", name) or re.search(r"\b(oh|zero|one|two|three|four|five|six|seven|eight|nine)\b", name, re.I):
                return "[phone number redacted]"
            return "[contact detail redacted]"
        if kind == "date":
            return "[date redacted]"
        return ""                                      # a role or anything else: only the researcher can word it


def letters_only(s):
    return re.sub(r"[^a-z0-9]", "", s.casefold())


def alike(a, b):
    """How alike two wordings are, letters only: 1.0 the same, 0.0 nothing in common."""
    return difflib.SequenceMatcher(None, letters_only(a), letters_only(b)).ratio()


def stands_in(short, long):
    """True if the words of `short` stand together, in order, in `long` (and it is shorter)."""
    a, b = short.split(), long.split()
    return 0 < len(a) < len(b) and any(b[i:i + len(a)] == a for i in range(len(b) - len(a) + 1))


class Sets:
    """Tying forms together (union-find)."""

    def __init__(self):
        self.up = {}

    def find(self, x):
        self.up.setdefault(x, x)
        while self.up[x] != x:
            self.up[x] = self.up[self.up[x]]
            x = self.up[x]
        return x

    def tie(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.up[max(ra, rb)] = min(ra, rb)


def work_out(at, table, texts, found, misheard, old=None, rejected=(), removed=(), scan=(), first_third=1,
             at_once=False):
    """The model's items for the whole study turned into rows.

      at        the pipeline's anon_table module
      table     its Table (None where there is no table yet)
      texts     {raw file: cues}
      found     {raw file: items of Reader.find}
      misheard  {raw file: items of Reader.mishear}
      old       the rows already on the list, by id: a replacement once given is kept
      scan      what the scan listed, as the table compares terms
      at_once   the unattended run (build step 6): a mishearing of a name the table holds is
                given back as a row for the table, to be applied at once and reviewed afterwards
                (Adam, 2026-12-08), not as a suggestion for the list

    Returns (rows for the list, rows for the table at once, counts)."""
    nk = at.norm_key
    old = old or {}
    facts = Counter()
    entries = [e for e in (table.entries if table else []) if e.get("only") is None]
    kept = {}
    for e in sorted(entries, key=lambda e: (at.PRECEDENCE[e["kind"]], e["derived"])):
        kept.setdefault(nk(e["term"]), e)
    labels = {c["speaker"] for cues in texts.values() for c in cues if c["speaker"]}
    label_words = {w.casefold() for l in labels for w in re.split(r"[\s._]+", l) if len(w) > 1}
    lower_words = Counter(w for cues in texts.values() for c in cues
                          for w in re.findall(r"\b[a-z][a-z'\u2019-]+\b", c["text"]))

    # ---- the forms the model listed, each once
    forms = {}                                         # key -> what is known of one form
    for f in sorted(found):
        for it in found[f]:
            key = nk(it["text"])
            if not key:
                continue
            d = forms.setdefault(key, {"texts": Counter(), "kinds": Counter(), "normals": Counter(), "public": [],
                                       "groups": set(), "at": [], "label_only": True})
            d["texts"][it["text"]] += 1
            d["kinds"][it["kind"]] += 1
            if it["normal_form"]:
                d["normals"][it["normal_form"]] += 1
            d["public"].append(it["public"])
            d["groups"].add((f, it["group"]))
            d["at"] += [(f, n) for n in it["cues"]]
            d["label_only"] = d["label_only"] and not it["cues"]

    def person(key):
        d = forms.get(key)
        if d:
            return d["kinds"].most_common(1)[0][0] == "person"
        e = kept.get(key)
        return None if e is None else (e["kind"] in ("participant", "researcher") or
                                       e["sheet"].strip().lower().startswith("third"))

    # ---- which forms are one person or thing
    sets = Sets()
    by_group, by_normal = {}, {}
    for key, d in forms.items():
        for g in d["groups"]:
            by_group.setdefault(g, []).append(key)
        if d["normals"] and d["kinds"].most_common(1)[0][0] not in ("contact", "date"):
            by_normal.setdefault(nk(d["normals"].most_common(1)[0][0]), []).append(key)
    for keys in by_group.values():
        for k in keys[1:]:
            if person(k) == person(keys[0]):
                sets.tie("f:" + keys[0], "f:" + k)
    mis_of = {}                                        # a form the first pass gave a different right name to
    for normal, keys in by_normal.items():
        for k in keys:
            sets.tie("f:" + keys[0], "f:" + k)
            target = ("t:" + normal) if normal in kept else ("f:" + normal) if normal in forms else None
            if target and normal != k:
                if stands_in(k, normal) or stands_in(normal, k) or alike(k, normal) >= ALIKE:
                    sets.tie(target, "f:" + k)
                    if not stands_in(k, normal) and not stands_in(normal, k):
                        mis_of[k] = normal
    pool = {("f:" + k): k for k in forms}
    pool.update({("t:" + k): k for k, e in kept.items() if not e["derived"]})
    for key in forms:
        homes = {}
        for node, long in pool.items():
            if stands_in(key, long) and person(long) in (None, person(key)) or \
                    (stands_in(key, long) and person(key) is None):
                homes.setdefault(sets.find(node), node)
        if len(homes) == 1:
            sets.tie("f:" + key, next(iter(homes.values())))
    groups = {}
    for node in list(sets.up):
        groups.setdefault(sets.find(node), []).append(node)
    for key in forms:
        groups.setdefault(sets.find("f:" + key), [])
        if "f:" + key not in groups[sets.find("f:" + key)]:
            groups[sets.find("f:" + key)].append("f:" + key)

    in_use = [e["repl"] for e in (table.entries if table else [])] + [r.get("substitution", "") for r in old.values()]
    markers = Markers(at, in_use, first_third)
    n_files = len(texts)

    def where(places):
        files = sorted({f for f, _n in places})
        if not places:
            return "in a speaker's label"
        f, n = sorted(places)[0]
        c = next((c for c in texts[f] if c["n"] == n), {"start": "", "speaker": ""})
        return "in %d of %d transcripts; first: %s %s %s" % (len(files), n_files, f, c["start"][:8], c["speaker"])

    rows, entity_of = [], {}                           # entity_of: form key -> (same_as, sheet, substitution, normal)
    def first_place(root):
        return min([min(forms[n[2:]]["at"]) for n in groups[root] if n.startswith("f:") and forms[n[2:]]["at"]]
                   or [("~", 0)])
    order = sorted(groups, key=first_place)
    for root in order:
        nodes = groups[root]
        mine = [n[2:] for n in nodes if n.startswith("f:")]
        theirs = [kept[n[2:]] for n in nodes if n.startswith("t:")]
        if not mine:
            continue
        kinds = Counter()
        for k in mine:
            kinds.update(forms[k]["kinds"])
        kind = kinds.most_common(1)[0][0]
        normals = Counter()
        for k in mine:
            normals.update(forms[k]["normals"])
        longest = max((forms[k]["texts"].most_common(1)[0][0] for k in mine), key=lambda t: (len(t.split()), len(t)))
        normal = max(normals, key=lambda t: (len(t.split()), normals[t], len(t))) \
            if normals and kind not in ("contact", "date", "role", "other") else ""
        if normal and nk(normal) not in forms and nk(normal) not in kept:
            normal = longest                           # a right form the study does not attest is not used
        public = all(all(forms[k]["public"]) for k in mine)
        repls = {e["repl"] for e in theirs if e["kind"] != "retained"}
        note = ""
        if theirs and len(repls) <= 1 and not (repls and any(e["kind"] == "retained" for e in theirs)):
            e = theirs[0]
            if e["kind"] == "retained":
                sheet, sub = "Retained verbatim", None
            else:
                sheet = e["sheet"] if e["kind"] == "other" else "Third parties"
                sub = e["repl"]
            normal = e.get("normal") or (table.participants.get(e["person"], {}).get("canonical")
                                         if e["kind"] == "participant" else "") or e["term"]
            note = "another form of a name already in your table"
        elif public:
            sheet, sub = "Retained verbatim", None
            note = "a public name, only mentioned: kept as it is"
        else:
            sheet = SHEET_OF[kind]
            had = next((old[row_id(forms[k]["texts"].most_common(1)[0][0])] for k in mine
                        if row_id(forms[k]["texts"].most_common(1)[0][0]) in old), None)
            sub = had["substitution"] if had and had.get("substitution") else markers.make(kind, normal or longest)
            if theirs:
                note = "close to more than one row of your table: check which it belongs with"
        same_as = "m" + sha("|".join(sorted(mine)))[:8]
        for k in sorted(mine, key=lambda k: (-len(k.split()), min(forms[k]["at"] or [("~", 0)]))):
            d = forms[k]
            text = d["texts"].most_common(1)[0][0]
            entity_of[k] = (same_as, sheet, sub, normal)
            if k in kept:
                facts["forms your table already holds"] += 1
                continue
            if k in mis_of:
                continue                               # goes with the mishearings, below
            if d["label_only"] or (person(k) and all(w in label_words for w in re.split(r"[\s._]+", k))):
                facts["speakers' names (left to the Speakers sheet)"] += 1
                continue
            rid = row_id(text)
            if rid in rejected:
                facts["rejected before (not offered again)"] += 1
                continue
            was = old.get(rid) or {}
            why = ["found by the model on this computer"] + (["also listed by the scan"] if k in scan else []) + \
                ([note] if note else []) + (["no replacement can be written for this by rule: say what replaces it"]
                                            if sub == "" else [])
            rows.append({"id": rid, "term": text, "sheet": was.get("sheet") if was.get("edited") else sheet,
                         "substitution": was["substitution"] if was.get("edited") else (text if sub is None else sub),
                         "edited": bool(was.get("edited")), "where": where(d["at"]), "why": "; ".join(why),
                         "same_as": same_as if len(mine) > 1 or theirs else "",
                         "certain": kind in ("person", "organisation", "place", "programme", "contact"),
                         "normal": normal if normal and (len(mine) > 1 or theirs or nk(normal) != k) and sub is not None
                         else "", "only": "", "kind": kind})

    # ---- mishearings: from the second pass, and those the first pass named
    cases = {}                                         # (form key, right form key) -> {text, places, ordinary}
    for f in sorted(misheard):
        for it in misheard[f]:
            c = cases.setdefault((nk(it["text"]), nk(it["meant"])), {"text": it["text"], "places": [], "ordinary": False,
                                                                     "meant": it["meant"]})
            c["places"].append((f, it["cue"]))
            c.setdefault("by", {}).setdefault(it["text"], []).append((f, it["cue"]))
            c["ordinary"] = c["ordinary"] or it["ordinary"]
    for k, normal in mis_of.items():
        c = cases.setdefault((k, normal), {"text": forms[k]["texts"].most_common(1)[0][0], "places": [],
                                           "ordinary": False, "meant": normal})
        c["places"] += forms[k]["at"]
    now, whole = [], set()
    terms_kept = {nk(n["normal"]): n["normal"] for n in (table.normals if table else []) if n.get("only") is None}
    held = {(nk(n["term"]), nk(n["normal"])) for n in (table.normals if table else [])}
    for (k, right), c in sorted(cases.items(), key=lambda x: sorted(x[1]["places"])[:1]):
        facts["mishearings found"] += 1
        text = c["text"]
        case_only = False
        if letters_only(k) == letters_only(right):
            facts["of them wrong only in capitals or spacing"] += 1
            if k == right:
                # The row for the name matches this wording unless the row begins with a capital and
                # the wording does not ("nesa" for "NESA": a capital is what tells "Cross" from
                # "cross"). Where the row matches, it also writes the right capitals when the
                # transcript is normalised (step 3 of the build), so nothing more is needed here.
                there = [x for x in entries if nk(x["term"]) == k]
                if not there and k in forms:
                    t = forms[k]["texts"].most_common(1)[0][0]
                    there = [{"term": t, "any_case": not t[:1].isupper()}]
                by = c.get("by") or {text: c["places"]}
                missed = {t: pl for t, pl in by.items()
                          if there and not any(at.case_fits(x["term"], x["any_case"], t) for x in there)}
                if not missed:
                    continue
                text = sorted(missed)[0]               # as it is written where its row does not catch it
                c = dict(c, text=text, places=[pl for t in sorted(missed) for pl in missed[t]])
                case_only = True
                facts["of them without the capital their row must match (given a row of their own)"] += 1
        if stands_in(k, right):
            facts["of them a shorter form, not a mishearing (left out)"] += 1
            continue
        if alike(k, right) < ALIKE:
            facts["of them not alike enough to be a mishearing (left out)"] += 1
            continue
        places = sorted(set(c["places"]))
        rx = re.compile(r"(?<![\w@])%s(?![\w@])" % re.escape(text)) if case_only else \
            at.compile_terms([(text, not text[:1].isupper())])
        elsewhere = sum(1 for f, cues in texts.items() for cu in cues
                        if (f, cu["n"]) not in places and rx.search(cu["text"]))
        words = text.split()
        # limit 1: a wording that is also an ordinary word or name is changed only where it was found.
        # Four signs, any one of which is enough: the model said so; the same wording stands somewhere
        # the model did not call a mishearing; the table holds it as a name of its own; it is, or is
        # written elsewhere as, an ordinary word.
        if not elsewhere and not c["ordinary"]:
            whole.add(k)                               # everywhere it stands it is a mishearing: not a name of its own
        limited = c["ordinary"] or elsewhere > 0 or (k in kept and not case_only) or \
            all(w.casefold() in at.STOP for w in words) or (len(words) == 1 and lower_words[text.casefold()] > 0)
        only = at.format_only(places) if limited else ""
        e = kept.get(right)
        if e is None and right in terms_kept:          # a term the researcher keeps, with its normal form
            e = {"kind": "retained", "term": terms_kept[right], "normal": terms_kept[right], "repl": "",
                 "sheet": NORMAL_SHEET, "person": None}
        if e is not None:
            canon = e.get("normal") or (table.participants.get(e["person"], {}).get("canonical")
                                        if e["kind"] == "participant" else "") or e["term"]
            rid = row_id(text, canon)
            if (not case_only and k in kept and kept[k]["repl"] == e["repl"]) or (k, nk(canon)) in held or any(x["repl"] == e["repl"] and {(f.casefold(), n) for f, n in places}
                                             <= set(x["only"]) for x in table.limited().get(k, [])):
                facts["forms your table already holds"] += 1
                continue
            if rid in removed or rid in rejected:
                facts["removed by you before (not made again)"] += 1
                continue
            sheet = NORMAL_SHEET if e["kind"] == "retained" else e["sheet"] if e["kind"] == "other" else "Third parties"
            was = old.get(rid) or {}
            sub = "" if e["kind"] == "retained" else e["repl"]
            if at_once:
                # The unattended run: nobody is there to ask, so the row goes into the table now, marked
                # as the model's and not reviewed, within the three limits (this branch is limit 2: the
                # right form is one the table holds; `only` is limit 1; the export's wait is limit 3).
                now.append({"id": rid, "sheet": sheet, "term": text, "substitution": sub, "normal": canon,
                            "only": only, "form": FORM_MISHEARD, "source": SOURCE})
                facts["mishearings of a name your table holds, for the table at once"] += 1
                facts["of them limited to the cues where they were found"] += 1 if only else 0
                continue
            # Since 2.9.5 (Adam, 2026-12-08, after Governance: about a third of such rows were wrong) a
            # mishearing of a name the table holds is a suggestion like any other, beside the others for
            # that name. Nothing goes into the table until the researcher accepts it.
            rows.append({"id": rid, "term": text, "sheet": was.get("sheet") if was.get("edited") else sheet,
                         "substitution": was["substitution"] if was.get("edited") else sub,
                         "edited": bool(was.get("edited")), "where": where(places),
                         "why": "found by the model on this computer; a mishearing of \"%s\", which your table holds%s%s"
                                % (canon, "; also an ordinary word or name, so replaced only where it was found"
                                   if only else "", "" if sub else "; nothing replaces it: its right form is kept"),
                         "same_as": "t" + sha(nk(canon))[:8], "certain": True, "normal": canon, "only": only,
                         "kind": "mishearing"})
            facts["mishearings on the list, of a name your table holds"] += 1
            facts["of them limited to the cues where they were found"] += 1 if only else 0
        elif right in entity_of:
            same_as, sheet, sub, normal = entity_of[right]
            rid = row_id(text, normal or c["meant"])
            if rid in rejected:
                facts["rejected before (not offered again)"] += 1
                continue
            was = old.get(rid) or {}
            rows.append({"id": rid, "term": text, "sheet": was.get("sheet") if was.get("edited") else sheet,
                         "substitution": was["substitution"] if was.get("edited") else (text if sub is None else sub),
                         "edited": bool(was.get("edited")), "where": where(places),
                         "why": "found by the model on this computer; a mishearing of \"%s\"%s"
                                % (c["meant"], "; also an ordinary word or name, so replaced only where it was found"
                                   if only else ""),
                         "same_as": same_as, "certain": True, "normal": normal or c["meant"], "only": only,
                         "kind": "mishearing"})
            for r in rows:                             # the name it belongs with is listed with it
                if r["id"] != rid and entity_of.get(nk(r["term"]), ("",))[0] == same_as and not r["same_as"]:
                    r["same_as"] = same_as
            facts["mishearings on the list, with the new name they belong to"] += 1
    seen, uniq = set(), []
    for r in rows:
        if r["kind"] != "mishearing" and nk(r["term"]) in whole:
            facts["listed as a name, then found to be a mishearing of another (listed once, as that)"] += 1
            continue
        if r["id"] not in seen:
            seen.add(r["id"])
            uniq.append(r)
    listed = {nk(r["term"]) for r in uniq} | {nk(r["term"]) for r in now} | set(kept)
    facts["suggestions on the list"] = len(uniq)
    facts["listed by the scan and not by the model (still in the review workbook)"] = \
        len([s for s in scan if s not in listed])
    return uniq, now, facts


# --------------------------------------------------------------------------
# One run over a project
# --------------------------------------------------------------------------
def raw_files(prep):
    return sorted(f for f in os.listdir(prep.raw) if f.lower().endswith(".vtt")
                  and not f.lower().endswith("_anon.vtt") and not model.is_chat(f)) if os.path.isdir(prep.raw) else []


def known_names(at, table, found):
    """The names the second pass is given: the names the table holds (not the wordings it
    records as mishearings, and not contact details or dates), the normal forms the
    researcher has listed, and the names the first pass found."""
    nk, out, seen = at.norm_key, [], set()

    def add(name):
        name = " ".join(str(name or "").split())
        if len(name) >= 3 and nk(name) not in seen and not re.search(r"[\[\]@]", name) and not name.isdigit():
            seen.add(nk(name))
            out.append(name)
    if table:
        # In an order that does not depend on where a row stands on its sheet (2.9.24: the
        # table's sheets are kept in alphabetical order, and a row typed in Excel is out of
        # place until the table is next written): the sheets as they come, each by its
        # wording. The list is part of the question, so its order decides whether a
        # transcript read before is read again.
        def by_wording(text):
            s = " ".join(str(text or "").replace("\u2019", "'").split()).casefold()
            return s[4:] if s.startswith("the ") and len(s) > 4 else s
        place = {}
        for e in table.entries:
            place.setdefault(e["sheet"], len(place))
        for name in sorted((rec.get("canonical") or "" for rec in table.participants.values()), key=by_wording):
            add(name)
        own, named = [], []
        for e in table.entries:
            sheet = e["sheet"].strip().lower()
            if e["derived"] or e.get("only") is not None or sheet.startswith(("contact", "date", "role")):
                continue
            if e["kind"] in ("participant", "researcher") and not (
                    len(e["term"].split()) >= 2 and all(w[:1].isupper() for w in e["term"].split())
                    and not re.search(r"[._']", e["term"])):
                continue                               # a user name or a device's label is not a name to hear
            if e.get("normal") and nk(e["normal"]) != nk(e["term"]):
                named.append(e["normal"])              # a mishearing's row: its right form, after the rows
                continue                               # that are names themselves, so that a row added for
            own.append((place[e["sheet"]], by_wording(e["term"]), e["term"]))   # a mishearing moves nothing
        for _p, _k, term in sorted(own):
            add(term)
        for name in sorted(named, key=by_wording):
            add(name)
        for n in sorted(table.normals, key=lambda n: by_wording(n["normal"])):
            add(n["normal"])
    for items in found.values():
        for it in items:
            if it["kind"] in ("person", "organisation", "place", "programme") and it["cues"]:
                add(it["normal_form"] if it["normal_form"] and any(
                    nk(it["normal_form"]) == nk(o["text"]) for o in items) else it["text"])
    return out[:MAX_KNOWN]


def scan_terms(at, review):
    """What the scan listed, as the table compares terms. Empty where there is no workbook."""
    try:
        return at.review_terms(review)
    except Exception:
        return set()


def run(prep, config=None, say=None, stop=None, first_third=1, budget=PIECE_WORDS, pause=10):
    """Read every raw transcript with the model on this computer, put its suggestions on
    the list and its mishearings of names the table holds into the table. Returns counts
    only. `say(done, of, what)` is told how far it has got; `stop()` true ends it between
    questions, keeping what has been read."""
    say = say or (lambda *a: None)
    config = config or localmodel.Config()
    state = localmodel.ready(config)                   # Refused, in plain words, unless it may be given real wording
    server = config.server(timeout=1800)
    at = prep._pipeline()
    locked = prep.locked
    d = folder(locked)
    files = raw_files(prep)
    if not files:
        raise model.ModelError("There are no Zoom .vtt transcripts in the locked store's 'raw' folder yet.")
    reader = Reader(server, budget, pause, stop, at)
    t0 = time.time()
    facts = Counter()
    texts, found, misheard = {}, {}, {}
    stamp = "%s|%s" % (state["model_file"], budget)
    stopped = False
    with awake():
        try:
            for i, f in enumerate(files):
                say(i, 2 * len(files), "finding")
                path = os.path.join(prep.raw, f)
                texts[f] = at.read_vtt(path)
                sig = sha("%s|%s|%s" % (localmodel.sha256_of(path), FIND, stamp))
                kept = _json(os.path.join(d, "read", f + ".find.json"), {})
                if kept.get("sig") == sig:
                    found[f] = kept["items"]
                    facts["transcripts read before (not read again)"] += 1
                else:
                    found[f] = reader.find(texts[f])
                    _save(os.path.join(d, "read", f + ".find.json"), {"sig": sig, "items": found[f]})
            table = prep.table_object()
            known = known_names(at, table, found)
            second = Counter()                         # counted apart: the first pass counts its own reading
            for i, f in enumerate(files):
                say(len(files) + i, 2 * len(files), "mishearings")
                misheard[f] = read_mishearings(reader, at, os.path.join(prep.raw, f), f, texts[f], known,
                                               stamp, d, second)
            for k, v in second.items():
                if k != "transcripts read before (not read again)":
                    facts["mishearings: " + k] += v
        except Stopped:
            stopped = True
    facts.update(reader.facts)
    facts["transcripts"] = len(files)
    rec = record(locked)
    if not stopped:
        table = prep.table_object()
        old = {r["id"]: r for r in _json(suggestions_path(locked), {}).get("rows", []) if isinstance(r, dict)}
        rows, now, more = work_out(at, table, texts, found, misheard, old, set(rec["rejected"]), set(rec["removed"]),
                                   scan_terms(at, prep.review), first_third)
        facts.update(more)
        _save(suggestions_path(locked), {"_about": "IDENTIFIABLE: real names. Suggestions of the language model on "
                                                   "this computer, waiting for the researcher. Never open with an AI.",
                                         "made": model.now(), "rows": rows})
        prep.n_unreviewed()
    facts["seconds"] = int(time.time() - t0)
    counts = {k: int(v) for k, v in facts.items()}
    rec["runs"].append({"when": model.now(), "stopped": stopped, "model file": state["model_file"],
                        "chosen in Phase 0": state["chosen"], "context": state["context"], "build": state["build"],
                        "find prompt": FIND, "mishear prompt": MISHEAR, "seed": localmodel.SEED, "temperature": 0,
                        "piece words": budget, "counts": counts})
    save_record(locked, rec)
    return {"ok": not stopped, "stopped": stopped, "counts": counts}


def mishear_pass(prep, config=None, say=None, stop=None, budget=PIECE_WORDS, pause=10):
    """The second pass alone, for the unattended run (docs/DESIGN-history.md section 16, "Step 6 as
    built"): every raw transcript is read once more for mishearings of the names the table
    holds, as the researcher settled it, and each one found is written into the table as a
    row marked as the model's and not reviewed, within the three limits. The table is then
    what tidying and the twins are made from; the export for outside coding waits on the
    researcher's review of these rows, and the site does not.

    Only names the table holds are asked about: a name still on the list is not in the
    table, so nothing could be applied for it. A row the researcher removed or rejected
    before is not made again. What the model returned for a transcript is kept, so a run
    that was stopped takes up where it left off. Returns counts only. Raises Stopped, or
    localmodel.Refused if the server stops answering (what was read is kept)."""
    say = say or (lambda *a: None)
    config = config or localmodel.Config()
    state = localmodel.ready(config)                   # Refused, in plain words, unless it may be given real wording
    server = config.server(timeout=1800)
    at = prep._pipeline()
    locked = prep.locked
    d = folder(locked)
    files = raw_files(prep)
    if not files:
        raise model.ModelError("There are no Zoom .vtt transcripts in the locked store's 'raw' folder yet.")
    table = prep.table_object()
    if table is None:
        raise model.ModelError("There is no Anonymisation Table yet: build it in step 3 first.")
    reader = Reader(server, budget, pause, stop, at)
    facts, t0 = Counter(), time.time()
    known = known_names(at, table, {})
    facts["names of your table the model was given"] = len(known)
    stamp = "%s|%s" % (state["model_file"], budget)
    texts, misheard = {}, {}
    with awake():
        for i, f in enumerate(files):
            say(i, len(files), "mishearings")
            path = os.path.join(prep.raw, f)
            texts[f] = at.read_vtt(path)
            misheard[f] = read_mishearings(reader, at, path, f, texts[f], known, stamp, d, facts)
    facts.update(reader.facts)
    facts["transcripts"] = len(files)
    rec = record(locked)
    _rows, now, more = work_out(at, table, texts, {}, misheard, {}, set(rec["rejected"]), set(rec["removed"]),
                                at_once=True)
    for k in ("suggestions on the list", "listed by the scan and not by the model (still in the review workbook)"):
        more.pop(k, None)
    facts.update(more)
    if now:
        r = prep.add_many([{k: x[k] for k in ("sheet", "term", "substitution", "normal", "only", "form", "source")}
                           for x in now])
        if not r.get("ok"):
            raise model.ModelError("The rows the model made could not be written into your table. Close the "
                                   "table in Excel if it is open, and run again.")
        for k, v in r["counts"].items():
            facts["into your table: " + k] = v
        waiting = {x["id"] for x in now}               # a row that is in the table now is no longer a suggestion
        if any(isinstance(x, dict) and x.get("id") in waiting for x in _json(suggestions_path(locked), {}).get("rows", [])):
            _change(locked, lambda r: None if r.get("id") in waiting else r)
    facts[model.UNREVIEWED_COUNT] = prep.n_unreviewed()
    facts["seconds"] = int(time.time() - t0)
    counts = {k: int(v) for k, v in facts.items()}
    rec = record(locked)
    rec["runs"].append({"when": model.now(), "stopped": False, "pass": "mishearings, in the unattended run",
                        "model file": state["model_file"], "chosen in Phase 0": state["chosen"],
                        "context": state["context"], "build": state["build"], "mishear prompt": MISHEAR,
                        "seed": localmodel.SEED, "temperature": 0, "piece words": budget, "counts": counts})
    save_record(locked, rec)
    return {"ok": True, "counts": counts}


# --------------------------------------------------------------------------
# The list, as step 2 shows it (for the researcher's own screen)
# --------------------------------------------------------------------------
def rows(locked):
    """The waiting rows, as the list of step 3 shows them (qualcite.suggestions_view)."""
    if not locked:
        return []
    rec = record(locked)
    out = []
    for r in _json(suggestions_path(locked), {}).get("rows", []):
        if not isinstance(r, dict) or not r.get("id") or r["id"] in rec["rejected"]:
            continue
        out.append({"id": r["id"], "term": r.get("term", ""), "sheet": r.get("sheet") or "",
                    "substitution": r.get("substitution") or "", "where": r.get("where", ""),
                    "why": r.get("why", ""), "same_as": ("m:" + r["same_as"]) if r.get("same_as") else "",
                    "certain": bool(r.get("certain")), "origin": "local", "normal": r.get("normal") or "",
                    "only": r.get("only") or ""})
    return out


def _change(locked, fn):
    path = suggestions_path(locked)
    d = _json(path, {})
    d["rows"] = [r for r in (fn(r) for r in d.get("rows", []) if isinstance(r, dict)) if r is not None]
    _save(path, d)


def drop(locked, rid):
    _change(locked, lambda r: None if r.get("id") == rid else r)


def reject(locked, rid):
    rec = record(locked)
    if rid not in rec["rejected"]:
        rec["rejected"].append(rid)
    save_record(locked, rec)
    drop(locked, rid)


def accepted(locked, rid):
    rec = record(locked)
    rec["accepted"] = int(rec.get("accepted", 0)) + 1
    save_record(locked, rec)
    drop(locked, rid)


UNDO = 3                                           # how many removes can be taken back


def removed(locked, term, normal, row=None):
    """A row the model put into the table was taken out by the researcher: it is not made
    again. `row` (sheet, term, substitution, normal, only) is kept so that the last few
    removes can be undone."""
    rec = record(locked)
    if row_id(term, normal) not in rec["removed"]:
        rec["removed"].append(row_id(term, normal))
    if row:
        rec["undo"] = ([u for u in rec["undo"] if u.get("id") != row.get("id")] + [row])[-UNDO:]
    save_record(locked, rec)


def undo_list(locked):
    """The last removes, newest first. IDENTIFIABLE: for the researcher's own screen."""
    return list(reversed(record(locked)["undo"])) if locked else []


def undone(locked, rid):
    """The row is back in the table: forget that it was removed."""
    rec = record(locked)
    rec["undo"] = [u for u in rec["undo"] if u.get("id") != rid]
    rec["removed"] = [x for x in rec["removed"] if x != rid]
    save_record(locked, rec)


def in_context(cues, i, start, end, room=320):
    """The sentence a wording stands in: (before, the wording, after). Zoom breaks a
    sentence across cues, so the cue before and the cue after are joined on first; then
    the text is cut at the nearest sentence ends, and at `room` characters either side."""
    before = (cues[i - 1]["text"] + " " if i > 0 else "") + cues[i]["text"][:start]
    after = cues[i]["text"][end:] + (" " + cues[i + 1]["text"] if i + 1 < len(cues) else "")
    cut = max(before.rfind(". "), before.rfind("? "), before.rfind("! "))
    before = before[cut + 2:] if cut >= 0 else before
    ends = [k for k in (after.find(". "), after.find("? "), after.find("! ")) if k >= 0]
    after = after[:min(ends) + 1] if ends else after
    return ("\u2026" + before[-room:] if len(before) > room else before,
            cues[i]["text"][start:end], after[:room] + "\u2026" if len(after) > room else after)


def edit(locked, rid, substitution, group=False):
    """Change the replacement of one waiting row, or of every row of the same person or
    thing. Returns (rows changed, as they were; others of the same group left different)."""
    now = {r["id"]: r for r in rows(locked)}
    if rid not in now:
        raise ValueError("That suggestion is no longer in the file, or on the list. Reload the page.")
    key = now[rid]["same_as"]
    changed, others = [], [0]

    def fn(r):
        same = bool(key) and ("m:" + str(r.get("same_as") or "")) == key and r.get("id") != rid
        if r.get("id") == rid or (group and same):
            if (r.get("substitution") or "") != substitution:
                changed.append(dict(now.get(r["id"], r)))
                r.setdefault("suggested", r.get("substitution") or "")
                r["substitution"], r["edited"] = substitution, True
        elif same and (r.get("substitution") or "") != substitution:
            others[0] += 1
        return r
    _change(locked, fn)
    return changed, others[0]


# -- the last few decisions on the list, which can be taken back (Adam, 2026-12-08)
def stored_row(locked, rid):
    """A waiting row exactly as it is kept, or None."""
    return next((dict(r) for r in _json(suggestions_path(locked), {}).get("rows", [])
                 if isinstance(r, dict) and r.get("id") == rid), None)


def note_decision(locked, rid, action, row, sheet="", substitution=""):
    """Keep what is needed to take the last few decisions back: the row as it was, and for
    an accepted row where it went in the table."""
    rec = record(locked)
    rec["undo_list"] = ([u for u in rec["undo_list"] if u.get("id") != rid] +
                        [{"id": rid, "action": action, "row": row, "sheet": sheet, "substitution": substitution}])[-UNDO:]
    save_record(locked, rec)


def decisions(locked):
    """The decisions that can be taken back, newest first. IDENTIFIABLE: for the researcher's own screen."""
    return [{"id": u["id"], "action": u["action"], "term": (u.get("row") or {}).get("term", "")}
            for u in reversed(record(locked)["undo_list"])] if locked else []


def decision(locked, rid):
    return next((u for u in record(locked)["undo_list"] if u.get("id") == rid), None)


def put_back(locked, rid):
    """The row returns to the list as it was, first on it; the decision is forgotten."""
    rec = record(locked)
    u = next((x for x in rec["undo_list"] if x.get("id") == rid), None)
    if u is None:
        return
    rec["undo_list"] = [x for x in rec["undo_list"] if x.get("id") != rid]
    rec["rejected"] = [x for x in rec["rejected"] if x != rid]
    if u["action"] == "accepted":
        rec["accepted"] = max(0, int(rec.get("accepted", 0)) - 1)
    save_record(locked, rec)
    path = suggestions_path(locked)
    d = _json(path, {})
    d["rows"] = [u["row"]] + [r for r in d.get("rows", []) if isinstance(r, dict) and r.get("id") != rid]
    _save(path, d)


def last_run(locked):
    """Facts about the last run, and nothing from a transcript."""
    runs = record(locked)["runs"] if locked else []
    return runs[-1] if runs else None
