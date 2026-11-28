#!/usr/bin/env python3
"""build_nvivo.py - STEP 6: build an NVivo project file (.qdpx) with synchronised recordings.

    build_nvivo.py --config build_nvivo.json [--edition identifiable|anonymised] [--check]

Run by the researcher, on the computer that holds the identifiable files. No AI takes part.
It reads a coded project and writes a REFI-QDA project (.qdpx) laid out the way NVivo 15.7
itself writes one, so that NVivo converts it:

  - one video source per interview, pointing to its recording (the recording is linked,
    not copied into the file);
  - the transcript beside it, one row per speaker turn, synchronised to the recording.
    A turn is split into separate rows wherever a coded passage begins or ends inside it,
    because NVivo codes a transcript through this format by whole rows;
  - all the coding, on those rows; the codebook with its definitions;
  - one Case per participant with the cohort as an attribute; one Set per cohort;
  - memos: about the project, the code-by-cohort matrix, counts per source, and the
    analytic notes on individual codings (one memo per interview).

Two editions:
  identifiable  from the identifiable coded project that 5_UpdateWeb.bat builds
                (<transcripts>\\website_local_build\\*_identifiable_coded.qdpx). The transcript
                is the identifiable text. Output goes to the IDENTIFIABLE side.
  anonymised    from the coded anonymised project. The transcript is the anonymised text
                (pseudonyms) beside the real recording. Output goes to the anonymised folder.

Two limits of NVivo 15.7 are built in (found by test on 22 November 2026): a coded transcript
row may not begin beyond character 32,767 of its transcript, and a memo may not be longer than
that. So each transcript is stored in parts (part_chars, default 30,000) and long memos are
split (memo_chars, default 12,000).

Console output and the record written for the AI hold counts and Zoom-style file names only.
No transcript text, speaker name or error text goes in either.
  <anonymised>\\_nvivo_build\\last_build.json     numbers only (AI side)

Standard library only. Needs Python 3.8+. Version 1.0.0.
"""
import argparse
import ast
import collections
import datetime
import glob
import io
import json
import ntpath
import os
import re
import sys
import uuid
import zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

sys.dont_write_bytecode = True
VERSION = "1.0.0"
NS = "urn:QDA-XML:project:1.0"
ET.register_namespace("", NS)
BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f" + chr(0xFFFE) + chr(0xFFFF) + "]")
TURN = re.compile(r"(?m)^\[?(\d\d):(\d\d):(\d\d)(?:\.\d+)?\]?[ \t]+")
STEM = re.compile(r"GMT\d{8}-\d{6}")
SAFE_NAME = re.compile(r"GMT\d{8}-\d{6}[-_]Recording[-_.A-Za-z0-9]*\Z")
MEDIA_EXT = (".mp4", ".m4v", ".mov", ".m4a", ".mp3", ".wav")


def q(tag):
    return "{%s}%s" % (NS, tag)


def guid():
    return str(uuid.uuid4())


def norm(text):
    return re.sub(r"\s+", " ", text).strip()


def hms(ms):
    return "%02d:%02d:%02d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60)


def safe(name):
    return name if SAFE_NAME.match(name or "") else "(name withheld)"


def same(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def inside(a, b):
    return os.path.normcase(os.path.realpath(a)).startswith(os.path.normcase(os.path.realpath(b)) + os.sep)


def docx_bytes(rows):
    """A minimal Word copy of the transcript, one paragraph per row (NVivo's own export carries one)."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as d:
        d.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        d.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        body = "".join('<w:p><w:r><w:t xml:space="preserve">%s</w:t></w:r></w:p>' % escape(r) for r in rows)
        d.writestr("word/document.xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                   "<w:body>%s<w:p/><w:sectPr/></w:body></w:document>" % body)
    return b.getvalue()


# --------------------------------------------------------------------------
def load_config(path, edition):
    with open(path, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    cfg["edition"] = (edition or cfg.get("edition") or "identifiable").lower()
    if cfg["edition"] not in ("identifiable", "anonymised"):
        sys.exit('build_nvivo.json: "edition" must be identifiable or anonymised.')
    if not cfg.get("anonymised") or not os.path.isdir(cfg["anonymised"]):
        sys.exit('build_nvivo.json: "anonymised" is missing or is not a folder.')
    ident = cfg["edition"] == "identifiable"
    if ident and (not cfg.get("transcripts") or not os.path.isdir(cfg["transcripts"])):
        sys.exit('build_nvivo.json: "transcripts" is missing or is not a folder.')
    cfg["media"] = cfg.get("media") or cfg.get("transcripts") or ""
    if not cfg["media"]:
        sys.exit('build_nvivo.json: give the folder of recordings in "media" (or "transcripts").')
    cfg["part_chars"] = int(cfg.get("part_chars") or 30000)
    cfg["memo_chars"] = int(cfg.get("memo_chars") or 12000)
    if not 2000 <= cfg["part_chars"] <= 32000:
        sys.exit('build_nvivo.json: "part_chars" must be between 2000 and 32000 (NVivo fails beyond 32,767).')
    if not 1000 <= cfg["memo_chars"] <= 32000:
        sys.exit('build_nvivo.json: "memo_chars" must be between 1000 and 32000 (NVivo fails beyond 32,767).')
    cfg.setdefault("project_name", "Interviews")
    cfg.setdefault("source_names", "pseudonym")
    # the coded anonymised project: the codings record beside it holds the analytic notes
    anon = cfg.get("anon_coded_project") or ""
    if not anon:
        found = sorted(glob.glob(os.path.join(cfg["anonymised"], "*_coded.qdpx")))
        if len(found) != 1:
            sys.exit('build_nvivo.json: name the coded anonymised project in "anon_coded_project".')
        anon = os.path.basename(found[0])
    cfg["anon_coded"] = os.path.join(cfg["anonymised"], anon)
    cfg["codings_json"] = os.path.join(cfg["anonymised"], re.sub(r"_coded\.qdpx$", "", anon) + "_codings.json")
    if ident:
        build = os.path.join(cfg["transcripts"], "website_local_build")
        name = cfg.get("identifiable_coded_project") or ""
        if name:
            cfg["project"] = name if os.path.isabs(name) else os.path.join(build, name)
        else:
            found = sorted(glob.glob(os.path.join(build, "*_identifiable_coded.qdpx")))
            if len(found) != 1:
                sys.exit('build_nvivo.json: name the identifiable coded project in "identifiable_coded_project" '
                         "(%d files ending _identifiable_coded.qdpx found). Run 5_UpdateWeb.bat first." % len(found))
            cfg["project"] = found[0]
        cfg["out_dir"] = cfg.get("output_folder") or os.path.join(cfg["transcripts"], "nvivo_build")
        cfg["out_name"] = cfg.get("output_name") or "GenIFER_Interviews_NVivo_identifiable.qdpx"
        if same(cfg["out_dir"], cfg["anonymised"]) or inside(cfg["out_dir"], cfg["anonymised"]):
            sys.exit("The identifiable edition cannot be written into the anonymised folder.")
    else:
        cfg["project"] = cfg["anon_coded"]
        cfg["out_dir"] = cfg.get("output_folder_anonymised") or cfg["anonymised"]
        cfg["out_name"] = cfg.get("output_name_anonymised") or "GenIFER_Interviews_NVivo_media.qdpx"
    if not os.path.exists(cfg["project"]):
        sys.exit("The coded project to build from is not there. Run 5_UpdateWeb.bat first."
                 if ident else "The coded anonymised project is not there.")
    return cfg


def find_recordings(media_dir, anonymised):
    """Recording file name for each GMT stem: from the media folder, else from the last web update's record."""
    recs = {}
    if os.path.isdir(media_dir):
        for name in sorted(os.listdir(media_dir)):
            m = STEM.match(name)
            if m and name.lower().endswith(MEDIA_EXT):
                have = recs.get(m.group(0))
                # prefer video over audio
                if have is None or (MEDIA_EXT.index(os.path.splitext(name)[1].lower()) < MEDIA_EXT.index(os.path.splitext(have)[1].lower())):
                    recs[m.group(0)] = name
        return recs, "media folder"
    try:
        with open(os.path.join(anonymised, "_web_update", "last_update.json"), encoding="utf-8") as f:
            lu = json.load(f)
        for p in lu["steps"]["media"]["pages"]:
            m = STEM.search(p.get("page") or "")
            if m and p.get("recording"):
                recs[m.group(0)] = p["recording"]
    except (OSError, KeyError, ValueError, TypeError):
        pass
    return recs, "last web update record"


# --------------------------------------------------------------------------
def build(cfg, check):
    ident = cfg["edition"] == "identifiable"
    A = cfg["anonymised"]
    with zipfile.ZipFile(cfg["project"]) as z:
        old = ET.fromstring(z.read("project.qde"))
        texts = {}
        for s in old.iter(q("TextSource")):
            try:
                texts[s.get("guid")] = z.read("Sources/" + s.get("plainTextPath").split("//")[1]).decode("utf-8-sig")
            except (KeyError, AttributeError, IndexError):
                texts[s.get("guid")] = None
    users = old.find(q("Users"))
    user = users[0].get("guid")
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path = collections.OrderedDict()

    def walk(c, p):
        pp = p + [c.get("name")]
        path[c.get("guid")] = " > ".join(pp)
        for k in c.findall(q("Code")):
            walk(k, pp)
    codebook = old.find(q("CodeBook"))
    if codebook is None or codebook.find(q("Codes")) is None:
        sys.exit("The project has no codebook: nothing is coded yet.")
    for c in codebook.find(q("Codes")):
        walk(c, [])

    with open(os.path.join(A, "cohorts.json"), encoding="utf-8-sig") as f:
        cohorts = json.load(f)["cohorts"]
    label = {c["key"]: c["label"] for c in cohorts}
    info = {}
    try:
        with open(os.path.join(A, "_cohorts.json"), encoding="utf-8-sig") as f:
            for k, v in json.load(f)["transcripts"].items():
                m = STEM.search(k)
                if not m or not v.get("cohort"):
                    continue
                rec = {"stem": m.group(0), "cohort": v["cohort"], "pseudonym": v.get("pseudonym") or "",
                       "anon": "%s_%s" % (v["cohort"], v.get("pseudonym") or "")}
                info[rec["anon"]] = rec
                info[rec["stem"]] = rec
    except (OSError, ValueError, KeyError):
        pass

    def lookup(name):
        if name in info:
            return info[name]
        m = STEM.search(name or "")
        return info.get(m.group(0)) if m else None

    notes_in = []
    try:
        with open(cfg["codings_json"], encoding="utf-8-sig") as f:
            notes_in = [e for e in json.load(f)["codings"] if e.get("note")]
    except (OSError, ValueError, KeyError):
        pass
    recs, recs_from = find_recordings(cfg["media"], A)

    root = ET.Element(q("Project"), {"name": cfg["project_name"], "origin": "build_nvivo.py v%s (NVivo 15.7 layout)" % VERSION,
                                     "creatingUserGUID": user, "creationDateTime": now,
                                     "modifyingUserGUID": user, "modifiedDateTime": now, "basePath": ""})
    root.append(users)
    root.append(codebook)
    V = ET.SubElement(root, q("Variables"))
    vg = {}
    for n in ("Participant:Cohort", "Participant:Cohort code", "Participant:Recording ID"):
        vg[n] = guid()
        ET.SubElement(V, q("Variable"), guid=vg[n], name=n, typeOfVariable="Text")
    C = ET.SubElement(root, q("Cases"))
    S = ET.SubElement(root, q("Sources"))
    payload = {}
    stats = []                      # one dict of numbers per source
    mat = collections.defaultdict(lambda: collections.defaultdict(set))
    matc = collections.Counter()
    notes_out = []
    members = collections.defaultdict(list)
    tot = collections.Counter()
    stamp = dict(creatingUser=user, creationDateTime=now, modifyingUser=user, modifiedDateTime=now)

    for s in old.find(q("Sources")) if old.find(q("Sources")) is not None else []:
        if s.tag != q("TextSource"):
            tot["sources_not_text"] += 1
            continue
        txt = texts.get(s.get("guid"))
        turns_m = list(TURN.finditer(txt)) if txt else []
        if not turns_m:
            tot["sources_without_turn_times"] += 1
            continue
        inf = lookup(s.get("name"))
        stem = inf["stem"] if inf else (STEM.search(s.get("name") or "").group(0) if STEM.search(s.get("name") or "") else "")
        if inf and cfg["source_names"] == "pseudonym" and inf["pseudonym"]:
            name = inf["anon"]
        elif stem:
            name = stem
        else:
            name = "Interview %d" % (len(stats) + 1)
        if not inf:
            tot["sources_without_cohort"] += 1
        turns = []
        for i, m in enumerate(turns_m):
            nxt = turns_m[i + 1].start() if i + 1 < len(turns_m) else len(txt)
            bs = m.end()
            be = bs + len(txt[bs:nxt].rstrip())
            turns.append((bs, be, (int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))) * 1000))
        sels = [(int(x.get("startPosition")), int(x.get("endPosition")), x) for x in s.findall(q("PlainTextSelection"))]
        # rows: each turn, cut wherever a coded passage starts or ends inside it
        rows = []
        tstart = set()
        for i, (bs, be, t0) in enumerate(turns):
            if be <= bs:
                continue
            t1 = turns[i + 1][2] if i + 1 < len(turns) else t0 + max(5000, int((be - bs) / 15 * 1000))
            if t1 <= t0:
                t1 = t0 + 1000
            cuts = {bs, be}
            for a, b, _ in sels:
                x, y = max(a, bs), min(b, be)
                if x < y:
                    while x < y and txt[x].isspace():
                        x += 1
                    while y > x and txt[y - 1].isspace():
                        y -= 1
                    if x < y:
                        cuts.add(x)
                        cuts.add(y)
            cs = sorted(cuts)
            first = True
            for c0, c1 in zip(cs, cs[1:]):
                seg = txt[c0:c1]
                st = seg.strip()
                if not st:
                    continue
                lead = len(seg) - len(seg.lstrip())
                ms = int(round((t0 + (c0 - bs) / (be - bs) * (t1 - t0)) / 10) * 10)
                rows.append([c0 + lead, c0 + lead + len(st), ms, BAD.sub("", re.sub(r"\s+", " ", st)), first])
                first = False
        if not rows:
            tot["sources_without_turn_times"] += 1
            continue
        last = -10
        for r in rows:
            if r[2] <= last:
                r[2] = last + 10
            last = r[2]
        # parts: cut at turn starts so that no part is longer than part_chars
        parts = [[]]
        size = 0
        i = 0
        while i < len(rows):
            j = i + 1
            while j < len(rows) and not rows[j][4]:
                j += 1
            block = sum(len(rows[k][3]) + 1 for k in range(i, j))
            if parts[-1] and size + block > cfg["part_chars"]:
                parts.append([])
                size = 0
            if block > cfg["part_chars"]:          # one very long turn: let its rows break across parts
                for k in range(i, j):
                    n = len(rows[k][3]) + 1
                    if parts[-1] and size + n > cfg["part_chars"]:
                        parts.append([])
                        size = 0
                    parts[-1].append(k)
                    size += n
            else:
                parts[-1].extend(range(i, j))
                size += block
            i = j
        fn = recs.get(stem) or ((stem + "_Recording_640x360.mp4") if stem else "")
        if stem and stem not in recs:
            tot["recordings_not_found"] += 1
        mp = "absolute://" + cfg["media"].rstrip("\\/") + "\\" + fn
        vguid = s.get("guid")
        v = ET.SubElement(S, q("VideoSource"), guid=vguid, name=name, path=mp, currentPath=mp, **stamp)
        ET.SubElement(v, q("Description")).text = "%s interview. Recording ID %s." % (label[inf["cohort"]][:-1] if inf else "Interview", stem)
        sp, to, holder = {}, {}, {}
        for ch in parts:
            tg = guid()
            T = ET.SubElement(v, q("Transcript"), guid=guid(), richTextPath="internal://%s.docx" % tg,
                              plainTextPath="internal://%s.txt" % tg, **stamp)
            ctext = "\n".join(rows[k][3] for k in ch) + "\n"
            payload["Sources/%s.txt" % tg] = b"\xef\xbb\xbf" + ctext.encode("utf-8")
            payload["Sources/%s.docx" % tg] = docx_bytes([rows[k][3] for k in ch])
            p = 0
            for k in ch:
                sp[k] = guid()
                holder[k] = T
                ET.SubElement(T, q("SyncPoint"), guid=sp[k], timeStamp=str(rows[k][2]), position=str(p))
                p += len(rows[k][3]) + 1
            endg = guid()
            nk = ch[-1] + 1
            endms = rows[nk][2] if nk < len(rows) else rows[-1][2] + max(5000, int(len(rows[-1][3]) / 15 * 1000))
            ET.SubElement(T, q("SyncPoint"), guid=endg, timeStamp=str(max(endms, rows[ch[-1]][2] + 10)), position=str(len(ctext)))
            for n, k in enumerate(ch):
                to[k] = sp[ch[n + 1]] if n + 1 < len(ch) else endg
            tot["largest_part_chars"] = max(tot["largest_part_chars"], len(ctext))
        nsel = ncod = nrowsel = 0
        placed = []
        for a, b, x in sels:
            idx = [k for k, r in enumerate(rows) if r[0] < b and r[1] > a]
            if not idx:
                tot["passages_not_placed"] += 1
                continue
            codings = x.findall(q("Coding"))
            cs = [path.get(c.find(q("CodeRef")).get("targetGUID"), "") for c in codings]
            for n, k in enumerate(idx):
                e = ET.SubElement(holder[k], q("TranscriptSelection"), guid=(x.get("guid") if n == 0 else guid()),
                                  fromSyncPoint=sp[k], toSyncPoint=to[k], creatingUser=user,
                                  creationDateTime=x.get("creationDateTime") or now, modifyingUser=user,
                                  modifiedDateTime=x.get("creationDateTime") or now)
                ET.SubElement(e, q("Description"))
                for c in codings:
                    kk = ET.SubElement(e, q("Coding"), guid=(c.get("guid") if n == 0 else guid()), creatingUser=user,
                                       creationDateTime=c.get("creationDateTime") or now)
                    ET.SubElement(kk, q("CodeRef"), targetGUID=c.find(q("CodeRef")).get("targetGUID"))
                nrowsel += 1
            if len(idx) > 1:
                tot["passages_across_rows"] += 1
            for c in cs:
                if inf:
                    mat[c][inf["cohort"]].add(name)
                    matc[(c, inf["cohort"])] += 1
            nsel += 1
            ncod += len(cs)
            placed.append((rows[idx[0]][2], set(cs), norm(txt[a:b])))
        # the analytic notes belong to the anonymised codings: find each one's passage by code(s) and time
        if inf:
            used = set()
            for e in notes_in:
                if e.get("source") != inf["anon"]:
                    continue
                tot["notes"] += 1
                try:
                    want = set(e["codes"] if isinstance(e["codes"], list) else ast.literal_eval(e["codes"]))
                    e_ms = sum(int(u) * f for u, f in zip(str(e.get("t", "0:0:0")).split(":"), (3600000, 60000, 1000)))
                except (ValueError, SyntaxError, KeyError, TypeError):
                    tot["notes_unplaced"] += 1
                    continue
                cand = [k for k, (ms, cs, t) in enumerate(placed) if cs == want and k not in used]
                key = norm(e.get("quote") or e.get("from") or "")
                cand = [k for k in cand if key and key in placed[k][2]] or cand
                cand.sort(key=lambda k: abs(placed[k][0] - e_ms))
                if not cand or (abs(placed[cand[0]][0] - e_ms) > 120000 and not (key and key in placed[cand[0]][2])):
                    tot["notes_unplaced"] += 1
                    continue
                used.add(cand[0])
                notes_out.append((name, hms(placed[cand[0]][0]), "; ".join(sorted(want)), BAD.sub("", str(e["note"]))))
        case = ET.SubElement(C, q("Case"), guid=guid(), name=name)
        ET.SubElement(case, q("Description")).text = "%s participant." % (label[inf["cohort"]][:-1] if inf else "Interview")
        for n, val in (("Participant:Cohort", label[inf["cohort"]] if inf else "Not recorded"),
                       ("Participant:Cohort code", inf["cohort"] if inf else "Not recorded"),
                       ("Participant:Recording ID", stem or "Not recorded")):
            vv = ET.SubElement(case, q("VariableValue"))
            ET.SubElement(vv, q("VariableRef"), targetGUID=vg[n])
            ET.SubElement(vv, q("TextValue")).text = val
        ET.SubElement(case, q("SourceRef"), targetGUID=vguid)
        if inf:
            members[inf["cohort"]].append(vguid)
        stats.append({"recording": safe(fn), "turns": len(turns), "rows": len(rows), "transcript_parts": len(parts),
                      "passages": nsel, "codings": ncod, "coded_rows": nrowsel, "name": name})
        tot["passages"] += nsel
        tot["codings"] += ncod
        tot["coded_rows"] += nrowsel
        print("  source %2d  %s  turns %d  rows %d  parts %d  passages %d  codings %d"
              % (len(stats), safe(fn), len(turns), len(rows), len(parts), nsel, ncod))
    if not stats:
        sys.exit("No interview could be read from the project (no source with turn times).")

    counts = {c["key"]: len(members[c["key"]]) for c in cohorts}
    text_kind = ("the identifiable text" if ident else "the anonymised text (pseudonyms), shown beside the real recording")
    about = (
        "%s: NVivo edition with synchronised recordings (%s)\n\n" % (cfg["project_name"], cfg["edition"]) +
        "What this file is. A REFI-QDA (.qdpx) rendering for NVivo, built %s by build_nvivo.py v%s: %d interviews, each a single "
        "video source with a synchronised transcript; a codebook of %d codes with definitions; %d coded passages carrying %d codings; "
        "cohort Sets (%s); one Case per participant classified by cohort; and memos (this one, a code-by-cohort matrix, source counts, "
        "and one memo per interview holding the analytic notes on its codings).\n\n"
        % (now[:10], VERSION, len(stats), len(path), tot["passages"], tot["codings"],
           ", ".join("%s %d" % (c.get("set", c["key"]), counts[c["key"]]) for c in cohorts if counts[c["key"]]) or "none") +
        "Transcript. The transcript is %s. One row per speaker turn, except that a turn is split into separate rows wherever a coded "
        "passage begins or ends inside it, because NVivo codes transcripts through this format by whole rows. Coding therefore covers "
        "exactly the coded passages. A passage that runs across rows is coded row by row, so NVivo counts %d coded rows for the %d "
        "passages. The speaker's name opens the first row of each turn. Row times are the turn's Zoom timestamp; times of rows that "
        "begin inside a turn are interpolated to the next turn's start and are approximate.\n\n" % (text_kind, tot["coded_rows"], tot["passages"]) +
        "Recordings. Not inside this file: each video source points to its recording in the researcher's locked folder. With recordings "
        "linked, the NVivo project is identifiable data and is to be held under the HREC conditions for identifiable data.\n\n"
        "Generative AI. Generative AI is locked out of and never sees non-anonymised transcripts and recordings. Coding was AI-assisted "
        "(first pass) on strictly anonymised text and carried to the identifiable text by script; it is recorded under the researcher's "
        "name because the researcher carries responsibility for it. It is a first-pass thematic coding to be reviewed, not settled analysis.\n")
    hdr = "Code".ljust(62) + "".join(c["key"].rjust(6) for c in cohorts) + "   All"
    r1, r2 = [hdr], [hdr]
    for c in path.values():
        p = [len(mat[c][k["key"]]) for k in cohorts]
        n = [matc[(c, k["key"])] for k in cohorts]
        r1.append(c[:60].ljust(62) + "".join(str(x).rjust(6) for x in p) + str(sum(p)).rjust(6))
        r2.append(c[:60].ljust(62) + "".join(str(x).rjust(6) for x in n) + str(sum(n)).rjust(6))
    head = ("Code by cohort matrix\n\nInterviews per cohort: " + ", ".join("%s %d" % (c["label"], counts[c["key"]]) for c in cohorts) + ".\n\n")
    memos = [("About this project (method, ethics, AI use)", about)]

    def add_long(title, intro, lines):
        """A table too long for one NVivo memo is split, with the header repeated."""
        chunk, size, out = [], 0, []
        for ln in lines[1:]:
            if chunk and size + len(ln) + 1 > cfg["memo_chars"] - len(intro) - len(lines[0]) - 50:
                out.append(chunk)
                chunk, size = [], 0
            chunk.append(ln)
            size += len(ln) + 1
        out.append(chunk)
        for n, ch in enumerate(out):
            memos.append((title + (" (%d of %d)" % (n + 1, len(out)) if len(out) > 1 else ""), intro + lines[0] + "\n" + "\n".join(ch) + "\n"))
    add_long("Code by cohort matrix A: participants", head + "Participants with at least one coding at the code\n\n", r1)
    add_long("Code by cohort matrix B: codings", head + "Codings at the code\n\n", r2)
    per = ["Source".ljust(44) + "Turns".rjust(7) + "Rows".rjust(7) + "Passages".rjust(10) + "Codings".rjust(9)]
    per += [st["name"][:42].ljust(44) + str(st["turns"]).rjust(7) + str(st["rows"]).rjust(7) + str(st["passages"]).rjust(10) + str(st["codings"]).rjust(9) for st in stats]
    add_long("Sources and coding counts", "Sources in this project\n\n", per)
    by = collections.OrderedDict()
    for x in notes_out:
        by.setdefault(x[0], []).append("%s\n%s\n%s" % x[1:])
    for src, items in by.items():
        chunk, size, out = [], 0, []
        for it in items:
            it = it[:cfg["memo_chars"] - 400]
            if chunk and size + len(it) + 2 > cfg["memo_chars"] - 400:
                out.append(chunk)
                chunk, size = [], 0
            chunk.append(it)
            size += len(it) + 2
        out.append(chunk)
        for n, ch in enumerate(out):
            memos.append(("Coding notes: %s" % src + (" (%d of %d)" % (n + 1, len(out)) if len(out) > 1 else ""),
                          "Analytic notes on individual codings, %s\n\nEach entry: time of the coded passage, code(s), note.\n\n" % src
                          + "\n\n".join(ch) + "\n"))
    N = ET.SubElement(root, q("Notes"))
    refs = []
    for nm, t in memos:
        ng = guid()
        n = ET.SubElement(N, q("Note"), guid=ng, name=nm, **stamp)
        ET.SubElement(n, q("PlainTextContent")).text = BAD.sub("", t)
        refs.append(ng)
        tot["longest_memo_chars"] = max(tot["longest_memo_chars"], len(t))
    SS = ET.SubElement(root, q("Sets"))
    for c in cohorts:
        if members[c["key"]]:
            st = ET.SubElement(SS, q("Set"), guid=guid(), name=c.get("set") or c["key"])
            ET.SubElement(st, q("Description")).text = c["label"]
            for m in members[c["key"]]:
                ET.SubElement(st, q("MemberSource"), targetGUID=m)
    if not len(SS):
        root.remove(SS)
    ET.SubElement(root, q("Description")).text = about[:cfg["memo_chars"]]
    for ng in refs:
        ET.SubElement(root, q("NoteRef"), targetGUID=ng)

    out_path = os.path.join(cfg["out_dir"], cfg["out_name"])
    if not check:
        os.makedirs(cfg["out_dir"], exist_ok=True)
        tmp = out_path + ".tmp"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as o:
            o.writestr("project.qde", b"<?xml version='1.0' encoding='utf-8'?>\n" + ET.tostring(root, encoding="utf-8"))
            for n, b in payload.items():
                o.writestr(n, b)
        os.replace(tmp, out_path)
    summary = {
        "routine": "build_nvivo.py", "version": VERSION, "when_utc": now, "edition": cfg["edition"], "check_only": bool(check),
        "written": not check, "output_file": cfg["out_name"], "output_side": "identifiable" if ident else "anonymised",
        "sources": len(stats), "codes": len(path), "passages": tot["passages"], "codings": tot["codings"],
        "coded_rows": tot["coded_rows"], "passages_across_rows": tot["passages_across_rows"],
        "passages_not_placed": tot["passages_not_placed"], "notes": tot["notes"], "notes_unplaced": tot["notes_unplaced"],
        "memos": len(memos), "longest_memo_chars": tot["longest_memo_chars"], "largest_transcript_part_chars": tot["largest_part_chars"],
        "sources_without_cohort": tot["sources_without_cohort"], "sources_without_turn_times": tot["sources_without_turn_times"],
        "recordings_not_found": tot["recordings_not_found"], "recording_names_from": recs_from,
        "cohorts": {c["key"]: counts[c["key"]] for c in cohorts},
        "per_source": [{k: st[k] for k in ("recording", "turns", "rows", "transcript_parts", "passages", "codings", "coded_rows")} for st in stats],
    }
    return summary, out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build an NVivo project file (.qdpx) with synchronised recordings.")
    ap.add_argument("--config", required=True)
    ap.add_argument("--edition", choices=["identifiable", "anonymised"], default=None)
    ap.add_argument("--check", action="store_true", help="work everything out but write no project file")
    a = ap.parse_args(argv)
    cfg = load_config(a.config, a.edition)
    print("build_nvivo.py v%s   edition: %s%s" % (VERSION, cfg["edition"], "   (check only)" if a.check else ""))
    summary, out_path = build(cfg, a.check)
    print("")
    print("  %d interviews, %d codes, %d coded passages, %d codings (NVivo will count %d coded rows)"
          % (summary["sources"], summary["codes"], summary["passages"], summary["codings"], summary["coded_rows"]))
    print("  analytic notes placed: %d of %d   memos: %d (longest %d characters)"
          % (summary["notes"] - summary["notes_unplaced"], summary["notes"], summary["memos"], summary["longest_memo_chars"]))
    print("  largest transcript part: %d characters (NVivo's limit is 32,767)" % summary["largest_transcript_part_chars"])
    for key, text in (("passages_not_placed", "coded passages that could not be placed on a row"),
                      ("sources_without_cohort", "interviews with no cohort record (_cohorts.json)"),
                      ("sources_without_turn_times", "sources left out: no turn times in their text"),
                      ("recordings_not_found", "recordings not found in the media folder (name guessed)")):
        if summary[key]:
            print("  CHECK: %d %s" % (summary[key], text))
    try:
        rec_dir = os.path.join(cfg["anonymised"], "_nvivo_build")
        os.makedirs(rec_dir, exist_ok=True)
        with open(os.path.join(rec_dir, "last_build.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(summary, f, indent=1)
        with open(os.path.join(rec_dir, "history.jsonl"), "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(summary) + "\n")
    except OSError:
        print("  (the numbers-only record could not be written to the anonymised folder)")
    print("")
    if a.check:
        print("Check only: no project file was written.")
    else:
        print("Written: %s" % out_path)
        if cfg["edition"] == "identifiable":
            print("This file holds identifiable transcript text. Keep it on the identifiable side; never connect its folder to an AI.")
        print("In NVivo: open the file, save the converted project to a local folder (not OneDrive).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
