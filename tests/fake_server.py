#!/usr/bin/env python3
"""fake_server.py - a stand-in for llama.cpp's server PROGRAM, for the tests of build step 6
(app/modelserver.py starts a program; no real server is in a session's workspace).

It takes the command line Qualcite gives the real server, refuses to start unless the words
that keep the server shut in are all there, reads the key from --api-key-file, and then
answers as tests/fake_model.py's scripted model does until it is stopped.

What it was started with is written, as JSON, to the file named in the environment variable
QUALCITE_FAKE_SERVER_LOG (if set), one line for each start, so a test can read the command.
QUALCITE_FAKE_SERVER_DIE=N makes it fall over (exit 3) after N questions, once: the file
named in QUALCITE_FAKE_SERVER_DIED is made when it does, and a start that finds it there
does not fall over again.
"""
import argparse
import json
import os
import sys
import threading
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_model                        # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-m", "--model", required=True)
    ap.add_argument("--host", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--no-webui", "--no-ui", dest="no_ui", action="store_true")
    ap.add_argument("--no-slots", action="store_true")
    ap.add_argument("-c", "--ctx-size", type=int, default=0)
    ap.add_argument("-np", "--parallel", type=int, default=-1)
    ap.add_argument("--api-key-file", required=True)
    a, extra = ap.parse_known_args()
    log = os.environ.get("QUALCITE_FAKE_SERVER_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"argv": sys.argv[1:], "extra": extra}) + "\n")
    if extra or a.host != "127.0.0.1" or not (a.offline and a.no_ui and a.no_slots) or not os.path.isfile(a.model):
        return 2
    with open(a.api_key_file, encoding="utf-8") as f:
        key = f.read().strip()
    if not key:
        return 2
    mishearings = json.loads(os.environ.get("QUALCITE_FAKE_SERVER_MISHEARINGS") or "[]")
    time.sleep(float(os.environ.get("QUALCITE_FAKE_SERVER_SLOW") or 0))      # a model takes a while to load
    fake = fake_model.Fake(os.environ.get("QUALCITE_FAKE_SERVER_MODE") or "good", key=key,
                           mishearings=[tuple(x) for x in mishearings], port=a.port)
    fake.model_path = a.model
    die, died = int(os.environ.get("QUALCITE_FAKE_SERVER_DIE") or 0), os.environ.get("QUALCITE_FAKE_SERVER_DIED") or ""
    try:
        while True:
            # Looked at often: the stand-in answers in well under a millisecond, and at a look
            # every 0.05 s a whole part of a run (54 questions) could be over before the fall,
            # so that nothing was left to start it again for (one run in four, 2026-12-12).
            time.sleep(0.001)
            if die and len(fake.asked) >= die and died and not os.path.exists(died):
                open(died, "w").close()
                os._exit(3)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
