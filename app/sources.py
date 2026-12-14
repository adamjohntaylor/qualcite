#!/usr/bin/env python3
"""sources.py - the working text of each source, built from its anonymised
transcript in the project root.

    <root>/anonymised/<name>_anon.vtt     written by the anonymising step
    <root>/work/tidy/<name>/              chunks for Claude, and the rows it writes back
    <root>/work/text/<source id>.txt      the working text: what is read, coded and searched

A source's text is made from its twin where the interview has one (since 2.9.14: the
wording tidied by the model on this computer and then anonymised, app/twin.py); else from
the tidied rows where Claude has finished tidying that transcript; and from Zoom's own
turns otherwise. When a transcript has
been anonymised again or tidied since its text was built, the text is replaced:
the codings are carried across to the new wording, the old text goes to
backups/texts/, and any coding that cannot be placed is listed in backups/.

Everything read and written here is in the project root. Standard library only.
"""
import datetime
import glob
import hashlib
import importlib.util
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

import model                               # noqa: E402
from text import Carry, as_text, natural, parse_turns   # noqa: E402

PIPE = model.PIPE
_NB = []


def nb():
    """app/pipeline/nvivo_build.py, loaded as a module."""
    if not _NB:
        spec = importlib.util.spec_from_file_location("qualcite_turns", os.path.join(PIPE, "nvivo_build.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _NB.append(mod)
    return _NB[0]


def file_sha(path):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def stamp():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def tidy_dir(study):
    return study.p.path("work", "tidy")


def vtt_of(study, src):
    return study.p.path("anonymised", src["file"])


def stem(src):
    return os.path.splitext(src["file"])[0]


def run_turns(study, command, extra=()):
    """Run one command of nvivo_build.py over the anonymised transcripts. What it
    prints is counts and anonymised names."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, "-B", os.path.join(PIPE, "nvivo_build.py"), command,
                        study.p.path("anonymised"), "--work", tidy_dir(study)] + list(extra),
                       cwd=study.root, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=1800, env=env)
    out = ((r.stdout or "") + ("\n" + r.stderr if (r.stderr or "").strip() else "")).strip()
    return {"ok": r.returncode == 0, "out": out}


def tidy_current(study, src):
    """True if the pieces cut for Claude were cut from the transcript as it is now.
    After a transcript is anonymised again, rows tidied from its earlier wording
    could still hold what has since been replaced, so they are never used."""
    wd = os.path.join(tidy_dir(study), stem(src))
    try:
        cut = model.read_json(os.path.join(wd, "cues.json")).get("cues")
    except (OSError, ValueError, AttributeError):
        return False
    path = vtt_of(study, src)
    return os.path.isfile(path) and cut == nb().read_vtt(path)


def tidy_prepare(study):
    """Cut each anonymised transcript into numbered pieces for Claude to tidy. Rows
    tidied from an earlier wording of a transcript are removed first."""
    if not glob.glob(study.p.path("anonymised", "*_anon.vtt")):
        raise ValueError("There are no anonymised transcripts yet. Anonymise them first.")
    dropped = 0
    for src in study.sources:
        wd = os.path.join(tidy_dir(study), stem(src))
        old = glob.glob(os.path.join(wd, "rows-*.json"))
        if old and not tidy_current(study, src):
            for path in old:
                os.remove(path)
            dropped += 1
    r = run_turns(study, "prepare")
    if dropped:
        r["out"] += ("\n%d transcript(s) had been anonymised again since they were tidied; their tidied rows "
                     "were removed and they need tidying again." % dropped)
    r["counts"] = {"transcripts made ready": len([x for x in r["out"].splitlines() if " chunk(s) in " in x])}
    return r


def tidy_check(study):
    """Check the rows Claude wrote: nothing dropped, added or reordered, every marker kept."""
    r = run_turns(study, "check")
    outdated = [s for s in study.sources if not s.get("missing") and tidy_state(study, s)["outdated"]]
    if outdated:
        r["ok"] = False
        r["out"] += ("\n%d transcript(s) have been anonymised again since they were made ready for tidying. "
                     "Get them ready for Claude again; their earlier tidied rows are not used." % len(outdated))
    lines = r["out"].splitlines()
    r["counts"] = {"transcripts checked": len([x for x in lines if " cues -> " in x]),
                   "not tidied yet": len([x for x in lines if "not tidied yet" in x]),
                   "errors": len([x for x in lines if x.startswith("  ERROR")]),
                   "warnings": len([x for x in lines if x.startswith("  warning")])}
    return r


def tidy_state(study, src):
    wd = os.path.join(tidy_dir(study), stem(src))
    chunks = len(glob.glob(os.path.join(wd, "chunk-*.md")))
    rows = len(glob.glob(os.path.join(wd, "rows-*.json")))
    current = tidy_current(study, src) if chunks else False
    return {"chunks": chunks, "rows": rows if current else 0, "outdated": bool(chunks) and not current,
            "tidied": current and rows >= chunks}


def files_status(study):
    """One line for each source, for the Workflow page. Anonymised names and counts."""
    out = []
    for s in study.sources:
        if s.get("missing"):
            continue
        path = vtt_of(study, s)
        t = tidy_state(study, s)
        built = s.get("built") or {}
        has_text = study.text(s) is not None
        stale = has_text and os.path.isfile(path) and built.get("vtt") != file_sha(path)
        if has_text and not stale and t["tidied"] and built.get("mode") not in ("tidied", "model"):
            stale = True                       # tidied since its text was built
        import twin as _twin
        tw_rows, tw_sha = _twin.rows_for(study, s)
        if has_text and not stale and tw_rows and (built.get("mode") != _twin.HOW or built.get("twin") != tw_sha):
            stale = True                       # a twin made, or made again, since its text was built
        out.append(dict(t, name=s["name"], group=s.get("group"), in_project=has_text,
                        wording=built.get("mode") if has_text else None, stale=bool(stale)))
    out.sort(key=lambda f: natural(f["name"]))         # P2 before P10
    return out


def rows_for(study, src, mode):
    """(rows, how, problems) for one source. `how` is 'tidied' or 'zoom'; rows is None
    when the tidied rows have problems that must be fixed first."""
    m = nb()
    cues = m.read_vtt(vtt_of(study, src))
    if not cues:
        return None, "", ["the anonymised transcript is empty"]
    note = []
    if mode != "zoom":
        import twin as _twin                   # here, not above: twin.py reads this module's neighbours
        got, _sha = _twin.rows_for(study, src)
        if got:
            return got, _twin.HOW, []
        t = tidy_state(study, src)
        if t["tidied"]:
            rows, _files = m.load_rows(os.path.join(tidy_dir(study), stem(src)))
            built, errors, warnings = m.validate(cues, rows)
            if not errors:
                return built, "tidied", ["%d warning(s) in the tidied turns" % len(warnings)] if warnings else []
            return None, "tidied", ["%d problem(s) in the tidied turns:" % len(errors)] + ["    " + e for e in errors[:12]]
        if t["outdated"]:
            note = ["anonymised again since it was made ready for tidying, so Zoom's turns are used"]
        elif t["rows"]:
            note = ["tidying is not finished (%d of %d pieces), so Zoom's turns are used" % (t["rows"], t["chunks"])]
    built, errors, _warnings = m.validate(cues, m.mechanical_rows(cues))
    if errors:
        return None, "zoom", ["%d problem(s) in the transcript's turns:" % len(errors)] + ["    " + e for e in errors[:12]]
    return built, "zoom", note


# --------------------------------------------------------------------------
# Turns corrected on the site (docs/DESIGN.md section 15). The corrected wording
# reaches the project already anonymised (edits.py, on the researcher's computer).
# It is kept here as well, because "build into the project" makes each text again
# from its rows and would otherwise undo it.
# --------------------------------------------------------------------------
def corrections_path(study, src):
    return study.p.path("work", "edits", src["id"] + ".json")


def corrections(study, src):
    """{"turns": {time: {"was", "now", "vtt", "when"}}, "aside": [...]}: anonymised text."""
    try:
        d = model.read_json(corrections_path(study, src))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    d["turns"] = d.get("turns") if isinstance(d.get("turns"), dict) else {}
    d["aside"] = d.get("aside") if isinstance(d.get("aside"), list) else []
    return d


def save_corrections(study, src, d):
    path = corrections_path(study, src)
    if not d["turns"] and not d["aside"]:
        if os.path.isfile(path):
            os.remove(path)
        return
    model.write_json(path, {"_about": "Turns of this transcript corrected by the researcher on the site, in their "
                                      "anonymised form: the turn as it was built ('was') and as corrected ('now'). "
                                      "'Build into the project' puts each back where the turn it replaced is "
                                      "unchanged; 'aside' lists the times of those it could not put back (their wording is not kept "
                                      "here; what was typed is in the locked store, and the site offers it again).",
                            "source": src["name"], "turns": d["turns"], "aside": d["aside"]})


def set_correction(study, src, time, was, now):
    """Record that the turn at `time`, built as `was`, now reads `now`. The same wording
    for both means there is no correction to keep."""
    d = corrections(study, src)
    if was == now:
        d["turns"].pop(time, None)
    else:
        path = vtt_of(study, src)
        d["turns"][time] = {"was": was, "now": now, "vtt": file_sha(path) if os.path.isfile(path) else "",
                            "when": model.now()}
    save_corrections(study, src, d)


def with_corrections(study, src, text, vtt_sha=None, set_aside=False):
    """A text just made from its rows, with each corrected turn put back. A correction
    is put back only where the turn it replaced is word for word what it was and the
    transcript has not been anonymised again since the correction went through the
    table; otherwise it is left out, and with `set_aside` moved to the 'aside' list.
    Returns (text, put back, set aside)."""
    d = corrections(study, src)
    if not d["turns"]:
        return text, 0, 0
    if vtt_sha is None:
        path = vtt_of(study, src)
        vtt_sha = file_sha(path) if os.path.isfile(path) else ""
    at = {}
    for t in parse_turns(text):
        at.setdefault(t["tsf"], []).append(t)
    swaps, aside = [], []
    for time, c in d["turns"].items():
        ts = at.get(time) or []
        body = text[ts[0]["body"]:ts[0]["end"]] if len(ts) == 1 else None
        if body is not None and body == c.get("was") and c.get("vtt") == vtt_sha:
            swaps.append((ts[0]["body"], ts[0]["end"], c["now"]))
        else:
            aside.append(time)
    for a, b, now in sorted(swaps, reverse=True):
        text = text[:a] + now + text[b:]
    if aside and set_aside:
        for time in aside:
            c = d["turns"].pop(time)                 # its wording is not kept here: the transcript has been
            d["aside"].append({"time": time, "corrected": c.get("when"), "set_aside": model.now()})   # anonymised since
        save_corrections(study, src, d)
    return text, len(swaps), len(aside)


def carry_codings(study, src, old, new, when):
    """Move a source's codings from the old wording to the new. Returns (carried, lost)."""
    cm = Carry(old, new)
    moved, lost, keep = 0, [], []
    for c in study.codings:
        if c["source"] != src["id"]:
            keep.append(c)
            continue
        sp = cm.span(c["start"], c["end"])
        if sp:
            c["start"], c["end"] = sp
            keep.append(c)
            moved += 1
        else:
            lost.append({"code": study.code_path(c["code"]), "user": c["user"], "note": c.get("note", ""),
                         "text": old[c["start"]:c["end"]]})
    study.d["codings"] = keep
    if lost:
        model.write_json(study.p.path("backups", "lost-codings-%s-%s.json" % (when, src["id"][:8])),
                         {"source": src["name"], "_about": "Codings that could not be placed on the new wording "
                          "of this transcript. The passages are anonymised text.", "codings": lost})
    return moved, len(lost)


def bring_in(study, mode="auto", each=None):
    """Build the working text of every source and bring it into the project.
    mode 'auto': tidied turns where a transcript is fully tidied, Zoom's turns otherwise.
    mode 'zoom': Zoom's own turns for every transcript. Running it again is safe."""
    counts = {"new": 0, "replaced": 0, "unchanged": 0, "left out": 0, "codings carried": 0, "codings lost": 0}
    lines, when = [], stamp()
    n_live, at = len([s for s in study.sources if not s.get("missing")]), -1
    for src in study.sources:
        if src.get("missing"):
            continue
        at += 1
        if each:
            each(at, n_live)                           # 3.1.0: how far, for the page's bar; numbers only
        path = vtt_of(study, src)
        if not os.path.isfile(path):
            counts["left out"] += 1
            lines.append("%s: its anonymised transcript is not in the project folder, so left as it is" % src["name"])
            continue
        old = study.text(src)
        rows, how, notes = rows_for(study, src, mode)
        if rows is None and how == "tidied" and old is None:
            rows, how, more = rows_for(study, src, "zoom")       # nothing to read yet: better Zoom's turns than none
            notes = notes + ["Zoom's turns are used until that is fixed"] + more
        if rows is None:
            counts["left out"] += 1
            lines.append("%s: left as it is. %s" % (src["name"], notes[0] if notes else ""))
            lines.extend(notes[1:])
            continue
        new, put_back, aside = with_corrections(study, src, as_text(rows), file_sha(path), set_aside=True)
        if put_back:
            counts["corrections kept"] = counts.get("corrections kept", 0) + put_back
        if aside:
            counts["corrections set aside"] = counts.get("corrections set aside", 0) + aside
            notes = ["%d correction(s) you made on the site were set aside, because the transcript has been "
                     "anonymised or tidied again since: the site marks each one" % aside] + notes
        label = {"tidied": "tidied wording", "model": "its twin: tidied on this computer"}.get(how, "Zoom's turns")
        if old == new:
            counts["unchanged"] += 1
            line = "%s: %d turns (%s), unchanged" % (src["name"], len(rows), label)
        else:
            if old is not None:
                bdir = study.p.path("backups", "texts")
                os.makedirs(bdir, exist_ok=True)
                with open(os.path.join(bdir, "%s.%s.txt" % (src["id"], when)), "w", encoding="utf-8", newline="\n") as f:
                    f.write(old)
                moved, lost = carry_codings(study, src, old, new, when)
                counts["codings carried"] += moved
                counts["codings lost"] += lost
                counts["replaced"] += 1
                line = "%s: %d turns (%s), text replaced; %d coding(s) carried across%s" % (
                    src["name"], len(rows), label, moved, ", %d could not be placed" % lost if lost else "")
            else:
                counts["new"] += 1
                line = "%s: %d turns (%s), new" % (src["name"], len(rows), label)
            src["text"] = "work/text/%s.txt" % src["id"]
            tpath = study.text_path(src)
            os.makedirs(os.path.dirname(tpath), exist_ok=True)
            with open(tpath, "w", encoding="utf-8", newline="\n") as f:
                f.write(new)
            study._texts.clear()               # the text has changed, whatever the disk says of its time
            study._units.clear()
        src["built"] = {"vtt": file_sha(path), "mode": how, "turns": len(rows), "when": model.now()}
        if how == "model":
            import twin as _twin
            src["built"]["twin"] = _twin.rows_for(study, src)[1]
        lines.append(line + ("; " + notes[0] if notes else ""))
    study.save()
    done = counts["new"] + counts["replaced"] + counts["unchanged"]
    return {"ok": done > 0, "counts": counts, "out": "\n".join(lines)}
