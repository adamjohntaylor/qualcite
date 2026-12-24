#!/usr/bin/env python3
"""fake_provider.py - a stand-in for an outside AI's provider, for the checks of the prompt
gatehouse (gatehouse/; docs/DESIGN-history.md section 18). No check may make a paid call, so the
gatehouse is pointed at this, on 127.0.0.1, in place of the provider.

It answers GET /v1/models as Anthropic's API was documented on 2026-12-16 (a key as
"Authorization: Bearer", the header anthropic-version), and keeps every request it was
sent (method, path, headers, body) in `asked`, so that a test can see exactly what left
Gatehouse. Modes: "ok", "redirect" (answers 302 to another address), "down" (500).
Since step 2 (3.2.5) it also answers POST /v1/messages: a short invented answer, and usage
numbers worked out from the words it was sent, as if the provider kept what it was sent before
for the next turn (what was sent last time is "read back", the rest "written"). A body asking
for the prompt to be written ("Write the prompt now") gets an invented prompt. Modes for it:
"broke" (400, a spending limit), "billing" (402), "busy" (529), "empty" (no text).
"""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.dont_write_bytecode = True

MODELS = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-2")


class Provider:
    def __init__(self, mode="ok", key="sk-test-0000000000", port=0, models=MODELS):
        self.mode, self.key, self.models, self.asked = mode, key, tuple(models), []
        self.last = 0                      # words sent last time: what a real provider would read back
        me = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def answer(self, status, obj, headers=()):
                data = json.dumps(obj).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                for k, v in headers:
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)

            def handle_one(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n).decode("utf-8") if n else ""
                me.asked.append({"method": self.command, "path": self.path, "body": body,
                                 "headers": {k.lower(): v for k, v in self.headers.items()}})
                if me.mode == "redirect":
                    return self.answer(302, {}, [("Location", "http://192.0.2.9/v1/models")])
                if me.mode == "down":
                    return self.answer(500, {"type": "error", "error": {"type": "api_error", "message": "Internal"}})
                if self.headers.get("Authorization") != "Bearer " + me.key:
                    return self.answer(401, {"type": "error", "error": {"type": "authentication_error",
                                                                        "message": "invalid x-api-key"}})
                if self.command == "POST" and self.path == "/v1/messages":
                    return self.messages(body)
                if self.command == "GET" and self.path.split("?")[0] == "/v1/models":
                    return self.answer(200, {"data": [{"type": "model", "id": m, "display_name": m} for m in me.models],
                                             "has_more": False, "first_id": None, "last_id": None})
                return self.answer(404, {"type": "error", "error": {"type": "not_found_error", "message": "Not found"}})

            def messages(self, body):
                errors = {"broke": (400, "invalid_request_error", "You have reached your specified API usage limits."),
                          "billing": (402, "billing_error", "Your credit balance is too low."),
                          "busy": (529, "overloaded_error", "Overloaded")}
                if me.mode in errors:
                    st, kind, msg = errors[me.mode]
                    return self.answer(st, {"type": "error", "error": {"type": kind, "message": msg}})
                d = json.loads(body)
                sent = json.dumps(d.get("system")) + json.dumps(d.get("messages"))
                total = len(sent.split())
                read = min(me.last, total)
                me.last = total
                last = d["messages"][-1]["content"]
                if me.mode == "empty":
                    text = ""
                elif "Write the prompt now" in last:
                    text = "You are to develop themes from the anonymised interviews. (An invented prompt.)"
                else:
                    text = "An invented answer to turn %d. What is the research question?" % len(d["messages"])
                return self.answer(200, {"id": "msg_test", "type": "message", "role": "assistant", "model": d["model"],
                                         "content": [{"type": "text", "text": text}] if text else [],
                                         "stop_reason": "end_turn",
                                         "usage": {"input_tokens": 3, "cache_creation_input_tokens": total - read,
                                                   "cache_read_input_tokens": read, "output_tokens": len(text.split())}})

            do_GET = do_POST = handle_one

        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.url = "http://127.0.0.1:%d" % self.port
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
