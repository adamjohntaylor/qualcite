#!/usr/bin/env python3
"""make_release.py - build the production copy of Qualcite: dist/Qualcite-<version>.zip.

The release holds only what a researcher needs to run Qualcite. It is built from a
list of what goes IN (below), not a list of what stays out, so a file added to the
repository later is left out of the release until it is added here on purpose.

Left out, because they are for building and checking Qualcite only: CLAUDE*.md,
tests/, upstream/, the git routines (Qualcite-PUSH.cmd, Qualcite-UPDATE.cmd,
tools/push.ps1, tools/pull.ps1), the measuring and test tools, the old prompts and
prototypes in docs/, media/ (the film about Qualcite), every archive/ folder, .github/
and git's own files.

Run from the Qualcite folder:

    python -B tools/make_release.py            build dist/Qualcite-<version>/ and the zip
    python -B tools/make_release.py --check    build, then unzip it elsewhere and start the
                                               program from the unzipped copy to prove it runs
    python -B tools/make_release.py --version  print the version number only
    --notes FILE                               also write this version's changelog entry to FILE

Run on GitHub by .github/workflows/release.yml when a tag such as v4.0.1 is pushed.
Standard library only. Prints no path from a study: it reads the program folder only.
"""
import argparse
import fnmatch
import glob
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# -- what goes into the release -------------------------------------------------------
# Folders are copied whole, less the patterns in LEAVE_OUT.
FOLDERS = ["app", "gatehouse", "images", "updater"]      # updater/: asks GitHub for a newer version (6.5.0)
FILES = [
    "Qualcite.cmd",
    "Setup.cmd",                            # sets a new computer up (tools/setup.ps1)
    "README.md",
    "LICENSE",
    "CITATION.cff",                         # how to cite Qualcite (6.5.1)
    "docs/CHANGELOG.md",
    "docs/DESIGN.md",                       # README.md links to it
    "docs/HOWTO-*.md",                      # every how-to note
    "docs/ethics/*",                        # the ethics pack for researchers (6.5.1)
    "docs/security/*",                      # what was tested, the list of parts, the checklist, the privacy assessment (6.4.0)
    "tools/setup.ps1",
    "tools/Install-pipeline-requirements.cmd",
    "tools/Create-desktop-shortcut.cmd",
    "tools/word_to_vtt.py",                 # tools the researcher runs (Help names them)
    "tools/recordings_check.py",
    "tools/table_added.py",
]
LEAVE_OUT = ["archive", "__pycache__", "*.pyc", "desktop.ini", "Thumbs.db", "*.lnk"]

# Research data must never be in a release; the build stops if any is found.
NEVER = ["*.vtt", "*.mp4", "*.m4a", "*.mp3", "*.xlsx", "*.qdpx", "*.docx",
         "projects.json", "model.json", "model-key.txt", "model-last.json", "key.txt", "settings.json"]

# Folders at the top of Qualcite that must never be in a release, whatever the list above says.
NEVER_FOLDERS = ["media"]                    # the film about Qualcite: kept on Adam's computer only

# Since 6.5.0 a release carries a list of itself, release.json: every file with its SHA-256, and what the
# version needs of the computer. The updater (updater/updater.py) reads it: to know which files a release
# supplied (so that one a later release no longer has is moved away, and one the researcher changed is
# noticed), and to say what a computer lacks. It installs nothing: the researcher runs Setup.cmd.
#   python    the oldest Python the program runs on; an update is not made on an older one
#   packages  the Python packages the program imports (tools/setup.ps1 installs them)
#   setup     a whole number, RAISED BY ONE whenever tools/setup.ps1 comes to install something it did not
#             before (a newer model, a newer llama.cpp, another program), so that the updater says to run it
MANIFEST = "release.json"
NEEDS = {"python": [3, 8], "packages": ["openpyxl", "lxml"], "setup": 1}


def version():
    with open(os.path.join(ROOT, "app", "model.py"), encoding="utf-8") as f:
        return re.search(r'^VERSION = "([^"]+)"', f.read(), re.M).group(1)


def left_out(name):
    return any(fnmatch.fnmatch(name, p) for p in LEAVE_OUT)


def wanted():
    """Every file of the release, as paths relative to the Qualcite folder."""
    out = []
    for folder in FOLDERS:
        for here, dirs, files in os.walk(os.path.join(ROOT, folder)):
            dirs[:] = sorted(d for d in dirs if not left_out(d))
            for f in sorted(files):
                if not left_out(f):
                    out.append(os.path.relpath(os.path.join(here, f), ROOT).replace(os.sep, "/"))
    for pattern in FILES:
        hits = sorted(os.path.relpath(h, ROOT).replace(os.sep, "/")
                      for h in glob.glob(os.path.join(ROOT, *pattern.split("/"))) if os.path.isfile(h))
        if not hits:
            sys.exit("make_release: %s is in the list but not in the repository" % pattern)
        out.extend(hits)
    return sorted(set(out))


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(262144), b""):
            h.update(block)
    return h.hexdigest()


def write_manifest(top, files, v, needs=None):
    """release.json at the top of a release: its version, its files and what it needs."""
    listed = {rel: sha256_of(os.path.join(top, *rel.split("/"))) for rel in files}
    with open(os.path.join(top, MANIFEST), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"version": v, "files": listed, "needs": NEEDS if needs is None else needs}, f, indent=1, sort_keys=True)
        f.write("\n")


def build():
    v = version()
    name = "Qualcite-" + v
    dist = os.path.join(ROOT, "dist")
    top = os.path.join(dist, name)
    if os.path.exists(top):
        shutil.rmtree(top)
    os.makedirs(top)
    files = wanted()
    bad = [p for p in files if any(fnmatch.fnmatch(os.path.basename(p), n) for n in NEVER)]
    if bad:
        sys.exit("make_release: stopped, %d file(s) look like research data or settings" % len(bad))
    kept_out = [p for p in files if p.split("/")[0].lower() in NEVER_FOLDERS]
    if kept_out:
        sys.exit("make_release: stopped, %d file(s) are from a folder that is never released (%s)"
                 % (len(kept_out), ", ".join(NEVER_FOLDERS)))
    for rel in files:
        dest = os.path.join(top, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(os.path.join(ROOT, *rel.split("/")), dest)
    if MANIFEST in files:
        sys.exit("make_release: %s is written by this script and must not be in the list" % MANIFEST)
    write_manifest(top, files, v)
    zpath = os.path.join(dist, name + ".zip")
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files + [MANIFEST]:
            z.write(os.path.join(top, *rel.split("/")), name + "/" + rel)
    print("Qualcite %s: %d files and its list of them, %s KB" % (v, len(files), os.path.getsize(zpath) // 1024))
    print("written: dist/%s.zip" % name)
    return zpath, name


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def check(zpath, name):
    """Unzip the release somewhere else and start Qualcite from it: its page must load."""
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zpath) as z:
            z.extractall(tmp)
        here = os.path.join(tmp, name)
        for gone in ["tests", "upstream", "CLAUDE.md", "Qualcite-PUSH.cmd", "updates", "config"] + NEVER_FOLDERS:
            if os.path.exists(os.path.join(here, gone)):
                sys.exit("make_release --check: %s is in the release" % gone)
        for there in [MANIFEST, os.path.join("updater", "updater.py")]:
            if not os.path.isfile(os.path.join(here, there)):
                sys.exit("make_release --check: %s is not in the release" % there)
        port = free_port()
        p = subprocess.Popen([sys.executable, "-B", os.path.join("app", "qualcite.py"), "serve",
                              "--port", str(port)], cwd=here,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        try:
            # Since 6.4.0 Qualcite shows its page only to a browser it let in. This check is let in as a
            # researcher who starts Qualcite in a console is: by the address it prints, which works once.
            page, address = None, ""
            for line in p.stdout:
                m = re.search(r"Open it at\s+(http://localhost:%d/enter\?t=[\w-]+)" % port, line)
                if m:
                    address = m.group(1)
                    break
            if address:
                try:
                    page = urllib.request.urlopen(address, timeout=15).read()       # the page, with its key, once
                except OSError:
                    page = None
            if not page or b"Qualcite" not in page:
                sys.exit("make_release --check: the released copy did not start")
            if ("Version " + version()).encode() not in page:
                sys.exit("make_release --check: the released copy shows the wrong version")
        finally:
            p.terminate()
            p.wait(timeout=10)
    print("check: the released copy starts and shows version %s" % version())


def notes(path):
    """This version's entry in docs/CHANGELOG.md, for the GitHub release's description."""
    v = version()
    keep, out = False, []
    with open(os.path.join(ROOT, "docs", "CHANGELOG.md"), encoding="utf-8") as f:
        for line in f:
            if re.match(r"- \d+\.\d+\.\d+ \(", line):
                keep = line.startswith("- %s (" % v)
            if keep:
                out.append(line)
    text = "".join(out).strip() or "Qualcite %s." % v
    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n\n**If you have Qualcite 6.5.0 or later:** open a project, go to the Settings page, and press "
                "*Check latest version*, then *Update available*. Nothing below is needed.\n\n"
                "**A new computer, or Qualcite 6.4.3 or earlier:** download Qualcite-%s.zip below, unzip it outside "
                "OneDrive, and double-click Setup.cmd (docs/HOWTO-setup.md). "
                "The zip is the production copy: it leaves out the checks and the development notes.\n" % v)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="also start the program from the unzipped release")
    ap.add_argument("--notes", metavar="FILE", help="also write this version's changelog entry to FILE")
    ap.add_argument("--version", action="store_true", help="print the version number and stop")
    a = ap.parse_args()
    if a.version:
        print(version())
        return
    if a.notes:
        notes(a.notes)
    zpath, name = build()
    if a.check:
        check(zpath, name)


if __name__ == "__main__":
    main()
