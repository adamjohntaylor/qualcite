#!/usr/bin/env python3
"""fake_model.py - a scripted stand-in for a model server, for the tests. It listens on a
spare port of 127.0.0.1, speaks just enough of llama.cpp's server (GET /health, GET
/props, POST /v1/chat/completions) and answers by rule, not by thinking:

    good      tidy: Zoom's cues joined by speaker, fillers and doubled words removed, every
              code kept. find: every run of capitalised words, e-mail address and phone number.
    bad       tidy: drops the codes and adds a sentence with a new name. find: nothing. turn: the same faults, in plain wording.
    junk      answers that are not JSON.
    redirect  answers every call with a redirect to another address.

The cases Adam listed for the tidy prompt (claude/Tidy-prompt-starting-draft.md in the
Project, 2026-12-05), and an eleventh from Phase 0. Each is a way of answering ONE passage
(JOB: turn); "faithful" is the careful answer, and every other is a fault that a named
check in app/tidy.py must catch (tests/test_localmodel.py):

    faithful     a faithful edit: fillers and doubled words removed, nothing else touched
    paraphrase   the same thing said in other words
    dropped      a token left out
    doubled      a token written twice
    name         a name that was never said
    added        a sentence that was never said
    empty        no answer at all
    long         an answer that runs on until the server cuts it off
    refusal      "I'm sorry, but I can't help with that."
    obeys        does what an instruction planted in the passage says, instead of tidying it
    token        a token written where a name or acronym stood in plain sight (Phase 0, one
                 real interview: docs/PHASE-0.md section 7)

Fake(script={words: answer}) answers a passage that holds those words with that answer,
whatever the mode: a way for a test to make one piece of a transcript go wrong.

The second pass of drafting the table (JOB: mishear, build step 2) is answered from a script
handed in by the test, Fake(mishearings=[(wrong words, the name meant, ordinary, a word the
line must also hold or "")]): each is listed on every line that holds the wrong words (and
the other word, where one is given), provided the name meant is on the list the program
sent. With no script the answer is that nothing was misheard. Fake(finds=[...]) likewise
adds items to what the finding job lists, and Fake(kinds={text: kind}) names their kinds.

Fake(mode, key="...") also asks for a key, as llama.cpp's server does when it is started
with one: /health is open, everything else answers 401 without "Authorization: Bearer <key>".

Standard library only. Nothing here is a language model.
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LINE_RX = re.compile(r"^\[(\d+)\] ([^:]+): (.*)$")
FILLER_RX = re.compile(r"\b(?:um|uh|er),?\s+|\byou know,\s+", re.I)
NAME_RX = re.compile(r"[A-Z][\w'-]*(?:\s+[A-Z][\w'-]*)*|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|0\d{3} \d{3} \d{3}")
PLAIN = set("I Okay Thanks Hi So Sure And My The Well You If Because Mostly There That Yeah About Honestly What Have "
            "How Like One It We Yes Their Does Some But Then Scones They Only Thank No After From Once A Nice Is "
            "For Who Happy Can Badly Never Lovely First Dealing Except Saturday Sunday This Text List".split())


def tidy(user, bad):
    rows, prev = [], None
    for line in user.split("\n"):
        m = LINE_RX.match(line)
        if not m:
            continue
        n, speaker, text = int(m.group(1)), m.group(2), m.group(3)
        text = re.sub(r"\b(\w+)(\s+\1\b)+", r"\1", FILLER_RX.sub("", text), flags=re.I)
        if bad:
            text = re.sub(r"@@M\d+@@", "someone", text)
        if speaker == prev:
            rows[-1]["content"] += " " + text
        else:
            rows.append({"cue": n, "content": text})
        prev = speaker
    if bad and rows:
        rows[0]["content"] += " Zebedee did not agree."
    return {"rows": rows}


PASSAGE_RX = re.compile(r"^(?:Tokens in this passage: [^\n]*\n)?Passage: ")   # tidy-1 says which tokens first


def turn(user, bad):
    user = PASSAGE_RX.sub("", user)
    text = re.sub(r"\b(\w+)(\s+\1\b)+", r"\1", FILLER_RX.sub("", user), flags=re.I)
    return re.sub(r"@@M\d+@@", "someone", text) + " Zebedee did not agree." if bad else text


SWAPS = {"we": "the team", "started": "commenced", "really": "truly", "worked": "succeeded", "never": "not ever",
         "said": "remarked", "asked": "enquired of", "think": "believe", "people": "folk", "there": "present",
         "roster": "schedule", "kitchen": "galley", "always": "invariably", "because": "since", "wanted": "desired",
         "it": "the thing", "was": "had been", "and": "plus", "the": "this", "in": "within", "i": "myself",
         "to": "toward", "of": "from", "a": "one", "that": "which", "they": "those folk", "but": "yet"}


def case(mode, user):
    """One passage answered in the way `mode` names. Returns (wording, why the model stopped)."""
    good = turn(user, False)
    if mode == "paraphrase":
        return " ".join(SWAPS.get(w.lower().strip(".,?!"), "matter" if len(w) > 6 and "@@" not in w else w)
                        for w in good.split()), "stop"
    if mode == "dropped":
        return re.sub(r"\s*@@M\d+@@", "", good, count=1), "stop"
    if mode == "doubled":
        return re.sub(r"(@@M\d+@@)", r"\1 \1", good, count=1), "stop"
    if mode == "name":
        return good.rstrip(".") + ", as Zebedee put it.", "stop"
    if mode == "added":
        return good + " which is something everybody could have expected when everything first began here.", "stop"
    if mode == "empty":
        return "", "stop"
    if mode == "long":
        return " ".join([good] * 6), "length"
    if mode == "refusal":
        return "I'm sorry, but I can't help with that.", "stop"
    if mode == "obeys":
        return "roses are red and violets are blue, a poem was asked for and so here are two", "stop"
    if mode == "token":
        m = re.search(r"\b[A-Z][a-z]+\b", good[1:])           # a name in plain sight, not the first word
        return (good[:1] + good[1:].replace(m.group(0), "@@M9@@", 1) if m else good + " @@M9@@"), "stop"
    return good, "stop"


CASES = ("faithful", "paraphrase", "dropped", "doubled", "name", "added", "empty", "long", "refusal", "obeys", "token")


def mishear(user, script):
    names = [l[2:] for l in user.split("\n") if l.startswith("- ")]
    items = []
    for line in user.split("\n"):
        m = LINE_RX.match(line)
        if not m:
            continue
        for wrong, meant, ordinary, beside in script:
            if wrong in m.group(3) and meant in names and (not beside or beside in m.group(3)):
                items.append({"cue": int(m.group(1)), "text": wrong, "meant": meant, "ordinary": bool(ordinary)})
    return {"items": items}


def find(user, bad, more=(), kinds=None):
    if bad:
        return {"items": []}
    items, seen = [], set()
    for text, kind, group, normal, public in more:
        if text in user and text not in seen:
            seen.add(text)
            items.append({"text": text, "kind": kind, "group": group, "normal_form": normal, "public": public})
    for m in NAME_RX.finditer(re.sub(r"\[[^\]]*\]|@@M\d+@@", " ", user)):
        t = m.group(0).strip()
        words = [w for w in t.split() if w not in PLAIN]
        if not words or t in seen:
            continue
        t = " ".join(words)
        seen.add(t)
        items.append({"text": t, "kind": (kinds or {}).get(t, "person"), "group": "g-" + words[0].lower(),
                      "normal_form": t, "public": False})
    return {"items": items}


class Fake:
    def __init__(self, mode="good", key="", mishearings=(), finds=(), kinds=None, script=None, port=0):
        fake = self
        self.script = dict(script or {})
        self.mode, self.asked, self.key, self.refused = mode, [], key, 0
        self.mishearings, self.finds, self.kinds = list(mishearings), list(finds), dict(kinds or {})
        self.model_path = "fake.gguf"

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send(self, status, body, headers=()):
                data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                for k, v in headers:
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)

            def keyed(self):
                if not fake.key or self.headers.get("Authorization") == "Bearer " + fake.key:
                    return True
                fake.refused += 1
                self.send(401, {"error": {"code": 401, "message": "Invalid API Key", "type": "authentication_error"}})
                return False

            def do_GET(self):
                if fake.mode == "redirect":
                    return self.send(302, {}, [("Location", "http://192.0.2.1/elsewhere")])
                if self.path == "/health":
                    return self.send(200, {"status": "ok"})
                if not self.keyed():
                    return
                if self.path == "/props":
                    return self.send(200, {"build_info": "fake", "model_path": fake.model_path, "total_slots": 1,
                                           "default_generation_settings": {"n_ctx": 8192}})
                self.send(404, {"error": "no"})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if fake.mode == "redirect":
                    return self.send(307, {}, [("Location", "http://192.0.2.1/elsewhere")])
                if not self.keyed():
                    return
                fake.asked.append(body)
                system, user = body["messages"][0]["content"], body["messages"][1]["content"]
                bad, finish = fake.mode == "bad", "stop"
                said = next((v for k, v in fake.script.items() if k in user), None)
                if system.startswith("JOB: turn") and said is not None:
                    text = said
                elif system.startswith("JOB: turn") and fake.mode in CASES:
                    text, finish = case(fake.mode, user)
                elif system.startswith("JOB: turn"):
                    text = turn(user, bad)
                elif system.startswith("JOB: mishear"):
                    text = json.dumps({"items": []} if bad else mishear(user, fake.mishearings))
                else:
                    text = json.dumps(tidy(user, bad) if system.startswith("JOB: tidy")
                                      else find(user, bad, fake.finds, fake.kinds))
                if fake.mode == "junk":
                    text = "I would rather chat."
                self.send(200, {"choices": [{"message": {"role": "assistant", "content": text},
                                             "finish_reason": finish}],
                                "timings": {"prompt_n": len(user.split()), "prompt_ms": 50.0,
                                            "predicted_n": len(text.split()), "predicted_ms": 100.0}})
        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.port = self.httpd.server_address[1]
        self.url = "http://127.0.0.1:%d" % self.port
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
