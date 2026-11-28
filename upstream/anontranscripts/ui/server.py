#!/usr/bin/env python3
"""server.py - AnonTranscripts in the browser, on this computer only.

    server.py [--port 8765] [--no-browser]

Started by AnonTranscripts_UI.bat. It serves one page at http://127.0.0.1:<port>/ and runs
the same Python scripts that AnonTranscripts.ps1 runs (scripts\\anon_table.py,
anonymise_vtt.py, handover.py, spark\\spark.py, web\\update_web.py, nvivo\\build_nvivo.py)
with the same arguments, the same settings files and the same checks. It is another front
end to those scripts, not a replacement for them: the numbered .bat files still work.

What it will and will not do:
  - It listens on 127.0.0.1 only, so nothing outside this computer can reach it.
  - Every request must carry a key made afresh each time it starts; the page is given the
    key when it loads. Another web page open in the browser cannot use this server.
  - It sends nothing anywhere and fetches nothing from the internet.
  - It shows what the scripts print (counts and file names) and reads only file names, the
    settings files, the numbers-only records in the anonymised folder, and README.txt.
    It never reads a transcript, the table or the review workbook.
  - It opens only the fixed set of files and folders the routines already offer to open.
  - The only file it makes outside its own folder is a shortcut, AnonTranscripts.lnk, with the
    app's icon: beside the .bat files the first time it starts, and on the Desktop if you ask.

Standard library only. Needs Python 3.8+. Version 1.2.0.
"""
import argparse
import codecs
import datetime
import fnmatch
import glob
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.dont_write_bytecode = True
VERSION = "1.2.0"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "scripts")
WINDOWS = os.name == "nt"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TOKEN = secrets.token_urlsafe(24)
TABLE_NAME = "Anonymisation_Table.xlsx"
REVIEW_NAME = "Anonymisation_Review.xlsx"
ZOOM_NAME = re.compile(r"^GMT\d{8}-\d{6}[-_ .A-Za-z0-9]*$")
CONFIGS = {"spark": "spark.json", "update_web": "update_web.json", "build_nvivo": "build_nvivo.json"}
PREFS_PATH = os.path.join(HERE, "ui_settings.json")
PREFS = {
    "port": 8765,
    "open_browser": True,
    "theme": "auto",              # auto | light | dark
    "text_size": "medium",        # small | medium | large
    "density": "comfortable",     # comfortable | compact
    "confirm_changes": True,      # ask before a step that writes files
    "notify": True,               # tell me when a step is waiting for me and the tab is hidden
    "wrap_output": True,
    "show_commands": False,       # show the exact command each step runs
    "claude_project": "Strong Beginnings",
    "refresh_seconds": 0,         # 0 = refresh the overview only after a step and on demand
}


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, data, bom=False):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig" if bom else "utf-8", newline="\r\n" if WINDOWS else "\n") as f:
        json.dump(data, f, indent=4, ensure_ascii=bom)
        f.write("\n")
    os.replace(tmp, path)


def clean_path(text):
    return (text or "").strip().strip('"').strip("'").rstrip("\\/") if text else ""


def same_folder(a, b):
    return bool(a and b) and os.path.normcase(a.rstrip("\\/")) == os.path.normcase(b.rstrip("\\/"))


def inside_folder(a, b):
    if not a or not b:
        return False
    a, b = os.path.normcase(a.rstrip("\\/")), os.path.normcase(b.rstrip("\\/"))
    return a.startswith(b + os.sep) or a.startswith(b + "\\") or a.startswith(b + "/")


def default_out(folder):
    f = folder.rstrip("\\/")
    return f[:-7] + "_anonymised" if f.lower().endswith("_locked") else f + "_anonymised"


def default_table(folder):
    inside = os.path.join(folder, TABLE_NAME)
    if os.path.exists(inside):
        return inside
    parent = os.path.dirname(folder.rstrip("\\/"))
    beside = os.path.join(parent, "_anonymisation", TABLE_NAME) if parent else ""
    return beside if beside and os.path.exists(beside) else inside


def review_path(settings):
    return os.path.join(os.path.dirname(settings["Table"]), REVIEW_NAME) if settings.get("Table") else ""


def excel_has_open(path):
    return bool(path) and os.path.exists(os.path.join(os.path.dirname(path), "~$" + os.path.basename(path)))


def raw_transcripts(folder, pattern="*.vtt"):
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    return sorted(n for n in names if fnmatch.fnmatch(n.lower(), pattern.lower())
                  and n.lower().endswith(".vtt") and not n.lower().endswith("_anon.vtt"))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location("ui_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def has_package(name):
    return importlib.util.find_spec(name) is not None


# --------------------------------------------------------------------------
# settings
# --------------------------------------------------------------------------
def load_settings():
    s = {"Folder": "", "Table": "", "Pattern": "*.vtt", "Out": ""}
    saved = read_json(os.path.join(ROOT, "settings.json")) or {}
    for k in s:
        if saved.get(k):
            s[k] = str(saved[k])
    return s


def load_prefs():
    p = dict(PREFS)
    saved = read_json(PREFS_PATH) or {}
    for k in p:
        if k in saved and isinstance(saved[k], type(p[k])):
            p[k] = saved[k]
    return p


def check_settings(new):
    """The rules AnonTranscripts.ps1 applies when it asks. Returns (settings, problems, notes)."""
    s = {"Folder": clean_path(new.get("Folder")), "Table": clean_path(new.get("Table")),
         "Pattern": (new.get("Pattern") or "").strip().strip('"'), "Out": clean_path(new.get("Out"))}
    problems, notes = {}, {}
    if not s["Folder"]:
        problems["Folder"] = "Say where the raw Zoom transcripts are."
    elif not os.path.isdir(s["Folder"]):
        problems["Folder"] = "That folder was not found."
    if s["Folder"] and not s["Table"]:
        s["Table"] = default_table(s["Folder"])
    if s["Table"]:
        if os.path.isdir(s["Table"]):
            s["Table"] = os.path.join(s["Table"], TABLE_NAME)
        if not s["Table"].lower().endswith(".xlsx"):
            problems["Table"] = "The table must be an .xlsx file."
        else:
            notes["Table"] = "Existing table found; its rows are kept." if os.path.exists(s["Table"]) \
                else "No table there yet; Build will create it."
    p = re.split(r"[\\/]", s["Pattern"])[-1] or "*.vtt"
    if not p.lower().endswith(".vtt"):
        p += ".vtt"
    s["Pattern"] = p
    if s["Folder"] and "Folder" not in problems:
        n = len(raw_transcripts(s["Folder"], p))
        notes["Pattern"] = "%d transcript(s) match." % n if n else "No transcript in that folder matches this pattern."
        notes["Folder"] = "%d raw .vtt file(s) in that folder." % len(raw_transcripts(s["Folder"]))
    if s["Out"] and (same_folder(s["Out"], s["Folder"]) or inside_folder(s["Out"], s["Folder"])):
        problems["Out"] = ("That is the folder holding the raw transcripts, or a folder inside it. The anonymised files "
                           "must go in a separate folder beside it, so that folder alone can be connected to an AI.")
    if s["Folder"] and not s["Out"]:
        notes["Out"] = "Suggested: " + default_out(s["Folder"])
    return s, problems, notes


# --------------------------------------------------------------------------
# what the page is told about where things stand (names and numbers only)
# --------------------------------------------------------------------------
def safe_name(n):
    return n if ZOOM_NAME.match(os.path.splitext(n)[0]) else "(a file whose name is not a plain Zoom name)"


def overview(settings, prefs):
    out = {"partA": {}, "handover": None, "spark": None, "web": None, "nvivo": None, "problems": []}
    folder, anon = settings["Folder"], settings["Out"]
    a = out["partA"]
    a["folder_ok"] = bool(folder) and os.path.isdir(folder)
    a["out_ok"] = bool(anon) and os.path.isdir(anon)
    a["table_exists"] = bool(settings["Table"]) and os.path.exists(settings["Table"])
    rv = review_path(settings)
    a["review"] = rv
    a["review_exists"] = bool(rv) and os.path.exists(rv)
    a["table_check_exists"] = bool(settings["Table"]) and os.path.exists(
        os.path.join(os.path.dirname(settings["Table"]), "audit", "table_check.md"))
    a["raw"] = len(raw_transcripts(folder)) if a["folder_ok"] else 0
    a["matching"] = len(raw_transcripts(folder, settings["Pattern"])) if a["folder_ok"] else 0
    a["anon"] = len(glob.glob(os.path.join(anon, "*_anon.vtt"))) if a["out_ok"] else 0
    a["excel_open"] = [os.path.basename(p) for p in (rv, settings["Table"]) if excel_has_open(p)]
    a["not_anonymised"] = []
    if not a["out_ok"]:
        return out
    try:
        ho = load_module("handover", os.path.join(SCRIPTS, "handover.py"))
        s = ho.survey(anon)
        if a["folder_ok"]:
            a["not_anonymised"] = [safe_name(n) for n in ho.not_anonymised(folder, settings["Table"], anon)]
        out["handover"] = {
            "total": s["total"], "done": len(s["done"]),
            "new": [{"name": n, "cohort": c["label"], "stage": st or "not yet tidied"} for n, c, st in s["new"]],
            "moved": [{"name": n, "was": w["label"], "cohort": c["label"]} for n, w, c in s["moved"]],
            "unknown": list(s["unknown"]), "site_behind": s["site_behind"], "sentence": ho.sentence(s)}
    except (Exception, SystemExit) as err:
        out["problems"].append("The anonymised folder could not be surveyed (%s)." % type(err).__name__)
    try:
        sp = load_module("spark", os.path.join(SCRIPTS, "spark", "spark.py"))
        cfg_path = os.path.join(ROOT, CONFIGS["spark"])
        cfg = sp.load_config(cfg_path if os.path.exists(cfg_path) else "", anon)
        ivs = sp.interviews(cfg)
        out["spark"] = {
            "waiting": sum(1 for iv in ivs if iv["stage"] in ("prepare", "stale", "rows", "add", "code")),
            "behind": bool(sp.dataset_behind(cfg)),
            "interviews": [{"name": iv["name"], "source": iv.get("source", ""), "stage": iv["stage"],
                            "cohort": iv["cohort"]["label"] if iv.get("cohort") else "",
                            "chunks": len(iv.get("chunks") or []), "rows_done": iv.get("rows_done", 0)}
                           for iv in ivs if iv["stage"] not in ("done", "nocohort")],
            "naturalise_project": cfg["naturalise_project"], "code_project": cfg["code_project"],
            "dataset": cfg["examples_dataset"], "url": cfg["spark_url"], "dataset_url": cfg["dataset_url"]}
    except (Exception, SystemExit) as err:
        out["spark"] = {"error": str(err) if isinstance(err, SystemExit) else type(err).__name__}
    last = read_json(os.path.join(anon, "_web_update", "last_update.json"))
    if isinstance(last, dict):
        out["web"] = {"run_at": last.get("run_at"), "mode": last.get("mode"), "result": last.get("result"),
                      "failed_step": last.get("failed_step"), "attention": len(last.get("attention") or [])}
    nv = read_json(os.path.join(anon, "_nvivo_build", "last_build.json"))
    if isinstance(nv, dict):
        out["nvivo"] = {k: nv.get(k) for k in ("when_utc", "edition", "check_only", "written", "sources", "codes",
                                                "passages", "codings", "output_file", "recordings_not_found")}
    return out


def environment():
    return {"python": "%d.%d.%d" % sys.version_info[:3], "windows": WINDOWS, "version": VERSION, "root": ROOT,
            "openpyxl": has_package("openpyxl"), "lxml": has_package("lxml"), "docx": has_package("docx"),
            "scripts": {n: os.path.exists(os.path.join(SCRIPTS, *n.split("/"))) for n in
                        ("anon_table.py", "anonymise_vtt.py", "handover.py", "spark/spark.py",
                         "web/update_web.py", "nvivo/build_nvivo.py")}}


# --------------------------------------------------------------------------
# running a step
# --------------------------------------------------------------------------
class Job:
    """One step: one or more commands run in order, their output kept for the page to read."""

    def __init__(self, step, title, commands):
        self.step, self.title, self.commands = step, title, commands
        self.text = ""
        self.lock = threading.Lock()
        self.proc = None
        self.state = "running"          # running | done | failed | stopped
        self.rc = None
        self.started = time.time()
        self.ended = None
        self.last_output = time.time()
        self.stop_asked = False
        threading.Thread(target=self.run, daemon=True).start()

    def add(self, s):
        with self.lock:
            self.text += s
            self.last_output = time.time()

    def run(self):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1")
        rc = 0
        for i, (label, args) in enumerate(self.commands):
            if len(self.commands) > 1:
                self.add(("\n" if i else "") + "== %s ==\n" % label)
            try:
                self.proc = subprocess.Popen([sys.executable, "-B", "-u"] + args, cwd=ROOT, env=env,
                                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                             creationflags=NO_WINDOW if WINDOWS else 0)
            except OSError as err:
                self.add("Could not start Python for this step: %s\n" % err)
                rc = 1
                break
            dec = codecs.getincrementaldecoder("utf-8")("replace")
            while True:
                chunk = self.proc.stdout.read1(4096) if hasattr(self.proc.stdout, "read1") else self.proc.stdout.read(1)
                if not chunk:
                    break
                self.add(dec.decode(chunk).replace("\r\n", "\n"))
            rc = self.proc.wait()
            if self.stop_asked or rc:
                break
        with self.lock:
            if self.text and not self.text.endswith("\n"):
                self.text += "\n"
            self.rc, self.ended = rc, time.time()
            self.state = "stopped" if self.stop_asked else ("failed" if rc else "done")

    def send(self, line):
        p = self.proc
        if self.state != "running" or p is None or p.poll() is not None:
            return False
        try:
            p.stdin.write((line + "\n").encode("utf-8"))
            p.stdin.flush()
        except (OSError, ValueError):
            return False
        self.add(line + "\n")        # echo the answer, so the record reads as a conversation
        return True

    def stop(self):
        self.stop_asked = True
        p = self.proc
        if p is not None and p.poll() is None:
            try:
                p.terminate()
            except OSError:
                pass

    def view(self, since=0):
        with self.lock:
            return {"step": self.step, "title": self.title, "state": self.state, "rc": self.rc,
                    "length": len(self.text), "text": self.text[since:], "since": since,
                    "idle": round(time.time() - self.last_output, 2),
                    "seconds": round((self.ended or time.time()) - self.started, 1)}


JOB = None
JOB_LOCK = threading.Lock()


def script(*parts):
    return os.path.join(SCRIPTS, *parts)


def plan(step, opts, settings, prefs):
    """(title, commands) for a step, or raises ValueError(message for the researcher)."""
    f, t, p, o = settings["Folder"], settings["Table"], settings["Pattern"], settings["Out"]
    rv = review_path(settings)

    def need_part_a(table_must_exist=False):
        if not f or not os.path.isdir(f):
            raise ValueError("The folder of raw transcripts is not set, or was not found. Open Settings > Folders.")
        if not t:
            raise ValueError("The anonymisation table is not set. Open Settings > Folders.")
        if table_must_exist and not os.path.exists(t):
            raise ValueError("There is no table at %s yet. Run Scan and Build first." % t)

    def need_closed(*paths):
        opened = [os.path.basename(x) for x in paths if excel_has_open(x)]
        if opened:
            raise ValueError("%s is open in Excel. Save it and close it, then run this again." % " and ".join(opened))

    def need_out():
        if not o:
            raise ValueError("The anonymised folder is not set. Open Settings > Folders.")
        if same_folder(o, f) or inside_folder(o, f):
            raise ValueError("The anonymised folder must be separate from the raw transcripts folder. Open Settings > Folders.")

    def need_anon():
        need_out()
        if not os.path.isdir(o):
            raise ValueError("There is no folder %s yet. Run Apply first." % o)

    def config(name):
        path = os.path.join(ROOT, CONFIGS[name])
        if not os.path.exists(path):
            raise ValueError("The settings file %s is missing from %s." % (CONFIGS[name], ROOT))
        return path

    scan = ("Scan", [script("anon_table.py"), "scan", f, "--table", t, "--review", rv, "--pattern", p])
    build = ("Build", [script("anon_table.py"), "build", "--table", t, "--review", rv])
    apply_ = ("Apply", [script("anonymise_vtt.py"), f, "--table", t, "--out", o, "--pattern", p])
    spark = [script("spark", "spark.py")]
    spark_cfg = ["--config", os.path.join(ROOT, CONFIGS["spark"])] if os.path.exists(os.path.join(ROOT, CONFIGS["spark"])) else []

    if step == "scan":
        need_part_a()
        need_closed(rv, t)
        return "Scan: list speakers and candidate identifiers", [scan]
    if step == "build":
        need_part_a()
        if not os.path.exists(rv):
            raise ValueError("There is no review workbook at %s. Run Scan first." % rv)
        need_closed(rv, t)
        return "Build: copy your decisions into the table", [build]
    if step == "apply":
        need_part_a(table_must_exist=True)
        need_out()
        need_closed(t)
        return "Apply: write the anonymised transcripts", [apply_]
    if step == "parta":
        need_part_a()
        if not os.path.exists(rv):
            raise ValueError("There is no review workbook at %s. Run Scan first." % rv)
        need_out()
        need_closed(rv, t)
        return "Build, Scan again, then Apply", [build, scan, apply_]
    if step == "handover":
        need_anon()
        cmd = [script("handover.py"), o]
        if f and os.path.isdir(f):
            cmd += ["--transcripts", f] + (["--table", t] if t else [])
        cmd += ["--claude-project", prefs["claude_project"]]
        return "Hand over: what is waiting for an AI", [("What is waiting", cmd), ("Ready for Spark", spark + ["prepare", o] + spark_cfg)]
    if step == "spark_run":
        need_anon()
        return "Spark route: naturalise, add to the project, code", [("Spark route", spark + ["run", o] + spark_cfg)]
    if step == "spark_dataset":
        need_anon()
        return "Update Spark's dataset of coded examples", [("Spark dataset", spark + ["dataset", o] + spark_cfg)]
    if step == "updateweb":
        cmd = [script("web", "update_web.py"), "--config", config("update_web")] + (["--check"] if opts.get("check") else [])
        return ("Update web, check only: what would change" if opts.get("check")
                else "Update web: identifiable project, local site, recordings"), [("Update web", cmd)]
    if step == "nvivo":
        cmd = [script("nvivo", "build_nvivo.py"), "--config", config("build_nvivo")]
        if opts.get("edition") == "anonymised":
            cmd += ["--edition", "anonymised"]
        if opts.get("check"):
            cmd += ["--check"]
        label = "anonymised edition" if opts.get("edition") == "anonymised" else "identifiable edition"
        return ("Build NVivo, check only, %s" % label if opts.get("check") else "Build NVivo: %s" % label), [("Build NVivo", cmd)]
    raise ValueError("Unknown step.")


# --------------------------------------------------------------------------
# things that only work on Windows: the folder and file pickers, opening things
# --------------------------------------------------------------------------
def powershell(command, timeout=600):
    p = subprocess.run(["powershell.exe", "-NoProfile", "-STA", "-Command", command], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=timeout, creationflags=NO_WINDOW)
    return p.stdout.decode("utf-8", "replace").strip()


def browse(kind, start, title):
    if not WINDOWS:
        raise ValueError("The picker works on Windows only. Type or paste the path.")
    q = lambda s: (s or "").replace("'", "''")
    pre = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms | Out-Null; "
           "$top = New-Object System.Windows.Forms.Form -Property @{TopMost = $true; ShowInTaskbar = $false; "
           "WindowState = 'Minimized'}; ")
    if kind == "file":
        cmd = pre + ("$d = New-Object System.Windows.Forms.OpenFileDialog; $d.Title = '%s'; "
                     "$d.Filter = 'Excel workbook (*.xlsx)|*.xlsx'; $d.CheckFileExists = $false; $d.FileName = '%s'; "
                     "if ('%s' -and (Test-Path -LiteralPath '%s')) { $d.InitialDirectory = '%s' }; "
                     "if ($d.ShowDialog($top) -eq 'OK') { $d.FileName }") % (q(title), TABLE_NAME, q(start), q(start), q(start))
    else:
        cmd = pre + ("$d = New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description = '%s'; "
                     "$d.ShowNewFolderButton = $true; if ('%s' -and (Test-Path -LiteralPath '%s')) { $d.SelectedPath = '%s' }; "
                     "if ($d.ShowDialog($top) -eq 'OK') { $d.SelectedPath }") % (q(title), q(start), q(start), q(start))
    return powershell(cmd)


def open_target(what, settings):
    """Open one of a fixed list of things. The page cannot ask for an arbitrary path."""
    web = read_json(os.path.join(ROOT, CONFIGS["update_web"])) or {}
    nv = read_json(os.path.join(ROOT, CONFIGS["build_nvivo"])) or {}
    t = settings["Table"]
    targets = {
        "review": review_path(settings), "table": t,
        "table_check": os.path.join(os.path.dirname(t), "audit", "table_check.md") if t else "",
        "transcripts": settings["Folder"], "anonymised": settings["Out"],
        "spark_work": os.path.join(settings["Out"], "_spark") if settings["Out"] else "",
        "review_notes": os.path.join(settings["Out"], "_review") if settings["Out"] else "",
        "site": os.path.join(web.get("web") or "", "index.html") if web.get("web") else "",
        "site_folder": web.get("web") or "",
        "nvivo_out": nv.get("output_folder") or "",
        "readme": os.path.join(ROOT, "README.txt"), "routines": ROOT,
    }
    path = targets.get(what)
    if not path:
        raise ValueError("That is not something this page can open.")
    if not os.path.exists(path):
        raise ValueError("Not found: %s" % path)
    if not WINDOWS:
        raise ValueError("Opening files works on Windows only. It is at: %s" % path)
    os.startfile(path)
    return path


STATIC = {"/favicon.ico": ("icon.ico", "image/x-icon"), "/icon.svg": ("icon.svg", "image/svg+xml"),
          "/icon-192.png": ("icon-192.png", "image/png"), "/icon-512.png": ("icon-512.png", "image/png")}
MANIFEST = {"name": "AnonTranscripts", "short_name": "AnonTranscripts", "start_url": "/", "scope": "/", "display": "standalone",
            "background_color": "#F1F3F7", "theme_color": "#121A2C",
            "description": "From Zoom download to anonymised transcript, site and NVivo file, on this computer only.",
            "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                      {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
                      {"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"}]}


def make_shortcut(where):
    """AnonTranscripts.lnk, with the app's icon, pointing at AnonTranscripts_UI.bat. Returns its path."""
    if not WINDOWS:
        raise ValueError("Shortcuts are made on Windows only.")
    bat, ico = os.path.join(ROOT, "AnonTranscripts_UI.bat"), os.path.join(HERE, "icon.ico")
    if not os.path.exists(bat) or not os.path.exists(ico):
        raise ValueError("AnonTranscripts_UI.bat or ui\\icon.ico is missing.")
    q = lambda s: s.replace("'", "''")
    folder = "[Environment]::GetFolderPath('Desktop')" if where == "desktop" else "'%s'" % q(ROOT)
    got = powershell(
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8; $p = Join-Path (%s) 'AnonTranscripts.lnk'; "
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($p); $s.TargetPath = '%s'; "
        "$s.WorkingDirectory = '%s'; $s.IconLocation = '%s,0'; $s.WindowStyle = 7; "
        "$s.Description = 'AnonTranscripts in the browser, on this computer only'; $s.Save(); $p"
        % (folder, q(bat), q(ROOT), q(ico)), timeout=30)
    if not got or not os.path.exists(got):
        raise ValueError("The shortcut could not be made.")
    return got


# --------------------------------------------------------------------------
# the web server
# --------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "AnonTranscriptsUI/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):       # keep the console window quiet
        pass

    def send(self, code, body, kind="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; "
                         "img-src 'self' data:; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self, api):
        host = (self.headers.get("Host") or "").lower()
        port = self.server.server_address[1]
        if host not in ("127.0.0.1:%d" % port, "localhost:%d" % port):
            return False
        return (not api) or secrets.compare_digest(self.headers.get("X-Key") or "", TOKEN)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 2000000:
            raise ValueError("Too much sent.")
        raw = self.rfile.read(n) if n else b""
        data = json.loads(raw.decode("utf-8")) if raw else {}
        if not isinstance(data, dict):
            raise ValueError("Not understood.")
        return data

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        query = dict(q.split("=", 1) for q in self.path.split("?", 1)[1].split("&") if "=" in q) if "?" in self.path else {}
        if path == "/":
            if not self.allowed(False):
                return self.send(403, "Not allowed.", "text/plain; charset=utf-8")
            with open(os.path.join(HERE, "index.html"), encoding="utf-8") as f:
                page = f.read().replace("__KEY__", TOKEN)
            return self.send(200, page, "text/html; charset=utf-8")
        if path in STATIC or path == "/manifest.webmanifest":      # the icon: nothing private, no key needed
            if not self.allowed(False):
                return self.send(403, "Not allowed.", "text/plain; charset=utf-8")
            if path == "/manifest.webmanifest":
                return self.send(200, json.dumps(MANIFEST), "application/manifest+json")
            try:
                with open(os.path.join(HERE, STATIC[path][0]), "rb") as f:
                    return self.send(200, f.read(), STATIC[path][1])
            except OSError:
                return self.send(404, "Not found.", "text/plain; charset=utf-8")
        if not path.startswith("/api/") or not self.allowed(True):
            return self.send(403, {"error": "Not allowed. Reload the page."})
        try:
            if path == "/api/state":
                return self.send(200, state())
            if path == "/api/job":
                job = JOB
                return self.send(200, {"job": job.view(int(query.get("since") or 0)) if job else None})
            if path == "/api/readme":
                with open(os.path.join(ROOT, "README.txt"), encoding="utf-8", errors="replace") as f:
                    return self.send(200, {"text": f.read()})
            return self.send(404, {"error": "Not found."})
        except Exception as err:
            return self.send(500, {"error": "%s: %s" % (type(err).__name__, err)})

    def do_POST(self):
        global JOB
        path = self.path.split("?", 1)[0]
        if not path.startswith("/api/") or not self.allowed(True):
            return self.send(403, {"error": "Not allowed. Reload the page."})
        try:
            data = self.body()
            settings, prefs = load_settings(), load_prefs()
            if path == "/api/settings/check":
                s, problems, notes = check_settings(data)
                return self.send(200, {"settings": s, "problems": problems, "notes": notes,
                                       "suggest": {"Table": default_table(s["Folder"]) if s["Folder"] else "",
                                                   "Out": default_out(s["Folder"]) if s["Folder"] else ""}})
            if path == "/api/settings":
                s, problems, notes = check_settings(data)
                if problems:
                    return self.send(200, {"ok": False, "problems": problems, "notes": notes, "settings": s})
                write_json(os.path.join(ROOT, "settings.json"), s, bom=True)
                return self.send(200, {"ok": True, "settings": s, "notes": notes})
            if path == "/api/prefs":
                p = dict(prefs)
                for k, v in data.items():
                    if k in PREFS and isinstance(v, type(PREFS[k])):
                        p[k] = v
                p["port"] = min(65000, max(1024, int(p["port"])))
                p["claude_project"] = (p["claude_project"] or "").strip()[:80] or PREFS["claude_project"]
                write_json(PREFS_PATH, p)
                return self.send(200, {"ok": True, "prefs": p})
            if path == "/api/config":
                name, value = data.get("name"), data.get("value")
                if name not in CONFIGS or not isinstance(value, dict):
                    raise ValueError("That settings file is not one this page edits.")
                target = os.path.join(ROOT, CONFIGS[name])
                if os.path.exists(target):
                    os.makedirs(os.path.join(ROOT, "archive"), exist_ok=True)
                    shutil.copy2(target, os.path.join(ROOT, "archive", "%s.before_ui_%s" % (
                        CONFIGS[name], datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))))
                write_json(target, value)
                return self.send(200, {"ok": True})
            if path == "/api/browse":
                got = browse(data.get("kind") or "folder", clean_path(data.get("start")), str(data.get("title") or "Choose")[:120])
                return self.send(200, {"path": got})
            if path == "/api/shortcut":
                return self.send(200, {"ok": True, "path": make_shortcut("desktop" if data.get("where") == "desktop" else "folder")})
            if path == "/api/open":
                return self.send(200, {"ok": True, "path": open_target(data.get("what"), settings)})
            if path == "/api/run":
                with JOB_LOCK:
                    if JOB is not None and JOB.state == "running":
                        raise ValueError("A step is still running: %s. Wait for it, or stop it." % JOB.title)
                    title, commands = plan(data.get("step"), data.get("options") or {}, settings, prefs)
                    JOB = Job(data.get("step"), title, commands)
                return self.send(200, {"ok": True, "title": title,
                                       "commands": [" ".join(['"%s"' % a if " " in a else a for a in c[1]]) for c in commands]})
            if path == "/api/job/input":
                ok = bool(JOB) and JOB.send(str(data.get("text") or "")[:500].replace("\n", " "))
                return self.send(200, {"ok": ok})
            if path == "/api/job/stop":
                if JOB:
                    JOB.stop()
                return self.send(200, {"ok": True})
            if path == "/api/quit":
                if JOB and JOB.state == "running":
                    raise ValueError("A step is still running. Stop it first.")
                self.send(200, {"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return None
            return self.send(404, {"error": "Not found."})
        except ValueError as err:
            return self.send(200, {"ok": False, "error": str(err)})
        except subprocess.TimeoutExpired:
            return self.send(200, {"ok": False, "error": "The picker was left open too long. Try again."})
        except Exception as err:
            return self.send(500, {"ok": False, "error": "%s: %s" % (type(err).__name__, err)})


def state():
    settings, prefs = load_settings(), load_prefs()
    job = JOB
    return {"env": environment(), "settings": settings, "prefs": prefs,
            "suggest": {"Table": default_table(settings["Folder"]) if settings["Folder"] else "",
                        "Out": default_out(settings["Folder"]) if settings["Folder"] else ""},
            "configs": {k: read_json(os.path.join(ROOT, v)) for k, v in CONFIGS.items()},
            "overview": overview(settings, prefs),
            "job": job.view(0) if job else None,
            "now": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}


def main(argv=None):
    prefs = load_prefs()
    ap = argparse.ArgumentParser(description="AnonTranscripts in the browser, on this computer only.")
    ap.add_argument("--port", type=int, default=prefs["port"])
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    httpd = None
    for port in [a.port] + list(range(a.port + 1, a.port + 20)):
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if httpd is None:
        sys.exit("No free port was found from %d to %d. Change the port in ui\\ui_settings.json." % (a.port, a.port + 19))
    httpd.daemon_threads = True
    url = "http://127.0.0.1:%d/" % httpd.server_address[1]
    print("AnonTranscripts is open in your browser at %s" % url)
    print("It runs on this computer only. Keep this window open while you use it.")
    print("To stop: choose Quit on the page, or close this window.")
    sys.stdout.flush()
    if WINDOWS and not os.path.exists(os.path.join(ROOT, "AnonTranscripts.lnk")):
        try:                                  # once: a shortcut with the icon, beside the .bat files
            make_shortcut("folder")
            print("Made AnonTranscripts.lnk in this folder: the same launcher, with the app's icon. Pin it or copy it where you like.")
        except Exception:
            pass
    if prefs["open_browser"] and not a.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if JOB and JOB.state == "running":
            JOB.stop()
        httpd.server_close()
    print("Stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
