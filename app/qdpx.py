#!/usr/bin/env python3
"""qdpx.py - the project as a REFI-QDA (.qdpx) file: the one writer, and the
narrow reading back.

WRITING. The project file is the working store. This module writes it out as
one fixed file, <project>/qdpx/<project name>.qdpx, holding the anonymised text
of every source that has been built into the project, the codebook, the
codings, and a Set for each participant group. The same project always gives
the same file: every identity in it (source, code, selection, coding, user,
Set) is the same from one writing to the next, so another program sees the
same things again and the file can be read back.

READING BACK. One narrow form only: the codebook and the codings of a .qdpx,
onto sources that are already in the project. A source in the file is used
only if its text is identical to the project's text for that source. No source
is ever added, no text is ever replaced, and nothing is ever removed.

What NVivo needs was taken from build_qdpx.py of the qdpx-augment skill
(scripts 1.3.2; see app/pipeline/README.md). Validation against Project.xsd is
done by app/pipeline/qdpx_validate.py, which needs the package lxml; without
it the file is still written and is reported as not validated.

Standard library only. Everything read and written here is in the project
root, except the file being read back, which may be anywhere on this computer.
"""
import bisect
import datetime
import hashlib
import importlib.util
import os
import re
import sys
import threading
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict

sys.dont_write_bytecode = True

import model                                        # noqa: E402
from study import new_id, now, safe_file            # noqa: E402

NS = "urn:QDA-XML:project:1.0"
RECORD = "qdpx.json"                                # in records/: when the file was last written, in numbers
MODIFIED = "@@QUALCITE-MODIFIED@@"                  # stands for the time of writing until the file is written
# Each kind of thing takes its GUID from its own name space, so the same thing has the
# same GUID in every writing. (A code and a coding already carry a GUID as their id.)
NS_SOURCE = uuid.UUID("6f1d5b0e-7a51-4d0e-9a57-51a1c17e0001")
NS_SELECTION = uuid.UUID("6f1d5b0e-7a51-4d0e-9a57-51a1c17e0002")
NS_USER = uuid.UUID("6f1d5b0e-7a51-4d0e-9a57-51a1c17e0003")
NS_SET = uuid.UUID("6f1d5b0e-7a51-4d0e-9a57-51a1c17e0004")
NS_ITEM = uuid.UUID("6f1d5b0e-7a51-4d0e-9a57-51a1c17e0005")
GUID_RX = re.compile(r"^\{?([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\}?$")
RGB_RX = re.compile(r"^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$")
STAMP_RX = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)?$")
# What XML 1.0 forbids (taken from build_qdpx.py): NVivo checks the text files against it too.
BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
MAX_QDE = 200 * 1024 * 1024                         # the most that is read from a file being read back
MAX_TEXT = 50 * 1024 * 1024
_LOCKS, _LOCKS_GUARD = {}, threading.Lock()
_VALIDATOR = []


# --------------------------------------------------------------------------
# Identities
# --------------------------------------------------------------------------
def as_guid(value):
    """A GUID as this module compares them (lower case, no braces), or None."""
    m = GUID_RX.match(str(value or "").strip())
    return m.group(1).lower() if m else None


def item_guid(ident):
    """The GUID of a code or a coding: its own id, which Qualcite makes as a GUID."""
    return as_guid(ident) or str(uuid.uuid5(NS_ITEM, str(ident)))


def source_guid(source_id):
    return str(uuid.uuid5(NS_SOURCE, source_id))


def selection_guid(source_id, start, end):
    """A selection is a passage of a source: the same passage, the same GUID."""
    return str(uuid.uuid5(NS_SELECTION, "%s:%d:%d" % (source_id, start, end)))


def user_guid(project_id, name):
    return str(uuid.uuid5(NS_USER, "%s:%s" % (project_id, name)))


def set_guid(project_id, code):
    return str(uuid.uuid5(NS_SET, "%s:%s" % (project_id, code)))


# --------------------------------------------------------------------------
# Text: forbidden characters, and positions either side of their removal
# --------------------------------------------------------------------------
def clean(text):
    """(text without the characters XML 1.0 forbids, where they were). Positions are
    counted in Unicode code points, which is how Python counts and what REFI-QDA asks."""
    removed = [m.start() for m in BAD_XML.finditer(text)]
    return (BAD_XML.sub("", text), removed) if removed else (text, removed)


def to_file(pos, removed):
    return pos - bisect.bisect_left(removed, pos) if removed else pos


def from_file(pos, removed):
    for r in removed:
        if r > pos:
            break
        pos += 1
    return pos


def stamp(value, fallback):
    """A time as the file gives it: in UTC, marked Z. Qualcite records some times as
    this computer's local time with no zone; NVivo reads a time with no zone as UTC,
    which would show it hours out, so those are converted here."""
    value = str(value or "")
    m = STAMP_RX.match(value)
    if not m:
        return fallback
    if m.group(2):
        return value
    try:
        local = datetime.datetime.strptime(value[:19], "%Y-%m-%dT%H:%M:%S")
        return local.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, OverflowError, OSError):
        return fallback


# --------------------------------------------------------------------------
# Writing
# --------------------------------------------------------------------------
def picture(study):
    """Everything the file is made from, copied out of the study. Take it with the
    study's lock held; the file is then built and written without it."""
    p = study.p
    sources = []
    for s in study.sources:
        text = study.text(s)
        if text is not None:
            sources.append({"id": s["id"], "name": s["name"], "group": s.get("group"),
                            "added": s.get("added"), "built": (s.get("built") or {}).get("when"), "text": text})
    return {"id": p.id, "name": p.name, "created": p.d.get("created"), "coder": study.coder(),
            "groups": [dict(g) for g in p.groups], "sources": sources,
            "codes": [dict(c, color=study.top_color(c["id"])) for c in study.codes],
            "codings": [dict(c) for c in study.codings]}


def _esc(value, attr=False):
    s = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if attr:
        return s.replace('"', "&quot;").replace("\t", "&#9;").replace("\n", "&#10;").replace("\r", "&#13;")
    return s.replace("\r", "&#13;")


class _El:
    def __init__(self, tag, attrs=(), text=None):
        self.tag, self.attrs, self.text, self.kids = tag, list(attrs), text, []

    def add(self, tag, attrs=(), text=None):
        kid = _El(tag, attrs, text)
        self.kids.append(kid)
        return kid

    def lines(self, out, depth=0):
        pad = " " * depth
        head = "%s<%s%s" % (pad, self.tag, "".join(' %s="%s"' % (k, _esc(v, True)) for k, v in self.attrs))
        if self.kids:
            out.append(head + ">")
            for kid in self.kids:
                kid.lines(out, depth + 1)
            out.append("%s</%s>" % (pad, self.tag))
        elif self.text:
            out.append("%s>%s</%s>" % (head, _esc(self.text), self.tag))
        else:
            out.append(head + "/>")


def build(pic, version=""):
    """(project.qde as bytes, {name in the file: text}, counts) for a picture of the
    project. The time of writing is left as MODIFIED, so that the same project gives
    the same bytes; write() puts the time in."""
    pid = pic["id"]
    made = stamp(pic.get("created"), "2000-01-01T00:00:00Z")
    by_source = {s["id"]: s for s in pic["sources"]}
    code_guid = {c["id"]: item_guid(c["id"]) for c in pic["codes"]}
    codings = [c for c in pic["codings"] if c["source"] in by_source and c["code"] in code_guid]
    users = sorted({c["user"] for c in codings} | {pic["coder"]})
    uid = {name: user_guid(pid, name) for name in users}
    me = uid[pic["coder"]]

    root = _El("Project", [("xmlns:xsd", "http://www.w3.org/2001/XMLSchema"),
                           ("xmlns:xsi", "http://www.w3.org/2001/XMLSchema-instance"), ("xmlns", NS),
                           ("name", clean(pic["name"])[0]), ("origin", ("Qualcite " + version).strip()),
                           ("creatingUserGUID", me), ("creationDateTime", made),
                           ("modifyingUserGUID", me), ("modifiedDateTime", MODIFIED), ("basePath", "")])
    el = root.add("Users")
    for name in users:
        el.add("User", [("guid", uid[name]), ("name", clean(name)[0])])

    if pic["codes"]:                                 # an empty <Codes> is not valid REFI-QDA
        codes = root.add("CodeBook").add("Codes")
        known = set(code_guid)

        def add_codes(parent_el, parent_id, seen):
            for c in pic["codes"]:
                parent = c.get("parent") if c.get("parent") in known else None
                if parent != parent_id or c["id"] in seen:
                    continue
                attrs = [("guid", code_guid[c["id"]]), ("name", clean(c["name"])[0]), ("isCodable", "true")]
                if c.get("color") and RGB_RX.match(c["color"]):
                    attrs.append(("color", c["color"]))
                e = parent_el.add("Code", attrs)
                if c.get("description"):
                    e.add("Description", text=clean(c["description"])[0])
                add_codes(e, c["id"], seen | {c["id"]})
        add_codes(codes, None, frozenset())

    files, n_sel, n_cod, n_removed = {}, 0, 0, 0
    spans = defaultdict(lambda: defaultdict(list))
    for c in codings:
        spans[c["source"]][(int(c["start"]), int(c["end"]))].append(c)
    if pic["sources"]:
        sources = root.add("Sources")
        for s in pic["sources"]:
            text, removed = clean(s["text"])
            n_removed += len(removed)
            guid = source_guid(s["id"])
            files["Sources/%s.txt" % guid] = text
            added = stamp(s.get("added"), made)
            src = sources.add("TextSource", [("guid", guid), ("name", clean(s["name"])[0]),
                                             ("plainTextPath", "internal://%s.txt" % guid),
                                             ("creatingUser", me), ("creationDateTime", added),
                                             ("modifyingUser", me), ("modifiedDateTime", stamp(s.get("built"), added))])
            src.add("Description")
            for (a, b), cs in sorted(spans[s["id"]].items()):
                fa, fb = to_file(a, removed), to_file(b, removed)
                if not 0 <= fa < fb <= len(text):
                    continue                         # not a passage of this text; never written
                cs.sort(key=lambda c: (stamp(c.get("created"), made), c["id"]))
                who, when = uid[cs[0]["user"]], stamp(cs[0].get("created"), made)
                sel = src.add("PlainTextSelection", [
                    ("guid", selection_guid(s["id"], a, b)), ("name", " ".join(text[fa:fb][:60].split())),
                    ("startPosition", fa), ("endPosition", fb), ("creatingUser", who), ("creationDateTime", when),
                    ("modifyingUser", who), ("modifiedDateTime", when)])
                notes = [clean(c["note"])[0] for c in cs if c.get("note")]
                sel.add("Description", text=" | ".join(notes) or None)
                for c in cs:
                    cod = sel.add("Coding", [("guid", item_guid(c["id"])), ("creatingUser", uid[c["user"]]),
                                             ("creationDateTime", stamp(c.get("created"), made))])
                    cod.add("CodeRef", [("targetGUID", code_guid[c["code"]])])
                    n_cod += 1
                n_sel += 1

    n_sets = 0
    if pic["groups"]:                                # a project without groups writes no Sets
        sets = root.add("Sets")
        for g in pic["groups"]:
            e = sets.add("Set", [("guid", set_guid(pid, g["code"])), ("name", clean(g.get("set") or g["code"])[0])])
            e.add("Description", text=clean(g.get("label") or "")[0] or None)
            for s in pic["sources"]:
                if s.get("group") == g["code"]:
                    e.add("MemberSource", [("targetGUID", source_guid(s["id"]))])
            n_sets += 1

    out = ['<?xml version="1.0" encoding="utf-8"?>']
    root.lines(out)
    counts = {"sources": len(pic["sources"]), "codes": len(pic["codes"]), "codings": n_cod, "passages": n_sel,
              "sets": n_sets, "coders": len(users), "characters removed": n_removed}
    return ("\n".join(out) + "\n").encode("utf-8"), files, counts


def fingerprint(qde, files):
    h = hashlib.sha1(qde)
    for name in sorted(files):
        h.update(name.encode("utf-8"))
        h.update(files[name].encode("utf-8"))
    return h.hexdigest()


def validator():
    """app/pipeline/qdpx_validate.py, loaded as a module. The only place lxml is used."""
    if not _VALIDATOR:
        spec = importlib.util.spec_from_file_location("qualcite_qdpx_validate",
                                                      os.path.join(model.PIPE, "qdpx_validate.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _VALIDATOR.append(mod)
    return _VALIDATOR[0]


def validate(qde):
    """{state: 'valid' | 'invalid' | 'not validated', problems: [...]}"""
    try:
        return validator().check(qde)
    except Exception as err:                         # a fault in checking must never stop the writing
        return {"state": "not validated", "problems": ["The check itself failed: %s" % type(err).__name__]}


def file_name(project):
    return safe_file(project.name).replace(" ", "_") + ".qdpx"


def record(project):
    """What is known of the last writing, from records/qdpx.json. Counts and a file name."""
    try:
        d = model.read_json(project.path("records", RECORD))
    except (OSError, ValueError):
        d = {}
    d["exists"] = bool(d.get("file")) and os.path.isfile(project.path("qdpx", d["file"]))
    return d


def _lock_for(path):
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(os.path.normcase(os.path.abspath(path)), threading.Lock())


STEPS = 4                                              # read the project; build the file; check it; write it


def write(study, version="", force=False, each=None):
    """Write the fixed file if the project has changed since it was last written.
    Returns the record of the writing, with `changed` and, on the screen only,
    `problems` (what the schema check said)."""
    if each:
        each(0, STEPS)                                 # 3.1.0: how far, for the page's bar
    with study.lock:
        pic = picture(study)
        project = study.p
    return write_picture(project, pic, version, force, each)


def write_picture(project, pic, version="", force=False, each=None):
    each = each or (lambda *a: None)
    each(1, STEPS)
    qde, files, counts = build(pic, version)
    mark = fingerprint(qde, files)
    folder = project.path("qdpx")
    name = file_name(project)
    target = os.path.join(folder, name)
    with _lock_for(folder):
        last = record(project)
        if not force and last.get("fingerprint") == mark and last.get("file") == name and last["exists"] \
                and not last.get("error"):
            return dict(last, changed=False, problems=[])
        when = model.now()
        qde = qde.replace(MODIFIED.encode("ascii"), stamp(when, "2000-01-01T00:00:00Z").encode("ascii"))
        each(2, STEPS)
        result = validate(qde)
        each(3, STEPS)
        os.makedirs(folder, exist_ok=True)
        tmp = target + ".writing"                    # written whole under another name, then moved into place
        rec = {"file": name, "written": when, "validated": result["state"], "n_problems": len(result["problems"]),
               "counts": counts, "fingerprint": mark, "version": version, "error": ""}
        try:
            model.clear(tmp)                         # 6.4.0: a link put there is taken away, never written through
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("project.qde", qde)
                for arc in sorted(files):
                    z.writestr(arc, files[arc].encode("utf-8"))
            for attempt in range(4):                 # another program may have the file open for a moment
                try:
                    os.replace(tmp, target)
                    break
                except OSError:
                    if attempt == 3:
                        raise
                    time.sleep(0.4)
        except OSError:
            try:
                os.remove(tmp)
            except OSError:
                pass
            # most often another program has the file open; it is tried again at the next change
            rec = dict(last, error="The file could not be replaced. Another program may have it open. "
                                   "Qualcite will try again at the next change.", tried=when)
            rec.pop("exists", None)
            model.write_json(project.path("records", RECORD), rec)
            return dict(rec, exists=last["exists"], changed=False, problems=[])
        old = last.get("file")
        if old and old != name and os.path.basename(old) == old and old.lower().endswith(".qdpx"):
            try:                                     # the project was renamed: there is one automatic file, not two
                os.remove(os.path.join(folder, old))
            except OSError:
                pass
        model.write_json(project.path("records", RECORD), rec)
        return dict(rec, exists=True, changed=True, problems=result["problems"])


# --------------------------------------------------------------------------
# Reading back: codebook and codings onto sources already in the project
# --------------------------------------------------------------------------
def _q(tag):
    return "{%s}%s" % (NS, tag)


def _read(z, name, most):
    info = z.getinfo(name)
    if info.file_size > most:
        raise ValueError("That file is larger than Qualcite will read.")
    return z.read(name)


def _open(path):
    """(root element, function giving a TextSource's text or None)."""
    if not os.path.isfile(path):
        raise ValueError("No file was found there.")
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise ValueError("That is not a .qdpx file.")
    names = z.namelist()
    qde = [n for n in names if n.lower().endswith(".qde")]
    if len(qde) != 1:
        raise ValueError("That is not a .qdpx file: it has no project description inside it.")
    data = _read(z, qde[0], MAX_QDE)
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ValueError("That file is not plain REFI-QDA, and Qualcite will not read it.")
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise ValueError("That file's project description could not be read.")
    if root.tag != _q("Project"):
        raise ValueError("That file is not a REFI-QDA project.")
    by_base = {os.path.basename(n).lower(): n for n in names}

    def text_of(src):
        inline = src.find(_q("PlainTextContent"))
        if inline is not None:
            return inline.text or ""
        ref = src.get("plainTextPath") or ""
        name = by_base.get(os.path.basename(ref.split("://", 1)[-1].replace("\\", "/")).lower())
        if not ref or not name:
            return None
        try:
            return _read(z, name, MAX_TEXT).decode("utf-8-sig")
        except (UnicodeDecodeError, ValueError):
            return None
    return root, text_of


def plain_ends(text):
    """(the text with every line end written as a single line feed, where a carriage
    return was dropped to make it so). NVivo writes each line end as two characters and
    counts both; Qualcite writes and counts one. The words are the same."""
    dropped = [m.start() for m in re.finditer("\r\n", text)]
    return text.replace("\r\n", "\n").replace("\r", "\n"), dropped


def read_back(study, path, apply=False):
    """Check a .qdpx against the project and, with apply, bring in what is new: codes
    the project does not have and codings it does not have, on sources whose text in
    the file is identical to the project's. Returns counts, and for the screen the
    codes that are new or that differ.

    Never: a new source, a change to any text, a change to a code the project already
    has (Qualcite keeps its own name, description and place), or a removal."""
    root, text_of = _open(path)
    src_n = {"in the file": 0, "matched": 0, "matched by their text": 0, "refused: text differs": 0,
             "not in the project": 0,
             "other kinds, not read": 0, "in the project but not in the file": 0}
    code_n = {"in the file": 0, "already in the project": 0, "differing (Qualcite's kept)": 0, "new": 0}
    cod_n = {"in the file": 0, "already in the project": 0, "new": 0, "on interviews not matched": 0,
             "not placed": 0, "in the project but not in the file": 0}

    # -- sources ---------------------------------------------------------
    mine, by_text = {}, defaultdict(list)
    for s in study.sources:
        text = study.text(s)
        if text is None:
            continue
        cleaned, removed = clean(text)
        mine[source_guid(s["id"])] = (s, cleaned, removed)
        by_text[cleaned].append(source_guid(s["id"]))
    by_name = {s["name"]: source_guid(s["id"]) for s in study.sources}
    matched, used = [], set()                        # (element, source, places dropped, length in the file)
    sources_el = root.find(_q("Sources"))
    for el in (list(sources_el) if sources_el is not None else []):
        if el.tag != _q("TextSource"):
            src_n["other kinds, not read"] += 1
            continue
        src_n["in the file"] += 1
        raw = text_of(el)
        theirs, dropped = plain_ends(raw) if raw is not None else (None, [])
        guid = as_guid(el.get("guid"))
        how = "matched"
        if guid not in mine:                         # NVivo gives every source a new GUID when it exports
            same = [g for g in by_text.get(theirs, []) if g not in used] if theirs is not None else []
            if len(same) != 1:
                known = by_name.get(" ".join((el.get("name") or "").split()))
                src_n["refused: text differs" if known in mine and known not in used else "not in the project"] += 1
                continue
            guid, how = same[0], "matched by their text"
        s, cleaned, removed = mine[guid]
        if theirs != cleaned or guid in used:
            src_n["refused: text differs"] += 1
            continue
        used.add(guid)
        src_n[how] += 1
        matched.append((el, s, (dropped, removed), len(raw)))
    src_n["in the project but not in the file"] = len(mine) - len(used)

    # -- codes: by GUID, then by name and place in the tree ----------------
    by_id = {item_guid(c["id"]): c for c in study.codes}
    taken = {c["id"] for c in study.codes}
    code_map, new_codes, differ, new_paths = {}, [], [], []
    path_of = {c["id"]: study.code_path(c["id"]) for c in study.codes}

    def walk(parent_el, parent_id, their_path):
        for el in parent_el:
            if el.tag != _q("Code"):
                continue
            code_n["in the file"] += 1
            name = " ".join((el.get("name") or "").split()) or "(no name)"
            d = el.find(_q("Description"))
            desc = (d.text or "").strip() if d is not None else ""
            guid = as_guid(el.get("guid"))
            path = their_path + [name]
            code = by_id.get(guid)
            if code is None:
                code = next((c for c in study.codes + new_codes
                             if c.get("parent") == parent_id and c["name"].lower() == name.lower()), None)
            if code is None:
                cid = guid if guid and guid not in taken else new_id()
                taken.add(cid)
                color = el.get("color") if RGB_RX.match(el.get("color") or "") else None
                code = {"id": cid, "name": name, "parent": parent_id, "description": desc, "color": color,
                        "created": now()}
                new_codes.append(code)
                path_of[cid] = " > ".join(path)
                new_paths.append(path_of[cid])
                code_n["new"] += 1
            else:
                code_n["already in the project"] += 1
                what = []
                if code["name"] != name:
                    what.append("name")
                if (code.get("description") or "").strip() != desc:
                    what.append("description")
                if code.get("parent") != parent_id:
                    what.append("place")
                if what and code not in new_codes:
                    code_n["differing (Qualcite's kept)"] += 1
                    differ.append({"qualcite": path_of.get(code["id"], code["name"]), "file": " > ".join(path),
                                   "what": what})
            if guid:
                code_map[guid] = code["id"]
            walk(el, code["id"], path)
    book = root.find(_q("CodeBook"))
    codes_el = book.find(_q("Codes")) if book is not None else None
    if codes_el is not None:
        walk(codes_el, None, [])

    # -- codings ---------------------------------------------------------
    users = {}
    users_el = root.find(_q("Users"))
    for u in (list(users_el) if users_el is not None else []):
        if as_guid(u.get("guid")):
            users[as_guid(u.get("guid"))] = " ".join((u.get("name") or "").split())
    have = {(c["source"], c["code"], c["start"], c["end"]) for c in study.codings}
    ids = {c["id"] for c in study.codings}
    new_codings = []
    seen = set()
    matched_els = {id(el) for el, _s, _r, _n in matched}
    for el in (list(sources_el) if sources_el is not None else []):
        if el.tag == _q("TextSource") and id(el) not in matched_els:
            n = len(el.findall(_q("PlainTextSelection") + "/" + _q("Coding"))) + len(el.findall(_q("Coding")))
            cod_n["in the file"] += n
            cod_n["on interviews not matched"] += n
    for el, s, removed, length in matched:
        passages = [(sel.get("startPosition"), sel.get("endPosition"), sel, sel.findall(_q("Coding")))
                    for sel in el.findall(_q("PlainTextSelection"))]
        whole = el.findall(_q("Coding"))              # a coding of the whole source
        if whole:
            passages.append((0, length, None, whole))
        for a, b, sel, cods in passages:
            try:
                a, b = int(a), int(b)
            except (TypeError, ValueError):
                a = b = -1
            ok = 0 <= a < b <= length
            dropped, stripped = removed
            start, end = [from_file(to_file(x, dropped), stripped) for x in (a, b)] if ok else (0, 0)
            if ok:                                   # NVivo takes in the paragraph mark after a passage; Qualcite
                body = study.text(s)                 # never keeps white space at either end of one
                while end > start and body[end - 1].isspace():
                    end -= 1
                while start < end and body[start].isspace():
                    start += 1
            ok = ok and start < end
            d = sel.find(_q("Description")) if sel is not None else None
            note = (d.text or "").strip() if d is not None else ""
            for cod in cods:
                cod_n["in the file"] += 1
                ref = cod.find(_q("CodeRef"))
                cid = code_map.get(as_guid(ref.get("targetGUID"))) if ref is not None else None
                if not ok or cid is None:
                    cod_n["not placed"] += 1
                    continue
                key = (s["id"], cid, start, end)
                seen.add(key)
                if key in have:
                    cod_n["already in the project"] += 1
                    continue
                have.add(key)
                guid = as_guid(cod.get("guid"))
                cid2 = guid if guid and guid not in ids else new_id()
                ids.add(cid2)
                new_codings.append({"id": cid2, "source": s["id"], "start": start, "end": end, "code": cid,
                                    "user": users.get(as_guid(cod.get("creatingUser"))) or "Imported",
                                    "created": stamp(cod.get("creationDateTime"), now()), "note": note})
                cod_n["new"] += 1
    in_file = {s["id"] for _el, s, _r, _n in matched}
    cod_n["in the project but not in the file"] = len(
        [c for c in study.codings if c["source"] in in_file
         and (c["source"], c["code"], c["start"], c["end"]) not in seen])

    result = {"sources": src_n, "codes": code_n, "codings": cod_n, "applied": False,
              "new_codes": sorted(new_paths)[:200], "differing": differ[:200]}
    if apply:
        used_codes = {c["code"] for c in new_codings}
        study.backup()                               # a copy of the project file, before anything is changed
        study.codes.extend(new_codes)
        study.codings.extend(new_codings)
        study.save()
        result.update(applied=True, added={"codes": len(new_codes), "codings": len(new_codings),
                                           "codes used": len(used_codes)})
    return result
