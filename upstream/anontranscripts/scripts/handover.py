#!/usr/bin/env python3
"""handover.py - STEP 4: what is waiting for an AI, and what to ask Claude for, after Apply and before the web update.

    handover.py <anonymised folder> [--transcripts <raw folder> --table <table.xlsx>]
                [--prompt-only] [--claude-project "Strong Beginnings"]

Looks only in the anonymised folder (the one folder an AI session may be connected to)
and works out what is waiting there for Claude:

  new             an *_anon.vtt whose tidied text is not yet in qdpx_source\\<cohort folder>\\,
                  or is there but not yet in the coded project, or is in it with no coding
  changed cohort  a tidied text filed under one cohort while _cohorts.json now gives another
                  (the Cohort cell was changed in the table and Apply was run again)
  no cohort       an *_anon.vtt that _cohorts.json does not list, or lists without a cohort

With --transcripts (the researcher's side only; never given by an AI) it also counts the raw
.vtt files that have NO anonymised transcript: Apply did not write them, usually because a
speaker is missing from the table. Those are reported first, since nothing can be handed
over until they are fixed. Only file names are read there.

It then prints ALTERNATIVE 1 (Claude): where to go, which folder to connect, the sentence to
give Claude and the skills Claude will use; and whether 5_UpdateWeb.bat is the next thing to run.
ALTERNATIVE 2 (the University's Spark AI) is prepared and set out straight afterwards by
scripts\\spark\\spark.py prepare, which 4_Handover.bat runs next; it then asks which you want.
--prompt-only prints just the sentence (for the clipboard).

It reads file names, cohorts.json, _cohorts.json, last_update.json and the list of
sources in the coded anonymised project. It opens no transcript and changes nothing. Standard library only. Version 1.2.0.
"""
import argparse
import glob
import json
import os
import sys
import zipfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
VERSION = "1.2.0"
DEFAULT_COHORTS = [{"key": "PST", "prefix": "PST_", "folder": "PSTs", "label": "Pre-service teachers"},
                   {"key": "BT", "prefix": "BT_", "folder": "BTs", "label": "Beginning teachers"},
                   {"key": "MT", "prefix": "MT_", "folder": "MTs", "label": "Mentor teachers"},
                   {"key": "ITE", "prefix": "ITE_", "folder": "ITE", "label": "ITE educators"}]
SAY_NEW = "Naturalise the new interviews, add them to the project and code them."
SAY_MOVED = "A cohort has changed in the anonymisation table. Sync the cohorts in the anonymised project."
SAY_BOTH = ("A cohort has changed in the anonymisation table: sync the cohorts in the anonymised project. "
            "Then naturalise the new interviews, add them to the project and code them.")


def read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def survey(folder):
    spec = read_json(os.path.join(folder, "cohorts.json")) or {}
    cohorts = []
    for c in spec.get("cohorts") or DEFAULT_COHORTS:
        key = c.get("key")
        if key:
            cohorts.append({"key": key, "prefix": c.get("prefix") or key + "_",
                            "folder": c.get("folder") or c.get("set") or key, "label": c.get("label") or key})
    by_key = {c["key"]: c for c in cohorts}
    recs = (read_json(os.path.join(folder, "_cohorts.json")) or {}).get("transcripts", {})
    root = os.path.join(folder, "qdpx_source")

    def text_of(c, pseudonym):
        return os.path.join(root, c["folder"], c["prefix"] + pseudonym.replace(" ", "_") + ".txt")

    # sources of the coded anonymised project: name -> number of coded passages
    coded_sources = None
    found = sorted(glob.glob(os.path.join(folder, "*_coded.qdpx")))
    if len(found) == 1:
        try:
            with zipfile.ZipFile(found[0]) as z:
                qde = [n for n in z.namelist() if n.lower().endswith(".qde")][0]
                tree = ET.fromstring(z.read(qde))
            q = "{urn:QDA-XML:project:1.0}"
            coded_sources = {s.get("name"): len(s.findall(q + "PlainTextSelection")) for s in tree.iter(q + "TextSource")}
        except (OSError, zipfile.BadZipFile, ET.ParseError, IndexError):
            coded_sources = None

    done, new, moved, unknown = [], [], [], []
    for path in sorted(glob.glob(os.path.join(folder, "*_anon.vtt"))):
        name = os.path.basename(path)
        rec = recs.get(name) or {}
        c = by_key.get(rec.get("cohort"))
        if c is None or not rec.get("pseudonym"):
            unknown.append(name)
            continue
        if os.path.exists(text_of(c, rec["pseudonym"])):
            source = c["prefix"] + rec["pseudonym"].replace(" ", "_")
            if coded_sources is not None and source not in coded_sources:
                new.append((name, c, "tidied, not yet in the coded project"))
            elif coded_sources is not None and not coded_sources[source]:
                new.append((name, c, "in the project, not yet coded"))
            else:
                done.append((name, c))
            continue
        was = next((o for o in cohorts if o is not c and os.path.exists(text_of(o, rec["pseudonym"]))), None)
        if was:
            moved.append((name, was, c))
        else:
            new.append((name, c, ""))
    # is the site behind the coded project?
    coded = sorted(glob.glob(os.path.join(folder, "*_coded.qdpx")))
    last = read_json(os.path.join(folder, "_web_update", "last_update.json")) or {}
    last_path = os.path.join(folder, "_web_update", "last_update.json")
    site_behind = None
    if coded:
        ran = os.path.getmtime(last_path) if os.path.exists(last_path) and last.get("mode") == "update" \
            and last.get("result") == "ok" else 0
        site_behind = max(os.path.getmtime(p) for p in coded) > ran
    return {"done": done, "new": new, "moved": moved, "unknown": unknown, "site_behind": site_behind,
            "total": len(done) + len(new) + len(moved) + len(unknown)}


def not_anonymised(transcripts, table, folder):
    """Raw .vtt files in the transcripts folder with no *_anon.vtt in the anonymised folder."""
    raw = sorted(n for n in os.listdir(transcripts) if n.lower().endswith(".vtt") and not n.lower().endswith("_anon.vtt"))
    have = {n.lower() for n in os.listdir(folder) if n.lower().endswith("_anon.vtt")}
    made = set()                                 # raw names that an existing anonymised file came from
    manifest = read_json(os.path.join(os.path.dirname(os.path.abspath(table)), "audit", "manifest.json")) if table else None
    for anon_name, info in (manifest or {}).items():
        if anon_name.lower() in have and info.get("raw"):
            made.add(os.path.basename(info["raw"].replace("\\", "/")).lower())
    out = []
    for n in raw:
        if n.lower() in made or (os.path.splitext(n)[0] + "_anon.vtt").lower() in have:
            continue
        out.append(n)
    return out


def sentence(s):
    if s["new"] and s["moved"]:
        return SAY_BOTH
    if s["moved"]:
        return SAY_MOVED
    if s["new"]:
        return SAY_NEW
    return ""


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("folder", help="the anonymised folder (where 3_Apply.bat writes the *_anon.vtt files)")
    p.add_argument("--prompt-only", action="store_true")
    p.add_argument("--claude-project", default="Strong Beginnings")
    p.add_argument("--transcripts", default="", help="the folder of raw transcripts (researcher's side only)")
    p.add_argument("--table", default="", help="the anonymisation table, to find audit\\manifest.json")
    a = p.parse_args(argv)
    folder = os.path.abspath(a.folder)
    if not os.path.isdir(folder):
        sys.exit("Not a folder: %s" % folder)
    s = survey(folder)
    say = sentence(s)
    if a.prompt_only:
        print(say)
        return 0
    print("Anonymised folder: %s" % folder)
    missing = []
    if a.transcripts and os.path.isdir(a.transcripts):
        missing = not_anonymised(a.transcripts, a.table, folder)
    if missing:
        import re
        print("")
        print("STOP: %d raw transcript(s) have NOT been anonymised. There is no *_anon.vtt for:" % len(missing))
        for n in missing:
            print("    %s" % (n if re.match(r"^GMT\d{8}-\d{6}[-_ .A-Za-z0-9]*$", n) else "(a file whose name is not a plain Zoom name)"))
        print("  3_Apply.bat did not write them, or was not run for them. The usual cause is a speaker who")
        print("  is not in the table: Apply prints NOT WRITTEN for that file. To fix it:")
        print("    1_Scan.bat    then open the review workbook, Speakers sheet, and for the new speaker")
        print("                  fill Role (participant), Participant code and Pseudonym. Save and close.")
        print("    2_Build.bat   it should ask which cohort the new transcript belongs to. If it does not")
        print("                  ask, the speaker was not added: check the Speakers sheet again.")
        print("    3_Apply.bat   it should print the file name with its cues and substitutions.")
        print("    4_Handover.bat again.")
        print("  Claude cannot see these transcripts until then, so there is nothing to hand over for them.")
        print("")
    if not s["total"]:
        print("")
        print("There are no *_anon.vtt files here. Run 1_Scan, 2_Build and 3_Apply first.")
        return 0
    print("  %d anonymised transcript(s): %d already in the project, %d new, %d with a changed cohort%s"
          % (s["total"], len(s["done"]), len(s["new"]), len(s["moved"]),
             ", %d with no cohort recorded" % len(s["unknown"]) if s["unknown"] else ""))
    for name, c, stage in s["new"]:
        print("    new             %s   (%s%s)" % (name, c["label"], "; " + stage if stage else ""))
    for name, was, c in s["moved"]:
        print("    changed cohort  %s   (%s, was %s)" % (name, c["label"], was["label"]))
    for name in s["unknown"]:
        print("    NO COHORT       %s" % name)
    print("")
    if s["unknown"]:
        print("FIRST: %d transcript(s) have no cohort recorded. Run 2_Build.bat (it asks for the cohort" % len(s["unknown"]))
        print("of a new participant; for an existing one, set the Cohort cell in the table), then")
        print("3_Apply.bat for those transcripts, then run this again.")
        print("")
    if say:
        print("WHAT TO DO NOW: hand this to an AI by ONE of two alternatives.")
        print("")
        print("ALTERNATIVE 1: CLAUDE  (the Claude desktop app, with its skills)")
        print("  1. Open Claude and go to the project \"%s\"." % a.claude_project)
        print("  2. Connect ONLY this folder to the session:")
        print("       %s" % folder)
        print("     Never the transcripts folder, the web folder or a parent of either.")
        print("  3. Say to Claude:")
        print("")
        print("       %s" % say)
        print("")
        print("     Claude will use these skills, in this order:")
        if s["moved"]:
            print("       cohorts.py sync          moves the re-classified interview to its new cohort")
        if s["new"]:
            print("       Naturalise transcripts   tidies the anonymised text, turn by turn")
            print("       qdpx-augment             adds the interview to the anonymised project, in its cohort's Set")
            print("       qdpx-auto-code           first-pass coding, signed with your name")
        print("  4. When Claude says it has finished, run 5_UpdateWeb.bat.")
        print("  (Choose C at the end of this step to copy the sentence to the clipboard.)")
    elif not s["unknown"]:
        print("Nothing %sis waiting for an AI: every anonymised transcript is in the project, in its cohort."
              % ("else " if missing else ""))
        if s["site_behind"]:
            print("The coded project is newer than the last web update. NEXT: run 5_UpdateWeb.bat.")
        elif s["site_behind"] is False:
            print("The site is up to date with the coded project. Nothing more to do.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
