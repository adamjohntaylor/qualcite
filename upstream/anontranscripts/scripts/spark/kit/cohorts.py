#!/usr/bin/env python3
"""cohorts.py - cohort housekeeping for the anonymised project (AI side).

    cohorts.py counts <project.qdpx>
    cohorts.py sets   <project.qdpx> [--out NEW.qdpx] [--project-name "..."] [--cohorts cohorts.json]
    cohorts.py place  <tidied.txt> (--transcript <name>_anon.vtt | --cohort KEY --pseudonym NAME) [--root qdpx_source]
    cohorts.py status [--root qdpx_source] [--project <project.qdpx>]
    cohorts.py add    <qdpx_source/<folder>/<PREFIX>_<pseudonym>.txt> --project <project.qdpx> [--project <another.qdpx>]
    cohorts.py retext <qdpx_source/<folder>/<PREFIX>_<pseudonym>.txt> --project <project.qdpx> [--project ...]
    cohorts.py sync   --project <project.qdpx> [--project <another.qdpx>] [--codings <codings.json>] [--dry-run]

counts  prints sources, codes, coded passages, codings and the Sets with their sizes.
sets    makes sure the project has one REFI-QDA Set per cohort in cohorts.json and that
        every source whose name starts with a cohort's prefix (PST_, BT_, MT_, ITE_) is a
        member of that cohort's Set. Existing Sets, their GUIDs and their members are kept;
        Sets and members are only ever added. Everything else in the package (codebook,
        codings, source texts) is left byte for byte as it was. With --project-name the
        project's display name is changed too. Without --out the file is rewritten in place.
place   copies one tidied source text to qdpx_source/<cohort folder>/<PREFIX>_<pseudonym>.txt.
        The cohort and pseudonym come from _cohorts.json (written by 3_Apply.bat) when
        --transcript is given. It refuses to overwrite a different existing text.
status  lists, for each cohort, the source texts in its folder and (with --project) the
        members of its Set, and flags anything in the wrong place.

add     adds one new source text to each project given, as a TextSource with the same GUID in
        all of them, and puts it in its cohort's Set. Nothing already in the project is touched:
        existing sources, GUIDs, codebook and codings stay byte for byte. Use it for a new
        interview instead of rebuilding the project, then code the new source.
retext  replaces the text of ONE existing source (a re-tidied interview, after the table was
        applied to it again) in each project given, keeping its GUID and its place in its Set.
        Because every coded passage of that source is a character range in the old text, its
        codings are REMOVED from the project: re-apply that interview's codings file afterwards
        (auto_code.py apply). No other source is touched.
sync    brings everything into line with _cohorts.json after the researcher has changed a
        cohort in the table and run 3_Apply.bat. A source whose prefix no longer matches its
        cohort is renamed (PST_<pseudonym> -> BT_<pseudonym>), its text is moved to the new
        cohort's folder, it leaves its old Set and joins the new one in every project given,
        and its name is changed in the codings file. Nothing is re-coded: GUIDs, passages and
        codings are untouched. Run it, then `status`, then ask for 5_UpdateWeb.bat.

Works on anonymised files only. Standard library only. Version 1.3.0.
"""
import argparse
import json
import os
import re
import shutil
import sys
import uuid
import zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr

sys.dont_write_bytecode = True
VERSION = "1.3.0"
NS = "urn:QDA-XML:project:1.0"
Q = "{%s}" % NS
HERE = os.path.dirname(os.path.abspath(__file__))
SETS_RX = re.compile(r"<Sets\b[^>]*?(?:/>|>.*?</Sets>)", re.S)


def load_cohorts(path=None):
    path = path or os.path.join(os.path.dirname(HERE), "cohorts.json")
    if not os.path.exists(path):
        sys.exit("cohorts.json not found at %s (pass --cohorts)" % path)
    with open(path, encoding="utf-8-sig") as f:
        spec = json.load(f)
    out = []
    for c in spec.get("cohorts", []):
        key = c["key"]
        out.append({"key": key, "prefix": c.get("prefix") or key + "_", "set": c.get("set") or key,
                    "folder": c.get("folder") or c.get("set") or key, "label": c.get("label") or key})
    if not out:
        sys.exit("%s lists no cohorts" % path)
    return out


def read_qde(path):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".qde")]
        if len(names) != 1:
            sys.exit("%s: expected one .qde file, found %d" % (path, len(names)))
        return names[0], z.read(names[0]).decode("utf-8")


def counts_of(xml):
    root = ET.fromstring(xml.encode("utf-8"))
    sets = []
    sets_el = root.find(Q + "Sets")
    for st in (sets_el if sets_el is not None else []):
        if st.tag == Q + "Set":
            sets.append((st.get("name"), len(st.findall(Q + "MemberSource"))))
    return {"project": root.get("name"),
            "sources": len(list(root.iter(Q + "TextSource"))),
            "codes": len(list(root.iter(Q + "Code"))),
            "passages": len(list(root.iter(Q + "PlainTextSelection"))),
            "codings": len(list(root.iter(Q + "Coding"))),
            "users": [u.get("name") for u in root.iter(Q + "User")],
            "sets": sets}


def show_counts(c):
    print("  project name   %s" % c["project"])
    print("  sources        %d" % c["sources"])
    print("  codes          %d" % c["codes"])
    print("  coded passages %d" % c["passages"])
    print("  codings        %d" % c["codings"])
    print("  users          %s" % ", ".join(c["users"]))
    print("  Sets           %s" % (", ".join("%s (%d)" % s for s in c["sets"]) or "none"))


def cmd_counts(a):
    _, xml = read_qde(a.project)
    print(os.path.basename(a.project))
    show_counts(counts_of(xml))


def cmd_sets(a):
    cohorts = load_cohorts(a.cohorts)
    qde_name, xml = read_qde(a.project)
    before = counts_of(xml)
    root = ET.fromstring(xml.encode("utf-8"))
    sources = [(s.get("guid"), s.get("name") or "") for s in root.iter(Q + "TextSource")]
    closed = "<Description />" if "<Description />" in xml else "<Description/>"
    slash = " />" if closed.endswith(" />") else "/>"
    found = SETS_RX.findall(xml)
    if len(found) > 1:
        sys.exit("The project has more than one <Sets> block; not touching it.")
    block = found[0] if found else "<Sets>\n  </Sets>"
    if block.rstrip().endswith("/>"):
        block = "<Sets>\n  </Sets>"
    report = []
    longest = sorted(cohorts, key=lambda c: -len(c["prefix"]))
    owner = {}
    for guid, name in sources:
        hit = next((c for c in longest if name.startswith(c["prefix"])), None)
        if hit:
            owner[guid] = hit["key"]
    for c in cohorts:
        want = [g for g, _ in sources if owner.get(g) == c["key"]]
        rx = re.compile(r"<Set\b(?=[^>]*\bname=%s)[^>]*?(/>|>(.*?)</Set>)" % re.escape(quoteattr(c["set"])), re.S)
        m = rx.search(block)
        if m is None:
            # the same GUID in the uncoded and the coded project, which share their creation stamp
            seed = "%s|%s|%s" % (root.get("creatingUserGUID"), root.get("creationDateTime"), c["set"])
            lines = ['    <Set guid="%s" name=%s>' % (uuid.uuid5(uuid.NAMESPACE_URL, "urn:cohort-set:" + seed), quoteattr(c["set"])),
                     "      " + closed]
            lines += ['      <MemberSource targetGUID="%s"%s' % (g, slash) for g in want]
            lines.append("    </Set>")
            block = block[:block.rindex("</Sets>")].rstrip() + "\n" + "\n".join(lines) + "\n  </Sets>"
            report.append("%-6s Set %r added with %d member(s)" % (c["key"], c["set"], len(want)))
            continue
        if m.group(1) == "/>":
            sys.exit("Set %r is written as an empty element; edit it by hand first." % c["set"])
        have = set(re.findall(r'<MemberSource\b[^>]*\btargetGUID="([^"]+)"', m.group(2)))
        missing = [g for g in want if g not in have]
        extra = [g for g in have if owner.get(g) != c["key"]]
        if missing:
            add = "".join('      <MemberSource targetGUID="%s"%s\n' % (g, slash) for g in missing)
            end = m.end() - len("</Set>")
            block = block[:end].rstrip() + "\n" + add + "    " + block[end:]
        report.append("%-6s Set %r kept: %d member(s), %d added%s"
                      % (c["key"], c["set"], len(have) + len(missing), len(missing),
                         "; %d member(s) whose name has another prefix (left as they are)" % len(extra) if extra else ""))
    new = xml.replace(found[0], block, 1) if found else xml.replace("</Sources>", "</Sources>\n  " + block, 1)
    if a.project_name:
        m = re.search(r"<Project\b[^>]*?\bname=(\"[^\"]*\"|'[^']*')", new)
        if not m:
            sys.exit("Project element has no name attribute.")
        new = new[:m.start(1)] + quoteattr(a.project_name) + new[m.end(1):]
    after = counts_of(new)               # also proves the new XML parses
    for k in ("sources", "codes", "passages", "codings", "users"):
        if before[k] != after[k]:
            sys.exit("Refusing to write: %s changed from %s to %s." % (k, before[k], after[k]))
    stray = [n for g, n in sources if g not in owner]
    out = a.out or a.project
    tmp = out + ".tmp"
    with zipfile.ZipFile(a.project) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            zout.writestr(info, new.encode("utf-8") if info.filename == qde_name else data)
    with zipfile.ZipFile(a.project) as z1, zipfile.ZipFile(tmp) as z2:      # every other file identical
        for n in z1.namelist():
            if n != qde_name and z1.read(n) != z2.read(n):
                os.remove(tmp)
                sys.exit("Refusing to write: %s would have changed." % n)
    os.replace(tmp, out)
    print("%s -> %s" % (os.path.basename(a.project), os.path.basename(out)))
    for line in report:
        print("  " + line)
    if stray:
        print("  %d source(s) with no cohort prefix, in no cohort Set: %s" % (len(stray), ", ".join(stray)))
    show_counts(after)


def cmd_place(a):
    cohorts = load_cohorts(a.cohorts)
    key, pseudonym = a.cohort, a.pseudonym
    if a.transcript:
        path = os.path.join(os.path.dirname(HERE), "_cohorts.json")
        if not os.path.exists(path):
            sys.exit("_cohorts.json is not there yet (3_Apply.bat writes it). Pass --cohort and --pseudonym.")
        with open(path, encoding="utf-8") as f:
            rec = json.load(f).get("transcripts", {}).get(os.path.basename(a.transcript))
        if not rec:
            sys.exit("%s is not listed in _cohorts.json. Pass --cohort and --pseudonym, or ask the researcher "
                     "to run 3_Apply.bat for it." % os.path.basename(a.transcript))
        key = key or rec.get("cohort")
        pseudonym = pseudonym or rec.get("pseudonym")
    c = next((c for c in cohorts if c["key"] == key), None)
    if c is None:
        sys.exit("Cohort %r is not one of %s. Ask the researcher; do not guess." % (key, ", ".join(x["key"] for x in cohorts)))
    if not pseudonym or not re.match(r"^[A-Za-z][A-Za-z0-9 .'-]{0,40}$", pseudonym):
        sys.exit("A pseudonym is needed (--pseudonym).")
    root = a.root or os.path.join(os.path.dirname(HERE), "qdpx_source")
    folder = os.path.join(root, c["folder"])
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, c["prefix"] + pseudonym.replace(" ", "_") + ".txt")
    with open(a.text, "rb") as f:
        data = f.read()
    if os.path.exists(dest):
        with open(dest, "rb") as f:
            if f.read() == data:
                print("unchanged: %s" % dest)
                return
        if not a.replace:
            sys.exit("%s exists with different text. Pass --replace if this is a re-tidied interview." % dest)
    for other in cohorts:                 # one primary cohort per interview: the same name must not sit in two folders
        twin = os.path.join(root, other["folder"], other["prefix"] + pseudonym.replace(" ", "_") + ".txt")
        if other is not c and os.path.exists(twin):
            print("note: %s also exists. Fine if the same person was interviewed in a second role; "
                  "otherwise one of the two is in the wrong cohort." % twin)
    shutil.copyfile(a.text, dest)
    print("placed: %s" % dest)


def cmd_status(a):
    cohorts = load_cohorts(a.cohorts)
    root = a.root or os.path.join(os.path.dirname(HERE), "qdpx_source")
    members = {}
    if a.project:
        _, xml = read_qde(a.project)
        r = ET.fromstring(xml.encode("utf-8"))
        name_of = {s.get("guid"): s.get("name") for s in r.iter(Q + "TextSource")}
        sets_el = r.find(Q + "Sets")
        for st in (sets_el if sets_el is not None else []):
            members[st.get("name")] = sorted(name_of.get(m.get("targetGUID"), "?") for m in st.findall(Q + "MemberSource"))
    problems = 0
    for c in cohorts:
        folder = os.path.join(root, c["folder"])
        files = sorted(os.path.splitext(n)[0] for n in os.listdir(folder) if n.endswith(".txt")) if os.path.isdir(folder) else []
        print("%-4s %-22s folder %s: %d text(s)%s" % (c["key"], c["label"], c["folder"], len(files),
                                                      "" if os.path.isdir(folder) else "  (folder missing)"))
        wrong = [n for n in files if not n.startswith(c["prefix"])]
        for n in wrong:
            print("       WRONG PREFIX in folder: %s" % n)
        problems += len(wrong)
        if a.project:
            in_set = members.get(c["set"])
            if in_set is None:
                print("       NO SET named %r in the project" % c["set"])
                problems += 1
                continue
            print("       Set %s: %d member(s)" % (c["set"], len(in_set)))
            for n in sorted(set(files) - set(in_set)):
                print("       in the folder, not in the Set: %s" % n)
            for n in sorted(set(in_set) - set(files)):
                print("       in the Set, not in the folder: %s" % n)
            problems += len(set(files) ^ set(in_set))
    print("OK" if not problems else "%d thing(s) to look at" % problems)
    return 1 if problems else 0


def rewrite_qde(project, qde_name, new):
    tmp = project + ".tmp"
    with zipfile.ZipFile(project) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            zout.writestr(info, new.encode("utf-8") if info.filename == qde_name else zin.read(info.filename))
    with zipfile.ZipFile(project) as z1, zipfile.ZipFile(tmp) as z2:
        for n in z1.namelist():
            if n != qde_name and z1.read(n) != z2.read(n):
                os.remove(tmp)
                sys.exit("Refusing to write: %s would have changed." % n)
    os.replace(tmp, project)


def cmd_add(a):
    cohorts = load_cohorts(a.cohorts)
    name = os.path.splitext(os.path.basename(a.text))[0]
    c = next((x for x in sorted(cohorts, key=lambda x: -len(x["prefix"])) if name.startswith(x["prefix"])), None)
    if c is None:
        sys.exit("%s has no cohort prefix (%s)." % (name, ", ".join(x["prefix"] for x in cohorts)))
    with open(a.text, "rb") as f:
        data = f.read()
    text = data.decode("utf-8-sig")
    if re.search("[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
        sys.exit("The text holds control characters that XML does not allow.")
    data = text.encode("utf-8")
    guid = str(uuid.uuid4())
    for project in a.project:                    # check all before writing any
        _, xml = read_qde(project)
        if re.search(r"<TextSource\b[^>]*?\bname=%s" % re.escape(quoteattr(name)), xml):
            sys.exit("%s already has a source named %s." % (os.path.basename(project), name))
        if not re.search(r"<Set\b(?=[^>]*\bname=%s)[^>]*>" % re.escape(quoteattr(c["set"])), xml):
            sys.exit("%s has no Set %r: run `sets` first." % (os.path.basename(project), c["set"]))
    import datetime
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for project in a.project:
        qde_name, xml = read_qde(project)
        before = counts_of(xml)
        root = ET.fromstring(xml.encode("utf-8"))
        user = root.get("creatingUserGUID") or next(iter(root.iter(Q + "User"))).get("guid")
        slash = " />" if "<Description />" in xml else "/>"
        el = ('    <TextSource guid="%s" name=%s plainTextPath="internal://%s.txt" creatingUser="%s" '
              'creationDateTime="%s" modifyingUser="%s" modifiedDateTime="%s"%s\n  '
              % (guid, quoteattr(name), guid, user, now, user, now, slash))
        at = xml.rindex("</Sources>")
        xml = xml[:at].rstrip() + "\n" + el + xml[at:]
        m = re.search(r"(<Set\b(?=[^>]*\bname=%s)[^>]*>)(.*?)(</Set>)" % re.escape(quoteattr(c["set"])), xml, re.S)
        add = '      <MemberSource targetGUID="%s"%s\n    ' % (guid, slash)
        xml = xml[:m.start(3)].rstrip() + "\n" + add + xml[m.start(3):]
        after = counts_of(xml)
        if after["sources"] != before["sources"] + 1 or any(before[k] != after[k] for k in ("codes", "passages", "codings", "users")):
            sys.exit("Refusing to write %s: the counts do not add up." % os.path.basename(project))
        tmp = project + ".tmp"
        with zipfile.ZipFile(project) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                zout.writestr(info, xml.encode("utf-8") if info.filename == qde_name else zin.read(info.filename))
            zout.writestr("Sources/%s.txt" % guid, data)
        with zipfile.ZipFile(project) as z1, zipfile.ZipFile(tmp) as z2:
            for n in z1.namelist():
                if n != qde_name and z1.read(n) != z2.read(n):
                    os.remove(tmp)
                    sys.exit("Refusing to write: %s would have changed." % n)
        os.replace(tmp, project)
        print("%s: added %s to Set %s" % (os.path.basename(project), name, c["set"]))
        show_counts(after)
    return 0


def cmd_retext(a):
    name = os.path.splitext(os.path.basename(a.text))[0]
    with open(a.text, "rb") as f:
        data = f.read().decode("utf-8-sig").encode("utf-8")
    for project in a.project:
        qde_name, xml = read_qde(project)
        before = counts_of(xml)
        m = re.search(r"<TextSource\b(?=[^>]*\bname=%s)[^>]*?(/>|>(.*?)</TextSource>)" % re.escape(quoteattr(name)), xml, re.S)
        if not m:
            sys.exit("%s has no source named %s." % (os.path.basename(project), name))
        guid = re.search(r'\bguid="([^"]+)"', m.group(0)).group(1)
        dropped_sel = dropped_cod = 0
        if m.group(2) is not None:
            body = m.group(2)
            sels = re.findall(r"[ \t]*<PlainTextSelection\b.*?</PlainTextSelection>[ \t]*\n?", body, re.S)
            dropped_sel = len(sels)
            dropped_cod = sum(len(re.findall(r"<Coding\b", s)) for s in sels)
            for s in sels:
                body = body.replace(s, "", 1)
            xml = xml[:m.start(2)] + body + xml[m.end(2):]
        after = counts_of(xml)
        if (after["sources"], after["codes"]) != (before["sources"], before["codes"]) or \
                after["codings"] != before["codings"] - dropped_cod or after["passages"] != before["passages"] - dropped_sel:
            sys.exit("Refusing to write %s: the counts do not add up." % os.path.basename(project))
        member = "Sources/%s.txt" % guid
        tmp = project + ".tmp"
        with zipfile.ZipFile(project) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            if member not in zin.namelist():
                sys.exit("%s: the text file of %s is not where expected." % (os.path.basename(project), name))
            for info in zin.infolist():
                zout.writestr(info, xml.encode("utf-8") if info.filename == qde_name
                              else data if info.filename == member else zin.read(info.filename))
        with zipfile.ZipFile(project) as z1, zipfile.ZipFile(tmp) as z2:
            for n in z1.namelist():
                if n not in (qde_name, member) and z1.read(n) != z2.read(n):
                    os.remove(tmp)
                    sys.exit("Refusing to write: %s would have changed." % n)
        os.replace(tmp, project)
        print("%s: text of %s replaced; %d coded passage(s), %d coding(s) of that source removed for re-applying"
              % (os.path.basename(project), name, dropped_sel, dropped_cod))
        show_counts(after)
    return 0


def cmd_sync(a):
    cohorts = load_cohorts(a.cohorts)
    by_key = {c["key"]: c for c in cohorts}
    base = os.path.dirname(HERE)
    path = os.path.join(base, "_cohorts.json")
    if not os.path.exists(path):
        sys.exit("_cohorts.json is not there (3_Apply.bat writes it).")
    with open(path, encoding="utf-8") as f:
        recs = json.load(f).get("transcripts", {})
    want = {}                                   # pseudonym -> set of cohort keys
    for r in recs.values():
        if r.get("pseudonym") and r.get("cohort") in by_key:
            want.setdefault(r["pseudonym"].replace(" ", "_"), set()).add(r["cohort"])
    root = a.root or os.path.join(base, "qdpx_source")
    moves = []                                  # (old name, new name, old cohort, new cohort)
    for c in cohorts:
        folder = os.path.join(root, c["folder"])
        for n in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if not n.endswith(".txt") or not n.startswith(c["prefix"]):
                continue
            ps = n[len(c["prefix"]):-4]
            keys = want.get(ps)
            if not keys or c["key"] in keys:
                continue
            if len(keys) > 1:
                print("skipped %s: _cohorts.json gives that pseudonym more than one cohort" % n[:-4])
                continue
            new = by_key[next(iter(keys))]
            moves.append((n[:-4], new["prefix"] + ps, c, new))
    if not moves:
        print("Nothing to move: every source text is in the cohort _cohorts.json gives it.")
        return 0
    for old, new, c0, c1 in moves:
        print("%s -> %s   (%s to %s)" % (old, new, c0["label"], c1["label"]))
    if a.dry_run:
        print("Dry run: nothing changed.")
        return 0
    for project in a.project or []:
        qde_name, xml = read_qde(project)
        before = counts_of(xml)
        for old, new, c0, c1 in moves:
            rx = re.compile(r'(<TextSource\b[^>]*?\bname=)%s' % re.escape(quoteattr(old)))
            if len(rx.findall(xml)) != 1:
                if re.search(r'<TextSource\b[^>]*?\bname=%s' % re.escape(quoteattr(new)), xml):
                    continue                     # already renamed in this project
                sys.exit("%s: source %s not found exactly once." % (os.path.basename(project), old))
            guid = re.search(r'<TextSource\b[^>]*?\bguid="([^"]+)"[^>]*?\bname=%s|<TextSource\b[^>]*?\bname=%s[^>]*?\bguid="([^"]+)"'
                             % (re.escape(quoteattr(old)), re.escape(quoteattr(old))), xml)
            guid = guid.group(1) or guid.group(2)
            xml = rx.sub(lambda m: m.group(1) + quoteattr(new), xml, count=1)
            srx = re.compile(r"(<Set\b(?=[^>]*\bname=%s)[^>]*>)(.*?)(</Set>)" % re.escape(quoteattr(c0["set"])), re.S)
            m = srx.search(xml)
            if m:
                body = re.sub(r'[ \t]*<MemberSource\b[^>]*\btargetGUID="%s"[^>]*/>[ \t]*\n?' % re.escape(guid), "", m.group(2))
                xml = xml[:m.start(2)] + body + xml[m.end(2):]
            srx = re.compile(r"(<Set\b(?=[^>]*\bname=%s)[^>]*>)(.*?)(</Set>)" % re.escape(quoteattr(c1["set"])), re.S)
            m = srx.search(xml)
            if not m:
                sys.exit("%s has no Set %r: run `sets` first." % (os.path.basename(project), c1["set"]))
            if guid not in m.group(2):
                slash = " />" if "<Description />" in xml else "/>"
                add = '      <MemberSource targetGUID="%s"%s\n    ' % (guid, slash)
                xml = xml[:m.start(3)].rstrip() + "\n" + add + xml[m.start(3):]
        after = counts_of(xml)
        for k in ("sources", "codes", "passages", "codings", "users"):
            if before[k] != after[k]:
                sys.exit("Refusing to write %s: %s changed." % (os.path.basename(project), k))
        if sum(n for _, n in before["sets"]) != sum(n for _, n in after["sets"]):
            sys.exit("Refusing to write %s: Set membership total changed." % os.path.basename(project))
        rewrite_qde(project, qde_name, xml)
        print(os.path.basename(project))
        show_counts(after)
    if a.codings:
        with open(a.codings, encoding="utf-8") as f:
            raw = f.read()
        data = json.loads(raw)
        ren = {old: new for old, new, _, _ in moves}
        n = 0
        for c in data.get("codings", []):
            if c.get("source") in ren:
                c["source"] = ren[c["source"]]
                n += 1
        with open(a.codings, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        print("%s: %d entries renamed" % (os.path.basename(a.codings), n))
    for old, new, c0, c1 in moves:
        os.makedirs(os.path.join(root, c1["folder"]), exist_ok=True)
        os.rename(os.path.join(root, c0["folder"], old + ".txt"), os.path.join(root, c1["folder"], new + ".txt"))
    print("source texts moved: %d" % len(moves))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("counts")
    c.add_argument("project")
    s = sub.add_parser("sets")
    s.add_argument("project")
    s.add_argument("--out")
    s.add_argument("--project-name")
    s.add_argument("--cohorts")
    pl = sub.add_parser("place")
    pl.add_argument("text")
    pl.add_argument("--transcript")
    pl.add_argument("--cohort")
    pl.add_argument("--pseudonym")
    pl.add_argument("--root")
    pl.add_argument("--replace", action="store_true")
    pl.add_argument("--cohorts")
    st = sub.add_parser("status")
    st.add_argument("--root")
    st.add_argument("--project")
    st.add_argument("--cohorts")
    ad = sub.add_parser("add")
    ad.add_argument("text")
    ad.add_argument("--project", action="append", required=True)
    ad.add_argument("--cohorts")
    rt = sub.add_parser("retext")
    rt.add_argument("text")
    rt.add_argument("--project", action="append", required=True)
    sy = sub.add_parser("sync")
    sy.add_argument("--project", action="append")
    sy.add_argument("--codings")
    sy.add_argument("--root")
    sy.add_argument("--cohorts")
    sy.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    return {"counts": cmd_counts, "sets": cmd_sets, "place": cmd_place, "status": cmd_status, "sync": cmd_sync, "add": cmd_add, "retext": cmd_retext}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
