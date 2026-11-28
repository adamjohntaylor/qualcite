#!/usr/bin/env python3
"""update_web.py - rebuild the identifiable local site from the coded anonymised project.

    update_web.py --config update_web.json [--check]

Run by the researcher, on the computer that holds the identifiable files.
No AI takes part: this is the step that keeps the AI on the anonymised side.
It does, in order:

  1 twins     for every interview the AI has tidied (a rows.final.json in
              <anonymised>/_nvivo_work/), writes the identifiable text with
              the same rows and times from the raw .vtt. Interviews with no
              rows file keep the identifiable text they already have.
  2 project   builds the identifiable project (.qdpx) from those texts.
  3 transfer  copies every coding from the coded anonymised project onto
              it, matching turns by their times.
    cohorts   gives the identifiable project the same Sets (one per cohort
              of interviewees) as the anonymised project, by pairing each
              identifiable source with its anonymised twin by turn times.
  4 site      rebuilds the local site from the coded identifiable project
              (with the cohort filters and Cohorts page when the anonymised
              folder holds cohorts.json), then
              adds the Ethics page and its menu link if site.json has an
              "ethics_page" entry (the site builder itself knows nothing of it).
  5 media     links each transcript on the site to its recording again.

Two records are written:
  <transcripts>/website_local_build/logs/update_web_<time>.log   the full log (IDENTIFIABLE side)
  <anonymised>/_web_update/last_update.json                      numbers only (AI side)

The numbers-only record is the one channel from this routine back to the AI.
It holds counts, step results and Zoom-style file names, built from numbers
and fixed words. No transcript text, speaker name or error message goes in it.

--check does steps 1 to 3 in a scratch folder and writes nothing to the
project or the site; it reports what would change.

Needs Python 3.8+ and the lxml package (for the site builder). Version 1.2.0.
"""
import argparse
import datetime
import glob
import hashlib
import json
import ntpath
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

sys.dont_write_bytecode = True
VERSION = "1.2.0"
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, "kit")
NS = "urn:QDA-XML:project:1.0"
BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f" + chr(0xFFFE) + chr(0xFFFF) + "]")
SAFE_NAME = re.compile(r"GMT\d{8}-\d{6}[-_]Recording[-_.A-Za-z0-9]*\Z")
KEEP_PREVIOUS = 5


def safe(name):
    """A file or page name, only if it is a plain Zoom recording name."""
    return name if SAFE_NAME.match(name or "") else "(name withheld)"


class Log:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8", newline="\n") if path else None

    def __call__(self, text="", show=True):
        if show:
            print(text)
        if self.f:
            self.f.write(text + "\n")
            self.f.flush()


def run(log, args):
    """Run a kit script; its output goes to the log file only."""
    p = subprocess.run([sys.executable, "-B"] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
    log("--- " + os.path.basename(args[0]) + " " + " ".join(a for a in args[1:3]) + " (exit %d)" % p.returncode, show=False)
    log(out, show=False)
    return p.returncode, out


# --------------------------------------------------------------------------
# 1. identifiable twins
# --------------------------------------------------------------------------
def step_twins(cfg, log, check):
    sys.path.insert(0, KIT)
    import nvivo_build as nb
    res = {"rows_files": 0, "written": 0, "unchanged": 0, "skipped": 0, "skipped_reasons": {}, "kept_existing": 0}
    manifest = {}
    mpath = os.path.join(cfg["transcripts"], "audit", "manifest.json")
    if os.path.exists(mpath):
        with open(mpath, encoding="utf-8") as f:
            manifest = json.load(f)
    txt_dir = os.path.join(cfg["build"], "txt")
    os.makedirs(txt_dir, exist_ok=True)
    made = set()

    def skip(why):
        res["skipped"] += 1
        res["skipped_reasons"][why] = res["skipped_reasons"].get(why, 0) + 1

    for final in sorted(glob.glob(os.path.join(cfg["anonymised"], "_nvivo_work", "*", "rows.final.json"))):
        res["rows_files"] += 1
        st = os.path.basename(os.path.dirname(final))
        info = manifest.get(st + ".vtt") or {}
        raw_name = ntpath.basename(info["raw"]) if info.get("raw") else (st[:-5] if st.endswith("_anon") else st) + ".vtt"
        raw = os.path.join(cfg["transcripts"], raw_name)
        if not os.path.exists(raw):
            skip("raw transcript not found")
            continue
        with open(final, encoding="utf-8") as f:
            rows = json.load(f)["rows"]
        cues = nb.read_vtt(raw)
        if not rows or len(cues) < rows[-1]["last"]:
            skip("raw and anonymised cue counts differ")
            continue
        out, wrong = [], False
        for r in rows:
            c = cues[r["cue"] - 1]
            if abs(nb.time_ms(c["start"]) - nb.time_ms(r["time"])) >= 1000:
                wrong = True
                break
            said = nb.mechanical_text([x["text"] for x in cues[r["cue"] - 1:r["last"]]])
            out.append("[%s] %s: %s" % (r["time"], BAD.sub("", " ".join((c["speaker"] or "Speaker").split())),
                                        BAD.sub("", " ".join(said.split()))))
        if wrong:
            skip("times differ between raw and anonymised")
            continue
        text = "\n\n".join(out) + "\n"
        dest = os.path.join(txt_dir, os.path.splitext(raw_name)[0] + "_NVivo.txt")
        made.add(os.path.basename(dest))
        old = None
        if os.path.exists(dest):
            with open(dest, encoding="utf-8", newline="") as f:
                old = f.read()
        if old == text:
            res["unchanged"] += 1
        else:
            res["written"] += 1
            if not check:
                with open(dest, "w", encoding="utf-8", newline="") as f:
                    f.write(text)
    have = [os.path.basename(p) for p in glob.glob(os.path.join(txt_dir, "*.txt"))]
    res["kept_existing"] = len([n for n in have if n not in made])
    res["identifiable_texts"] = len(set(have) | made)
    log("1 twins     rows files %(rows_files)d: written %(written)d, unchanged %(unchanged)d, skipped %(skipped)d; "
        "kept as they were (no rows file) %(kept_existing)d" % res)
    for why, n in res["skipped_reasons"].items():
        log("            skipped, %s: %d" % (why, n))
    return res


# --------------------------------------------------------------------------
# 2. identifiable project
# --------------------------------------------------------------------------
def read_previous(path):
    """GUIDs and names of the previous identifiable project, so they stay the same."""
    prev = {"user": None, "user_guid": None, "sources": {}, "set_guid": None, "hash": {}}
    if not os.path.exists(path):
        return prev
    try:
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read("project.qde"))
            q = "{%s}" % NS
            u = root.find(q + "Users/" + q + "User")
            if u is not None:
                prev["user"], prev["user_guid"] = u.get("name"), u.get("guid")
            for s in root.iter(q + "TextSource"):
                prev["sources"][s.get("name")] = s.get("guid")
                try:
                    prev["hash"][s.get("name")] = hashlib.md5(z.read("Sources/" + s.get("guid") + ".txt")).hexdigest()
                except KeyError:
                    pass
            for st in root.iter(q + "Set"):
                prev["set_guid"] = st.get("guid")
                break
    except (zipfile.BadZipFile, ET.ParseError, KeyError):
        pass
    return prev


def first_user(path):
    try:
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read("project.qde"))
        u = root.find("{%s}Users/{%s}User" % (NS, NS))
        return u.get("name") if u is not None else None
    except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError):
        return None


def step_project(cfg, log, check, out_path):
    txt_dir = os.path.join(cfg["build"], "txt")
    files = sorted(glob.glob(os.path.join(txt_dir, "*.txt")))
    res = {"sources": len(files), "new_sources": 0, "changed_sources": 0, "removed_sources": 0, "rebuilt": False}
    if not files:
        raise RuntimeError("no identifiable texts")
    uncoded = os.path.join(cfg["build"], cfg["identifiable_project"] + ".qdpx")
    was = os.path.join(cfg["build"], cfg["identifiable_project_was"] + ".qdpx") if cfg.get("identifiable_project_was") else ""
    renamed = bool(was) and not os.path.exists(uncoded) and os.path.exists(was)
    # after a rename of the project, the GUIDs are carried over from the file under its old name
    prev = read_previous(was if renamed else uncoded)
    res_renamed = renamed
    user = cfg.get("user_name") or prev["user"] or first_user(cfg["anon_coded"]) or "Researcher"
    user_guid = prev["user_guid"] or str(uuid.uuid4())
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    srcs, chars = [], 0
    for p in files:
        name = os.path.splitext(os.path.basename(p))[0]
        with open(p, encoding="utf-8", newline="") as f:
            text = BAD.sub("", f.read())
        data = text.encode("utf-8")
        chars += len(text)
        if name not in prev["sources"]:
            res["new_sources"] += 1
        elif prev["hash"].get(name) != hashlib.md5(data).hexdigest():
            res["changed_sources"] += 1
        srcs.append((name, prev["sources"].get(name) or str(uuid.uuid4()), data))
    res["removed_sources"] = len([n for n in prev["sources"] if n not in {s[0] for s in srcs}])
    res["rebuilt"] = bool(res["new_sources"] or res["changed_sources"] or res["removed_sources"]) or not os.path.exists(uncoded)
    res["renamed_from_previous_name"] = res_renamed
    stamp = 'creatingUser="%s" creationDateTime="%s" modifyingUser="%s" modifiedDateTime="%s"' % (user_guid, now, user_guid, now)
    x = ['<?xml version="1.0" encoding="utf-8"?>',
         '<Project xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
         'xmlns="%s" name=%s origin="update_web.py v%s" creatingUserGUID="%s" creationDateTime="%s" '
         'modifyingUserGUID="%s" modifiedDateTime="%s" basePath="">'
         % (NS, quoteattr(cfg["identifiable_project_title"]), VERSION, user_guid, now, user_guid, now),
         "  <Users>", '    <User guid="%s" name=%s/>' % (user_guid, quoteattr(user)), "  </Users>", "  <Sources>"]
    for name, guid, _ in srcs:
        x.append('    <TextSource guid="%s" name=%s plainTextPath="internal://%s.txt" %s/>' % (guid, quoteattr(name), guid, stamp))
    x += ["  </Sources>", "  <Sets>", '    <Set guid="%s" name=%s>' % (prev["set_guid"] or str(uuid.uuid4()), quoteattr(cfg["set_name"])),
          "      <Description/>"]
    x += ['      <MemberSource targetGUID="%s"/>' % guid for _, guid, _ in srcs]
    x += ["    </Set>", "  </Sets>",
          "  <Description>%s</Description>" % escape("Built by update_web.py v%s\n\nSources: %d TextSource(s)\nTotal text chars: %s\n"
                                                     % (VERSION, len(srcs), format(chars, ","))),
          "</Project>", ""]
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("project.qde", "\n".join(x).encode("utf-8"))
        for _, guid, data in srcs:
            z.writestr("Sources/%s.txt" % guid, data)
    log("2 project   %(sources)d sources: new %(new_sources)d, changed %(changed_sources)d, removed %(removed_sources)d" % res)
    return res


# --------------------------------------------------------------------------
# 3. transfer the coding
# --------------------------------------------------------------------------
def anon_counts(path):
    with zipfile.ZipFile(path) as z:
        x = z.read("project.qde").decode("utf-8")
    return {"sources": len(re.findall(r"<TextSource\b", x)), "codings": len(re.findall(r"<Coding\b", x)),
            "passages": len(re.findall(r"<PlainTextSelection\b", x)), "codes": len(re.findall(r"<Code\b", x))}


def step_transfer(cfg, log, uncoded, coded_out):
    res = {"ok": False}
    res["anonymised_project"] = anon_counts(cfg["anon_coded"])
    rc, out = run(log, [os.path.join(KIT, "auto_code.py"), "transfer", cfg["anon_coded"], uncoded, coded_out])
    m = re.search(r"sources paired by turn times: (\d+) of (\d+)", out)
    if m:
        res["sources_paired"], res["sources_in_anonymised_project"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"coded passages: (\d+) identical, (\d+) aligned around changed words, (\d+) not placed", out)
    if m:
        res["passages_identical"], res["passages_aligned"], res["passages_not_placed"] = (int(g) for g in m.groups())
    m = re.search(r"codes: (\d+)\s+codings written: (\d+)", out)
    if m:
        res["codes"], res["codings_written"] = int(m.group(1)), int(m.group(2))
    # auto_code.py exits non-zero when a passage could not be placed, although it has written the project
    res["ok"] = "codings_written" in res and os.path.exists(coded_out) and "[ok] wrote" in out
    res["exit_code"] = rc
    log("3 transfer  sources paired %s of %s; passages identical %s, aligned %s, NOT PLACED %s; codings written %s (anonymised project has %s)"
        % (res.get("sources_paired", "?"), res.get("sources_in_anonymised_project", "?"), res.get("passages_identical", "?"),
           res.get("passages_aligned", "?"), res.get("passages_not_placed", "?"), res.get("codings_written", "?"),
           res["anonymised_project"]["codings"]))
    return res


# --------------------------------------------------------------------------
# 3b. cohort Sets
# --------------------------------------------------------------------------
SAFE_SET = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _&-]{0,39}\Z")
SETS_RX = re.compile(r"[ \t]*<Sets\b[^>]*?(?:/>|>.*?</Sets>)[ \t]*\n?", re.S)


def set_guid(project_title, name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "urn:update_web:set:%s:%s" % (project_title, name)))


def write_sets(path, sets_xml):
    """Replace the <Sets> block of a .qdpx, leaving every other byte of every file as it is."""
    with zipfile.ZipFile(path) as z:
        items = [(i, z.read(i.filename)) for i in z.infolist()]
    done = False
    tmp = path + ".sets"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for info, data in items:
            if info.filename.lower().endswith(".qde"):
                x = data.decode("utf-8")
                if len(SETS_RX.findall(x)) == 1:
                    x = SETS_RX.sub(lambda m: sets_xml, x, count=1)
                elif not SETS_RX.search(x) and "</Sources>" in x:
                    x = x.replace("</Sources>", "</Sources>\n" + sets_xml.rstrip("\n"), 1)
                else:
                    raise RuntimeError("Sets block not found once")
                data, done = x.encode("utf-8"), True
            z.writestr(info.filename, data)
    if not done:
        os.remove(tmp)
        raise RuntimeError("no project file in the package")
    os.replace(tmp, path)


def step_cohorts(cfg, log, uncoded, coded):
    """Give the identifiable project the Sets of the anonymised project.

    The anonymised project is where cohort is recorded (one Set per cohort). Sources are
    paired exactly as the transfer pairs them, by their sequence of turn times, never by
    name, and each identifiable source joins the Set(s) of its anonymised twin.
    """
    sys.path.insert(0, KIT)
    import auto_code as ac
    q = "{%s}" % NS
    res = {"ok": False, "sets": {}, "sources_without_cohort": 0, "unnamed_sets": 0}
    anon, ident = ac.Qdpx(cfg["anon_coded"]), ac.Qdpx(coded)
    a_sets = []                                   # [(name, set of anonymised source guids)], in the project's order
    sets_el = anon.root.find(q + "Sets")
    for st in (sets_el if sets_el is not None else []):
        if st.tag == q + "Set":
            a_sets.append((st.get("name") or "", {m.get("targetGUID") for m in st.findall(q + "MemberSource")}))
    if not a_sets:                                # no Sets on the anonymised side: keep the single Set as built
        res.update(ok=True, used="single set")
        log("  cohorts   the anonymised project has no Sets; the single Set %s is kept" % cfg["set_name"])
        return res
    a_srcs = [(s, anon.text(s)) for s in anon.sources()]
    b_srcs = [(s, ident.text(s)) for s in ident.sources()]
    a_srcs = [(s, t) for s, t in a_srcs if t]
    b_srcs = [(s, t) for s, t in b_srcs if t]
    twin, taken = {}, set()                       # anonymised guid -> identifiable guid
    for s, text in a_srcs:
        scored = sorted(((ac.TurnMap(text, tb).similarity(), j) for j, (_, tb) in enumerate(b_srcs)), key=lambda x: -x[0])
        if scored and scored[0][0] >= 0.9 and scored[0][1] not in taken and (len(scored) == 1 or scored[1][0] < 0.9):
            taken.add(scored[0][1])
            twin[s.get("guid")] = b_srcs[scored[0][1]][0].get("guid")
    order = [s.get("guid") for s in ident.sources()]
    placed = set()
    lines = ["  <Sets>"]
    for name, members in a_sets:
        mine = [g for g in order if g in {twin[m] for m in members if m in twin}]
        placed.update(mine)
        lines.append('    <Set guid="%s" name=%s>' % (set_guid(cfg["identifiable_project_title"], name), quoteattr(name)))
        lines.append("      <Description/>")
        lines += ['      <MemberSource targetGUID="%s"/>' % g for g in mine]
        lines.append("    </Set>")
        if SAFE_SET.match(name):
            res["sets"][name] = len(mine)
        else:                                     # a Set name that is not a plain label is not passed back
            res["unnamed_sets"] += 1
    lines.append("  </Sets>")
    xml = "\n".join(lines) + "\n"
    write_sets(uncoded, xml)
    write_sets(coded, xml)
    res["sources_without_cohort"] = len([g for g in order if g not in placed])
    res["sources"] = len(order)
    res["used"] = "sets of the anonymised project"
    res["ok"] = True
    log("  cohorts   %s; sources in no cohort: %d"
        % (", ".join("%s %d" % kv for kv in res["sets"].items()) or "no named Sets", res["sources_without_cohort"]))
    return res


# --------------------------------------------------------------------------
# 4 and 5. site and recordings
# --------------------------------------------------------------------------
def step_ethics(cfg, log):
    """Writes ethics.html and adds its link to every page's menu, from "ethics_page" in site.json.

    site.json:  "ethics_page": {"menu": "Ethics", "title": "...", "lede": "...",
                                "blocks": [{"title": "...", "html_paragraphs": ["<p>..</p>", ...]}, ...]}
    The site builder rewrites every page on each run, so this is done again after every build.
    """
    res = {"configured": False, "written": False, "menu_links": 0}
    site_json = os.path.join(cfg["build"], "site.json")
    if not os.path.exists(site_json):
        return res
    with open(site_json, encoding="utf-8-sig") as f:
        page = json.load(f).get("ethics_page")
    if not page:
        return res
    res["configured"] = True
    web = cfg["web"]
    with open(os.path.join(web, "about.html"), encoding="utf-8", newline="") as f:
        shell = f.read()
    nl = "\r\n" if "\r\n" in shell else "\n"
    menu = escape(page.get("menu") or "Ethics")
    title = escape(page.get("title") or "Ethics")
    body = ["<h1>%s</h1>" % title]
    if page.get("lede"):
        body.append('<p class="lede">%s</p>' % page["lede"])
    body.append('<div class="callout-stack">')
    for b in page.get("blocks", []):
        paras = (nl + "  ").join(b.get("html_paragraphs") or [b.get("html", "")])
        body.append('<aside class="callout">%s  <h3>%s</h3>%s  %s%s</aside>' % (nl, escape(b.get("title", "")), nl, paras, nl))
    body.append("</div>")
    m_main = re.search(r"<main>.*?</main>", shell, re.S)
    if not m_main:
        raise RuntimeError("about.html has no main section")
    out = shell[:m_main.start()] + "<main>" + nl + nl.join(body) + nl + "</main>" + shell[m_main.end():]
    out = re.sub(r"<title>About\b", lambda m: "<title>" + menu, out, count=1)
    with open(os.path.join(web, "ethics.html"), "w", encoding="utf-8", newline="") as f:
        f.write(out)
    res["written"] = True
    link = re.compile(r'([ \t]*)<a href="((?:\.\./)?)about\.html">About</a>')
    pages = glob.glob(os.path.join(web, "*.html")) + glob.glob(os.path.join(web, "sources", "*.html")) \
        + glob.glob(os.path.join(web, "codes", "*.html"))
    for p in pages:
        with open(p, encoding="utf-8", newline="") as f:
            html = f.read()
        if 'ethics.html">' + menu + '</a>' in html:
            res["menu_links"] += 1
            continue
        pnl = "\r\n" if "\r\n" in html else "\n"
        new, n = link.subn(lambda m: '%s<a href="%sethics.html">%s</a>%s%s' % (m.group(1), m.group(2), menu, pnl, m.group(0)), html, count=1)
        if n:
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(new)
            res["menu_links"] += 1
    res["pages"] = len(pages)
    log("4 ethics    page written; menu link on %d of %d pages" % (res["menu_links"], len(pages)))
    return res


def step_site(cfg, log, coded):
    res = {"ok": False}
    args = [os.path.join(KIT, "qdpx-to-website", "scripts", "build_site.py"), coded, cfg["web"], "--target", "local"]
    site_json = os.path.join(cfg["build"], "site.json")
    if os.path.exists(site_json):
        args += ["--config", site_json]
    res["used_site_json"] = os.path.exists(site_json)
    res["used_cohorts_json"] = bool(cfg.get("cohorts_file")) and os.path.exists(cfg["cohorts_file"])
    if res["used_cohorts_json"]:
        args += ["--cohorts", cfg["cohorts_file"]]
    stale = os.path.join(cfg["web"], "cohorts.html")      # a page left by an earlier build must not pass for this one's
    if os.path.exists(stale):
        os.remove(stale)
    rc, out = run(log, args)
    res["exit_code"] = rc
    res["warnings"] = len(re.findall(r"(?im)^\s*\[?warn", out))
    res["source_pages"] = len(glob.glob(os.path.join(cfg["web"], "sources", "*.html")))
    res["code_pages"] = len(glob.glob(os.path.join(cfg["web"], "codes", "*.html")))
    idx = os.path.join(cfg["web"], "index.html")
    res["home_page_has_ai_statement"] = False
    if os.path.exists(idx):
        with open(idx, encoding="utf-8") as f:
            res["home_page_has_ai_statement"] = 'class="workaround-note"' in f.read()
    res["ok"] = rc == 0 and res["source_pages"] > 0
    res["cohorts_page"] = os.path.exists(os.path.join(cfg["web"], "cohorts.html"))
    if res["ok"]:
        res["ethics_page"] = step_ethics(cfg, log)
    if res["used_cohorts_json"]:
        log("4 cohorts   Cohorts page %s" % ("written" if res["cohorts_page"] else "MISSING"))
    log("4 site      %s: %d source pages, %d code pages, %d warning(s)"
        % ("built" if res["ok"] else "FAILED", res["source_pages"], res["code_pages"], res["warnings"]))
    return res


def step_media(cfg, log):
    res = {"ok": False, "pages": []}
    rc, out = run(log, [os.path.join(KIT, "media_sync.py"), "add", cfg["web"], "--media", cfg["transcripts"]])
    res["exit_code"] = rc
    for line in out.splitlines():
        m = re.match(r"\s+(\S+)\s+(\S+) \((video|audio)\), (\d+) turns\s*$", line)
        if m:
            res["pages"].append({"page": safe(m.group(1)), "recording": safe(m.group(2)), "kind": m.group(3),
                                 "turns": int(m.group(4)), "linked": True})
            continue
        m = re.match(r"\s+(\S+)\s+(SKIPPED|no recording matched)", line)
        if m:
            res["pages"].append({"page": safe(m.group(1)), "linked": False,
                                 "reason": "too few turn timestamps" if m.group(2) == "SKIPPED" else "no recording matched"})
    m = re.search(r"\[ok\] (\d+) of (\d+) source pages", out)
    if m:
        res["linked"], res["of"] = int(m.group(1)), int(m.group(2))
    res["ok"] = rc == 0 and res.get("linked", 0) == res.get("of", -1)
    log("5 media     %s of %s pages play against a recording" % (res.get("linked", "?"), res.get("of", "?")))
    return res


# --------------------------------------------------------------------------
def load_config(path):
    with open(path, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    for k in ("transcripts", "anonymised", "web"):
        if not cfg.get(k) or not os.path.isdir(cfg[k]):
            sys.exit("update_web.json: \"%s\" is missing or is not a folder: %s" % (k, cfg.get(k)))
        cfg[k] = os.path.abspath(cfg[k])
    cfg["build"] = os.path.abspath(cfg.get("build") or os.path.join(cfg["transcripts"], "website_local_build"))
    cfg.setdefault("anon_coded_project", "")
    cfg.setdefault("identifiable_project", "identifiable")
    cfg.setdefault("identifiable_project_title", "Interviews (identifiable, local only)")
    cfg.setdefault("set_name", "Interviews")
    cfg.setdefault("identifiable_project_was", "")
    # cohorts.json sits on the anonymised side: it names the cohorts and holds no participant data
    cfg["cohorts_file"] = os.path.join(cfg["anonymised"], cfg.get("cohorts_file") or "cohorts.json")
    if not cfg["anon_coded_project"]:
        found = sorted(glob.glob(os.path.join(cfg["anonymised"], "*_coded.qdpx")))
        if len(found) != 1:
            sys.exit("update_web.json: name the coded anonymised project in \"anon_coded_project\" "
                     "(%d files ending _coded.qdpx found in the anonymised folder)." % len(found))
        cfg["anon_coded_project"] = os.path.basename(found[0])
    cfg["anon_coded"] = os.path.join(cfg["anonymised"], cfg["anon_coded_project"])
    if not os.path.exists(cfg["anon_coded"]):
        sys.exit("The coded anonymised project is not there: %s" % cfg["anon_coded"])
    same = lambda a, b: os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    inside = lambda a, b: os.path.normcase(os.path.realpath(a)).startswith(os.path.normcase(os.path.realpath(b)) + os.sep)
    if same(cfg["anonymised"], cfg["transcripts"]) or inside(cfg["anonymised"], cfg["transcripts"]) \
            or inside(cfg["transcripts"], cfg["anonymised"]):
        sys.exit("The anonymised folder and the transcripts folder must be separate folders, neither inside the other.")
    if inside(cfg["web"], cfg["anonymised"]) or same(cfg["web"], cfg["anonymised"]):
        sys.exit("The site is identifiable: it cannot be inside the anonymised folder.")
    return cfg


def keep_previous(cfg, stamp, log):
    """Copy the current identifiable projects aside before replacing them; keep the last few."""
    prev_root = os.path.join(cfg["build"], "_previous")
    here = os.path.join(prev_root, stamp)
    names = [cfg["identifiable_project"] + ".qdpx", cfg["identifiable_project"] + "_coded.qdpx"]
    old_names = []
    if cfg.get("identifiable_project_was") and cfg["identifiable_project_was"] != cfg["identifiable_project"]:
        old_names = [cfg["identifiable_project_was"] + ".qdpx", cfg["identifiable_project_was"] + "_coded.qdpx"]
    have = [n for n in names + old_names if os.path.exists(os.path.join(cfg["build"], n))]
    if not have:
        return
    os.makedirs(here, exist_ok=True)
    for n in have:
        shutil.copy2(os.path.join(cfg["build"], n), os.path.join(here, n))
        if n in old_names:                       # the project under its old name now lives only in _previous
            try:
                os.remove(os.path.join(cfg["build"], n))
            except OSError:
                pass
    old = sorted(d for d in os.listdir(prev_root) if os.path.isdir(os.path.join(prev_root, d)))[:-KEEP_PREVIOUS]
    for d in old:
        try:
            shutil.rmtree(os.path.join(prev_root, d))
        except OSError:
            pass


def write_summary(cfg, summary):
    out = os.path.join(cfg["anonymised"], "_web_update")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "last_update.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=1)
        f.write("\n")
    with open(os.path.join(out, "history.jsonl"), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(summary) + "\n")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--config", default=os.path.join(os.path.dirname(HERE), "update_web.json"))
    p.add_argument("--check", action="store_true", help="report what would change; write nothing to the project or site")
    a = p.parse_args(argv)
    cfg = load_config(a.config)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    summary = {"routine": "update_web.py", "version": VERSION, "run_at": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
               "mode": "check" if a.check else "update", "result": "started", "failed_step": None, "steps": {}}
    try:
        import lxml  # noqa: F401  (the site builder needs it)
    except ImportError:
        summary.update(result="failed", failed_step="python package lxml missing")
        write_summary(cfg, summary)
        sys.exit("The lxml package is missing. Install it with:   py -3 -m pip install lxml\nThen run this again.")
    logs = os.path.join(cfg["build"], "logs")
    os.makedirs(logs, exist_ok=True)
    log_path = os.path.join(logs, "update_web_%s%s.log" % (stamp, "_check" if a.check else ""))
    log = Log(log_path)
    log("update_web.py %s  %s%s" % (VERSION, summary["run_at"], "  (CHECK ONLY: nothing will be changed)" if a.check else ""))
    log("transcripts (identifiable): %s" % cfg["transcripts"], show=False)
    log("anonymised (AI side):       %s" % cfg["anonymised"], show=False)
    log("site (identifiable):        %s" % cfg["web"], show=False)
    log("")
    tmp = tempfile.mkdtemp(prefix="update_web_", dir=cfg["build"])
    step = "twins"
    try:
        summary["steps"]["twins"] = step_twins(cfg, log, a.check)
        step = "project"
        new_uncoded = os.path.join(tmp, "uncoded.qdpx")
        summary["steps"]["project"] = step_project(cfg, log, a.check, new_uncoded)
        step = "transfer"
        new_coded = os.path.join(tmp, "coded.qdpx")
        t = summary["steps"]["transfer"] = step_transfer(cfg, log, new_uncoded, new_coded)
        if not t["ok"]:
            raise RuntimeError("transfer failed")
        step = "cohorts"
        summary["steps"]["cohorts"] = step_cohorts(cfg, log, new_uncoded, new_coded)
        if a.check:
            summary["result"] = "check complete"
            log("")
            log("Check only: the project and the site were not changed.")
        else:
            keep_previous(cfg, stamp, log)
            shutil.copyfile(new_uncoded, os.path.join(cfg["build"], cfg["identifiable_project"] + ".qdpx"))
            coded = os.path.join(cfg["build"], cfg["identifiable_project"] + "_coded.qdpx")
            shutil.copyfile(new_coded, coded)
            step = "site"
            s = summary["steps"]["site"] = step_site(cfg, log, coded)
            if not s["ok"]:
                raise RuntimeError("site build failed")
            step = "media"
            m = summary["steps"]["media"] = step_media(cfg, log)
            if not m["ok"]:
                raise RuntimeError("media sync incomplete")
            summary["result"] = "ok"
    except Exception as e:                      # the message stays in the full log only
        summary.update(result="failed", failed_step=step, error_type=type(e).__name__)
        log("")
        log("FAILED at step: %s (%s). See the full log." % (step, type(e).__name__))
        import traceback
        log(traceback.format_exc(), show=False)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    t = summary["steps"].get("transfer", {})
    summary["attention"] = [w for w, on in (
        ("passages not placed", t.get("passages_not_placed", 0) > 0),
        ("sources not paired", t.get("sources_paired", 0) != t.get("sources_in_anonymised_project", 0)),
        ("interviews on the site differ from the anonymised project",
         summary["steps"].get("project", {}).get("sources") != t.get("anonymised_project", {}).get("sources")),
        ("twins skipped", summary["steps"].get("twins", {}).get("skipped", 0) > 0),
        ("sources in no cohort", summary["steps"].get("cohorts", {}).get("sources_without_cohort", 0) > 0),
        ("Cohorts page missing", (lambda s: bool(s) and s.get("used_cohorts_json") and not s.get("cohorts_page"))(
            summary["steps"].get("site", {}))),
        ("cohorts.json not found in the anonymised folder: site built without cohort filters",
         "site" in summary["steps"] and not summary["steps"]["site"].get("used_cohorts_json")),
        ("pages without a recording", not summary["steps"].get("media", {}).get("ok", True)),
        ("home page AI statement missing", summary["steps"].get("site", {}).get("home_page_has_ai_statement") is False),
        ("Ethics page or its menu links missing",
         (lambda e: bool(e) and e.get("configured") and not (e.get("written") and e.get("menu_links") == e.get("pages")))(
             summary["steps"].get("site", {}).get("ethics_page"))),
    ) if on]
    write_summary(cfg, summary)
    log("")
    log("Result: %s" % summary["result"].upper())
    for w in summary["attention"]:
        log("  CHECK: " + w)
    log("Full log (identifiable side): %s" % log_path)
    log("Numbers-only record for the AI: %s" % os.path.join(cfg["anonymised"], "_web_update", "last_update.json"))
    if summary["result"] == "ok":
        log("")
        log("If Start-local-site.cmd is running, close its window and start it again,")
        log("or the newly added recordings will not play. Then reload the page with Ctrl+F5.")
    return 0 if summary["result"] in ("ok", "check complete") else 1


if __name__ == "__main__":
    sys.exit(main())
