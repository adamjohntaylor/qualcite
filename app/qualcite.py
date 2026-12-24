#!/usr/bin/env python3
"""Qualcite - the workflow from raw Zoom transcripts to an anonymised, coded
project, its .qdpx file, and a research site with synced recordings.

Qualcite is the tool that makes these things; it does not present them. Its one
working page is the steps of the workflow (four since 3.1.0; docs/DESIGN-history.md
sections 13 and 16). The
site it builds is kept in a folder of its own and has a program of its own
(siteserve.py), which shows the interviews, plays the recordings and takes
coding.

Runs a small web server on this computer only (127.0.0.1) and opens the
interface in a browser. Standard library only; Python 3.8+. The table and the
anonymising are done by the scripts in app/pipeline, which need openpyxl.

    qualcite.py serve [--port 8791] [--open]
    qualcite.py new <project folder> --name NAME [--group CODE=Label ...] [--onedrive DIR]
    qualcite.py open <project folder>
    qualcite.py confirm-locked <project folder> [<locked store>]
    qualcite.py carry <project folder> --from FOLDER [--copy-recordings]
    qualcite.py backups <project folder>
    qualcite.py status <project folder>
    qualcite.py scan | build | check | codes | codes-undo | apply <project folder>
    qualcite.py add <project folder> --sheet S --term X --substitution Y [--form F]
    qualcite.py run <project folder> [--only PART]   (the unattended run, or one part of it)
    qualcite.py tidy <project folder> [--piece-words N] | twin | look | nvivo <project folder>
    qualcite.py sources <project folder> [--zoom-turns]
    qualcite.py handover <project folder>
    qualcite.py ai-export <project folder>
    qualcite.py ai-import <project folder> <codings.json> [--user NAME]
    qualcite.py export-qdpx <project folder> [<copy to this file>]
    qualcite.py import-qdpx <project folder> <file.qdpx> [--check]
    qualcite.py build-site <project folder>
    qualcite.py bundle <project folder> --to FOLDER --holders NAMES [--approval REF] [--no-zip]
    qualcite.py model [--setup] [--new-key] [--url http://127.0.0.1:9931] [--digest]
                      [--server FILE] [--model-file FILE]
    qualcite.py draft <project folder>          (the model on this computer adds to the scan)
    siteserve.py <site folder> [--open]         (the site's own program; see that file)

Every command also takes --machine FILE (default config/projects.json).

A project is two places (docs/DESIGN-history.md): the project folder, which holds
anonymised material only, and its locked store on OneDrive, which holds the
raw transcripts, the recordings, the Anonymisation Table and, since 1.9.0, the
site. Some steps of the Workflow page show real names (the suggestions and the
model's rows, in step 3). What the commands print about a project is counts.

This file is the one entry point: the web server and the command line. The
work is done by the modules beside it:

    model.py      the two places, the project file, the machine file, Prepare
    text.py       turns, and carrying positions to a newer wording
    study.py      codebook, codings and the views the pages show
    sources.py    each source's working text; tidying; carrying codings across
    media.py      recordings, by source id, from the locked store
    exchange.py   AI coding: the export and the import of codings
    handover.py   what is waiting for an AI; the instructions an AI is given; the second look
    paste.py      the copy-and-paste route to an AI: tidying and coding
    qdpx.py       the .qdpx file: the one writer, and the narrow reading back
    sitebuild.py  the site: pages of the project, written to the site's own folder
    bundle.py     a read-only copy of the site, with its recordings, for a co-researcher
    localmodel.py the language model on this computer: the one outgoing connection, loopback only
    tidy.py       the checks every answer of that model is put to
    draft.py      the table drafted by that model: what it finds, tied and given replacements by code
    restore.py    the real wording put back for the site; edits.py, a turn corrected on the site
    modelserver.py  starting and stopping the model server; unattended.py, the run
    tidying.py    the wording tidied by the model; twin.py, the anonymised twins; secondlook.py
    nvivo.py      the identifiable NVivo file with recordings
    answers.py    answers pasted back from the researcher's AI; gatehousedoor.py starts Gatehouse
    updatedoor.py starts the updater (the folder `updater`), which alone asks GitHub for a newer version
    wording.py    the fixed words of the pages and Help, read from app/ui/wording.txt and help.txt, which the researcher can edit
    siteserve.py  a built site's own program (not used by this file)
"""
import argparse
import bisect
from collections import Counter
import datetime
import importlib.util
import json
import mimetypes
import os
import re
import secrets
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

sys.dont_write_bytecode = True                    # keep __pycache__ out of the program folder
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
APP_DIR = os.path.dirname(os.path.abspath(__file__))   # <Qualcite>/app: this file, its modules, ui/, pipeline/
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import draft                                      # noqa: E402
import edits                                      # noqa: E402
import entry                                      # noqa: E402
import answers                                    # noqa: E402
import bundle                                     # noqa: E402
import exchange                                   # noqa: E402
import handover                                   # noqa: E402
import localmodel                                 # noqa: E402
import media                                      # noqa: E402
import model                                      # noqa: E402
import modelserver                                # noqa: E402
import paste                                      # noqa: E402
import nvivo                                      # noqa: E402
import secondlook                                 # noqa: E402
import qdpx                                       # noqa: E402
import sitebuild                                  # noqa: E402
import sources                                    # noqa: E402
import tidying                                    # noqa: E402
import twin                                       # noqa: E402
import unattended                                 # noqa: E402
import wording                                    # noqa: E402
import gatehousedoor                               # noqa: E402
import updatedoor                                 # noqa: E402
import window                                    # noqa: E402
from model import ModelError                      # noqa: E402
from study import Study                  # noqa: E402

VERSION = model.VERSION
DEFAULT_PORT = 8791        # not 8765: the AnonTranscripts UI uses that one
PORT_TRIES = 10            # if a port is taken by another program, the next ones are tried
KEY = secrets.token_urlsafe(24)     # made afresh at every start. Since 6.4.0 the page is given it only at the
                                    # address Qualcite itself opens, which carries a ticket (app/entry.py); the
TICKETS = entry.Tickets()           # page keeps it in the window's own session storage. No cookie is used.
LANDINGS = entry.Landings()         # where a ticket's address sends the browser on to (6.4.1)
WORD = {"is": ""}                   # what a second start must carry to have this Qualcite show itself
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".svg": "image/svg+xml",
         ".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
         ".m4a": "audio/mp4", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg",
         ".oga": "audio/ogg", ".aac": "audio/aac", ".flac": "audio/flac"}
NO_APPROVAL = ("The ethics approval reference is not entered, and a package is not written without it. "
               "Enter it on the Settings page, under This project.")


def approval_of(st):
    """The ethics approval reference a package is written under: the one kept in the project's
    settings (4.2.9), typed on the Settings page. A package is not written without one."""
    ref = st.approval()
    if not ref:
        raise ValueError(NO_APPROVAL)
    return bundle.clean(ref, "the ethics approval reference")


NO_STORE = ("Qualcite does not know where this project's locked store is on this computer. AI Coding and the .qdpx file work on "
            "the anonymised material in the project folder, so they are still available. The four steps of the Workflow page, deciding "
            "a second-look suggestion, and the site, which holds real names and is kept in the locked "
            "store, need it: use 'Confirm the locked store' on the Settings page.")


def have_module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


# ==========================================================================
# The projects open in this run
# ==========================================================================
class Desk:
    """The machine file and the projects opened from it."""

    def __init__(self, machine_file=None):
        self.machine_file = machine_file
        self.lock = threading.RLock()
        self.open = {}

    def machine(self):
        return model.Machine(self.machine_file)

    def study(self, pid):
        with self.lock:
            if pid not in self.open:
                root = self.machine().root_of(pid)
                if not root:
                    raise KeyError("No such project")
                st = Study(root)
                st.backup()
                self.open[pid] = st
                AUTO.touch(st)                         # the .qdpx file is brought up to date on opening
            return self.open[pid].fresh()

    def listing(self):
        m = self.machine()
        return {"projects": m.listing(), "version": VERSION, "onedrive": m.onedrive_root(),
                "locked_parent": model.LOCKED_PARENT}

    def create(self, d):
        with self.lock:
            m = self.machine()
            project, _locked = model.create_project(d.get("folder") or "", d.get("name") or "", d.get("groups") or [],
                                                    m, (d.get("onedrive") or "").strip().strip('"') or None)
            return project.id

    def open_folder(self, folder):
        with self.lock:
            project = model.Project(folder)           # refuses a 0.6.2 project, and says why
            self.machine().open(project)
            self.open.pop(project.id, None)
            return project.id

    def remove(self, pid):
        with self.lock:
            self.machine().forget(pid)
            self.open.pop(pid, None)

    def locked(self, st):
        return self.machine().locked_for(st.p)


DESK = Desk()


# Gatehouse: a program of its own, started and stopped from the Workflow page and
# never spoken to (app/gatehousedoor.py; docs/DESIGN-history.md section 18).
DOOR = gatehousedoor.Door()


def gate_place():
    """Where this computer keeps Gatehouse's settings and key, if not the usual folder (4.2.0)."""
    return DESK.machine().gatehouse_place()


def gate_place_set(folder):
    """4.2.0 (Adam: "Gatehouse's settings folder needs to be adjustable in Settings"): choose
    the folder, or with nothing typed go back to the usual one. The folder is checked here
    (never Qualcite's, a project's or a locked store's) and again by Gatehouse itself, which
    is asked how things stand there; only if it answers is the choice kept. Nothing is moved
    or copied. A Gatehouse that is running was started with the earlier folder, so it is stopped."""
    m = DESK.machine()
    old = m.gatehouse_place()
    new = m.set_gatehouse_place(folder)
    try:
        state = gatehousedoor.settings({"do": "state"}, new)
    except ValueError:
        m.d.pop("gatehouse_settings", None)
        if old:
            m.d["gatehouse_settings"] = old
        m.save()
        raise
    DOOR.stop_all()
    return dict(state, chosen=bool(new))


# ==========================================================================
# The language model on this computer (docs/DESIGN-history.md section 16)
# ==========================================================================
def model_config():
    return localmodel.Config(localmodel.config_path(DESK.machine_file))


def model_status(digest=False):
    """Facts about the model server, for the Settings page. The key is never among them.
    `can_start` is '' where Qualcite could start the server itself for a run, otherwise why not."""
    cfg = model_config()
    st = localmodel.status(cfg, digest)
    st["can_start"] = modelserver.can_start(cfg, DESK.machine()) if st["set_up"] else ""
    st["start_command"] = modelserver.shown(cfg) if st["set_up"] and cfg.server_program and cfg.model_file else ""
    st["last"] = modelserver.last(cfg)                 # how its last use went (5.0.0): the server is seldom running when the page looks
    return st


MODEL_TEST = threading.Lock()


def model_test():
    """Settings, 'Test the model now' (5.0.0, Adam): the server is started if none is running, asked
    what it is, and stopped again if Qualcite started it. Four things are checked, and they can
    only be checked while it runs: it answers, it takes Qualcite's key, it refuses a request
    without the key, and it is the model Qualcite was measured with (by name and by SHA-256).
    Nothing of a study is sent to it. What was found is kept (modelserver.note) and told."""
    cfg = model_config()
    if not (cfg.exists and cfg.key):
        raise ModelError("The language model is not set up on this computer yet.")
    if not MODEL_TEST.acquire(False):
        raise ValueError("The model is already being tested. Wait for that to finish.")
    try:
        checks, why, started = None, "", False
        try:
            with modelserver.Running(cfg, DESK.machine(), purpose="a test") as server:
                started = server.facts["started by Qualcite"]
                s = localmodel.status(cfg, True)
                checks = {k: s[k] for k in ("answering", "key_accepted", "asks_for_key", "chosen", "digest")}
                model_file = s["model_file"]
        except localmodel.Refused as err:
            why, model_file = str(err), ""
        ok = bool(checks) and checks["answering"] and checks["key_accepted"] and checks["asks_for_key"] is True \
            and bool(checks["chosen"]) and checks["digest"] == "matches"
        modelserver.note(cfg, "a test", ok, why, started, checks, model_file)
    finally:
        MODEL_TEST.release()
    return model_status()


def model_setup(d):
    """Make config/model.json and the key file, or change the address. Refuses, in
    plain words, any address that is not this computer."""
    try:
        cfg = model_config()
        for k, what in (("server", "the model server's program"), ("model_file", "the model file")):
            path = (d.get(k) or "").strip().strip('"') if isinstance(d.get(k), str) else ""
            if path and not os.path.isfile(path):
                raise ModelError("There is no file at the place given for %s." % what)
            if path and modelserver.in_onedrive(path, DESK.machine()):
                raise ModelError("Not kept: %s is in a OneDrive folder. The server and the model are kept "
                                 "outside OneDrive." % what)
        cfg.setup((d.get("url") or "").strip() or None, bool(d.get("new_key")),
                  d.get("server") if isinstance(d.get("server"), str) else None,
                  d.get("model_file") if isinstance(d.get("model_file"), str) else None)
    except localmodel.Refused as err:
        raise ModelError(str(err))
    return model_status()


MODEL_LINES = (("set_up", "set up on this computer"), ("answering", "the server is answering"),
               ("key_accepted", "it takes Qualcite's key"), ("asks_for_key", "it refuses a request without the key"))


def model_tested(last):
    """qualcite.py model --test: what the test found, in lines; 0 where every check passed."""
    checks = last.get("checks") or {}
    print("The language model on this computer, tested")
    for k, label in (("answering", "the server started and answers"), ("key_accepted", "it takes Qualcite's key"),
                     ("asks_for_key", "it refuses a request without the key"),
                     ("chosen", "it is the model Qualcite was measured with")):
        print("  %-40s %s" % (label, "yes" if checks.get(k) is True else "NO"))
    print("  %-40s %s" % ("the model file's SHA-256", checks.get("digest") or "not checked"))
    if last.get("why"):
        print("  " + last["why"])
    print("The model works." if last.get("ok") else "The model does NOT work on this computer yet.")
    return 0 if last.get("ok") else 1


def cmd_model(a):
    """qualcite.py model: set up, and say how things stand. Facts only; never the key."""
    try:
        if a.setup or a.new_key or a.url or a.server is not None or a.model_file is not None:
            model_setup({"url": a.url, "new_key": a.new_key, "server": a.server, "model_file": a.model_file})
        if a.test:                                       # as 'Test the model now' on the Settings page (6.1.0)
            return model_tested(model_test().get("last") or {})
        st = model_status(a.digest)
    except (localmodel.Refused, ModelError, ValueError) as err:
        print("Not done. %s" % err)
        return 1
    yes = {True: "yes", False: "NO", None: "not known"}
    print("The language model on this computer")
    print("  %-40s %s" % ("address", st["address"]))
    for k, label in MODEL_LINES:
        print("  %-40s %s" % (label, yes[st[k]]))
    if st["model_file"]:
        print("  %-40s %s (%s)" % ("model file", st["model_file"], "the model chosen in Phase 0" if st["chosen"]
                                   else "NOT the model chosen in Phase 0, which is %s" % st["chosen_file"]))
        print("  %-40s %s; %s" % ("context; slots", st["context"], st["slots"]))
    if st["digest"]:
        print("  %-40s %s" % ("the file's SHA-256 against Phase 0's", st["digest"]))
    if st["why"]:
        print("  " + st["why"])
    if st["set_up"]:
        print("  %-40s %s" % ("Qualcite can start the server itself", "yes" if not st["can_start"] else
                              "NO. " + st["can_start"]))
        print("Start the model server with these words added to its command:\n  --api-key-file \"%s\"" % st["key_file"])
    else:
        print("Not set up yet. Run:  qualcite.py model --setup")
    return 0 if st["set_up"] and st["answering"] and st["key_accepted"] and st["asks_for_key"] else 1


class Drafting:
    """The model on this computer reading the raw transcripts of one project, in the
    background (app/draft.py). One at a time for each project. What is kept here, and
    what the page is told, is how far it has got and counts: nothing from a transcript."""

    def __init__(self):
        self.guard = threading.Lock()
        self.jobs = {}

    def status(self, st):
        with self.guard:
            j = dict(self.jobs.get(st.p.id) or {})
        j.pop("thread", None)
        j.pop("stop", None)
        locked = DESK.locked(st)
        last = draft.last_run(locked) if locked else None
        return {"running": bool(j.get("running")), "done": j.get("done", 0), "of": j.get("of", 0),
                "what": j.get("what", ""), "error": j.get("error", ""), "counts": j.get("counts"),
                "stopping": bool(j.get("stopping")),
                "last": {k: last[k] for k in ("when", "stopped", "model file", "counts")} if last else None}

    def start(self, st):
        if not DESK.locked(st):
            raise ModelError(NO_STORE)
        if not have_module("openpyxl"):
            raise ValueError(NEEDS_OPENPYXL)
        prep = model.Prepare(st.p, DESK.machine())
        prep.no_chat_in_raw()
        try:
            localmodel.ready(model_config())             # said at once, in plain words, if the model is not there
        except localmodel.Refused as err:
            raise ModelError("%s Nothing was sent to it. The Settings page says how the language model on this "
                             "computer stands." % err)
        first = handover.next_marker(st)
        if RUNNING.is_running(st) or LOOKING.is_running(st):
            raise ValueError("The model is already at work on this project. Wait for it to finish, or stop it.")
        with self.guard:
            if (self.jobs.get(st.p.id) or {}).get("running"):
                raise ValueError("The model is already reading this project's transcripts.")
            stop = threading.Event()
            job = self.jobs[st.p.id] = {"running": True, "done": 0, "of": 0, "what": "starting", "error": "",
                                        "counts": None, "stop": stop, "stopping": False}

        def say(done, of, what):
            job.update(done=done, of=of, what=what)

        def work():
            try:
                r = draft.run(prep, model_config(), say, stop.is_set, first)
                job.update(counts=r["counts"], what="stopped" if r["stopped"] else "finished")
            except (localmodel.Refused, ModelError, ValueError, OSError) as err:
                job.update(error=str(err))
            except Exception as err:                     # the background must not die silently
                job.update(error="Stopped by a fault in Qualcite (%s). What was read is kept." % type(err).__name__)
            finally:
                job.update(running=False, stopping=False)
        t = threading.Thread(target=work, daemon=True)
        job["thread"] = t
        t.start()
        return self.status(st)

    def stop(self, st):
        with self.guard:
            j = self.jobs.get(st.p.id)
            if j and j.get("running"):
                j["stop"].set()
                j["stopping"] = True
        return self.status(st)

    def wait(self, st, timeout=None):
        j = self.jobs.get(st.p.id)
        if j and j.get("thread"):
            j["thread"].join(timeout)


DRAFTING = Drafting()


def run_parts(st):
    """What the unattended run does on the project itself (app/unattended.py), each part
    under the project's lock and each giving back {ok, counts}."""
    def apply(each=None):                              # each: how far, for the page's bar (3.1.0)
        with st.lock:
            st.fresh()
            return prep_do(st, "apply", {}, each)

    def project(each=None):
        with st.lock:
            st.fresh()
            r = prep_do(st, "finish", {"mode": "auto"}, each)
            st.mtime = st.stamp()
            return r

    def the_qdpx(each=None):
        r = qdpx.write(st, VERSION, each=each)
        return {"ok": not r.get("error") and bool(r.get("file")), "counts": r.get("counts") or {}}

    def site(each=None):
        with st.lock:
            st.fresh()
        r = site_build(st, each)
        return {"ok": True, "counts": r.get("counts") or {}}
    return {"apply": apply, "project": project, "qdpx": the_qdpx, "site": site}


def run_check(st, only=None):
    """Said at once, in plain words, if the run cannot start. Returns the Prepare to run with.
    For one part alone (`only`), the model is asked after only where that part uses it."""
    if only is not None and only not in unattended.PARTS:
        raise ValueError("There is no part of the run called '%s'." % only)
    if not DESK.locked(st):
        raise ModelError(NO_STORE)
    if not have_module("openpyxl"):
        raise ValueError(NEEDS_OPENPYXL)
    prep = model.Prepare(st.p, DESK.machine())
    prep.no_chat_in_raw()
    if not prep.n_raw():
        raise ModelError("There are no Zoom .vtt transcripts in the locked store's 'raw' folder yet.")
    if not os.path.isfile(prep.table):
        raise ModelError("There is no Anonymisation Table yet. Draft the table and check it first.")
    if only is not None and only not in unattended.NEEDS_MODEL:
        return prep
    cfg = model_config()
    st_ = localmodel.status(cfg)
    if st_["answering"]:
        try:
            localmodel.ready(cfg)
        except localmodel.Refused as err:
            raise ModelError("%s Nothing was sent to it. The Settings page says how the language model on this "
                             "computer stands." % err)
    else:
        why = modelserver.can_start(cfg, DESK.machine())
        if why:
            raise ModelError("%s Nothing was sent anywhere. The Settings page says how the language model on this "
                             "computer stands." % why)
    return prep


def run_now(st, say=None, stop=None, budget=None, within=None, only=None):
    """The unattended run, or one part of it alone (`only`), in this thread. Counts and plain
    words come back."""
    prep = run_check(st, only)
    return unattended.run(prep, model_config(), run_parts(st), say, stop, VERSION, budget, machine=DESK.machine(),
                          within=within, only=only)


class Running:
    """The unattended run of one project, in the background (app/unattended.py): from the
    table as the researcher settled it to a built site. One at a time for each project, and
    never while the model is drafting the table. What is kept here, and what the page is
    told, is how far it has got and counts: nothing from a transcript."""
    KEEP = ("when", "ok", "stopped", "stopped at", "why", "seconds", "seconds for each part", "qualcite",
            "model file", "chosen in Phase 0", "model file sha256", "sha256 of the model chosen in Phase 0",
            "server build", "context", "server started by Qualcite", "server started again",
            "server command (the key is read from a file and is not in it)", "prompts", "seed", "temperature",
            "piece words", "bounds", "report", "parts")

    def __init__(self):
        self.guard = threading.Lock()
        self.jobs = {}

    def last(self, locked):
        return unattended.last_run(locked)

    def do(self, st, prep, say, stop, within=None, only=None):
        """The work itself, in the background thread. Returns (finished, why not), and for one
        part alone its counts as well."""
        r = unattended.run(prep, model_config(), run_parts(st), say, stop, VERSION, machine=DESK.machine(),
                           within=within, only=only)
        if only is not None:
            return r["ok"], r["why"], {"part": only, "ok": r["ok"], "stopped": r["stopped"],
                                       "counts": r["parts"].get(only) or {}, "seconds": r["seconds"]}
        return r["ok"], r["why"]

    def is_running(self, st):
        with self.guard:
            return bool((self.jobs.get(st.p.id) or {}).get("running"))

    def status(self, st):
        with self.guard:
            j = dict(self.jobs.get(st.p.id) or {})
        locked = DESK.locked(st)
        last = self.last(locked) if locked else None
        return {"running": bool(j.get("running")), "done": j.get("done", 0), "of": j.get("of", 0),
                "what": j.get("what", ""), "error": j.get("error", ""), "stopping": bool(j.get("stopping")),
                "inner": j.get("inner", 0), "inner_of": j.get("inner_of", 0), "piece": j.get("piece", 0),
                "pieces": j.get("pieces", 0),      # for the progress bar: interviews, and pieces of one
                "only": j.get("only") or "",       # one part being done by itself, and what the last such part counted
                "one": j.get("one"),
                "last": {k: last[k] for k in self.KEEP if k in last} if last else None}

    def start(self, st, only=None):
        if DRAFTING.status(st)["running"]:
            raise ValueError("The model is reading this project's transcripts to draft the table. Wait for it "
                             "to finish, or stop it.")
        for other in (RUNNING, LOOKING):
            if other is not self and other.is_running(st):
                raise ValueError("The model is already at work on this project. Wait for it to finish, or stop it.")
        prep = run_check(st, only) if only is not None else run_check(st)
        with self.guard:
            if (self.jobs.get(st.p.id) or {}).get("running"):
                raise ValueError("That is already going for this project.")
            stop = threading.Event()
            job = self.jobs[st.p.id] = {"running": True, "done": 0, "of": len(unattended.PARTS), "what": "starting",
                                        "error": "", "stop": stop, "stopping": False, "only": only or "", "one": None}

        def say(done, of, what):
            job.update(done=done, of=of, what=what)

        def within(i, n, piece, pieces):
            job.update(inner=i, inner_of=n, piece=piece, pieces=pieces)

        def work():
            try:
                if only is not None:
                    ok, why, one = self.do(st, prep, say, stop.is_set, within, only)
                    job.update(one=one)
                else:
                    ok, why = self.do(st, prep, say, stop.is_set, within)
                job.update(what="finished" if ok else "stopped", error=why)
            except (localmodel.Refused, ModelError, ValueError, OSError) as err:
                job.update(error=str(err))
            except Exception as err:                     # the background must not die silently
                job.update(error="Stopped by a fault in Qualcite (%s). What was done is kept: run again to go on."
                                 % type(err).__name__)
            finally:
                job.update(running=False, stopping=False)
        t = threading.Thread(target=work, daemon=True)
        job["thread"] = t
        t.start()
        return self.status(st)

    def stop(self, st):
        with self.guard:
            j = self.jobs.get(st.p.id)
            if j and j.get("running"):
                j["stop"].set()
                j["stopping"] = True
        return self.status(st)

    def wait(self, st, timeout=None):
        j = self.jobs.get(st.p.id)
        if j and j.get("thread"):
            j["thread"].join(timeout)


def look_now(st, prep, say=None, stop=None):
    """The second look at the twins, in this thread: the model server is used as found or
    started and stopped by Qualcite, as in the run. Counts come back."""
    with modelserver.Running(model_config(), DESK.machine(), purpose="a second look at the anonymised copies"):
        with st.lock:
            st.fresh()
            first = handover.next_marker(st)
        return secondlook.run(prep, st, model_config(), say, stop, first)


class Looking(Running):
    """The second look at the twins by the model on this computer, in the background
    (app/secondlook.py). Counts only are kept and told."""
    KEEP = ("when", "stopped", "model file", "counts")

    def last(self, locked):
        return secondlook.last_run(locked)

    def __init__(self):
        Running.__init__(self)
        self.then = set()                      # projects whose AI export is to be written when the look ends
        self.wrote = {}                        # project id: True once that export has been written

    def start(self, st, then_export=False):
        (self.then.add if then_export else self.then.discard)(st.p.id)
        self.wrote.pop(st.p.id, None)
        try:
            return self.status(st, Running.start(self, st))
        except Exception:
            self.then.discard(st.p.id)
            raise

    def status(self, st, d=None):
        d = d or Running.status(self, st)
        return dict(d, for_export=st.p.id in self.then and d["running"], exported=bool(self.wrote.get(st.p.id)))

    def do(self, st, prep, say, stop, within=None):
        then = st.p.id in self.then
        try:
            look_now(st, prep, say, stop)
        except draft.Stopped:
            self.then.discard(st.p.id)
            return False, ""
        st.mtime = st.stamp()
        if not then:
            return True, ""
        # the look was started by 'Write the AI export': write it now, if nothing waits for the researcher
        self.then.discard(st.p.id)
        try:
            with st.lock:
                st.fresh()
                export_gate(st)
                names_swept(st)
                handover.ready_code(st, VERSION)
        except ValueError as err:
            return True, str(err)
        self.wrote[st.p.id] = True
        return True, ""


RUNNING = Running()
LOOKING = Looking()


class Keeper:
    """Keeps each open project's .qdpx file current (docs/DESIGN-history.md section 10).

    Every change made through the app touches the project; a moment after the last
    touch the file is written in the background, under another name, and moved into
    place. A request never waits for it, and a half-written file is never left under
    the file's own name. If nothing of substance changed, nothing is written."""
    DELAY = 1.5                                     # seconds after the last change

    def __init__(self):
        self.guard = threading.Lock()
        self.timers, self.busy, self.said, self.errors = {}, set(), {}, {}

    def touch(self, st):
        pid = st.p.id
        with self.guard:
            old = self.timers.pop(pid, None)
            if old:
                old.cancel()
            t = threading.Timer(self.DELAY, self._run, [pid])
            t.daemon = True
            self.timers[pid] = t
            t.start()

    def _run(self, pid):
        with self.guard:
            if self.timers.get(pid) is threading.current_thread():
                del self.timers[pid]
        st = DESK.open.get(pid)
        if st is not None:
            self.now(st)

    def now(self, st):
        """Write the file now if the project has changed. Never raises."""
        pid = st.p.id
        with self.guard:
            self.busy.add(pid)
        try:
            with st.lock:
                st.fresh()
            r = qdpx.write(st, VERSION)
            if r.get("changed") or pid not in self.said:
                self.said[pid] = r.get("problems") or []
            self.errors.pop(pid, None)
            return r
        except Exception as err:                     # the background must not die; the page is told
            self.errors[pid] = "The .qdpx file could not be written (%s)." % type(err).__name__
            return {}
        finally:
            with self.guard:
                self.busy.discard(pid)

    def flush(self, st):
        with self.guard:
            old = self.timers.pop(st.p.id, None)
            if old:
                old.cancel()
        return self.now(st)

    def status(self, st):
        pid = st.p.id
        d = qdpx.record(st.p)
        d.pop("fingerprint", None)
        with self.guard:
            d["pending"] = pid in self.timers or pid in self.busy
        d["package"] = bool(qdpx.validator().available())
        d["problems"] = self.said.get(pid, [])
        d["error"] = self.errors.get(pid) or d.get("error") or ""
        return d


AUTO = Keeper()

# Qualcite in a window of its own (6.0.0; app/window.py). OWN says whether this run was
# started so, and at what address; IN_HAND counts the changes being made at this moment.
WINDOW = window.Window()
OWN = {"on": False, "shown": 0.0}
IN_HAND = {"n": 0}
IN_HAND_GUARD = threading.Lock()
OUTSIDE = ("https://", )                          # what a link out of Qualcite's window may open in the browser


def busy(own=0):
    """True while Qualcite is doing something that closing its window must not cut short:
    a draft, a run or one part of it, a second look, a package being written, the .qdpx
    file being brought up to date, or a change a page has asked for and not yet had its
    answer to (building the site is one of those). `own`: the changes in hand that are the
    asker's own request (1 where a request asks this of itself). Since 6.5.0 an update being
    made ready counts too: closing the window does not cut it short."""
    for kind in (DRAFTING, RUNNING, LOOKING, BUNDLING):
        if any(j.get("running") for j in list(kind.jobs.values())):
            return True
    with AUTO.guard:
        if AUTO.timers or AUTO.busy:
            return True
    return IN_HAND["n"] > own or UPDATING.state != "idle"


# ==========================================================================
# A newer version (6.5.0): asked for by the updater, a program apart (app/updatedoor.py)
# ==========================================================================
UPDATING = updatedoor.Update()
NOT_NOW = " Nothing has been changed. Check again when that is done."


def update_blocked(port, own=0):
    """Why an update cannot be made at this moment, in plain words naming what to finish or
    close first; '' where it can. The test that stops the window closing during work, and
    what that test does not cover: Gatehouse open, a built site open, another Qualcite."""
    for kind, what in ((DRAFTING, "The table is being drafted"), (RUNNING, "The project is being built (step 4)"),
                       (LOOKING, "The anonymised copies are being checked"), (BUNDLING, "A package is being written")):
        if any(j.get("running") for j in list(kind.jobs.values())):
            return what + ". Wait until it has finished, or stop it."
    with AUTO.guard:
        if AUTO.timers or AUTO.busy:
            return "The .qdpx file is being brought up to date. Try again in a moment."
    if IN_HAND["n"] > own:
        return "Qualcite is in the middle of something (a site being built, the model being tested, files being added). Wait until it has finished."
    if DOOR.any_open():
        return "Gatehouse is open. Stop Gatehouse first, on the Workflow page."
    # Each running Qualcite and each open site keeps a file named for its port while it runs. One that was
    # stopped by force leaves its file behind, so each port named is asked, all at once, the newest files only.
    folder, named = entry.run_folder(), []
    try:
        for name in os.listdir(folder):
            m = re.match(r"(site|qualcite)-(\d{2,5})\.txt$", name)
            if m and not (m.group(1) == "qualcite" and int(m.group(2)) == port):
                named.append((os.path.getmtime(os.path.join(folder, name)), m.group(1), int(m.group(2))))
    except OSError:
        pass
    found = []

    def ask(kind, at):
        there = asked_on(at, "/_qualcite/ping" if kind == "site" else "/api/ping")
        if there.get("app") == ("Qualcite site" if kind == "site" else "Qualcite"):
            found.append(kind)
    threads = [threading.Thread(target=ask, args=(kind, at), daemon=True) for _when, kind, at in sorted(named)[-80:]]
    for t in threads:
        t.start()
    for t in threads:
        t.join(4)
    if "site" in found:
        return "A site Qualcite built is open. Close its window first."
    if "qualcite" in found:
        return "Another Qualcite is running on this computer. Close it first."
    return ""


def update_go(httpd):
    """The second press. Nothing the page sends is read: the updater asks GitHub again which
    version is the latest. Refused while anything is under way."""
    port = httpd.server_port
    why = update_blocked(port, own=1)
    if why:
        raise ValueError(why)

    def ready(work):
        why = update_blocked(port)                       # something may have been started while it was made ready
        if why:
            return UPDATING.fail(why + NOT_NOW)
        mode = "window" if OWN["on"] or QUIET["on"] else "console"
        UPDATING.hand_over(work, os.getpid(), mode)
        time.sleep(2.5)                                  # long enough for the page to ask once more and say so
        if OWN["on"]:
            window.close(WINDOW.pid())
        httpd.shutdown()
    return UPDATING.begin(ready)


# ==========================================================================
# The site: Qualcite builds it into a folder of its own and does not show it
# ==========================================================================
def site_dir(st):
    return DESK.machine().site_for(st.p)


def site_build(st, each=None):
    """Build the site into the locked store. It holds real names (docs/DESIGN-history.md
    section 15), so it is written there and nowhere else. What comes back is counts."""
    m = DESK.machine()
    locked = m.locked_for(st.p)
    folder = m.site_for(st.p)
    model.check_site_place(st.p, folder, locked, m.onedrive_root())
    return sitebuild.build(st, folder, VERSION, DESK.machine_file, locked=locked, each=each)


def nvivo_build(st):
    """Step 6: the identifiable NVivo file with synchronised recordings, written in the
    locked store (app/nvivo.py). What comes back is counts."""
    locked = DESK.machine().locked_for(st.p)
    if not locked:
        raise ModelError(NO_STORE)
    return nvivo.write(st, locked, VERSION)


def nvivo_status(st):
    with st.lock:
        return nvivo.status(st, DESK.machine().locked_for(st.p))


def site_status(st):
    m = DESK.machine()
    d = sitebuild.status(st, site_dir(st), m.locked_for(st.p))
    d["earlier"] = m.earlier_sites(st.p)
    return d


class Bundling:
    """Writing a bundle (bundle.py) in the background: it copies every recording, which
    for a real study is gigabytes. The page asks how far it has got; numbers only, and
    the folder it was written to once it is done."""

    def __init__(self):
        self.guard = threading.Lock()
        self.jobs = {}

    def status(self, st):
        j = self.jobs.get(st.p.id) or {}
        locked = DESK.machine().locked_for(st.p)
        return {"running": bool(j.get("running")), "what": j.get("what") or "", "error": j.get("error") or "",
                "stage": j.get("stage", 0), "stages": j.get("stages") or [], "fill": j.get("fill", 0.0),
                "bytes": j.get("bytes", 0), "of_bytes": j.get("of_bytes", 0), "item": j.get("item", 0),
                "items": j.get("items", 0), "last": j.get("last"),
                "store": bool(locked), "written": bundle.written(locked)}

    def start(self, st, d):
        m = DESK.machine()
        locked = m.locked_for(st.p)
        if not locked:
            raise ModelError(NO_STORE)
        # Checked here, before anything is started, so a wrong answer is said at once.
        approval = approval_of(st)                       # from the Settings page since 4.2.9, not typed here
        holders = bundle.clean(d.get("holders"), "who may hold this copy")
        dest = bundle.check_place(st.p, (d.get("folder") or "").strip().strip('"'), locked, m.site_for(st.p))
        with self.guard:
            if (self.jobs.get(st.p.id) or {}).get("running"):
                raise ValueError("A bundle is already being written for this project. Wait for it to finish.")
            zip_too = d.get("zip", True) is not False
            job = self.jobs[st.p.id] = {"running": True, "what": "starting", "error": "", "last": None,
                                        "stage": 0, "stages": list(bundle.STAGES if zip_too else bundle.STAGES[:-1]),
                                        "fill": 0.0}

        def say(info):                                   # bundle.Progress: the stage, how full, in words
            job.update(info)

        def work():
            try:
                job["last"] = bundle.write(st, locked, dest, approval, holders, VERSION,
                                           make_zip=zip_too, site_dir=m.site_for(st.p),
                                           each=say)
                job.update(what="finished")
            except (ModelError, ValueError, OSError) as err:
                job.update(error=str(err))
            except Exception as err:                     # the background must not die silently
                job.update(error="Stopped by a fault in Qualcite (%s). Nothing was left half-written." % type(err).__name__)
            finally:
                job.update(running=False)
        t = threading.Thread(target=work, daemon=True)
        job["thread"] = t
        t.start()
        return self.status(st)

    def wait(self, st, timeout=None):
        j = self.jobs.get(st.p.id)
        if j and j.get("thread"):
            j["thread"].join(timeout)

    def open(self, st, n, what):
        """Open a bundle's folder, or the folder its zip is in, in File Explorer."""
        try:
            b = bundle.written(DESK.machine().locked_for(st.p))[int(n)]
        except (IndexError, ValueError, TypeError):
            raise ValueError("That bundle is not in the list.")
        target = b["folder"] if what == "folder" else os.path.dirname(b.get("zip") or b["folder"])
        if not os.path.isdir(target):
            raise ValueError("That folder is no longer there.")
        if hasattr(os, "startfile"):
            os.startfile(target)
            return {"opened": True}
        return {"opened": False}


BUNDLING = Bundling()


def site_open(st):
    """Start the site's own program, in a window of its own, from the site's folder.
    Qualcite hands over and takes no further part."""
    folder = site_dir(st)
    if not sitebuild.record(st.p, folder)["exists"]:
        raise ValueError("The site has not been built yet. Click Build the site first.")
    launcher = os.path.join(folder, sitebuild.LAUNCHER)
    if hasattr(os, "startfile") and os.path.isfile(launcher):
        os.startfile(launcher)                       # Windows: as if it were double-clicked
        return {"opened": True}
    import subprocess
    args = [sys.executable, "-B", os.path.join(APP_DIR, "siteserve.py"), folder, "--open"]
    if DESK.machine_file:
        args += ["--machine", DESK.machine_file]
    subprocess.Popen(args, cwd=model.PROGRAM, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"opened": True}


def summary(st):
    s = st.summary()
    locked = DESK.locked(st)
    states = media.states(st.p, locked)
    for src in s["sources"]:
        src["media"] = states.get(src["id"], {"state": "none", "kind": None})
    s.update(version=VERSION, locked_known=bool(locked), locked_why="" if locked else NO_STORE,
             say={"code": handover.say(st, "code")})
    return s


# ==========================================================================
# Prepare, as the page and the command line use it
# ==========================================================================
def prep_status(st):
    m = DESK.machine()
    locked = m.locked_for(st.p)
    d = {"locked_known": bool(locked), "locked": locked, "why": "", "suggested": m.suggested_locked(st.p),
         "openpyxl": have_module("openpyxl"), "files": sources.files_status(st),
         "groups": [g["code"] for g in st.p.groups],
         "no_group": len([s for s in st.p.ungrouped() if not s.get("missing")]),
         "not_identified": len(st.p.unidentified()),
         "route": routes(st),
         "raw": 0, "recordings": 0, "review": False, "table": False, "with_recording": 0, "interviews": 0, "decisions": 0,
         "inbox": 0, "audio": 0, "chat": 0, "misplaced": 0,
         "say": {"code": handover.say(st, "code")},
         "suggestions": suggestions_view(st), "held": [], "made": [], "undo": [], "draft": DRAFTING.status(st),
         "run": RUNNING.status(st), "tidied": {}, "unreviewed": handover.n_unreviewed(st),
         "look": dict(LOOKING.status(st), state=secondlook.state(st))}
    if not locked:
        d["why"] = NO_STORE
        return d
    d["held"] = edits.held(st, locked)               # for this screen only: the words are never written here
    d["made"] = made_rows(st)                        # likewise: rows the local model put into the table
    d["undo"] = undo_rows(st)
    d["unreviewed"] = len(d["made"])
    note_holds(st, d["unreviewed"], len(d["suggestions"]["rows"]))     # two numbers, for Gatehouse
    try:
        prep = model.Prepare(st.p, m)
        s = prep.status()
        d["tidied"] = tidying.state(prep)            # two numbers: raw transcripts, and those tidied with the table as it is
    except ModelError as err:
        d.update(locked_known=False, why=str(err))
        return d
    d.update(raw=s["raw transcripts"], recordings=s["recordings"], review=s["review workbook"], table=s["table"],
             inbox=s["inbox"], audio=s["audio"], chat=s["chat"], misplaced=s["misplaced"],
             decisions=model.Prepare(st.p, m).n_decisions())
    states = media.states(st.p, locked)
    d["with_recording"] = len([1 for v in states.values() if v["state"] in ("ok", "online")])
    d["interviews"] = len(states)              # interviews in the project: a transcript in raw is not one until the run
    return d


ROUTES = {"code": ("claude", "paste", "none")}


def routes(st):
    """How the one job an outside AI can be given, coding, is being done in this project:
    with Claude, by copy and paste, or with no AI. A working choice the researcher
    makes on the Workflow page; it is not a record of what an ethics approval allows."""
    kept = st.settings.get("route") or {}
    out = {}
    for job, allowed in ROUTES.items():
        v = kept.get(job)
        out[job] = v if v in allowed else "claude"
    return out


def raw_without(st):
    """The one thing the hand-over report takes from the locked store: how many raw
    transcripts have no anonymised transcript. A number, or None where the store is
    not known on this computer."""
    m = DESK.machine()
    if not m.locked_for(st.p):
        return None
    try:
        return model.Prepare(st.p, m).n_not_anonymised()
    except (ModelError, OSError):
        return None


def handover_report(st):
    r = handover.report(st, raw_without(st))
    r.update(paste=paste.status(st), locked_known=bool(DESK.locked(st)), version=VERSION)
    return r


NEEDS_STORE = ("A suggestion is decided on a computer that has the project's locked store, because "
               "each decision is recorded there. Use 'Confirm the locked store' on the Settings page.")
NEEDS_OPENPYXL = ("This step needs the Python package openpyxl. Double-click "
                  "Install-pipeline-requirements.cmd in the tools folder inside the Qualcite folder, "
                  "then try again.")


def suggestions_view(st, shown=None):
    """The waiting rows of the local model, each judged before it can be accepted
    (handover.annotate). Where this computer has the locked store, the judging also uses
    the table (replacements on the Third parties sheet, phrases it already holds) and the raw
    transcripts (how often a phrase occurs). All of that is worked out here, for the
    researcher's own screen; none of it is written to the project folder."""
    sg = handover.waiting(st)
    extra = {}
    m = DESK.machine()
    local = draft.rows(m.locked_for(st.p))           # the local model's rows: raw wording, from the locked store,
    if local:                                        # for this screen only
        n = Counter(r["same_as"] for r in local if r["same_as"])
        for r in local:
            r["group"] = n.get(r["same_as"], 1) if r["same_as"] else 1
        sg["rows"] = local
    sg["local"] = len(local)
    if m.locked_for(st.p):
        sg["accepted"] = int(draft.record(m.locked_for(st.p)).get("accepted", 0))    # of the local model's rows
    sg["undo"] = draft.decisions(m.locked_for(st.p))
    if local and have_module("openpyxl"):            # each of the model's rows in the sentence it stands in
        try:
            prep = model.Prepare(st.p, m)
            at = prep._pipeline()
            texts = _raw_cues(prep, at)
            for r in local:
                r["context"], r["places"] = _contexts(prep, at, r["term"], at.parse_only(r["only"]), texts)
        except (ModelError, OSError):
            pass
    if sg["rows"] and m.locked_for(st.p) and have_module("openpyxl"):
        try:
            prep = model.Prepare(st.p, m)
            words = prep.table_words()
            extra = {"third": words["third"], "terms": words["terms"],
                     "counts": prep.raw_counts([r["term"] for r in sg["rows"]])}
        except (ModelError, OSError):
            extra = {}
    return handover.annotate(st, sg, shown=shown, **extra)


def suggest_do(st, d):
    """Accept, reject or change one row the local model suggested. An accepted row goes into
    the table in the locked store with the phrase word for word as the original. Either way
    the phrase and the decision are written to a record in the locked store before the row
    leaves the list."""
    action = d.get("action")
    if action == "accept-all":
        return suggest_all(st, d)
    if action == "reject-in-table":
        return suggest_reject_in_table(st, d)
    row_id = d.get("id") or ""
    # quick: the page has taken the row off its own list already and wants only the outcome, so the
    # whole list is not worked out again for it (hundreds of rows, on every click)
    quick = bool(d.get("quick"))

    def back(r):
        if quick and "need" not in r:
            return dict(r, undo=draft.decisions(DESK.locked(st)))
        return dict(r, suggestions=suggestions_view(st))
    if action == "undo":
        return _sug_undo(st, row_id)
    found = _find_row(st, row_id)
    if action not in ("accept", "reject", "edit"):
        raise KeyError("action")
    if not DESK.locked(st):
        raise ModelError(NEEDS_STORE)
    prep = model.Prepare(st.p, DESK.machine())
    if action == "reject":
        prep.note_decision("rejected" + _by(found), found, who=st.coder())
        kept_row = draft.stored_row(prep.locked, row_id)
        _sug_reject(st, prep, found)
        if kept_row:
            draft.note_decision(prep.locked, row_id, "rejected", kept_row)
        return back({"ok": True, "rejected": True})
    if action == "edit":
        sub = " ".join(str(d.get("substitution") or "").split())[:200]
        if not sub:
            raise ValueError("Say what the phrase is to be replaced with.")
        prep.can_note_decision()
        changed, others = draft.edit(prep.locked, row_id, sub, group=bool(d.get("group")))
        for was in changed:
            prep.note_decision("replacement changed (was: %s)" % (was["substitution"] or "nothing"), was,
                               was["sheet"], sub, st.coder())
        return {"ok": True, "edited": len(changed), "others": others, "suggestions": suggestions_view(st)}
    shown = {row_id: {"sheet": d.get("sheet"), "substitution": d.get("substitution")}}
    row = next(r for r in suggestions_view(st, shown)["rows"] if r["id"] == row_id)
    sheet, sub, term, form = row["eff_sheet"], row["eff_sub"], row["term"], _form(row)
    if not have_module("openpyxl"):
        raise ValueError(NEEDS_OPENPYXL)
    if not sheet:
        raise ValueError("Choose the sheet of the table this belongs on.")
    if not sub and not _kept(row, sheet):
        raise ValueError("Say what the phrase is to be replaced with.")
    if row["block"]:
        raise ValueError(row["block"])
    prep.can_note_decision()                     # no row goes into the table without its record
    # two things only the researcher can settle: asked on the page, and nothing is done until answered
    if row["ask"] and not d.get("same_person"):
        return dict({"ok": False, "need": "same_person", "text": row["ask"]},
                    **({} if quick else {"suggestions": suggestions_view(st)}))
    if row["check"] and not d.get("checked"):
        return dict({"ok": False, "need": "checked", "text": row["check"]},
                    **({} if quick else {"suggestions": suggestions_view(st)}))
    kept_row = draft.stored_row(prep.locked, row_id)
    r = _sug_add(prep, row, sheet, term, sub, form)
    st.mtime = st.stamp()
    if r.get("ok"):
        added = r.get("counts", {}).get("rows added")
        prep.note_decision("accepted" + _by(row) + ("" if added else " (already in the table)"), row, sheet, sub,
                           st.coder())
        _sug_accepted(st, prep, row, sheet, sub)
        if kept_row and added and not sheet.lower().startswith("retained"):
            draft.note_decision(prep.locked, row_id, "accepted", kept_row, sheet, sub)
    return back(r)


def _sug_undo(st, row_id):
    """Take back one of the last three decisions on a row of the local model's: a rejected row
    returns to the list; an accepted row is taken out of the table again and returns to the list."""
    if not DESK.locked(st):
        raise ModelError(NEEDS_STORE)
    if not have_module("openpyxl"):
        raise ValueError(NEEDS_OPENPYXL)
    prep = model.Prepare(st.p, DESK.machine())
    u = draft.decision(prep.locked, row_id)
    if u is None:
        raise ValueError("That decision can no longer be undone. Reload the page.")
    prep.can_note_decision()
    row = dict(u["row"], certain=True)
    if u["action"] == "accepted":
        res = prep.remove_row(u["sheet"], row["term"])
        if not res.get("ok"):
            return dict(res, suggestions=suggestions_view(st))
    prep.note_decision("taken back: %s (found by the local model)" % u["action"], row, u.get("sheet", ""),
                       u.get("substitution", ""), st.coder())
    draft.put_back(prep.locked, row_id)
    st.mtime = st.stamp()
    return {"ok": True, "undone": u["action"], "suggestions": suggestions_view(st)}


# Every row on the list is the local model's, read from the raw transcripts and kept in the
# locked store. (Until 4.2.3 the rows of a second look by Claude, a file in the project
# folder, stood on the same list and were decided the same way.)
def _find_row(st, row_id):
    for row in suggestions_view(st)["rows"]:
        if row["id"] == row_id:
            return row
    raise ValueError("That suggestion is no longer on the list. Reload the page.")


def _kept(row, sheet):
    """True for a wording that is kept and replaced by nothing: it goes on the sheet Normal
    forms with its right form, and needs no replacement to be accepted."""
    return sheet == draft.NORMAL_SHEET and bool(row.get("normal"))


def _by(row):
    return " (found by the local model)" if row.get("origin") == "local" else ""


def _form(row):
    return draft.FORM_MISHEARD if row.get("only") or "a mishearing of" in (row.get("why") or "") else draft.FORM_NEW


def _sug_add(prep, row, sheet, term, sub, form):
    """One accepted row into the table. A row of the local model goes in with its normal
    form, any limit to the cues it was found at, and marked as reviewed: accepting it is
    the review."""
    kept = sheet.lower().startswith("retained")
    return prep.add(sheet, term, sub, form, note=row["why"], normal="" if kept else row.get("normal") or "",
                    source=draft.SOURCE, only="" if kept else row.get("only") or "", reviewed=True)


def _sug_accepted(st, prep, row, sheet, sub):
    draft.accepted(prep.locked, row["id"])
    if handover.is_third(sheet) and sub and not handover.is_generic(sub):
        rec = handover._record(st)                       # the marker is now in use, and whose it is
        rec["markers"].setdefault(sub.casefold(), handover._mark(handover.person_key(row)))
        model.write_json(st.p.path(*handover.RECORD), rec)


def _sug_reject(st, prep, row):
    draft.reject(prep.locked, row["id"])


def made_rows(st):
    """The rows the local model put into the table that the researcher has not reviewed,
    for the researcher's own screen: the wording, its normal form, what replaces it and at
    how many cues. Read from the locked store; never written to the project folder."""
    m = DESK.machine()
    if not m.locked_for(st.p) or not have_module("openpyxl"):
        return []
    try:
        prep = model.Prepare(st.p, m)
        rows = prep.model_rows()
        prep.note_unreviewed(len(rows))
    except (ModelError, OSError):
        return []
    at = prep._pipeline()
    out = []
    texts = _raw_cues(prep, at) if rows else {}
    for r in rows:
        seen, n = _contexts(prep, at, r["term"], r["only"], texts)
        out.append({"id": draft.row_id(r["term"], r["normal"]), "sheet": r["sheet"], "term": r["term"],
                    "normal": r["normal"], "substitution": r["repl"],
                    "cues": None if r["only"] is None else len(r["only"]),
                    "only": at.format_only(sorted(r["only"])) if r["only"] is not None else "",
                    "context": seen, "places": n})
    return out


def _contexts(prep, at, term, only, texts=None):
    """(the first three sentences a wording stands in, how many places in all), in the raw
    transcripts; for a row limited to certain cues, at those cues only. Found once and kept
    while the raw transcripts are unchanged. IDENTIFIABLE: for the researcher's own screen."""
    texts = texts if texts is not None else _raw_cues(prep, at)       # handed in when many rows are asked for at once
    sig = (prep.raw, tuple(sorted((f, len(c)) for f, c in texts.items())))
    if _CONTEXTS.get("sig") != sig:                      # the raw transcripts have changed: look again
        _CONTEXTS.clear()
        _CONTEXTS["sig"] = sig
        # one lower-case text for each transcript, and where each cue starts in it: a wording is
        # looked for there first, so that a thousand rows do not each try every cue of every interview
        _CONTEXTS["index"] = {}
        for f, cues in texts.items():
            starts, parts, at_char = [], [], 0
            for c in cues:
                starts.append(at_char)
                parts.append(c["text"].lower().replace("\u2019", "'"))
                at_char += len(parts[-1]) + 1
            _CONTEXTS["index"][f] = ("\n".join(parts), starts)
    key = (term, only)
    if key not in _CONTEXTS:
        rx = at.compile_terms([(term, not term[:1].isupper())])
        words = term.lower().replace("\u2019", "'").split()   # as the table's pattern reads a term
        low = " ".join(words[1:] if len(words) > 1 and words[0] == "the" else words)
        seen, n = [], 0
        for f in sorted(texts):
            joined, starts = _CONTEXTS["index"][f]
            cues, at_char, done = texts[f], joined.find(low), set()
            while at_char >= 0:
                i = bisect.bisect_right(starts, at_char) - 1
                at_char = joined.find(low, at_char + 1)
                if i in done:
                    continue
                done.add(i)
                c = cues[i]
                if only is not None and (f.casefold(), c["n"]) not in only:
                    continue
                for m in rx.finditer(c["text"]):
                    n += 1
                    if len(seen) < 3:
                        b, hit, a = draft.in_context(cues, i, m.start(), m.end())
                        seen.append({"before": b, "hit": hit, "after": a, "file": f, "time": c["start"][:8],
                                     "speaker": c["speaker"]})
        _CONTEXTS[key] = (seen, n)
    return _CONTEXTS[key]


_CONTEXTS = {}                                    # (wording, its cues) -> (the sentences it stands in, how many places)


def _made_plain(st, prep):
    """The unreviewed rows the model made, by id, without their sentences: enough to act on one."""
    at = prep._pipeline()
    return {draft.row_id(r["term"], r["normal"]): {
        "id": draft.row_id(r["term"], r["normal"]), "sheet": r["sheet"], "term": r["term"], "normal": r["normal"],
        "substitution": r["repl"], "only": at.format_only(sorted(r["only"])) if r["only"] is not None else ""}
        for r in prep.model_rows()}


def _raw_cues(prep, at):
    """The cues of every raw transcript, read again only when a file has changed. IDENTIFIABLE."""
    return prep.raw_cues(draft.raw_files(prep))


def undo_rows(st):
    """The last removes that can be taken back (for the researcher's own screen)."""
    locked = DESK.machine().locked_for(st.p)
    return [{"id": u["id"], "term": u["term"], "normal": u.get("normal", "")} for u in draft.undo_list(locked)] \
        if locked else []


def made_do(st, d):
    """A row the local model put into the table: mark it as reviewed, or take it out. Either
    way it is recorded in the locked store. The table is the place to edit one."""
    if not DESK.locked(st):
        raise ModelError(NEEDS_STORE)
    if not have_module("openpyxl"):
        raise ValueError(NEEDS_OPENPYXL)
    action = d.get("action")
    prep = model.Prepare(st.p, DESK.machine())
    prep.can_note_decision()
    rows = _made_plain(st, prep)
    if action == "undo":
        was = next((u for u in draft.undo_list(prep.locked) if u.get("id") == d.get("id")), None)
        if was is None:
            raise ValueError("That remove can no longer be undone. Reload the page.")
        res = prep.add(was["sheet"], was["term"], was["substitution"], draft.FORM_MISHEARD,
                       note="put back after being removed", normal=was["normal"], source=draft.SOURCE,
                       only=was["only"])
        if res.get("ok"):
            draft.undone(prep.locked, was["id"])
            prep.note_decision("put back (a row made by the local model)", dict(was, certain=True), was["sheet"],
                               was["substitution"], st.coder())
            prep.n_unreviewed()
    elif action == "review-all":
        for r in rows.values():
            prep.note_decision("reviewed with the rest (a row made by the local model)", dict(r, certain=True),
                               r["sheet"], r["substitution"], st.coder())
        res = prep.review_row(everything=True)
    else:
        row = rows.get(d.get("id") or "")
        if row is None:
            raise ValueError("That row is no longer waiting. Reload the page.")
        if action == "review":
            prep.note_decision("reviewed (a row made by the local model)", dict(row, certain=True), row["sheet"],
                               row["substitution"], st.coder())
            res = prep.review_row(row["sheet"], row["term"])
        elif action == "remove":
            prep.note_decision("removed (a row made by the local model)", dict(row, certain=True), row["sheet"],
                               row["substitution"], st.coder())
            res = prep.remove_row(row["sheet"], row["term"])
            if res.get("ok"):
                draft.removed(prep.locked, row["term"], row["normal"],
                              {k: row[k] for k in ("id", "sheet", "term", "substitution", "normal", "only")})
        else:
            raise KeyError("action")
    st.mtime = st.stamp()
    # One row reviewed or removed: the page has taken it off its list already, so the list is not
    # worked out again here. Undo and "all" change more than one row can show, so they get the list.
    more = {"made": made_rows(st)} if action in ("undo", "review-all") or not res.get("ok") else {}
    return dict(res, undo=undo_rows(st), unreviewed=handover.n_unreviewed(st), **more)


def export_gate(st):
    """Before anything is written for an outside AI to code: count again, where this
    computer has the table, then refuse while a model-made row is unreviewed, or while a
    suggestion of the local model waits for a decision (Adam, 2026-12-13). Since 2.9.38
    (Adam, 2026-12-14: "make it a choice rather than a gate") the export does not wait for
    the second look: the researcher takes it or not, and the export says which."""
    made_rows(st)
    handover.export_gate(st)
    n = len(suggestions_view(st)["rows"])
    if n:
        raise ValueError("Not written. %d suggestion%s from the local model need%s a decision. In step 3, Accept "
                         "or Reject each one. If you accept any, start the run again (step 4). Then come back "
                         "and try again." % (n, "" if n == 1 else "s", "s" if n == 1 else ""))


def note_holds(st, unreviewed=None, suggested=None):
    """Tell Gatehouse, by a file in the AI export, whether transcript text may be sent
    (exchange.note_holds; docs/DESIGN-history.md section 18, decision 5). The two numbers are worked
    out here as the export's own gate works them out. Where this computer does not have the
    locked store the numbers cannot be known, and nothing is written: the file stays as it was,
    or is not there, and a missing file holds."""
    if not os.path.isdir(st.p.path("ai_export")):
        return
    if not DESK.machine().locked_for(st.p):
        return
    try:
        rows = len(made_rows(st)) if unreviewed is None else unreviewed
        sugg = len(suggestions_view(st)["rows"]) if suggested is None else suggested
        exchange.note_holds(st, rows, sugg)
    except (ModelError, OSError, ValueError):
        pass


def names_swept(st):
    """Before anything is written for an outside AI: the names of the codes, their descriptions
    and the codings' notes go through the table (edits.sweep; 6.4.0). Until 6.4.0 they were
    kept as typed on the site, so a real name typed there went out with the export. Returns
    how many were changed. Where this computer has no table for the project there is nothing
    to put them through, as there was nothing to anonymise the interviews with; where there
    is a table and it cannot be read, the export is refused with the reason."""
    locked = DESK.machine().locked_for(st.p)
    if not locked or not os.path.isfile(os.path.join(locked, model.TABLE_NAME)):
        return 0
    try:
        return edits.sweep(st, locked)
    except ModelError as err:
        raise ValueError("Not written. %s" % err)


def export_do(st):
    """'Write the AI export'. Rows and suggestions that wait for the researcher stop it,
    with the reason. The second look is not waited for and not taken here (2.9.38): what
    comes back says how many of the anonymised copies had had one in their present wording,
    and the same two numbers are kept in the project's records with the export."""
    export_gate(st)
    swept = names_swept(st)
    r = handover.ready_code(st, VERSION)
    if swept:
        r["names_replaced"] = swept                  # the page says so
        AUTO.flush(st)                               # and the .qdpx file does not hold them a moment longer
    exchange.note_holds(st, 0, 0)                    # the export is written only when nothing holds it
    s = secondlook.state(st)
    r["second_look"] = {"copies": s["twins"], "checked": s["looked at in their present wording"]}
    try:
        model.write_json(st.p.path("records", "%s_ai-export.json" % time.strftime("%Y%m%d-%H%M%S")),
                         {"step": "ai-export", "ok": True, "when": model.now(),
                          "counts": {"interviews": r.get("sources", 0), "anonymised copies": s["twins"],
                                     "anonymised copies that had had a second look in their present wording":
                                     s["looked at in their present wording"]}})
    except OSError:
        pass
    return r


def suggest_all(st, d):
    """Accept every row the researcher has left on the list, with no further question: the
    researcher has read the list and rejected what is wrong (0.16.1). Each goes in exactly as
    Accept does it: into the table by the same `add`, and recorded in the locked store first.
    Only rows the page was showing are taken (`rows`: id, sheet, substitution), so a row an
    AI wrote after the page was loaded is never accepted unseen. The questions Accept asks
    of one row (one person or two; an ordinary or very short word) are not asked here.
    Left on the list, with the reason counted, is only what cannot go into the table as it
    stands: a phrase that is not raw wording; a replacement on the Third parties sheet that
    is general, or is shared with a row the AI marked as a different person; a row with no
    sheet or no replacement; a row the table refuses. Each row taken is recorded as accepted with the rest, so the record shows which
    rows were decided one by one."""
    if not DESK.locked(st):
        raise ModelError(NEEDS_STORE)
    shown = {str(e.get("id")): e for e in d.get("rows") or [] if isinstance(e, dict)}
    if not shown:
        raise ValueError("There is nothing on the list to accept. Reload the page.")
    if not have_module("openpyxl"):
        raise ValueError(NEEDS_OPENPYXL)
    prep = model.Prepare(st.p, DESK.machine())
    prep.can_note_decision()                     # no row goes into the table without its record
    n = {"added to the table": 0, "already in the table": 0, "left on the list": 0}
    why = {"block": 0, "table": 0, "sheet": 0, "sub": 0, "unseen": 0}
    ok, out, refused, in_a_row = True, [], [], 0
    for row in suggestions_view(st, shown)["rows"]:
        if row["id"] not in shown:
            why["unseen"] += 1
            continue
        sheet, sub = row["eff_sheet"], row["eff_sub"]
        reason = ("table" if row["in_table"] == "other" else
                  "sheet" if not sheet
                  else "sub" if not sub and not _kept(row, sheet) else
                  "block" if row["block"] else "")
        if reason:
            why[reason] += 1
            continue
        r = _sug_add(prep, row, sheet, row["term"], sub, _form(row))
        if not r.get("ok"):
            refused.append((r.get("out") or "").strip())
            in_a_row += 1
            if in_a_row >= 5:                        # the table itself is in trouble: stop, and say so
                ok = False
                break
            continue
        in_a_row = 0
        added = r.get("counts", {}).get("rows added")
        n["added to the table" if added else "already in the table"] += 1
        prep.note_decision("accepted with the rest" + _by(row) + ("" if added else " (already in the table)"), row,
                           sheet, sub, st.coder())
        _sug_accepted(st, prep, row, sheet, sub)
    st.mtime = st.stamp()
    sg = suggestions_view(st)
    n["left on the list"] = len(sg["rows"])
    if refused:
        n["not taken by the table"] = len(refused)
        out.append(("Stopped: the table did not take five rows running. The rows before them are done; the rest "
                    "are still on the list. " if not ok else "Left on the list: %d that the table did not take. "
                    % len(refused)) + "What it said:")
        out += sorted(set(x for x in refused if x))[:20]
    for key, text in (("block", "cannot be accepted until the replacement is changed: the row says why"),
                      ("table", "are already in your table with a different replacement, which your table keeps: "
                                "reject them together with the button beside Accept all, or edit the table by "
                                "hand where it should change"),
                      ("sheet", "have no sheet chosen"), ("sub", "have nothing to be replaced with"),
                      ("unseen", "were written after this page was loaded, so you have not seen them")):
        if why[key]:
            out.append("Left on the list: %d that %s." % (why[key], text))
    return {"ok": ok, "counts": n, "out": "\n".join(x for x in out if x), "suggestions": sg}


def suggest_reject_in_table(st, d):
    """Reject, together, every row the page was showing whose phrase the table already holds
    with a different replacement. The table keeps its own row; each rejection is recorded."""
    if not DESK.locked(st):
        raise ModelError(NEEDS_STORE)
    shown = {str(e.get("id")): e for e in d.get("rows") or [] if isinstance(e, dict)}
    prep = model.Prepare(st.p, DESK.machine())
    prep.can_note_decision()
    n = 0
    for row in suggestions_view(st, shown)["rows"]:
        if row["id"] in shown and row["in_table"] == "other":
            prep.note_decision("rejected (already in the table)" + _by(row), row, who=st.coder())
            _sug_reject(st, prep, row)
            n += 1
    sg = suggestions_view(st)
    return {"ok": True, "counts": {"rejected, being in the table already": n, "left on the list": len(sg["rows"])},
            "out": "", "suggestions": sg}


def held_do(st, d):
    """One word of a correction made on the site and held back, decided in step 2:
    replace it (a row goes into the table, and the correction crosses with the word
    replaced), keep it (an ordinary word: it may cross as it is), or ignore the
    correction (it stays on the site only). docs/DESIGN-history.md section 15."""
    locked = DESK.locked(st)
    if not locked:
        raise ModelError(NEEDS_STORE)
    action = d.get("action")
    if action not in ("replace", "keep", "ignore"):
        raise KeyError("action")

    def add(word):
        sheet = " ".join(str(d.get("sheet") or "").split())
        sub = " ".join(str(d.get("substitution") or "").split())[:200]
        if not sheet:
            raise ValueError("Choose the sheet of the table this belongs on.")
        if not sub:
            raise ValueError("Say what it is to be replaced with.")
        if not have_module("openpyxl"):
            raise ValueError(NEEDS_OPENPYXL)
        return model.Prepare(st.p, DESK.machine()).add(sheet, word, sub, edits.FORM)
    with st.lock:
        st.fresh()
        r = edits.decide(st, locked, d.get("id") or "", action, add)
    return dict(r, held=edits.held(st, locked))


def open_here(st, what):
    """Open a folder or workbook on this computer, in File Explorer or Excel, for the
    researcher. Qualcite itself never shows what is in the locked store."""
    locked = DESK.locked(st)
    j = os.path.join
    inside_locked = {"locked": "", "inbox": "inbox", "raw": "raw", "recordings": "recordings", "audio": "audio",
                     "chat": "chat", "audit": "audit",
                     "review": model.REVIEW_NAME, "table": model.TABLE_NAME, "check": j("audit", "table_check.md"),
                     "decisions": j("audit", model.DECISIONS_NAME), "nvivo": nvivo.FOLDER}
    inside_root = {"project": "", "anonymised": "anonymised", "candidates": j("work", "review", "candidates.md"),
                   "backups": "backups", "ai_export": "ai_export", "qdpx": "qdpx"}
    if what in inside_locked:
        if not locked:
            raise ModelError(NO_STORE)
        target = j(locked, inside_locked[what]) if inside_locked[what] else locked
    elif what == "site":
        target = site_dir(st)
    elif what in inside_root:
        target = st.p.path(inside_root[what]) if inside_root[what] else st.root
    else:
        raise KeyError(what)
    if what == "check" and os.path.isfile(j(locked, model.TABLE_NAME)) and have_module("openpyxl"):
        # The check is written afresh from the table as it is now (2.9.10). Before, it was written
        # only when the table was built, so it could be older than the table and than Qualcite.
        try:
            model.Prepare(st.p, DESK.machine()).check()
        except Exception:
            pass                                   # the check as it was last written is opened
    if not os.path.exists(target):
        raise ValueError("That has not been made yet.")
    if hasattr(os, "startfile"):
        os.startfile(target)                       # File Explorer or Excel, on this computer
        return {"opened": True}
    return {"opened": False}


def prep_do(st, action, d, each=None):
    """One step of Prepare. Returns {ok, counts, out}; `out` is for the researcher's screen.
    `each` (the run only, 3.1.0) is told how far apply and finish have got: numbers."""
    if action == "set":
        now = routes(st)                             # the one switch: coding with Claude, by copy and paste, or no AI
        for job, v in (d.get("route") or {}).items():
            if job in ROUTES and v in ROUTES[job]:
                now[job] = v
        st.settings["route"] = now
        st.settings.pop("skip", None)                # the Skip boxes of 0.18.0 were for two jobs no page offers (4.2.3)
        st.save()
        return prep_status(st)
    if action == "open":
        return open_here(st, d.get("what"))
    if action == "suggest":
        return suggest_do(st, d)
    if action == "held":
        return held_do(st, d)
    if action == "made":
        return made_do(st, d)
    if action == "draft":
        return DRAFTING.stop(st) if d.get("action") == "stop" else DRAFTING.start(st)
    if action == "run":
        return RUNNING.stop(st) if d.get("action") == "stop" else RUNNING.start(st, d.get("only") or None)
    if action == "look":
        r = LOOKING.stop(st) if d.get("action") == "stop" else LOOKING.start(st)
        return dict(r, state=secondlook.state(st))
    if action == "finish":
        # Until 4.2.2 a project whose settings held "skip step 5" (tidying by an outside AI, of before 2.9.16)
        # was built from Zoom's turns here at every run, whatever twins it had.
        r = sources.bring_in(st, "zoom" if d.get("mode") == "zoom" else "auto", each=each)
        locked = DESK.locked(st)
        if locked:
            r["recordings"] = media.build_record(st.p, locked)
        return r
    if action not in ("sort", "scan", "build", "check", "apply", "add", "codes"):
        raise KeyError(action)
    if not have_module("openpyxl"):
        raise ValueError("This step needs the Python package openpyxl. Double-click "
                         "Install-pipeline-requirements.cmd in the tools folder inside the Qualcite folder, "
                         "then try again.")
    prep = model.Prepare(st.p, DESK.machine())
    if action == "add":
        term, sub = (d.get("term") or "").strip(), (d.get("substitution") or "").strip()
        sheet = (d.get("sheet") or "").strip()
        if not term or not sheet or (not sub and not sheet.lower().startswith("retained")):
            raise ValueError("A row needs a sheet, the term as it appears, and what to replace it with.")
        r = prep.add(sheet, term, sub or term, (d.get("form") or "").strip())
    else:
        r = prep.apply(each) if action == "apply" and each else getattr(prep, action)()
    st.mtime = st.stamp()            # the step may have saved the project file
    if action == "sort":
        media.build_record(st.p, prep.locked)        # an audio file moved to its own folder is found there
    if action == "apply" and r.get("ok"):
        r["recordings"] = media.build_record(st.p, prep.locked)
        try:                                         # corrections made on the site go through the table again
            with st.lock:
                st.fresh()
                again = edits.recross(st, prep.locked)
            if any(again.values()):
                r["counts"].update({k: v for k, v in again.items() if v})
        except (ModelError, OSError, ValueError):
            pass
    return r


def list_folder(path, exts=()):
    """Folders (and files with the given extensions) in path, for the folder picker.
    An empty path lists the drives (Windows) or the root."""
    places = []
    home = os.path.expanduser("~")
    if os.path.isdir(home):
        places.append({"name": "Home", "path": home})
    if os.name == "nt":
        if hasattr(os, "listdrives"):
            drives = os.listdrives()
        else:
            drives = ["%s:\\" % c for c in "CDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.isdir("%s:\\" % c)]
        places += [{"name": d.rstrip("\\"), "path": d} for d in drives]
    else:
        places.append({"name": "/", "path": "/"})
    path = (path or "").strip().strip('"')
    if not path:
        return {"path": "", "parent": None, "dirs": [p for p in places if p["name"] != "Home"],
                "files": [], "places": places}
    path = os.path.abspath(os.path.expanduser(path))
    while path and not os.path.isdir(path):            # a file, or a folder that does not exist yet
        up = os.path.dirname(path)
        if up == path:
            break
        path = up
    parent = os.path.dirname(path.rstrip("\\/")) if len(path.rstrip("\\/")) > 2 else ""
    if parent == path or not path.rstrip("\\/"):
        parent = ""
    dirs, files, error = [], [], None
    try:
        with os.scandir(path) as it:
            for e in it:
                if e.name.startswith((".", "$", "~$")):
                    continue
                try:
                    if e.is_dir():
                        dirs.append({"name": e.name, "path": e.path})
                    elif exts and os.path.splitext(e.name)[1].lower() in exts:
                        files.append({"name": e.name, "path": e.path})
                except OSError:
                    continue
    except OSError as err:
        error = "Cannot open this folder: %s" % (err.strerror or err)
    dirs.sort(key=lambda d: d["name"].lower())
    files.sort(key=lambda d: d["name"].lower())
    return {"path": path, "parent": parent, "dirs": dirs, "files": files, "places": places, "error": error}


# ==========================================================================
# HTTP
# ==========================================================================
class Handler(BaseHTTPRequestHandler):
    server_version = "Qualcite/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    # -- who may ask ----------------------------------------------------
    def local_only(self):
        """The request must be addressed to this computer, at this port."""
        host = (self.headers.get("Host") or "").strip().lower()
        port = self.server.server_port
        return host in ("localhost:%d" % port, "127.0.0.1:%d" % port, "[::1]:%d" % port)

    def end_headers(self):
        """Every answer carries the headers that keep it to Qualcite's own page (6.4.0)."""
        for k, v in entry.headers():
            self.send_header(k, v)
        BaseHTTPRequestHandler.end_headers(self)

    def show_again(self):
        """A second start asks this Qualcite to show itself: its window is brought forward by
        the one that asked, or opened again here if it has gone; with no window of its own,
        the browser is opened here. Each at an address with a ticket of its own, which the
        one asking is never told. Not more often than every two seconds."""
        if not WORD["is"] or not entry.same(self.headers.get("X-Qualcite-Show"), WORD["is"]):
            return False, 0                              # not asked by Qualcite's own start on this computer
        if OWN["on"] and WINDOW.alive():
            return True, WINDOW.pid()
        if time.time() - OWN["shown"] < 2:
            return True, 0
        OWN["shown"] = time.time()
        url = enter_url(self.server.server_port)
        if OWN["on"]:
            return bool(WINDOW.open(url)), WINDOW.pid()
        import webbrowser
        return bool(webbrowser.open(url)), 0

    def keyed(self, qs=None):
        """The request must carry this run's key: in a header, or (for a recording or a
        download, which a page cannot give a header) in the address."""
        given = self.headers.get("X-Qualcite-Key") or (qs or {}).get("k") or ""
        return secrets.compare_digest(given.encode("utf-8"), KEY.encode("utf-8"))

    def send_json(self, obj, status=200, headers=()):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def fail(self, status, message):
        self.send_json({"error": message}, status)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def send_file(self, path, download=None):
        if not os.path.isfile(path):
            return self.fail(404, "Not found")
        size = os.path.getsize(path)
        start, end, part = 0, size - 1, False
        m = re.match(r"bytes=(\d*)-(\d*)$", (self.headers.get("Range") or "").strip())
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
            else:
                start = max(0, size - int(m.group(2)))
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            part = True
        ctype = TYPES.get(os.path.splitext(path)[1].lower()) or mimetypes.guess_type(path)[0] \
            or "application/octet-stream"
        self.send_response(206 if part else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "no-store")
        if part:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        if download:
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % download)
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(262144, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def send_text(self, data, ctype, download=None):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        if download:
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % download)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    # -- routing --------------------------------------------------------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        global KEY
        if not self.local_only():
            return self.fail(403, "Qualcite answers on this computer only.")
        url = urlparse(self.path)
        multi = parse_qs(url.query)
        path, qs = unquote(url.path), {k: v[0] for k, v in multi.items()}
        qs["within[]"] = multi.get("within", [])
        try:
            if path in ("/", "/index.html", "/enter") or path.startswith("/in/"):
                # 6.4.0. The page carries the key only at the address Qualcite itself opens, whose ticket
                # is good once. The page keeps the key in the window's own session storage (kept apart for
                # each port by the browser, as a cookie is not) and takes the ticket out of its address, so
                # a reload finds the key there. Asked for in any other way, the page is given with no key
                # and says how Qualcite is opened.
                # 6.4.1. The ticket's address answers with a redirect to a landing, and the landing gives
                # the page with the key, for a few seconds: Edge can load the address it is started with a
                # second time at once, and that second load must not present the ticket again (entry.Landings).
                key = ""
                if path == "/enter" and TICKETS.spend(qs.get("t")):
                    self.send_response(302)
                    self.send_header("Location", "/in/" + LANDINGS.open())
                    self.send_header("Content-Length", "0")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                if path.startswith("/in/") and LANDINGS.good(path[4:]):
                    key = KEY
                elif path == "/enter" and TICKETS.used_before(qs.get("t")):
                    KEY = entry.secret()               # something else used the ticket first: it is shut out
                    TICKETS.void()
                    LANDINGS.void()
                    data = entry.not_let_in("Qualcite", *entry.TAKEN)
                    self.send_response(403)
                    self.send_header("Content-Type", TYPES[".html"])
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(data)
                    return
                with open(os.path.join(APP_DIR, "ui", "index.html"), encoding="utf-8") as f:
                    page = f.read().replace("__KEY__", key).replace("__VERSION__", VERSION)
                return self.send_text(page.encode("utf-8"), TYPES[".html"])
            if path == "/favicon.ico":
                self.send_response(204)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path == "/ui/wording.json":             # the fixed words of the pages, from app/ui/wording.txt (3.6.0)
                got = wording.page()
                return self.send_json({"words": got["words"], "problems": got["problems"]})
            if path == "/ui/help.json":                # Help, from app/ui/help.txt (3.6.1)
                got = wording.page("help")
                return self.send_json({"words": got["words"], "problems": got["problems"]})
            if path.startswith("/ui/"):                # the interface's own files: nothing private in them
                name = os.path.basename(path)
                if name == "index.html":
                    return self.fail(404, "Not found")
                return self.send_file(os.path.join(APP_DIR, "ui", name))
            if path == "/api/ping":                   # lets a second start recognise a running Qualcite
                shown, pid = False, 0                 # and, since 6.0.0, ask it to show itself: a header a page
                if self.headers.get("X-Qualcite-Show"):                         # of another site cannot send,
                    shown, pid = self.show_again()                              # and it must be this run's word
                return self.send_json({"app": "Qualcite", "version": VERSION, "shown": bool(shown),
                                       "window": bool(shown and OWN["on"]), "pid": pid})
            if not self.keyed(qs):
                return self.fail(403, "This page is out of date. Reload it (F5).")
            if path == "/api/projects":
                return self.send_json(DESK.listing())
            if path == "/api/model":
                return self.send_json(model_status(qs.get("digest") == "1"))
            if path == "/api/gatehouse/settings":        # Gatehouse's settings, by Gatehouse itself (3.3.2)
                return self.send_json(dict(gatehousedoor.settings({"do": "state"}, gate_place()), chosen=bool(gate_place())))
            if path == "/api/gatehouse/place":           # the folder chosen for them on this computer, if any (4.2.0)
                return self.send_json({"folder": gate_place()})
            if path == "/api/display":                   # words and bars, or the factory picture (3.6.3)
                return self.send_json({"workflow": DESK.machine().display()})
            if path == "/api/update":                    # where an update stands; asks nothing of anyone (6.5.0)
                return self.send_json(UPDATING.status())
            if path == "/api/fs":
                exts = tuple(x for x in qs.get("ext", "").lower().split(",") if x)
                return self.send_json(list_folder(qs.get("path", ""), exts))
            m = re.match(r"/api/p/(\w+)/(.*)$", path)
            if m:
                st = DESK.study(m.group(1))
                if m.group(2) == "prep/run":             # how far the run has got: asked while a part of the
                    return self.send_json(RUNNING.status(st))        # run holds the project, so it does not wait
                with st.lock:
                    return self.project_get(st, m.group(2), qs)
            return self.fail(404, "Not found")
        except KeyError as err:
            return self.fail(404, str(err).strip("'"))
        except (ModelError, ValueError) as err:
            return self.fail(400, str(err))
        except Exception as err:                         # keep the server alive, tell the page
            return self.fail(500, "%s: %s" % (type(err).__name__, err))

    def do_POST(self):
        with IN_HAND_GUARD:                               # so that a closed window does not cut a change short (6.0.0)
            IN_HAND["n"] += 1
        try:
            return self.post()
        finally:
            with IN_HAND_GUARD:
                IN_HAND["n"] -= 1

    def post(self):
        if not self.local_only():
            return self.fail(403, "Qualcite answers on this computer only.")
        if self.headers.get("X-Qualcite") != "1":         # blocks cross-site form posts
            return self.fail(403, "Missing X-Qualcite header")
        if not secrets.compare_digest((self.headers.get("X-Qualcite-Key") or "").encode("utf-8"), KEY.encode("utf-8")):
            return self.fail(403, "This page is out of date. Reload it (F5).")
        path = unquote(urlparse(self.path).path)
        try:
            m = re.match(r"/api/p/(\w+)/inbox/upload$", path)
            if m:                                      # a file's own bytes, not JSON: read a block at a time (3.1.0)
                return self.inbox_upload(DESK.study(m.group(1)))
            data = self.body()
            if path == "/api/projects/new":
                return self.send_json({"id": DESK.create(data)})
            if path == "/api/outside":                   # a link out of Qualcite's own window: in the browser (6.0.0)
                href = str(data.get("href") or "")
                if not OWN["on"] or not href.startswith(OUTSIDE) or len(href) > 2000:
                    return self.send_json({"opened": False})
                import webbrowser
                return self.send_json({"opened": bool(webbrowser.open(href))})
            if path == "/api/projects/open":
                return self.send_json({"id": DESK.open_folder(data["folder"])})
            if path == "/api/projects/remove":
                DESK.remove(data["id"])
                return self.send_json({"ok": True})
            if path == "/api/model/setup":
                return self.send_json(model_setup(data))
            if path == "/api/model/test":                # start it, ask what it is, stop it (5.0.0)
                return self.send_json(model_test())
            if path == "/api/gatehouse/settings":        # save, key, forget or check: Gatehouse does it (3.3.2)
                if data.get("do") == "key" and not (data.get("provider") and data.get("address")):
                    raise ValueError("Not saved. The key is saved for the provider and address the card shows; "
                                     "reload the page (F5) and try again.")      # 6.4.0
                r = gatehousedoor.settings(data, gate_place())
                return self.send_json(dict(r, chosen=bool(gate_place())) if "kept_in" in r else r)
            if path == "/api/gatehouse/place":           # where its settings and key are kept on this computer (4.2.0)
                return self.send_json(gate_place_set(data.get("folder")))
            if path == "/api/update/check":              # the one moment Qualcite has GitHub asked anything, by the
                return self.send_json(UPDATING.check())  # updater; nothing the page sent is used (6.5.0)
            if path == "/api/update/go":                 # make the update: again nothing the page sent is used
                return self.send_json(update_go(self.server))
            if path == "/api/display":                   # a setting of this computer, not of a project (3.6.3)
                m = DESK.machine()
                m.set_display(data.get("workflow"))
                return self.send_json({"workflow": m.display()})
            if path == "/api/onedrive":
                m = DESK.machine()
                m.set_onedrive_root((data.get("folder") or "").strip().strip('"'))
                return self.send_json({"onedrive": m.onedrive_root()})
            m = re.match(r"/api/p/(\w+)/(.*)$", path)
            if m:
                st = DESK.study(m.group(1))
                with st.lock:
                    if m.group(2) not in ("qdpx/check", "site/build", "site/open", "site/folder", "nvivo/build",
                                          "inbox/offer", "gatehouse/start", "gatehouse/stop", "gatehouse/window"):
                        AUTO.touch(st)                 # the .qdpx file follows, a moment after the change
                    return self.project_post(st, m.group(2), data)
            return self.fail(404, "Not found")
        except KeyError as err:
            return self.fail(400, "Missing or unknown: %s" % str(err).strip("'"))
        except (ModelError, ValueError, OSError) as err:
            return self.fail(400, str(err))
        except Exception as err:
            return self.fail(500, "%s: %s" % (type(err).__name__, err))

    def inbox_upload(self, st):
        """One Zoom file from this computer's own browser, written into the inbox of the locked
        store (3.1.0). Its name comes in a header, so that it is in no address; nothing about it
        is written in the project folder, and what goes back is numbers. The project's lock is
        not held: a recording can take minutes."""
        try:
            if not DESK.locked(st):
                raise ModelError(NO_STORE)
            name = unquote(self.headers.get("X-Qualcite-Name") or "")
            try:
                size = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                size = 0
            r = model.Prepare(st.p, DESK.machine()).inbox_take(name, self.rfile, size)
        except (ModelError, ValueError, OSError) as err:
            self.close_connection = True               # what was not read of the file is not read as a request
            return self.fail(400, str(err) if isinstance(err, (ModelError, ValueError))
                             else "The file could not be written into the inbox. OneDrive may be busy, or the "
                                  "disk may be full.")
        return self.send_json(r)

    def project_get(self, st, what, qs):
        if what == "summary":
            return self.send_json(summary(st))
        if what == "prep/status":
            return self.send_json(prep_status(st))
        if what == "prep/draft":
            return self.send_json(DRAFTING.status(st))
        if what == "prep/run":
            return self.send_json(RUNNING.status(st))
        if what == "prep/look":
            return self.send_json(dict(LOOKING.status(st), state=secondlook.state(st)))
        if what == "qdpx/status":
            return self.send_json(AUTO.status(st))
        if what == "gatehouse":                           # is Gatehouse running, and at which port
            return self.send_json(DOOR.status(st))
        if what == "answers":                             # the kept prompts and the codebook's copies
            return self.send_json({"prompts": answers.prompts(st), "copies": answers.copies(st)})
        if what == "handover":
            return self.send_json(handover_report(st))
        if what == "paste/code":
            export_gate(st)
            names_swept(st)                               # 6.4.0: the codebook goes out in the prompt
            return self.send_json(paste.code_piece(st, qs["source"], int(qs["k"]) if qs.get("k") else None))
        if what == "paste/code/kept":
            _src, _idx, codebook, codings = paste.code_gathered(st, qs["source"])
            return self.send_json({"codings": len(codings), "new": [{"code": c, "description": v}
                                                                    for c, v in codebook.items()]})
        if what == "site/status":
            return self.send_json(site_status(st))
        if what == "bundle/status":                     # a read-only copy for a co-researcher (3.4.0)
            return self.send_json(BUNDLING.status(st))
        if what == "nvivo/status":
            return self.send_json(nvivo_status(st))
        if what == "export.qdpx":                       # the same file the project keeps, made current first
            AUTO.flush(st)
            d = AUTO.status(st)
            if not d.get("exists"):
                return self.fail(400, d.get("error") or "The .qdpx file has not been written yet.")
            return self.send_file(st.p.path("qdpx", d["file"]), download=d["file"])
        return self.fail(404, "Not found")

    def project_post(self, st, what, d):
        if what == "inbox/offer":                      # before files are sent: which of these names can be taken
            if not DESK.locked(st):
                raise ModelError(NO_STORE)
            return self.send_json({"files": model.Prepare(st.p, DESK.machine()).inbox_offer(d.get("names"))})
        if what == "gatehouse/start":
            note_holds(st)                               # fresh before it reads them
            return self.send_json(DOOR.start(st, gate_place()))
        if what == "gatehouse/stop":
            return self.send_json(DOOR.stop(st))
        if what == "gatehouse/window":                   # Gatehouse's page in a window like Qualcite's own (6.0.0)
            w = DOOR.status(st)                          # 6.4.0: at an address with a ticket Gatehouse makes for it
            url = DOOR.enter_url(st) if w["running"] else ""
            if OWN["on"] and url:
                return self.send_json({"opened": bool(WINDOW.open(url))})
            return self.send_json({"opened": False, "url": url})     # in a browser: this page opens it
        if what == "answers/read":                       # the paste box (step 3 of Gatehouse; decision 10)
            def import_codings(spec):
                return exchange.ai_import(st, spec, st.ai_user())
            try:
                r = answers.read_answer(st, d.get("dialogue"), d.get("stamp"), d.get("text"), import_codings)
            except answers.NotRead as err:
                raise ValueError(str(err))
            st.mtime = st.stamp()
            return self.send_json(dict(r, prompts=answers.prompts(st), copies=answers.copies(st)))
        if what == "answers/rollback":                   # decision 14: Roll back
            try:
                r = answers.roll_back(st, d.get("name"))
            except answers.NotRead as err:
                raise ValueError(str(err))
            st.mtime = st.stamp()
            return self.send_json(dict(r, copies=answers.copies(st)))
        if what.startswith("prep/"):
            return self.send_json(prep_do(st, what[5:], d))
        if what == "settings":
            st.set_settings(d)
            DESK.machine().open(st.p)                    # the list of projects shows the new name
            return self.send_json({"ok": True})
        if what == "groups":
            st.p.set_groups(d.get("groups") or [])       # refuses to remove a group that has interviews
            st.mtime = st.stamp()
            return self.send_json({"groups": st.p.groups})
        if what == "locked/confirm":
            m = DESK.machine()
            folder = (d.get("folder") or "").strip().strip('"') or m.suggested_locked(st.p)
            if not folder:
                raise ModelError("No OneDrive folder was found on this computer. Sign in to OneDrive first.")
            m.confirm_locked(st.p, folder)
            return self.send_json({"ok": True})
        if what == "source/remove":
            st.remove_source(d["id"])
            return self.send_json({"ok": True})
        if what == "ai/export":
            return self.send_json(export_do(st))
        if what == "handover/ready":
            names_swept(st)                               # 6.4.0: as 'Write the AI export' does first
            r = handover.ready(st, d.get("what"), VERSION)
            return self.send_json({"ok": r.get("ok", True), "counts": r.get("counts") or
                                   {k: r[k] for k in ("sources", "not_built_yet", "codes") if k in r},
                                   "report": handover_report(st)})
        if what == "paste/code":
            return self.send_json(paste.code_reply(st, d["source"], d["k"], d.get("reply"), bool(d.get("drop"))))
        if what == "paste/code/clear":
            return self.send_json(paste.code_clear(st, d["source"], d["k"]))
        if what == "paste/code/import":
            return self.send_json(paste.code_import(st, d["source"], d.get("drop_codes") or []))
        if what == "ai/import":
            if d.get("json") is not None:
                spec = d["json"] if isinstance(d["json"], dict) else json.loads(d["json"])
            else:
                path = (d.get("path") or st.p.path("ai_export", "codings.json")).strip().strip('"')
                if not os.path.isfile(path):
                    raise ValueError("No codings file was found there.")
                with open(path, encoding="utf-8") as f:
                    spec = json.load(f)
            return self.send_json(exchange.ai_import(st, spec, " ".join(str(d.get("user") or "").split())[:60] or st.ai_user()))
        if what == "site/build":
            site_build(st)
            return self.send_json(site_status(st))
        if what == "nvivo/build":                       # real names: into the locked store, counts back
            nvivo_build(st)
            return self.send_json(nvivo_status(st))
        if what == "site/text":
            sitebuild.set_text(st, d)
            return self.send_json(site_status(st))
        if what == "bundle/write":                      # in the background; the page asks bundle/status
            return self.send_json(BUNDLING.start(st, d))
        if what == "bundle/open":
            return self.send_json(BUNDLING.open(st, d.get("n"), d.get("what")))
        if what == "site/open":                         # the site's own program, in its own window
            return self.send_json(site_open(st))
        if what in ("qdpx/check", "qdpx/import"):
            path = (d.get("path") or "").strip().strip('"')
            if not path:
                raise ValueError("Choose the .qdpx file first.")
            return self.send_json(qdpx.read_back(st, path, apply=what == "qdpx/import"))
        return self.fail(404, "Not found")


# ==========================================================================
# Command line
# ==========================================================================
def paint_console():
    """Give the server window Qualcite's blue background (#0b5cad) with white text."""
    try:
        if not sys.stdout.isatty():
            return False
        if os.name == "nt":
            import ctypes
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if not k.GetConsoleMode(h, ctypes.byref(mode)):
                return False
            if not k.SetConsoleMode(h, mode.value | 0x0004):     # virtual terminal sequences
                return False                                     # older console: Qualcite.cmd's colour stays
        sys.stdout.write("\x1b[48;2;11;92;173m\x1b[97m\x1b[2J\x1b[H")
        sys.stdout.flush()
        return True
    except Exception:
        return False


def console_link(url, on):
    """The address as a clickable, underlined link where the window supports it (OSC 8)."""
    if not on:
        return url
    return "\x1b]8;;%s\x1b\\\x1b[4m%s\x1b[24m\x1b]8;;\x1b\\" % (url, url)


def _win_console():
    """ctypes definitions for reading mouse clicks and keys in the Windows console."""
    import ctypes
    from ctypes import wintypes

    class COORD(ctypes.Structure):
        _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]

    class KEY(ctypes.Structure):
        _fields_ = [("bKeyDown", ctypes.c_int32), ("wRepeatCount", ctypes.c_uint16),
                    ("wVirtualKeyCode", ctypes.c_uint16), ("wVirtualScanCode", ctypes.c_uint16),
                    ("uChar", ctypes.c_uint16), ("dwControlKeyState", ctypes.c_uint32)]

    class MOUSE(ctypes.Structure):
        _fields_ = [("dwMousePosition", COORD), ("dwButtonState", ctypes.c_uint32),
                    ("dwControlKeyState", ctypes.c_uint32), ("dwEventFlags", ctypes.c_uint32)]

    class EVENT(ctypes.Union):
        _fields_ = [("Key", KEY), ("Mouse", MOUSE)]

    class RECORD(ctypes.Structure):
        _fields_ = [("EventType", ctypes.c_uint16), ("Event", EVENT)]

    class INFO(ctypes.Structure):
        _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD), ("wAttributes", ctypes.c_uint16),
                    ("srWindow", ctypes.c_short * 4), ("dwMaximumWindowSize", COORD)]
    return ctypes, wintypes, RECORD, INFO


def console_row():
    """The console line the cursor is on (Windows), or None."""
    try:
        if os.name != "nt":
            return None
        ctypes, wintypes, RECORD, INFO = _win_console()
        k = ctypes.windll.kernel32
        k.GetStdHandle.restype = wintypes.HANDLE
        info = INFO()
        if not k.GetConsoleScreenBufferInfo(wintypes.HANDLE(k.GetStdHandle(-11)), ctypes.byref(info)):
            return None
        return info.dwCursorPosition.Y
    except Exception:
        return None


def enter_url(port, lasting=False):
    """An address that lets one browser in, once: it carries a ticket made for it (6.4.0)."""
    return "http://localhost:%d/enter?t=%s" % (port, TICKETS.mint(lasting))


def console_clicks(url, row):
    """Open the browser when the address line is clicked, or Enter is pressed, in the
    server window. The plain Windows console has no clickable links of its own, so the
    window is asked to report mouse clicks instead. Does nothing if that is not possible."""
    try:
        if os.name != "nt" or row is None:
            return False
        ctypes, wintypes, RECORD, INFO = _win_console()
        k = ctypes.windll.kernel32
        k.GetStdHandle.restype = wintypes.HANDLE
        hin = wintypes.HANDLE(k.GetStdHandle(-10))
        mode = ctypes.c_uint32()
        if not k.GetConsoleMode(hin, ctypes.byref(mode)):
            return False
        # mouse input on, extended flags on, Quick Edit (select-by-dragging) and VT input off
        if not k.SetConsoleMode(hin, (mode.value | 0x0010 | 0x0080) & ~0x0040 & ~0x0200):
            return False

        def watch():
            import webbrowser
            rec, n, last = RECORD(), ctypes.c_uint32(), 0.0
            while True:
                try:
                    if not k.ReadConsoleInputW(hin, ctypes.byref(rec), 1, ctypes.byref(n)):
                        return
                    hit = False
                    if rec.EventType == 2:                       # mouse
                        m = rec.Event.Mouse
                        hit = m.dwEventFlags == 0 and (m.dwButtonState & 1) and m.dwMousePosition.Y == row
                    elif rec.EventType == 1:                     # key
                        hit = rec.Event.Key.bKeyDown and rec.Event.Key.wVirtualKeyCode == 0x0D
                    if hit:
                        now = datetime.datetime.now().timestamp()
                        if now - last > 1.5:                     # one browser tab per click
                            last = now
                            webbrowser.open(url())       # an address with a ticket of its own, each time
                except Exception:
                    return
        threading.Thread(target=watch, daemon=True).start()
        return True
    except Exception:
        return False


class LocalServer(ThreadingHTTPServer):
    # On Windows the usual "reuse address" setting lets two programs listen on
    # one port at once, which would hide a clash instead of reporting it.
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


def asked_on(port, path, headers=None, wait=1.5):
    """What the program listening on this port of this computer says of itself at `path`
    (a ping); {} where nothing answers or it is not understood. Asks 127.0.0.1 only;
    nothing leaves this computer."""
    import http.client
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=wait)
        c.request("GET", path, headers=dict({"Host": "localhost:%d" % port}, **(headers or {})))
        r = c.getresponse()
        said = json.loads(r.read(4096).decode("utf-8")) if r.status == 200 else {}
        c.close()
        return said if isinstance(said, dict) else {}
    except Exception:                                   # another program, or nothing we understand
        return {}


def qualcite_on(port, show=False):
    """What the program already listening on this port says of itself, if it is Qualcite;
    None if it is another program. With `show`, a Qualcite started in a window of its own
    is asked to open that window if it has been closed (6.0.0)."""
    word = entry.read_word("qualcite", port) if show else ""           # only this computer's own start can ask
    said = asked_on(port, "/api/ping", {"X-Qualcite-Show": word} if word else None, 4 if show else 1.5)
    return said if said.get("app") == "Qualcite" else None


NO_EDGE = ("Qualcite is running, and has opened in your browser, because Microsoft Edge was not found "
           "on this computer to give it a window of its own.\n\nLeave this box open while you work. "
           "Click OK to stop Qualcite.")
STILL_BUSY = "Qualcite is still working. It will stop by itself when the work is done."


def tell(text, console, warn=False):
    """Say something at the start: printed where there is a console, in a box where not."""
    if console:
        print(text)
    else:
        window.box(text, warn=warn)


def watch_window(httpd):
    """Closing Qualcite's window stops Qualcite, as closing the blue window did. But never
    while it is working (Adam's decision, 2026-12-20: a run can take a day): then it goes
    on with no window and stops by itself when the work is done, unless the window has been
    opened again by then, which starting Qualcite again does."""
    while True:
        time.sleep(1.5)
        if WINDOW.alive() or busy():
            continue
        time.sleep(1.5)                                  # twice, a moment apart: a window being opened again
        if WINDOW.alive() or busy():
            continue
        httpd.shutdown()
        return


def stop_box(httpd):
    """Where there is neither a window of Qualcite's own nor a console: a box that stays
    open while Qualcite runs in the browser, and stops it when OK is clicked."""
    window.box(NO_EDGE)
    if busy():
        window.box(STILL_BUSY, warn=True)
    while busy():
        time.sleep(1.5)
    httpd.shutdown()


def cmd_serve(a):
    console = not QUIET["on"]                            # False when started with no console (pythonw)
    own = bool(getattr(a, "window", False))
    vt = paint_console() if console else False
    httpd, port, taken = None, a.port, []
    for port in range(a.port, a.port + PORT_TRIES):
        url = "http://localhost:%d/" % port
        try:
            httpd = LocalServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            there = qualcite_on(port, show=own or a.open)
            if there is not None:                        # the Qualcite already running shows itself: only it
                if there.get("window"):                  # can let a browser in (6.4.0). Its window comes forward.
                    window.to_front(int(there.get("pid") or 0))
                print("Qualcite is running already%s." % (": it has been shown again" if there.get("shown") else ""))
                return 0
            taken.append(port)
    if httpd is None:
        tell("Qualcite could not start: ports %d to %d are all in use by other programs.\n"
             "Close one of them, or start Qualcite with another number:  app\\qualcite.py serve --port 8900"
             % (a.port, a.port + PORT_TRIES - 1), console, warn=True)
        return 1
    if taken:
        print("Port %s is in use by another program, so Qualcite is using %d instead.\n"
              % (", ".join(str(t) for t in taken), port))
    print("Qualcite %s is running (this computer only).\n" % VERSION)
    sys.stdout.flush()
    WORD["is"] = entry.keep_word("qualcite", port)
    if own and WINDOW.open(enter_url(port)) and WINDOW.wait_until_there():
        OWN["on"] = True
        print("It is in a window of its own. Close that window to stop.")
        sys.stdout.flush()
        threading.Thread(target=watch_window, args=(httpd, ), daemon=True).start()
    else:
        row = console_row() if console else None
        if console:                                      # an address that lets one browser in, once (6.4.0)
            print("  Open it at  %s\n" % console_link(enter_url(port, lasting=True), vt))
            if console_clicks(lambda: enter_url(port), row):
                print("Click that address, or press Enter in this window, to open Qualcite in your browser.")
            print("The address works once, within ten minutes. Press Enter here, or start Qualcite again, to open it another time.")
        print("Close this window to stop.")
        sys.stdout.flush()
        if a.open or own:
            import webbrowser
            threading.Timer(0.6, lambda: webbrowser.open(enter_url(port))).start()
        if not console:                                  # nothing to close: a box that stops it
            threading.Thread(target=stop_box, args=(httpd, ), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        entry.drop_word("qualcite", port)
        DOOR.stop_all()                              # a Gatehouse this run started goes with it
    return 0


def show(step, r):
    """One line for a step: counts and nothing else."""
    print("[%s] %s: %s" % ("ok" if r.get("ok") else "FAILED", step, json.dumps(r.get("counts", {}), sort_keys=True)))
    if "sources" in r:
        print("Sources: %s; with no group: %d; interviewee not identified: %d"
              % (json.dumps(r["sources"], sort_keys=True), r.get("no_group", 0), r.get("not_identified", 0)))
    if "recordings" in r:
        print("Recordings: %s" % json.dumps(r["recordings"], sort_keys=True))
    return 0 if r.get("ok") else 1


def keep_qdpx(st):
    """Bring the project's .qdpx file up to date and say so in counts. Returns 0 or 1."""
    r = qdpx.write(st, VERSION)
    if r.get("error") or not r.get("file"):
        print("[FAILED] .qdpx: not written")
        return 1
    print("[ok] .qdpx %s: %s; schema check: %s" % ("written" if r.get("changed") else "already current",
                                                  json.dumps(r.get("counts", {}), sort_keys=True), r.get("validated")))
    return 0


QUIET = {"on": False}


def quiet_start():
    """Started with no console (pythonw, as Qualcite.cmd does since 6.0.0) there is nothing
    to print to, and print's flush would stop the program (seen on the laptop, 2026-12-20:
    exit code 1). What would have been printed goes nowhere; what must be said is said in
    a box (window.box)."""
    if sys.stdout is None or sys.stderr is None:
        QUIET["on"] = True
        nowhere = open(os.devnull, "w", encoding="utf-8")
        sys.stdout = sys.stdout or nowhere
        sys.stderr = sys.stderr or nowhere


def main(argv=None):
    quiet_start()
    ap = argparse.ArgumentParser(description="Qualcite %s. Commands print counts only." % VERSION)
    ap.add_argument("--machine", default=None, help="the machine file (default config/projects.json)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="start Qualcite")
    s.add_argument("--port", type=int, default=DEFAULT_PORT)
    s.add_argument("--open", action="store_true")
    s.add_argument("--window", action="store_true",
                   help="in a window of its own (Microsoft Edge's app mode); in the browser where Edge is not found")
    s = sub.add_parser("new", help="set up a project and its locked store")
    s.add_argument("project")
    s.add_argument("--name", required=True)
    s.add_argument("--group", action="append", default=[], metavar="CODE=Label",
                   help="a participant group; repeat for each. Leave out for a project without groups")
    s.add_argument("--onedrive", default=None, help="the OneDrive folder, if Windows does not report it")
    sub.add_parser("open", help="add an existing project to this computer's list").add_argument("project")
    s = sub.add_parser("confirm-locked", help="tell this computer where a project's locked store is")
    s.add_argument("project")
    s.add_argument("locked", nargs="?", default="")
    for name, text in (("status", "counts for the project and its locked store"),
                       ("scan", "find the names"), ("build", "build the table"), ("check", "check the table"),
                       ("codes", "give every participant a code in place of a pseudonym (once, for an older table)"),
                       ("codes-undo", "put back the newest backup of the table made before any participant had a "
                                      "code (undoes the change-over to codes; later rows are not in it)"),
                       ("apply", "anonymise the transcripts"),
                       ("handover", "counts of what is waiting for an AI"),
                       ("ai-export", "write the anonymised text and codebook for an AI to code"),
                       ("draft", "the language model on this computer reads the raw transcripts and adds to "
                                 "the scan: suggestions for step 3, and mishearings of names the table holds"),
                       ("build-site", "build the site into its own folder, 'web' in the locked store")):
        sub.add_parser(name, help=text).add_argument("project")
    s = sub.add_parser("carry", help="bring a study forward into this new project from an older project's "
                                     "locked store: raw transcripts, chat, the table, the review workbook and "
                                     "your decisions are copied; recordings and audio are moved")
    s.add_argument("project")
    s.add_argument("--from", dest="old", required=True, metavar="FOLDER", help="the older locked store")
    s.add_argument("--copy-recordings", action="store_true", help="copy the recordings and audio, not move them")
    s = sub.add_parser("bundle", help="write a read-only copy of the site, with its recordings, for a "
                                      "co-researcher: a folder and a zip, opened by LAUNCH.cmd")
    s.add_argument("project")
    s.add_argument("--to", required=True, metavar="FOLDER", help="the folder to write the bundle into")
    s.add_argument("--approval", default="", help="the ethics approval reference, where it is to differ from "
                                                  "the one on the project's Settings page")
    s.add_argument("--holders", required=True, help="who may hold this copy")
    s.add_argument("--no-zip", action="store_true", help="write the folder only")
    sub.add_parser("backups", help="thin the backups of the table: older ones are moved to backups/archive, "
                                   "never deleted").add_argument("project")
    s = sub.add_parser("tidy", help="the language model on this computer tidies the wording of every raw "
                                    "transcript, a piece at a time, into the locked store (version 3, step 4)")
    s.add_argument("project")
    s.add_argument("--piece-words", type=int, default=tidying.PIECE_WORDS,
                   help="about how many words go to the model at a time (default %d)" % tidying.PIECE_WORDS)
    s = sub.add_parser("run", help="the unattended run, after you have checked the table: the model server "
                                   "started if none is running, mishearings of names in the table, anonymising, "
                                   "tidying, twins, the project's text and .qdpx, the site (version 3, step 6). "
                                   "Stop it with Ctrl+C; run it again to go on")
    s.add_argument("project")
    s.add_argument("--only", choices=unattended.PARTS, metavar="PART",
                   help="do one part by itself, as the run would (since 2.9.37): %s. It is not counted as a run"
                        % ", ".join("'%s'" % x for x in unattended.PARTS))
    sub.add_parser("look", help="the language model on this computer takes a second look at the anonymised "
                                "twins, before they go to an outside AI to be coded; what it finds comes to step 3 "
                                "(version 3, step 7)").add_argument("project")
    sub.add_parser("twin", help="make the anonymised twin of each interview from its tidied wording, and build "
                                "the project's text from the twins; codings are carried across (version 3, "
                                "step 5)").add_argument("project")
    sub.add_parser("nvivo", help="write the identifiable NVivo file with synchronised recordings into the "
                                 "locked store (Workflow page, step 4: the qdpx segment; version 3, build step 9); prints counts only"
                   ).add_argument("project")
    s = sub.add_parser("add", help="add one row to the table")
    s.add_argument("project")
    s.add_argument("--sheet", required=True)
    s.add_argument("--term", required=True)
    s.add_argument("--substitution", required=True)
    s.add_argument("--form", default="")
    s = sub.add_parser("sources", help="build each source's text into the project; codings are carried across")
    s.add_argument("project")
    s.add_argument("--zoom-turns", action="store_true", help="use Zoom's own turns, not the tidied wording")
    s = sub.add_parser("ai-import", help="import an AI's codings")
    s.add_argument("project")
    s.add_argument("file")
    s.add_argument("--user", default=None, help="the name the codings are recorded under (default: the "
                                                 "project's own setting, 'Claude (auto)' until changed)")
    s = sub.add_parser("export-qdpx", help="bring the project's .qdpx file up to date; optionally copy it")
    s.add_argument("project")
    s.add_argument("out", nargs="?", default="", help="also copy the file here")
    s = sub.add_parser("import-qdpx", help="read codes and codings back from a .qdpx onto sources already "
                                            "in the project")
    s.add_argument("project")
    s.add_argument("file")
    s.add_argument("--check", action="store_true", help="count what would come in; change nothing")
    s = sub.add_parser("model", help="the language model on this computer: set up, and how things stand")
    s.add_argument("--setup", action="store_true", help="make config/model.json and the key file")
    s.add_argument("--new-key", action="store_true", help="make a new key (the server must be started again with it)")
    s.add_argument("--url", default="", help="where the model server is; this computer only (default %s)"
                                              % localmodel.DEFAULT_URL)
    s.add_argument("--digest", action="store_true", help="also compare the model file's SHA-256 with Phase 0's")
    s.add_argument("--test", action="store_true", help="start the server, make the four checks of 'Test the model "
                                                       "now' on the Settings page, and stop it")
    s.add_argument("--server", default=None, metavar="FILE", help="where the model server's program (llama-server) "
                   "is on this computer, so that Qualcite can start it for a run; not in a OneDrive folder")
    s.add_argument("--model-file", default=None, metavar="FILE", help="where the model file (.gguf) is on this "
                   "computer; not in a OneDrive folder")
    a = ap.parse_args(argv)
    DESK.machine_file = a.machine
    if a.cmd == "serve":
        try:
            return cmd_serve(a)
        except Exception as err:                         # with no console, a failure would be silent
            if not QUIET["on"]:
                raise
            window.box("Qualcite could not start.\n\n%s: %s" % (type(err).__name__, err), warn=True)
            return 1
    if a.cmd == "model":
        return cmd_model(a)
    try:
        machine = DESK.machine()
        if a.cmd == "new":
            groups = [{"code": g.split("=", 1)[0], "label": g.split("=", 1)[-1]} for g in a.group]
            project, _locked = model.create_project(a.project, a.name, groups, machine, a.onedrive)
            print("[ok] project set up, with %d group(s). Its locked store is in '%s' in your OneDrive folder."
                  % (len(project.groups), model.LOCKED_PARENT))
            return 0
        st = Study(a.project)                         # refuses a 0.6.2 project, and says why
        if a.cmd == "open":
            machine.open(st.p)
            print("[ok] project added to this computer's list: %s" % json.dumps(st.p.summary(), sort_keys=True))
            return 0
        if a.cmd == "confirm-locked":
            folder = a.locked or machine.suggested_locked(st.p)
            if not folder:
                raise ModelError("No OneDrive folder was found on this computer.")
            machine.confirm_locked(st.p, folder)
            print("[ok] locked store confirmed for this computer")
            return 0
        if st.p.id not in machine.d["projects"]:
            machine.open(st.p)
        if a.cmd == "status":
            print("Project: %s" % json.dumps(st.p.summary(), sort_keys=True))
            d = prep_status(st)
            if d["locked_known"]:
                print("Locked store: %s" % json.dumps({k: d[k] for k in ("raw", "recordings", "review", "table",
                                                                          "with_recording")}, sort_keys=True))
            else:
                print("Locked store: not known on this computer")
            fs = d["files"]
            print("Sources: %s" % json.dumps({"in the project": len([f for f in fs if f["in_project"]]),
                                              "built from a twin": len([f for f in fs if f["wording"] == "model"]),
                                              "built from Zoom's turns": len([f for f in fs if f["in_project"]
                                                                              and f["wording"] != "model"]),
                                              "changed since built": len([f for f in fs if f["stale"]])},
                                             sort_keys=True))
            return 0
        if a.cmd == "handover":
            print("Hand-over: %s" % json.dumps(handover.counts(handover.report(st, raw_without(st))), sort_keys=True))
            return 0
        if a.cmd in ("carry", "backups"):
            if not DESK.locked(st):
                raise ModelError(NO_STORE)
            prep = model.Prepare(st.p, machine)
            if a.cmd == "backups":
                return show("backups", {"ok": True, "counts": model.thin_backups(prep.locked)})
            return show("carry", model.carry(prep, a.old, not a.copy_recordings))
        st.backup()
        if a.cmd in ("scan", "build", "check", "codes", "apply"):
            code = show(a.cmd, prep_do(st, a.cmd, {}))
            if a.cmd == "apply":
                st.fresh()
                keep_qdpx(st)
            return code
        if a.cmd == "codes-undo":
            if not DESK.locked(st):
                raise ModelError(NO_STORE)
            return show("codes-undo", model.Prepare(st.p, machine).codes(undo=True))
        if a.cmd == "add":
            return show("add", prep_do(st, "add", {"sheet": a.sheet, "term": a.term, "substitution": a.substitution,
                                                   "form": a.form}))
        if a.cmd == "sources":
            code = show("sources", prep_do(st, "finish", {"mode": "zoom" if a.zoom_turns else "auto"}))
            return keep_qdpx(st) or code
        if a.cmd == "draft":
            if not DESK.locked(st):
                raise ModelError(NO_STORE)
            prep = model.Prepare(st.p, machine)
            prep.no_chat_in_raw()

            def say(done, of, what):
                print("  %d of %d (%s)" % (done, of, what), flush=True)
            try:
                r = draft.run(prep, model_config(), say, None, handover.next_marker(st))
            except localmodel.Refused as err:
                raise ModelError("%s Nothing was sent to it." % err)
            for k in sorted(r["counts"]):
                print("  %-70s %d" % (k, r["counts"][k]))
            print("[ok] the list is in step 3 of the Workflow page" if r["ok"] else "Stopped part-way.")
            return 0 if r["ok"] else 1
        if a.cmd == "tidy":
            if not DESK.locked(st):
                raise ModelError(NO_STORE)
            prep = model.Prepare(st.p, machine)
            prep.no_chat_in_raw()

            def say(done, of, what):
                print("  %d of %d (%s)" % (done, of, what), flush=True)
            try:
                r = tidying.run(prep, model_config(), say, None, max(20, a.piece_words))
            except localmodel.Refused as err:
                raise ModelError("%s Nothing was sent to it." % err)
            for k in sorted(r["counts"]):
                print("  %-70s %d" % (k, r["counts"][k]))
            if r["why"]:
                print("The model server stopped answering: %s" % r["why"])
            print("[ok] tidied wording is in the locked store" if r["ok"]
                  else "Stopped part-way. What was answered is kept: run it again to go on.")
            return 0 if r["ok"] else 1
        if a.cmd == "run":
            stopping = threading.Event()

            def say(done, of, what):
                print("  part %d of %d: %s" % (done + 1, of, what), flush=True)
            import signal
            old = signal.signal(signal.SIGINT, lambda *x: (stopping.set(), print(
                "  Stopping after the question now being asked...", flush=True)))
            try:
                r = run_now(st, say, stopping.is_set, only=a.only)
            finally:
                signal.signal(signal.SIGINT, old)
            for name in unattended.PARTS:
                for k in sorted(r["parts"].get(name) or {}):
                    print("  %-12s %-66s %s" % (name, k, r["parts"][name][k]))
            print("The report:")
            for k, v in r["report"].items():
                print("  %-78s %s" % (k, v))
            if r["why"]:
                print(r["why"])
            if a.only and r["ok"]:
                print("[ok] the part '%s' is done by itself; the report of the last run is as it was" % a.only)
                return 0
            print("[ok] the run is finished and the site is built" if r["ok"] else
                  "Stopped%s. What was done is kept: run it again to go on."
                  % (" at '%s'" % r["at"] if r["at"] else ""))
            return 0 if r["ok"] else 1
        if a.cmd == "look":
            prep = run_check(st)

            def say(done, of, what):
                print("  %d of %d (%s)" % (done, of, what), flush=True)
            try:
                r = look_now(st, prep, say)
            except localmodel.Refused as err:
                raise ModelError("%s What was read is kept: run it again to go on." % err)
            for k in sorted(r["counts"]):
                print("  %-70s %d" % (k, r["counts"][k]))
            print("[ok] what was found is in step 3 of the Workflow page")
            return 0
        if a.cmd == "twin":
            if not DESK.locked(st):
                raise ModelError(NO_STORE)
            code = show("twin", twin.make(model.Prepare(st.p, machine)))
            if code:
                print("No twin was made. Run 'apply' and then 'tidy' first.")
                return code
            st.fresh()
            code = show("sources", prep_do(st, "finish", {"mode": "auto"}))
            return keep_qdpx(st) or code
        if a.cmd == "nvivo":
            r = nvivo_build(st)
            for k in sorted(r["counts"]):
                print("  %s: %d" % (k, r["counts"][k]))
            print("[ok] the NVivo file with recordings is in the folder 'nvivo' of the locked store "
                  "(checked against the standard: %s)" % r["validated"])
            return 0
        if a.cmd == "ai-export":
            print("[ok] %s" % json.dumps(export_do(st), sort_keys=True))
            return 0
        if a.cmd == "bundle":
            m = DESK.machine()
            r = bundle.write(st, m.locked_for(st.p), a.to, a.approval or approval_of(st), a.holders, VERSION,
                             make_zip=not a.no_zip, site_dir=m.site_for(st.p))
            print("[ok] bundle written: %s" % json.dumps(r["counts"], sort_keys=True))
            return 0
        if a.cmd == "build-site":
            r = site_build(st)
            print("[ok] site built in its own folder: %s" % json.dumps(r["counts"], sort_keys=True))
            return 0
        if a.cmd == "ai-import":
            with open(a.file, encoding="utf-8") as f:
                r = exchange.ai_import(st, json.load(f), a.user or st.ai_user())
            print("[ok] %d codings added (%d duplicates skipped, %d not placed, %d codes used)"
                  % (r["added"], r["duplicates"], len(r["failures"]), len(r["codes"])))
            keep_qdpx(st)
            return 1 if r["failures"] else 0
        if a.cmd == "export-qdpx":
            code = keep_qdpx(st)
            if a.out and not code:
                shutil.copyfile(st.p.path("qdpx", qdpx.file_name(st.p)), a.out)
                print("[ok] copied")
            return code
        if a.cmd == "import-qdpx":
            r = qdpx.read_back(st, a.file, apply=not a.check)
            for part in ("sources", "codes", "codings"):
                print("%s: %s" % (part.capitalize(), json.dumps(r[part], sort_keys=True)))
            if r["applied"]:
                print("[ok] brought in: %s. The project file was backed up first."
                      % json.dumps(r["added"], sort_keys=True))
                keep_qdpx(st)
            else:
                print("[ok] checked only; nothing was changed")
            return 0
    except ModelError as err:
        print("Not done. %s" % err)
        return 1
    except ValueError as err:
        print("Not done. %s" % err)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
