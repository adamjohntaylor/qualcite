#!/usr/bin/env python3
"""gatehousedoor.py - the main program's side of the wall round Gatehouse
(docs/DESIGN-history.md section 18; Adam, 2026-12-16).

Gatehouse (the folder `gatehouse` beside `app`) is a program of its own and the
only part of Qualcite that may reach an outside AI. This module is all the main program
has to do with it: it starts Gatehouse for a project, and it stops what it started.

WHAT PASSES BETWEEN THE TWO PROGRAMS, and nothing else:
  - the command, which names two folders of the project and no other path: its AI export
    folder (`ai_export`) and Gatehouse's own folder (`gatehouse`). The locked store,
    config/projects.json and the table are never named to it;
  - one line Gatehouse writes when it has started: the number of the port it listens
    on (or why it did not start);
  - the closing of Gatehouse's input, which is how it is told to stop, and how it
    learns that Qualcite itself has gone.

AND, SINCE 3.3.2 (Adam, 2026-12-17: Gatehouse's settings on Qualcite's Settings page):
Gatehouse is run once for each thing asked on that card, with --settings and no folder of
any project: one line of JSON on its input (what to do; the provider, address and model;
or the API key as typed, which passes through and is kept nowhere here), and one line of
JSON back (the settings and whether a key is kept, never the key; or the reason in plain
words). Gatehouse reads and writes its own settings folder and, for *Check the key*, asks
the provider for its list of models. This program still connects to nothing.

The main program never connects to Gatehouse and Gatehouse never connects to the
main program: this module makes no connection of any kind (tests/test_localmodel.py and
tests/test_gatehouse.py hold that). The browser opens Gatehouse's own page at its own
address. Standard library only.
"""
import json
import os
import subprocess
import sys
import threading

sys.dont_write_bytecode = True

import model                               # noqa: E402

PROGRAM_FILE = os.path.join(model.PROGRAM, "gatehouse", "gatehouse.py")
EXPORT_NAME, OWN_NAME = "ai_export", "gatehouse"
TICKET_WAIT = 10                           # seconds for it to give a ticket for its page (6.4.0)
START_WAIT = 20                            # seconds for Gatehouse to say it is listening
SETTINGS_WAIT = 90                         # seconds for one thing asked of its settings (a check reaches out)
SETTINGS_DO = ("state", "save", "key", "forget", "check")


def kept_in(place):
    """Since 4.2.0: where this computer keeps Gatehouse's settings and key, when it is not
    the usual folder (chosen on the Settings page; model.Machine.gatehouse_place). The one
    path that is not the project's, and never a folder of Qualcite's or of a project."""
    return ["--kept-in", place] if place else []


def command(project, place=""):
    """The command Gatehouse is started with, as a list: two folders of the project
    folder and no other path (but its own settings folder, where one was chosen)."""
    return [sys.executable, "-B", PROGRAM_FILE, "--export", project.path(EXPORT_NAME),
            "--own", project.path(OWN_NAME), "--stay"] + kept_in(place)


def settings_command(place=""):
    """The command for one thing asked of Gatehouse's settings: no path at all (but its
    own settings folder, where one was chosen)."""
    return [sys.executable, "-B", PROGRAM_FILE, "--settings"] + kept_in(place)


def settings(request, place=""):
    """Ask Gatehouse to do one thing with its settings (`do`: state, save, key, forget,
    check). Returns what it answers; ValueError with its reason in plain words."""
    do = (request or {}).get("do") or "state"
    if do not in SETTINGS_DO:
        raise ValueError("Not understood.")
    line = {"do": do}
    for name in {"save": ("provider", "address", "model"), "key": ("key", "provider", "address")}.get(do, ()):
        line[name] = str(request.get(name) or "")
    if not os.path.isfile(PROGRAM_FILE):
        raise ValueError("Gatehouse's program is not in Qualcite's folder. Run Qualcite-UPDATE.cmd.")
    try:
        done = subprocess.run(settings_command(place), cwd=model.PROGRAM, input=(json.dumps(line) + "\n").encode("utf-8"),
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=SETTINGS_WAIT,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        raise ValueError("Gatehouse did not answer within %d seconds." % SETTINGS_WAIT)
    except OSError as err:
        raise ValueError("Gatehouse could not be started: %s" % err)
    said = done.stdout.decode("utf-8", "replace").strip().splitlines()
    try:
        answer = json.loads(said[-1]) if said else None
    except ValueError:
        answer = None
    if not isinstance(answer, dict):
        raise ValueError("Gatehouse gave no answer.")
    if "error" in answer:
        raise ValueError(str(answer["error"]))
    return answer


class Door:
    """Gatehouses this run of Qualcite has started, one for a project at most."""

    def __init__(self):
        self.lock = threading.Lock()
        self.open = {}                     # project id -> {"proc": Popen, "port": int}

    def _alive(self, pid):
        w = self.open.get(pid)
        if w and w["proc"].poll() is not None:        # it has gone by itself
            self._shut(w["proc"])
            del self.open[pid]
            w = None
        return w

    def status(self, st):
        """{"running": bool, "port": int}: whole numbers and yes or no."""
        with self.lock:
            w = self._alive(st.p.id)
            return {"running": bool(w), "port": w["port"] if w else 0}

    def start(self, st, place=""):
        with self.lock:
            w = self._alive(st.p.id)
            if w:
                return {"running": True, "port": w["port"]}
            if not os.path.isfile(PROGRAM_FILE):
                raise ValueError("Gatehouse's program is not in Qualcite's folder. Run Qualcite-UPDATE.cmd.")
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            try:
                proc = subprocess.Popen(command(st.p, place), cwd=model.PROGRAM, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags)
            except OSError as err:
                raise ValueError("Gatehouse could not be started: %s" % err)
            said = []
            reader = threading.Thread(target=lambda: said.append(proc.stdout.readline()), daemon=True)
            reader.start()
            reader.join(START_WAIT)
            line = (said[0] if said else b"").decode("utf-8", "replace").strip()
            if line.startswith("listening ") and line[10:].isdigit():
                self.open[st.p.id] = {"proc": proc, "port": int(line[10:])}
                return {"running": True, "port": int(line[10:])}
            self._shut(proc)
            if line.startswith("not started: "):
                raise ValueError("Gatehouse did not start. " + line[13:])
            raise ValueError("Gatehouse did not start within %d seconds." % START_WAIT)

    def enter_url(self, st):
        """An address that lets one browser in to this project's Gatehouse, once (6.4.0). The
        ticket in it is made by Gatehouse, asked for down the pipe this program started it
        with: no connection is made. '' where it is not running or does not answer."""
        with self.lock:
            w = self._alive(st.p.id)
            if not w:
                return ""
            said = []

            def ask():
                try:
                    w["proc"].stdin.write(b"ticket\n")
                    w["proc"].stdin.flush()
                    said.append(w["proc"].stdout.readline())
                except (OSError, ValueError):
                    pass
            t = threading.Thread(target=ask, daemon=True)
            t.start()
            t.join(TICKET_WAIT)
            line = (said[0] if said else b"").decode("ascii", "replace").strip()
            ticket = line[7:] if line.startswith("ticket ") else ""
            if not 20 <= len(ticket) <= 80 or not ticket.replace("-", "").replace("_", "").isalnum():
                return ""
            return "http://localhost:%d/enter?t=%s" % (w["port"], line[7:])

    @staticmethod
    def _shut(proc):
        """Close its input, which tells it to stop; then make sure."""
        for pipe in (proc.stdin, ):
            try:
                pipe.close()
            except (OSError, ValueError):
                pass
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            try:
                proc.terminate()
                proc.wait(10)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    proc.kill()
                except OSError:
                    pass
        try:
            proc.stdout.close()
        except (OSError, ValueError):
            pass

    def stop(self, st):
        with self.lock:
            w = self.open.pop(st.p.id, None)
        if w:
            self._shut(w["proc"])
        return {"running": False, "port": 0}

    def any_open(self):
        """True while a Gatehouse this run started is running (6.5.0: no update then)."""
        with self.lock:
            return any(self._alive(pid) for pid in list(self.open))

    def stop_all(self):
        with self.lock:
            all_, self.open = list(self.open.values()), {}
        for w in all_:
            self._shut(w["proc"])
