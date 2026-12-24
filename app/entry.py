#!/usr/bin/env python3
"""entry.py - how a browser is let in to Qualcite and to a built site (6.4.0;
docs/DESIGN-history.md section 24).

Both programs answer on this computer only (127.0.0.1). That keeps other computers
out; it does not keep out another program on this computer, or a page of another
website open in a browser here, each of which can ask 127.0.0.1 for a page. Until
6.4.0 a built site gave its pages (real names) to anything that asked, and the
workflow's front page gave its key to anything that asked. Since 6.4.0:

    a TICKET    a long random word the program makes each time IT opens a browser or
                a window, or prints its address. It is in the address the browser is
                started with, and is good once. The first request that carries it is
                let in; the ticket is then spent.
    WHAT IT IS  Qualcite: the page with this run's key in it. The page keeps the key
    GIVEN       in the window's own session storage, which the browser keeps apart
                for each address AND PORT, and takes the ticket out of its address.
                (Since 6.4.1 the ticket's address sends the browser on to a landing,
                which gives that page for a few seconds: see Landings.)
                A site: its place, a long random word that is the first part of the
                path of every page (/<place>/index.html). Nothing is served outside
                it. The pages' links are relative, so they carry it.

NO COOKIE. A cookie for `localhost` is sent by the browser to every port of this
computer, so any other program listening here would be handed it as soon as the
browser was pointed at that program. (6.4.0 was first built with one; a review of
the same day found this, and it was replaced before any release.)

A TICKET USED TWICE. Windows shows the address a browser was started with to other
programs of the same account, so another program can read a ticket and use it
before the browser does. That cannot be prevented from here. It is noticed: when a
spent ticket is presented again, something else used it first. The program then
changes its key (a site: its place), which shuts out whoever holds the old one,
and says so plainly; the researcher starts it again.

SHOWING ITSELF AGAIN. A second start cannot let a browser in; it asks the program
already running to show itself. So that only Qualcite's own start can ask, the
running program keeps a random word in a file of this computer
(the folder Qualcite\\run under %LOCALAPPDATA%), and the request must carry it.

WHAT THIS DOES NOT DO. A program running under the researcher's own Windows account
that reads the researcher's files, or other programs' memory, can read the locked
store directly, whatever Qualcite does. This stops reading by accident, by another
website, and by a program that asks addresses and starts browsers. It does not stop
malware.

It makes no connection of any kind. Standard library only.
"""
import base64
import hashlib
import html
import os
import secrets
import sys
import threading
import time

sys.dont_write_bytecode = True

KEPT_FOR = 90              # seconds a ticket given to a browser stays good if it is never used
PRINTED_FOR = 600          # seconds for one printed for the researcher to open by hand
REMEMBERED = 900           # seconds a spent ticket is remembered, so that a second use is noticed
MOST = 40                  # tickets kept at once: the oldest go first
LANDS_FOR = 20             # seconds a landing gives the page with the key (6.4.1)


class Tickets:
    """The tickets of one run of a program. Each is good once."""

    def __init__(self):
        self.lock = threading.Lock()
        self.live = {}                               # ticket -> when it stops being good
        self.spent = {}                              # ticket -> when it was used

    def mint(self, lasting=False):
        """A new ticket. `lasting`: for an address that is printed for the researcher to open
        by hand, which is given ten minutes; it is still good only once."""
        ticket = secrets.token_urlsafe(24)
        with self.lock:
            self._tidy()
            while len(self.live) >= MOST:
                del self.live[next(iter(self.live))]
            self.live[ticket] = time.time() + (PRINTED_FOR if lasting else KEPT_FOR)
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
            self.spent[hit] = time.time()
            return True

    def used_before(self, given):
        """True where this is a ticket that has already let something in: whoever presents
        it now came second, and the first may not have been the researcher's browser."""
        given = str(given or "").encode("utf-8", "replace")
        with self.lock:
            now = time.time()
            for t in [t for t, when in self.spent.items() if now - when > REMEMBERED]:
                del self.spent[t]
            return any(secrets.compare_digest(t.encode("ascii"), given) for t in self.spent)

    def void(self):
        """Every ticket not yet used is thrown away."""
        with self.lock:
            self.live.clear()


class Landings:
    """Where a browser is sent when its ticket is taken (6.4.1): an address with a long random
    word in it, which gives the page with the key for a few seconds, any number of times.

    WHY. Microsoft Edge, started on an address, can load it a second time a tenth of a second
    later (seen on the laptop, Edge 159, 2026-12-24: every start of a window where Edge was not
    already running). Had the ticket's own address given the page, that second load would
    present the ticket again and be taken for another program. So the ticket's address answers
    with a redirect, once, and it is the landing that Edge loads again. The landing is told
    only to whoever presented the ticket, is on no command line, and stops giving the key
    after LANDS_FOR seconds: by then the page has the key in its session storage."""

    def __init__(self):
        self.lock = threading.Lock()
        self.open_until = {}                         # landing -> when it stops giving the key

    def open(self):
        word = secrets.token_urlsafe(24)
        with self.lock:
            self._tidy()
            self.open_until[word] = time.time() + LANDS_FOR
        return word

    def _tidy(self):
        now = time.time()
        for w in [w for w, until in self.open_until.items() if until < now]:
            del self.open_until[w]

    def good(self, given):
        given = str(given or "").encode("utf-8", "replace")
        with self.lock:
            self._tidy()
            return any([secrets.compare_digest(w.encode("ascii"), given) for w in self.open_until])

    def void(self):
        with self.lock:
            self.open_until.clear()


def secret():
    """A long random word: a run's key, or a site's place."""
    return secrets.token_urlsafe(24)


def same(given, want):
    """Compared in full, whatever was given."""
    return secrets.compare_digest(str(given or "").encode("utf-8", "replace"), str(want).encode("utf-8"))


# -- the word a second start must carry to have the running program show itself ----------
def run_folder():
    """Where each running Qualcite and each open site keeps its word, in a file named for
    its kind and port."""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Qualcite", "run")


def _word_file(kind, port):
    return os.path.join(run_folder(), "%s-%d.txt" % (kind, int(port)))


def keep_word(kind, port):
    """Make this run's word and keep it where only this computer's own account reads it.
    '' where it cannot be kept: then no second start can ask, and none is answered."""
    word = secrets.token_urlsafe(24)
    path = _word_file(kind, port)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.lexists(path):
            os.remove(path)
        with open(path, "w", encoding="ascii") as f:
            f.write(word)
        return word
    except OSError:
        return ""


def read_word(kind, port):
    try:
        with open(_word_file(kind, port), encoding="ascii") as f:
            return f.read(200).strip()
    except (OSError, ValueError):
        return ""


def drop_word(kind, port):
    try:
        os.remove(_word_file(kind, port))
    except OSError:
        pass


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


TAKEN = ("Something else on this computer used the way in before this window did",
         ("Each time it opens, this is let in once, by a ticket in its address. The ticket had already been used "
          "when this window presented it, so another program on this computer used it first.",
          "Whatever that was has been shut out: the key it was given no longer opens anything. This window "
          "was not let in either.",
          "Close this window and start again. If you see this more than once, something on this computer is "
          "reading what you open: stop, and have the computer looked at before you open a site again."))


def not_let_in(title, heading, lines):
    """The plain page a browser without the pass is shown: what this is, and how it is opened.
    It carries its own style and asks for no other file."""
    return (PAGE % {"title": html.escape(title), "heading": html.escape(heading),
                    "lines": "\n".join("<p>%s</p>" % html.escape(x) for x in lines)}).encode("utf-8")
