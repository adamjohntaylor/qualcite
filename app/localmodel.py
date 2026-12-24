#!/usr/bin/env python3
"""localmodel.py - the language model on this computer (docs/DESIGN-history.md section 16).

Version 3 drafts the table and tidies the wording with a language model that runs
on the researcher's own computer. This module is the only part of Qualcite that
speaks to it, and the only module of app/ that makes an outgoing connection (Gatehouse, a
program of its own since 3.2.2, has one of its own: gatehouse/outside.py).

THE CONNECTION RULE. The only address this module will talk to is a model server
on this same computer:

  - the address must begin http:// and its host must be 127.0.0.1, ::1 or localhost;
  - every address that host resolves to must be a loopback address;
  - the socket's own peer is checked again once it is connected;
  - no proxy is used (http.client uses none, whatever the settings of the computer);
  - a redirect is an error and is never followed;
  - every call has a timeout.

THE KEY. A model server started without a key answers any program on the
computer, and any web page open in a browser on it. So Qualcite makes a key
(config/model.json, which is this computer's own and is never committed) and
sends it with every request; the server is started with the same key, read from
the file config/model-key.txt (--api-key-file), so the key is never typed, never
on a command line and never on screen.

Nothing here reads or prints a transcript. status() gives facts about the server
and nothing else. Standard library only.
"""
import hashlib
import http.client
import ipaddress
import json
import os
import secrets
import socket
import sys
import time
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
APP_DIR = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.path.dirname(APP_DIR)
CONFIG_FILE = os.path.join(PROGRAM, "config", "model.json")
KEY_FILE_NAME = "model-key.txt"          # beside model.json: the same key, for the server's --api-key-file

LOCAL_HOSTS = ("127.0.0.1", "::1", "localhost")
DEFAULT_URL = "http://127.0.0.1:9931"    # llama.cpp's server, at its own default port
SEED = 20261206
# The model chosen in Phase 0 (docs/PHASE-0.md sections 4 and 6). A different file is not refused
# here; status() says whether the file the server has loaded is this one, where it has been asked.
CHOSEN_FILE = "Qwen3.5-9B-Q4_K_M.gguf"
CHOSEN_SHA256 = "03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8"


class Refused(Exception):
    """The connection rule, or the server, said no. The message is plain language
    and holds nothing from a transcript."""


# --------------------------------------------------------------------------
# The connection: this computer only
# --------------------------------------------------------------------------
def loopback_address(url):
    """(ip, port, path prefix) for a model server on this computer, or Refused."""
    u = urlsplit(str(url or ""))
    if u.scheme != "http":
        raise Refused("The model server's address must begin http:// (it is on this computer; nothing is sent out).")
    host = (u.hostname or "").lower()
    if host not in LOCAL_HOSTS:
        raise Refused("Refused: %s is not this computer. The address must be 127.0.0.1, ::1 or localhost." % (host or url))
    try:
        port = u.port or 80
    except ValueError:
        raise Refused("The port in the model server's address is not a number.")
    try:
        found = {a[4][0] for a in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except OSError as err:
        raise Refused("The model server's address could not be looked up: %s" % err)
    for ip in found:
        if not ipaddress.ip_address(ip.split("%")[0]).is_loopback:
            raise Refused("Refused: %s leads to %s, which is not this computer." % (host, ip))
    if not found:
        raise Refused("The model server's address leads nowhere.")
    ip = "127.0.0.1" if "127.0.0.1" in found else sorted(found)[0]
    return ip, port, u.path.rstrip("/")


class Server:
    """A model server on this computer, spoken to over plain HTTP on the loopback."""

    def __init__(self, url, key="", timeout=1800):
        self.url = url
        self.ip, self.port, self.prefix = loopback_address(url)
        self.key = str(key or "")
        self.timeout = timeout

    def call(self, method, path, body=None, timeout=None, key=None):
        """One request. `key` overrides the server's key for this call ('' sends none)."""
        key = self.key if key is None else key
        conn = http.client.HTTPConnection(self.ip, self.port, timeout=timeout or self.timeout)
        try:
            conn.connect()
            peer = conn.sock.getpeername()[0]
            if not ipaddress.ip_address(peer.split("%")[0]).is_loopback:
                raise Refused("Refused: the connection reached %s, which is not this computer." % peer)
            data = json.dumps(body).encode("utf-8") if body is not None else None
            headers = {"Content-Type": "application/json", "Host": "%s:%d" % (self.ip, self.port)}
            if key:
                headers["Authorization"] = "Bearer " + key
            conn.request(method, self.prefix + path, body=data, headers=headers)
            r = conn.getresponse()
            raw = r.read()
            if 300 <= r.status < 400:
                raise Refused("Refused: the model server answered with a redirect (%d). Qualcite follows none." % r.status)
            if r.status in (401, 403):
                raise Refused("The model server did not accept Qualcite's key (it answered %d). Start the server "
                              "with the key file Qualcite wrote; the Settings page gives the words to add."
                              % r.status)
            if r.status != 200:
                raise Refused("The model server answered %d: %s" % (r.status, raw[:300].decode("utf-8", "replace")))
            return json.loads(raw.decode("utf-8"))
        except (OSError, ValueError, http.client.HTTPException) as err:
            # HTTPException: the server went away part-way through its answer (IncompleteRead).
            # Until 2.9.24 that was not caught, and a run ended in an error where it should
            # have started the server again.
            raise Refused("No answer from the model server at %s: %s" % (self.url, err))
        finally:
            conn.close()

    def ask(self, system, user, schema, name, reasoning="none", max_tokens=6000, cache=False, seed=SEED):
        """One question, at temperature 0 with a fixed seed. Returns (the answer, record):
        the answer is parsed JSON (None if it is not JSON) where a schema is given, else
        the plain wording. The record holds the answer as written, timings and counts."""
        body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "temperature": 0, "seed": seed, "top_k": 1, "cache_prompt": bool(cache), "stream": False,
                "max_tokens": max_tokens}
        if schema is not None:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": name, "strict": True,
                                                                              "schema": schema}}
        if reasoning != "default":
            body["reasoning_effort"] = reasoning
            body["chat_template_kwargs"] = {"enable_thinking": reasoning != "none"}
        t0 = time.time()
        d = self.call("POST", "/v1/chat/completions", body)
        wall = time.time() - t0
        msg = ((d.get("choices") or [{}])[0].get("message") or {})
        text = msg.get("content") or ""
        tm, usage = d.get("timings") or {}, d.get("usage") or {}
        rec = {"wall": round(wall, 2), "answer": text, "thinking_chars": len(msg.get("reasoning_content") or ""),
               "finish": (d.get("choices") or [{}])[0].get("finish_reason"),
               "prompt_n": tm.get("prompt_n") or usage.get("prompt_tokens") or 0, "prompt_ms": tm.get("prompt_ms") or 0,
               "out_n": tm.get("predicted_n") or usage.get("completion_tokens") or 0,
               "out_ms": tm.get("predicted_ms") or 0}
        if schema is None:
            return text.strip(), rec
        try:
            return json.loads(text), rec
        except ValueError:
            return None, rec


# --------------------------------------------------------------------------
# config/model.json: this computer's own
# --------------------------------------------------------------------------
def config_path(machine_file=None):
    """model.json sits beside the machine file (config/projects.json)."""
    return os.path.join(os.path.dirname(os.path.abspath(machine_file)), "model.json") if machine_file else CONFIG_FILE


class Config:
    """config/model.json: where the model server is on this computer, and the key
    Qualcite sends it. Machine-specific; never shared and never in version control."""

    def __init__(self, path=None):
        self.path = path or CONFIG_FILE
        self.d = {"format": 1, "url": DEFAULT_URL, "key": "", "server": "", "model": ""}
        self.exists = False
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                self.d.update({k: d[k] for k in ("url", "key", "server", "model") if isinstance(d.get(k), str)})
                self.exists = True
        except (OSError, ValueError):
            pass

    url = property(lambda self: self.d["url"])
    key = property(lambda self: self.d["key"])
    # Since step 6: where the server's program and the model file are, so that Qualcite can start
    # the server itself for an unattended run (app/modelserver.py). Empty until the researcher
    # says, on the Settings page. Neither may be in a OneDrive folder; modelserver checks that.
    server_program = property(lambda self: self.d["server"])
    model_file = property(lambda self: self.d["model"])

    def key_file(self):
        return os.path.join(os.path.dirname(self.path), KEY_FILE_NAME)

    def save(self):
        folder = os.path.dirname(self.path)
        os.makedirs(folder, exist_ok=True)
        about = ("This computer's own. Where the language model's server is, and the key Qualcite sends it. "
                 "Never share this file and never commit it.")
        for path, text in ((self.path, json.dumps(dict(self.d, _about=about), indent=1) + "\n"),
                           (self.key_file(), self.d["key"] + "\n")):      # the key and nothing else: one line
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            os.replace(tmp, path)
        self.exists = True

    def setup(self, url=None, new_key=False, server=None, model_file=None):
        """Make the settings file and the key file. An address is checked by the
        connection rule before it is kept. A key already made is kept unless a new one
        is asked for, since the server has to be started again with a new key. `server`
        and `model_file`, where given (an empty string clears one), are the paths of the
        server's program and the model file on this computer."""
        for k, v in (("server", server), ("model", model_file)):
            if v is not None:
                self.d[k] = str(v).strip().strip('"')
        if url:
            loopback_address(url)                      # Refused, in plain words, if it is not this computer
            self.d["url"] = url.strip().rstrip("/")
        loopback_address(self.d["url"])
        if new_key or not self.d["key"]:
            self.d["key"] = secrets.token_urlsafe(32)
        self.save()
        return self

    def server(self, timeout=1800):
        return Server(self.url, self.key, timeout)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def status(config=None, digest=False):
    """Facts about the model server on this computer, for the Settings page and the
    command line. Nothing from a transcript can be in it: it asks the server what it
    is, not what it has read.

      set_up        config/model.json exists and holds a key
      address       where Qualcite looks for the server
      key_file      the file to give the server (--api-key-file)
      answering     the server answered at that address
      key_accepted  it took Qualcite's key
      asks_for_key  it refused a request that carried no key (False is a fault to put right)
      model_file    the name of the model file it has loaded
      chosen        that name is the model chosen in Phase 0
      digest        with digest=True: 'matches', 'differs' or 'not found' for the file's SHA-256
    """
    config = config or Config()
    out = {"set_up": bool(config.exists and config.key), "address": config.url, "key_file": config.key_file(),
           "chosen_file": CHOSEN_FILE, "answering": False, "key_accepted": False, "asks_for_key": None,
           "model_file": "", "chosen": None, "context": None, "slots": None, "build": "", "digest": "", "why": "",
           "server_program": config.server_program, "model_path": config.model_file}
    try:
        server = config.server(timeout=30)
        server.call("GET", "/health", timeout=10, key="")           # public on llama.cpp's server: no key is asked
        out["answering"] = True
    except Refused as err:
        out["why"] = str(err)
        return out
    try:
        pr = server.call("GET", "/props", timeout=30)
        out["key_accepted"] = True
    except Refused as err:
        out["why"] = str(err)
        return out
    try:
        server.call("GET", "/props", timeout=30, key="")
        out["asks_for_key"] = False
        out["why"] = ("The model server is running without a key, so any program on this computer, and any web "
                      "page open in a browser on it, could ask it questions. Stop it and start it again with the "
                      "key file.")
    except Refused:
        out["asks_for_key"] = True
    path = str(pr.get("model_path") or "")
    out["model_file"] = os.path.basename(path.replace("\\", "/"))
    out["chosen"] = out["model_file"] == CHOSEN_FILE
    out["context"] = (pr.get("default_generation_settings") or {}).get("n_ctx")
    out["slots"] = pr.get("total_slots")
    out["build"] = str(pr.get("build_info") or "")
    if digest:
        out["digest"] = "not found"
        if os.path.isfile(path):
            out["digest"] = "matches" if sha256_of(path) == CHOSEN_SHA256 else "differs"
    return out


def ready(config=None):
    """A server that can be given real wording: set up, answering, key accepted, and
    refusing a request without the key. Raises Refused, in plain words, otherwise."""
    st = status(config)
    if not st["set_up"]:
        raise Refused("The language model is not set up on this computer yet (Settings).")
    if not (st["answering"] and st["key_accepted"]):
        raise Refused(st["why"] or "The model server is not answering.")
    if not st["asks_for_key"]:
        raise Refused(st["why"])
    return st
