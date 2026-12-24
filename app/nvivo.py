#!/usr/bin/env python3
"""nvivo.py - the identifiable NVivo file, with synchronised recordings
(docs/DESIGN-history.md section 15, "Step 6", and section 16, "Step 9 as built").
Run on the researcher's computer; no AI takes part.

Step 6 of the Workflow keeps one .qdpx in the project folder: anonymised text, the
codebook and every coding (app/qdpx.py). This module writes a second file, for reading
and coding in NVivo against the recordings:

    <locked>/nvivo/<project>_NVivo_identifiable.qdpx

It is made from the same picture the site is made from (sitebuild.restored): each
interview in its tidied wording with the real wording put back, corrected turns as the
researcher typed them, and every coding at its place in that wording. So it is
IDENTIFIABLE, is written in the locked store and nowhere else, and is never read back:
codes and codings return to Qualcite through the anonymised .qdpx only.

The layout is the one AnonTranscripts' build_nvivo.py 1.0.0 writes (upstream/), which
follows what NVivo 15.7 itself exports, with the two limits found by test on
22 November 2026 kept:

  - an interview with a recording is one video (or audio) source that points to its
    recording where it lies in the locked store (linked, never copied into the file);
  - its transcript beside it: one row for each turn, the speaker's name opening the
    row, each row tied to its time. A turn is cut into separate rows wherever a coded
    passage begins or ends inside it, because NVivo codes a transcript through this
    format by whole rows; the time of a row that begins inside a turn is worked out
    between that turn's time and the next, and is approximate;
  - a transcript is stored in parts of at most PART_CHARS characters, because a coded
    row may not begin beyond character 32,767 of its part;
  - every coding, on those rows, under the coder's own name; the codebook;
  - a Case for each interview with its group as an attribute; a Set for each group;
  - memos: about the file, and for each interview the notes on its codings (no memo
    longer than MEMO_CHARS);
  - an interview with no recording is an ordinary text source, coded by position.

What this module returns and records is counts. Standard library only.
"""
import io
import os
import re
import sys
import threading
import uuid
import zipfile
from collections import Counter, defaultdict

sys.dont_write_bytecode = True

import media                                        # noqa: E402
import model                                        # noqa: E402
import qdpx                                         # noqa: E402
from text import natural, parse_turns               # noqa: E402

FOLDER = "nvivo"                                    # in the locked store
RECORD = "nvivo.json"                               # in the project's records: counts and one mark
PART_CHARS = 30000
MEMO_CHARS = 12000
NS_NVIVO = uuid.UUID("5b0e1c7e-3f2a-4c55-9d07-6a1f0c2e9b41")
STAMP_RX = re.compile(r"\[?\d\d:\d\d:\d\d(?:\.\d+)?\]?[ \t]+")
_LOCK = threading.Lock()
ABOUT = ("IDENTIFIABLE: real names, and links to the recordings. The NVivo file in this folder is written by "
         "Qualcite (Workflow page, step 4: the qdpx segment) from the same wording as the site. Qualcite replaces it each time it is built, so "
         "keep your working NVivo project somewhere else in the locked store. Never share it; never open it "
         "with an AI.\n")


def guid(*what):
    """The same thing, the same GUID, every time the file is built."""
    return str(uuid.uuid5(NS_NVIVO, "\x1f".join(str(w) for w in what)))


def file_name(project):
    return os.path.splitext(qdpx.file_name(project))[0] + "_NVivo_identifiable.qdpx"


def place(locked):
    return os.path.join(locked, FOLDER) if locked else ""


def docx_bytes(rows):
    """A minimal Word copy of a transcript, a paragraph for each row (NVivo's own export
    carries one beside the plain text)."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as d:
        fixed = (2000, 1, 1, 0, 0, 0)               # the same bytes from the same rows

        def put(name, text):
            d.writestr(zipfile.ZipInfo(name, fixed), text)
        put("[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/'
            'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-'
            'package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override '
            'PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
            'wordprocessingml.document.main+xml"/></Types>')
        put("_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.'
            'openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.'
            'openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
        body = "".join('<w:p><w:r><w:t xml:space="preserve">%s</w:t></w:r></w:p>' % qdpx._esc(r) for r in rows)
        put("word/document.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.'
            'openxmlformats.org/wordprocessingml/2006/main"><w:body>%s<w:p/><w:sectPr/></w:body></w:document>' % body)
    return b.getvalue()


def rows_of(text, spans):
    """The rows of one interview: [[start, end, milliseconds, words, first row of its turn]].
    `spans` are the coded passages (start, end) in `text`. Each turn is a row, from the
    speaker's name to its last word, cut wherever a passage begins or ends inside it."""
    turns = []
    for t in parse_turns(text):
        m = STAMP_RX.match(text, t["start"])
        bs = m.end() if m else t["body"]
        if t["end"] > bs:
            turns.append((bs, t["end"], int(round(t["t"] * 1000))))
    rows = []
    for i, (bs, be, t0) in enumerate(turns):
        t1 = turns[i + 1][2] if i + 1 < len(turns) else t0 + max(5000, int((be - bs) / 15 * 1000))
        if t1 <= t0:
            t1 = t0 + 1000
        cuts = {bs, be}
        for a, b in spans:
            x, y = max(a, bs), min(b, be)
            while x < y and text[x].isspace():
                x += 1
            while y > x and text[y - 1].isspace():
                y -= 1
            if x < y:
                cuts.update((x, y))
        cs, first = sorted(cuts), True
        for c0, c1 in zip(cs, cs[1:]):
            seg = text[c0:c1]
            st = seg.strip()
            if not st:
                continue
            lead = len(seg) - len(seg.lstrip())
            ms = int(round((t0 + (c0 - bs) / (be - bs) * (t1 - t0)) / 10) * 10)
            rows.append([c0 + lead, c0 + lead + len(st), ms, qdpx.BAD_XML.sub("", " ".join(st.split())), first])
            first = False
    last = -10
    for r in rows:                                   # times never stand still or run back
        if r[2] <= last:
            r[2] = last + 10
        last = r[2]
    return rows, len(turns)


def parts_of(rows, most=PART_CHARS):
    """The rows in parts no longer than `most` characters, cut where a turn begins; one
    very long turn lets its rows break across parts."""
    parts, size, i = [[]], 0, 0
    while i < len(rows):
        j = i + 1
        while j < len(rows) and not rows[j][4]:
            j += 1
        block = sum(len(rows[k][3]) + 1 for k in range(i, j))
        if parts[-1] and size + block > most:
            parts.append([])
            size = 0
        if block > most:
            for k in range(i, j):
                n = len(rows[k][3]) + 1
                if parts[-1] and size + n > most:
                    parts.append([])
                    size = 0
                parts[-1].append(k)
                size += n
        else:
            parts[-1].extend(range(i, j))
            size += block
        i = j
    return parts


def memo_pieces(title, intro, items, most=MEMO_CHARS):
    """[(title, text)]: a memo too long for NVivo is written as several."""
    chunks, chunk, size = [], [], 0
    for it in items:
        it = it[:most - len(intro) - 200]
        if chunk and size + len(it) + 2 > most - len(intro) - 200:
            chunks.append(chunk)
            chunk, size = [], 0
        chunk.append(it)
        size += len(it) + 2
    chunks.append(chunk)
    return [(title + (" (%d of %d)" % (n + 1, len(chunks)) if len(chunks) > 1 else ""), intro + "\n\n".join(ch) + "\n")
            for n, ch in enumerate(chunks)]


def build(pic, recordings, version="", part_chars=PART_CHARS):
    """(project.qde as bytes, {name in the file: bytes}, counts) for a picture with the real
    wording put back (restore.picture). `recordings` is {source id: (kind, full path)} for
    the interviews that have one. IDENTIFIABLE in what it is given and what it returns,
    except the counts."""
    pid = pic["id"]
    made = qdpx.stamp(pic.get("created"), "2000-01-01T00:00:00Z")
    sources = sorted(pic["sources"], key=lambda s: natural(s["name"]))
    by_source = {s["id"]: s for s in sources}
    code_guid = {c["id"]: qdpx.item_guid(c["id"]) for c in pic["codes"]}
    code_path = {}
    by_id = {c["id"]: c for c in pic["codes"]}
    for c in pic["codes"]:
        names, at, seen = [], c, set()
        while at is not None and at["id"] not in seen:
            seen.add(at["id"])
            names.append(at["name"])
            at = by_id.get(at.get("parent"))
        code_path[c["id"]] = " > ".join(reversed(names))
    codings = [c for c in pic["codings"] if c["source"] in by_source and c["code"] in code_guid]
    users = sorted({c.get("user") or pic["coder"] for c in codings} | {pic["coder"]})
    uid = {name: qdpx.user_guid(pid, name) for name in users}
    me = uid[pic["coder"]]
    group = {g["code"]: g for g in pic["groups"]}
    tot = Counter()

    root = qdpx._El("Project", [("xmlns:xsd", "http://www.w3.org/2001/XMLSchema"),
                                ("xmlns:xsi", "http://www.w3.org/2001/XMLSchema-instance"), ("xmlns", qdpx.NS),
                                ("name", qdpx.clean(pic["name"])[0] + " (identifiable, with recordings)"),
                                ("origin", ("Qualcite " + version).strip() + ", NVivo 15.7 layout"),
                                ("creatingUserGUID", me), ("creationDateTime", made),
                                ("modifyingUserGUID", me), ("modifiedDateTime", qdpx.MODIFIED), ("basePath", "")])
    el = root.add("Users")
    for name in users:
        el.add("User", [("guid", uid[name]), ("name", qdpx.clean(name)[0])])
    if pic["codes"]:
        codes = root.add("CodeBook").add("Codes")
        known = set(code_guid)

        def add_codes(parent_el, parent_id, seen):
            for c in pic["codes"]:
                parent = c.get("parent") if c.get("parent") in known else None
                if parent != parent_id or c["id"] in seen:
                    continue
                attrs = [("guid", code_guid[c["id"]]), ("name", qdpx.clean(c["name"])[0]), ("isCodable", "true")]
                if c.get("color") and qdpx.RGB_RX.match(c["color"]):
                    attrs.append(("color", c["color"]))
                e = parent_el.add("Code", attrs)
                if c.get("description"):
                    e.add("Description", text=qdpx.clean(c["description"])[0])
                add_codes(e, c["id"], seen | {c["id"]})
        add_codes(codes, None, frozenset())

    variables = root.add("Variables")
    var = {}
    for n in ("Participant:Group", "Participant:Group code"):
        var[n] = guid(pid, "variable", n)
        variables.add("Variable", [("guid", var[n]), ("name", n), ("typeOfVariable", "Text")])
    cases = root.add("Cases")
    srcs = root.add("Sources")
    payload, memos, members = {}, [], defaultdict(list)
    spans = defaultdict(lambda: defaultdict(list))
    for c in codings:
        try:
            spans[c["source"]][(int(c["start"]), int(c["end"]))].append(c)
        except (TypeError, ValueError):
            tot["passages not placed"] += 1

    for s in sources:
        sid, text = s["id"], s["text"]
        mine = {k: v for k, v in spans[sid].items() if 0 <= k[0] < k[1] <= len(text)}
        tot["passages not placed"] += len(spans[sid]) - len(mine)
        name = qdpx.clean(s["name"])[0]
        added = qdpx.stamp(s.get("added"), made)
        stamp = [("creatingUser", me), ("creationDateTime", added), ("modifyingUser", me),
                 ("modifiedDateTime", qdpx.stamp(s.get("built"), added))]
        sguid = guid(pid, "source", sid)
        g = group.get(s.get("group"))
        what = "%s interview." % (g.get("label") or g["code"]) if g else "Interview."
        rows, n_turns = rows_of(text, sorted(mine))
        rec = recordings.get(sid)
        notes = []
        if rec and rows:
            kind, path = rec
            link = "absolute://" + path
            v = srcs.add("VideoSource" if kind == "video" else "AudioSource",
                         [("guid", sguid), ("name", name), ("path", link), ("currentPath", link)] + stamp)
            v.add("Description", text=what)
            sp, to, holder = {}, {}, {}
            parts = parts_of(rows, part_chars)
            for n, ch in enumerate(parts):
                tg = guid(pid, "transcript", sid, n)
                T = v.add("Transcript", [("guid", guid(pid, "transcript element", sid, n)),
                                         ("richTextPath", "internal://%s.docx" % tg),
                                         ("plainTextPath", "internal://%s.txt" % tg)] + stamp)
                ctext = "\n".join(rows[k][3] for k in ch) + "\n"
                payload["Sources/%s.txt" % tg] = b"\xef\xbb\xbf" + ctext.encode("utf-8")
                payload["Sources/%s.docx" % tg] = docx_bytes([rows[k][3] for k in ch])
                p = 0
                for k in ch:
                    sp[k], holder[k] = guid(pid, "sync", sid, k), T
                    T.add("SyncPoint", [("guid", sp[k]), ("timeStamp", rows[k][2]), ("position", p)])
                    p += len(rows[k][3]) + 1
                endg, nk = guid(pid, "sync end", sid, n), ch[-1] + 1
                endms = rows[nk][2] if nk < len(rows) else rows[-1][2] + max(5000, int(len(rows[-1][3]) / 15 * 1000))
                T.add("SyncPoint", [("guid", endg), ("timeStamp", max(endms, rows[ch[-1]][2] + 10)),
                                    ("position", len(ctext))])
                for i, k in enumerate(ch):
                    to[k] = sp[ch[i + 1]] if i + 1 < len(ch) else endg
                tot["largest part (characters)"] = max(tot["largest part (characters)"], len(ctext))
                tot["transcript parts"] += 1
            for (a, b), cs in sorted(mine.items()):
                idx = [k for k, r in enumerate(rows) if r[0] < b and r[1] > a]
                if not idx:
                    tot["passages not placed"] += 1
                    continue
                cs.sort(key=lambda c: (qdpx.stamp(c.get("created"), made), str(c["id"])))
                who = uid[cs[0].get("user") or pic["coder"]]
                when = qdpx.stamp(cs[0].get("created"), made)
                for n, k in enumerate(idx):
                    e = holder[k].add("TranscriptSelection", [
                        ("guid", guid(pid, "selection", sid, a, b, n)), ("fromSyncPoint", sp[k]),
                        ("toSyncPoint", to[k]), ("creatingUser", who), ("creationDateTime", when),
                        ("modifyingUser", who), ("modifiedDateTime", when)])
                    e.add("Description")
                    for c in cs:
                        cod = e.add("Coding", [("guid", guid(pid, "coding", c["id"], n)),
                                               ("creatingUser", uid[c.get("user") or pic["coder"]]),
                                               ("creationDateTime", qdpx.stamp(c.get("created"), made))])
                        cod.add("CodeRef", [("targetGUID", code_guid[c["code"]])])
                    tot["coded rows"] += 1
                if len(idx) > 1:
                    tot["passages across rows"] += 1
                tot["passages"] += 1
                tot["codings"] += len(cs)
                ms = rows[idx[0]][2]
                for c in cs:
                    if c.get("note"):
                        notes.append("%02d:%02d:%02d\n%s\n%s" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60,
                                                                 code_path[c["code"]], qdpx.clean(c["note"])[0]))
            tot["interviews with a recording"] += 1
            tot["rows"] += len(rows)
        else:                                        # no recording: a text, coded by position
            clean, removed = qdpx.clean(text)
            payload["Sources/%s.txt" % sguid] = clean.encode("utf-8")
            v = srcs.add("TextSource", [("guid", sguid), ("name", name), ("plainTextPath", "internal://%s.txt" % sguid)]
                         + stamp)
            v.add("Description", text=what + " No recording was found for it.")
            for (a, b), cs in sorted(mine.items()):
                fa, fb = qdpx.to_file(a, removed), qdpx.to_file(b, removed)
                if not 0 <= fa < fb <= len(clean):
                    tot["passages not placed"] += 1
                    continue
                cs.sort(key=lambda c: (qdpx.stamp(c.get("created"), made), str(c["id"])))
                who = uid[cs[0].get("user") or pic["coder"]]
                when = qdpx.stamp(cs[0].get("created"), made)
                e = v.add("PlainTextSelection", [("guid", guid(pid, "selection", sid, a, b, 0)),
                                                 ("name", " ".join(clean[fa:fb][:60].split())),
                                                 ("startPosition", fa), ("endPosition", fb), ("creatingUser", who),
                                                 ("creationDateTime", when), ("modifyingUser", who),
                                                 ("modifiedDateTime", when)])
                e.add("Description", text=" | ".join(qdpx.clean(c["note"])[0] for c in cs if c.get("note")) or None)
                for c in cs:
                    cod = e.add("Coding", [("guid", guid(pid, "coding", c["id"], 0)),
                                           ("creatingUser", uid[c.get("user") or pic["coder"]]),
                                           ("creationDateTime", qdpx.stamp(c.get("created"), made))])
                    cod.add("CodeRef", [("targetGUID", code_guid[c["code"]])])
                tot["passages"] += 1
                tot["codings"] += len(cs)
            tot["interviews without a recording"] += 1
        tot["turns"] += n_turns
        case = cases.add("Case", [("guid", guid(pid, "case", sid)), ("name", name)])
        case.add("Description", text=what)
        for n, val in (("Participant:Group", (g.get("label") or g["code"]) if g else "Not recorded"),
                       ("Participant:Group code", g["code"] if g else "Not recorded")):
            vv = case.add("VariableValue")
            vv.add("VariableRef", [("targetGUID", var[n])])
            vv.add("TextValue", text=qdpx.clean(val)[0])
        case.add("SourceRef", [("targetGUID", sguid)])
        if g:
            members[g["code"]].append(sguid)
        if notes:
            tot["notes on codings"] += len(notes)
            memos += memo_pieces("Coding notes: %s" % name, "Notes on individual codings, %s\n\nEach entry: the time "
                                 "of the coded passage, the code, the note.\n\n" % name, notes)

    about = (
        "%s: for NVivo, with synchronised recordings. IDENTIFIABLE.\n\n" % qdpx.clean(pic["name"])[0] +
        "What this file is. Written by Qualcite %s from the same wording as the project's site: %d interviews, "
        "a codebook of %d codes, %d coded passages carrying %d codings, a Case for each interview with its group, "
        "and a Set for each group.\n\n" % (version, len(sources), len(pic["codes"]), tot["passages"], tot["codings"]) +
        "Transcripts. Each interview is its recording with the transcript beside it, in the wording tidied on the "
        "researcher's computer, with real names. One row for each turn, except that a turn is cut into separate "
        "rows wherever a coded passage begins or ends inside it, because NVivo codes a transcript in this format "
        "by whole rows. A passage that runs across rows is coded row by row, so NVivo counts %d coded rows for "
        "the %d passages. A row's time is its turn's time; the time of a row that begins inside a turn is worked "
        "out between that turn and the next, and is approximate.\n\n" % (tot["coded rows"], tot["passages"]) +
        "Recordings. Not inside this file: each interview points to its recording in the locked store. This file "
        "and any NVivo project made from it are identifiable data, to be kept under the conditions of the ethics "
        "approval for identifiable data.\n\n"
        "Artificial intelligence. No outside AI reads the real wording or the recordings. Where a first pass at "
        "coding was made by an AI, it read anonymised text only, and its codings are recorded under the name "
        "given to them in Qualcite. Coding done in NVivo on this file does not return to Qualcite: for that, use "
        "the anonymised .qdpx in the project folder.\n")
    memos.insert(0, ("About this file (method, ethics, AI use)", about))
    notes_el = root.add("Notes")
    refs = []
    for n, (title, body) in enumerate(memos):
        ng = guid(pid, "memo", n, title)
        e = notes_el.add("Note", [("guid", ng), ("name", qdpx.clean(title)[0]), ("creatingUser", me),
                                  ("creationDateTime", made), ("modifyingUser", me), ("modifiedDateTime", made)])
        e.add("PlainTextContent", text=qdpx.clean(body)[0])
        refs.append(ng)
        tot["longest memo (characters)"] = max(tot["longest memo (characters)"], len(body))
    sets = [g for g in pic["groups"] if members[g["code"]]]
    if sets:
        el = root.add("Sets")
        for g in sets:
            e = el.add("Set", [("guid", guid(pid, "set", g["code"])), ("name", qdpx.clean(g.get("set") or g["code"])[0])])
            e.add("Description", text=qdpx.clean(g.get("label") or "")[0] or None)
            for m in members[g["code"]]:
                e.add("MemberSource", [("targetGUID", m)])
    root.add("Description", text=about[:MEMO_CHARS])
    for ng in refs:
        root.add("NoteRef", [("targetGUID", ng)])

    out = ['<?xml version="1.0" encoding="utf-8"?>']
    root.lines(out)
    counts = {"interviews": len(sources), "codes": len(pic["codes"]), "sets": len(sets), "coders": len(users),
              "memos": len(memos)}
    for k in ("interviews with a recording", "interviews without a recording", "turns", "rows", "transcript parts",
              "passages", "codings", "coded rows", "passages across rows", "passages not placed", "notes on codings",
              "largest part (characters)", "longest memo (characters)"):
        counts[k] = int(tot[k])
    return ("\n".join(out) + "\n").encode("utf-8"), payload, counts


def record(project, locked):
    """What is known of the last build. Counts, a time and one mark; no text."""
    try:
        d = model.read_json(project.path("records", RECORD))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    d["exists"] = bool(locked) and os.path.isfile(os.path.join(place(locked), file_name(project)))
    return d


def status(study, locked):
    """For step 6 of the Workflow page. Take it with the study's lock held."""
    import sitebuild
    d = record(study.p, locked)
    mark = d.pop("fingerprint", None)
    d["stale"] = bool(d["exists"]) and mark != sitebuild.mark_of(study, sitebuild.picture(study), locked)
    d["folder"], d["file"], d["store"] = place(locked), file_name(study.p), bool(locked)
    d["built_in"] = len([s for s in study.sources if not s.get("missing") and study.text(s) is not None])
    return d


def write(study, locked, version=""):
    """Build the file from the project as it is now and put it in place of the last one,
    in the locked store. Returns {ok, counts}: numbers only."""
    import sitebuild
    if not locked or not os.path.isdir(locked):
        raise model.ModelError("Qualcite does not know where this project's locked store is on this computer, or "
                               "the folder is not there. The NVivo file with recordings holds real names and is "
                               "written in the locked store, so it cannot be built until the store is confirmed "
                               "(Settings).")
    folder = place(locked)
    if model.inside(folder, study.root) or model.canon(folder) == model.canon(study.root):
        raise model.ModelError("The NVivo file with recordings holds real names and cannot be written into the "
                               "project folder.")
    with study.lock:
        rpic, _maps, restoring, mark = sitebuild.restored(study, locked)
        project = study.p
        recordings = {}
        for s in rpic["sources"]:
            state, kind, path = media.find(project, locked, s["id"])
            if state == "ok" and path:
                recordings[s["id"]] = (kind or "video", os.path.abspath(path))
    if not rpic["sources"]:
        raise ValueError("No interview is built into the project yet, so there is nothing to write. Start the run "
                         "(step 4) first.")
    qde, payload, counts = build(rpic, recordings, version)
    qde = qde.replace(qdpx.MODIFIED.encode("ascii"), qdpx.stamp(model.now(), "2000-01-01T00:00:00Z").encode("ascii"))
    check = qdpx.validate(qde)
    counts["problems found by the schema check"] = len(check.get("problems") or []) if check["state"] == "invalid" else 0
    counts["markers not restored"] = int(restoring.get("not restored") or 0)
    counts["turns corrected by you"] = int(restoring.get("turns edited") or 0)
    with _LOCK:
        os.makedirs(folder, exist_ok=True)
        note = os.path.join(folder, "READ-ME.txt")
        if not os.path.isfile(note):
            with open(note, "w", encoding="utf-8") as f:
                f.write(ABOUT)
        out, tmp = os.path.join(folder, file_name(project)), os.path.join(folder, file_name(project) + ".tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("project.qde", qde)
            for name in sorted(payload):
                z.writestr(name, payload[name])
        for attempt in range(20):                    # OneDrive may hold the last file a moment
            try:
                os.replace(tmp, out)
                break
            except OSError:
                if attempt == 19:
                    raise ValueError("The NVivo file could not be replaced. NVivo or OneDrive may have it open: "
                                     "close it there, then build again. The earlier file is left as it was.")
                import time
                time.sleep(0.25)
    when = model.now()
    model.write_json(project.path("records", RECORD), {"built": when, "version": version, "counts": counts,
                                                       "validated": check["state"], "fingerprint": mark})
    import time as _time
    model.write_json(project.path("records", "%s_nvivo.json" % _time.strftime("%Y%m%d-%H%M%S")),
                     {"step": "nvivo", "ok": True, "counts": counts, "when": when})
    return {"ok": True, "counts": counts, "validated": check["state"]}
