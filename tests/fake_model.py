#!/usr/bin/env python3
"""fake_model.py - a scripted stand-in for a model server, for the tests. It listens on a
spare port of 127.0.0.1, speaks just enough of llama.cpp's server (GET /health, GET
/props, POST /v1/chat/completions) and answers by rule, not by thinking:

    good      tidy: Zoom's cues joined by speaker, fillers and doubled words removed, every
              code kept. find: every run of capitalised words, e-mail address and phone number.
    bad       tidy: drops the codes and adds a sentence with a new name. find: nothing. turn: the same faults, in plain wording.
    junk      answers that are not JSON.
    redirect  answers every call with a redirect to another address.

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


def turn(user, bad):
    user = re.sub(r"^Passage: ", "", user)
    text = re.sub(r"\b(\w+)(\s+\1\b)+", r"\1", FILLER_RX.sub("", user), flags=re.I)
    return re.sub(r"@@M\d+@@", "someone", text) + " Zebedee did not agree." if bad else text


def find(user, bad):
    if bad:
        return {"items": []}
    items, seen = [], set()
    for m in NAME_RX.finditer(re.sub(r"\[[^\]]*\]|@@M\d+@@", " ", user)):
        t = m.group(0).strip()
        words = [w for w in t.split() if w not in PLAIN]
        if not words or t in seen:
            continue
        t = " ".join(words)
        seen.add(t)
        items.append({"text": t, "kind": "person", "group": "g-" + words[0].lower(), "normal_form": t,
                      "public": False})
    return {"items": items}


class Fake:
    def __init__(self, mode="good"):
        fake = self
        self.mode, self.asked = mode, []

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

            def do_GET(self):
                if fake.mode == "redirect":
                    return self.send(302, {}, [("Location", "http://192.0.2.1/elsewhere")])
                if self.path == "/health":
                    return self.send(200, {"status": "ok"})
                if self.path == "/props":
                    return self.send(200, {"build_info": "fake", "model_path": "fake.gguf", "total_slots": 1,
                                           "default_generation_settings": {"n_ctx": 8192}})
                self.send(404, {"error": "no"})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                fake.asked.append(body)
                if fake.mode == "redirect":
                    return self.send(307, {}, [("Location", "http://192.0.2.1/elsewhere")])
                system, user = body["messages"][0]["content"], body["messages"][1]["content"]
                bad = fake.mode == "bad"
                if system.startswith("JOB: turn"):
                    text = turn(user, bad)
                else:
                    text = json.dumps(tidy(user, bad) if system.startswith("JOB: tidy") else find(user, bad))
                if fake.mode == "junk":
                    text = "I would rather chat."
                self.send(200, {"choices": [{"message": {"role": "assistant", "content": text},
                                             "finish_reason": "stop"}],
                                "timings": {"prompt_n": len(user.split()), "prompt_ms": 50.0,
                                            "predicted_n": len(text.split()), "predicted_ms": 100.0}})
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self.url = "http://127.0.0.1:%d" % self.port
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
