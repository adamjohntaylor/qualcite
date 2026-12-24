#!/usr/bin/env python3
"""updatedoor.py - the main program's side of the updater (6.5.0; Adam, 2026-12-24).

The updater (the folder `updater` beside `app`) is a program of its own and the only
part of Qualcite that asks GitHub anything. This module is all the main program has to
do with it: it starts the updater when the researcher presses the link on the Settings
page, reads the lines the updater prints, and, for an update, starts the copy of the
updater that puts the new version in place once Qualcite has ended.

WHAT PASSES BETWEEN THE TWO PROGRAMS, and nothing else:
  - the command: one word (`check` or `fetch`), and no path, address or version. The
    page cannot supply any: what it sends with a press is not read. For the copy that
    makes the swap: `swap`, the number of this process, and how Qualcite was started
    (`window` or `console`);
  - lines of JSON the updater prints: the two version numbers, how far a download has
    got, the name of the dated folder it made ready, or why it stopped, in plain words;
  - the file `updates\\last.json` in Qualcite's folder, which the updater writes when
    an update has ended and this module reads for the Projects page.

The main program never connects to GitHub, and this module makes no connection of any
kind (tests/test_localmodel.py and tests/test_updater.py hold that). Standard library only.
"""
import json
import os
import re
import subprocess
import sys
import threading

sys.dont_write_bytecode = True

import model                               # noqa: E402

PROGRAM_FILE = os.path.join(model.PROGRAM, "updater", "updater.py")
UPDATES = os.path.join(model.PROGRAM, "updates")
NOTES = "https://github.com/adamjohntaylor/qualcite/releases/tag/v%s"     # what has changed: opened by the researcher
CHECK_WAIT = 25                            # seconds for the updater to say which version is the latest
VERSION_RX = re.compile(r"\d{1,4}\.\d{1,4}\.\d{1,4}$")
WORK_RX = re.compile(r"\d{4}-\d\d-\d\d_\d{6}_\d{1,4}\.\d{1,4}\.\d{1,4}-to-\d{1,4}\.\d{1,4}\.\d{1,4}$")
NOT_THERE = "The updater is not in Qualcite's folder, so Qualcite cannot check for a newer version from here."
NO_ANSWER = "GitHub did not answer in time."
# 6.5.3: the program files were changed while this Qualcite was open (by git, or by hand), so the files
# and what is running are two versions. Found by Adam, who was told only "The updater gave no answer."
STALE = ("The program files in the Qualcite folder are already version %s, and this window is still running "
         "version %s. Close Qualcite and start it again.")
STEPS = ("ask", "download", "verify", "unpack", "git")


def command(do):
    """The command the updater is started with: one word, and no path of anything."""
    return [sys.executable, "-B", PROGRAM_FILE, do]


def windowless():
    """The Python that runs with no console window, where there is one beside this one."""
    quiet = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return quiet if os.name == "nt" and os.path.isfile(quiet) else sys.executable


def swap_command(work, pid, mode):
    """The command for the copy of the updater in the dated folder, which puts the new
    version in place after this process has ended."""
    return [windowless(), "-B", os.path.join(UPDATES, work, "updater.py"), "swap", str(int(pid)),
            "console" if mode == "console" else "window"]


def _line(raw):
    """The last line the updater printed, as a dict; None if it is not one."""
    for text in reversed(raw.decode("utf-8", "replace").strip().splitlines()):
        try:
            d = json.loads(text)
        except ValueError:
            continue
        return d if isinstance(d, dict) else None
    return None


def _said(d, otherwise):
    return str(d.get("said") or otherwise)[:400] if isinstance(d, dict) else otherwise


def stale(d, running):
    """The sentence for an updater that found another version in the folder than the one
    that is running; None where that is not what happened."""
    have = str(d.get("have")) if isinstance(d, dict) and d.get("ok") is True else ""
    return STALE % (have, running) if VERSION_RX.match(have) and have != running else None


def last():
    """How the last update on this computer went (updates\\last.json), or None. Only what
    the page shows, each thing checked for its shape."""
    try:
        with open(os.path.join(UPDATES, "last.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not VERSION_RX.match(str(d.get("from"))) or not VERSION_RX.match(str(d.get("to"))):
        return None
    kept = str(d.get("kept") or "")[:200]
    return {"when": str(d.get("when") or "")[:40], "from": d["from"], "to": d["to"], "ok": d.get("ok") is True,
            "why": str(d.get("why") or "")[:400],
            "kept": os.path.join(model.PROGRAM, kept) if kept and ".." not in kept else "",
            "edited": [str(x)[:100] for x in d.get("edited") or [] if isinstance(x, str)][:20],
            "needs": [str(x)[:200] for x in d.get("needs") or [] if isinstance(x, str)][:20]}


class Update:
    """What this run of Qualcite knows of updates: what the last check found, and the
    update in hand, if there is one."""

    def __init__(self):
        self.lock = threading.Lock()
        self.found = None                  # the last check's answer: {have, latest, newer, notes}
        self.state = "idle"                # idle, fetching (made ready while Qualcite is open), closing
        self.step, self.done, self.of = "", 0, 0
        self.error = ""

    def status(self):
        with self.lock:
            return {"have": model.VERSION, "state": self.state, "step": self.step, "done": self.done, "of": self.of,
                    "error": self.error, "found": dict(self.found) if self.found else None, "last": last()}

    def check(self):
        """The first press: ask the updater which version is the latest published. What it
        could not find out is an answer too (`could_not`), not an error: nothing is wrong
        with Qualcite when GitHub cannot be reached."""
        with self.lock:
            if self.state != "idle":
                raise ValueError("An update is being made.")
            self.found, self.error = None, ""
        if not os.path.isfile(PROGRAM_FILE):
            return dict(self.status(), could_not=NOT_THERE)
        try:
            done = subprocess.run(command("check"), cwd=model.PROGRAM, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, timeout=CHECK_WAIT,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            d = _line(done.stdout)
        except subprocess.TimeoutExpired:
            return dict(self.status(), could_not=NO_ANSWER)
        except OSError:
            d = None
        if not d or d.get("ok") is not True or not VERSION_RX.match(str(d.get("latest"))) \
                or d.get("have") != model.VERSION:
            return dict(self.status(), could_not=stale(d, model.VERSION) or _said(d, "The updater gave no answer."))
        with self.lock:
            self.found = {"have": model.VERSION, "latest": d["latest"], "newer": d.get("newer") is True,
                          "notes": NOTES % d["latest"]}
        return self.status()

    def begin(self, ready):
        """The second press: have the updater make the new version ready while Qualcite is
        still open, in a thread, then call ready(work), which hands over and closes. Only
        after a check that found a newer version."""
        with self.lock:
            if self.state != "idle":
                raise ValueError("An update is being made.")
            if not self.found or not self.found["newer"]:
                raise ValueError("Check for the latest version first.")
            self.state, self.step, self.done, self.of, self.error = "fetching", "ask", 0, 0, ""
        threading.Thread(target=self._fetch, args=(ready, ), daemon=True).start()
        return self.status()

    def _fetch(self, ready):
        d = None
        try:
            proc = subprocess.Popen(command("fetch"), cwd=model.PROGRAM, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for raw in proc.stdout:
                d = _line(raw) or d
                if d and d.get("step") in STEPS:
                    with self.lock:
                        self.step = d["step"]
                        self.done = d["done"] if isinstance(d.get("done"), int) else 0
                        self.of = d["of"] if isinstance(d.get("of"), int) else 0
            proc.wait()
            proc.stdout.close()
        except OSError:
            d = None
        work = str(d.get("work") or "") if d and d.get("ok") is True else ""
        if not WORK_RX.match(work) or not os.path.isfile(os.path.join(UPDATES, work, "updater.py")):
            return self.fail(_said(d, "The updater gave no answer. Nothing has been changed."))
        try:
            ready(work)
        except Exception as err:
            self.fail("The update could not be begun (%s). Nothing has been changed." % err.__class__.__name__)

    def fail(self, why):
        with self.lock:
            self.state, self.step, self.error, self.found = "idle", "", why, None

    def hand_over(self, work, pid, mode):
        """Start the copy of the updater that waits for this process to end and then puts
        the new version in place. It is left to run by itself: nothing of it is read."""
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen(swap_command(work, pid, mode), cwd=os.path.join(UPDATES, work), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, close_fds=True)
        with self.lock:
            self.state, self.step = "closing", "closing"
