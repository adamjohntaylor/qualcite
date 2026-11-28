#!/usr/bin/env python3
"""auto_code.py - thematic coding of a REFI-QDA project by an AI that only
ever reads the anonymised transcripts.

    auto_code.py export   <anon.qdpx> <work_dir> [--researchers NAME ...]
    auto_code.py apply    <anon.qdpx> <codings.json> <out.qdpx>
                          [--user "Claude (auto)"] [--researchers NAME ...]
    auto_code.py transfer <coded_anon.qdpx> <identifiable.qdpx> <out.qdpx>

export    writes numbered speaker turns and the existing codebook for the AI
          to read.
apply     turns the AI's codings.json into codes and coded passages in a NEW
          .qdpx, each coding recorded under its own user name.
transfer  copies every coding from the coded anonymised project onto the
          identifiable project, turn by turn, and prints counts only: it
          never prints transcript text, speaker names or source names.

No command changes its input files. Standard library only. Version 1.0.0.
"""
import argparse
import bisect
import datetime
import difflib
import json
import os
import re
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict

VERSION = "1.0.0"
NS = "urn:QDA-XML:project:1.0"
ET.register_namespace("", NS)
SEP = " > "
TURN_RX = re.compile(r"^\[?(\d\d:\d\d:\d\d)(?:\.\d+)?\]?[ \t]+([^\n]{1,160}?):[ \t]", re.M)
TOKEN_RX = re.compile(r"\w+|\s+|[^\w\s]")
RESEARCHER_RX = re.compile(r"^\[?\s*(researcher|interviewer|moderator|facilitator)\b", re.I)


def q(tag):
    return "{%s}%s" % (NS, tag)


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def guid():
    return str(uuid.uuid4())


# --------------------------------------------------------------------------
# .qdpx reading and writing
# --------------------------------------------------------------------------
class Qdpx:
    def __init__(self, path):
        self.path = path
        with zipfile.ZipFile(path) as z:
            self.files = {n: z.read(n) for n in z.namelist()}
        qde = [n for n in self.files if n.lower().endswith(".qde")]
        if len(qde) != 1:
            raise SystemExit("%s: expected one .qde file, found %d" % (path, len(qde)))
        self.qde_name = qde[0]
        self.root = ET.fromstring(self.files[qde[0]])
        self._by_base = {os.path.basename(n).lower(): n for n in self.files}

    def sources(self):
        el = self.root.find(q("Sources"))
        return [] if el is None else [s for s in el if s.tag == q("TextSource")]

    def text(self, src):
        ref = src.get("plainTextPath") or ""
        name = self._by_base.get(os.path.basename(ref.split("://", 1)[-1]).lower())
        if not name:
            return None
        return self.files[name].decode("utf-8-sig")

    def save(self, out):
        if os.path.abspath(out) == os.path.abspath(self.path):
            raise SystemExit("Refusing to overwrite the input file; give a new output name.")
        body = ET.tostring(self.root, encoding="utf-8", xml_declaration=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for n, data in self.files.items():
                z.writestr(n, body if n == self.qde_name else data)

    # -- users ----------------------------------------------------------
    def ensure_user(self, name):
        users = self.root.find(q("Users"))
        if users is None:
            users = ET.Element(q("Users"))
            self.root.insert(0, users)
        for u in users:
            if u.get("name") == name:
                return u.get("guid")
        g = guid()
        ET.SubElement(users, q("User"), {"guid": g, "name": name})
        return g

    def user_names(self):
        users = self.root.find(q("Users"))
        return {} if users is None else {u.get("guid"): u.get("name") for u in users}

    # -- codebook -------------------------------------------------------
    def codes_el(self, create=False):
        cb = self.root.find(q("CodeBook"))
        if cb is None:
            if not create:
                return None
            cb = ET.Element(q("CodeBook"))
            users = self.root.find(q("Users"))
            at = list(self.root).index(users) + 1 if users is not None else 0
            self.root.insert(at, cb)
        codes = cb.find(q("Codes"))
        if codes is None and create:
            codes = ET.SubElement(cb, q("Codes"))
        return codes

    def code_paths(self):
        """{guid: 'Parent > Child'} and {path: element}."""
        by_guid, by_path = {}, {}

        def walk(el, prefix):
            for c in el:
                if c.tag != q("Code"):
                    continue
                path = prefix + [c.get("name") or ""]
                by_guid[c.get("guid")] = SEP.join(path)
                by_path[SEP.join(path)] = c
                walk(c, path)
        codes = self.codes_el()
        if codes is not None:
            walk(codes, [])
        return by_guid, by_path

    def ensure_code(self, path, description=None):
        parent = self.codes_el(create=True)
        el = None
        for name in [p.strip() for p in path.split(SEP.strip())]:
            el = next((c for c in parent if c.tag == q("Code") and c.get("name") == name), None)
            if el is None:
                el = ET.SubElement(parent, q("Code"),
                                   {"guid": guid(), "name": name, "isCodable": "true"})
            parent = el
        if description and el.find(q("Description")) is None:
            d = ET.Element(q("Description"))
            d.text = description
            el.insert(0, d)
        return el.get("guid")

    # -- codings --------------------------------------------------------
    def selections(self, src):
        """[(start, end, selection element, [(code guid, user guid), ...])]"""
        out = []
        for sel in src.findall(q("PlainTextSelection")):
            pairs = []
            for cod in sel.findall(q("Coding")):
                ref = cod.find(q("CodeRef"))
                if ref is not None:
                    pairs.append((ref.get("targetGUID"), cod.get("creatingUser")))
            out.append((int(sel.get("startPosition")), int(sel.get("endPosition")), sel, pairs))
        return out

    def add_selection(self, src, start, end, code_users, name, note=None, stamp=None):
        stamp = stamp or now()
        first_user = code_users[0][1]
        sel = ET.Element(q("PlainTextSelection"), {
            "guid": guid(), "name": name, "startPosition": str(start), "endPosition": str(end),
            "creatingUser": first_user, "creationDateTime": stamp})
        if note:
            d = ET.SubElement(sel, q("Description"))
            d.text = note
        for code_guid, user in code_users:
            cod = ET.SubElement(sel, q("Coding"), {"guid": guid(), "creatingUser": user,
                                                   "creationDateTime": stamp})
            ET.SubElement(cod, q("CodeRef"), {"targetGUID": code_guid})
        at = 0
        for i, child in enumerate(list(src)):
            if child.tag in (q("Description"), q("PlainTextContent"), q("PlainTextSelection")):
                at = i + 1
        src.insert(at, sel)


# --------------------------------------------------------------------------
# Speaker turns
# --------------------------------------------------------------------------
def parse_turns(text, researchers=()):
    """[{n, ts, speaker, researcher, start, body, end}] with offsets into text."""
    names = {r.strip().lower() for r in researchers}
    hits = list(TURN_RX.finditer(text))
    turns = []
    for i, m in enumerate(hits):
        stop = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        end = m.end() + len(text[m.end():stop].rstrip())
        speaker = m.group(2).strip()
        turns.append({"n": i + 1, "ts": m.group(1), "speaker": speaker,
                      "researcher": bool(RESEARCHER_RX.match(speaker)) or speaker.lower() in names,
                      "start": m.start(), "body": m.end(), "end": max(end, m.end())})
    return turns


# --------------------------------------------------------------------------
# export
# --------------------------------------------------------------------------
def cmd_export(a):
    proj = Qdpx(a.qdpx)
    os.makedirs(os.path.join(a.work_dir, "turns"), exist_ok=True)
    by_guid, by_path = proj.code_paths()
    counts = Counter()
    rows = []
    for src in proj.sources():
        text = proj.text(src)
        if text is None:
            continue
        for _, _, _, pairs in proj.selections(src):
            for code_guid, _ in pairs:
                counts[code_guid] += 1
        turns = parse_turns(text, a.researchers)
        name = src.get("name")
        with open(os.path.join(a.work_dir, "turns", name + ".txt"), "w", encoding="utf-8") as f:
            f.write("SOURCE %s\nEach line: #turn  time  P (participant) or R (researcher)  "
                    "speaker: what was said\n\n" % name)
            for t in turns:
                f.write("#%d %s %s %s: %s\n\n" % (t["n"], t["ts"], "R" if t["researcher"] else "P",
                                                 t["speaker"], text[t["body"]:t["end"]]))
        rows.append((name, len(turns), sum(1 for t in turns if not t["researcher"]), len(text)))
    with open(os.path.join(a.work_dir, "codebook.md"), "w", encoding="utf-8") as f:
        f.write("# Existing codebook\n\n")
        if not by_path:
            f.write("(no codes yet)\n")
        for path, el in by_path.items():
            d = el.find(q("Description"))
            f.write("- **%s** (%d codings)%s\n" % (path, counts[el.get("guid")],
                                                   ": " + d.text.strip() if d is not None and d.text else ""))
    template = {"codebook": [{"code": "Parent" + SEP + "Child", "description": "what belongs here"}],
                "codings": [{"source": "source name", "t": "00:01:15",
                             "from": "first words of the passage", "to": "its last words",
                             "codes": ["Parent" + SEP + "Child"], "note": "optional reason"}]}
    with open(os.path.join(a.work_dir, "codings.template.json"), "w", encoding="utf-8") as f:
        json.dump(template, f, indent=1)
    for name, n, p, chars in rows:
        print("  %-40s %4d turns (%d participant), %d characters" % (name, n, p, chars))
    print("[ok] wrote %d transcripts and codebook.md (%d existing codes) to %s"
          % (len(rows), len(by_path), a.work_dir))
    if any(n < 3 for _, n, _, _ in rows):
        print("[warn] a source has fewer than 3 speaker turns: is each turn one paragraph "
              "starting 'hh:mm:ss Speaker: '?")
    return 0


# --------------------------------------------------------------------------
# apply
# --------------------------------------------------------------------------
def find_ci(hay, needle, start=0):
    i = hay.find(needle, start)
    return i if i >= 0 else hay.lower().find(needle.lower(), start)


def locate(text, turns, c):
    """Return (start, end) in text for one coding, or raise ValueError(reason)."""
    if "n" in c:
        cands = [t for t in turns if t["n"] == int(c["n"])]
    else:
        cands = [t for t in turns if t["ts"] == str(c.get("t", ""))[:8]]
    if not cands:
        raise ValueError("no turn at %s" % (c.get("n", c.get("t"))))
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


def cmd_apply(a):
    proj = Qdpx(a.qdpx)
    with open(a.codings, encoding="utf-8") as f:
        spec = json.load(f)
    user = proj.ensure_user(a.user)
    for entry in spec.get("codebook", []):
        proj.ensure_code(entry["code"], entry.get("description"))
    described = {e["code"] for e in spec.get("codebook", [])}
    srcs = {s.get("name"): s for s in proj.sources()}
    cache, failures, added, dupes = {}, [], 0, 0
    per_code, per_code_src = Counter(), defaultdict(set)
    stamp = now()
    for i, c in enumerate(spec.get("codings", []), 1):
        src = srcs.get(c.get("source"))
        if src is None:
            failures.append((i, c.get("source"), "no such source"))
            continue
        if c["source"] not in cache:
            text = proj.text(src)
            existing = {(s, e, code) for s, e, _, pairs in proj.selections(src) for code, _ in pairs}
            cache[c["source"]] = (text, parse_turns(text, a.researchers), existing)
        text, turns, existing = cache[c["source"]]
        try:
            start, end = locate(text, turns, c)
        except ValueError as err:
            failures.append((i, c["source"], "%s: %s" % (c.get("n", c.get("t")), err)))
            continue
        pairs = []
        for path in c.get("codes", []):
            if path not in described and path not in proj.code_paths()[1]:
                failures.append((i, c["source"], "code %r is not in the codebook" % path))
                continue
            code_guid = proj.ensure_code(path)
            if (start, end, code_guid) in existing:
                dupes += 1
                continue
            existing.add((start, end, code_guid))
            pairs.append((code_guid, user))
            per_code[path] += 1
            per_code_src[path].add(c["source"])
        if pairs:
            proj.add_selection(src, start, end, pairs, name=text[start:end][:60].replace("\n", " "),
                               note=c.get("note"), stamp=stamp)
            added += len(pairs)
    proj.save(a.out)
    width = max([len(p) for p in per_code] + [4])
    print("  %-*s  codings  sources" % (width, "code"))
    for path in sorted(per_code):
        print("  %-*s  %7d  %d of %d" % (width, path, per_code[path], len(per_code_src[path]), len(srcs)))
    parents = {SEP.join(p.split(SEP)[:k]) for p in per_code for k in range(1, len(p.split(SEP)))}
    unused = sorted(described - set(per_code) - parents)
    if unused:
        print("[warn] codes with no codings: " + "; ".join(unused))
    for i, source, why in failures:
        print("[fail] coding %d (%s): %s" % (i, source, why))
    print("[ok] %d codings by %r written to %s (%d duplicates skipped, %d not placed)"
          % (added, a.user, a.out, dupes, len(failures)))
    return 1 if failures else 0


# --------------------------------------------------------------------------
# transfer: anonymised -> identifiable, printing counts only
# --------------------------------------------------------------------------
class TurnMap:
    """Maps a character position in one transcript to the same place in another
    version of it whose turns have the same times but slightly different words."""

    def __init__(self, text_a, text_b):
        self.a, self.b = text_a, text_b
        self.ta, self.tb = parse_turns(text_a), parse_turns(text_b)
        sm = difflib.SequenceMatcher(None, [t["ts"] for t in self.ta], [t["ts"] for t in self.tb],
                                     autojunk=False)
        self.pair = {}
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                self.pair[blk.a + k] = blk.b + k
        self.starts = [t["start"] for t in self.ta]
        self._blocks = {}

    def similarity(self):
        return 2.0 * len(self.pair) / max(1, len(self.ta) + len(self.tb))

    def aligned(self, i):
        """Word-level alignment of turn i with its counterpart: for each word of a,
        the (start, end) of the matching word in b, or None where the words differ."""
        if i not in self._blocks:
            ta, tb = self.ta[i], self.tb[self.pair[i]]
            wa = [(m.start(), m.end()) for m in TOKEN_RX.finditer(self.a[ta["body"]:ta["end"]])]
            wb = [(m.start(), m.end()) for m in TOKEN_RX.finditer(self.b[tb["body"]:tb["end"]])]
            body_a, body_b = self.a[ta["body"]:ta["end"]], self.b[tb["body"]:tb["end"]]
            sm = difflib.SequenceMatcher(None, [body_a[x:y] for x, y in wa],
                                         [body_b[x:y] for x, y in wb], autojunk=False)
            match = [None] * len(wa)
            for blk in sm.get_matching_blocks():
                for k in range(blk.size):
                    match[blk.a + k] = wb[blk.b + k]
            self._blocks[i] = (wa, match, len(body_b))
        return self._blocks[i]

    def map(self, pos, is_end):
        """Position in b, or None when the turn has no counterpart. A boundary that
        falls among changed words is moved outwards to take in the whole change."""
        i = bisect.bisect_right(self.starts, pos) - 1
        if i < 0:
            return 0
        if is_end and pos == self.ta[i]["start"] and i > 0:
            i -= 1                                   # an end at a turn boundary belongs to the turn before
        if i not in self.pair:
            return None
        ta, tb = self.ta[i], self.tb[self.pair[i]]
        if pos <= ta["body"]:
            return tb["start"] if pos == ta["start"] else tb["body"]
        if pos >= ta["end"]:
            return tb["end"]
        off = pos - ta["body"]
        wa, match, len_b = self.aligned(i)
        probe = off - 1 if is_end else off           # the character just inside the passage
        k = bisect.bisect_right([x for x, _ in wa], probe) - 1
        if k < 0:
            return tb["body"]
        if match[k] is not None:
            return tb["body"] + min(match[k][0] + (off - wa[k][0]), match[k][1])
        if is_end:
            nxt = next((m for m in match[k + 1:] if m is not None), None)
            return tb["body"] + (nxt[0] if nxt else len_b)
        prev = next((m for m in reversed(match[:k]) if m is not None), None)
        return tb["body"] + (prev[1] if prev else 0)


def cmd_transfer(a):
    anon, ident = Qdpx(a.anon), Qdpx(a.identifiable)
    if any(ident.selections(s) for s in ident.sources()):
        raise SystemExit("The identifiable project already holds codings. Transfer into the "
                         "uncoded identifiable file, so the anonymised project stays the one "
                         "place where coding is done.")
    a_srcs = [(s, anon.text(s)) for s in anon.sources()]
    b_srcs = [(s, ident.text(s)) for s in ident.sources()]
    a_srcs = [(s, t) for s, t in a_srcs if t]
    b_srcs = [(s, t) for s, t in b_srcs if t]
    # Pair sources by their sequence of turn times, never by name.
    pairs, taken = [], set()
    for s, text in a_srcs:
        scored = sorted(((TurnMap(text, tb), j) for j, (_, tb) in enumerate(b_srcs)),
                        key=lambda x: -x[0].similarity())
        if scored and scored[0][0].similarity() >= 0.9 and scored[0][1] not in taken and \
                (len(scored) == 1 or scored[1][0].similarity() < 0.9):
            taken.add(scored[0][1])
            pairs.append((s, text, b_srcs[scored[0][1]][0], scored[0][0]))
    print("sources paired by turn times: %d of %d" % (len(pairs), len(a_srcs)))

    a_codes, _ = anon.code_paths()
    _, a_by_path = anon.code_paths()
    for path, el in a_by_path.items():
        d = el.find(q("Description"))
        ident.ensure_code(path, d.text if d is not None else None)
    a_users = anon.user_names()
    exact = aligned = lost = codings = 0
    for s, text, target, tm in pairs:
        for start, end, sel, code_users in anon.selections(s):
            if not code_users:
                continue
            b0, b1 = tm.map(start, False), tm.map(end, True)
            if b0 is None or b1 is None or b1 <= b0:
                lost += 1
                continue
            if tm.b[b0:b1] == text[start:end]:
                exact += 1
            else:
                aligned += 1
            mapped = [(ident.ensure_code(a_codes[c]), ident.ensure_user(a_users.get(u) or "Unknown"))
                      for c, u in code_users if c in a_codes]
            d = sel.find(q("Description"))
            ident.add_selection(target, b0, b1, mapped, name="transferred",
                                note=d.text if d is not None else None,
                                stamp=sel.get("creationDateTime"))
            codings += len(mapped)
    ident.save(a.out)
    unpaired = len(a_srcs) - len(pairs)
    print("coded passages: %d identical, %d aligned around changed words, %d not placed"
          % (exact, aligned, lost))
    print("codes: %d   codings written: %d" % (len(a_by_path), codings))
    print("[ok] wrote %s" % a.out)
    if lost or unpaired:
        print("[warn] %d passages and %d sources could not be carried across." % (lost, unpaired))
        return 1
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("export")
    s.add_argument("qdpx")
    s.add_argument("work_dir")
    s.add_argument("--researchers", nargs="*", default=[],
                   help="speaker labels that are researchers, besides [Researcher N]")
    s.set_defaults(fn=cmd_export)
    s = sub.add_parser("apply")
    s.add_argument("qdpx")
    s.add_argument("codings")
    s.add_argument("out")
    s.add_argument("--user", default="Claude (auto)")
    s.add_argument("--researchers", nargs="*", default=[])
    s.set_defaults(fn=cmd_apply)
    s = sub.add_parser("transfer")
    s.add_argument("anon")
    s.add_argument("identifiable")
    s.add_argument("out")
    s.set_defaults(fn=cmd_transfer)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
