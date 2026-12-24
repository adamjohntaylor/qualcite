#!/usr/bin/env python3
"""restore.py - the spoken wording put back, for the site and the NVivo file
(docs/DESIGN-history.md section 15). Run on the researcher's computer; no AI takes part.

The project folder holds anonymised text and nothing else, and that does not
change. The site is written in the locked store and shows each interview with
its real wording. This module makes that wording, at the moment a page or a
file is made, from two things:

    the project's text of the interview      anonymised; tidied or Zoom's turns
    <locked>/restore/<name>_anon.vtt.json    what step 3 replaced, cue by cue
                                             (written by anonymise_vtt.py --restore)

Each turn of the text was made from a run of cues. The pseudonyms and markers
in the turn are matched, in order, against what step 3 wrote into those cues,
and what it found there is put back. A marker that cannot be matched (tidying
dropped, moved or doubled it) is put back only when, in this interview, it
always stood for the same words; otherwise it is left as it is and counted.

Because every difference between the two wordings is a known replacement, the
result carries an exact map between positions in the anonymised text and
positions in the restored text (Map). Coding on the site goes through it: a
passage is selected in restored text and stored in the project in anonymised
positions, so no restored text is ever written to the project folder.

A turn the researcher has corrected on the site (edits.py) is shown as typed;
its map comes from anonymising it by step 3's own function, which is exact in
the same way. A correction that is held, waiting for a decision, has not
reached the project: there the whole turn stands for the whole turn.

Nothing here prints or returns text to a caller on the anonymised side: the
counts are numbers. Standard library only.
"""
import bisect
import difflib
import hashlib
import json
import os
import re
import sys

sys.dont_write_bytecode = True

from text import parse_turns                         # noqa: E402

FOLDER = "restore"                                  # in the locked store
MARK_RX = re.compile(r"^\[[^\]\n]{1,80}\]$")


def record_path(locked, file_name):
    return os.path.join(locked, FOLDER, file_name + ".json")


def load(locked, file_name):
    """The cues of one transcript's record, or None where step 3 has not written one."""
    if not locked or not file_name:
        return None
    try:
        with open(record_path(locked, file_name), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    cues = d.get("cues") if isinstance(d, dict) else None
    return cues if isinstance(cues, list) else None


def stamp(locked, files, from_twin=()):
    """One number for what these transcripts are restored from, as it is now: the twin's
    map for an interview built from its twin (`from_twin`), step 3's record for any other."""
    h = hashlib.sha1()
    for name in sorted(files):
        path = twin_path(locked, name) if name in from_twin else record_path(locked, name)
        try:
            with open(path, "rb") as f:
                h.update(name.encode("utf-8") + b"\0" + hashlib.sha1(f.read()).digest())
        except OSError:
            h.update(name.encode("utf-8") + b"\0none")
    return h.hexdigest()


def finder(strings):
    """A pattern that finds any of these strings, longest first, as whole words."""
    items = sorted({s for s in strings if s}, key=lambda s: (-len(s), s))
    if not items:
        return None
    alt = "|".join((r"(?<!\w)" if re.match(r"\w", s[0]) else "") + re.escape(s) +
                   (r"(?!\w)" if re.match(r"\w", s[-1]) else "") for s in items)
    return re.compile(alt)


def found_in(rx, text):
    return [(m.start(), m.end(), m.group(0)) for m in rx.finditer(text)] if rx else []


class Map:
    """Positions in the anonymised text against positions in the restored text.
    `pieces` are (a0, a1, r0, r1, same), end to end in both texts. Inside a piece
    that is the same in both, a position keeps its place; inside one that was
    replaced, a start moves to its beginning and an end to its end, so a passage
    never stops part-way through a name."""

    def __init__(self, pieces, a_len, r_len):
        self.pieces = [p for p in pieces if p[1] > p[0] or p[3] > p[2]]
        self.a_len, self.r_len = a_len, r_len
        self._a = [p[0] for p in self.pieces]
        self._r = [p[2] for p in self.pieces]

    @classmethod
    def same(cls, n):
        return cls([(0, n, 0, n, True)], n, n)

    def _go(self, pos, is_end, starts, x, y, total_from, total_to):
        if pos <= 0:
            return 0
        if pos >= total_from:
            return total_to
        k = bisect.bisect_right(starts, pos) - 1
        p = self.pieces[k]
        if pos == p[x]:
            return p[y]
        if p[4]:
            return p[y] + (pos - p[x])
        return p[y + 1] if is_end else p[y]

    def to_rest(self, pos, is_end=False):
        return self._go(pos, is_end, self._a, 0, 2, self.a_len, self.r_len)

    def to_anon(self, pos, is_end=False):
        return self._go(pos, is_end, self._r, 2, 0, self.r_len, self.a_len)

    def span_to_rest(self, start, end):
        return self.to_rest(start, False), self.to_rest(end, True)

    def span_to_anon(self, start, end):
        return self.to_anon(start, False), self.to_anon(end, True)


TWIN = "twin"                                       # in the locked store: each twin's real wording and its map


def twin_path(locked, file_name):
    return os.path.join(locked, TWIN, file_name + ".json")


def load_twin(locked, file_name):
    """The rows of one twin's map, or None where no twin has been made (app/twin.py).
    IDENTIFIABLE: each row holds the real wording beside the anonymised."""
    if not locked or not file_name:
        return None
    try:
        with open(twin_path(locked, file_name), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    rows = d.get("rows") if isinstance(d, dict) else None
    return rows if isinstance(rows, list) else None


def pieces_from(anon, subs):
    """The map between an anonymised wording and the real one, from what was replaced:
    `subs` is [[position in the anonymised wording, what was found, what was written]]."""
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


class Twin:
    """One twin's map, arranged by the time of each turn (docs/DESIGN-history.md section 16,
    step 5). The twin was made by anonymising the tidied wording forward, and every
    replacement was written down as it was made, so nothing here is matched or guessed:
    a turn of the project's text that is word for word the twin's is restored exactly,
    and one that is not is left as it is and counted."""

    def __init__(self, rows):
        self.rows = {}
        for r in rows:
            if isinstance(r, dict) and r.get("time"):
                self.rows.setdefault(r["time"], r)
        self.labels = sorted({r.get("speaker") or "" for r in self.rows.values()} - {""})

    def speaker(self, time):
        return (self.rows.get(time) or {}).get("speaker") or ""

    def body(self, time, body):
        """(real wording, pieces, places restored, places left) for one turn's words."""
        r = self.rows.get(time)
        was = (r or {}).get("tidied")                 # a turn corrected on the site keeps the wording it replaced
        if r is not None and r.get("anon") != body and isinstance(was, dict) and was.get("anon") == body:
            r = was
        if r is None or r.get("anon") != body:
            left = len(re.findall(r"\[[^\]\n]{1,80}\]", body))
            return body, [(0, len(body), 0, len(body), True)], 0, left
        subs = [s for s in (r.get("subs") or []) if s[1] != s[2]]
        return r.get("text") or "", pieces_from(body, subs), len(subs), 0


class Record:
    """One transcript's record, arranged for matching."""

    def __init__(self, cues, anon_cues):
        self.cues = cues
        strings, origin = set(), {}
        for c in cues:
            for _pos, found, written in c.get("subs") or []:
                if written and written != found:
                    strings.add(written)
                    origin.setdefault(written, {}).setdefault(found.casefold(), found)
        self.rx = finder(strings)
        # the record's cue for each cue of the anonymised transcript: by place where
        # the two agree in number, else by the cue's start
        if len(anon_cues) == len(cues):
            self.of = list(range(len(cues)))
        else:
            by_start, self.of = {}, []
            for i, c in enumerate(cues):
                by_start.setdefault(c.get("start"), []).append(i)
            for c in anon_cues:
                left = by_start.get(c.get("start")) or []
                self.of.append(left.pop(0) if left else None)
        # what each cue of the anonymised transcript holds: (string, what it replaced or None)
        self.expect, native = [], set()
        for i, c in enumerate(anon_cues):
            k = self.of[i] if i < len(self.of) else None
            subs = [list(s) for s in (cues[k].get("subs") or [])] if k is not None else []
            row = []
            for a, _b, s in found_in(self.rx, c.get("text") or ""):
                hit = next((x for x in subs if x[2] == s and x[0] == a), None) or \
                    next((x for x in subs if x[2] == s), None)
                if hit is not None:
                    subs.remove(hit)
                    row.append((s, hit[1]))
                else:
                    row.append((s, None))
                    native.add(s)
            self.expect.append(row)
        # a string that always stood for the same words here, and was never spoken as itself
        self.only = {s: next(iter(v.values())) for s, v in origin.items() if len(v) == 1 and s not in native}

    def speaker(self, anon_index):
        k = self.of[anon_index] if 0 <= anon_index < len(self.of) else None
        return (self.cues[k].get("speaker") or "") if k is not None else ""

    def body(self, body, first, last):
        """One turn's words restored. `first`..`last` are the turn's cues, counted
        from 0 in the anonymised transcript. Returns (text, pieces, restored, left)."""
        expect = [x for row in self.expect[first:last + 1] for x in row]
        occ = found_in(self.rx, body)
        match = [None] * len(occ)
        sm = difflib.SequenceMatcher(None, [o[2] for o in occ], [e[0] for e in expect], autojunk=False)
        for blk in sm.get_matching_blocks():
            for x in range(blk.size):
                match[blk.a + x] = blk.b + x
        out, pieces, at, r_at, restored, left = [], [], 0, 0, 0, 0
        for (a, b, s), j in zip(occ, match):
            if j is not None:
                new = expect[j][1]                   # None: spoken as itself, nothing to put back
            else:
                new = self.only.get(s)
                if new is None:
                    left += 1
            if new is None:
                continue
            out.append(body[at:a])
            pieces.append((at, a, r_at, r_at + (a - at), True))
            r_at += a - at
            out.append(new)
            pieces.append((a, b, r_at, r_at + len(new), False))
            r_at += len(new)
            at = b
            restored += 1
        out.append(body[at:])
        pieces.append((at, len(body), r_at, r_at + len(body) - at, True))
        return "".join(out), pieces, restored, left


def cue_ranges(turns, anon_cues, rows=None):
    """For each turn, the cues it was made from (first, last), counted from 0."""
    if rows and len(rows) == len(turns) and all(r.get("time") == t["tsf"] for r, t in zip(rows, turns)):
        return [(int(r["cue"]) - 1, int(r["last"]) - 1) for r in rows]
    starts = []
    for c in anon_cues:
        h, m, s = (c.get("start") or "0:0:0").split(":")
        starts.append(int(h) * 3600 + int(m) * 60 + float(s))
    out = []
    for i, t in enumerate(turns):
        nxt = turns[i + 1]["t"] if i + 1 < len(turns) else float("inf")
        inside = [k for k, x in enumerate(starts) if t["t"] - 0.0005 <= x < nxt - 0.0005]
        out.append((inside[0], inside[-1]) if inside else (0, -1))
    return out


def source(text, anon_cues, record_cues, rows=None, edited=None, twin=None):
    """One interview restored. With `twin` (a Twin) the wording and the map come from the
    twin's own replacements and the record of step 3 is not used. Returns {"text", "map", "speakers", "restored", "left",
    "edited"}: `speakers` pairs each anonymised speaker label with the labels it
    was restored to; `edited` maps a turn's time to True where the researcher's
    own wording is shown. `edited` given: {time: {"text": as typed, "pieces": ...}}."""
    turns = parse_turns(text)
    if twin is None and (record_cues is None or len(turns) < 3):
        return {"text": text, "map": Map.same(len(text)), "speakers": {}, "restored": 0, "left": 0, "edited": {}}
    rec = Record(record_cues, anon_cues) if twin is None else None
    ranges = cue_ranges(turns, anon_cues, rows) if twin is None else [(0, 0)] * len(turns)
    out, pieces, at, r_at = [], [], 0, 0
    speakers, restored, left, shown = {}, 0, 0, {}

    def keep(upto):                                  # text that is the same in both
        nonlocal at, r_at
        if upto > at:
            out.append(text[at:upto])
            pieces.append((at, upto, r_at, r_at + upto - at, True))
            r_at += upto - at
            at = upto

    def swap(upto, new):
        nonlocal at, r_at
        out.append(new)
        pieces.append((at, upto, r_at, r_at + len(new), False))
        r_at += len(new)
        at = upto

    for t, (first, last) in zip(turns, ranges):
        label = t["speaker"]
        real = twin.speaker(t["tsf"]) if twin is not None else rec.speaker(first) if last >= first else ""
        sp_at = text.rfind(label + ":", t["start"], t["body"])
        if real and real != label and sp_at >= 0:
            keep(sp_at)
            swap(sp_at + len(label), real)
            speakers.setdefault(label, set()).add(real)
        keep(t["body"])
        body = text[t["body"]:t["end"]]
        mine = (edited or {}).get(t["tsf"])
        if mine is not None:
            new, part = mine["text"], mine["pieces"]
            shown[t["tsf"]] = mine.get("state") or True
        elif twin is not None:
            new, part, n, m = twin.body(t["tsf"], body)
            restored += n
            left += m
        else:
            new, part, n, m = rec.body(body, first, last) if last >= first else (body, [(0, len(body), 0, len(body), True)], 0, 0)
            restored += n
            left += m
        base_a, base_r = t["body"], r_at
        for a0, a1, r0, r1, same in part:
            pieces.append((base_a + a0, base_a + a1, base_r + r0, base_r + r1, same))
        out.append(new)
        r_at += len(new)
        at = t["end"]
    keep(len(text))
    whole = "".join(out)
    return {"text": whole, "map": Map(pieces, len(text), len(whole)), "speakers": speakers,
            "restored": restored, "left": left, "edited": shown}


def twin_of(src, locked):
    """The Twin of a source whose text was built from a twin, else None."""
    if (src.get("built") or {}).get("mode") != "model" or not src.get("file"):
        return None
    rows = load_twin(locked, src["file"])
    return Twin(rows) if rows is not None else None


def parts(study, src, text, locked):
    """What one interview is restored from: (the cues of its anonymised transcript, the
    cues of step 3's record or None, the rows its text was made from or None)."""
    import sources as _sources                       # here, not above: sources.py reads model.py
    from text import as_text
    cues, rows, rec = [], None, None
    path = _sources.vtt_of(study, src) if src.get("file") else ""
    if path and os.path.isfile(path):
        cues = _sources.nb().read_vtt(path)
        rec = load(locked, src["file"])
        try:
            got, _how, _notes = _sources.rows_for(study, src, "zoom" if (src.get("built") or {}).get("mode") == "zoom"
                                                  else "auto")
            # a turn corrected on the site differs from its row; the rows still say which cues made it
            if got and _sources.with_corrections(study, src, as_text(got))[0] == text:
                rows = got
        except (OSError, ValueError, KeyError):
            rows = None
    return cues, rec, rows


def picture(study, pic, locked, edits_of=None):
    """The picture a site is built from (sitebuild.picture), with every interview's
    wording restored and every coding moved to its place in the restored text.
    Returns (picture, {source id: Map}, counts). Take it with the study's lock
    held. The picture it returns is IDENTIFIABLE: it goes to pages in the locked
    store and to this computer's own browser, and nowhere else."""
    from text import RESEARCHER_RX
    out = dict(pic, sources=[], codings=[])
    maps, counts = {}, {"restored": 0, "not restored": 0, "interviews without a record": 0, "turns edited": 0}
    names = {r.strip().lower() for r in pic.get("researchers") or []}
    more = set()
    for s in pic["sources"]:
        src = study.source(s["id"]) or {}
        tw = twin_of(src, locked)
        cues, rec, rows = ([], None, None) if tw else parts(study, src, s["text"], locked)
        if rec is None and tw is None:
            counts["interviews without a record"] += 1
        r = source(s["text"], cues, rec, rows, edits_of(s["id"], s["text"]) if edits_of else None, tw)
        maps[s["id"]] = r["map"]
        counts["restored"] += r["restored"]
        counts["not restored"] += r["left"]
        counts["turns edited"] += len(r["edited"])
        for label, reals in r["speakers"].items():
            if RESEARCHER_RX.match(label) or label.lower() in names:
                more.update(reals)
        out["sources"].append(dict(s, text=r["text"], edited=r["edited"]))
    for c in pic["codings"]:
        m = maps.get(c["source"])
        try:
            a, b = int(c["start"]), int(c["end"])
        except (TypeError, ValueError):
            continue
        if m is None or not 0 <= a < b <= m.a_len:
            continue
        a, b = m.span_to_rest(a, b)
        out["codings"].append(dict(c, start=a, end=b))
    out["researchers"] = list(pic.get("researchers") or []) + sorted(more)
    return out, maps, counts
