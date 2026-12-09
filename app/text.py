#!/usr/bin/env python3
"""text.py - the working text of a source: its turns, and carrying positions from
one wording of a transcript to a newer one.

A source's working text is plain text, one turn per paragraph:

    [00:01:15.200] Helena: what was said

Codings are character positions in that text. When a transcript is anonymised
again or tidied, the wording changes; Carry finds where each coded passage now
sits so the codings can follow the text.

Standard library only.
"""
import bisect
import difflib
import re
import sys

sys.dont_write_bytecode = True

TURN_RX = re.compile(r"^\[?(\d\d:\d\d:\d\d)(\.\d+)?\]?[ \t]+([^\n]{1,160}?):[ \t]", re.M)
PARA_RX = re.compile(r"\S[\s\S]*?(?=\n[ \t]*\n|\Z)")
WORD_RX = re.compile(r"\[[^\]\n]{1,80}\]|[^\W_]+(?:['\u2019][^\W_]+)*")
TRAIL = ".,;:!?)\"'\u2019\u201d"
RESEARCHER_RX = re.compile(r"^\[?\s*(researcher|interviewer|moderator|facilitator)\b", re.I)
BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def natural(name):
    """A key that sorts names as a reader expects: letters without regard to case, and a
    number inside a name as a number, so P2 comes before P10 and SL9 before SL10."""
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", str(name).lower())]


def secs(ts):
    h, m, s = ts.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def as_text(rows):
    """Rows of {time, speaker, content} as the working text."""
    return "\n\n".join("[%s] %s: %s" % (r["time"], r["speaker"] or "Speaker", BAD_XML.sub("", r["content"]))
                       for r in rows) + "\n"


def parse_turns(text, researchers=()):
    names = {r.strip().lower() for r in researchers}
    hits = list(TURN_RX.finditer(text))
    turns = []
    for i, m in enumerate(hits):
        stop = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        end = m.end() + len(text[m.end():stop].rstrip())
        speaker = m.group(3).strip()
        turns.append({"n": i + 1, "ts": m.group(1), "tsf": m.group(1) + (m.group(2) or ""),
                      "t": secs(m.group(1) + (m.group(2) or "")),
                      "speaker": speaker,
                      "researcher": bool(RESEARCHER_RX.match(speaker)) or speaker.lower() in names,
                      "start": m.start(), "body": m.end(), "end": max(end, m.end())})
    return turns


def parse_units(text):
    """Turns, or the whole text as one unit when it is not a transcript."""
    turns = parse_turns(text)
    if turns:
        return turns
    return [{"n": 1, "ts": "", "tsf": "", "t": 0, "speaker": "", "researcher": False,
             "start": 0, "body": 0, "end": len(text)}]


def blocks_of(text, researchers=()):
    """What the interface shows: speaker turns, or paragraphs for other texts."""
    turns = parse_turns(text, researchers)
    if len(turns) >= 3:
        return [{"n": t["n"], "o": t["body"], "text": text[t["body"]:t["end"]], "ts": t["ts"],
                 "t": t["t"], "speaker": t["speaker"], "researcher": t["researcher"]} for t in turns], True
    out = []
    for i, m in enumerate(PARA_RX.finditer(text)):
        out.append({"n": i + 1, "o": m.start(), "text": m.group(0).rstrip(), "ts": "", "t": None,
                    "speaker": "", "researcher": False})
    return out, False


class Carry:
    """Maps a character position in text a to the same place in text b, where b
    is a newer wording of the same anonymised transcript: anonymised again after
    a change to the table, or tidied.

    Turns are paired on their timestamps. The texts are then cut into segments
    at paired turns where the speaker changes, and the words of each segment
    are aligned ignoring case and punctuation. Neither anonymising nor tidying
    moves words across a change of speaker, so within a segment a word may sit
    in a neighbouring row but is still found."""

    def __init__(self, a, b):
        self.a, self.b = a, b
        self.ta, self.tb = parse_units(a), parse_units(b)
        full = all("." in t["tsf"] for t in self.ta + self.tb)
        key = "tsf" if full else "ts"
        sm = difflib.SequenceMatcher(None, [t[key] for t in self.ta], [t[key] for t in self.tb],
                                     autojunk=False)
        self.pair = {}
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                self.pair[blk.a + k] = blk.b + k
        # segments: (first a unit, first b unit); the first starts both texts
        cuts = [(0, 0)]
        for i in sorted(self.pair):
            j = self.pair[i]
            if i == 0 or j == 0:
                continue
            if self.ta[i]["speaker"] != self.ta[i - 1]["speaker"] and \
                    self.tb[j]["speaker"] != self.tb[j - 1]["speaker"] and j > cuts[-1][1]:
                cuts.append((i, j))
        self.cuts = cuts
        self.seg_start = [self.ta[i]["start"] for i, _ in cuts]
        self.seg_start[0] = 0
        self._seg = {}

    def similarity(self):
        return 2.0 * len(self.pair) / max(1, len(self.ta) + len(self.tb))

    @staticmethod
    def words(text, units):
        out = []
        for u in units:
            for m in WORD_RX.finditer(text, u["body"], u["end"]):
                w = m.group(0)
                out.append((m.start(), m.end(), w if w[0] == "[" else w.lower().replace("\u2019", "'")))
        return out

    def segment(self, k):
        if k not in self._seg:
            i0, j0 = self.cuts[k]
            i1, j1 = self.cuts[k + 1] if k + 1 < len(self.cuts) else (len(self.ta), len(self.tb))
            wa, wb = self.words(self.a, self.ta[i0:i1]), self.words(self.b, self.tb[j0:j1])
            sm = difflib.SequenceMatcher(None, [w[2] for w in wa], [w[2] for w in wb], autojunk=False)
            match = [None] * len(wa)
            for blk in sm.get_matching_blocks():
                for x in range(blk.size):
                    match[blk.a + x] = blk.b + x
            self._seg[k] = (wa, [w[0] for w in wa], [w[1] for w in wa], wb, match)
        return self._seg[k]

    def map(self, pos, is_end):
        """Position in b, or None. A boundary that falls among changed words
        moves outwards to take in the whole change (a whole replaced phrase)."""
        k = max(0, bisect.bisect_right(self.seg_start, pos) - 1)
        wa, starts, ends, wb, match = self.segment(k)
        if not wb or not wa:
            return None
        if is_end:
            i = bisect.bisect_left(starts, pos) - 1          # last word starting before pos
            if i < 0:
                return wb[0][0]
            j = match[i]
            if j is not None:
                if pos < ends[i]:
                    return wb[j][0] + min(pos - starts[i], wb[j][1] - wb[j][0])
                e = wb[j][1]
            else:
                nxt = next((m for m in match[i + 1:] if m is not None), None)
                e = wb[nxt - 1][1] if nxt else wb[-1][1]
            while e < len(self.b) and self.b[e] in TRAIL:
                e += 1
            return e
        i = bisect.bisect_right(ends, pos)                    # first word ending after pos
        if i >= len(wa):
            return wb[-1][1]
        j = match[i]
        if j is not None:
            return wb[j][0] + (min(pos - starts[i], wb[j][1] - wb[j][0]) if pos > starts[i] else 0)
        prev = next((m for m in reversed(match[:i]) if m is not None), None)
        return wb[prev + 1][0] if prev is not None and prev + 1 < len(wb) else (wb[0][0] if prev is None else wb[-1][1])

    def span(self, start, end):
        s, e = self.map(start, False), self.map(end, True)
        if s is None or e is None or e <= s:
            return None
        return s, e
