#!/usr/bin/env python3
"""anonymise_vtt.py - STEP 2 of the transcript pipeline: apply
Anonymisation_Table.xlsx to raw Zoom .vtt transcripts.

    anonymise_vtt.py <vtt_folder> [--table T] [--out DIR] [--audit DIR] [--pattern GLOB]
                     [--groups A,B] [--name-by-pseudonym] [--sources-out FILE] [--candidates FILE]
                     [--restore DIR] [--normalised DIR]

For every .vtt in <vtt_folder> (not recursive; *_anon.vtt skipped) it writes
<out>/<name>_anon.vtt: the same cues with the same times, speaker labels and
text anonymised. The file name is anonymised too.

Matching (the rules of process_corpus.py version 2):
- one pass, longest term first; a replacement is never replaced again;
- whole words; possessives match ("Matt's" -> "Nathan's");
- a term starting with a capital must match that capital ("Cross" does not
  catch "cross"); the rest is case-insensitive; lower-case terms and first
  names derived from a canonical name match in any case;
- a leading "The" in a term is optional in the text;
- the interviewee is found from the file-name code (AR in AR20260331_...)
  or from the speaker labels (a label that is a participant's name form, or,
  failing that, labels that hold the name of one participant and no more);
  their own name forms take precedence;
- a first name shared by a researcher and the interviewee is decided by who
  says it: said by a researcher -> the interviewee's pseudonym; said by
  anyone else -> the researcher's code. Each such decision is AMBIGUOUS in
  the audit.
- a speaker label not covered by the table stops that file being written
  (it is probably a real name); labels like "Speaker 1" pass through.
- a row with cues in its "Only at" column (anon_table.py 2.7.0: a wording that
  is also an ordinary word or name) is applied at those cues of those raw
  transcripts and nowhere else; elsewhere the wording is left as it is.

Limitation: matching works within a cue. A name split across two cues
("Lorraine" | "Brown") is matched word by word only if the table holds the
single words. The review step exists to catch what slips through.

Written alongside:
- <audit>/<name>_audit.md  (IDENTIFIABLE: every substitution with its time,
  speaker map, ambiguous decisions, possible leftovers)
- <audit>/manifest.json    (IDENTIFIABLE: which raw file made which output)
- <out>/_review/candidates.md (from the ANONYMISED text only: capitalised
  words that are not replacements, for the review in step 2b)

Qualcite runs it with six more options:
--normalised DIR     (since Qualcite 2.9.8, build step 3 of version 3) IDENTIFIABLE: for
                     each output, <DIR>/<output name, _norm for _anon>.vtt: the raw
                     transcript with each wording of the table set to its normal form
                     (normalise_cues below), and nothing else changed: the same cues,
                     times and speaker labels, real names and all. It is the wording the
                     model on this computer will tidy and the site will show. It changes
                     nothing in the anonymised output.
--restore DIR        (since Qualcite 2.0.0) IDENTIFIABLE: for each output, a record
                     <DIR>/<output name>.json of every substitution made, cue by cue:
                     the cue's start, its speaker label as Zoom gave it, and for each
                     substitution where it sits in the anonymised cue, what was found
                     and what was written. It is what the site step reads to put the
                     spoken wording back, on the researcher's computer and with no AI.
                     It changes nothing in the anonymised output.
--name-by-pseudonym  names each output from the table, not from the raw file:
                     <Group>_<Pseudonym>_anon.vtt, or <Pseudonym>_anon.vtt when
                     the participant has no group, or Interview_anon.vtt when
                     the interviewee is not identified; _2, _3 are added when
                     one participant has several interviews. A raw file name
                     carries the date and time of the interview and sometimes
                     initials, so it does not belong on the anonymised side.
                     A transcript keeps its name from run to run (the manifest
                     remembers it); if its participant's group or pseudonym
                     changes, the output is renamed and the old file removed.
--groups A,B         the project's participant group codes (see anon_table.py)
--sources-out FILE   a record for the anonymised side: for each output, its
                     participant's group and pseudonym and the number of cues.
                     No real name and no raw file name.
--candidates FILE    where to write the review candidates (default
                     <out>/_review/candidates.md)

This is Qualcite's copy (app/pipeline), the only one Qualcite uses. It began
as the 2.0 line of the anonymise-transcripts skill.

If no transcript at all could be written the exit code is 2, so that a
caller cannot report success.

Console output: counts and anonymised file names only, never transcript
text or names, so Claude can run this without reading identifiable data.
Needs openpyxl.
"""
import argparse
import datetime as _dt
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anon_table import (Table, read_vtt, write_vtt, list_vtt, compile_terms, norm_key, parse_groups,  # noqa: E402
                        participant_code_from_filename, GENERIC_SPEAKER, capital_sequences, STOP,
                        audit_dir, context, TABLE_NAME, VERSION, EMAIL_RE, URL_RE, PHONE_RE, DATE_RE,
                        case_fits, normal_of)


def resolve_file(table, kept, shared, cues, code, regex=None):
    """Work out the interviewee and the per-file lookup."""
    labels = {c["speaker"] for c in cues if c["speaker"]}
    label_keys = {norm_key(l) for l in labels}
    interviewee = None
    if code and code in table.participants:
        interviewee = code
    else:
        for key, rec in table.participants.items():
            if {norm_key(f) for f in rec["forms"]} & label_keys:
                interviewee = key
                break
    if not interviewee and regex:
        # No speaker label is, whole, a name form of a participant. A label may still
        # hold one ("Jane Smith (she/her)", "Jane Smith - Principal"): the name in it is
        # replaced below, so the same name identifies the interviewee here. Only when
        # the labels name one participant and no more; a shared first name decides nothing.
        named = set()
        for l in labels:
            if norm_key(l) in kept:
                continue
            for m in regex.finditer(l):
                k = norm_key(m.group(0))
                e = kept.get(k)
                if e and e["kind"] == "participant" and k not in shared and e["person"] in table.participants:
                    named.add(e["person"])
        if len(named) == 1:
            interviewee = named.pop()
    lookup = {k: e for k, e in kept.items()}
    if interviewee:
        for e in table.entries:
            if e["kind"] == "participant" and e["person"] == interviewee:
                k = norm_key(e["term"])
                if k not in shared and lookup[k]["kind"] != "retained":
                    lookup[k] = e
    return interviewee, lookup


def anonymise_file(path, table, kept, shared, regex, terms_any):
    return anonymise_cues(read_vtt(path), participant_code_from_filename(path), table, kept, shared, regex,
                          terms_any, os.path.basename(path))


def anonymise_cues(cues, code, table, kept, shared, regex, terms_any, name=""):
    """The cues of one transcript anonymised. Step 3 gives it a whole transcript; a turn
    corrected on the site (Qualcite 2, app/edits.py) is given to this same function as
    one more cue of its transcript, so that it is anonymised by the same rules."""
    interviewee, lookup = resolve_file(table, kept, shared, cues, code, regex)
    log, ambiguous, passed, elsewhere = [], [], [], []
    counts = Counter()
    name = str(name or "").casefold()
    limited = table.limited() if hasattr(table, "limited") else {}
    general = defaultdict(list)                  # the rows for a wording that apply everywhere
    if limited:
        for x in table.entries:
            if x.get("only") is None:
                general[norm_key(x["term"])].append(x)

    def speaker_entry(label):
        return lookup.get(norm_key(label)) if label else None

    def tracked(fn, text):
        """regex.sub(fn, text), and where each substitution it made sits in the result:
        [position in the new text, what was found, what was written]."""
        out, spans, last, at = [], [], 0, 0
        for m in regex.finditer(text):
            before, limited = len(log), len(elsewhere)
            new = fn(m)
            out.append(text[last:m.start()])
            at += m.start() - last
            if len(log) > before:
                spans.append([at, m.group(0), new])
            elif len(elsewhere) == limited:
                passed.append(m.group(0))        # a term of the table that is kept as it is
            out.append(new)
            at += len(new)
            last = m.end()
        out.append(text[last:])
        return "".join(out), spans

    def make_sub(cue_speaker_is_researcher, ts, speaker, n=None):
        def sub(m):
            found = m.group(0)
            k = norm_key(found)
            here = next((x for x in limited.get(k, ()) if (name, n) in x["only"]), None)
            e = here or lookup.get(k)
            if e is not None and here is None and k in limited and \
                    not any(case_fits(x["term"], x["any_case"], found) for x in general.get(k, ())):
                e = None                         # found by the pattern of a row limited to other cues: the
            if e is None:                        # row that applies everywhere must match its own capital
                if k in limited:
                    elsewhere.append(found)      # a row limited to other cues: here the wording is not the table's
                return found
            repl = e["repl"]
            if k in shared:
                by = shared[k]
                res = [p for p, x in by.items() if x["kind"] == "researcher"]
                if interviewee in by:
                    if cue_speaker_is_researcher:
                        repl = by[interviewee]["repl"]
                    else:
                        repl = by[res[0]]["repl"] if res else repl
                    ambiguous.append((ts, speaker, found, repl))
                elif res:
                    repl = by[res[0]]["repl"]
            if e["kind"] == "retained":
                return found
            if here is not None:
                repl = here["repl"]
            counts[(k, repl)] += 1
            log.append((ts, speaker, found, repl))
            return repl
        return sub

    # speakers
    speaker_map, unresolved, generic = {}, [], []
    for label in sorted({c["speaker"] for c in cues if c["speaker"]}):
        e = speaker_entry(label)
        if e is not None:
            speaker_map[label] = (e["repl"] if e["kind"] != "retained" else label, e["kind"])
            continue
        new = regex.sub(make_sub(False, "", label), label) if regex else label
        if new != label:
            speaker_map[label] = (new, "other")
        elif GENERIC_SPEAKER.match(label):
            speaker_map[label] = (label, "generic")
            generic.append(label)
        else:
            unresolved.append(label)
    if unresolved:
        return {"skipped": True, "unresolved": unresolved, "cues": len(cues), "interviewee": interviewee}

    out, restore = [], []
    for c in cues:
        sp_new, kind = speaker_map.get(c["speaker"], (c["speaker"], ""))
        is_res = kind == "researcher"
        text, spans = tracked(make_sub(is_res, c["start"], c["speaker"], c.get("n")), c["text"]) \
            if regex else (c["text"], [])
        out.append(dict(c, speaker=sp_new, text=text))
        restore.append({"start": c["start"], "speaker": c["speaker"], "subs": spans})

    # possible leftovers: any table term, in any case, still in the output
    leftovers = []
    check = compile_terms((t, True) for t, a in terms_any)
    if check:
        for c in out:
            for m in check.finditer(c["text"]):
                e = lookup.get(norm_key(m.group(0)))
                if e is None or e["kind"] == "retained":
                    continue
                if m.group(0) == e["repl"]:
                    continue
                leftovers.append((c["start"], m.group(0), e["term"], e["sheet"]))
    return {"skipped": False, "cues": out, "n": len(cues), "log": log, "ambiguous": ambiguous,
            "counts": counts, "speaker_map": speaker_map, "generic": generic,
            "leftovers": leftovers, "interviewee": interviewee, "code": code, "restore": restore,
            "passed": passed}


def normal_terms(table):
    """Every wording normalising looks for, as compile_terms takes them: the table's terms,
    and the wordings that are kept with a normal form and replaced by nothing."""
    return [(e["term"], e["any_case"]) for e in table.entries] + \
           [(n["term"], not n["term"][:1].isupper()) for n in table.normals]


def normalise_cues(cues, code, table, kept, shared, regex, name="", regex_n=None):
    """The cues of one raw transcript with each wording of the table set to its normal form
    (Qualcite 2.9.8; docs/DESIGN-history.md section 16, step 3). IDENTIFIABLE in and out: nothing is
    anonymised here. `regex` is the pattern of the table's terms, as anonymise_cues takes it.

    A wording is found and its row chosen exactly as anonymise_cues does it (the same
    pattern, the interviewee's own forms first, a row limited to certain cues first at its
    cues and nowhere else), so what is normalised is what would have been replaced; and the
    wordings that are kept with a normal form (the table's `normals`) are found as well.
    What is written is anon_table.normal_of: the row's normal form, or the row's own wording
    where it has none. A first name shared by a researcher and the interviewee is left as
    it was said.

    Returns {"cues": the cues with their new text, "marks": for each cue [[position in the
    new text, what was found, what was written]] for every wording of the table in it,
    changed or not, "changed": how many were changed, "log": [(time, found, written)] for
    those}. `marks` is what the placeholders are made from (app/tidy.py, hide)."""
    name = str(name or "").casefold()
    _interviewee, lookup = resolve_file(table, kept, shared, cues, code, regex)
    rx = regex_n or compile_terms(normal_terms(table))
    limited, general = table.limited(), defaultdict(list)
    for x in table.entries:
        if x.get("only") is None:
            general[norm_key(x["term"])].append(x)
    kept_n, limited_n = {}, defaultdict(list)
    for n in table.normals:
        x = {"term": n["term"], "normal": n["normal"], "any_case": not n["term"][:1].isupper(), "derived": False,
             "only": n.get("only"), "kind": "normal"}
        if x["only"] is None:
            kept_n.setdefault(norm_key(x["term"]), x)
        else:
            limited_n[norm_key(x["term"])].append(x)
    out, marks, log = [], [], []
    for c in cues:
        text, parts, spans, last, at = c["text"], [], [], 0, 0
        for m in (rx.finditer(text) if rx else ()):
            found = m.group(0)
            k = norm_key(found)
            here = next((x for x in limited.get(k, []) + limited_n.get(k, []) if (name, c.get("n")) in x["only"]), None)
            e = here
            if e is None and k in lookup and any(case_fits(x["term"], x["any_case"], found) for x in general.get(k, ())):
                e = lookup[k]
            if e is None and k in kept_n and case_fits(kept_n[k]["term"], kept_n[k]["any_case"], found):
                e = kept_n[k]
            if e is None:
                continue                         # not the table's wording at this cue
            new = found if (here is None and k in shared) else normal_of(e, found)
            parts.append(text[last:m.start()])
            at += m.start() - last
            spans.append([at, found, new])
            if new != found:
                log.append((c["start"], found, new))
            parts.append(new)
            at += len(new)
            last = m.end()
        parts.append(text[last:])
        out.append(dict(c, text="".join(parts)))
        marks.append(spans)
    return {"cues": out, "marks": marks, "changed": len(log), "log": log}


class Turns:
    """The table, held ready to anonymise one turn at a time exactly as step 3 does
    (Qualcite 2: a turn corrected on the site). IDENTIFIABLE in what it is given;
    what it returns for the project folder is the anonymised wording."""

    def __init__(self, table_path, groups=()):
        self.table = Table(table_path, list(groups))
        self.kept, _conflicts, self.shared = self.table.conflicts()
        self.terms_any = [(e["term"], e["any_case"]) for e in self.table.entries]
        self.regex = compile_terms(self.terms_any)
        self.regex_n = compile_terms(normal_terms(self.table))

    def normalise(self, cues, code, name=""):
        """A raw transcript's cues with each wording of the table set to its normal form
        (normalise_cues). IDENTIFIABLE."""
        return normalise_cues(cues, code, self.table, self.kept, self.shared, self.regex, name, self.regex_n)

    def turn(self, labels, code, speaker, start, text):
        """One turn of a transcript whose speaker labels (as Zoom gave them) are `labels`
        and whose raw file gave the participant code `code`. Returns None where a label
        is not covered by the table (step 3 would not write that transcript), else
        {"text": anonymised, "subs": [[position in it, what was found, what was written]],
        "passed": [terms of the table found and kept as they are]}."""
        cues = [{"start": "", "end": "", "speaker": l, "text": ""} for l in sorted(set(labels) | {speaker}) if l]
        cues.append({"start": start, "end": start, "speaker": speaker, "text": text})
        r = anonymise_cues(cues, code, self.table, self.kept, self.shared, self.regex, self.terms_any)
        if r["skipped"]:
            return None
        return {"text": r["cues"][-1]["text"], "subs": r["restore"][-1]["subs"], "passed": r["passed"]}


def write_audit(path, raw, outname, r, conflicts):
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Anonymisation audit: %s\n\n" % os.path.basename(raw))
        f.write("IDENTIFIABLE: real names. Keep in _anonymisation/; never share; never open with an AI.\n\n")
        f.write("## Summary\n\n")
        f.write("- Input: `%s`\n- Output: `%s`\n- Run: %s (anonymise_vtt.py %s)\n" %
                (raw, outname, _dt.datetime.now().strftime("%Y-%m-%d %H:%M"), VERSION))
        if r["skipped"]:
            f.write("- **Not written.** Speaker labels not in the table:\n")
            for l in r["unresolved"]:
                f.write("  - %s\n" % l)
            f.write("\nAdd them (anon_table.py scan + build, or by hand) and run again.\n")
            return
        f.write("- Cues: %d\n- Interviewee (participant key): %s\n- Substitutions: %d\n- Ambiguous decisions: %d\n"
                "- Possible leftovers: %d\n\n" % (r["n"], r["interviewee"] or "not identified", len(r["log"]),
                                                  len(r["ambiguous"]), len(r["leftovers"])))
        f.write("## Speaker labels\n\n| Label | Becomes | From |\n|---|---|---|\n")
        for l, (new, kind) in sorted(r["speaker_map"].items()):
            f.write("| %s | %s | %s |\n" % (l, new, kind))
        f.write("\n## AMBIGUOUS (shared first names, decided by speaker)\n\n")
        for ts, sp, found, repl in r["ambiguous"]:
            f.write("- %s %s: '%s' -> %s\n" % (ts, sp, found, repl))
        f.write("\n## Possible leftovers (a table term still present, e.g. in another case)\n\n")
        for ts, found, term, sheet in r["leftovers"]:
            f.write("- %s '%s' (table: %s, %s)\n" % (ts, found, term, sheet))
        f.write("\n## Set to its normal form in the normalised transcript\n\n")
        for (found, new), n in sorted(Counter((x[1], x[2]) for x in r.get("normalised") or []).items(),
                                      key=lambda x: (-x[1], x[0])):
            f.write("- '%s' -> '%s' (%d)\n" % (found, new, n))
        f.write("\n## Table conflicts in force\n\n")
        for k, es in conflicts:
            f.write("- %s: %s wins\n" % (k, es[0]["repl"]))
        f.write("\n## Substitution counts\n\n| Term | Replacement | Count |\n|---|---|---|\n")
        for (k, repl), n in sorted(r["counts"].items(), key=lambda x: -x[1]):
            f.write("| %s | %s | %d |\n" % (k, repl, n))
        f.write("\n## Substitution log\n\n| Time | Speaker | Found | Replaced by |\n|---|---|---|---|\n")
        for ts, sp, found, repl in r["log"]:
            f.write("| %s | %s | %s | %s |\n" % (ts or "(label)", sp, found, repl))


def review_candidates(outputs, path, replacements):
    """Capitalised phrases left in the ANONYMISED text, for the step-2b review."""
    repl_words = set()
    for r in replacements:
        repl_words.update(w.lower() for w in re.findall(r"[A-Za-z']+", r))
    found = defaultdict(lambda: {"n": 0, "files": set(), "ex": ""})
    lower = Counter()
    for name, cues in outputs:
        for c in cues:
            for w in re.findall(r"\b[a-z][\w']*", c["text"]):
                lower[w] += 1
    for name, cues in outputs:
        for c in cues:
            t = c["text"]
            for rx, kind in ((EMAIL_RE, "email"), (URL_RE, "web address"), (PHONE_RE, "phone number"), (DATE_RE, "date")):
                for m in rx.finditer(t):
                    d = found["%s (%s)" % (m.group(0), kind)]
                    d["n"] += 1
                    d["files"].add(name)
                    if not d["ex"]:
                        d["ex"] = "%s %s: %s" % (c["start"], c["speaker"], context(t, m.start(), m.end(), 60))
            pos = 0
            for phrase, initial in capital_sequences(t):
                s = t.find(phrase, pos)
                pos = max(pos, s + len(phrase))
                ws = [w.lower() for w in phrase.split()]
                if all(w in STOP or w in repl_words for w in ws):
                    continue
                if s > 0 and t[s - 1] == "[":
                    continue
                if initial and len(ws) == 1:
                    continue
                if len(ws) == 1 and lower[ws[0]] >= 2:
                    continue
                d = found[phrase]
                d["n"] += 1
                d["files"].add(name)
                if not d["ex"]:
                    d["ex"] = "%s %s: %s" % (c["start"], c["speaker"], context(t, s, s + len(phrase), 60))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Review candidates in the anonymised transcripts\n\n")
        f.write("Built from the ANONYMISED output only. Contact details, dates, and capitalised words and phrases "
                "that are not replacements from the table. Most are harmless; look for missed names, organisations, places and titles.\n\n")
        f.write("| Phrase | Count | Files | First example |\n|---|---|---|---|\n")
        for phrase, d in sorted(found.items(), key=lambda x: (-x[1]["n"], x[0].lower())):
            f.write("| %s | %d | %s | %s |\n" % (phrase, d["n"], "; ".join(sorted(d["files"])),
                                                d["ex"].replace("|", "/")))
    return len(found)


def normal_name(outname):
    """The name of a normalised transcript, from the name of its anonymised twin."""
    return (outname[:-len("_anon.vtt")] if outname.endswith("_anon.vtt") else os.path.splitext(outname)[0]) + "_norm.vtt"


def source_base(who):
    """The name of an anonymised source, without '_anon.vtt', from its participant's
    row in the table: the participant's code where it already begins with the group
    (P3, SL2; since Qualcite 2.9.11), else Group_Pseudonym, Pseudonym, or Interview."""
    if not who:
        return "Interview"
    group, code = who.get("group") or "", who.get("pseudonym") or ""
    base = code if group and re.fullmatch(re.escape(group) + r"\d+", code) else "_".join(p for p in (group, code) if p)
    return re.sub(r"[^A-Za-z0-9_-]+", "-", base).strip("-") or "Interview"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("folder", help="folder of raw Zoom .vtt transcripts")
    p.add_argument("--table", default=None, help="default: _anonymisation/%s beside the folder" % TABLE_NAME)
    p.add_argument("--out", default=None, help="default: 'anonymised' beside the folder")
    p.add_argument("--audit", default=None, help="default: 'audit' beside the table")
    p.add_argument("--pattern", default="*.vtt")
    p.add_argument("--groups", default="", help="the project's participant group codes, comma-separated")
    p.add_argument("--name-by-pseudonym", action="store_true",
                   help="name outputs Group_Pseudonym_anon.vtt, not after the raw file")
    p.add_argument("--sources-out", default=None, help="write the group and pseudonym of each output here")
    p.add_argument("--candidates", default=None, help="default: _review/candidates.md in --out")
    p.add_argument("--restore", default=None, help="IDENTIFIABLE: write a record of every substitution, "
                                                   "cue by cue, for each output here")
    p.add_argument("--normalised", default=None, help="IDENTIFIABLE: write each raw transcript here with the "
                                                      "table's wordings set to their normal form")
    a = p.parse_args(argv)
    folder = os.path.abspath(a.folder)
    parent = os.path.dirname(folder)
    if a.table is None:
        for cand in (os.path.join(parent, "_anonymisation", TABLE_NAME), os.path.join(folder, "_anonymisation", TABLE_NAME)):
            if os.path.exists(cand):
                a.table = cand
                break
        else:
            sys.exit("No table found; pass --table (step 1 builds it: anon_table.py scan, then build).")
    if not os.path.exists(a.table):
        sys.exit("No table at %s" % a.table)
    out = os.path.abspath(a.out or os.path.join(parent, "anonymised"))
    if out == folder:
        sys.exit("--out must not be the folder of raw transcripts.")
    aud = os.path.abspath(a.audit) if a.audit else audit_dir(a.table)
    os.makedirs(out, exist_ok=True)
    os.makedirs(aud, exist_ok=True)
    res = os.path.abspath(a.restore) if a.restore else None
    if res:
        if res == out or res.startswith(out + os.sep):
            sys.exit("--restore must not be the folder of anonymised transcripts, or inside it.")
        os.makedirs(res, exist_ok=True)
    nor = os.path.abspath(a.normalised) if a.normalised else None
    if nor:
        if nor == out or nor.startswith(out + os.sep) or nor == folder:
            sys.exit("--normalised must not be the folder of raw transcripts, nor the folder of anonymised "
                     "transcripts or inside it.")
        os.makedirs(nor, exist_ok=True)

    table = Table(a.table, parse_groups(a.groups))
    kept, conflicts, shared = table.conflicts()
    terms_any = [(e["term"], e["any_case"]) for e in table.entries]
    regex = compile_terms(terms_any)
    regex_n = compile_terms(normal_terms(table)) if nor else None
    files = list_vtt(folder, a.pattern)
    if not files:
        sys.exit("No .vtt files in %s" % folder)
    print("Table: %d terms, %d conflict(s), %d shared first name(s) (details: anon_table.py check)." %
          (len(kept), len(conflicts), len(shared)))
    print("Rows made by the local model and not yet reviewed: %d" % len(table.model_rows()))

    man_path = os.path.join(aud, "manifest.json")
    manifest = {}
    if os.path.exists(man_path):
        with open(man_path, encoding="utf-8") as f:
            manifest = json.load(f)
    outputs, totals = [], Counter()
    sources = {}
    if a.sources_out and os.path.exists(a.sources_out):
        try:
            with open(a.sources_out, encoding="utf-8") as f:
                sources = json.load(f).get("transcripts", {})
        except (ValueError, AttributeError):
            sources = {}
    for i, path in enumerate(files, 1):
        raw_name = os.path.basename(path)
        stem = os.path.splitext(raw_name)[0]
        r = anonymise_file(path, table, kept, shared, regex, terms_any)
        normal = None
        if nor and not r["skipped"]:
            normal = normalise_cues(read_vtt(path), participant_code_from_filename(path), table, kept, shared,
                                    regex, raw_name, regex_n)
            r["normalised"] = normal["log"]
        who = table.participants.get(r["interviewee"]) if r.get("interviewee") else None
        old = next((k for k, v in manifest.items() if os.path.basename(v.get("raw", "")) == raw_name), None)
        if a.name_by_pseudonym:
            base = source_base(who)
            if old and re.sub(r"_\d+$", "", old[:-len("_anon.vtt")]) == base:
                outname = old                    # the name it had last time
            else:
                n, outname = 1, base + "_anon.vtt"
                while outname in manifest and outname != old:
                    n += 1
                    outname = "%s_%d_anon.vtt" % (base, n)
        else:
            new_stem = regex.sub(lambda m: (kept.get(norm_key(m.group(0))) or {"repl": m.group(0)})["repl"]
                                 .replace("[", "").replace("]", "").replace(" ", "-"), stem) if regex else stem
            new_stem = re.sub(r'[\\/:*?"<>|]', "-", new_stem)
            outname = new_stem + "_anon.vtt"
        audit_path = os.path.join(aud, stem + "_audit.md")
        write_audit(audit_path, path, outname, r, conflicts)
        if r["skipped"]:
            totals["skipped"] += 1
            print("[%d/%d] NOT WRITTEN: %d speaker label(s) not in the table (listed in audit %s)"
                  % (i, len(files), len(r["unresolved"]), os.path.basename(audit_path)))
            continue
        if old and old != outname:               # its group or pseudonym changed: one file, one name
            if os.path.exists(os.path.join(out, old)):
                os.remove(os.path.join(out, old))
            if res and os.path.exists(os.path.join(res, old + ".json")):
                os.remove(os.path.join(res, old + ".json"))
            if nor and os.path.exists(os.path.join(nor, normal_name(old))):
                os.remove(os.path.join(nor, normal_name(old)))
            manifest.pop(old, None)
            sources.pop(old, None)
            totals["renamed"] += 1
        if os.path.lexists(os.path.join(out, outname)):      # Qualcite 6.4.0: a link put where the transcript goes
            os.remove(os.path.join(out, outname))            # is taken away, never written through
        write_vtt(os.path.join(out, outname), r["cues"])
        if res:
            with open(os.path.join(res, outname + ".json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump({"_about": "IDENTIFIABLE: real names. What anonymise_vtt.py replaced in this transcript, "
                                     "cue by cue. Keep in the locked store; never share; never open with an AI.",
                           "output": outname, "cues": r["restore"]}, f, ensure_ascii=False)
                f.write("\n")
        if normal is not None:
            write_vtt(os.path.join(nor, normal_name(outname)), normal["cues"])
            totals["normal"] += normal["changed"]
            totals["normal files"] += 1 if normal["changed"] else 0
        outputs.append((outname, r["cues"]))
        sources[outname] = {"group": (who or {}).get("group") or None, "pseudonym": (who or {}).get("pseudonym") or None,
                            "cues": r["n"]}
        if old and old != outname:
            sources[outname]["was"] = old        # the name it had, so the project keeps the source and its codings
        if not who:
            totals["unidentified"] += 1
        manifest[outname] = {"raw": path, "cues": r["n"], "written": _dt.datetime.now().isoformat(timespec="seconds")}
        totals["files"] += 1
        totals["subs"] += len(r["log"])
        totals["amb"] += len(r["ambiguous"])
        totals["left"] += len(r["leftovers"])
        totals["generic"] += len(r["generic"])
        flag = "" if r["interviewee"] else "  (interviewee not identified)"
        print("[%d/%d] %s: %d cues, %d substitutions, %d ambiguous, %d possible leftovers%s"
              % (i, len(files), outname, r["n"], len(r["log"]), len(r["ambiguous"]), len(r["leftovers"]), flag))
    with open(man_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    if a.sources_out:
        os.makedirs(os.path.dirname(os.path.abspath(a.sources_out)), exist_ok=True)
        with open(a.sources_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"_about": "Group and pseudonym of each anonymised transcript, from the anonymisation table "
                                 "(written by anonymise_vtt.py). No real names and no raw file names.",
                       "transcripts": {k: sources[k] for k in sorted(sources) if k in manifest}}, f, indent=1)
            f.write("\n")
    replacements = {e["repl"] for e in table.entries}
    cand_path = os.path.abspath(a.candidates) if a.candidates else os.path.join(out, "_review", "candidates.md")
    n_cand = review_candidates(outputs, cand_path, replacements)
    print("")
    print("Written: %d file(s) to %s" % (totals["files"], out))
    if totals["skipped"]:
        print("NOT written: %d file(s) with speaker labels missing from the table." % totals["skipped"])
        print("")
        print("*" * 78)
        print("  %d TRANSCRIPT(S) WERE NOT ANONYMISED. No *_anon.vtt was written for them." % totals["skipped"])
        print("  A speaker in them is not in the table. Scan again, fill in the Speakers sheet")
        print("  (Role, Participant code, Pseudonym) for the new speaker, build the table,")
        print("  then anonymise again.")
        print("*" * 78)
    print("Substitutions %d, ambiguous %d, possible leftovers %d, generic speaker labels %d."
          % (totals["subs"], totals["amb"], totals["left"], totals["generic"]))
    print("Review candidates (anonymised text): %d phrase(s) in %s" % (n_cand, cand_path))
    if nor:
        print("Normal forms with a row of their own that has a different substitution: %d" % len(table.normal_clashes()))
        print("Normal forms written: %d, in %d of the normalised transcript(s) (IDENTIFIABLE, not for AI): %s"
              % (totals["normal"], totals["normal files"], nor))
    if totals["renamed"]:
        print("Renamed: %d transcript(s) whose group or pseudonym changed." % totals["renamed"])
    if totals["unidentified"]:
        print("Interviewee not identified: %d transcript(s). No speaker label in them is a name on the "
              "Participants sheet, so they are named Interview and have no group." % totals["unidentified"])
    print("Audit logs and manifest (IDENTIFIABLE, not for AI): %s" % aud)
    if totals["skipped"] and not totals["files"]:
        sys.exit(2)                       # nothing was written: the caller must not report success


if __name__ == "__main__":
    main()
