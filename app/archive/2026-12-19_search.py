#!/usr/bin/env python3
"""search.py - the search query language, in line with PDFSearch (dtSearch style),
evaluated one turn at a time.

    words, "phrases", AND / OR / NOT, prefix*, w/N (within N words, either
    order), pre/N (in that order), parentheses; stemming (Porter) or exact.

Standard library only.
"""
import re
import sys
import unicodedata

sys.dont_write_bytecode = True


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
