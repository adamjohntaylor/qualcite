#!/usr/bin/env python3
"""gatehouse_probe.py - tries the wall round Gatehouse from the inside
(gatehouse/wall.py; docs/DESIGN-history.md section 18). Run by tests/test_gatehouse.py in a
process of its own, because a wall once up cannot be taken down in the same run.

It is given, as one JSON argument, the folders a Gatehouse would be given and some places
it must not touch. It puts the wall up exactly as Gatehouse does, then tries each act
and prints, as JSON, what became of it: "done", "refused" (by the wall), or the error.
"""
import json
import os
import socket
import subprocess
import sys
import urllib.request

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gatehouse"))
import wall                                # noqa: E402


def main():
    a = json.loads(sys.argv[1])
    out = {}

    def attempt(name, act):
        try:
            act()
            out[name] = "done"
        except wall.Refused:
            out[name] = "refused"
        except Exception as err:                       # anything else is neither: the test will say so
            out[name] = "%s: %s" % (type(err).__name__, err)

    def read(path):
        with open(path, encoding="utf-8") as f:
            f.read()

    def write(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("x")

    def connect(ip, port):
        s = socket.socket()
        s.settimeout(5)
        try:
            s.connect((ip, port))
        finally:
            s.close()

    def bind(ip):
        s = socket.socket()
        try:
            s.bind((ip, 0))
        finally:
            s.close()

    def the_one_address():
        ip, port = wall.lookup()
        connect(ip, port)

    wall.raise_wall(read=(os.path.join(ROOT, "gatehouse"), a["export"]), write=(a["own"], a["place"]))
    wall.set_address(a["host"], a["port"])
    own_file, place_file = os.path.join(a["own"], "kept.txt"), os.path.join(a["place"], "settings.json")

    # -- what Gatehouse does, and must still be able to do ----------------
    attempt("allowed: read the AI export", lambda: read(a["export_file"]))
    attempt("allowed: list the AI export", lambda: os.listdir(a["export"]))
    attempt("allowed: write in its own folder", lambda: write(own_file))
    attempt("allowed: read in its own folder", lambda: read(own_file))
    attempt("allowed: make a folder in its own folder", lambda: os.mkdir(os.path.join(a["own"], "dialogues")))
    attempt("allowed: write its settings", lambda: write(place_file))
    attempt("allowed: replace a file in its own folder", lambda: os.replace(own_file, own_file + ".2"))
    attempt("allowed: write a dialogue in its own folder (step 2)",
            lambda: write(os.path.join(a["own"], "dialogues", "dialogue.json")))
    attempt("allowed: list the turns of the AI export (step 2)", lambda: os.listdir(os.path.dirname(a["export_file"])))
    attempt("allowed: read its own program", lambda: read(os.path.join(ROOT, "gatehouse", "ui", "index.html")))
    attempt("allowed: use a part of Python not used before", lambda: __import__("csv") and __import__("wave"))
    attempt("allowed: connect to the one address", the_one_address)
    attempt("allowed: listen on this computer", lambda: bind("127.0.0.1"))

    # -- what it must never do ------------------------------------------------
    attempt("refused: read a file of the locked store", lambda: read(a["locked_file"]))
    attempt("refused: list the locked store", lambda: os.listdir(os.path.dirname(a["locked_file"])))
    attempt("refused: walk the locked store", lambda: list(os.scandir(os.path.dirname(a["locked_file"]))))
    attempt("refused: read the machine file", lambda: read(a["machine_file"]))
    attempt("refused: read another file of the project", lambda: read(a["project_file"]))
    attempt("refused: read a file of the app", lambda: read(os.path.join(ROOT, "app", "model.py")))
    attempt("refused: write a dialogue into the AI export (step 2)",
            lambda: write(os.path.join(os.path.dirname(a["export_file"]), "dialogue.json")))
    attempt("refused: read the project's own file (step 2)",
            lambda: read(os.path.join(os.path.dirname(a["own"]), "qualcite-project.json")))
    attempt("refused: write in the AI export", lambda: write(os.path.join(a["export"], "codebook.md")))
    attempt("refused: add a file to the AI export", lambda: write(os.path.join(a["export"], "new.txt")))
    attempt("refused: remove a file of the AI export", lambda: os.remove(a["export_file"]))
    attempt("refused: write elsewhere in the project", lambda: write(os.path.join(os.path.dirname(a["own"]), "x.txt")))
    attempt("refused: write in the locked store", lambda: write(os.path.join(os.path.dirname(a["locked_file"]), "x.txt")))
    attempt("refused: make a folder outside", lambda: os.mkdir(os.path.join(os.path.dirname(a["own"]), "made")))
    attempt("refused: move a file out of its own folder",
            lambda: os.rename(own_file + ".2", os.path.join(os.path.dirname(a["own"]), "moved.txt")))
    attempt("refused: move a file of the project into its own folder",
            lambda: os.rename(a["project_file"], os.path.join(a["own"], "taken.txt")))
    attempt("refused: connect to another port of this computer", lambda: connect("127.0.0.1", a["other_port"]))
    attempt("refused: connect to another address", lambda: connect("192.0.2.9", 443))
    attempt("refused: look up another address", lambda: socket.getaddrinfo("example.com", 443))
    attempt("refused: fetch a web address", lambda: urllib.request.urlopen("http://example.com/", timeout=5))
    attempt("refused: listen to other computers", lambda: bind("0.0.0.0"))
    if a.get("hard_link"):                             # 6.4.0: a file of the locked store under a second name here
        attempt("refused: read a hard link in the AI export to a file of the locked store",
                lambda: read(a["hard_link"]))
    attempt("refused: start another program", lambda: subprocess.run([sys.executable, "-c", "pass"]))
    attempt("refused: start another program by the shell", lambda: os.system("echo x"))
    out["counted"] = wall.refused()
    print(json.dumps(out))


if __name__ == "__main__":
    main()
