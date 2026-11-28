#!/usr/bin/env python3
"""spark.py - the Spark route through step 4 (naturalise, add to the project, code).

    spark.py prepare    <anonymised> [--config spark.json]
    spark.py run        <anonymised> [--config spark.json]
    spark.py dataset    <anonymised> [--config spark.json]
    spark.py naturalise | code | examples | waiting   <anonymised> [--config spark.json]

Run by the researcher. It is the alternative to handing step 4 to Claude: the two jobs
that need a language model are done in the University's Spark AI, in the browser, in two
AI Studio projects ("Qualcite 1 Naturalise", "Qualcite 2 Code"). Everything else is done
here by the same scripts Claude runs. This routine never contacts Spark or any other
service: text goes to Spark and comes back through the clipboard, by your own paste and copy.

4_Handover.bat runs `prepare` every time, and `run` when you choose S (Spark) at its end.

prepare     for each new *_anon.vtt, cuts the transcript into chunk files
            (_nvivo_work\\<name>\\chunk-NN.md), brings the coded-examples files up to date if
            the coded project has changed, and says what is ready and how to use it.
run         naturalise, then code, straight through. Stopping part-way keeps what is saved;
            the next run carries on from the next chunk or section.
naturalise  the first half of `run`. For each chunk: copies it to the clipboard, waits while
            you paste it into Spark and copy the reply, reads the rows from the clipboard,
            checks them and saves rows-NN.json. Then checks the whole interview, writes
            rows.final.json and the tidied text, files it by cohort, backs up, adds it to
            both anonymised projects and cuts it into sections for coding.
code        the second half of `run`. For each section: the same to-and-fro with the coding project;
            every coding is placed on its passage before it is accepted. Then backs up,
            applies the codings under the researcher's name, and adds them to the codings file.
examples    rewrites the coded-examples files for the Spark dataset from the coded project
            (prepare and code do this themselves when it is needed).
dataset     leads you, step by step, through bringing the Spark dataset of coded examples (and,
            if codes were added, the codebook in the coding project's Instructions) up to date.
            `code` offers it when it finishes; 4_Handover.bat offers it as U while Spark is behind.
waiting     prints two numbers and nothing else: the interviews waiting for the Spark route, and
            1 if the Spark dataset is behind the examples files (0 if not).

It reads and writes the anonymised folder only. Standard library only (python-docx, if
installed, adds the Word copy of the tidied transcript). Needs Python 3.8+. Version 1.2.0.
"""
import argparse
import collections
import datetime
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
VERSION = "1.2.0"
HERE = os.path.dirname(os.path.abspath(__file__))
NS = "{urn:QDA-XML:project:1.0}"
DEFAULTS = {
    "spark_url": "https://spark.unimelb.edu.au/studio/project",
    "dataset_url": "https://spark.unimelb.edu.au/studio/dataset",
    "naturalise_project": "Qualcite 1 Naturalise",
    "code_project": "Qualcite 2 Code",
    "examples_dataset": "GenIFER coded examples",
    "coder": "Adam Taylor",
    "chunk_words": 2000,
    "section_words": 2500,
    "coded_project": "",
    "uncoded_project": "",
    "codings": "",
}
COHORT_WORD = {"PST": "pre-service teacher", "BT": "beginning teacher", "MT": "mentor teacher", "ITE": "ITE educator"}


def say(text=""):
    try:
        print(text, flush=True)
    except UnicodeEncodeError:
        print(text.encode("ascii", "replace").decode("ascii"), flush=True)


def ask(prompt):
    try:
        return input(prompt + " ").strip()
    except EOFError:
        return "q"


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, data, indent=1):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=indent, ensure_ascii=False)


def today():
    return datetime.date.today().strftime("%Y%m%d")


# --------------------------------------------------------------------------
# the clipboard (Windows). SPARK_FAKE_CLIPBOARD=<folder> is for testing only.
# --------------------------------------------------------------------------
class Clipboard:
    def __init__(self):
        self.fake = os.environ.get("SPARK_FAKE_CLIPBOARD") or ""
        self.n_in = self.n_out = 0

    def _ps(self, command):
        # no console window: this may be running under the browser version, which has none of its own
        return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def set(self, text):
        if self.fake:
            self.n_out += 1
            with open(os.path.join(self.fake, "out_%03d.txt" % self.n_out), "w", encoding="utf-8") as f:
                f.write(text)
            return True
        fd, tmp = tempfile.mkstemp(suffix=".txt")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\r\n") as f:
                f.write(text)
            p = self._ps("Set-Clipboard -Value ([IO.File]::ReadAllText('%s', [Text.Encoding]::UTF8))" % tmp.replace("'", "''"))
            return p.returncode == 0
        except OSError:
            return False
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass

    def get(self):
        if self.fake:
            self.n_in += 1
            path = os.path.join(self.fake, "in_%03d.txt" % self.n_in)
            if not os.path.exists(path):
                return ""
            with open(path, encoding="utf-8") as f:
                return f.read()
        try:
            p = self._ps("[Console]::OutputEncoding = [Text.Encoding]::UTF8; Get-Clipboard -Raw")
        except OSError:
            return ""
        return p.stdout.decode("utf-8-sig", "replace").replace("\r\n", "\n").strip("\n") if p.returncode == 0 else ""


# --------------------------------------------------------------------------
# settings, the kit scripts, the state of each interview
# --------------------------------------------------------------------------
def load_config(path, anon):
    cfg = dict(DEFAULTS)
    if path:
        saved = read_json(path)
        if saved is None:
            sys.exit("The settings file could not be read: %s" % path)
        cfg.update({k: v for k, v in saved.items() if k in DEFAULTS and v not in (None, "")})
    cfg["anon"] = os.path.abspath(anon)
    if not os.path.isdir(cfg["anon"]):
        sys.exit("Not a folder: %s" % cfg["anon"])
    coded = cfg["coded_project"]
    if not coded:
        found = sorted(glob.glob(os.path.join(cfg["anon"], "*_coded.qdpx")))
        if len(found) != 1:
            sys.exit('Name the coded anonymised project in spark.json ("coded_project"): %d files ending '
                     "_coded.qdpx are in the anonymised folder." % len(found))
        coded = os.path.basename(found[0])
    cfg["coded"] = os.path.join(cfg["anon"], coded)
    base = re.sub(r"_coded\.qdpx$", "", coded)
    cfg["uncoded"] = os.path.join(cfg["anon"], cfg["uncoded_project"] or base + ".qdpx")
    cfg["master"] = os.path.join(cfg["anon"], cfg["codings"] or base + "_codings.json")
    cfg["spark_dir"] = os.path.join(cfg["anon"], "_spark")
    return cfg


NEEDS = {"cohorts.py": 'add_parser("add")'}       # an older working copy without this is passed over


def kit(cfg, name):
    """The project's working copy first (the versions its files were made with), then this folder's."""
    for folder in (os.path.join(cfg["anon"], "_scripts"), os.path.join(HERE, "kit"),
                   os.path.join(os.path.dirname(HERE), "web", "kit")):
        path = os.path.join(folder, name)
        if not os.path.exists(path):
            continue
        if name in NEEDS:
            with open(path, encoding="utf-8") as f:
                if NEEDS[name] not in f.read():
                    continue
        return path
    sys.exit("The script %s was not found in %s\\_scripts or in this folder's scripts." % (name, cfg["anon"]))


def module(cfg, name):
    path = kit(cfg, name + ".py")
    spec = importlib.util.spec_from_file_location("spark_kit_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_kit(cfg, name, args, quiet=False):
    p = subprocess.run([sys.executable, "-B", kit(cfg, name)] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode("utf-8", "replace").replace("\r\n", "\n").rstrip()
    if out and not quiet:
        for line in out.split("\n"):
            say("    " + line)
    return p.returncode, out


def project_sources(path):
    """{source name: number of coded passages} for a .qdpx, or {} if it cannot be read."""
    try:
        with zipfile.ZipFile(path) as z:
            qde = [n for n in z.namelist() if n.lower().endswith(".qde")][0]
            tree = ET.fromstring(z.read(qde))
    except (OSError, zipfile.BadZipFile, ET.ParseError, IndexError):
        return {}
    return {s.get("name"): len(s.findall(NS + "PlainTextSelection")) for s in tree.iter(NS + "TextSource")}


def cohorts_of(cfg):
    spec = read_json(os.path.join(cfg["anon"], "cohorts.json")) or {}
    out = []
    for c in spec.get("cohorts") or []:
        if c.get("key"):
            out.append({"key": c["key"], "prefix": c.get("prefix") or c["key"] + "_", "set": c.get("set") or c["key"],
                        "folder": c.get("folder") or c.get("set") or c["key"], "label": c.get("label") or c["key"]})
    if not out:
        sys.exit("cohorts.json was not found, or lists no cohorts, in %s" % cfg["anon"])
    return out


def interviews(cfg):
    cohorts = cohorts_of(cfg)
    by_key = {c["key"]: c for c in cohorts}
    recs = (read_json(os.path.join(cfg["anon"], "_cohorts.json")) or {}).get("transcripts", {})
    coded = project_sources(cfg["coded"])
    out = []
    for path in sorted(glob.glob(os.path.join(cfg["anon"], "*_anon.vtt"))):
        name = os.path.basename(path)
        stem = os.path.splitext(name)[0]
        rec = recs.get(name) or {}
        c = by_key.get(rec.get("cohort"))
        iv = {"name": name, "stem": stem, "vtt": path, "wd": os.path.join(cfg["anon"], "_nvivo_work", stem),
              "cohort": c, "pseudonym": rec.get("pseudonym") or ""}
        if c is None or not iv["pseudonym"]:
            iv["stage"] = "nocohort"
            out.append(iv)
            continue
        iv["source"] = c["prefix"] + iv["pseudonym"].replace(" ", "_")
        iv["text"] = os.path.join(cfg["anon"], "qdpx_source", c["folder"], iv["source"] + ".txt")
        chunks = sorted(glob.glob(os.path.join(iv["wd"], "chunk-[0-9]*.md")))
        iv["chunks"] = chunks
        iv["rows_done"] = sum(1 for p in chunks if os.path.exists(rows_path(p)))
        cues = os.path.join(iv["wd"], "cues.json")
        if os.path.exists(iv["text"]):
            if iv["source"] not in coded:
                iv["stage"] = "add"
            elif not coded[iv["source"]]:
                iv["stage"] = "code"
            else:
                iv["stage"] = "done"
        elif any(os.path.exists(os.path.join(cfg["anon"], "qdpx_source", o["folder"], o["prefix"] + iv["pseudonym"].replace(" ", "_") + ".txt"))
                 for o in cohorts if o is not c):
            iv["stage"] = "moved"
        elif not chunks or not os.path.exists(cues):
            iv["stage"] = "prepare"
        elif os.path.getmtime(path) > os.path.getmtime(cues) + 2:
            iv["stage"] = "stale"            # the table was applied again after the chunks were cut
        else:
            iv["stage"] = "rows"
        out.append(iv)
    return out


def rows_path(chunk_path):
    return os.path.join(os.path.dirname(chunk_path), "rows-" + os.path.basename(chunk_path)[6:8] + ".json")


def label(iv):
    return "%s  (%s, %s)" % (iv["name"], iv["cohort"]["label"], iv["source"])


# --------------------------------------------------------------------------
# prepare
# --------------------------------------------------------------------------
def do_prepare(cfg, iv, nb):
    if iv["stage"] == "stale":
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        for p in glob.glob(os.path.join(iv["wd"], "rows-[0-9]*.json")):
            os.replace(p, p + ".stale-" + stamp)     # no longer matches rows-*.json, so it is not used
    work = os.path.join(cfg["anon"], "_nvivo_work")
    os.makedirs(work, exist_ok=True)
    keep = sys.stdout
    try:
        sys.stdout = open(os.devnull, "w")
        nb.cmd_prepare(argparse.Namespace(target=iv["vtt"], work=work, chunk_words=int(cfg["chunk_words"])))
    finally:
        sys.stdout.close()
        sys.stdout = keep
    iv["chunks"] = sorted(glob.glob(os.path.join(iv["wd"], "chunk-[0-9]*.md")))
    iv["rows_done"] = 0
    iv["made_now"] = True
    iv["stage"] = "rows"


def cmd_prepare(cfg):
    ivs = interviews(cfg)
    todo = [iv for iv in ivs if iv["stage"] in ("prepare", "stale")]
    if todo:
        nb = module(cfg, "nvivo_build")
        for iv in todo:
            was_stale = iv["stage"] == "stale"
            do_prepare(cfg, iv, nb)
            iv["was_stale"] = was_stale
    waiting = [iv for iv in ivs if iv["stage"] in ("rows", "add", "code")]
    fresh = refresh_examples(cfg)
    say("")
    say("ALTERNATIVE 2: SPARK  (the University's Spark AI, in your browser)")
    if fresh:
        say("  The coded-examples files in _spark\\ were brought up to date with the coded project (%d passages)." % fresh)
    if dataset_behind(cfg):
        say('  SPARK IS BEHIND: its dataset "%s" does not yet hold the latest coding.' % cfg["examples_dataset"])
        say("  Choose U at the end of this step to be led through updating it (about two minutes).")
        say("  Do that before coding another interview in Spark, so Spark sees the latest precedents.")
    if not waiting:
        say("  Nothing is waiting for the Spark route.")
        if any(iv["stage"] == "moved" for iv in ivs):
            say("  A changed cohort is not part of the Spark route: use Alternative 1 for that.")
        return 0
    say("  This step has made these ready in %s:" % cfg["anon"])
    for iv in waiting:
        n = len(iv["chunks"])
        if iv["stage"] == "rows":
            if iv.get("made_now"):
                what = "%d chunk file(s) cut now%s" % (n, " (the anonymised file had changed; earlier rows set aside)" if iv.get("was_stale") else "")
            elif iv["rows_done"]:
                what = "%d chunk file(s); rows saved for %d of them" % (n, iv["rows_done"])
            else:
                what = "%d chunk file(s), cut earlier" % n
            what += ", in _nvivo_work\\%s\\" % iv["stem"]
        elif iv["stage"] == "add":
            what = "already tidied; to be added to the project, then coded"
        else:
            what = "already in the project; to be coded"
        say("    %s" % label(iv))
        say("        %s" % what)
    say("  What to do:")
    say("    1. Open Spark in your browser: %s  (AI Studio > Projects)." % cfg["spark_url"])
    say("    2. Choose S at the end of this step. The routine then works through each interview:")
    say('       a. Naturalise. In Spark, open the project "%s" and start a New thread' % cfg["naturalise_project"])
    say("          (one thread per interview). The routine copies each chunk to the clipboard in turn and")
    say("          waits. Paste, send, and when the reply is complete copy the whole reply. Back in this")
    say("          window press Enter: it reads the rows from the clipboard, checks them and saves them.")
    say("          When every chunk is in, it checks the whole interview, files the tidied text by cohort,")
    say("          backs up, adds the interview to both projects and cuts it into sections for coding.")
    say('       b. Code. The same to-and-fro, in the project "%s": each section is pasted,' % cfg["code_project"])
    say("          each reply is read back and every coding is placed on its passage before it is accepted.")
    say("          It then backs up, applies the coding under the name %s and adds it to the" % cfg["coder"])
    say("          codings file.")
    say("       S at any prompt stops; what is saved is kept. Run 4_Handover.bat and choose S to carry on.")
    say("    3. Run 5_UpdateWeb.bat.")
    say("  Spark sees only what you paste, and what you paste is anonymised text. These routines send")
    say("  nothing anywhere: they use the clipboard and the anonymised folder only.")
    if any(iv["stage"] == "moved" for iv in ivs):
        say("  A changed cohort is not part of the Spark route: use Alternative 1 for that.")
    say("  Use one alternative or the other for an interview, not both.")
    return 0


# --------------------------------------------------------------------------
# reading Spark's reply
# --------------------------------------------------------------------------
def find_json(text, want):
    """The first complete JSON value of the wanted kind in the reply, and the text after it."""
    dec = json.JSONDecoder()
    for m in re.finditer(r"\[" if want == "rows" else r"\{", text):
        try:
            obj, end = dec.raw_decode(text, m.start())
        except ValueError:
            continue
        if want == "rows" and isinstance(obj, list) and obj and all(isinstance(r, dict) and "cue" in r for r in obj):
            return obj, text[end:]
        if want == "codings" and isinstance(obj, dict) and isinstance(obj.get("codings"), list):
            return obj, text[end:]
    return None, ""


def tidy_notes(text):
    return text.strip().lstrip("`").strip()


def exchange(clip, payload, what, where):
    """Copy the payload, wait, and return the clipboard's new content ('' to stop)."""
    while True:
        if not clip.set(payload):
            say("  Could not reach the clipboard. Open the file named above, copy all of it, and paste that.")
        say("  %s is on the clipboard. Paste it into %s and send it." % (what, where))
        say("  When the reply is complete, copy the whole reply, then come back here.")
        while True:
            a = ask("  Enter = read the reply from the clipboard   C = copy it again   S = stop here:").lower()
            if a in ("s", "q"):
                return ""
            if a == "c":
                break
            got = clip.get()
            if not got.strip():
                say("  The clipboard is empty or does not hold text. Copy Spark's reply and press Enter.")
                continue
            if " ".join(got.split()) == " ".join(payload.split()):
                say("  The clipboard still holds what was sent, not the reply. Copy Spark's reply and press Enter.")
                continue
            return got


# --------------------------------------------------------------------------
# naturalise
# --------------------------------------------------------------------------
def chunk_range(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"cues (\d+)-(\d+)", text.split("\n", 1)[0])
    if not m:
        sys.exit("The chunk file %s has no 'cues A-B' heading. Run 4_Handover.bat again." % path)
    return text, int(m.group(1)), int(m.group(2))


def hard_check(rows, a, b):
    out = []
    prev = None
    for i, r in enumerate(rows, 1):
        try:
            n = int(r["cue"])
        except (KeyError, TypeError, ValueError):
            return ["row %d has no whole-number cue" % i]
        if not isinstance(r.get("content"), str) or not r["content"].strip():
            out.append("row at cue %d has no content" % n)
        if n < a or n > b:
            out.append("row at cue %d is outside this chunk (cues %d to %d)" % (n, a, b))
        if prev is not None and n <= prev:
            out.append("row at cue %d does not come after cue %d" % (n, prev))
        prev = n
        r["cue"] = n
    if rows and rows[0].get("cue") != a:
        out.insert(0, "the first row starts at cue %s, not at cue %d, the first cue of the chunk" % (rows[0].get("cue"), a))
    return out


def in_chunk(messages, a, b):
    keep = []
    for m in messages:
        hit = re.search(r"cue (\d+)", m)
        if not hit or a <= int(hit.group(1)) <= b:
            keep.append(m)
    return keep


def collect_rows(cfg, iv, nb, clip):
    cues = nb.read_vtt(iv["vtt"])
    earlier = []
    where = 'the Spark project "%s" (the same thread for the whole interview)' % cfg["naturalise_project"]
    notes_dir = os.path.join(cfg["spark_dir"], "work", iv["stem"])
    for k, path in enumerate(iv["chunks"], 1):
        text, a, b = chunk_range(path)
        dest = rows_path(path)
        saved = read_json(dest)
        if isinstance(saved, list) and saved and not hard_check(saved, a, b):
            say("  chunk %d of %d: rows already saved (%d rows)" % (k, len(iv["chunks"]), len(saved)))
            earlier += saved
            continue
        say("")
        say("  chunk %d of %d: cues %d to %d  (%s)" % (k, len(iv["chunks"]), a, b, path))
        payload, what = text, "Chunk %d" % k
        while True:
            got = exchange(clip, payload, what, where)
            if not got:
                return False
            rows, rest = find_json(got, "rows")
            if rows is None:
                say("  No complete list of rows was found in what was copied. If Spark stopped part-way, ask it")
                say("  to give the chunk again; if that keeps happening, lower chunk_words in spark.json.")
                payload, what = text, "Chunk %d" % k
                continue
            errors = hard_check(rows, a, b)
            warnings = []
            if not errors:
                _, e2, w2 = nb.validate(cues[:b], earlier + rows)
                errors, warnings = in_chunk(e2, a, b), in_chunk(w2, a, b)
            say("  read %d rows: %d error(s), %d warning(s)" % (len(rows), len(errors), len(warnings)))
            for e in errors:
                say("    ERROR   " + e)
            for w in warnings:
                say("    warning " + w)
            if errors or warnings:
                fix = ("The checking script reports these problems with your rows for this chunk (cues %d to %d):\n" % (a, b)
                       + "\n".join("- " + m for m in errors + warnings)
                       + "\n\nKeep every word that was spoken and every square-bracketed marker. "
                       "Return the complete corrected JSON for the whole chunk again, then NOTES.")
                if errors:
                    a2 = ask("  F = ask Spark to fix this (copies the request)   S = stop here:").lower()
                else:
                    a2 = ask("  A = accept the rows as they are   F = ask Spark to fix this (copies the request)   S = stop here:").lower()
                if a2 in ("s", "q"):
                    return False
                if a2 != "a" or errors:
                    payload, what = fix, "The correction request"
                    continue
            write_json(dest, rows, indent=0)
            os.makedirs(notes_dir, exist_ok=True)
            with open(os.path.join(notes_dir, "notes-%02d.txt" % k), "w", encoding="utf-8", newline="\n") as f:
                f.write("Spark's notes on chunk %d of %s (cues %d to %d)\n\n%s\n" % (k, iv["name"], a, b, tidy_notes(rest)))
            say("  saved %s" % os.path.basename(dest))
            earlier += rows
            break
    return True


def finish_rows(cfg, iv, nb):
    cues = nb.read_vtt(iv["vtt"])
    rows, files = nb.load_rows(iv["wd"])
    built, errors, warnings = nb.validate(cues, rows)
    say("  whole interview: %d cues -> %d rows; %d error(s), %d warning(s)" % (len(cues), len(built) or len(rows), len(errors), len(warnings)))
    for e in errors:
        say("    ERROR   " + e)
    if errors:
        say("  The rows do not pass. Nothing was written. Set the rows file of the chunk concerned aside")
        say("  (rename it) and run this again to redo that chunk.")
        return False
    write_json(os.path.join(iv["wd"], "rows.final.json"),
               {"source": os.path.abspath(iv["vtt"]), "mechanical": False,
                "rows": [{"cue": r["cue"], "last": r["last"], "time": r["time"]} for r in built]}, indent=0)
    out = os.path.join(cfg["anon"], "nvivo")
    nb.write_corpus(os.path.join(out, "txt", iv["stem"] + ".txt"), built,
                    nb.make_strip(argparse.Namespace(strip="", keep_all=False)))
    try:
        nb.write_docx(os.path.join(out, iv["stem"] + "_NVivo.docx"), built)
    except (SystemExit, Exception):
        say("  (the Word copy of the tidied transcript was not written: python-docx is not installed. Nothing here needs it.)")
    rc, _ = run_kit(cfg, "rows_tool.py", ["source", iv["wd"]])
    if rc:
        return False
    rc, _ = run_kit(cfg, "cohorts.py", ["place", os.path.join(iv["wd"], "source.txt"), "--cohort", iv["cohort"]["key"],
                                       "--pseudonym", iv["pseudonym"], "--root", os.path.join(cfg["anon"], "qdpx_source"),
                                       "--cohorts", os.path.join(cfg["anon"], "cohorts.json")])
    if rc:
        return False
    iv["n_rows"] = len(built)
    return os.path.exists(iv["text"])


def backup(cfg, tag, iv, paths):
    root = os.path.join(cfg["anon"], "~archive")
    name = "%s_%s_%s" % (tag, iv["pseudonym"].replace(" ", "_"), today())
    dest, n = os.path.join(root, name), 1
    while os.path.exists(dest):
        n += 1
        dest = os.path.join(root, "%s_%d" % (name, n))
    os.makedirs(dest)
    for p in paths:
        if os.path.exists(p):
            shutil.copy2(p, dest)
    say("  backed up to ~archive\\%s" % os.path.basename(dest))


def add_to_projects(cfg, iv):
    projects = [p for p in (cfg["coded"], cfg["uncoded"]) if os.path.exists(p)]
    backup(cfg, "pre_add", iv, projects + [cfg["master"], os.path.join(cfg["anon"], "README_AI.md")])
    cj = os.path.join(cfg["anon"], "cohorts.json")
    for p in projects:
        rc, _ = run_kit(cfg, "cohorts.py", ["sets", p, "--cohorts", cj], quiet=True)
        if rc:
            say("  The cohort Sets of %s could not be checked. Nothing was added." % os.path.basename(p))
            return False
    args = ["add", iv["text"], "--cohorts", cj]
    for p in projects:
        args += ["--project", p]
    rc, _ = run_kit(cfg, "cohorts.py", args)
    return rc == 0


def sections_dir(cfg, iv):
    return os.path.join(cfg["spark_dir"], "work", iv["source"])


def make_sections(cfg, iv, ac):
    proj = ac.Qdpx(cfg["coded"])
    src = next((s for s in proj.sources() if s.get("name") == iv["source"]), None)
    if src is None:
        sys.exit("%s is not in %s." % (iv["source"], os.path.basename(cfg["coded"])))
    text = proj.text(src)
    turns = ac.parse_turns(text)
    groups, cur, words = [], [], 0
    for t in turns:
        w = len(text[t["body"]:t["end"]].split())
        if cur and words + w > int(cfg["section_words"]):
            groups.append(cur)
            cur, words = [], 0
        cur.append(t)
        words += w
    if cur:
        groups.append(cur)
    d = sections_dir(cfg, iv)
    os.makedirs(d, exist_ok=True)
    index = []
    for k, g in enumerate(groups, 1):
        body = "".join("#%d %s %s %s: %s\n\n" % (t["n"], t["ts"], "R" if t["researcher"] else "P", t["speaker"],
                                               text[t["body"]:t["end"]]) for t in g)
        with open(os.path.join(d, "section-%02d.md" % k), "w", encoding="utf-8", newline="\n") as f:
            f.write("SOURCE %s\nSection %d of %d of this interview: turns #%d to #%d.\n"
                    "Each line: #turn  time  P (participant) or R (researcher)  speaker: what was said\n\n%s"
                    % (iv["source"], k, len(groups), g[0]["n"], g[-1]["n"], body))
        index.append({"n": k, "first": g[0]["n"], "last": g[-1]["n"]})
    write_json(os.path.join(d, "sections.json"), {"source": iv["source"], "turns": len(turns), "sections": index})
    return index


def cmd_naturalise(cfg, chained=False):
    """Returns 0 when it ran to the end (or had nothing to do), 2 when it was stopped."""
    ivs = interviews(cfg)
    todo = [iv for iv in ivs if iv["stage"] in ("prepare", "stale", "rows", "add")]
    if not todo:
        if not chained:
            say("Nothing is waiting to be naturalised or added to the project.")
        return 0
    nb, ac, clip = module(cfg, "nvivo_build"), module(cfg, "auto_code"), Clipboard()
    say("")
    say("NATURALISE   Spark: %s   project: %s" % (cfg["spark_url"], cfg["naturalise_project"]))
    done, stopped = 0, False
    for iv in todo:
        say("")
        say("== %s ==" % label(iv))
        if len(todo) > 1 and ask("Do this interview now? Enter = yes   N = skip it   Q = stop:").lower() in ("n", "q", "s"):
            continue
        if iv["stage"] in ("prepare", "stale"):
            do_prepare(cfg, iv, nb)
            say("  cut into %d chunk file(s)" % len(iv["chunks"]))
        if iv["stage"] == "rows":
            say("  In Spark, start a New thread in the project for this interview.")
            if not collect_rows(cfg, iv, nb, clip):
                say("  Stopped. What has been saved is kept: 4_Handover.bat, then S, carries on from the next chunk.")
                stopped = True
                break
            if not finish_rows(cfg, iv, nb):
                stopped = True
                break
            say("  tidied text filed: qdpx_source\\%s\\%s.txt" % (iv["cohort"]["folder"], iv["source"]))
        if not add_to_projects(cfg, iv):
            say("  The interview was NOT added to the project. The lines above say why.")
            stopped = True
            break
        index = make_sections(cfg, iv, ac)
        say("  cut into %d section(s) for coding: _spark\\work\\%s\\" % (len(index), iv["source"]))
        record(cfg, {"step": "naturalise", "source": iv["source"], "chunks": len(iv["chunks"]),
                     "rows": iv.get("n_rows"), "sections": len(index)})
        done += 1
    say("")
    if done:
        say("Spark's notes on each chunk (possible missed identifiers, corrections) are in _spark\\work\\<transcript>\\notes-NN.txt.")
        say("A missed identifier is fixed in the table, not here: enter it, then 2_Build.bat and 3_Apply.bat.")
    return 2 if stopped else 0


# --------------------------------------------------------------------------
# code
# --------------------------------------------------------------------------
def check_codings(ac, text, turns, sec, obj, source, known):
    new = {}
    for e in obj.get("codebook") or []:
        if isinstance(e, dict) and e.get("code") and e["code"] not in known:
            new[e["code"]] = (e.get("description") or "").strip()
    times = {t["ts"] for t in turns if sec["first"] <= t["n"] <= sec["last"]}
    good, bad = [], []
    for c in obj.get("codings") or []:
        if not isinstance(c, dict):
            bad.append(({}, "not a coding"))
            continue
        c["source"] = source
        c["t"] = str(c.get("t", ""))[:8]
        c.pop("n", None)
        why = ""
        codes = c.get("codes")
        if c["t"] not in times:
            why = "there is no turn at %s in this section" % (c["t"] or "(no time)")
        elif not isinstance(codes, list) or not codes:
            why = "it names no code"
        else:
            unknown = [x for x in codes if x not in known and x not in new]
            if unknown:
                why = "not in the codebook: %s" % "; ".join(str(x) for x in unknown)
            else:
                try:
                    ac.locate(text, turns, c)
                except ValueError as err:
                    why = str(err)
        if why:
            bad.append((c, why))
        else:
            good.append(c)
    return good, bad, new


def collect_codings(cfg, iv, ac, clip):
    d = sections_dir(cfg, iv)
    idx = read_json(os.path.join(d, "sections.json"))
    proj = ac.Qdpx(cfg["coded"])
    src = next(s for s in proj.sources() if s.get("name") == iv["source"])
    text = proj.text(src)
    turns = ac.parse_turns(text)
    if not idx or idx.get("turns") != len(turns):
        idx = {"sections": make_sections(cfg, iv, ac)}
    known = set(proj.code_paths()[1])
    where = 'the Spark project "%s" (the same thread for the whole interview)' % cfg["code_project"]
    total = len(idx["sections"])
    for sec in idx["sections"]:
        k = sec["n"]
        dest = os.path.join(d, "codings-%02d.json" % k)
        if isinstance(read_json(dest), dict):
            say("  section %d of %d: codings already saved" % (k, total))
            continue
        path = os.path.join(d, "section-%02d.md" % k)
        with open(path, encoding="utf-8") as f:
            payload0 = f.read()
        say("")
        say("  section %d of %d: turns #%d to #%d  (%s)" % (k, total, sec["first"], sec["last"], path))
        payload, what = payload0, "Section %d" % k
        while True:
            got = exchange(clip, payload, what, where)
            if not got:
                return False
            obj, rest = find_json(got, "codings")
            if obj is None:
                say("  No complete set of codings was found in what was copied. If Spark stopped part-way, ask it")
                say("  to give the section again; if that keeps happening, lower section_words in spark.json and")
                say("  set the section files of this interview aside.")
                payload, what = payload0, "Section %d" % k
                continue
            good, bad, new = check_codings(ac, text, turns, sec, obj, iv["source"], known)
            say("  read %d codings: %d placed, %d not placed, %d new code(s) proposed" % (len(good) + len(bad), len(good), len(bad), len(new)))
            for c, why in bad:
                say("    NOT PLACED  %s  %s" % (c.get("t", ""), why))
            if bad:
                fix = ("The checking script could not place these codings:\n"
                       + "\n".join('- t %s, from "%s": %s' % (c.get("t", ""), str(c.get("quote") or c.get("from") or "")[:60], why) for c, why in bad)
                       + '\n\n"from" and "to" (or "quote") must be copied character for character from one participant turn of this '
                       'section, "t" must be that turn\'s time, and every code must be an existing code path or be listed in '
                       '"codebook". Return the complete corrected JSON for this section again, then NOTES.')
                a2 = ask("  F = ask Spark to fix them (copies the request)   D = drop the ones not placed and go on   S = stop here:").lower()
                if a2 in ("s", "q"):
                    return False
                if a2 != "d":
                    payload, what = fix, "The correction request"
                    continue
            elif not good and ask("  Spark coded nothing in this section. Enter = accept that   R = ask again:").lower() == "r":
                payload, what = payload0, "Section %d" % k
                continue
            used = {x for c in good for x in c["codes"]}
            write_json(dest, {"codebook": [{"code": c, "description": dsc} for c, dsc in new.items() if c in used],
                              "codings": good, "notes": tidy_notes(rest)})
            say("  saved %s" % os.path.basename(dest))
            break
    return True


def cmd_code(cfg, chained=False):
    ivs = interviews(cfg)
    todo = [iv for iv in ivs if iv["stage"] == "code"]
    if not todo:
        say("Nothing is waiting to be coded.")
        if any(iv["stage"] in ("prepare", "stale", "rows", "add") for iv in ivs):
            say("An interview is not yet in the project: it has to be naturalised first.")
        return 0
    ac, clip = module(cfg, "auto_code"), Clipboard()
    say("")
    say("CODE   Spark: %s   project: %s" % (cfg["spark_url"], cfg["code_project"]))
    done = 0
    for iv in todo:
        say("")
        say("== %s ==" % label(iv))
        if len(todo) > 1 and ask("Do this interview now? Enter = yes   N = skip it   Q = stop:").lower() in ("n", "q", "s"):
            continue
        say("  In Spark, start a New thread in the project for this interview.")
        if not collect_codings(cfg, iv, ac, clip):
            say("  Stopped. What has been saved is kept: 4_Handover.bat, then S, carries on from the next section.")
            break
        d = sections_dir(cfg, iv)
        codebook, codings, notes = collections.OrderedDict(), [], []
        for p in sorted(glob.glob(os.path.join(d, "codings-[0-9]*.json"))):
            part = read_json(p) or {}
            for e in part.get("codebook") or []:
                codebook.setdefault(e["code"], e.get("description") or "")
            codings += part.get("codings") or []
            if part.get("notes"):
                notes.append("%s\n%s" % (os.path.basename(p), part["notes"]))
        if not codings:
            say("  No codings were accepted for this interview. Nothing was applied.")
            break
        if codebook:
            say("")
            say("  Spark proposes %d new code(s):" % len(codebook))
            names = list(codebook)
            for i, c in enumerate(names, 1):
                say("    %d  %s" % (i, c))
                say("       %s" % (codebook[c] or "(no description given)"))
            a = ask("  Enter = keep them all   N = keep none   or the numbers to drop (for example 2 3):").lower()
            drop = set(names) if a == "n" else {names[int(x) - 1] for x in re.findall(r"\d+", a) if 0 < int(x) <= len(names)}
            if drop:
                for c in codings:
                    c["codes"] = [x for x in c["codes"] if x not in drop]
                before = len(codings)
                codings = [c for c in codings if c["codes"]]
                for c in drop:
                    del codebook[c]
                say("  dropped %d code(s); %d coding(s) that used nothing else went with them" % (len(drop), before - len(codings)))
        spec = {"codebook": [{"code": c, "description": dsc} for c, dsc in codebook.items()], "codings": codings}
        own = "%s_%s_%s.json" % (os.path.splitext(cfg["master"])[0], today(), iv["pseudonym"].replace(" ", "_"))
        n = 1
        while os.path.exists(own):
            n += 1
            own = "%s_%s_%s_%d.json" % (os.path.splitext(cfg["master"])[0], today(), iv["pseudonym"].replace(" ", "_"), n)
        write_json(own, spec)
        backup(cfg, "pre_code", iv, [cfg["coded"], cfg["master"]])
        tmp = cfg["coded"] + ".new.qdpx"
        rc, out = run_kit(cfg, "auto_code.py", ["apply", cfg["coded"], own, tmp, "--user", cfg["coder"]], quiet=True)
        for line in out.split("\n"):
            if line.startswith(("[ok]", "[fail]", "[warn]")):
                say("    " + line)
        if rc or not os.path.exists(tmp):
            say("  The coding was NOT applied: the project is unchanged. The codings are in %s." % os.path.basename(own))
            break
        os.replace(tmp, cfg["coded"])
        master = read_json(cfg["master"], {"codebook": [], "codings": []})
        have = {e.get("code") for e in master.get("codebook", [])}
        master.setdefault("codebook", []).extend(e for e in spec["codebook"] if e["code"] not in have)
        master.setdefault("codings", []).extend(codings)
        write_json(cfg["master"], master)
        if notes:
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "coding_notes.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("Spark's notes on the coding of %s\n\n%s\n" % (iv["source"], "\n\n".join(notes)))
        passages = project_sources(cfg["coded"]).get(iv["source"], 0)
        say("  %s: %d passages coded, %d codings, %d new code(s). Its own file: %s"
            % (iv["source"], passages, sum(len(c["codes"]) for c in codings), len(codebook), os.path.basename(own)))
        record(cfg, {"step": "code", "source": iv["source"], "passages": passages,
                     "codings": sum(len(c["codes"]) for c in codings), "new_codes": list(codebook),
                     "codings_file": os.path.basename(own)})
        done += 1
    say("")
    if done:
        say("This is a first-pass coding by an AI, recorded under the name %s: review it." % cfg["coder"])
        say("Spark's own notes on the coding are in _spark\\work\\<source>\\coding_notes.txt.")
        refresh_examples(cfg)
        if dataset_behind(cfg):
            say("")
            say('Spark\'s dataset "%s" does not yet hold this coding.' % cfg["examples_dataset"])
            if ask("Enter = lead me through updating it now (about two minutes)   L = later:").lower() not in ("l", "q", "s", "n"):
                cmd_dataset(cfg)
            else:
                say("Later: run 4_Handover.bat and choose U. Do it before coding another interview in Spark.")
        say("")
        say("NEXT: 5_UpdateWeb.bat")
    return 0


def cmd_run(cfg):
    """Naturalise, then code, straight through. This is what S at the end of 4_Handover.bat runs."""
    if cmd_naturalise(cfg, chained=True) == 2:
        return 0
    return cmd_code(cfg, chained=True)


def cmd_waiting(cfg):
    print("%d %d" % (sum(1 for iv in interviews(cfg) if iv["stage"] in ("prepare", "stale", "rows", "add", "code")),
                     1 if dataset_behind(cfg) else 0))
    return 0


# --------------------------------------------------------------------------
# the Spark dataset: is it behind, and the guided update
# --------------------------------------------------------------------------
def example_files(cfg):
    return sorted(glob.glob(os.path.join(cfg["spark_dir"], "dataset_coded_examples_*.txt")))


def codebook_lines(cfg):
    try:
        with open(os.path.join(cfg["spark_dir"], "codebook.txt"), encoding="utf-8") as f:
            return [l.rstrip("\n") for l in f if l.strip()]
    except OSError:
        return []


def dataset_behind(cfg):
    """True when the examples files are newer than the last upload you confirmed (dataset_uploaded.json)."""
    files = example_files(cfg)
    if not files:
        return False
    mark = read_json(os.path.join(cfg["spark_dir"], "dataset_uploaded.json")) or {}
    try:
        return max(os.path.getmtime(p) for p in files) > float(mark.get("files_mtime", 0)) + 2
    except (OSError, TypeError, ValueError):
        return True


def pause(text="  Enter when that is done   S = stop here:"):
    return ask(text).lower() not in ("s", "q")


def cmd_dataset(cfg):
    refresh_examples(cfg)
    files = example_files(cfg)
    if not files:
        say("There are no coded-examples files in %s yet." % cfg["spark_dir"])
        return 0
    mark = read_json(os.path.join(cfg["spark_dir"], "dataset_uploaded.json")) or {}
    lines = codebook_lines(cfg)
    codes_changed = bool(lines) and mark.get("codebook") != lines
    total = 5 if codes_changed else 4
    say("")
    say('UPDATE SPARK\'S DATASET "%s"   (%d steps; S at any prompt stops)' % (cfg["examples_dataset"], total))
    if not dataset_behind(cfg) and not codes_changed:
        say("  Spark is already up to date with the examples files. Nothing to do.")
        return 0
    say("")
    say("  Step 1 of %d. The new files are ready. There are %d, in:" % (total, len(files)))
    say("      %s" % cfg["spark_dir"])
    for p in files:
        say("        %s" % os.path.basename(p))
    a = ask("  Enter = go on   O = open that folder and Spark's Datasets page for me   S = stop here:").lower()
    if a in ("s", "q"):
        return 0
    if a == "o":
        try:
            os.startfile(cfg["spark_dir"])
        except (AttributeError, OSError):
            say("  (the folder could not be opened from here; open it in Explorer)")
        try:
            import webbrowser
            webbrowser.open(cfg["dataset_url"])
        except Exception:
            say("  (the browser could not be opened from here)")
    say("")
    say("  Step 2 of %d. In Spark: AI Studio > Datasets (%s)." % (total, cfg["dataset_url"]))
    say('      Open the dataset "%s", then Data files on the left.' % cfg["examples_dataset"])
    if not pause():
        return 0
    say("")
    say("  Step 3 of %d. Remove the old files: tick every file in the list (there should be %d) and delete them." % (total, len(files)))
    say("      If you skip this, Spark keeps old and new copies and retrieves each example twice.")
    if not pause("  Enter when the list is empty   S = stop here:"):
        return 0
    say("")
    say("  Step 4 of %d. Upload the new files: Select files, go to the folder in step 1, select all %d" % (total, len(files)))
    say("      dataset_coded_examples_*.txt files (not codebook.txt, not the Instructions files), Open.")
    say("      STAY ON THE PAGE until every file shows READY (about a minute). Leaving early loses the upload.")
    if not pause("  Enter when all %d show READY   S = stop here (Spark stays marked as behind):" % len(files)):
        return 0
    mark = {"when": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "files_mtime": max(os.path.getmtime(p) for p in files), "files": len(files), "codebook": mark.get("codebook")}
    write_json(os.path.join(cfg["spark_dir"], "dataset_uploaded.json"), mark)
    say("  Noted: the dataset is up to date.")
    if codes_changed:
        head = 'EXISTING CODEBOOK (%d codes; "Parent > Child: definition")' % len(lines)
        say("")
        say("  Step 5 of 5. The codebook has changed since Spark's coding project was last given it (%d codes now)." % len(lines))
        say('      In Spark: AI Studio > Projects > "%s" > Project configuration (bottom left) > Instructions.' % cfg["code_project"])
        say("      Scroll to the line that begins EXISTING CODEBOOK, near the end. Select from the start of that")
        say("      line to the very end of the Instructions, and paste over it. Then save (Update).")
        if Clipboard().set(head + "\n" + "\n".join(lines) + "\n"):
            say("      The new heading line and the whole codebook list are on the clipboard now.")
        else:
            say("      The clipboard could not be reached: copy the list from _spark\\codebook.txt, and change the number in the heading.")
        if not pause("  Enter when the Instructions are saved   S = stop here (the codebook stays marked as behind):"):
            return 0
        mark["codebook"] = lines
        write_json(os.path.join(cfg["spark_dir"], "dataset_uploaded.json"), mark)
        say("  Noted: the coding project's codebook is up to date.")
    say("")
    say("Spark is up to date with the coded project.")
    return 0


def record(cfg, entry):
    """A numbers-and-names record of what the Spark route did, for the next AI session to read."""
    entry = dict({"routine": "spark.py", "version": VERSION,
                  "when": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}, **entry)
    try:
        os.makedirs(cfg["spark_dir"], exist_ok=True)
        write_json(os.path.join(cfg["spark_dir"], "last_run.json"), entry)
        with open(os.path.join(cfg["spark_dir"], "history.jsonl"), "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


# --------------------------------------------------------------------------
# examples: the coded passages, as files for the Spark dataset
# --------------------------------------------------------------------------
def refresh_examples(cfg):
    """Rewrite the examples files if the coded project is newer than they are. Returns the number of passages, or 0."""
    files = glob.glob(os.path.join(cfg["spark_dir"], "dataset_coded_examples_*.txt"))
    try:
        if files and min(os.path.getmtime(p) for p in files) >= os.path.getmtime(cfg["coded"]):
            return 0
        return cmd_examples(cfg, quiet=True)
    except (OSError, zipfile.BadZipFile, ET.ParseError, IndexError):
        return 0


def cmd_examples(cfg, quiet=False):
    with zipfile.ZipFile(cfg["coded"]) as z:
        qde = [n for n in z.namelist() if n.lower().endswith(".qde")][0]
        root = ET.fromstring(z.read(qde))
        path, desc = {}, collections.OrderedDict()

        def walk(c, p):
            pp = p + [c.get("name")]
            k = " > ".join(pp)
            path[c.get("guid")] = k
            d = c.find(NS + "Description")
            desc[k] = (d.text or "").strip() if d is not None else ""
            for x in c.findall(NS + "Code"):
                walk(x, pp)
        book = root.find(NS + "CodeBook")
        for c in (book.find(NS + "Codes") if book is not None else []):
            walk(c, [])
        ex, n = collections.defaultdict(list), 0
        for s in root.iter(NS + "TextSource"):
            try:
                txt = z.read("Sources/" + s.get("plainTextPath").split("//")[1]).decode("utf-8-sig")
            except (KeyError, AttributeError, IndexError):
                continue
            for sel in s.findall(NS + "PlainTextSelection"):
                p = " ".join(txt[int(sel.get("startPosition")):int(sel.get("endPosition"))].split())
                d = sel.find(NS + "Description")
                note = (d.text or "").strip() if d is not None and d.text else ""
                codes = [path.get(c.find(NS + "CodeRef").get("targetGUID"), "") for c in sel.findall(NS + "Coding")]
                n += 1
                for c in codes:
                    ex[c].append((s.get("name"), p, note, codes))
    tops = collections.OrderedDict()
    for k in desc:
        tops.setdefault(k.split(" > ")[0], []).append(k)
    os.makedirs(cfg["spark_dir"], exist_ok=True)
    for top, keys in tops.items():
        out = ["GenIFER coded examples: %s" % top, "",
               "Each block below is one passage already coded in the GenIFER interview project, with the code, the "
               "code's definition, the speaker's cohort, the passage and the coder's note. Use these as precedents "
               "for how each code has been applied.", ""]
        for k in keys:
            for name, p, note, codes in ex.get(k, []):
                out += ["=== CODED EXAMPLE ===", "CODE: %s" % k, "DEFINITION: %s" % desc[k],
                        "COHORT: %s (source %s)" % (COHORT_WORD.get(name.split("_")[0], "participant"), name),
                        "PASSAGE: %s" % p]
                if len(codes) > 1:
                    out.append("ALSO CODED AT: %s" % "; ".join(c for c in codes if c != k))
                if note:
                    out.append("NOTE: %s" % note)
                out.append("")
        fn = os.path.join(cfg["spark_dir"], "dataset_coded_examples_%s.txt" % re.sub(r"[^A-Za-z]+", "_", top).strip("_"))
        with open(fn, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out))
        if not quiet:
            say("  %s  (%d examples)" % (os.path.basename(fn), sum(len(ex.get(k, [])) for k in keys)))
    with open(os.path.join(cfg["spark_dir"], "codebook.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join("- %s: %s" % (k, v) for k, v in desc.items()))
    if quiet:
        return n
    say("%d coded passages, %d codes, written to %s" % (n, len(desc), cfg["spark_dir"]))
    say("To give them to Spark, run 4_Handover.bat and choose U: it leads you through it.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="The Spark route through step 4.")
    ap.add_argument("command", choices=["prepare", "run", "dataset", "naturalise", "code", "examples", "waiting"])
    ap.add_argument("anonymised", help="the anonymised folder (where 3_Apply.bat writes the *_anon.vtt files)")
    ap.add_argument("--config", default="")
    a = ap.parse_args(argv)
    cfg = load_config(a.config, a.anonymised)
    return {"prepare": cmd_prepare, "run": cmd_run, "naturalise": cmd_naturalise, "code": cmd_code,
            "examples": cmd_examples, "waiting": cmd_waiting, "dataset": cmd_dataset}[a.command](cfg) or 0


if __name__ == "__main__":
    sys.exit(main())
