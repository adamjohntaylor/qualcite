#!/usr/bin/env python3
"""study.py - a project as the pages use it: the codebook, the codings, and the
views built from them (a source with its highlights, a code's passages, the
matrix, search).

Everything here works on the project root, which holds anonymised material
only. The project file is model.Project's; this module never touches the
locked store.

Standard library only.
"""
import bisect
import datetime
import math
import os
import re
import shutil
import sys
import threading
import uuid
from collections import Counter, defaultdict

sys.dont_write_bytecode = True

import model                                        # noqa: E402
from search import DATE_RX, SORTS, Unit, parse_query, positive_atoms     # noqa: E402
from text import blocks_of, natural, parse_turns    # noqa: E402

SEP = " > "
AI_USER = "Claude (auto)"
PALETTE = ["#fde68a", "#bfdbfe", "#bbf7d0", "#fbcfe8", "#ddd6fe", "#fed7aa", "#a5f3fc", "#e5e7eb",
           "#fecaca", "#d9f99d"]
KEEP_BACKUPS = 40


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_id():
    return str(uuid.uuid4())


class Study:
    def __init__(self, root):
        self.lock = threading.RLock()
        self.p = model.Project(root)
        self.mtime = self.stamp()
        self._texts, self._units = {}, {}

    # -- storage --------------------------------------------------------
    root = property(lambda self: self.p.root)
    d = property(lambda self: self.p.d)
    codes = property(lambda self: self.p.d["codebook"])
    codings = property(lambda self: self.p.d["codings"])
    sources = property(lambda self: self.p.d["sources"])
    settings = property(lambda self: self.p.d["settings"])

    def stamp(self):
        """What tells one writing of the project file from the next: its time and its
        size (some disks keep the time only to the second)."""
        st = os.stat(self.p.file)
        return (st.st_mtime_ns, st.st_size)

    def fresh(self):
        """Read the project file again if something else has written it."""
        with self.lock:
            if self.stamp() != self.mtime:
                self.p = model.Project(self.p.root)
                self.mtime = self.stamp()
        return self

    def save(self):
        self.p.save()
        self.mtime = self.stamp()

    def backup(self):
        """A dated copy of the project file in backups/; the last 40 are kept."""
        bdir = self.p.path("backups")
        os.makedirs(bdir, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copyfile(self.p.file, os.path.join(bdir, "project-%s.json" % stamp))
        for x in sorted(x for x in os.listdir(bdir) if x.startswith("project-"))[:-KEEP_BACKUPS]:
            try:
                os.remove(os.path.join(bdir, x))
            except OSError:
                pass

    def coder(self):
        return self.settings.get("coder") or "Researcher"

    def researchers(self):
        return self.settings.get("researchers") or []

    def ai_user(self):
        """The name Claude's codings are recorded under: the project's own setting,
        'Claude (auto)' until it is changed."""
        return " ".join(str(self.settings.get("ai_user") or "").split())[:60] or AI_USER

    def paste_url(self):
        """The address the researcher opens the copy-and-paste AI at, or ''. A link for
        them to click: Qualcite never asks for it."""
        return clean_address(self.settings.get("paste_url") or "", strict=False)

    # -- lookups --------------------------------------------------------
    def source(self, sid):
        return next((s for s in self.sources if s["id"] == sid), None)

    def code(self, cid):
        return next((c for c in self.codes if c["id"] == cid), None)

    def text_path(self, src):
        return self.p.path(*src["text"].split("/")) if src.get("text") else None

    def text(self, src):
        """The source's working text, or None if it has not been built into the project yet."""
        path = self.text_path(src)
        if not path or not os.path.isfile(path):
            return None
        key = (path, os.path.getmtime(path))
        if key not in self._texts:
            if len(self._texts) > 80:
                self._texts.clear()
            with open(path, encoding="utf-8") as f:
                self._texts[key] = f.read()
        return self._texts[key]

    def readable(self):
        return [s for s in self.sources if self.text(s) is not None]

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
            for c in self.codes:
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
        tops = [x["id"] for x in self.codes if not x.get("parent")]
        return PALETTE[tops.index(c["id"]) % len(PALETTE)] if c and c["id"] in tops else "#e5e7eb"

    # -- the codebook ---------------------------------------------------
    def ensure_code_path(self, path, description=None):
        parent, code = None, None
        for name in [p.strip() for p in path.split(SEP.strip()) if p.strip()]:
            code = next((c for c in self.codes if c["name"] == name and c.get("parent") == parent), None)
            if code is None:
                code = {"id": new_id(), "name": name, "parent": parent, "description": "",
                        "color": None, "created": now()}
                self.codes.append(code)
            parent = code["id"]
        if code and description and not code.get("description"):
            code["description"] = description
        return code["id"] if code else None

    def add_code(self, name, parent=None, description="", color=None):
        name = (name or "").strip()
        if not name:
            raise ValueError("A code needs a name.")
        parent = parent or None
        if any(c["name"].lower() == name.lower() and c.get("parent") == parent for c in self.codes):
            raise ValueError("There is already a code called %r there." % name)
        code = {"id": new_id(), "name": name, "parent": parent, "description": description or "",
                "color": color or None, "created": now()}
        self.codes.append(code)
        self.save()
        return code["id"]

    def update_code(self, d):
        code = self.code(d["id"])
        if not code:
            raise KeyError("code")
        if "parent" in d:
            parent = d["parent"] or None
            if parent and parent in self.descendants(code["id"]):
                raise ValueError("A code cannot be moved under itself.")
            code["parent"] = parent
        for k in ("name", "description", "color"):
            if k in d:
                code[k] = d[k] if k != "name" else (d[k].strip() or code["name"])
        self.save()

    def delete_code(self, cid):
        ids = self.descendants(cid)
        self.d["codebook"] = [c for c in self.codes if c["id"] not in ids]
        self.d["codings"] = [c for c in self.codings if c["code"] not in ids]
        self.save()

    def merge_code(self, src, dst, save=True):
        """Make two codes one: the codings of `src` go to `dst`, and `src` is taken out of
        the codebook. No coding is removed (Adam, 2026-12-16, decision 14 of docs/DESIGN.md
        section 18: "Keep one, join notes"): where both codes are on exactly the same
        passage, the passage keeps one coding under `dst`, and what the other said (its coder
        and its note) is joined to that coding's note. Returns how many were joined."""
        if src == dst or dst in self.descendants(src):
            raise ValueError("Choose a different code to merge into.")
        have = {(c["source"], c["start"], c["end"]): c for c in self.codings if c["code"] == dst}
        src_name = self.code_path(src)
        keep, joined = [], 0
        for c in self.codings:
            if c["code"] == src:
                kept = have.get((c["source"], c["start"], c["end"]))
                if kept is not None:
                    said = "Also coded to %s by %s" % (src_name, c.get("user") or "someone")
                    said += (": " + c["note"].strip()) if (c.get("note") or "").strip() else "."
                    kept["note"] = ((kept.get("note") or "").strip() + "\n" + said).strip()
                    joined += 1
                    continue
                c["code"] = dst
            keep.append(c)
        self.d["codings"] = keep
        for c in self.codes:
            if c.get("parent") == src:
                c["parent"] = dst
        self.d["codebook"] = [c for c in self.codes if c["id"] != src]
        if save:
            self.save()
        return joined

    # -- codings --------------------------------------------------------
    def add_codings(self, sid, start, end, code_ids, note="", user=None):
        src = self.source(sid)
        text = self.text(src) if src else None
        if text is None:
            raise ValueError("That source has no text in the project yet.")
        start, end = int(start), int(end)
        if not 0 <= start < end <= len(text):
            raise ValueError("That selection is not inside the text.")
        made = 0
        for cid in code_ids:
            if not self.code(cid):
                continue
            if any(c["source"] == sid and c["code"] == cid and c["start"] == start and c["end"] == end
                   for c in self.codings):
                continue
            self.codings.append({"id": new_id(), "source": sid, "start": start, "end": end, "code": cid,
                                 "user": user or self.coder(), "created": now(), "note": note or ""})
            made += 1
        self.save()
        return made

    def delete_codings(self, ids):
        ids = set(ids)
        self.d["codings"] = [c for c in self.codings if c["id"] not in ids]
        self.save()

    def note_coding(self, cid, note):
        for c in self.codings:
            if c["id"] == cid:
                c["note"] = note or ""
        self.save()

    def remove_source(self, sid):
        """Take a source that is no longer among the anonymised transcripts off the list,
        with its codings. Only a source marked missing can be removed this way."""
        src = self.source(sid)
        if not src or not src.get("missing"):
            raise ValueError("Only a source whose anonymised transcript is no longer there can be removed.")
        self.d["sources"] = [s for s in self.sources if s["id"] != sid]
        self.d["codings"] = [c for c in self.codings if c["source"] != sid]
        self.save()

    def set_settings(self, d):
        name = " ".join(str(d.get("name") or "").split())
        url = clean_address(d["paste_url"]) if "paste_url" in d else None      # refused before anything is saved
        if url is not None:
            self.settings["paste_url"] = url
        if "ai_user" in d:
            self.settings["ai_user"] = " ".join(str(d["ai_user"] or "").split())[:60]
        if name:
            self.d["name"] = name
        if d.get("coder"):
            self.settings["coder"] = d["coder"].strip()
        if "paste_ai" in d:
            self.settings["paste_ai"] = " ".join(str(d["paste_ai"] or "").split())[:40]
        if "researchers" in d:
            self.settings["researchers"] = [x.strip() for x in d["researchers"] if x.strip()]
        self.save()

    # -- views for the interface ---------------------------------------
    def summary(self):
        per_src, per_code = Counter(), Counter()
        for c in self.codings:
            per_src[c["source"]] += 1
            per_code[c["code"]] += 1
        return {"id": self.p.id, "name": self.p.name, "folder": self.root, "coder": self.coder(),
                "researchers": self.researchers(), "groups": self.p.groups,
                "paste_ai": " ".join(str(self.settings.get("paste_ai") or "Spark").split()) or "Spark",
                "paste_url": self.paste_url(), "ai_user": self.ai_user(),
                "no_group": len([s for s in self.p.ungrouped() if not s.get("missing")]),
                "sources": [{"id": s["id"], "name": s["name"], "group": s.get("group"),
                             "text": self.text(s) is not None, "missing": bool(s.get("missing")),
                             "wording": (s.get("built") or {}).get("mode"),
                             "codings": per_src[s["id"]]} for s in self.sources],
                "codes": [{"id": c["id"], "name": c["name"], "parent": c.get("parent"),
                           "description": c.get("description", ""), "color": self.top_color(c["id"]),
                           "own_color": c.get("color"), "count": per_code[c["id"]]} for c in self.codes],
                "users": sorted({c["user"] for c in self.codings})}

    def source_view(self, sid):
        src = self.source(sid)
        text = self.text(src)
        if text is None:
            raise ValueError("This interview has not been built into the project yet. Start the run (step 4 "
                             "of the workflow).")
        blocks, is_transcript = blocks_of(text, self.researchers())
        codings = [{"id": c["id"], "start": c["start"], "end": c["end"], "code": c["code"], "user": c["user"],
                    "note": c.get("note", ""), "created": c.get("created")}
                   for c in self.codings if c["source"] == sid]
        return {"id": sid, "name": src["name"], "group": src.get("group"), "transcript": is_transcript,
                "blocks": blocks, "codings": codings, "length": len(text)}

    def extracts(self, cid, children=True):
        ids = self.descendants(cid) if children else {cid}
        out, cache = [], {}
        for c in self.codings:
            if c["code"] not in ids:
                continue
            src = self.source(c["source"])
            if not src:
                continue
            if src["id"] not in cache:
                text = self.text(src)
                cache[src["id"]] = (text, parse_turns(text) if text is not None else [])
            text, turns = cache[src["id"]]
            if text is None:
                continue
            i = bisect.bisect_right([t["start"] for t in turns], c["start"]) - 1
            turn = turns[i] if i >= 0 else None
            out.append({"id": c["id"], "source": src["id"], "source_name": src["name"], "start": c["start"],
                        "end": c["end"], "text": text[c["start"]:c["end"]], "ts": turn["ts"] if turn else "",
                        "speaker": turn["speaker"] if turn else "", "code": c["code"], "user": c["user"],
                        "note": c.get("note", ""), "created": c.get("created")})
        order = {s["id"]: i for i, s in enumerate(self.sources)}
        out.sort(key=lambda e: (order.get(e["source"], 0), e["start"]))
        return out

    def matrix(self):
        m = defaultdict(Counter)
        for c in self.codings:
            m[c["code"]][c["source"]] += 1
        return {k: dict(v) for k, v in m.items()}

    def context(self, sid, i, around=2):
        view = self.source_view(sid)
        blocks = view["blocks"]
        lo, hi = max(0, i - around), min(len(blocks), i + around + 1)
        return {"name": view["name"], "transcript": view["transcript"],
                "blocks": [dict(blocks[k], i=k) for k in range(lo, hi)]}

    # -- search ---------------------------------------------------------
    def units(self, src, stem):
        """The source's turns or paragraphs, tokenised (kept until the text changes)."""
        path = self.text_path(src)
        key = (path, os.path.getmtime(path), stem, tuple(self.researchers()))
        if key not in self._units:
            if len(self._units) > 400:
                self._units.clear()
            blocks, _ = blocks_of(self.text(src), self.researchers())
            self._units[key] = [(b, Unit(b["text"], stem)) for b in blocks]
        return self._units[key]

    def search(self, query, scope="all", stem=True, name="", code="", within=(), sort="relevance", limit=2000):
        """Every turn (or paragraph) that satisfies the query, grouped by source.
        `within` holds earlier queries: only sources matching each of them somewhere are searched."""
        ast = parse_query(query)
        priors = [parse_query(w) for w in within if w.strip()]
        atoms = positive_atoms(ast, [])
        code_ids = self.descendants(code) if code and self.code(code) else None
        cands = []
        for src in self.readable():
            if name and name.lower() not in src["name"].lower():
                continue
            units = self.units(src, stem)
            if any(not any(u.holds(pr, stem) for _, u in units) for pr in priors):
                continue
            spans = None
            if code_ids is not None:
                spans = [(c["start"], c["end"]) for c in self.codings
                         if c["source"] == src["id"] and c["code"] in code_ids]
            cands.append((src, units, spans))
        # document frequencies of the query's words, for ranking
        n_units = sum(len(u) for _, u, _ in cands) or 1
        total_len = sum(len(u.spans) for _, us, _ in cands for _, u in us) or 1
        avg = total_len / float(n_units)
        df = [0] * len(atoms)
        for _, units, _ in cands:
            for _, u in units:
                for k, a in enumerate(atoms):
                    if u.atom(a, stem):
                        df[k] += 1
        idf = [math.log(1 + (n_units - d + 0.5) / (d + 0.5)) for d in df]
        docs, unit_hits = [], 0
        for src, units, spans in cands:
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
                m = DATE_RX.search(src["name"])
                docs.append({"source": src["id"], "name": src["name"], "units": len(units), "hits": hits,
                             "best": max(h["score"] for h in hits), "date": "".join(m.groups()) if m else ""})
        if sort == "name":
            docs.sort(key=lambda d: natural(d["name"]))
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
                "searched": len(cands), "dated": any(d["date"] for d in docs), "sorts": SORTS}


def clean_address(value, strict=True):
    """An address for a link the researcher clicks: http or https, a host, and nothing
    that could break out of a link. '' is no address. With strict, anything else is
    refused in plain words; without, it is read as no address."""
    url = str(value or "").strip()
    if not url:
        return ""
    m = re.match(r"^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[^\s\"'<>`\\]*)?$", url)
    if m and len(url) <= 300:
        return url
    if strict:
        raise ValueError("The address of the AI must be a web address that begins with https:// (or http://), "
                         "with no spaces. Leave the box empty for no link.")
    return ""


def safe_file(name):
    return re.sub(r'[\\/:*?"<>|]+', "_", name)
