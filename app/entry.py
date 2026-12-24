#!/usr/bin/env python3
"""entry.py - how a browser is let in to Qualcite and to a built site (6.4.0;
docs/DESIGN.md section 24).

Both programs answer on this computer only (127.0.0.1). That keeps other computers
out; it does not keep out another program on this computer, or a page of another
website open in a browser here, each of which can ask 127.0.0.1 for a page. Until
6.4.0 a built site gave its pages (real names) to anything that asked, and the
workflow's front page gave its key to anything that asked. Since 6.4.0:

    a TICKET    a long random word the program makes each time IT opens a browser or
                a window, or prints its address. It is in the address the browser is
                started with, so it is used once: the first request that carries it is
                given the pass and the ticket is thrown away. (Windows shows the address
                a browser was started with to other programs of the same account; a
                ticket read from there has already been used.)
    the PASS    a cookie, made afresh at every start, HttpOnly and SameSite=Strict:
                a script cannot read it and another website cannot send it.

Nothing is shown without the pass, and the pass is given for a ticket and for
nothing else. This module holds the tickets, the headers every answer carries, and
the plain page shown to a browser that has no pass.

WHAT THIS DOES NOT DO. A program running under the researcher's own Windows account
can read the researcher's files directly, the locked store included, whatever Qualcite
does. The pass stops reading by accident, by another website, and by a tool that
merely fetches an address. It does not stop malware.

It makes no connection of any kind. Standard library only.
"""
import base64
import hashlib
import html
import secrets
import sys
import threading
import time

sys.dont_write_bytecode = True

KEPT_FOR = 300             # seconds a ticket given to a browser stays good if it is never used
MOST = 40                  # tickets kept at once: the oldest go first


class Tickets:
    """The tickets of one run of a program. Each is good once."""

    def __init__(self):
        self.lock = threading.Lock()
        self.live = {}                               # ticket -> when it stops being good (None: until used)

    def mint(self, lasting=False):
        """A new ticket. `lasting`: for an address that is printed for the researcher to open
        when they choose, so it does not run out; it is still good only once."""
        ticket = secrets.token_urlsafe(24)
        with self.lock:
            self._tidy()
            while len(self.live) >= MOST:
                del self.live[next(iter(self.live))]
            self.live[ticket] = None if lasting else time.time() + KEPT_FOR
        return ticket

    def _tidy(self):
        now = time.time()
        for t in [t for t, until in self.live.items() if until is not None and until < now]:
            del self.live[t]

    def spend(self, given):
        """True, once, for a ticket this run made and has not seen used."""
        given = str(given or "").encode("utf-8", "replace")
        if not given:
            return False
        with self.lock:
            self._tidy()
            hit = None
            for t in self.live:                      # each compared in full, whatever was given
                if secrets.compare_digest(t.encode("ascii"), given):
                    hit = t
            if hit is None:
                return False
            del self.live[hit]
            return True


def new_pass():
    """The value of the cookie for one run. Never in a page and never in an address."""
    return secrets.token_urlsafe(24)


def cookie(name, value):
    """The Set-Cookie header that gives the pass: for this browser session, not readable by
    a script, and never sent with a request another website caused."""
    return ("Set-Cookie", "%s=%s; Path=/; HttpOnly; SameSite=Strict" % (name, value))


def has_pass(cookie_header, name, value):
    """True where the request's Cookie header carries the pass."""
    want = value.encode("ascii")
    for part in (cookie_header or "").split(";"):
        k, _eq, v = part.strip().partition("=")
        if k == name and secrets.compare_digest(v.encode("utf-8", "replace"), want):
            return True
    return False


def script_hash(body):
    """What a Content-Security-Policy calls one inline script by: 'sha256-...'."""
    return "'sha256-%s'" % base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode("ascii")


def policy(inline=()):
    """The Content-Security-Policy of a page: scripts from this program only (and the inline
    scripts named, each by its hash); nothing fetched from, sent to or framed by anywhere
    else. Styles written in the page are allowed: the pages use them and they run nothing."""
    scripts = " ".join(["'self'"] + [script_hash(b) for b in inline])
    return ("default-src 'self'; script-src %s; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "media-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'self'" % scripts)


def headers(inline=()):
    """The headers every answer carries (6.4.0)."""
    return [("Cross-Origin-Resource-Policy", "same-origin"),     # another website cannot load it, by any tag
            ("X-Content-Type-Options", "nosniff"),
            ("Referrer-Policy", "no-referrer"),
            ("Content-Security-Policy", policy(inline))]


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<style>
body { font: 16px/1.5 system-ui, "Segoe UI", sans-serif; color: #1f2933; background: #f3f4f6; margin: 0; }
main { max-width: 34em; margin: 12vh auto 0; background: #fff; border: 1px solid #d5d9df; border-radius: 8px;
       padding: 22px 28px 14px; }
h1 { font-size: 20px; margin: 0 0 10px; }
p { margin: 0 0 12px; }
</style>
</head>
<body>
<main>
<h1>%(heading)s</h1>
%(lines)s
</main>
</body>
</html>
"""


def not_let_in(title, heading, lines):
    """The plain page a browser without the pass is shown: what this is, and how it is opened.
    It carries its own style and asks for no other file."""
    return (PAGE % {"title": html.escape(title), "heading": html.escape(heading),
                    "lines": "\n".join("<p>%s</p>" % html.escape(x) for x in lines)}).encode("utf-8")
