#!/usr/bin/env python3
"""edits.py - a turn corrected on the site, beside its recording
(docs/DESIGN-history.md section 15, "Editing a turn"). Run on the researcher's
computer; no AI takes part.

On an interview's page the researcher corrects a turn from what is seen and
heard. Two things are kept:

    <locked>/edits/<source id>.json     IDENTIFIABLE: the wording as typed, turn by
                                        turn, with real names. Shown on the site at once.
    <root>/work/edits/<source id>.json  anonymised: the turn as it was built and the
                                        turn as corrected (sources.py keeps this one)

HOW A CORRECTION CROSSES THE LOCK. Only through the table. The typed turn is
given to the same function step 3 uses (anonymise_vtt.anonymise_cues), as one
more cue of its own transcript, and what that function writes replaces the
turn's text in the project. Because every difference between the typed turn
and its anonymised form is a known replacement, the map between the two is
exact, as it is for a restored turn (restore.Map).

WHAT IS HELD. If the typed turn brings in a capitalised word (or an e-mail
address, web address or phone number) that the table does not hold and that
is not already in the interview's anonymised text, nothing crosses: the
correction stays in the locked store, the page says so, and step 2 of the
Workflow lists the word for a decision. Replace: a row goes into the table
and the correction crosses with the word replaced. Keep: the word is an
ordinary one and may cross as it is. Ignore: the correction stays on the
site only. This catches capitalised words; a name typed without its capital
is not caught, as it is not caught anywhere else in Qualcite.

CODINGS in a corrected turn are placed again by their words. One that cannot
be placed is removed and listed (backups/lost-codings-*.json, and on the
page); codings outside the turn keep their exact words.

AFTER STEP 3 IS RUN AGAIN every correction is put through the table again
(recross), so a term added to the table since is replaced in corrections too.

Nothing here prints or returns identifiable text to a caller on the
anonymised side. Standard library only; the table is read by app/pipeline.
"""
import hashlib
import os
import re
import sys

sys.dont_write_bytecode = True

import model                                        # noqa: E402
import restore                                      # noqa: E402
import sources                                      # noqa: E402
from model import ModelError                        # noqa: E402
from text import BAD_XML, TRAIL, Carry, parse_turns  # noqa: E402

FOLDER = "edits"                                    # in the locked store
KEPT = "_kept-words.json"                           # in it: words the researcher said may cross as they are
LIMIT = 20000                                       # characters in one turn
FORM = "From a correction on the site"              # what a row added to the table says of itself
WORD_RX = re.compile(r"[^\W\d_][\w\u2019'-]*")
MARK_RX = re.compile(r"\[[^\]\n]{1,80}\]")
ABOUT = ("IDENTIFIABLE: real names. Turns of this interview as the researcher corrected them on the site. "
         "Keep in the locked store; never share; never open with an AI.")
_TURNS = {}                                         # the table, read once for each time it changes


def sha(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# The record in the locked store
# --------------------------------------------------------------------------
def path_of(locked, sid):
    return os.path.join(locked, FOLDER, sid + ".json")


def load(locked, sid):
    try:
        d = model.read_json(path_of(locked, sid))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict) or not isinstance(d.get("turns"), dict):
        d = {"turns": {}}
    return d


def save(locked, sid, d):
    d = dict(d, _about=ABOUT, source=sid)
    model.write_json(path_of(locked, sid), d)


def kept_words(locked):
    try:
        d = model.read_json(os.path.join(locked, FOLDER, KEPT))
        return [w for w in d.get("words", []) if isinstance(w, str)]
    except (OSError, ValueError, AttributeError):
        return []


def stamp(locked):
    """One number for the corrections as they are now."""
    folder = os.path.join(locked or "", FOLDER)
    h = hashlib.sha1()
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".json") and n != KEPT)
    except OSError:
        return ""
    for name in names:
        try:
            with open(os.path.join(folder, name), "rb") as f:
                h.update(name.encode("utf-8") + b"\0" + hashlib.sha1(f.read()).digest())
        except OSError:
            pass
    return h.hexdigest() if names else ""


# --------------------------------------------------------------------------
# What the site builder asks for
# --------------------------------------------------------------------------
class Reader:
    """What restore.picture asks for each interview: {turn's time: {"text", "pieces",
    "state"}} for the turns shown in the researcher's own wording. A correction made
    to a wording the project no longer has is not shown; `aside` remembers it."""

    def __init__(self, study, locked):
        self.study, self.locked, self.aside = study, locked, {}

    def __call__(self, sid, text):
        turns = load(self.locked, sid)["turns"]
        if not turns:
            return None
        out, aside = {}, {}
        at = {}
        for t in parse_turns(text):
            at.setdefault(t["tsf"], []).append(t)
        for time, e in turns.items():
            ts = at.get(time) or []
            body = text[ts[0]["body"]:ts[0]["end"]] if len(ts) == 1 else None
            if body is None:
                aside[time] = e.get("state") or ""
            elif e.get("state") == "crossed" and sha(body) == e.get("anon"):
                out[time] = {"text": e["text"], "pieces": [tuple(p) for p in e["pieces"]], "state": "crossed"}
            elif e.get("state") in ("held", "ignored") and sha(body) == e.get("base"):
                # nothing has crossed: the whole turn stands for the whole turn
                out[time] = {"text": e["text"], "pieces": [(0, len(body), 0, len(e["text"]), False)],
                             "state": e["state"]}
            else:
                aside[time] = e.get("state") or ""
        self.aside[sid] = aside
        return out


def reader(study, locked):
    return Reader(study, locked)


# --------------------------------------------------------------------------
# The table, and one interview's place in it
# --------------------------------------------------------------------------
def pipeline():
    if model.PIPE not in sys.path:
        sys.path.insert(0, model.PIPE)
    import anonymise_vtt
    return anonymise_vtt


def table_of(study, locked):
    """The table, ready to anonymise a turn as step 3 does."""
    table = os.path.join(locked, model.TABLE_NAME)
    if not os.path.isfile(table):
        raise ModelError("A correction is anonymised with your Anonymisation Table before it reaches the project, "
                         "and the table is not in the locked store. Build it in Qualcite (step 3).")
    st = os.stat(table)
    key = (st.st_mtime_ns, st.st_size, tuple(study.p.group_codes()))
    hit = _TURNS.get(table)
    if hit and hit[0] == key:
        return hit[1]
    try:
        turns = pipeline().Turns(table, study.p.group_codes())
    except (ImportError, SystemExit):
        raise ModelError("Correcting a turn needs the Python package openpyxl, which reads your table. "
                         "Double-click Install-pipeline-requirements.cmd in the tools folder inside the Qualcite "
                         "folder, then try again.")
    _TURNS[table] = (key, turns)
    return turns


def ready(study, locked):
    """'' if a turn can be corrected on this computer now, else why not."""
    try:
        table_of(study, locked)
    except ModelError as err:
        return str(err)
    return ""


def through_table(study, locked, typed):
    """Words typed on the site that are kept in the project file, and so in the folder an AI
    may be given: a code's name or description, a coding's note (6.4.0). They go through the
    table as a corrected turn does, by the same function step 3 uses, and what the table
    writes is what is kept. Returns (the words to keep, how many replacements were made).
    ModelError where the table cannot be read: nothing typed is kept unanonymised.
    Only what the table holds is replaced. A name it does not hold passes, and a word with a
    capital is not held back here: the names of codes are full of them."""
    typed = str(typed or "")
    if not typed.strip():
        return typed, 0
    got = table_of(study, locked).turn((), "", "", "", typed)
    if got is None:                                  # no speaker was given, so no label can be uncovered
        raise ModelError("Those words could not be put through your table. Nothing has been changed.")
    return got["text"], len(got["subs"])


def sweep(study, locked):
    """Before an export for an outside AI: every code's name and description and every coding's
    note, through the table (6.4.0). What was typed before 6.4.0 was kept as typed; and a name
    added to the table since is replaced here too. Where anything changes, the codebook and
    the notes as they were are kept first, in the locked store (they hold what was replaced).
    Returns how many were changed. ValueError where two codes in one place would be left
    with one name: the researcher merges or renames them."""
    seen, changes = {}, []

    def through(v):
        if v not in seen:
            seen[v] = through_table(study, locked, v)
        return seen[v]
    for items, keys in ((study.codes, ("name", "description")), (study.codings, ("note", ))):
        for c in items:
            for k in keys:
                v = c.get(k)
                if isinstance(v, str) and v.strip():
                    new, n = through(v)
                    if n and new != v and (k != "name" or new.strip()):
                        changes.append((c, k, new))
    if not changes:
        return 0
    renamed = {id(c): new for c, k, new in changes if k == "name"}
    names = {}
    for c in study.codes:
        key = (c.get("parent") or None, renamed.get(id(c), c.get("name") or "").strip().lower())
        other = names.get(key)
        if other is not None and (id(c) in renamed or id(other) in renamed):
            raise ValueError("Not written. With the names your table holds replaced, two codes in the same place "
                             "would both be called \"%s\". On the site's Codebook page, merge one into the other "
                             "or rename one, then try again." % renamed.get(id(c), renamed.get(id(other), "")).strip())
        names[key] = c
    model.write_json(os.path.join(locked, "backups", "codebook-before-names-replaced-%s.json" % sources.stamp()),
                     {"_about": "IDENTIFIABLE: may hold real names. The codebook and the codings' notes as they were "
                                "before the names your table holds were replaced in them for an AI export. Keep in "
                                "the locked store; never share; never open with an AI.",
                      "made": model.now(), "codebook": study.codes,
                      "notes": [{"id": c.get("id"), "note": c.get("note")} for c in study.codings if c.get("note")]})
    for c, k, new in changes:
        c[k] = new
    study.save()
    return len(changes)


class Place:
    """One turn of one interview, as the project has it now and as it was spoken."""

    def __init__(self, study, locked, sid, time):
        src = study.source(sid)
        text = study.text(src) if src else None
        if text is None:
            raise KeyError("No such interview")
        ts = [t for t in parse_turns(text) if t["tsf"] == time]
        if not ts:
            raise ValueError("That turn is not in the interview as the project has it now. Reload the page.")
        if len(ts) > 1:
            raise ValueError("Two turns of this interview carry the same time, so Qualcite cannot tell which "
                             "one a correction belongs to. This turn cannot be corrected here.")
        self.twin = restore.twin_of(src, locked)       # since 2.9.14: a source built from its twin
        cues, rec_cues, rows = ([], [], None) if self.twin else restore.parts(study, src, text, locked)
        if rec_cues is None:
            raise ModelError("This interview was anonymised before Qualcite 2 and has no record of what was "
                             "replaced. Start the run in Qualcite (step 4) once, then correct the turn.")
        self.study, self.locked, self.src, self.text, self.t, self.time = study, locked, src, text, ts[0], time
        self.body = text[ts[0]["body"]:ts[0]["end"]]
        if self.twin:
            self.first = self.last = 0
            self.rec, self.labels, self.speaker = None, self.twin.labels, self.twin.speaker(time)
        else:
            turns = parse_turns(text)
            ranges = restore.cue_ranges(turns, cues, rows)
            self.first, self.last = ranges[[t["start"] for t in turns].index(ts[0]["start"])]
            self.rec = restore.Record(rec_cues, cues)
            self.labels = sorted({c.get("speaker") or "" for c in rec_cues} - {""})
            self.speaker = self.rec.speaker(self.first) if self.last >= self.first else ""
        self.code = ""
        try:
            raw = model.read_json(os.path.join(locked, "audit", "manifest.json")).get(src["file"], {}).get("raw", "")
            self.code = pipeline().participant_code_from_filename(str(raw).replace("\\", "/"))
        except (OSError, ValueError, AttributeError):
            pass

    def spoken(self, body):
        """An anonymised wording of this turn with the spoken wording put back."""
        if self.twin:
            return self.twin.body(self.time, body)[0]
        if self.last < self.first:
            return body
        return self.rec.body(body, self.first, self.last)[0]

    def row(self):
        """The row of the twin this turn is, for a source built from its twin."""
        return (self.twin.rows.get(self.time) or {}) if self.twin else {}

    def base(self):
        """The turn as it was built into the project, before any correction."""
        was = self.row().get("tidied")
        if isinstance(was, dict) and self.row().get("anon") == self.body:
            return was.get("anon") or ""              # the tidied wording the correction took the place of
        c = sources.corrections(self.study, self.src)["turns"].get(self.time)
        return c["was"] if c and c.get("now") == self.body else self.body


def tidy(typed):
    """What was typed, as one paragraph."""
    typed = BAD_XML.sub("", str(typed or "").replace("\u00a0", " "))
    typed = " ".join(typed.split())
    if not typed:
        raise ValueError("A turn cannot be left empty. To take a correction back, use 'Back to the wording before "
                         "any correction'.")
    if len(typed) > LIMIT:
        raise ValueError("That is too long for one turn (the limit is %d characters)." % LIMIT)
    return typed


def pieces_of(anon, subs):
    """The map between an anonymised turn and what was typed, from what was replaced."""
    out, a, r = [], 0, 0
    for pos, found, written in sorted(subs, key=lambda s: s[0]):
        if pos > a:
            out.append((a, pos, r, r + pos - a, True))
            r += pos - a
        out.append((pos, pos + len(written), r, r + len(found), False))
        r += len(found)
        a = pos + len(written)
    out.append((a, len(anon), r, r + len(anon) - a, True))
    return [p for p in out if p[1] > p[0] or p[3] > p[2]]


def new_words(anon, subs, passed, interview, kept, others=""):
    """The capitalised words, and contact details, of an anonymised turn that the table
    did not replace, does not hold, and that are not in the interview's anonymised
    text already. Words side by side are one phrase. In the order met, each once.
    A word that starts a sentence passes if it is used without its capital somewhere
    in the project's anonymised texts (`interview` and `others`)."""
    pipeline()
    import anon_table
    chars = list(anon)
    for pos, _found, written in subs:                # what the table wrote is not new
        chars[pos:pos + len(written)] = " " * len(written)
    left = "".join(chars)
    left = MARK_RX.sub(lambda m: " " * len(m.group(0)), left)

    def bare(w):
        return re.sub(r"['\u2019]s?$", "", w.rstrip("-"))
    known = {bare(m.group(0)) for m in WORD_RX.finditer(interview)}
    low = {w.lower() for w in known} | {bare(m.group(0)) for m in WORD_RX.finditer(others) if m.group(0)[0].islower()}
    ok = set(kept) | {bare(m.group(0)) for p in passed for m in WORD_RX.finditer(p)}
    out, phrases = [], []
    for rx in (anon_table.EMAIL_RE, anon_table.URL_RE, anon_table.PHONE_RE):
        for m in rx.finditer(left):
            if m.group(0) not in interview and m.group(0) not in kept:
                out.append(m.group(0))
            left = left[:m.start()] + " " * len(m.group(0)) + left[m.end():]
    last_end, run = None, None                       # capitalised words side by side are one phrase
    for m in WORD_RX.finditer(left):
        w = bare(m.group(0))
        new = bool(w) and w[0].isupper() and w != "I" and w[:2] not in ("I'", "I\u2019") \
            and w not in known and w not in ok and w.lower() not in anon_table.STOP
        if new:
            before = left[:m.start()].rstrip()
            if (before == "" or before[-1] in ".?!:\"'\u201c\u2018(") and w.lower() in low:
                new = False                          # an ordinary word of these interviews, starting a sentence
        if new and run is not None and last_end is not None and left[last_end:m.start()] == " ":
            run.append(w)
        elif new:
            run = [w]
            phrases.append(run)
        else:
            run = None
        last_end = m.start() + len(w)
    for run in phrases:
        phrase = " ".join(run)
        if phrase not in out:
            out.append(phrase)
    return out


# --------------------------------------------------------------------------
# Writing a turn into the project, with its codings
# --------------------------------------------------------------------------
def put(study, src, text, t, new_body):
    """Replace one turn's words in the project's text and place its codings again.
    Returns (codings kept in the turn, codings that could not be placed)."""
    b0, b1 = t["body"], t["end"]
    old = text[b0:b1]
    if new_body == old:
        return 0, []
    delta = len(new_body) - len(old)
    head = 0
    while head < min(len(old), len(new_body)) and old[head] == new_body[head]:
        head += 1
    tail = 0
    while tail < min(len(old), len(new_body)) - head and old[-1 - tail] == new_body[-1 - tail]:
        tail += 1
    local = Carry(old, new_body)

    def move(pos, is_end):
        if pos <= b0:
            return pos
        if pos >= b1:
            return pos + delta
        q = pos - b0
        if q <= head:
            return pos
        if q >= len(old) - tail:
            return pos + delta
        was_q, q = q, local.map(q, is_end)
        if q is None:
            return None
        if is_end and old[was_q - 1] not in TRAIL:   # Carry takes in closing punctuation; a passage
            while q > 0 and new_body[q - 1] in TRAIL:  # that did not end on any does not gain it
                q -= 1
        return b0 + q
    kept, lost, keep = 0, [], []
    for c in study.codings:
        if c["source"] != src["id"] or c["end"] <= b0 or c["start"] >= b1:
            if c["source"] == src["id"] and c["start"] >= b1:
                c["start"], c["end"] = c["start"] + delta, c["end"] + delta
            keep.append(c)
            continue
        s, e = move(c["start"], False), move(c["end"], True)
        if s is None or e is None or e <= s:
            lost.append({"id": c["id"], "code": study.code_path(c["code"]), "user": c.get("user") or "",
                         "note": c.get("note", ""), "start": c["start"], "end": c["end"],
                         "text": text[c["start"]:c["end"]]})
        else:
            c["start"], c["end"] = s, e
            keep.append(c)
            kept += 1
    study.d["codings"] = keep
    new = text[:b0] + new_body + text[b1:]
    model.write_text(study.text_path(src), new)
    study._texts.clear()
    if lost:
        model.write_json(study.p.path("backups", "lost-codings-%s-%s.json" % (sources.stamp(), src["id"][:8])),
                         {"source": src["name"], "_about": "Codings that could not be placed on the corrected "
                          "wording of a turn of this transcript. The passages are anonymised text.",
                          "codings": [{k: v for k, v in x.items() if k not in ("id", "start", "end")} for x in lost]})
    study.save()
    return kept, lost


def cross(study, locked, sid, time, typed, by="", was_state=""):
    """Take one typed turn to the table and, if nothing in it is new, into the project.
    Returns {"state": "crossed" | "held", "words", "kept", "lost"}."""
    pl = Place(study, locked, sid, time)
    got = table_of(study, locked).turn(pl.labels, pl.code, pl.speaker, time, typed)
    if got is None:
        raise ModelError("A speaker in this interview is no longer covered by your table, so the correction "
                         "cannot be anonymised. Start the run in Qualcite (step 4) and follow what it says.")
    anon, pieces = got["text"], pieces_of(got["text"], got["subs"])
    rebuilt, subs = [], sorted(got["subs"], key=lambda s: s[0])
    k = 0
    for a0, a1, _r0, _r1, same in pieces:
        if same:
            rebuilt.append(anon[a0:a1])
        else:
            rebuilt.append(subs[k][1])
            k += 1
    if "".join(rebuilt) != typed:                    # the map must be exact, or nothing crosses
        raise ModelError("The correction could not be matched to its anonymised form. Nothing has been changed.")
    d = load(locked, sid)
    old = d["turns"].get(time) or {}
    entry = {"text": typed, "when": model.now(), "by": by, "cue": pl.row().get("cue"), "last": pl.row().get("last"),
             "history": (old.get("history") or []) + ([{"text": old["text"], "when": old.get("when")}]
                                                      if old.get("text") and old["text"] != typed else [])}
    others = "\n".join(study.text(x) or "" for x in study.sources if x["id"] != sid)
    words = new_words(anon, got["subs"], got["passed"], pl.text, kept_words(locked), others)
    if words:
        entry.update(state="ignored" if was_state == "ignored" else "held", words=words, base=sha(pl.body))
        d["turns"][time] = entry
        save(locked, sid, d)
        return {"state": entry["state"], "words": words, "kept": 0, "lost": []}
    base = pl.base()
    kept, lost = put(study, pl.src, pl.text, pl.t, anon)
    if pl.twin:                                      # since step 8: the correction takes the turn's place in
        import twin as _twin                         # its twin, so it is there when the project is built again
        _twin.set_row(study, locked, pl.src, time, typed, anon, got["subs"])
        sources.set_correction(study, pl.src, time, base, base)
    else:
        sources.set_correction(study, pl.src, time, base, anon)
    entry.update(state="crossed", anon=sha(anon), pieces=pieces)
    d["turns"][time] = entry
    save(locked, sid, d)
    return {"state": "crossed", "words": [], "kept": kept, "lost": lost}


def correct(study, locked, sid, time, typed, by=""):
    """A turn corrected on the site. The wording as typed is kept in the locked store
    whatever happens next."""
    typed = tidy(typed)
    pl = Place(study, locked, sid, time)
    if typed == pl.spoken(pl.base()):
        return undo(study, locked, sid, time)        # typed back to what it was
    return cross(study, locked, sid, time, typed, by)


def undo(study, locked, sid, time):
    """Back to the wording before any correction, on the site and in the project."""
    pl = Place(study, locked, sid, time)
    base = pl.base()
    kept, lost = put(study, pl.src, pl.text, pl.t, base)
    if pl.twin:
        import twin as _twin
        _twin.set_row(study, locked, pl.src, time)
    sources.set_correction(study, pl.src, time, base, base)
    d = load(locked, sid)
    old = d["turns"].pop(time, None)
    if old:
        d.setdefault("undone", []).append({"time": time, "text": old.get("text"), "when": model.now()})
    save(locked, sid, d)
    return {"state": "", "words": [], "kept": kept, "lost": lost}


def info(study, locked, sid, time):
    """For the page's editor: where a turn's correction stands. IDENTIFIABLE."""
    e = load(locked, sid)["turns"].get(time) or {}
    src = study.source(sid)
    text = study.text(src) if src else None
    if text is None:
        raise KeyError("No such interview")
    shown = Reader(study, locked)(sid, text) or {}
    out = {"state": "", "words": [], "earlier": "", "original": ""}
    if time in shown:
        out.update(state=shown[time]["state"], words=e.get("words") or [])
        try:
            pl = Place(study, locked, sid, time)
            out["original"] = pl.spoken(pl.base())
        except (ModelError, ValueError, KeyError):
            pass
    elif e:
        out.update(state="aside", earlier=e.get("text") or "")
    return out


# --------------------------------------------------------------------------
# Step 2 of the Workflow: what is held, and what the researcher decides
# --------------------------------------------------------------------------
def held(study, locked):
    """The words that hold a correction back, one row each. IDENTIFIABLE: for the
    researcher's own screen; never written to the project folder."""
    rows = []
    for src in study.sources:
        text = study.text(src)
        if text is None or not os.path.isfile(path_of(locked, src["id"])):
            continue
        shown = Reader(study, locked)(src["id"], text) or {}
        turns = load(locked, src["id"])["turns"]
        for time in sorted(shown):
            if shown[time]["state"] != "held":
                continue
            for w in turns[time].get("words") or []:
                rows.append({"id": "%s|%s|%s" % (src["id"], time, w), "source": src["name"], "time": time[:8],
                             "word": w})
    return rows


def retry(study, locked, also_crossed=False):
    """Put corrections to the table again: the held ones (a word may now be in the
    table, or kept), and after step 3 the crossed ones too. Counts only."""
    n = {"corrections now in the project": 0, "corrections anonymised again": 0, "corrections still held": 0}
    for src in study.sources:
        if not os.path.isfile(path_of(locked, src["id"])):
            continue
        for time, e in sorted(load(locked, src["id"])["turns"].items()):
            text = study.text(src)
            if text is None:
                break
            shown = (Reader(study, locked)(src["id"], text) or {}).get(time)
            if shown is None:
                continue
            try:
                if e.get("state") == "held":
                    r = cross(study, locked, src["id"], time, e["text"], e.get("by") or "")
                    n["corrections now in the project" if r["state"] == "crossed" else "corrections still held"] += 1
                elif e.get("state") == "crossed" and also_crossed and (src.get("built") or {}).get("mode") != "model":
                    # (a source built from its twin: the twin, made again, carries the correction through the table)
                    r = cross(study, locked, src["id"], time, e["text"], e.get("by") or "")
                    after = load(locked, src["id"])["turns"].get(time) or {}
                    if after.get("anon") != e.get("anon") or r["state"] != "crossed":
                        n["corrections anonymised again"] += 1
                    if r["state"] != "crossed":
                        n["corrections still held"] += 1
            except (ModelError, ValueError, KeyError):
                if e.get("state") == "held":
                    n["corrections still held"] += 1
    return n


def recross(study, locked):
    """After step 3 has been run again: every correction through the table as it is now.
    Each one's record in the project then names the transcript as it is now, which is
    what lets step 4c put it back."""
    return retry(study, locked, also_crossed=True)


def decide(study, locked, row_id, action, add=None):
    """One word of one held correction, decided in step 2. `add(word)` puts a row into
    the table (replace) and returns the table's answer. Returns {"ok", "out", "counts"}."""
    sid, time, word = (str(row_id).split("|", 2) + ["", ""])[:3]
    d = load(locked, sid)
    e = d["turns"].get(time)
    if not e or e.get("state") != "held" or word not in (e.get("words") or []):
        raise ValueError("That correction is no longer waiting for a decision. Reload the page.")
    out = ""
    if action == "ignore":
        e["state"] = "ignored"
        save(locked, sid, d)
        return {"ok": True, "out": "", "counts": {"corrections kept on the site only": 1}}
    if action == "keep":
        words = kept_words(locked)
        more = [w for w in [word] + word.split() if w not in words]
        if more:
            model.write_json(os.path.join(locked, FOLDER, KEPT),
                             {"_about": "Words the researcher said may reach the anonymised project as they are, "
                                        "when a correction made on the site brings them in.",
                              "words": sorted(set(words + more))})
    elif action == "replace":
        r = add(word)
        if not r.get("ok"):
            return r
        out = r.get("out") or ""
    else:
        raise KeyError("action")
    return {"ok": True, "out": out, "counts": retry(study, locked)}
