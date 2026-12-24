#!/usr/bin/env python3
"""modelserver.py - Qualcite starts and stops the model server itself for an unattended
run (docs/DESIGN-history.md section 16, build step 6; Adam, 2026-12-07).

A server already running at the address in config/model.json, that takes Qualcite's key
and refuses a request without it, is used as it is found and is never stopped here.
Otherwise Qualcite starts llama.cpp's own server (llama-server) and stops what it started
when the run ends. Only a server Qualcite started is ever stopped by it.

THE WORDS THAT KEEP THE SERVER SHUT IN are written once, here, and tested:

    --host 127.0.0.1     it listens on this computer only
    --port N             the port of the address in config/model.json
    --offline            the server's own switch against any use of the network
    --no-webui           its chat page is off
    --no-slots           the page that shows what a slot is working on is off (it would show
                         a transcript's wording to any program that asked)
    --api-key-file FILE  the key is read from config/model-key.txt: it is never on the
                         command line, where other programs could read it, and never on screen
    -c 16384  -np 1      the context and the single slot measured in Phase 0

Checked against the server's own documentation (tools/server/README.md in
github.com/ggml-org/llama.cpp) on 2026-12-08: every one of these is listed there, and
--no-webui and --no-ui are two names for one switch. docs/PHASE-0.md section 4 has the
command as it was first typed by hand.

The paths of the server's program and of the model file are this computer's own settings
(config/model.json, set on the Settings page). Neither may be in a OneDrive folder.

This module makes no connection: whether the server answers is asked through
app/localmodel.py. What the server writes on its own output is thrown away (at its usual
setting it is timings and counts, but nothing of it is kept). Standard library only.
"""
import json
import os
import subprocess
import sys
import time

sys.dont_write_bytecode = True

import localmodel                          # noqa: E402
import model                               # noqa: E402

CONTEXT = 16384                            # as measured in Phase 0 (docs/PHASE-0.md section 4)
SLOTS = 1
START_WAIT = 300                           # seconds for a model of about 6 GB to load before giving up
RESTARTS = 5                               # how often a server that fell over is started again in one run
FIXED = ("--offline", "--no-webui", "--no-slots")
BEFORE = []                                # empty, always, in use. The tests put the path of a stand-in script here
                                           # and name Python as the program, since no real server is in their reach


def command(config):
    """The command Qualcite starts the server with, as a list. The key is not in it: the
    server reads it from the key file."""
    ip, port, _prefix = localmodel.loopback_address(config.url)
    return [config.server_program] + list(BEFORE) + ["-m", config.model_file, "--host", "127.0.0.1", "--port", str(port)] + list(FIXED) + \
        ["-c", str(CONTEXT), "-np", str(SLOTS), "--api-key-file", config.key_file()]


def shown(config):
    """The same command as one line, for the record of a run. No key is in it."""
    return " ".join('"%s"' % a if " " in a else a for a in command(config))


def in_onedrive(path, machine=None):
    """True if the path is inside a OneDrive folder of this computer."""
    roots = list(model.onedrive_roots())
    if machine is not None:                            # and the one this computer's settings name, if any
        try:
            own = machine.onedrive_root()
            if own:
                roots.append(own)
        except Exception:
            pass
    return any(model.inside(path, r) for r in roots if r)


def check_paths(config, machine=None):
    """Refused, in plain words, unless Qualcite can start the server: both paths set, both
    files there, neither in a OneDrive folder, a key made, the address 127.0.0.1."""
    if not (config.exists and config.key):
        raise localmodel.Refused("The language model is not set up on this computer yet (Settings).")
    ip, _port, _prefix = localmodel.loopback_address(config.url)
    if ip != "127.0.0.1":
        raise localmodel.Refused("Qualcite starts the model server at 127.0.0.1 only. Change the address on the "
                                 "Settings page, or start the server yourself.")
    for path, what in ((config.server_program, "the model server's program (llama-server)"),
                       (config.model_file, "the model file")):
        if not path:
            raise localmodel.Refused("No model server is running, and Qualcite cannot start one: the Settings page "
                                     "does not say where %s is on this computer." % what)
        if not os.path.isfile(path):
            raise localmodel.Refused("No model server is running, and Qualcite cannot start one: %s is not at the "
                                     "place the Settings page gives." % what)
        if in_onedrive(path, machine):
            raise localmodel.Refused("Not started: %s is in a OneDrive folder. The server and the model are kept "
                                     "outside OneDrive." % what)
    if not os.path.isfile(config.key_file()):
        config.save()                                  # the key file is written from the settings


LAST_FILE = "model-last.json"              # beside config/model.json: when the server was last started, and how it went


def last_path(config):
    return os.path.join(os.path.dirname(config.path), LAST_FILE)


def note(config, purpose, ok, why="", started=False, checks=None, model_file=""):
    """Keep, for the Settings page, how the last use of the model server went (5.0.0): when,
    what for, whether it could be given work, and whether Qualcite started it. A setting of
    this computer, beside config/model.json. Nothing of a study is in it and never the key.
    A record that cannot be written is not worth stopping for."""
    rec = {"when": time.strftime("%Y-%m-%dT%H:%M:%S"), "for": str(purpose or "a step"), "ok": bool(ok),
           "why": str(why or ""), "started by Qualcite": bool(started), "model file": str(model_file or "")}
    if checks is not None:
        rec["checks"] = checks
    try:
        os.makedirs(os.path.dirname(last_path(config)), exist_ok=True)
        tmp = last_path(config) + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(rec, f, indent=1, sort_keys=True)
        os.replace(tmp, last_path(config))
    except OSError:
        pass
    return rec


def last(config):
    """The record note() kept, or None."""
    try:
        with open(last_path(config), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and d.get("when") else None
    except (OSError, ValueError):
        return None


def can_start(config, machine=None):
    """'' if Qualcite could start the server itself, otherwise why not, in plain words."""
    try:
        check_paths(config, machine)
        return ""
    except localmodel.Refused as err:
        return str(err)


MISSING_FILE = 0xC0000135                  # Windows' number for "a file this program needs was not found"
NO_RUNTIME = ("The model server could not start: Windows does not have a file it needs, most likely Microsoft's "
              "Visual C++ runtime (MSVCP140.dll). Run Setup.cmd in Qualcite's folder again: it puts it in place.")


def no_box():
    """Where a file a program needs is missing, Windows shows a box and the program waits behind
    it, unseen, until someone clicks: Qualcite then waited its whole five minutes (found in
    Windows Sandbox, 6.1.0). With this the program ends at once with Windows' number instead.
    It holds for this process and for what it starts."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetErrorMode(0x8001)
        except Exception:
            pass


class Running:
    """The model server for the length of one run.

        with modelserver.Running(config) as server:
            ...                       # localmodel.ready(config) holds here
            server.again()            # after a question got no answer: start it again if it was
                                      # Qualcite's and has fallen over; True if it is answering

    `facts` says, for the record of the run: whether Qualcite started it, how often it was
    started again, and the command (no key)."""

    def __init__(self, config, machine=None, wait=START_WAIT, poll=1.0, purpose="a run"):
        self.config, self.machine, self.wait, self.poll = config, machine, wait, poll
        self.purpose = purpose                         # what it is wanted for, in the words of the Settings page
        self.proc = None
        self.facts = {"started by Qualcite": False, "started again": 0, "command": ""}
        self.state = None

    # -- starting
    def _spawn(self):
        check_paths(self.config, self.machine)
        cmd = command(self.config)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        no_box()
        try:
            self.proc = subprocess.Popen(cmd, cwd=os.path.dirname(cmd[0]) or None, stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
        except OSError as err:
            raise localmodel.Refused("The model server could not be started: %s" % err)
        self.facts["command"] = shown(self.config)
        t0 = time.time()
        while time.time() - t0 < self.wait:
            code = self.proc.poll()
            if code is not None:
                self.proc = None
                if code & 0xFFFFFFFF == MISSING_FILE:
                    raise localmodel.Refused(NO_RUNTIME)
                raise localmodel.Refused("The model server stopped as soon as it was started (it gave the number %s). "
                                         "Start it by hand once, in a window, to see what it says." % code)
            st = localmodel.status(self.config)
            if st["answering"] and st["key_accepted"]:
                return
            time.sleep(self.poll)
        self.stop()
        raise localmodel.Refused("The model server was started and did not answer within %d seconds." % self.wait)

    STEPS = 3                                          # look for a server; start one and wait; check it

    def start(self, each=None):
        each = each or (lambda *a: None)
        try:
            each(0, self.STEPS)
            st = localmodel.status(self.config)
            if not st["answering"]:
                each(1, self.STEPS)
                self._spawn()
                self.facts["started by Qualcite"] = True
            each(2, self.STEPS)
            self.state = localmodel.ready(self.config)     # Refused unless it may be given real wording
        except localmodel.Refused as err:              # kept for the Settings page (5.0.0), then said as before
            note(self.config, self.purpose, False, str(err), self.facts["started by Qualcite"])
            raise
        note(self.config, self.purpose, True, "", self.facts["started by Qualcite"], model_file=self.state.get("model_file"))
        return self.state

    def again(self):
        """After a question got no answer. A server Qualcite started that is no longer running
        is started again (RESTARTS times at most in a run). True if a server is answering."""
        if localmodel.status(self.config)["answering"]:
            return True
        if not self.facts["started by Qualcite"] or self.facts["started again"] >= RESTARTS:
            return False                               # a server Qualcite did not start is not its to start again
        self.stop()                                    # if it is still there and not answering, it goes first
        try:
            self._spawn()
            localmodel.ready(self.config)
        except localmodel.Refused:
            return False
        self.facts["started again"] += 1
        return True

    # -- stopping: only what Qualcite started
    def stop(self):
        p, self.proc = self.proc, None
        if p is None or p.poll() is not None:
            return
        try:
            p.terminate()
            p.wait(15)
        except (OSError, subprocess.TimeoutExpired):
            try:
                p.kill()
                p.wait(15)
            except (OSError, subprocess.TimeoutExpired):
                pass

    def __enter__(self):
        try:
            self.start()
        except BaseException:
            self.stop()
            raise
        return self

    def __exit__(self, *a):
        self.stop()
