#!/usr/bin/env python3
"""unattended.py - the run: from a settled table to a built site, with nobody watching
(docs/DESIGN-history.md section 16, build step 6).

After the researcher has checked the table, one run does the rest of the main line:

  1. the model      the model server is checked (localmodel.ready); if none is running,
                    Qualcite starts one and stops it when the run ends (app/modelserver.py)
  2. mishearings    the model reads every raw transcript once more for mishearings of the
                    names the table holds; each one found goes into the table at once, as a
                    row marked as the model's and not reviewed (Adam, 2026-12-08: apply at
                    once, review afterwards). The export for outside coding waits on his
                    review; the site does not
  3. apply          step 3 of the workflow: the anonymised and the normalised transcripts,
                    from the table as it now is
  4. tidy           the model tidies the normalised wording, a piece at a time; every piece
                    checked; kept only where every check passes (app/tidying.py)
  5. twins          each interview's anonymised twin, made from its tidied wording, and its
                    exact map (app/twin.py)
  6. project        the project's text built from the twins; codings carried across
  7. qdpx           the project's .qdpx file brought up to date
  8. site           the site built, in the locked store

Mishearings come before step 3 so that step 3 runs once: the anonymised transcript a twin
belongs to is then made from the same table as the twin.

IT CAN BE STOPPED, AND TAKES UP WHERE IT STOPPED. Nothing here keeps a place of its own:
each part is safe to run again and does again only what has changed. The model's answers
are kept as they arrive (mishearings by transcript, tidying by piece); step 3, the twins,
the project and the site come out the same from the same table and the same answers. So
"take up where it stopped" is simply: run it again.

IF THE SERVER FALLS OVER, a server Qualcite started is started again and the part that
was interrupted goes on from what was answered. A server Qualcite did not start is not
its to start again: the run stops and says so.

WHAT IS WRITTEN. To the project folder: one record of numbers ({step, ok, counts, when}).
To the locked store (<locked>/run/record.json): the record of each run, which also names
the model file and its digest, the server's build and command (the key is not in it), the
prompts, the seed, the size of piece and the bounds of the checks. No wording is in
either. This module makes no connection and reads no transcript itself.
"""
import inspect
import os
import sys
import time

sys.dont_write_bytecode = True

import draft                               # noqa: E402
import localmodel                          # noqa: E402
import model                               # noqa: E402
import modelserver                         # noqa: E402
import tidy                                # noqa: E402
import tidying                             # noqa: E402
import twin                                # noqa: E402

PARTS = ("the model", "mishearings", "apply", "tidy", "twins", "project", "qdpx", "site")
SAYS = {"the model": "checking the model on this computer", "mishearings": "looking for mishearings of names in your table",
        "apply": "anonymising and normalising the transcripts", "tidy": "tidying the wording",
        "twins": "making the anonymised twins", "project": "building the project's text",
        "qdpx": "writing the .qdpx file", "site": "building the site"}
_DIGESTS = {}                              # (path, size, time) -> SHA-256: a file of several GB is read once


def folder(locked):
    d = os.path.join(locked, "run")
    os.makedirs(d, exist_ok=True)
    note = os.path.join(d, "READ-ME.txt")
    if not os.path.isfile(note):
        with open(note, "w", encoding="utf-8") as f:
            f.write("The record of each unattended run of Qualcite (app/unattended.py): what was done, counts,\n"
                    "and what made it (the model file and its digest, the server's command without its key,\n"
                    "the prompts, the seed, the bounds of the checks). No wording from an interview is in it.\n")
    return d


def record(locked):
    d = draft._json(os.path.join(folder(locked), "record.json"), {})
    if not isinstance(d.get("runs"), list):
        d["runs"] = []
    return d


def last_run(locked):
    """The record of the last run: numbers and facts about the program, nothing from a transcript."""
    try:
        runs = record(locked)["runs"] if locked else []
    except OSError:
        runs = []
    return runs[-1] if runs else None


def digest_of(path):
    try:
        st = os.stat(path)
    except OSError:
        return ""
    key = (path, st.st_size, st.st_mtime_ns)
    if key not in _DIGESTS:
        _DIGESTS[key] = localmodel.sha256_of(path)
    return _DIGESTS[key]


def report(parts):
    """The numbers of a run that the researcher reads first, worked out from what each part
    counted. Every value is a number."""
    t, m, w, a = (parts.get(k) or {} for k in ("tidy", "mishearings", "twins", "apply"))
    out = {}

    def put(label, value):
        if value is not None:
            out[label] = value
    put("interviews tidied", t.get("transcripts"))
    put("pieces", t.get("pieces"))
    put("pieces as the model tidied them (kept)", t.get("pieces kept", 0) if t else None)
    put("pieces put back to the wording as it was (reverted)", t.get("pieces reverted", 0) if t else None)
    put("pieces not sent (under four words, or written like a placeholder)",
        sum(v for k, v in t.items() if k.startswith("pieces left as they were")) if t else None)
    words, kept, same = t.get("words", 0), t.get("words in kept pieces", 0), t.get("words unchanged in kept pieces", 0)
    if words:
        put("words", words)
        put("share of the words in kept pieces (%)", round(100.0 * kept / words, 1))
    if kept:
        put("share of words changed in kept pieces (%)", round(100.0 * (kept - same) / kept, 1))
    for k in sorted(t):
        if k.startswith("reverted by: "):
            put(k, t[k])
    put("rows the model made for mishearings, put into your table in this run", m.get("into your table: rows added"))
    put(model.UNREVIEWED_COUNT, m.get(model.UNREVIEWED_COUNT))
    put("twins made", w.get("transcripts"))
    put("twins written afresh", w.get("twins written"))
    put("possible leftovers in the twins", w.get("possible leftovers"))
    put("possible leftovers when anonymising", a.get("possible leftovers"))
    put("transcripts not written when anonymising", a.get("transcripts not written"))
    return out


NEEDS_MODEL = ("the model", "mishearings", "tidy")      # the parts that ask the model on this computer


def run(prep, config, do, say=None, stop=None, version="", budget=None, pause=10, machine=None, wait=None,
        within=None, only=None):
    """The run. With `only` (one of PARTS; since 2.9.37) that part alone is done, as the run
    would do it: the model server is started first, and stopped after, only where the part asks
    the model. One part alone is not a run: it is not added to the record of runs, so the
    report stays that of the last whole run. `do` holds what the caller does on the project itself, each returning
    {ok, counts}: do["apply"](), do["project"](), do["qdpx"](), do["site"]().
    `say(done, of, what)` is told how far it has got; `stop()` true ends it between
    questions and between parts. `within(done, of, piece, pieces)` is told how far the part
    in hand is through the interviews, and tidying through the pieces of one interview:
    four numbers, for the page's progress bar. Since 3.1.0 every part gives them: transcripts in
    apply, interviews in twins and project, and the steps of the model, qdpx and site (with
    the pages of the site inside its steps). Returns {ok, stopped, why, at, parts, report, seconds}:
    counts and plain words about the program, nothing from a transcript."""
    say = say or (lambda *a: None)
    stop = stop or (lambda: False)
    within = within or (lambda *a: None)
    if only is not None and only not in PARTS:
        raise ValueError("There is no part of the run called '%s'. The parts are: %s." % (only, ", ".join(PARTS)))
    spot = [0, 0]                                      # the interview in hand, of how many
    budget = budget or tidying.PIECE_WORDS
    t0 = time.time()
    parts, took = {}, {}
    out = {"ok": False, "stopped": False, "why": "", "at": ""}
    server = modelserver.Running(config, machine, **({"wait": wait} if wait else {}))
    state = {}
    try:
        if only is None:
            model.thin_backups(prep.locked)            # older backups of the table go to backups/archive
    except OSError:
        pass

    class Halt(Exception):
        pass

    def part(name, fn):
        """One part, timed. A part that says it did not succeed ends the run there."""
        if stop():
            out.update(stopped=True, at=name)
            raise Halt()
        out["at"] = name
        spot[:] = [0, 0]
        within(0, 0, 0, 0)
        say(PARTS.index(name), len(PARTS), SAYS[name])
        t = time.time()
        r = fn()
        took[name] = int(time.time() - t)
        parts[name] = {k: v for k, v in (r.get("counts") or {}).items() if isinstance(v, (int, float))
                       and not isinstance(v, bool)}
        return r

    def with_model(name, fn):
        """A part that asks the model. If the server stops answering and it was Qualcite's,
        it is started again and the part goes on from what was answered."""
        while True:
            try:
                r = part(name, fn)
            except localmodel.Refused as err:
                r = {"ok": False, "why": str(err), "counts": {}}
            if r.get("why") and not stop():
                if server.again():
                    continue
                out.update(why="The model server stopped answering and could not be started again. %s What was "
                               "answered is kept: run again to go on." % r["why"])
                raise Halt()
            return r

    def begin():
        state.update(server.start(each=tick))          # Refused, in plain words, if there is no server to use
        return {"ok": True, "counts": {}}

    def inner(i, of, what):                            # progress inside a part: "tidying, 3 of 31"
        spot[:] = [i, of]
        within(i, of, 0, 0)
        say(PARTS.index(out["at"]), len(PARTS), "%s, %d of %d" % (SAYS[out["at"]], i + 1, of))

    def piece(j, n):                                   # and inside one interview, while it is tidied
        within(spot[0], spot[1], j, n)

    def tick(i, of, j=0, n=0):
        """3.1.0: how far a part with no interview-by-interview count of its own has got: item
        `i` of `of` is in hand (a transcript, an interview, or a step of the part), and, where
        `n`, it is `j` of `n` through that one. Numbers only."""
        if of <= 0 or not 0 <= i < of:
            return
        if spot != [i, of]:
            inner(i, of, "")
        if n > 0 and 0 <= j < n:
            within(i, of, j, n)

    def told(fn):
        """`fn` called with each=tick where it takes it (a test may give a plain function)."""
        try:
            takes = "each" in inspect.signature(fn).parameters
        except (TypeError, ValueError):
            takes = False
        return (lambda: fn(each=tick)) if takes else fn

    def alone():
        """One part by itself (`only`)."""
        if only in NEEDS_MODEL and only != "the model":
            state.update(server.start())               # not timed or counted as a part unless it is the part asked for
        if only == "the model":
            r = part("the model", begin)
        elif only == "mishearings":
            r = with_model("mishearings", lambda: draft.mishear_pass(prep, config, inner, stop, pause=pause))
        elif only == "tidy":
            r = with_model("tidy", lambda: tidying.run(prep, config, inner, stop, budget, pause, piece=piece))
        elif only == "twins":
            r = part("twins", lambda: twin.make(prep, each=tick))
        else:
            r = part(only, told(do[only]))
        if r.get("stopped"):
            out.update(stopped=True)
            raise Halt()
        if r.get("ok") is False:
            out.update(why=r.get("why") or "That part did not finish. Its counts say how far it got.")
            raise Halt()
        out.update(ok=True, at="")

    try:
        with draft.awake():
            try:
                if only is not None:
                    alone()
                    raise Halt()
                part("the model", begin)
                r = with_model("mishearings", lambda: draft.mishear_pass(prep, config, inner, stop, pause=pause))
                r = part("apply", told(do["apply"]))
                if not (r.get("counts") or {}).get("transcripts written"):
                    out.update(why="No transcript was anonymised, so there was nothing to tidy. Do the apply part "
                                   "by itself (step 4: click apply in the bar) to see what it says.")
                    raise Halt()
                r = with_model("tidy", lambda: tidying.run(prep, config, inner, stop, budget, pause, piece=piece))
                if r.get("stopped"):
                    out.update(stopped=True)
                    raise Halt()
                r = part("twins", lambda: twin.make(prep, each=tick))
                if not r.get("ok"):
                    out.update(why="No twin could be made. The counts say why.")
                    raise Halt()
                part("project", told(do["project"]))
                part("qdpx", told(do["qdpx"]))
                part("site", told(do["site"]))
                out.update(ok=True, at="")
            except draft.Stopped:
                out.update(stopped=True)
            except Halt:
                pass
            finally:
                server.stop()                          # only a server Qualcite started
    except localmodel.Refused as err:                  # no server, and none could be started
        out.update(why=str(err))
    seconds = int(time.time() - t0)
    if only is not None:                               # numbers only, to the project's records; not a run
        flat = {"%s: %s" % (only, k): v for k, v in (parts.get(only) or {}).items() if isinstance(v, int)}
        try:
            model.write_json(prep.p.path("records", "%s_part.json" % time.strftime("%Y%m%d-%H%M%S")),
                             {"step": "one part of the run: %s" % only, "ok": out["ok"], "counts": flat,
                              "when": model.now()})
        except OSError:
            pass
        return dict(out, parts=parts, report={}, seconds=seconds, only=only)
    rep = report(parts)
    rep["seconds"] = seconds
    made = {"when": model.now(), "ok": out["ok"], "stopped": out["stopped"], "stopped at": out["at"],
            "why": out["why"], "seconds": seconds, "seconds for each part": took, "qualcite": version,
            "model file": state.get("model_file", ""), "chosen in Phase 0": state.get("chosen"),
            "model file sha256": digest_of(config.model_file) if config.model_file else "",
            "sha256 of the model chosen in Phase 0": localmodel.CHOSEN_SHA256,
            "server build": state.get("build", ""), "context": state.get("context"),
            "server started by Qualcite": server.facts["started by Qualcite"],
            "server started again": server.facts["started again"],
            "server command (the key is read from a file and is not in it)": server.facts["command"],
            "prompts": {"mishearings": draft.MISHEAR, "tidy": tidying.PROMPT}, "seed": localmodel.SEED,
            "temperature": 0, "piece words": budget,
            "bounds": {"shrinkage": tidy.SHRINK, "alignment": tidy.ALIGN, "a share is judged from (words)":
                       tidy.LONG_ENOUGH, "new words in a row": tidy.RUN, "new words in a short passage":
                       tidy.SHORT_NEW, "not sent under (words)": tidying.LEAVE, "alike enough to be a mishearing":
                       draft.ALIKE},
            "report": rep, "parts": parts}
    try:
        rec = record(prep.locked)
        rec["runs"] = (rec["runs"] + [made])[-50:]
        draft._save(os.path.join(folder(prep.locked), "record.json"), rec)
    except OSError:
        pass
    # what crosses to the project folder: numbers only
    flat = {k: v for k, v in rep.items() if isinstance(v, int)}       # a share is worked out from the counts beside it
    for name, c in parts.items():
        for k, v in c.items():
            if isinstance(v, int):
                flat["%s: %s" % (name, k)] = v
    model.write_json(prep.p.path("records", "%s_run.json" % time.strftime("%Y%m%d-%H%M%S")),
                     {"step": "run", "ok": out["ok"], "counts": flat, "when": model.now()})
    return dict(out, parts=parts, report=rep, seconds=seconds)
