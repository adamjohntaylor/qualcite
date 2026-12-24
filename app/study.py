#!/usr/bin/env python3
"""study.py - a project as the program uses it: the sources and their texts, the
codebook and the codings. (The views Qualcite's own pages showed before 1.0.0, a
source with its highlights, a code's passages, the matrix and search, were removed
in 4.2.1: the site has its own, in sitebuild.py and sitekit/search.)

Everything here works on the project root, which holds anonymised material
only. The project file is model.Project's; this module never touches the
locked store.

Standard library only.
"""
import datetime
import os
import re
import shutil
import sys
import threading
import uuid
from collections import Counter

sys.dont_write_bytecode = True

import model                                        # noqa: E402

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
        self._texts = {}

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
        model.clear(os.path.join(bdir, "project-%s.json" % stamp))   # 6.4.0: never written through a link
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
        """Where the source's text is: work/text/<id>.txt in the project folder, and nowhere
        else. The project file is checked when it is read (model.check_sources) and the
        path each time it is asked for (model.own_path), so a changed line or a link put in
        the folder is refused, never followed (6.4.0)."""
        if not src.get("text"):
            return None
        if not (isinstance(src["text"], str) and model.TEXT_RX.match(src["text"])):
            model.check_sources({"sources": [src]})
        return self.p.path(*src["text"].split("/"))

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
                model.check_open(f, src["text"])       # 6.4.0: still an ordinary file of the project's own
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

    def name_taken(self, name, parent, but=None):
        """True where another code in the same place already has this name."""
        name, parent = str(name or "").strip().lower(), parent or None
        return any(str(c.get("name") or "").strip().lower() == name and (c.get("parent") or None) == parent
                   and c["id"] != but for c in self.codes)

    def add_code(self, name, parent=None, description="", color=None):
        name = (name or "").strip()
        if not name:
            raise ValueError("A code needs a name.")
        parent = parent or None
        if self.name_taken(name, parent):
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
        # 6.4.0: a code renamed or moved is not given the name of another code in the same place
        name = (str(d["name"]).strip() or code["name"]) if "name" in d else code["name"]
        parent = (d["parent"] or None) if "parent" in d else (code.get("parent") or None)
        if (name.strip().lower(), parent) != (str(code["name"]).strip().lower(), code.get("parent") or None) \
                and self.name_taken(name, parent, but=code["id"]):
            raise ValueError("There is already a code called %r there." % name)
        if "parent" in d:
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
        the codebook. No coding is removed (Adam, 2026-12-16, decision 14 of docs/DESIGN-history.md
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
        if "approval" in d:                              # the ethics approval reference (4.2.9): asked for by a package
            self.settings["approval"] = " ".join(str(d["approval"] or "").split())[:300]
        if "paste_ai" in d:
            self.settings["paste_ai"] = " ".join(str(d["paste_ai"] or "").split())[:40]
        if "researchers" in d:
            self.settings["researchers"] = [x.strip() for x in d["researchers"] if x.strip()]
        self.save()

    def approval(self):
        """The ethics approval reference, as typed on the Settings page; empty until it is."""
        return " ".join(str(self.settings.get("approval") or "").split())[:300]

    # -- views for the interface ---------------------------------------
    def summary(self):
        per_src, per_code = Counter(), Counter()
        for c in self.codings:
            per_src[c["source"]] += 1
            per_code[c["code"]] += 1
        return {"id": self.p.id, "name": self.p.name, "folder": self.root, "coder": self.coder(),
                "researchers": self.researchers(), "groups": self.p.groups, "approval": self.approval(),
                "paste_ai": " ".join(str(self.settings.get("paste_ai") or "Outside AI").split()) or "Outside AI",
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
