#!/usr/bin/env python3
"""workshopdoor.py - the main program's side of the wall round the prompt workshop
(docs/DESIGN.md section 18; Adam, 2026-12-16).

The prompt workshop (the folder `workshop` beside `app`) is a program of its own and the
only part of Qualcite that may reach an outside AI. This module is all the main program
has to do with it: it starts the workshop for a project, and it stops what it started.

WHAT PASSES BETWEEN THE TWO PROGRAMS, and nothing else:
  - the command, which names two folders of the project and no other path: its AI export
    folder (`ai_export`) and the workshop's own folder (`workshop`). The locked store,
    config/projects.json and the table are never named to it;
  - one line the workshop writes when it has started: the number of the port it listens
    on (or why it did not start);
  - the closing of the workshop's input, which is how it is told to stop, and how it
    learns that Qualcite itself has gone.

The main program never connects to the workshop and the workshop never connects to the
main program: this module makes no connection of any kind (tests/test_localmodel.py and
tests/test_workshop.py hold that). The browser opens the workshop's own page at its own
address. Standard library only.
"""
import os
import subprocess
import sys
import threading

sys.dont_write_bytecode = True

import model                               # noqa: E402

PROGRAM_FILE = os.path.join(model.PROGRAM, "workshop", "workshop.py")
EXPORT_NAME, OWN_NAME = "ai_export", "workshop"
START_WAIT = 20                            # seconds for the workshop to say it is listening


def command(project):
    """The command the workshop is started with, as a list: two folders of the project
    folder and no other path."""
    return [sys.executable, "-B", PROGRAM_FILE, "--export", project.path(EXPORT_NAME),
            "--own", project.path(OWN_NAME), "--stay"]


class Door:
    """The workshops this run of Qualcite has started, one for a project at most."""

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

    def start(self, st):
        with self.lock:
            w = self._alive(st.p.id)
            if w:
                return {"running": True, "port": w["port"]}
            if not os.path.isfile(PROGRAM_FILE):
                raise ValueError("The prompt workshop's program is not in Qualcite's folder. Run Qualcite-UPDATE.cmd.")
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            try:
                proc = subprocess.Popen(command(st.p), cwd=model.PROGRAM, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags)
            except OSError as err:
                raise ValueError("The prompt workshop could not be started: %s" % err)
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
                raise ValueError("The prompt workshop did not start. " + line[13:])
            raise ValueError("The prompt workshop did not start within %d seconds." % START_WAIT)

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

    def stop_all(self):
        with self.lock:
            all_, self.open = list(self.open.values()), {}
        for w in all_:
            self._shut(w["proc"])
