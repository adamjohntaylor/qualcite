#!/usr/bin/env python3
"""bundle.py - a read-only copy of the site, with its recordings, to give a
co-researcher (3.4.0; docs/DESIGN-history.md section 19; Adam, 2026-12-17).

A bundle is a folder, and a zip of it, that a co-researcher unzips and opens on
their own computer. It holds the site's pages, with the words as they were
spoken, and the recording of every interview, video or audio only, at full
size. It needs no Qualcite, no Python and no program of any kind: LAUNCH.cmd
opens its first page in the browser, and on its first run makes a shortcut with
Qualcite's icon beside itself. A page plays its recording from the bundle's own
'media' folder (bundle.js tells it which file is whose).

READ ONLY. Nothing in a bundle can be changed, so nothing that would change
something is in its pages: no coding, no correcting, no Archive or Restore, no
banner about pages being behind, no word of Open-site or the locked store
(sitebuild.Site with `bundle`). code.js is not in it at all.

WHAT IS NEVER IN IT. The project folder, raw transcripts, the Anonymisation
Table, the review workbook, the locked store's working folders (draft,
normalised, tidied, twin, restore, edits, audit), the inbox, the local model and
its key, Gatehouse and its key. Zoom's separate audio copies of meetings that
also have video, and the chat files, are not played by the site and are left out.

IDENTIFIABLE, AND IT LEAVES THE RESEARCHER'S HANDS. Real wording and
recordings on another person's computer, not recallable (this is fixed
decision 8 set aside for a bundle, at Adam's word). So the ethics approval
reference and who may hold the copy are asked for every time, and are written
on every page, in the README and in bundle.json. The record of what bundles were
written is kept in the locked store (audit/bundles.json), never in the project
folder.

Standard library only.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import zipfile

sys.dont_write_bytecode = True

import media                                        # noqa: E402
import model                                        # noqa: E402
import sitebuild                                    # noqa: E402
from model import ModelError                        # noqa: E402

RECORD = "bundles.json"                             # in the locked store's audit folder
ICON = os.path.join(model.APP_DIR, "ui", "icon.ico")
SITE = "site"                                       # the pages, inside the bundle
MEDIA = "media"                                     # the recordings, inside SITE
ID_RX = re.compile(r"[^A-Za-z0-9_-]+")
NAME_RX = re.compile(r"[^A-Za-z0-9 ._-]+")
LIMIT = 300                                         # characters, for the approval reference and the holders
CHUNK = 8 << 20                                     # bytes copied between reports of progress
STAGES = ("pages", "recordings", "zip")             # the segments of the bar on the card (3.4.1)
STORED = (".mp4", ".m4v", ".mov", ".webm", ".m4a", ".mp3", ".aac", ".ogg", ".oga", ".flac", ".ico")   # already packed


def clean(value, what):
    """One line of text the researcher typed: required, and short."""
    value = " ".join(str(value or "").split())
    if not value:
        raise ValueError("Say %s. A package is not written without it." % what)
    if len(value) > LIMIT:
        raise ValueError("That is too long for %s (the limit is %d characters)." % (what, LIMIT))
    return value


def check_place(project, dest, locked, site_dir=""):
    """Where a bundle may be written. It holds real names, so never into the project
    folder (anonymised only), never into the site's folder (replaced whole at each
    build), and never into Qualcite's own folder (a git repository). Anywhere else the
    researcher chooses, on this computer."""
    if not dest:
        raise ValueError("Choose the folder to write the package into.")
    dest = os.path.abspath(dest)
    if not os.path.isdir(dest):
        raise ValueError("That folder is not there. Choose a folder that exists.")
    canon, inside = model.canon, model.inside
    for place, why in ((project.root, "the project folder, which holds anonymised material only"),
                       (site_dir, "the site's own folder, which is replaced whole each time the site is built"),
                       (model.PROGRAM, "Qualcite's own folder")):
        if place and (canon(dest) == canon(place) or inside(dest, place) or inside(place, dest)):
            raise ModelError("A package holds real names and recordings, so it cannot be written into %s. "
                             "Choose another folder." % why)
    return dest


def name_for(project, dest, when):
    """Qualcite-<project>-<date>, made unique in the folder: a bundle is never written over."""
    stem = "Qualcite-%s-%s" % (re.sub(r"\s+", "-", NAME_RX.sub("", project.name).strip()) or "study",
                               when.strftime("%Y-%m-%d"))
    name, n = stem, 1
    while os.path.exists(os.path.join(dest, name)) or os.path.exists(os.path.join(dest, name + ".zip")):
        n += 1
        name = "%s-%d" % (stem, n)
    return name


def recordings(study, locked):
    """{source id: (state, kind, path)} for every interview: the one recording the site
    plays for it, video where there is one, else the audio. The path is for copying."""
    rec = media.record(study.p, locked)
    states = media.states(study.p, locked)
    out = {}
    for s in study.sources:
        if s.get("missing"):
            continue
        st = states.get(s["id"]) or {"state": "none", "kind": None}
        path = media.path_of(locked, rec[s["id"]]) if rec.get(s["id"]) else None
        # A recording OneDrive holds online only is still copied: reading it brings it down.
        ok = st["state"] in ("ok", "online") and path and os.path.isfile(path)
        out[s["id"]] = ("ok" if ok else st["state"], st["kind"], path if ok else None)
    return out


def launch_text(shortcut):
    """LAUNCH.cmd: makes a shortcut with Qualcite's icon beside itself, pointing where the
    bundle is now, and opens the bundle's first page by it. A shortcut made on the
    researcher's computer would point at the researcher's folder, so it is made here, on
    the co-researcher's, and made again at each run, so that it is right after the folder
    has been moved. Paths reach PowerShell through the environment, never inside its
    quotes, so a folder with an apostrophe is safe.

    Since 6.0.0 (Adam, 2026-12-20) the shortcut opens the page in a window of its own,
    maximised, with no tabs and no address bar: Microsoft Edge, found where Windows records
    it, with --app=<the page's file address> --start-maximized. Where Edge is not found the
    shortcut is the page itself, as before, and opens in the browser.

    Since 6.1.0 that Edge has a profile of its own, %LOCALAPPDATA%\\Qualcite\\window-package on
    the co-researcher's computer, kept from signing in as Qualcite's own window is. Without it,
    wherever Edge was already running the page was handed to that Edge, which opened it at the
    size of its last window and took no notice of --start-maximized (found by Adam, on the
    laptop). With a profile of its own the Edge is started for this window and opens maximised."""
    lines = ["@echo off",
             "rem Opens this read-only copy of a Qualcite site in a window of its own (Microsoft Edge),",
             "rem or in your browser where Edge is not found.",
             "rem At each run it also makes the shortcut \"%s\" beside itself." % shortcut,
             'set "QCB=%~dp0"',
             'set "QCL=%s"' % shortcut,
             'if not exist "%QCB%site\\index.html" (',
             "  echo The site's pages are not here. Unzip the whole package, then double-click LAUNCH again.",
             "  pause",
             "  exit /b 1",
             ")",
             'powershell -NoProfile -ExecutionPolicy Bypass -Command "$w = New-Object -ComObject WScript.Shell; '
             "$s = $w.CreateShortcut($env:QCB + $env:QCL + '.lnk'); $page = $env:QCB + 'site\\index.html'; $edge = $null; "
             "foreach ($k in 'HKLM:', 'HKCU:') { try { $p = (Get-ItemProperty ($k + "
             "'\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\msedge.exe') -ErrorAction Stop).'(default)'; "
             "if ($p -and (Test-Path -LiteralPath $p)) { $edge = $p; break } } catch { } }; "
             "if ($edge) { $s.TargetPath = $edge; $s.WindowStyle = 3; $s.Arguments = '--app=' + ([Uri]$page).AbsoluteUri + "
             "' --user-data-dir=' + [char]34 + $env:LOCALAPPDATA + '\\Qualcite\\window-package' + [char]34 + "
             "' --no-first-run --no-default-browser-check --disable-sync "
             "--disable-features=msImplicitSignin,msEdgeImplicitSignin --start-maximized' } "
             "else { $s.TargetPath = $page; $s.Arguments = '' }; "
             "$s.WorkingDirectory = $env:QCB + 'site'; $s.IconLocation = $env:QCB + 'qualcite.ico'; "
             "$s.Description = 'A read-only copy of a Qualcite site'; $s.Save()\" >nul 2>nul",
             'if exist "%QCB%%QCL%.lnk" (start "" "%QCB%%QCL%.lnk") else (start "" "%QCB%site\\index.html")', ""]
    return "\r\n".join(lines)


def readme_text(info):
    c = info["counts"]
    return "\r\n".join([
        "%s: a read-only copy of a Qualcite site" % info["study"],
        "=" * 60,
        "",
        "Made on %s by Qualcite %s." % (info["made_on"], info["version"]),
        "For: %s" % info["holders"],
        "Ethics approval: %s" % info["approval"],
        "",
        "WHAT THIS IS",
        "The interviews of a research study as they were spoken, with real names, the codebook, every coded",
        "passage, and the recording of each interview. It is the study as it stood on the date above. Nothing",
        "in it can be changed.",
        "",
        "%d interviews, %d with a recording (%d video, %d audio only), %d codes, %d coded passages."
        % (c["interviews"], c["with a recording"], c["video"], c["audio"], c["codes"], c["coded passages"]),
        "",
        "WHO MAY HOLD IT",
        "Only the people named above, under the ethics approval above. Keep it on storage that approval allows.",
        "Do not copy it, pass it on or publish it. Never paste or show any of it, text or picture of the screen,",
        "to an AI. When it is no longer needed, delete the folder and the zip.",
        "",
        "HOW TO OPEN IT (Windows)",
        "1. Before unzipping: right-click the zip file, choose Properties, tick Unblock at the bottom if it is",
        "   there, and click OK. Otherwise Windows may stop LAUNCH from running.",
        "2. Right-click the zip and choose Extract All. Extract it to a folder of your own.",
        "3. In the extracted folder, double-click LAUNCH. The site opens in a window of its own (Microsoft",
        "   Edge), or in your browser where Edge is not found.",
        "   LAUNCH also makes a shortcut, \"%s\", with Qualcite's icon. Use that from then on."
        % info["shortcut"],
        "4. In an interview, click the time beside a turn to play the recording from there.",
        "",
        "Nothing is installed and nothing runs in the background. The pages ask for nothing outside this folder.",
        "Chrome or Edge play the recordings best.",
        "",
    ])


def bundle_js(files, states, slugs):
    """What a page needs to play: for each interview, where its recording stands and its
    file in the bundle. Neutral ids and relative paths only."""
    sources = {}
    for sid, (state, kind, _path) in states.items():
        v = {"state": state if state == "ok" else "none", "kind": kind if state == "ok" else None}
        if v["state"] != "ok":
            v["why"] = "No recording came with this interview."
        if sid in slugs:
            v["slug"] = slugs[sid]
        sources[sid] = v
    data = {"app": "Qualcite", "bundle": True, "media": MEDIA + "/", "files": files, "sources": sources}
    return ("/* A read-only copy of a Qualcite site (3.4.0): which recording goes with which interview. */\n"
            "window.QualciteBundle = %s;\n" % json.dumps(data, indent=1, sort_keys=True))


def copy_counted(src, dst, tick):
    """Copy a file a chunk at a time, telling `tick(bytes)` as it goes, so a long video
    shows on the bar while it is copied. Returns the SHA-256 of what was copied: the
    checksum is made from the same reading, not by reading the copy again."""
    h = hashlib.sha256()
    with open(src, "rb") as a, open(dst, "wb") as b:
        for block in iter(lambda: a.read(CHUNK), b""):
            b.write(block)
            h.update(block)
            tick(len(block))
    shutil.copystat(src, dst)
    return h.hexdigest()


class Progress:
    """How far a bundle has got, for the bar on its card: which stage (STAGES), how much
    of it is done (0 to 1), and in words. Numbers and the stage's name only."""

    def __init__(self, each, zip_too):
        self.each = each or (lambda info: None)
        self.stages = list(STAGES if zip_too else STAGES[:-1])
        self.bytes = self.of = self.item = self.items = 0

    def tell(self, stage, part, what):
        self.each({"stage": self.stages.index(stage), "stages": self.stages, "fill": max(0.0, min(1.0, part)),
                   "what": what, "bytes": self.bytes, "of_bytes": self.of, "item": self.item, "items": self.items})

    def counted(self, stage, what):
        """A tick for copy_counted: fills the stage by bytes."""
        def tick(n):
            self.bytes += n
            self.tell(stage, self.bytes / self.of if self.of else 1.0, what())
        return tick


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write(study, locked, dest, approval, holders, version="", make_zip=True, site_dir="", each=None):
    """Write a bundle into `dest`: a new folder, and a zip of it unless asked not to.
    Returns what was written: the folder, the zip and counts. `each(info)` is told how
    far it has got, often (Progress)."""
    bar = Progress(each, make_zip)
    if not locked:
        raise ModelError("Qualcite does not know where this project's locked store is on this computer. The "
                         "package is made from the site and the recordings there. Confirm the locked store on "
                         "the Settings page first.")
    approval = clean(approval, "the ethics approval reference")
    holders = clean(holders, "who may hold this copy")
    dest = check_place(study.p, dest, locked, site_dir)
    when = datetime.datetime.now()
    name = name_for(study.p, dest, when)
    folder = os.path.join(dest, name)
    bar.tell("pages", 0.0, "reading the project")
    with study.lock:
        rpic, _maps, restoring, _mark = sitebuild.restored(study, locked)
        recs = recordings(study, locked)
    site = sitebuild.Site(rpic, version, when, bundle={"approval": approval, "holders": holders})
    if not site.sources:
        raise ValueError("The project has no interviews in it yet, so there is nothing to put in a package. "
                         "Start the run (step 4) first.")
    bar.tell("pages", 0.1, "making the pages")
    pages = site.files()
    slugs = {s["id"]: s["slug"] for s in site.sources}
    recs = {sid: v for sid, v in recs.items() if sid in slugs}     # only an interview the site has a page for
    files, sizes = {}, {"pages": 0, "media": 0}
    copy = [(sid, path) for sid, (state, _kind, path) in sorted(recs.items()) if state == "ok"]
    work = folder + ".writing"
    shutil.rmtree(work, ignore_errors=True)
    try:
        root = os.path.join(work, SITE)
        for k, (rel, text) in enumerate(sorted(pages.items())):
            if k % 25 == 0:
                bar.tell("pages", 0.2 + 0.8 * k / len(pages), "writing page %d of %d" % (k + 1, len(pages)))
            path = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        kit = sitebuild.kit_files(rpic["groups"])
        kit.pop("assets/code.js", None)              # nothing can be changed in a copy
        for rel, src in sorted(kit.items()):
            path = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            shutil.copyfile(src, path)
        sums = {}
        bar.bytes, bar.of, bar.items = 0, sum(os.path.getsize(src) for _sid, src in copy), len(copy)
        bar.tell("recordings", 0.0 if copy else 1.0, "copying the recordings")
        tick = bar.counted("recordings", lambda: "copying recording %d of %d" % (bar.item, bar.items))
        for j, (sid, src) in enumerate(copy):
            bar.item = j + 1
            rel = "%s/%s%s" % (MEDIA, ID_RX.sub("-", sid), os.path.splitext(src)[1].lower())
            path = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            sums["%s/%s" % (SITE, rel)] = copy_counted(src, path, tick)
            files[sid] = rel
        with open(os.path.join(root, "assets", "bundle.js"), "w", encoding="utf-8", newline="\n") as f:
            f.write(bundle_js(files, recs, slugs))
        if os.path.isfile(ICON):
            shutil.copyfile(ICON, os.path.join(work, "qualcite.ico"))
        shortcut = "Qualcite - " + (NAME_RX.sub("", site.title).strip() or "site")
        kinds = [recs[sid][1] for sid in files]
        counts = {"interviews": len(site.sources), "with a recording": len(files),
                  "video": kinds.count("video"), "audio": kinds.count("audio"),
                  "without a recording": len(site.sources) - len(files),
                  "codes": len(site.codes), "coded passages": len(site.codings), "pages": len(pages)}
        info = {"study": site.title, "made": model.now(), "made_on": site.when, "version": version,
                "approval": approval, "holders": holders, "shortcut": shortcut, "counts": counts}
        with open(os.path.join(work, "LAUNCH.cmd"), "w", encoding="ascii", errors="replace", newline="") as f:
            f.write(launch_text(shortcut))
        with open(os.path.join(work, "README.txt"), "w", encoding="utf-8", newline="") as f:
            f.write(readme_text(info))
        for d, _dirs, names in os.walk(work):
            for n in names:
                p = os.path.join(d, n)
                rel = os.path.relpath(p, work).replace(os.sep, "/")
                if rel not in sums:                  # a recording's checksum was made as it was copied
                    sums[rel] = sha256(p)
                sizes["media" if "/%s/" % MEDIA in "/" + rel else "pages"] += os.path.getsize(p)
        model.write_json(os.path.join(work, "bundle.json"),
                         dict(info, _about="A read-only copy of a Qualcite site, with real names and recordings. "
                                           "For the people named in 'holders' only, under the approval named. "
                                           "Never show it to an AI.",
                              bytes=sizes["pages"] + sizes["media"], sha256=sums))
        os.rename(work, folder)
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise
    zpath = ""
    if make_zip:
        zpath = folder + ".zip"
        part = zpath + ".writing"
        todo = []
        for d, _dirs, names in os.walk(folder):
            for n in sorted(names):
                todo.append(os.path.join(d, n))
        bar.bytes, bar.of, bar.item, bar.items = 0, sum(os.path.getsize(p) for p in todo), 0, len(todo)
        bar.tell("zip", 0.0, "making the zip")
        tick = bar.counted("zip", lambda: "making the zip: file %d of %d" % (bar.item, bar.items))
        try:
            with zipfile.ZipFile(part, "w", allowZip64=True) as z:
                for j, p in enumerate(todo):
                    bar.item = j + 1
                    arc = os.path.join(name, os.path.relpath(p, folder)).replace(os.sep, "/")
                    zi = zipfile.ZipInfo.from_file(p, arc)
                    zi.compress_type = zipfile.ZIP_STORED if p.lower().endswith(STORED) else zipfile.ZIP_DEFLATED
                    with open(p, "rb") as src, z.open(zi, "w", force_zip64=True) as out:
                        for block in iter(lambda: src.read(CHUNK), b""):
                            out.write(block)
                            tick(len(block))
            os.replace(part, zpath)
        except BaseException:
            try:
                os.remove(part)
            except OSError:
                pass
            raise
    total = sizes["pages"] + sizes["media"]
    rec = {"made": info["made"], "folder": folder, "zip": zpath, "approval": approval, "holders": holders,
           "version": version, "counts": counts, "bytes": total,
           "zip_bytes": os.path.getsize(zpath) if zpath else 0, "restoring": restoring}
    remember(locked, rec)
    return rec


def remember(locked, rec):
    """The record of bundles written, newest first, in the locked store: it names folders
    and people, so it is never kept in the project folder."""
    path = os.path.join(locked, "audit", RECORD)
    try:
        had = model.read_json(path).get("bundles") or []
    except (OSError, ValueError, AttributeError):
        had = []
    model.write_json(path, {"_about": "Read-only copies of the site written for co-researchers. Kept in the "
                                      "locked store only.", "bundles": [rec] + had})


def written(locked):
    """The bundles written for this project, newest first, each marked if its folder or zip is still there."""
    if not locked:
        return []
    try:
        out = model.read_json(os.path.join(locked, "audit", RECORD)).get("bundles") or []
    except (OSError, ValueError, AttributeError):
        return []
    for b in out:
        b["folder_there"] = bool(b.get("folder")) and os.path.isdir(b["folder"])
        b["zip_there"] = bool(b.get("zip")) and os.path.isfile(b["zip"])
    return out
