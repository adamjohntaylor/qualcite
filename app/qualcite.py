#!/usr/bin/env python3
"""Qualcite - a local qualitative coding app.

Runs a small web server on this computer only (127.0.0.1) and opens the
interface in a browser. Standard library only; Python 3.8+.

    qualcite.py serve [--port 8791] [--open]
    qualcite.py new <project_folder> [--name NAME]
    qualcite.py import-qdpx <project_folder> <file.qdpx>
    qualcite.py prep <project_folder> status|scan|build|check|apply|add|prepare|rowcheck|finish
    qualcite.py add-study <project_folder> <study_folder>
    qualcite.py add-transcripts <project_folder> <file_or_folder> --track anon|ident
    qualcite.py attach-media <project_folder> <media_folder>
    qualcite.py ai-export <project_folder>
    qualcite.py ai-import <project_folder> <codings.json> [--user "Claude (auto)"]
    qualcite.py export-qdpx <project_folder> <out.qdpx>

A project is a folder holding project.json, anonymised/ and identifiable/.
Coding is stored against the anonymised text where a source has one, and is
shown on the identifiable text by aligning the two turn by turn. The AI
export contains anonymised text only. Command-line output never includes
identifiable text, speaker names or which pseudonym matches which recording.
"""
import argparse
import bisect
import datetime
import difflib
import glob
import hashlib
import importlib.util
import csv
import io
import json
import math
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
import uuid
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

sys.dont_write_bytecode = True                    # keep __pycache__ out of the program folder
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

VERSION = "0.7.0"
DEFAULT_PORT = 8791        # not 8765: the AnonTranscripts UI uses that one
PORT_TRIES = 10            # if a port is taken by another program, the next ones are tried
APP_DIR = os.path.dirname(os.path.abspath(__file__))   # <Qualcite>/app: this file, ui/, pipeline/
ROOT = os.path.dirname(APP_DIR)                        # <Qualcite>: launcher, config/, images/, tools/, docs/
CONFIG_DIR = os.path.join(ROOT, "config")
REGISTRY = os.path.join(CONFIG_DIR, "projects.json")
OLD_REGISTRIES = (os.path.join(ROOT, "projects.json"), os.path.join(APP_DIR, "projects.json"))
SEP = " > "
AI_USER = "Claude (auto)"
TURN_RX = re.compile(r"^\[?(\d\d:\d\d:\d\d)(\.\d+)?\]?[ \t]+([^\n]{1,160}?):[ \t]", re.M)
PARA_RX = re.compile(r"\S[\s\S]*?(?=\n[ \t]*\n|\Z)")
WORD_RX = re.compile(r"\[[^\]\n]{1,80}\]|[^\W_]+(?:['\u2019][^\W_]+)*")
TRAIL = ".,;:!?)\"'\u2019\u201d"
RESEARCHER_RX = re.compile(r"^\[?\s*(researcher|interviewer|moderator|facilitator)\b", re.I)
BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
VIDEO_EXT = (".mp4", ".m4v", ".webm", ".mov")
AUDIO_EXT = (".m4a", ".mp3", ".wav", ".ogg", ".oga", ".aac", ".flac")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
         ".m4a": "audio/mp4", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg",
         ".oga": "audio/ogg", ".aac": "audio/aac", ".flac": "audio/flac"}
PALETTE = ["#fde68a", "#bfdbfe", "#bbf7d0", "#fbcfe8", "#ddd6fe", "#fed7aa", "#a5f3fc", "#e5e7eb",
           "#fecaca", "#d9f99d"]


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_id():
    return str(uuid.uuid4())


def secs(ts):
    h, m, s = ts.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


# ==========================================================================
# Text: turns, blocks, alignment between the two tracks
# ==========================================================================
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


class TurnMap:
    """Maps a character position in text a to the same place in text b, where b
    is another version of the same interview: the identifiable twin of an
    anonymised transcript (raw words against naturalised ones), or a newer
    build of the same transcript.

    Turns are paired on their timestamps. The texts are then cut into segments
    at paired turns where the speaker changes, and the words of each segment
    are aligned ignoring case and punctuation. The anonymise-first pipeline
    never moves words across a change of speaker, so within a segment a word
    may sit in a neighbouring row but is still found."""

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
        moves outwards to take in the whole change (a whole replaced name)."""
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


# ==========================================================================
# Reading transcripts from files
# ==========================================================================
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def clean(s):
    return BAD_XML.sub("", " ".join(s.split()))


def read_docx(path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    body = root.find(W + "body")
    turns = []
    for tbl in body.iter(W + "tbl"):
        for tr in tbl.iter(W + "tr"):
            cells = []
            for tc in tr.findall(W + "tc"):
                paras = ["".join(t.text or "" for t in p.iter(W + "t")) for p in tc.iter(W + "p")]
                cells.append(clean(" ".join(paras)))
            if len(cells) >= 3 and re.match(r"\d\d:\d\d:\d\d", cells[0]):
                turns.append("[%s] %s: %s" % (cells[0], cells[1], cells[2]))
    if turns:
        return "\n\n".join(turns) + "\n"
    paras = ["".join(t.text or "" for t in p.iter(W + "t")) for p in body.iter(W + "p")]
    return "\n\n".join(BAD_XML.sub("", p).strip() for p in paras if p.strip()) + "\n"


def read_vtt(text):
    turns = []
    for cue in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        lines = [x for x in cue.strip().split("\n") if x.strip()]
        for i, line in enumerate(lines):
            m = re.match(r"(\d\d:\d\d:\d\d[.,]\d+)\s+-->", line)
            if m and i + 1 < len(lines):
                said = clean(" ".join(lines[i + 1:]))
                if not re.match(r"[^:]{1,160}?:\s", said):
                    said = "Speaker: " + said
                turns.append("[%s] %s" % (m.group(1).replace(",", "."), said))
    return "\n\n".join(turns) + "\n"


def read_transcript(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".docx":
        return read_docx(path)
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        text = f.read()
    if ext == ".vtt":
        return read_vtt(text)
    return BAD_XML.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))


def shingles(text, n=4):
    ws = [m.group(0).lower() for u in parse_units(text) for m in WORD_RX.finditer(text, u["body"], u["end"])
          if m.group(0)[0] != "["]
    return {" ".join(ws[i:i + n]) for i in range(0, max(0, len(ws) - n + 1))}


def same_wording(a, b):
    """Share of four-word runs two texts have in common (of the shorter one's).
    Two builds of one interview score high; two different interviews score low."""
    sa, sb = shingles(a), shingles(b)
    return len(sa & sb) / float(max(1, min(len(sa), len(sb))))


def name_key(s):
    s = re.sub(r"[_-]\d{3,4}x\d{3,4}$", "", s)
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


# ==========================================================================
# Search: the PDFSearch (dtSearch-style) query language, evaluated per turn
# ==========================================================================
class QueryError(ValueError):
    pass


QTOKEN_RX = re.compile(r"""
    (?P<lparen>\() | (?P<rparen>\)) |
    (?P<phrase>"[^"]*") |
    (?P<prox>(?:w|pre)/\d+) |
    (?P<op>\b(?:AND|OR|NOT)\b) |
    (?P<term>[^\s()"]+)
    """, re.I | re.X)
WORDTOK_RX = re.compile(r"[^\W_]+")


def fold(word):
    """Lower case, accents removed: Pedagogie matches its accented form."""
    w = unicodedata.normalize("NFKD", word.lower())
    return "".join(c for c in w if not unicodedata.combining(c))


class Stemmer:
    """The Porter (1980) stemmer, as used by PDFSearch's stemming index."""
    V = "aeiou"

    def __init__(self):
        self.cache = {}

    def cons(self, w, i):
        c = w[i]
        if c in self.V:
            return False
        if c == "y":
            return i == 0 or not self.cons(w, i - 1)
        return True

    def m(self, w):
        n, i, L = 0, 0, len(w)
        while i < L and self.cons(w, i):
            i += 1
        while i < L:
            while i < L and not self.cons(w, i):
                i += 1
            if i >= L:
                break
            n += 1
            while i < L and self.cons(w, i):
                i += 1
        return n

    def vowel_in(self, w):
        return any(not self.cons(w, i) for i in range(len(w)))

    def dbl(self, w):
        return len(w) >= 2 and w[-1] == w[-2] and self.cons(w, len(w) - 1)

    def cvc(self, w):
        L = len(w)
        if L < 3 or not self.cons(w, L - 1) or self.cons(w, L - 2) or not self.cons(w, L - 3):
            return False
        return w[-1] not in "wxy"

    def stem(self, w):
        if w in self.cache:
            return self.cache[w]
        out = self._stem(w) if len(w) > 2 and w.isascii() and w.isalpha() else w
        self.cache[w] = out
        return out

    def _stem(self, w):
        # 1a
        if w.endswith("sses"):
            w = w[:-2]
        elif w.endswith("ies"):
            w = w[:-2]
        elif w.endswith("ss"):
            pass
        elif w.endswith("s"):
            w = w[:-1]
        # 1b
        flag = False
        if w.endswith("eed"):
            if self.m(w[:-3]) > 0:
                w = w[:-1]
        elif w.endswith("ed") and self.vowel_in(w[:-2]):
            w, flag = w[:-2], True
        elif w.endswith("ing") and self.vowel_in(w[:-3]):
            w, flag = w[:-3], True
        if flag:
            if w.endswith(("at", "bl", "iz")):
                w += "e"
            elif self.dbl(w) and w[-1] not in "lsz":
                w = w[:-1]
            elif self.m(w) == 1 and self.cvc(w):
                w += "e"
        # 1c
        if w.endswith("y") and self.vowel_in(w[:-1]):
            w = w[:-1] + "i"
        # 2 and 3
        for table in (S2, S3):
            for suf, rep in table:
                if w.endswith(suf):
                    if self.m(w[:-len(suf)]) > 0:
                        w = w[:-len(suf)] + rep
                    break
        # 4
        for suf in S4:
            if w.endswith(suf):
                base = w[:-len(suf)]
                if self.m(base) > 1 and (suf != "ion" or base.endswith(("s", "t"))):
                    w = base
                break
        # 5
        if w.endswith("e"):
            base = w[:-1]
            if self.m(base) > 1 or (self.m(base) == 1 and not self.cvc(base)):
                w = base
        if self.m(w) > 1 and self.dbl(w) and w.endswith("l"):
            w = w[:-1]
        return w


S2 = [("ational", "ate"), ("tional", "tion"), ("enci", "ence"), ("anci", "ance"), ("izer", "ize"),
      ("abli", "able"), ("alli", "al"), ("entli", "ent"), ("eli", "e"), ("ousli", "ous"),
      ("ization", "ize"), ("ation", "ate"), ("ator", "ate"), ("alism", "al"), ("iveness", "ive"),
      ("fulness", "ful"), ("ousness", "ous"), ("aliti", "al"), ("iviti", "ive"), ("biliti", "ble")]
S3 = [("icate", "ic"), ("ative", ""), ("alize", "al"), ("iciti", "ic"), ("ical", "ic"), ("ful", ""),
      ("ness", "")]
S4 = ["ement", "ance", "ence", "able", "ible", "ment", "ant", "ent", "ion", "ism", "ate", "iti",
      "ous", "ive", "ize", "al", "er", "ic", "ou"]
STEMMER = Stemmer()


class Atom:
    """A word (a trailing * makes it a prefix) or a phrase."""

    def __init__(self, text, phrase):
        self.phrase = phrase
        self.toks = []                       # [(folded token, is prefix)]
        for raw in text.split():
            star = raw.endswith("*")
            parts = [fold(m.group(0)) for m in WORDTOK_RX.finditer(raw)]
            for k, part in enumerate(parts):
                self.toks.append((part, star and k == len(parts) - 1))
        if not self.toks:
            raise QueryError("a search term needs at least one letter or digit" if not phrase else "empty phrase")

    def show(self):
        s = " ".join(t + ("*" if p else "") for t, p in self.toks)
        return '"%s"' % s if self.phrase or len(self.toks) > 1 else s


class Group:
    def __init__(self, alts):
        self.alts = alts

    def show(self):
        return "(" + " OR ".join(a.show() for a in self.alts) + ")"


class Prox:
    def __init__(self, operands, distance, ordered):
        self.operands, self.distance, self.ordered = operands, distance, ordered

    def show(self):
        return (" %s/%d " % ("pre" if self.ordered else "w", self.distance)).join(o.show() for o in self.operands)


class Bool:
    def __init__(self, op, left, right):
        self.op, self.left, self.right = op, left, right

    def show(self):
        return "(%s %s %s)" % (self.left.show(), self.op, self.right.show())


def q_tokens(q):
    if q.count('"') % 2:
        raise QueryError('unbalanced quotation marks: every phrase needs an opening and a closing "')
    depth = 0
    for ch in re.sub(r'"[^"]*"', " ", q):
        depth += (ch == "(") - (ch == ")")
        if depth < 0:
            raise QueryError("a closing parenthesis has no matching opening one")
    if depth:
        raise QueryError("missing closing parenthesis")
    out = []
    for m in QTOKEN_RX.finditer(q):
        kind, text = m.lastgroup, m.group()
        if kind == "op":
            out.append((kind, text.upper()))
        elif kind == "prox":
            op, n = text.lower().split("/")
            out.append((op, int(n)))
        else:
            out.append((kind, text))
    return out


class QParser:
    def __init__(self, query):
        self.t = q_tokens(query)
        self.i = 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def parse(self):
        if not self.t:
            raise QueryError("empty query")
        ast = self.p_or()
        if self.peek()[0] is not None:
            raise QueryError("unexpected %r" % (self.peek()[1],))
        return ast

    def p_or(self):
        left = self.p_and()
        while self.peek() == ("op", "OR"):
            self.take()
            left = Bool("OR", left, self.p_and())
        return left

    def p_and(self):
        left = self.p_first()
        while True:
            kind, text = self.peek()
            if (kind, text) == ("op", "AND"):
                self.take()
                left = Bool("AND", left, self.p_first())
            elif (kind, text) == ("op", "NOT"):
                self.take()
                left = Bool("NOT", left, self.p_first())
            elif kind in ("lparen", "phrase", "term"):
                left = Bool("AND", left, self.p_first())
            else:
                return left

    def p_first(self):
        if self.peek() == ("op", "NOT"):
            raise QueryError("NOT must follow a term, e.g.  mentoring NOT coaching")
        return self.p_prox()

    def p_prox(self):
        first = self.operand(self.before_prox())
        if self.peek()[0] not in ("w", "pre"):
            return first
        operands, ops, dists = [first], [], []
        while self.peek()[0] in ("w", "pre"):
            op, n = self.take()
            ops.append(op)
            dists.append(n)
            operands.append(self.operand(True))
        if len(set(ops)) != 1:
            raise QueryError("do not mix w/ and pre/ in one chain; use parentheses")
        return Prox(operands, max(dists), ops[0] == "pre")

    def before_prox(self):
        j, depth = self.i, 0
        while j < len(self.t):
            kind = self.t[j][0]
            depth += (kind == "lparen") - (kind == "rparen")
            j += 1
            if depth <= 0:
                break
        return j < len(self.t) and self.t[j][0] in ("w", "pre")

    def operand(self, in_prox):
        kind, text = self.take()
        if kind == "phrase":
            return Atom(text.strip('"'), True)
        if kind == "term":
            return Atom(text, False)
        if kind == "lparen":
            if in_prox:
                return self.flat_group()
            inner = self.p_or()
            if self.take()[0] != "rparen":
                raise QueryError("missing closing parenthesis")
            return inner
        if kind is None:
            prev = self.t[self.i - 2] if self.i >= 2 else (None, None)
            if prev[0] == "op":
                raise QueryError("the query ends with %s; add a term after it" % prev[1])
            if prev[0] in ("w", "pre"):
                raise QueryError("the query ends with %s/%s; add the term that should follow" % prev)
            raise QueryError("query ends unexpectedly")
        if kind == "op":
            raise QueryError("%s must come between two terms, e.g.  pastoral %s power" % (text, text))
        if kind in ("w", "pre"):
            raise QueryError("%s/%s must come between two terms, e.g.  pastoral %s/%s power" % (kind, text, kind, text))
        if kind == "rparen":
            raise QueryError("empty parentheses, or a ) where a term was expected")
        raise QueryError("unexpected %r" % (text,))

    def flat_group(self):
        alts = []
        msg = "a group used with w/ or pre/ may only contain terms or phrases joined by OR"
        while True:
            if self.peek()[0] not in ("phrase", "term"):
                raise QueryError(msg)
            alts.append(self.operand(True))
            kind, text = self.take()
            if kind == "rparen":
                return Group(alts)
            if (kind, text) != ("op", "OR"):
                raise QueryError(msg)


def parse_query(q):
    return QParser(q).parse()


def positive_atoms(node, out):
    if isinstance(node, Atom):
        out.append(node)
    elif isinstance(node, Group):
        out.extend(node.alts)
    elif isinstance(node, Prox):
        for o in node.operands:
            positive_atoms(o, out)
    elif isinstance(node, Bool):
        positive_atoms(node.left, out)
        if node.op != "NOT":
            positive_atoms(node.right, out)
    return out


class Unit:
    """One turn or paragraph, tokenised for searching."""
    __slots__ = ("spans", "pos")

    def __init__(self, text, stem):
        self.spans, self.pos = [], {}
        for k, m in enumerate(WORDTOK_RX.finditer(text)):
            tok = fold(m.group(0))
            if stem:
                tok = STEMMER.stem(tok)
            self.spans.append((m.start(), m.end()))
            self.pos.setdefault(tok, []).append(k)

    def where(self, tok, prefix):
        if not prefix:
            return self.pos.get(tok, ())
        out = []
        for t, ps in self.pos.items():
            if t.startswith(tok):
                out.extend(ps)
        return out

    def atom(self, atom, stem):
        """[(first token index, number of tokens)] for each place the atom occurs."""
        toks = [(STEMMER.stem(t) if stem else t, p) for t, p in atom.toks]
        first = self.where(*toks[0])
        if len(toks) == 1:
            return [(p, 1) for p in first]
        rest = [set(self.where(*t)) for t in toks[1:]]
        return [(p, len(toks)) for p in first if all((p + k + 1) in rest[k] for k in range(len(rest)))]

    def operand(self, opd, stem):
        atoms = opd.alts if isinstance(opd, Group) else [opd]
        out = []
        for a in atoms:
            out.extend(self.atom(a, stem))
        return out

    def holds(self, node, stem):
        if isinstance(node, Atom):
            return bool(self.atom(node, stem))
        if isinstance(node, Group):
            return bool(self.operand(node, stem))
        if isinstance(node, Prox):
            chain = [(p, p + n) for p, n in self.operand(node.operands[0], stem)]
            for opd in node.operands[1:]:
                nxt = [(p, p + n) for p, n in self.operand(opd, stem)]
                if node.ordered:
                    chain = [(s, e2) for (s, e) in chain for (s2, e2) in nxt
                             if s2 >= e and s2 - e <= node.distance]
                else:
                    chain = [(s2, e2) for (s, e) in chain for (s2, e2) in nxt
                             if (s2 >= e and s2 - e <= node.distance) or (s >= e2 and s - e2 <= node.distance)]
                if not chain:
                    return False
            return bool(chain)
        if node.op == "AND":
            return self.holds(node.left, stem) and self.holds(node.right, stem)
        if node.op == "OR":
            return self.holds(node.left, stem) or self.holds(node.right, stem)
        return self.holds(node.left, stem) and not self.holds(node.right, stem)


SORTS = {"relevance": "relevance", "name": "source name", "hits": "most hits",
         "date": "date, newest first", "date_asc": "date, oldest first"}
DATE_RX = re.compile(r"(?<!\d)((?:19|20)\d{2})[-_]?([01]\d)[-_]?([0-3]\d)(?!\d)")


# ==========================================================================
# Project
# ==========================================================================
class Project:
    def __init__(self, folder, create_name=None):
        self.folder = os.path.abspath(folder)
        self.file = os.path.join(self.folder, "project.json")
        self.lock = threading.RLock()
        self._texts, self._maps = {}, {}
        if not os.path.isfile(self.file):
            if create_name is None:
                raise FileNotFoundError("No Qualcite project in %s" % self.folder)
            os.makedirs(self.folder, exist_ok=True)
            self.d = {"format": "qualcite-project", "version": 1, "name": create_name, "created": now(),
                      "coder": "Researcher", "researchers": [], "codes": [], "sources": [], "codings": []}
            self.save()
        self.load()

    # -- storage --------------------------------------------------------
    def load(self):
        with open(self.file, encoding="utf-8") as f:
            self.d = json.load(f)
        self.mtime = os.path.getmtime(self.file)

    def fresh(self):
        with self.lock:
            if os.path.getmtime(self.file) != self.mtime:
                self.load()
                self._maps.clear()
        return self

    def save(self):
        tmp = self.file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.d, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.file)
        self.mtime = os.path.getmtime(self.file)

    def backup(self):
        bdir = os.path.join(self.folder, "backups")
        os.makedirs(bdir, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copyfile(self.file, os.path.join(bdir, "project-%s.json" % stamp))
        old = sorted(x for x in os.listdir(bdir) if x.startswith("project-"))
        for x in old[:-40]:
            try:
                os.remove(os.path.join(bdir, x))
            except OSError:
                pass

    # -- lookups --------------------------------------------------------
    def source(self, sid):
        return next((s for s in self.d["sources"] if s["id"] == sid), None)

    def code(self, cid):
        return next((c for c in self.d["codes"] if c["id"] == cid), None)

    def canon(self, src):
        return "anon" if src.get("anon") else "ident"

    def text(self, src, track):
        rel = src.get(track)
        if not rel:
            return None
        path = os.path.join(self.folder, rel)
        key = (path, os.path.getmtime(path))
        if key not in self._texts:
            if len(self._texts) > 80:
                self._texts.clear()
            with open(path, encoding="utf-8") as f:
                self._texts[key] = f.read()
        return self._texts[key]

    def tmap(self, src, frm, to):
        key = (src["id"], frm, to)
        if key not in self._maps:
            self._maps[key] = TurnMap(self.text(src, frm), self.text(src, to))
        return self._maps[key]

    def to_track(self, src, start, end, track):
        canon = self.canon(src)
        if track == canon or not src.get(track):
            return (start, end)
        return self.tmap(src, canon, track).span(start, end)

    def from_track(self, src, start, end, track):
        canon = self.canon(src)
        if track == canon:
            return (start, end)
        return self.tmap(src, track, canon).span(start, end)

    def track_for(self, src, wanted):
        return wanted if src.get(wanted) else self.canon(src)

    def code_path(self, cid):
        parts, seen = [], set()
        while cid and cid not in seen:
            seen.add(cid)
            c = self.code(cid)
            if not c:
                break
            parts.append(c["name"])
            cid = c.get("parent")
        return SEP.join(reversed(parts))

    def descendants(self, cid):
        out, todo = {cid}, [cid]
        while todo:
            x = todo.pop()
            for c in self.d["codes"]:
                if c.get("parent") == x and c["id"] not in out:
                    out.add(c["id"])
                    todo.append(c["id"])
        return out

    def top_color(self, cid):
        seen = set()
        c = self.code(cid)
        while c and c.get("parent") and c["id"] not in seen:
            seen.add(c["id"])
            if c.get("color"):
                return c["color"]
            c = self.code(c["parent"])
        if c and c.get("color"):
            return c["color"]
        tops = [x["id"] for x in self.d["codes"] if not x.get("parent")]
        return PALETTE[tops.index(c["id"]) % len(PALETTE)] if c and c["id"] in tops else "#e5e7eb"

    # -- codes ----------------------------------------------------------
    def ensure_code_path(self, path, description=None):
        parent = None
        code = None
        for name in [p.strip() for p in path.split(SEP.strip()) if p.strip()]:
            code = next((c for c in self.d["codes"]
                         if c["name"] == name and c.get("parent") == parent), None)
            if code is None:
                code = {"id": new_id(), "name": name, "parent": parent, "description": "",
                        "color": None, "created": now()}
                self.d["codes"].append(code)
            parent = code["id"]
        if code and description and not code.get("description"):
            code["description"] = description
        return code["id"] if code else None

    # -- sources --------------------------------------------------------
    def write_text(self, sid, track, text):
        sub = "anonymised" if track == "anon" else "identifiable"
        os.makedirs(os.path.join(self.folder, sub), exist_ok=True)
        rel = "%s/%s.txt" % (sub, sid)
        with open(os.path.join(self.folder, rel), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return rel

    def add_source(self, name, text, track):
        sid = new_id()
        src = {"id": sid, "name": name, "ident_name": name if track == "ident" else None,
               "anon": None, "ident": None, "media": None, "added": now()}
        src[track] = self.write_text(sid, track, text)
        self.d["sources"].append(src)
        return src

    def plan_transcripts(self, path, track, contains=""):
        """What importing these files into a track would do. Pairs a file with an
        existing source that lacks this track when their turn times agree."""
        files = []
        if os.path.isdir(path):
            for x in sorted(os.listdir(path)):
                if os.path.splitext(x)[1].lower() not in (".docx", ".txt", ".vtt") or x.startswith("~$"):
                    continue
                if contains and contains.lower() not in x.lower():
                    continue
                if track == "ident" and "anon" in x.lower():
                    continue
                files.append(os.path.join(path, x))
        elif os.path.isfile(path):
            files = [path]
        other = "ident" if track == "anon" else "anon"
        plan, taken = [], set()
        for f in files:
            try:
                text = read_transcript(f)
            except Exception as err:
                plan.append({"file": f, "name": os.path.basename(f), "action": "error", "why": str(err)})
                continue
            name = os.path.splitext(os.path.basename(f))[0]
            turns = parse_turns(text)
            item = {"file": f, "name": name, "turns": len(turns), "chars": len(text), "action": "new",
                    "target": None, "text": text,
                    "why": "check this file is anonymised" if track == "anon" and "anon" not in name.lower() else None}
            if track == "anon" and any(s.get("ident") and self.text(s, "ident") == text
                                       for s in self.d["sources"]):
                item.update(action="error", why="this is an identifiable transcript already in the project; "
                                                "it cannot be added as anonymised")
                plan.append(item)
                continue
            same = next((s for s in self.d["sources"] if s.get(track) and
                         (s["name"] if track == "anon" else s.get("ident_name") or s["name"]) == name), None)
            if same is not None:
                changed = self.text(same, track) != text
                item.update(action="update" if changed else "skip", target=same["id"])
                taken.add(same["id"])
                plan.append(item)
                continue
            # a source without this version whose turn times match: its other version
            best, best_sim = None, 0
            for s in self.d["sources"]:
                if s.get(track) or not s.get(other) or s["id"] in taken or len(turns) < 3:
                    continue
                sim = TurnMap(self.text(s, other), text).similarity()
                if sim > best_sim:
                    best, best_sim = s, sim
            if best is not None and best_sim >= 0.9:
                item.update(action="pair", target=best["id"])
                taken.add(best["id"])
                plan.append(item)
                continue
            # a source that already has this version under another name: a new build of it
            best, best_sim, how = None, 0, ""
            for s in self.d["sources"]:
                if not s.get(track) or s["id"] in taken or len(turns) < 3:
                    continue
                if s.get(other):
                    sim = TurnMap(self.text(s, other), text).similarity()
                    if sim >= 0.9 and sim > best_sim:
                        best, best_sim, how = s, sim, "matched by its turn times"
                if track == "anon" and best_sim < 0.9:
                    sim = same_wording(self.text(s, "anon"), text)
                    if sim >= 0.3 and sim > best_sim:
                        best, best_sim, how = s, sim, "matched by its wording"
            if best is not None:
                item.update(action="update", target=best["id"], rename=True,
                            why=how + ("; " + item["why"] if item.get("why") else ""))
                taken.add(best["id"])
            plan.append(item)
        return plan

    def remap_codings(self, src, old, new):
        """Move a source's codings from an old text to a new version of it."""
        tm = TurnMap(old, new)
        moved, lost = 0, []
        for c in self.d["codings"]:
            if c["source"] != src["id"]:
                continue
            sp = tm.span(c["start"], c["end"])
            if sp:
                c["start"], c["end"] = sp
                moved += 1
            else:
                c["lost"] = True
                lost.append({"code": self.code_path(c["code"]), "user": c["user"], "note": c.get("note", ""),
                             "text": old[c["start"]:c["end"]]})
        self.d["codings"] = [c for c in self.d["codings"] if not c.get("lost")]
        if lost:
            bdir = os.path.join(self.folder, "backups")
            os.makedirs(bdir, exist_ok=True)
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            with open(os.path.join(bdir, "lost-codings-%s-%s.json" % (stamp, src["id"][:8])), "w",
                      encoding="utf-8") as f:
                json.dump(lost, f, indent=1, ensure_ascii=False)
        return moved, len(lost)

    def apply_plan(self, plan, track):
        counts = Counter()
        for item in plan:
            if item["action"] == "update":
                src = self.source(item["target"])
                old = self.text(src, track)
                tdir = os.path.join(self.folder, "backups", "texts")
                os.makedirs(tdir, exist_ok=True)
                stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
                with open(os.path.join(tdir, "%s.%s.%s.txt" % (src["id"], track, stamp)), "w",
                          encoding="utf-8", newline="\n") as f:
                    f.write(old)
                if track == self.canon(src):
                    moved, lost = self.remap_codings(src, old, item["text"])
                    counts["codings carried over"] += moved
                    counts["codings lost"] += lost
                src[track] = self.write_text(src["id"], track, item["text"])
                if item.get("rename"):
                    src["name" if track == "anon" else "ident_name"] = item["name"]
                self._maps.clear()
                self._texts.clear()
            elif item["action"] == "new":
                self.add_source(item["name"], item["text"], track)
            elif item["action"] == "pair":
                src = self.source(item["target"])
                src[track] = self.write_text(src["id"], track, item["text"])
                if track == "ident":
                    src["ident_name"] = item["name"]
                else:                                   # an anonymised twin arrives: coding moves onto it
                    moved, lost = self.remap_codings(src, self.text(src, "ident"), item["text"])
                    counts["codings carried over"] += moved
                    counts["codings lost"] += lost
                    src["ident_name"] = src["ident_name"] or src["name"]
                    src["name"] = item["name"]
                self._maps.clear()
            counts[item["action"]] += 1
        self.save()
        return dict(counts)

    def attach_media(self, folder):
        media = []
        for x in sorted(os.listdir(folder)):
            stem, ext = os.path.splitext(x)
            if ext.lower() in VIDEO_EXT + AUDIO_EXT:
                media.append((name_key(stem), x, "video" if ext.lower() in VIDEO_EXT else "audio"))
        n = 0
        for s in self.d["sources"]:
            keys = [name_key(k) for k in (s.get("ident_name"), s["name"]) if k]
            hits = [m for m in media if any(k.startswith(m[0]) or m[0].startswith(k) for k in keys if k)]
            if hits:
                hits.sort(key=lambda m: (m[2] != "video", -len(m[0])))
                full = os.path.join(os.path.abspath(folder), hits[0][1])
                try:
                    rel = os.path.relpath(full, self.folder).replace(os.sep, "/")
                except ValueError:
                    rel = full
                s["media"] = {"path": rel, "kind": hits[0][2]}
                n += 1
        self.save()
        return n

    def study_folders(self, folder):
        """The pipeline's output folders inside a study folder, if present."""
        found = {}
        for x in os.listdir(folder):
            full = os.path.join(folder, x)
            if os.path.isdir(full) and x.lower() in ("nvivo", "identifiable"):
                found[x.lower()] = full
        return found

    def study_plan(self, folder):
        found = self.study_folders(folder)
        if "nvivo" not in found:
            raise ValueError("No nvivo folder in %s. A study folder is the one holding the pipeline's "
                             "nvivo and identifiable folders." % folder)
        return found, self.plan_transcripts(found["nvivo"], "anon")

    def study_import(self, folder):
        found, plan = self.study_plan(folder)
        out = {"anonymised": self.apply_plan(plan, "anon")}
        if "identifiable" in found:
            out["identifiable"] = self.apply_plan(self.plan_transcripts(found["identifiable"], "ident"), "ident")
        n = 0
        for sub in ("", "recordings", "media", "video", "raw"):
            d = os.path.join(folder, sub) if sub else folder
            if os.path.isdir(d) and any(os.path.splitext(x)[1].lower() in VIDEO_EXT + AUDIO_EXT
                                        for x in os.listdir(d)):
                n = max(n, self.attach_media(d))
        out["recordings attached"] = n
        return out

    def media_path(self, src):
        m = src.get("media")
        if not m:
            return None
        p = m["path"]
        return p if os.path.isabs(p) else os.path.normpath(os.path.join(self.folder, p))

    # -- views for the interface ---------------------------------------
    def summary(self):
        per_src, per_code = Counter(), Counter()
        for c in self.d["codings"]:
            per_src[c["source"]] += 1
            per_code[c["code"]] += 1
        d = self.d
        return {"name": d["name"], "folder": self.folder, "coder": d.get("coder", "Researcher"),
                "researchers": d.get("researchers", []), "version": VERSION,
                "sources": [{"id": s["id"], "name": s["name"], "ident_name": s.get("ident_name"),
                             "anon": bool(s.get("anon")), "ident": bool(s.get("ident")),
                             "media": (s.get("media") or {}).get("kind"),
                             "codings": per_src[s["id"]]} for s in d["sources"]],
                "codes": [{"id": c["id"], "name": c["name"], "parent": c.get("parent"),
                           "description": c.get("description", ""), "color": self.top_color(c["id"]),
                           "own_color": c.get("color"), "count": per_code[c["id"]]} for c in d["codes"]],
                "users": sorted({c["user"] for c in d["codings"]})}

    def source_view(self, sid, wanted):
        src = self.source(sid)
        track = self.track_for(src, wanted)
        text = self.text(src, track)
        blocks, is_transcript = blocks_of(text, self.d.get("researchers", []))
        if is_transcript and track == "ident" and src.get("anon"):
            # who is a researcher is decided on the anonymised track
            tm = self.tmap(src, "ident", "anon")
            anon_turns = parse_turns(self.text(src, "anon"), self.d.get("researchers", []))
            for i, b in enumerate(blocks):
                j = tm.pair.get(i)
                if j is not None and j < len(anon_turns):
                    b["researcher"] = anon_turns[j]["researcher"]
        codings = []
        for c in self.d["codings"]:
            if c["source"] != sid:
                continue
            sp = self.to_track(src, c["start"], c["end"], track)
            if sp:
                codings.append({"id": c["id"], "start": sp[0], "end": sp[1], "code": c["code"],
                                "user": c["user"], "note": c.get("note", ""), "created": c.get("created")})
        return {"id": sid, "name": src["ident_name"] if track == "ident" and src.get("ident_name") else src["name"],
                "track": track, "tracks": [t for t in ("anon", "ident") if src.get(t)],
                "transcript": is_transcript, "blocks": blocks, "codings": codings,
                "media": (src.get("media") or {}).get("kind"), "length": len(text)}

    def add_codings(self, sid, wanted, start, end, code_ids, note="", user=None):
        src = self.source(sid)
        track = self.track_for(src, wanted)
        sp = self.from_track(src, int(start), int(end), track)
        if not sp:
            raise ValueError("That selection has no counterpart in the anonymised text.")
        made = 0
        for cid in code_ids:
            if not self.code(cid):
                continue
            if any(c["source"] == sid and c["code"] == cid and c["start"] == sp[0] and c["end"] == sp[1]
                   for c in self.d["codings"]):
                continue
            self.d["codings"].append({"id": new_id(), "source": sid, "start": sp[0], "end": sp[1],
                                      "code": cid, "user": user or self.d.get("coder", "Researcher"),
                                      "created": now(), "note": note or ""})
            made += 1
        self.save()
        return made

    def extracts(self, cid, wanted, children=True):
        ids = self.descendants(cid) if children else {cid}
        out = []
        cache = {}
        for c in self.d["codings"]:
            if c["code"] not in ids:
                continue
            src = self.source(c["source"])
            if not src:
                continue
            track = self.track_for(src, wanted)
            sp = self.to_track(src, c["start"], c["end"], track)
            if not sp:
                continue
            if src["id"] not in cache:
                text = self.text(src, track)
                cache[src["id"]] = (text, parse_turns(text))
            text, turns = cache[src["id"]]
            i = bisect.bisect_right([t["start"] for t in turns], sp[0]) - 1
            turn = turns[i] if i >= 0 else None
            out.append({"id": c["id"], "source": src["id"],
                        "source_name": src["ident_name"] if track == "ident" and src.get("ident_name") else src["name"],
                        "start": sp[0], "end": sp[1], "text": text[sp[0]:sp[1]],
                        "ts": turn["ts"] if turn else "", "speaker": turn["speaker"] if turn else "",
                        "code": c["code"], "user": c["user"], "note": c.get("note", ""),
                        "created": c.get("created")})
        order = {s["id"]: i for i, s in enumerate(self.d["sources"])}
        out.sort(key=lambda e: (order.get(e["source"], 0), e["start"]))
        return out

    def units(self, src, track, stem):
        """The source's turns or paragraphs, tokenised (kept until the text changes)."""
        path = os.path.join(self.folder, src[track])
        key = (path, os.path.getmtime(path), stem, tuple(self.d.get("researchers", [])))
        if not hasattr(self, "_units"):
            self._units = {}
        if key not in self._units:
            if len(self._units) > 400:
                self._units.clear()
            blocks, _ = blocks_of(self.text(src, track), self.d.get("researchers", []))
            if track == "ident" and src.get("anon"):
                view = self.source_view(src["id"], "ident")
                blocks = view["blocks"]
            self._units[key] = [(b, Unit(b["text"], stem)) for b in blocks]
        return self._units[key]

    def search(self, query, wanted, scope="all", stem=True, name="", code="", within=(), sort="relevance",
               limit=2000):
        """Every turn (or paragraph) that satisfies the query, grouped by source.
        `within` holds earlier queries: only sources matching each of them somewhere are searched."""
        ast = parse_query(query)
        priors = [parse_query(w) for w in within if w.strip()]
        atoms = positive_atoms(ast, [])
        code_ids = self.descendants(code) if code and self.code(code) else None
        cands = []
        for src in self.d["sources"]:
            track = self.track_for(src, wanted)
            shown = src["ident_name"] if track == "ident" and src.get("ident_name") else src["name"]
            if name and name.lower() not in shown.lower():
                continue
            units = self.units(src, track, stem)
            if any(not any(u.holds(pr, stem) for _, u in units) for pr in priors):
                continue
            spans = None
            if code_ids is not None:
                spans = [self.to_track(src, c["start"], c["end"], track) for c in self.d["codings"]
                         if c["source"] == src["id"] and c["code"] in code_ids]
                spans = [sp for sp in spans if sp]
            cands.append((src, shown, units, spans))
        # document frequencies of the query's words, for ranking
        n_units = sum(len(u) for _, _, u, _ in cands) or 1
        total_len = sum(len(u.spans) for _, _, us, _ in cands for _, u in us) or 1
        avg = total_len / float(n_units)
        df = [0] * len(atoms)
        for _, _, units, _ in cands:
            for _, u in units:
                for k, a in enumerate(atoms):
                    if u.atom(a, stem):
                        df[k] += 1
        idf = [math.log(1 + (n_units - d + 0.5) / (d + 0.5)) for d in df]
        docs, unit_hits = [], 0
        for src, shown, units, spans in cands:
            hits = []
            for i, (b, u) in enumerate(units):
                if scope == "participants" and b["researcher"]:
                    continue
                if scope == "researchers" and not b["researcher"]:
                    continue
                if spans is not None and not any(s < b["o"] + len(b["text"]) and e > b["o"] for s, e in spans):
                    continue
                if not u.holds(ast, stem):
                    continue
                marks, score = set(), 0.0
                for k, a in enumerate(atoms):
                    occ = u.atom(a, stem)
                    for p, n in occ:
                        marks.add((u.spans[p][0], u.spans[p + n - 1][1]))
                    tf = len(occ)
                    if tf:
                        score += idf[k] * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(u.spans) / avg))
                hits.append({"i": i, "o": b["o"], "ts": b["ts"], "t": b["t"], "speaker": b["speaker"],
                             "researcher": b["researcher"], "text": b["text"], "spans": sorted(marks),
                             "score": round(score, 3)})
            if hits:
                unit_hits += len(hits)
                m = DATE_RX.search(src.get("ident_name") or src["name"]) or DATE_RX.search(src["name"])
                docs.append({"source": src["id"], "name": shown, "units": len(units), "hits": hits,
                             "media": bool(src.get("media")), "best": max(h["score"] for h in hits),
                             "date": "".join(m.groups()) if m else ""})
        if sort == "name":
            docs.sort(key=lambda d: d["name"].lower())
        elif sort == "hits":
            docs.sort(key=lambda d: -len(d["hits"]))
        elif sort == "date":
            docs.sort(key=lambda d: (d["date"] == "", [-ord(c) for c in d["date"]]))
        elif sort == "date_asc":
            docs.sort(key=lambda d: (d["date"] == "", d["date"]))
        else:
            docs.sort(key=lambda d: -d["best"])
        truncated = unit_hits > limit
        if truncated:
            left = limit
            for d in docs:
                d["hits"] = d["hits"][:max(0, left)]
                left -= len(d["hits"])
            docs = [d for d in docs if d["hits"]]
        return {"docs": docs, "unit_hits": unit_hits, "truncated": truncated, "read": ast.show(),
                "searched": len(cands), "dated": any(d["date"] for d in docs)}

    def context(self, sid, wanted, i, around=2):
        src = self.source(sid)
        track = self.track_for(src, wanted)
        view = self.source_view(sid, track)
        blocks = view["blocks"]
        lo, hi = max(0, i - around), min(len(blocks), i + around + 1)
        return {"name": view["name"], "media": view["media"], "transcript": view["transcript"],
                "blocks": [dict(blocks[k], i=k) for k in range(lo, hi)]}

    def matrix(self):
        m = defaultdict(Counter)
        for c in self.d["codings"]:
            m[c["code"]][c["source"]] += 1
        return {k: dict(v) for k, v in m.items()}

    # -- AI coding: anonymised text only -------------------------------
    def ai_export(self):
        out = os.path.join(self.folder, "ai_export")
        tdir = os.path.join(out, "turns")
        os.makedirs(tdir, exist_ok=True)
        for x in os.listdir(tdir):
            try:
                os.remove(os.path.join(tdir, x))
            except OSError:
                pass
        per_code = Counter(c["code"] for c in self.d["codings"])
        n = skipped = 0
        for src in self.d["sources"]:
            if not src.get("anon"):
                skipped += 1
                continue
            text = self.text(src, "anon")
            turns = parse_turns(text, self.d.get("researchers", []))
            fname = re.sub(r'[\\/:*?"<>|]+', "_", src["name"]) + ".txt"
            with open(os.path.join(tdir, fname), "w", encoding="utf-8") as f:
                f.write("SOURCE %s\nEach line: #turn  time  P (participant) or R (researcher)  "
                        "speaker: what was said\n\n" % src["name"])
                if turns:
                    for t in turns:
                        f.write("#%d %s %s %s: %s\n\n" % (t["n"], t["ts"], "R" if t["researcher"] else "P",
                                                         t["speaker"], text[t["body"]:t["end"]]))
                else:
                    f.write(text)
            n += 1
        with open(os.path.join(out, "codebook.md"), "w", encoding="utf-8") as f:
            f.write("# Existing codebook\n\n")
            if not self.d["codes"]:
                f.write("(no codes yet)\n")
            for c in sorted(self.d["codes"], key=lambda c: self.code_path(c["id"])):
                f.write("- **%s** (%d codings)%s\n" % (self.code_path(c["id"]), per_code[c["id"]],
                                                      ": " + c["description"] if c.get("description") else ""))
        with open(os.path.join(out, "README.txt"), "w", encoding="utf-8") as f:
            f.write("Qualcite AI export. This folder holds ANONYMISED text only and is the only part of\n"
                    "the project an AI may read. Do not open the identifiable/ folder, project.json's\n"
                    "ident fields, the recordings or any anonymisation table.\n\n"
                    "Write your codings to ai_export/codings.json (see codings.template.json), then\n"
                    "import them in Qualcite (AI coding page) or with: qualcite.py ai-import <project> <file>\n")
        template = {"codebook": [{"code": "Parent" + SEP + "Child", "description": "what belongs here"}],
                    "codings": [{"source": "source name", "t": "00:01:15", "from": "first words of the passage",
                                 "to": "its last words", "codes": ["Parent" + SEP + "Child"],
                                 "note": "optional reason"}]}
        with open(os.path.join(out, "codings.template.json"), "w", encoding="utf-8") as f:
            json.dump(template, f, indent=1)
        return {"folder": out, "sources": n, "skipped_no_anonymised_text": skipped,
                "codes": len(self.d["codes"])}

    def ai_import(self, spec, user=AI_USER):
        for entry in spec.get("codebook", []):
            self.ensure_code_path(entry["code"], entry.get("description"))
        srcs = {s["name"]: s for s in self.d["sources"] if s.get("anon")}
        failures, added, dupes = [], 0, 0
        per_code, per_code_src = Counter(), defaultdict(set)
        cache = {}
        for i, c in enumerate(spec.get("codings", []), 1):
            src = srcs.get(c.get("source"))
            if src is None:
                failures.append("coding %d: no anonymised source named %r" % (i, c.get("source")))
                continue
            if src["id"] not in cache:
                text = self.text(src, "anon")
                cache[src["id"]] = (text, parse_turns(text, self.d.get("researchers", [])))
            text, turns = cache[src["id"]]
            try:
                start, end = locate(text, turns, c)
            except ValueError as err:
                failures.append("coding %d (%s %s): %s" % (i, c["source"], c.get("n", c.get("t")), err))
                continue
            for path in c.get("codes", []):
                cid = self.ensure_code_path(path)
                if any(x["source"] == src["id"] and x["code"] == cid and x["start"] == start
                       and x["end"] == end for x in self.d["codings"]):
                    dupes += 1
                    continue
                self.d["codings"].append({"id": new_id(), "source": src["id"], "start": start, "end": end,
                                          "code": cid, "user": user, "created": now(),
                                          "note": c.get("note", "")})
                added += 1
                per_code[path] += 1
                per_code_src[path].add(src["id"])
        self.save()
        return {"added": added, "duplicates": dupes, "failures": failures, "user": user,
                "codes": [{"code": p, "codings": per_code[p], "sources": len(per_code_src[p])}
                          for p in sorted(per_code)], "n_sources": len(srcs)}

    # -- REFI-QDA (.qdpx): anonymised track only -----------------------
    def export_qdpx(self, out):
        ns = "urn:QDA-XML:project:1.0"
        ET.register_namespace("", ns)

        def q(t):
            return "{%s}%s" % (ns, t)
        root = ET.Element(q("Project"), {"name": self.d["name"], "origin": "Qualcite " + VERSION,
                                         "creationDateTime": self.d.get("created", now())})
        users = ET.SubElement(root, q("Users"))
        uid = {}
        for name in sorted({c["user"] for c in self.d["codings"]} | {self.d.get("coder", "Researcher")}):
            uid[name] = new_id()
            ET.SubElement(users, q("User"), {"guid": uid[name], "name": name})
        codes = ET.SubElement(ET.SubElement(root, q("CodeBook")), q("Codes"))

        def add_codes(parent_el, parent_id):
            for c in self.d["codes"]:
                if c.get("parent") == parent_id:
                    attrs = {"guid": c["id"], "name": c["name"], "isCodable": "true"}
                    if c.get("color"):
                        attrs["color"] = c["color"]
                    el = ET.SubElement(parent_el, q("Code"), attrs)
                    if c.get("description"):
                        ET.SubElement(el, q("Description")).text = c["description"]
                    add_codes(el, c["id"])
        add_codes(codes, None)
        sources = ET.SubElement(root, q("Sources"))
        files, n = {}, 0
        for s in self.d["sources"]:
            if not s.get("anon"):
                continue
            text = self.text(s, "anon")
            files["Sources/%s.txt" % s["id"]] = text
            el = ET.SubElement(sources, q("TextSource"), {"guid": s["id"], "name": s["name"],
                                                          "plainTextPath": "internal://%s.txt" % s["id"]})
            groups = defaultdict(list)
            for c in self.d["codings"]:
                if c["source"] == s["id"]:
                    groups[(c["start"], c["end"])].append(c)
            for (a, b), cs in sorted(groups.items()):
                sel = ET.SubElement(el, q("PlainTextSelection"), {
                    "guid": new_id(), "name": text[a:b][:60].replace("\n", " "),
                    "startPosition": str(a), "endPosition": str(b),
                    "creatingUser": uid[cs[0]["user"]], "creationDateTime": cs[0].get("created") or now()})
                notes = [c["note"] for c in cs if c.get("note")]
                if notes:
                    ET.SubElement(sel, q("Description")).text = " | ".join(notes)
                for c in cs:
                    cod = ET.SubElement(sel, q("Coding"), {"guid": c["id"], "creatingUser": uid[c["user"]],
                                                           "creationDateTime": c.get("created") or now()})
                    ET.SubElement(cod, q("CodeRef"), {"targetGUID": c["code"]})
            n += 1
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("project.qde", ET.tostring(root, encoding="utf-8", xml_declaration=True))
            for name, text in files.items():
                z.writestr(name, text)
        return n

    def import_qdpx(self, path):
        ns = "urn:QDA-XML:project:1.0"

        def q(t):
            return "{%s}%s" % (ns, t)
        with zipfile.ZipFile(path) as z:
            files = {n: z.read(n) for n in z.namelist()}
        qde = next(n for n in files if n.lower().endswith(".qde"))
        root = ET.fromstring(files[qde])
        by_base = {os.path.basename(n).lower(): n for n in files}
        users = {u.get("guid"): u.get("name") for u in root.iter(q("User"))}
        code_id = {}

        def walk(el, parent):
            for c in el:
                if c.tag != q("Code"):
                    continue
                existing = next((x for x in self.d["codes"]
                                 if x["name"] == c.get("name") and x.get("parent") == parent), None)
                if existing is None:
                    d = c.find(q("Description"))
                    existing = {"id": new_id(), "name": c.get("name") or "", "parent": parent,
                                "description": (d.text or "").strip() if d is not None else "",
                                "color": c.get("color"), "created": now()}
                    self.d["codes"].append(existing)
                code_id[c.get("guid")] = existing["id"]
                walk(c, existing["id"])
        cb = root.find(q("CodeBook"))
        if cb is not None and cb.find(q("Codes")) is not None:
            walk(cb.find(q("Codes")), None)
        n_src = n_cod = 0
        srcs = root.find(q("Sources"))
        for s in (srcs if srcs is not None else []):
            if s.tag != q("TextSource"):
                continue
            ref = s.get("plainTextPath") or ""
            name = by_base.get(os.path.basename(ref.split("://", 1)[-1]).lower())
            if not name:
                continue
            text = files[name].decode("utf-8-sig")
            src = next((x for x in self.d["sources"] if x["name"] == s.get("name") and x.get("anon")), None)
            if src is None:
                src = self.add_source(s.get("name") or "source", text, "anon")
                n_src += 1
            elif self.text(src, "anon") != text:
                continue
            for sel in s.findall(q("PlainTextSelection")):
                d = sel.find(q("Description"))
                for cod in sel.findall(q("Coding")):
                    ref = cod.find(q("CodeRef"))
                    cid = code_id.get(ref.get("targetGUID")) if ref is not None else None
                    if not cid:
                        continue
                    a, b = int(sel.get("startPosition")), int(sel.get("endPosition"))
                    if any(x["source"] == src["id"] and x["code"] == cid and x["start"] == a and x["end"] == b
                           for x in self.d["codings"]):
                        continue
                    self.d["codings"].append({
                        "id": new_id(), "source": src["id"], "start": a, "end": min(b, len(text)),
                        "code": cid, "user": users.get(cod.get("creatingUser")) or "Imported",
                        "created": cod.get("creationDateTime") or now(),
                        "note": (d.text or "").strip() if d is not None else ""})
                    n_cod += 1
        self.save()
        return {"sources": n_src, "codes": len(code_id), "codings": n_cod}


def list_folder(path, exts=()):
    """Folders (and files with the given extensions) in path, for the folder picker.
    An empty path lists the drives (Windows) or the root."""
    places = []
    home = os.path.expanduser("~")
    if os.path.isdir(home):
        places.append({"name": "Home", "path": home})
    if os.name == "nt":
        if hasattr(os, "listdrives"):
            drives = os.listdrives()
        else:
            drives = ["%s:\\" % c for c in "CDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.isdir("%s:\\" % c)]
        places += [{"name": d.rstrip("\\"), "path": d} for d in drives]
    else:
        places.append({"name": "/", "path": "/"})
    path = (path or "").strip().strip('"')
    if not path:
        return {"path": "", "parent": None, "dirs": [p for p in places if p["name"] != "Home"],
                "files": [], "places": places}
    path = os.path.abspath(os.path.expanduser(path))
    while path and not os.path.isdir(path):            # a file, or a folder that does not exist yet
        up = os.path.dirname(path)
        if up == path:
            break
        path = up
    parent = os.path.dirname(path.rstrip("\\/")) if len(path.rstrip("\\/")) > 2 else ""
    if parent == path or not path.rstrip("\\/"):
        parent = ""
    dirs, files, error = [], [], None
    try:
        with os.scandir(path) as it:
            for e in it:
                if e.name.startswith((".", "$", "~$")):
                    continue
                try:
                    if e.is_dir():
                        dirs.append({"name": e.name, "path": e.path})
                    elif exts and os.path.splitext(e.name)[1].lower() in exts:
                        files.append({"name": e.name, "path": e.path})
                except OSError:
                    continue
    except OSError as err:
        error = "Cannot open this folder: %s" % (err.strerror or err)
    dirs.sort(key=lambda d: d["name"].lower())
    files.sort(key=lambda d: d["name"].lower())
    return {"path": path, "parent": parent, "dirs": dirs, "files": files, "places": places, "error": error}


# ==========================================================================
# Preparing transcripts: Zoom .vtt -> anonymised -> readable turns -> Qualcite
# ==========================================================================
PIPE = os.path.join(APP_DIR, "pipeline")
PIPE_MODULES = {}


def have_module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def pipe_module(name):
    """One of the bundled pipeline scripts, loaded as a module."""
    if name not in PIPE_MODULES:
        spec = importlib.util.spec_from_file_location("qualcite_" + name, os.path.join(PIPE, name + ".py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        PIPE_MODULES[name] = mod
    return PIPE_MODULES[name]


class Prep:
    """The steps that turn raw Zoom transcripts into a Qualcite project. The
    anonymising and turn-building are done by the bundled pipeline scripts,
    unchanged; this class runs them in the project's `prep` folder and brings
    the result into the project. Nothing here prints or returns transcript
    text: script output is counts and anonymised file names."""

    def __init__(self, proj):
        self.p = proj
        self.dir = os.path.join(proj.folder, "prep")
        self.anonymisation = os.path.join(self.dir, "_anonymisation")
        self.table = os.path.join(self.anonymisation, "Anonymisation_Table.xlsx")
        self.review = os.path.join(self.anonymisation, "Anonymisation_Review.xlsx")
        self.audit = os.path.join(self.anonymisation, "audit")
        self.anon = os.path.join(self.dir, "anonymised")
        self.work = os.path.join(self.dir, "_nvivo_work")
        self.nvivo = os.path.join(proj.folder, "NVivo-formatted-transcripts")
        self.cfg = proj.d.setdefault("prep", {"raw": "", "media": ""})
        self.marker = os.path.join(self.dir, "supplied.json")

    SKIPPABLE = (2, 3, 4, 5)                               # steps 1 and 6 are always needed

    def skips(self):
        return [n for n in self.cfg.get("skip") or [] if n in self.SKIPPABLE]

    def made_here(self):
        """Names of the anonymised transcripts that step 3 wrote in this project."""
        try:
            with open(os.path.join(self.audit, "manifest.json"), encoding="utf-8") as f:
                names = list(json.load(f))
        except (OSError, ValueError):
            return []
        return [n for n in names if os.path.exists(os.path.join(self.anon, n))]

    def supplied(self):
        try:
            with open(self.marker, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def set_skip(self, steps):
        new = set()
        for n in steps or []:
            try:
                n = int(n)
            except (TypeError, ValueError):
                continue
            if n in self.SKIPPABLE:
                new.add(n)
        if 3 in new and 3 not in self.skips():
            made = self.made_here()
            if made:
                raise ValueError("Step 3 has already anonymised %d transcript(s) in this project, and they stay in "
                                 "use. If you only want the step out of the way, fold it instead. Skipping it is "
                                 "for transcripts that were anonymised before they reached Qualcite; start a new "
                                 "project for those." % len(made))
        if 3 in new:
            new.add(2)                                     # no anonymising, so no table to build
        self.cfg["skip"] = sorted(new)

    def take_supplied(self):
        """Step 3 is skipped: the .vtt files in the step 1 folder are taken as
        already anonymised and copied into prep/anonymised under the names the
        later steps expect. Never overwrites a transcript that step 3 made."""
        raw = self.raw()
        made, marker = set(self.made_here()), self.supplied()
        plan = {}
        for path in sorted(glob.glob(os.path.join(raw, "*.vtt"))):
            st = os.path.splitext(os.path.basename(path))[0]
            name = (st if st.lower().endswith("_anon") else st + "_anon") + ".vtt"
            if name in plan:
                raise ValueError("The step 1 folder holds both %s and %s. That looks like raw transcripts beside "
                                 "anonymised ones. Point step 1 at a folder holding only the anonymised files."
                                 % (os.path.basename(plan[name]), os.path.basename(path)))
            plan[name] = path
        os.makedirs(self.anon, exist_ok=True)
        copied = 0
        for name, path in plan.items():
            out = os.path.join(self.anon, name)
            if name in made or (os.path.exists(out) and name not in marker):
                raise ValueError("%s is already in this project's prep/anonymised folder and did not come from "
                                 "skipping step 3, so it was left alone. Untick Skip on step 3." % name)
            sig = [os.path.getsize(path), int(os.path.getmtime(path))]
            if (marker.get(name) or {}).get("sig") != sig or not os.path.exists(out):
                shutil.copyfile(path, out)
                copied += 1
            marker[name] = {"from": path, "sig": sig}
        with open(self.marker, "w", encoding="utf-8") as f:
            json.dump(marker, f, indent=1)
        return len(plan), copied

    def raw(self):
        raw = self.cfg.get("raw") or ""
        if not raw or not os.path.isdir(raw):
            raise ValueError("Choose the folder holding the Zoom transcripts first (step 1).")
        return raw

    def run(self, script, *args):
        os.makedirs(self.dir, exist_ok=True)
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        try:
            r = subprocess.run([sys.executable, "-B", os.path.join(PIPE, script)] + list(args), cwd=self.dir,
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=1800, env=env)
        except subprocess.TimeoutExpired:
            return {"ok": False, "out": "This step took more than 30 minutes and was stopped."}
        out = (r.stdout or "").strip()
        if (r.stderr or "").strip():
            out += ("\n" if out else "") + r.stderr.strip()
        return {"ok": r.returncode == 0, "out": out}

    def status(self):
        raw = self.cfg.get("raw") or ""
        n_raw = len(glob.glob(os.path.join(raw, "*.vtt"))) if raw and os.path.isdir(raw) else 0
        files = []
        for path in sorted(glob.glob(os.path.join(self.anon, "*_anon.vtt"))):
            st = os.path.splitext(os.path.basename(path))[0]
            wd = os.path.join(self.work, st)
            final = os.path.join(wd, "rows.final.json")
            mech = None
            if os.path.exists(final):
                try:
                    with open(final, encoding="utf-8") as f:
                        mech = bool(json.load(f).get("mechanical"))
                except (OSError, ValueError):
                    mech = None
            files.append({"name": st, "chunks": len(glob.glob(os.path.join(wd, "chunk-*.md"))),
                          "rows": len(glob.glob(os.path.join(wd, "rows-*.json"))),
                          "built": os.path.exists(final), "mechanical": mech,
                          "in_project": any(s["name"] == st for s in self.p.d["sources"])})
        return {"folder": self.dir, "raw": raw, "raw_found": bool(raw) and os.path.isdir(raw), "n_raw": n_raw,
                "media": self.cfg.get("media") or "", "review": os.path.exists(self.review),
                "table": os.path.exists(self.table), "files": files,
                "openpyxl": have_module("openpyxl"), "docx": have_module("docx"),
                "skip": self.skips(), "supplied": len(self.supplied()) if 3 in self.skips() else 0,
                "nvivo_folder": self.nvivo,
                "nvivo_docs": len(glob.glob(os.path.join(self.nvivo, "*_NVivo.docx")))}

    def open(self, what):
        target = {"review": self.review, "table": self.table, "audit": self.audit, "anonymised": self.anon,
                  "check": os.path.join(self.audit, "table_check.md"), "nvivo": self.nvivo,
                  "prep": self.dir}.get(what)
        if not target or not os.path.exists(target):
            raise ValueError("That has not been made yet.")
        if hasattr(os, "startfile"):
            os.startfile(target)                       # opens in Excel / File Explorer on this computer
            return {"opened": True, "path": target}
        return {"opened": False, "path": target}

    def do(self, action, d):
        if action == "set":
            for k in ("raw", "media"):
                if k in d:
                    v = (d[k] or "").strip().strip('"')
                    if v and not os.path.isdir(v):
                        raise ValueError("No folder at %s" % v)
                    self.cfg[k] = v
            if "skip" in d:
                self.set_skip(d["skip"])
            self.p.save()
            raw = self.cfg.get("raw") or ""
            if 3 in self.skips() and raw and os.path.isdir(raw):
                self.take_supplied()
            return self.status()
        if action == "open":
            return self.open(d.get("what"))
        skip = self.skips()
        if action == "apply" and 3 in skip:
            raise ValueError("Step 3 is set to be skipped: the transcripts are taken as already anonymised. "
                             "Untick Skip on step 3 to anonymise them here.")
        if action in ("prepare", "rowcheck", "finish") and 3 in skip:
            self.take_supplied()
        if action in ("scan", "build", "check", "apply", "add") and not have_module("openpyxl"):
            raise ValueError("This step needs the Python package openpyxl. Double-click "
                             "Install-pipeline-requirements.cmd in the tools folder inside the Qualcite folder, then try again.")
        if action == "scan":
            return self.run("anon_table.py", "scan", self.raw(), "--table", self.table)
        if action == "build":
            return self.run("anon_table.py", "build", "--table", self.table)
        if action == "check":
            return self.run("anon_table.py", "check", "--table", self.table)
        if action == "apply":
            return self.run("anonymise_vtt.py", self.raw(), "--table", self.table, "--out", self.anon,
                            "--audit", self.audit)
        if action == "add":
            term, sub = (d.get("term") or "").strip(), (d.get("substitution") or "").strip()
            sheet = (d.get("sheet") or "").strip()
            if not term or not sheet or (not sub and not sheet.lower().startswith("retained")):
                raise ValueError("A row needs a sheet, the term as it appears, and what to replace it with.")
            return self.run("anon_table.py", "add", "--table", self.table, "--sheet", sheet, "--term", term,
                            "--substitution", sub or term, "--form", (d.get("form") or "").strip())
        if action == "prepare":
            return self.run("nvivo_build.py", "prepare", self.anon, "--work", self.work)
        if action == "rowcheck":
            return self.run("nvivo_build.py", "build", self.anon, "--work", self.work, "--out",
                            os.path.join(self.dir, "_check"), "--check")
        if action == "finish":
            return self.finish(d.get("mode") == "mechanical" or 5 in skip, bool(d.get("docx")),
                               bool(d.get("ident_docx")))
        raise KeyError(action)

    def finish(self, mechanical, docx, ident_docx):
        """Build the turns and bring both versions into the project. Qualcite reads
        the turns directly; Word transcripts are an optional extra it never uses."""
        nb = pipe_module("nvivo_build")
        files = nb.inputs(self.anon)
        skipped3 = 3 in self.skips()
        if not files:
            raise ValueError("No .vtt transcripts were found in the step 1 folder." if skipped3 else
                             "There are no anonymised transcripts yet (step 3).")
        manifest = {}
        try:
            with open(os.path.join(self.audit, "manifest.json"), encoding="utf-8") as f:
                manifest = json.load(f)
        except (OSError, ValueError):
            pass
        docx = docx and have_module("docx")
        stage = os.path.join(self.dir, "_qualcite_in")
        tmp = {"anon": os.path.join(stage, "anonymised"), "ident": os.path.join(stage, "identifiable")}
        for folder in tmp.values():
            os.makedirs(folder, exist_ok=True)
            for x in os.listdir(folder):
                os.remove(os.path.join(folder, x))
        lines, built_n, twins, n_docx = [], 0, 0, 0

        def as_text(rows):
            return "\n\n".join("[%s] %s: %s" % (r["time"], r["speaker"] or "Speaker", r["content"])
                               for r in rows) + "\n"
        for path in files:
            st = nb.stem_of(path)
            cues = nb.read_vtt(path)
            wd = os.path.join(self.work, st)
            if mechanical:
                rows = nb.mechanical_rows(cues)
            else:
                rows, src = nb.load_rows(wd)
                if not src:
                    lines.append("%s: not tidied yet, so left out. Have Claude tidy it, or choose the no-AI option." % st)
                    continue
            built, errors, warnings = nb.validate(cues, rows)
            if errors:
                lines.append("%s: %d problem(s) in the tidied turns, so left out:" % (st, len(errors)))
                lines.extend("    " + e for e in errors[:12])
                continue
            os.makedirs(wd, exist_ok=True)
            with open(os.path.join(wd, "rows.final.json"), "w", encoding="utf-8") as f:
                json.dump({"source": os.path.abspath(path), "mechanical": mechanical,
                           "rows": [{"cue": r["cue"], "last": r["last"], "time": r["time"]} for r in built]},
                          f, indent=0)
            with open(os.path.join(tmp["anon"], st + ".txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(as_text(built))
            built_n += 1
            note = "%s: %d turns" % (st, len(built)) + (", %d warning(s)" % len(warnings) if warnings else "")
            # the identifiable twin: the same turns and times over the raw words
            info = manifest.get(os.path.basename(path)) or {}
            raw = info.get("raw")
            twin_rows = None
            if raw and os.path.exists(raw):
                rcues = nb.read_vtt(raw)
                if len(rcues) >= built[-1]["last"] and all(
                        abs(nb.time_ms(rcues[r["cue"] - 1]["start"]) - nb.time_ms(r["time"])) < 1000 for r in built):
                    twin_rows = [{"time": r["time"], "speaker": rcues[r["cue"] - 1]["speaker"],
                                  "content": nb.mechanical_text([x["text"] for x in rcues[r["cue"] - 1:r["last"]]])}
                                 for r in built]
                    with open(os.path.join(tmp["ident"], nb.stem_of(raw) + ".txt"), "w", encoding="utf-8",
                              newline="\n") as f:
                        f.write(as_text(twin_rows))
                    twins += 1
            if twin_rows is None and skipped3:
                note += "; anonymised only (step 3 was skipped)"
            elif twin_rows is None:
                note += "; no identifiable version (its Zoom transcript was not found or does not match)"
            if docx:
                os.makedirs(self.nvivo, exist_ok=True)
                nb.write_docx(os.path.join(self.nvivo, st + "_NVivo.docx"), built)
                nb.write_corpus(os.path.join(self.nvivo, "txt", st + ".txt"), built,
                                lambda sp: bool(nb.DEFAULT_STRIP.match(sp)))
                n_docx += 1
                if ident_docx and twin_rows:
                    os.makedirs(os.path.join(self.nvivo, "identifiable"), exist_ok=True)
                    nb.write_docx(os.path.join(self.nvivo, "identifiable", nb.stem_of(raw) + "_NVivo.docx"),
                                  twin_rows)
            lines.append(note)
        done = {}
        if built_n:
            done["anonymised"] = self.p.apply_plan(self.p.plan_transcripts(tmp["anon"], "anon"), "anon")
            if twins:
                done["identifiable"] = self.p.apply_plan(self.p.plan_transcripts(tmp["ident"], "ident"), "ident")
            media = self.cfg.get("media") or self.cfg.get("raw") or ""
            if media and os.path.isdir(media):
                done["recordings attached"] = self.p.attach_media(media)
        for folder in tmp.values():
            for x in os.listdir(folder):
                try:
                    os.remove(os.path.join(folder, x))
                except OSError:
                    pass
        return {"ok": built_n > 0, "out": "\n".join(lines), "done": done, "built": built_n, "twins": twins,
                "nvivo_docs": n_docx, "nvivo_folder": self.nvivo if n_docx else ""}


def find_ci(hay, needle, start=0):
    i = hay.find(needle, start)
    return i if i >= 0 else hay.lower().find(needle.lower(), start)


def locate(text, turns, c):
    if "n" in c:
        cands = [t for t in turns if t["n"] == int(c["n"])]
    else:
        cands = [t for t in turns if t["ts"] == str(c.get("t", ""))[:8]]
    if not cands:
        raise ValueError("no turn there")
    cands = [t for t in cands if not t["researcher"]]
    if not cands:
        raise ValueError("that turn is a researcher's; only participants' words are coded")
    if c.get("whole"):
        return cands[0]["body"], cands[0]["end"]
    first = c.get("quote") or c.get("from")
    if not first:
        raise ValueError("needs 'quote', 'from' (+ 'to') or 'whole'")
    for t in cands:
        body = text[t["body"]:t["end"]]
        i = find_ci(body, first)
        if i < 0:
            continue
        j = i + len(first)
        if c.get("to") and not c.get("quote"):
            k = find_ci(body, c["to"], i)
            if k < 0:
                raise ValueError("'to' text not found after 'from' in the turn")
            j = max(j, k + len(c["to"]))
        return t["body"] + i, t["body"] + j
    raise ValueError("text not found in the turn: %r" % first[:50])


# ==========================================================================
# Registry of projects on this computer
# ==========================================================================
class Registry:
    def __init__(self):
        self.lock = threading.RLock()
        self.open = {}

    def read(self):
        for path in (REGISTRY,) + OLD_REGISTRIES:        # older versions kept the list beside the program
            try:
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                continue
        return []

    def write(self, items):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(REGISTRY, "w", encoding="utf-8") as f:
            json.dump(items, f, indent=1)

    @staticmethod
    def pid(folder):
        return hashlib.sha1(os.path.normcase(os.path.abspath(folder)).encode("utf-8")).hexdigest()[:10]

    def listing(self):
        out = []
        for folder in self.read():
            ok = os.path.isfile(os.path.join(folder, "project.json"))
            name = os.path.basename(folder)
            if ok:
                try:
                    with open(os.path.join(folder, "project.json"), encoding="utf-8") as f:
                        name = json.load(f).get("name", name)
                except (OSError, ValueError):
                    ok = False
            out.append({"id": self.pid(folder), "folder": folder, "name": name, "found": ok})
        return out

    def add(self, folder, name=None):
        folder = os.path.abspath(os.path.expanduser(folder.strip().strip('"')))
        with self.lock:
            proj = Project(folder, create_name=name or os.path.basename(folder) or "Project")
            items = self.read()
            if not any(self.pid(x) == self.pid(folder) for x in items):
                items.append(folder)
                self.write(items)
            proj.backup()
            self.open[self.pid(folder)] = proj
        return self.pid(folder)

    def remove(self, pid):
        with self.lock:
            self.write([x for x in self.read() if self.pid(x) != pid])
            self.open.pop(pid, None)

    def get(self, pid):
        with self.lock:
            if pid not in self.open:
                folder = next((x for x in self.read() if self.pid(x) == pid), None)
                if not folder:
                    raise KeyError("No such project")
                self.open[pid] = Project(folder)
                self.open[pid].backup()
            return self.open[pid].fresh()


REG = Registry()


# ==========================================================================
# HTTP
# ==========================================================================
class Handler(BaseHTTPRequestHandler):
    server_version = "Qualcite/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    # -- plumbing -------------------------------------------------------
    def local_only(self):
        host = (self.headers.get("Host") or "").split(":")[0].strip("[]").lower()
        return host in ("localhost", "127.0.0.1", "::1")

    def send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def fail(self, status, message):
        self.send_json({"error": message}, status)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def send_file(self, path, download=None):
        if not os.path.isfile(path):
            return self.fail(404, "Not found")
        size = os.path.getsize(path)
        start, end, part = 0, size - 1, False
        m = re.match(r"bytes=(\d*)-(\d*)$", (self.headers.get("Range") or "").strip())
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
            else:
                start = max(0, size - int(m.group(2)))
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            part = True
        ctype = TYPES.get(os.path.splitext(path)[1].lower()) or mimetypes.guess_type(path)[0] \
            or "application/octet-stream"
        self.send_response(206 if part else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "no-store")
        if part:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        if download:
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % download)
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(262144, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    # -- routing --------------------------------------------------------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.local_only():
            return self.fail(403, "Qualcite answers on this computer only.")
        url = urlparse(self.path)
        multi = parse_qs(url.query)
        path, qs = unquote(url.path), {k: v[0] for k, v in multi.items()}
        qs["within[]"] = multi.get("within", [])
        try:
            if path in ("/", "/index.html"):
                return self.send_file(os.path.join(APP_DIR, "ui", "index.html"))
            if path == "/favicon.ico":
                self.send_response(204)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path.startswith("/ui/"):
                name = os.path.basename(path)
                return self.send_file(os.path.join(APP_DIR, "ui", name))
            if path == "/api/ping":                   # lets a second start recognise a running Qualcite
                return self.send_json({"app": "Qualcite", "version": VERSION})
            if path == "/api/projects":
                return self.send_json({"projects": REG.listing(), "version": VERSION})
            if path == "/api/fs":
                exts = tuple(x for x in qs.get("ext", "").lower().split(",") if x)
                return self.send_json(list_folder(qs.get("path", ""), exts))
            m = re.match(r"/api/p/(\w+)/(.*)$", path)
            if m:
                return self.project_get(REG.get(m.group(1)), m.group(2), qs)
            m = re.match(r"/media/(\w+)/([\w-]+)$", path)
            if m:
                proj = REG.get(m.group(1))
                src = proj.source(m.group(2))
                mp = proj.media_path(src) if src else None
                if not mp:
                    return self.fail(404, "No recording for this source")
                return self.send_file(mp)
            return self.fail(404, "Not found")
        except KeyError as err:
            return self.fail(404, str(err).strip("'"))
        except Exception as err:                         # keep the server alive, tell the page
            return self.fail(500, "%s: %s" % (type(err).__name__, err))

    def do_POST(self):
        if not self.local_only():
            return self.fail(403, "Qualcite answers on this computer only.")
        if self.headers.get("X-Qualcite") != "1":         # blocks cross-site form posts
            return self.fail(403, "Missing X-Qualcite header")
        path = unquote(urlparse(self.path).path)
        try:
            data = self.body()
            if path == "/api/projects":
                return self.send_json({"id": REG.add(data["folder"], data.get("name"))})
            if path == "/api/projects/remove":
                REG.remove(data["id"])
                return self.send_json({"ok": True})
            m = re.match(r"/api/p/(\w+)/(.*)$", path)
            if m:
                proj = REG.get(m.group(1))
                with proj.lock:
                    return self.project_post(proj, m.group(2), data)
            return self.fail(404, "Not found")
        except KeyError as err:
            return self.fail(400, "Missing or unknown: %s" % str(err).strip("'"))
        except (ValueError, OSError) as err:
            return self.fail(400, str(err))
        except Exception as err:
            return self.fail(500, "%s: %s" % (type(err).__name__, err))

    def project_get(self, p, what, qs):
        track = qs.get("track", "anon")
        if what == "summary":
            return self.send_json(p.summary())
        if what == "prep/status":
            return self.send_json(Prep(p).status())
        m = re.match(r"source/([\w-]+)$", what)
        if m:
            if not p.source(m.group(1)):
                return self.fail(404, "No such source")
            return self.send_json(p.source_view(m.group(1), track))
        m = re.match(r"code/([\w-]+)/extracts$", what)
        if m:
            return self.send_json({"extracts": p.extracts(m.group(1), track, qs.get("children", "1") == "1")})
        if what in ("search", "search.csv"):
            try:
                r = p.search(qs.get("q", ""), track, qs.get("scope", "all"), qs.get("stem", "1") != "0",
                             qs.get("name", ""), qs.get("code", ""), qs.get("within[]", []),
                             qs.get("sort", "relevance"), 20000 if what.endswith(".csv") else 2000)
            except QueryError as err:
                return self.fail(400, "Query: %s" % err)
            if what == "search":
                r["sorts"] = SORTS
                return self.send_json(r)
            out = io.StringIO()
            w = csv.writer(out, lineterminator="\r\n")
            w.writerow(["source", "time", "speaker", "role", "text", "query"])
            for d in r["docs"]:
                for h in d["hits"]:
                    w.writerow([d["name"], h["ts"], h["speaker"], "researcher" if h["researcher"] else "participant",
                                h["text"], qs.get("q", "")])
            data = ("\ufeff" + out.getvalue()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="qualcite-search.csv"')
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if what == "context":
            return self.send_json(p.context(qs["source"], track, int(qs.get("i", 0))))
        if what == "matrix":
            return self.send_json(p.matrix())
        if what == "export.qdpx":
            out = os.path.join(p.folder, "exports")
            os.makedirs(out, exist_ok=True)
            name = re.sub(r"[^\w.-]+", "_", p.d["name"]) + ".qdpx"
            p.export_qdpx(os.path.join(out, name))
            return self.send_file(os.path.join(out, name), download=name)
        return self.fail(404, "Not found")

    def project_post(self, p, what, d):
        if what.startswith("prep/"):
            return self.send_json(Prep(p).do(what[5:], d))
        if what == "coding":
            n = p.add_codings(d["source"], d.get("track", "anon"), d["start"], d["end"], d["codes"],
                              d.get("note", ""))
            return self.send_json({"added": n})
        if what == "coding/delete":
            ids = set(d["ids"])
            p.d["codings"] = [c for c in p.d["codings"] if c["id"] not in ids]
            p.save()
            return self.send_json({"ok": True})
        if what == "coding/update":
            for c in p.d["codings"]:
                if c["id"] == d["id"]:
                    c["note"] = d.get("note", "")
            p.save()
            return self.send_json({"ok": True})
        if what == "code":
            name = (d.get("name") or "").strip()
            if not name:
                raise ValueError("A code needs a name.")
            parent = d.get("parent") or None
            if any(c["name"].lower() == name.lower() and c.get("parent") == parent for c in p.d["codes"]):
                raise ValueError("There is already a code called %r there." % name)
            code = {"id": new_id(), "name": name, "parent": parent,
                    "description": d.get("description", ""), "color": d.get("color") or None, "created": now()}
            p.d["codes"].append(code)
            p.save()
            return self.send_json({"id": code["id"]})
        if what == "code/update":
            code = p.code(d["id"])
            if not code:
                raise KeyError("code")
            if "parent" in d:
                parent = d["parent"] or None
                if parent and parent in p.descendants(code["id"]):
                    raise ValueError("A code cannot be moved under itself.")
                code["parent"] = parent
            for k in ("name", "description", "color"):
                if k in d:
                    code[k] = d[k] if k != "name" else (d[k].strip() or code["name"])
            p.save()
            return self.send_json({"ok": True})
        if what == "code/delete":
            ids = p.descendants(d["id"])
            p.d["codes"] = [c for c in p.d["codes"] if c["id"] not in ids]
            p.d["codings"] = [c for c in p.d["codings"] if c["code"] not in ids]
            p.save()
            return self.send_json({"ok": True})
        if what == "code/merge":
            src, dst = d["from"], d["into"]
            if src == dst or dst in p.descendants(src):
                raise ValueError("Choose a different code to merge into.")
            have = {(c["source"], c["start"], c["end"]) for c in p.d["codings"] if c["code"] == dst}
            keep = []
            for c in p.d["codings"]:
                if c["code"] == src:
                    if (c["source"], c["start"], c["end"]) in have:
                        continue
                    c["code"] = dst
                keep.append(c)
            p.d["codings"] = keep
            for c in p.d["codes"]:
                if c.get("parent") == src:
                    c["parent"] = dst
            p.d["codes"] = [c for c in p.d["codes"] if c["id"] != src]
            p.save()
            return self.send_json({"ok": True})
        if what == "settings":
            for k in ("name", "coder"):
                if d.get(k):
                    p.d[k] = d[k].strip()
            if "researchers" in d:
                p.d["researchers"] = [x.strip() for x in d["researchers"] if x.strip()]
            p.save()
            return self.send_json({"ok": True})
        if what == "source/update":
            src = p.source(d["id"])
            if "media" in d:
                path = (d["media"] or "").strip().strip('"')
                if not path:
                    src["media"] = None
                else:
                    if not os.path.isfile(path):
                        raise ValueError("No file at %s" % path)
                    ext = os.path.splitext(path)[1].lower()
                    try:
                        rel = os.path.relpath(path, p.folder).replace(os.sep, "/")
                    except ValueError:
                        rel = path
                    src["media"] = {"path": rel, "kind": "audio" if ext in AUDIO_EXT else "video"}
            if d.get("name"):
                src["name"] = d["name"].strip()
            p.save()
            return self.send_json({"ok": True})
        if what == "source/delete":
            sid = d["id"]
            p.d["sources"] = [s for s in p.d["sources"] if s["id"] != sid]
            p.d["codings"] = [c for c in p.d["codings"] if c["source"] != sid]
            p.save()
            return self.send_json({"ok": True})
        if what in ("import/scan", "import/apply"):
            path = d["path"].strip().strip('"')
            track = d["track"]
            if track not in ("anon", "ident"):
                raise ValueError("track must be anon or ident")
            if not os.path.exists(path):
                raise ValueError("Nothing at %s" % path)
            plan = p.plan_transcripts(path, track, d.get("contains", ""))
            if what == "import/apply":
                return self.send_json({"done": p.apply_plan(plan, track)})
            names = {s["id"]: s["name"] for s in p.d["sources"]}
            return self.send_json({"plan": [{"name": i["name"], "turns": i.get("turns"),
                                             "action": i["action"], "why": i.get("why"),
                                             "target": names.get(i.get("target"))} for i in plan]})
        if what == "import/study":
            path = d["path"].strip().strip('"')
            if not os.path.isdir(path):
                raise ValueError("No folder at %s" % path)
            if d.get("apply"):
                return self.send_json({"done": p.study_import(path)})
            found, plan = p.study_plan(path)
            names = {s["id"]: s["name"] for s in p.d["sources"]}
            return self.send_json({"identifiable": "identifiable" in found,
                                   "plan": [{"name": i["name"], "turns": i.get("turns"), "action": i["action"],
                                             "why": i.get("why"), "target": names.get(i.get("target"))}
                                            for i in plan]})
        if what == "import/media":
            path = d["path"].strip().strip('"')
            if not os.path.isdir(path):
                raise ValueError("No folder at %s" % path)
            return self.send_json({"attached": p.attach_media(path)})
        if what == "import/qdpx":
            path = d["path"].strip().strip('"')
            if not os.path.isfile(path):
                raise ValueError("No file at %s" % path)
            return self.send_json(p.import_qdpx(path))
        if what == "ai/export":
            return self.send_json(p.ai_export())
        if what == "ai/import":
            if d.get("json") is not None:
                spec = d["json"] if isinstance(d["json"], dict) else json.loads(d["json"])
            else:
                path = (d.get("path") or os.path.join(p.folder, "ai_export", "codings.json")).strip().strip('"')
                if not os.path.isfile(path):
                    raise ValueError("No file at %s" % path)
                with open(path, encoding="utf-8") as f:
                    spec = json.load(f)
            return self.send_json(p.ai_import(spec, d.get("user") or AI_USER))
        return self.fail(404, "Not found")


# ==========================================================================
# Command line
# ==========================================================================
def paint_console():
    """Give the server window Qualcite's blue background (#0b5cad) with white text."""
    try:
        if not sys.stdout.isatty():
            return False
        if os.name == "nt":
            import ctypes
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if not k.GetConsoleMode(h, ctypes.byref(mode)):
                return False
            if not k.SetConsoleMode(h, mode.value | 0x0004):     # virtual terminal sequences
                return False                                     # older console: Qualcite.cmd's colour stays
        sys.stdout.write("\x1b[48;2;11;92;173m\x1b[97m\x1b[2J\x1b[H")
        sys.stdout.flush()
        return True
    except Exception:
        return False


def console_link(url, on):
    """The address as a clickable, underlined link where the window supports it (OSC 8)."""
    if not on:
        return url
    return "\x1b]8;;%s\x1b\\\x1b[4m%s\x1b[24m\x1b]8;;\x1b\\" % (url, url)


def _win_console():
    """ctypes definitions for reading mouse clicks and keys in the Windows console."""
    import ctypes
    from ctypes import wintypes

    class COORD(ctypes.Structure):
        _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]

    class KEY(ctypes.Structure):
        _fields_ = [("bKeyDown", ctypes.c_int32), ("wRepeatCount", ctypes.c_uint16),
                    ("wVirtualKeyCode", ctypes.c_uint16), ("wVirtualScanCode", ctypes.c_uint16),
                    ("uChar", ctypes.c_uint16), ("dwControlKeyState", ctypes.c_uint32)]

    class MOUSE(ctypes.Structure):
        _fields_ = [("dwMousePosition", COORD), ("dwButtonState", ctypes.c_uint32),
                    ("dwControlKeyState", ctypes.c_uint32), ("dwEventFlags", ctypes.c_uint32)]

    class EVENT(ctypes.Union):
        _fields_ = [("Key", KEY), ("Mouse", MOUSE)]

    class RECORD(ctypes.Structure):
        _fields_ = [("EventType", ctypes.c_uint16), ("Event", EVENT)]

    class INFO(ctypes.Structure):
        _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD), ("wAttributes", ctypes.c_uint16),
                    ("srWindow", ctypes.c_short * 4), ("dwMaximumWindowSize", COORD)]
    return ctypes, wintypes, RECORD, INFO


def console_row():
    """The console line the cursor is on (Windows), or None."""
    try:
        if os.name != "nt":
            return None
        ctypes, wintypes, RECORD, INFO = _win_console()
        k = ctypes.windll.kernel32
        k.GetStdHandle.restype = wintypes.HANDLE
        info = INFO()
        if not k.GetConsoleScreenBufferInfo(wintypes.HANDLE(k.GetStdHandle(-11)), ctypes.byref(info)):
            return None
        return info.dwCursorPosition.Y
    except Exception:
        return None


def console_clicks(url, row):
    """Open the browser when the address line is clicked, or Enter is pressed, in the
    server window. The plain Windows console has no clickable links of its own, so the
    window is asked to report mouse clicks instead. Does nothing if that is not possible."""
    try:
        if os.name != "nt" or row is None:
            return False
        ctypes, wintypes, RECORD, INFO = _win_console()
        k = ctypes.windll.kernel32
        k.GetStdHandle.restype = wintypes.HANDLE
        hin = wintypes.HANDLE(k.GetStdHandle(-10))
        mode = ctypes.c_uint32()
        if not k.GetConsoleMode(hin, ctypes.byref(mode)):
            return False
        # mouse input on, extended flags on, Quick Edit (select-by-dragging) and VT input off
        if not k.SetConsoleMode(hin, (mode.value | 0x0010 | 0x0080) & ~0x0040 & ~0x0200):
            return False

        def watch():
            import webbrowser
            rec, n, last = RECORD(), ctypes.c_uint32(), 0.0
            while True:
                try:
                    if not k.ReadConsoleInputW(hin, ctypes.byref(rec), 1, ctypes.byref(n)):
                        return
                    hit = False
                    if rec.EventType == 2:                       # mouse
                        m = rec.Event.Mouse
                        hit = m.dwEventFlags == 0 and (m.dwButtonState & 1) and m.dwMousePosition.Y == row
                    elif rec.EventType == 1:                     # key
                        hit = rec.Event.Key.bKeyDown and rec.Event.Key.wVirtualKeyCode == 0x0D
                    if hit:
                        now = datetime.datetime.now().timestamp()
                        if now - last > 1.5:                     # one browser tab per click
                            last = now
                            webbrowser.open(url)
                except Exception:
                    return
        threading.Thread(target=watch, daemon=True).start()
        return True
    except Exception:
        return False


class LocalServer(ThreadingHTTPServer):
    # On Windows the usual "reuse address" setting lets two programs listen on
    # one port at once, which would hide a clash instead of reporting it.
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


def qualcite_on(port):
    """True if the program already listening on this port is Qualcite.
    Asks 127.0.0.1 only; nothing leaves this computer."""
    import http.client
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=1.5)
        c.request("GET", "/api/ping", headers={"Host": "localhost:%d" % port})
        r = c.getresponse()
        ok = r.status == 200 and json.loads(r.read(4096).decode("utf-8")).get("app") == "Qualcite"
        c.close()
        return ok
    except Exception:                                   # another program, or nothing we understand
        return False


def cmd_serve(a):
    vt = paint_console()
    httpd, port, taken = None, a.port, []
    for port in range(a.port, a.port + PORT_TRIES):
        url = "http://localhost:%d/" % port
        try:
            httpd = LocalServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            if qualcite_on(port):
                print("Qualcite is running already. Opening %s" % console_link(url, vt))
                if a.open:
                    import webbrowser
                    webbrowser.open(url)
                return 0
            taken.append(port)
    if httpd is None:
        print("Qualcite could not start: ports %d to %d are all in use by other programs.\n"
              "Close one of them, or start Qualcite with another number:  app\\qualcite.py serve --port 8900"
              % (a.port, a.port + PORT_TRIES - 1))
        return 1
    if taken:
        print("Port %s is in use by another program, so Qualcite is using %d instead.\n"
              % (", ".join(str(t) for t in taken), port))
    print("Qualcite %s is running (this computer only).\n" % VERSION)
    sys.stdout.flush()
    row = console_row()
    print("  Open it at  %s\n" % console_link(url, vt))
    if console_clicks(url, row):
        print("Click that address, or press Enter in this window, to open Qualcite in your browser.")
    print("Close this window to stop.")
    sys.stdout.flush()
    if a.open:
        import webbrowser
        threading.Timer(0.6, webbrowser.open, [url]).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Qualcite " + VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=DEFAULT_PORT)
    s.add_argument("--open", action="store_true")
    s = sub.add_parser("new")
    s.add_argument("project")
    s.add_argument("--name")
    s = sub.add_parser("import-qdpx")
    s.add_argument("project")
    s.add_argument("file")
    s = sub.add_parser("add-transcripts")
    s.add_argument("project")
    s.add_argument("path")
    s.add_argument("--track", choices=("anon", "ident"), required=True)
    s.add_argument("--contains", default="", help="only files whose name contains this")
    s = sub.add_parser("add-study")
    s.add_argument("project")
    s.add_argument("folder")
    s = sub.add_parser("prep", help="one step of preparing transcripts; prints counts only")
    s.add_argument("project")
    s.add_argument("action", choices=("status", "scan", "build", "check", "apply", "add", "prepare", "rowcheck",
                                      "finish"))
    s.add_argument("--raw", help="folder of Zoom .vtt transcripts (remembered)")
    s.add_argument("--media", help="folder of recordings (remembered)")
    s.add_argument("--skip", help="steps to skip, from 2 to 5, e.g. 2,3 (remembered); 'none' clears. "
                                  "Skipping 3 takes the transcripts in --raw as already anonymised")
    s.add_argument("--mechanical", action="store_true", help="finish without AI tidying")
    s.add_argument("--no-docx", action="store_true")
    s.add_argument("--sheet")
    s.add_argument("--term")
    s.add_argument("--substitution")
    s.add_argument("--form", default="")
    s = sub.add_parser("attach-media")
    s.add_argument("project")
    s.add_argument("folder")
    s = sub.add_parser("ai-export")
    s.add_argument("project")
    s = sub.add_parser("ai-import")
    s.add_argument("project")
    s.add_argument("file")
    s.add_argument("--user", default=AI_USER)
    s = sub.add_parser("export-qdpx")
    s.add_argument("project")
    s.add_argument("out")
    a = ap.parse_args(argv)
    if a.cmd == "serve":
        return cmd_serve(a)
    if a.cmd == "new":
        REG.add(a.project, a.name)
        print("[ok] project ready")
        return 0
    p = Project(a.project)
    p.backup()
    if a.cmd == "import-qdpx":
        print("[ok] imported: %s" % p.import_qdpx(a.file))
    elif a.cmd == "add-transcripts":
        plan = p.plan_transcripts(a.path, a.track, a.contains)
        done = p.apply_plan(plan, a.track)        # counts only: no names are printed
        print("[ok] %s track: %s" % (a.track, done))
    elif a.cmd == "add-study":
        print("[ok] %s" % p.study_import(a.folder))       # counts only
    elif a.cmd == "prep":
        prep = Prep(p)
        if a.raw or a.media or a.skip:
            d = {k: v for k, v in (("raw", a.raw), ("media", a.media)) if v}
            if a.skip:
                d["skip"] = [x for x in re.split(r"[,\s]+", a.skip) if x.isdigit()]
            prep.do("set", d)
        if a.action == "status":
            st = prep.status()
            print("Zoom transcripts: %d   review workbook: %s   table: %s" % (st["n_raw"], st["review"], st["table"]))
            if st["skip"]:
                print("Skipped steps: %s%s" % (", ".join(str(n) for n in st["skip"]),
                      "   (transcripts taken as already anonymised: %d)" % st["supplied"] if 3 in st["skip"] else ""))
            for f in st["files"]:
                print("  %-50s chunks %d  tidied %d  built %s  in project %s"
                      % (f["name"], f["chunks"], f["rows"], f["built"], f["in_project"]))
            return 0
        r = prep.do(a.action, {"mode": "mechanical" if a.mechanical else "ai", "docx": not a.no_docx,
                               "sheet": a.sheet, "term": a.term, "substitution": a.substitution, "form": a.form})
        print(r.get("out", ""))
        if r.get("done"):
            print("[ok] into the project: %s" % r["done"])
        return 0 if r.get("ok") else 1
    elif a.cmd == "attach-media":
        print("[ok] recordings attached to %d of %d sources" % (p.attach_media(a.folder), len(p.d["sources"])))
    elif a.cmd == "ai-export":
        print("[ok] %s" % p.ai_export())
    elif a.cmd == "ai-import":
        with open(a.file, encoding="utf-8") as f:
            r = p.ai_import(json.load(f), a.user)
        for row in r["codes"]:
            print("  %-70s %4d  %d of %d" % (row["code"], row["codings"], row["sources"], r["n_sources"]))
        for why in r["failures"]:
            print("[fail] " + why)
        print("[ok] %d codings added by %r (%d duplicates skipped, %d not placed)"
              % (r["added"], r["user"], r["duplicates"], len(r["failures"])))
        return 1 if r["failures"] else 0
    elif a.cmd == "export-qdpx":
        print("[ok] wrote %d anonymised sources to %s" % (p.export_qdpx(a.out), a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
