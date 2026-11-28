#!/usr/bin/env python3
"""verify_site.py — check a deployed, password-gated site from the outside.

Usage:
    python3 verify_site.py https://host/projects/site/ [--site-dir DIR] [--login USER]

Without --login it makes no sign-in attempts, so it cannot trigger a lockout.
It checks: the gate answers with the sign-in page; security headers and
session-cookie flags; plain HTTP is redirected to HTTPS; credentials, state,
config, logs and any .qdpx found under --site-dir are refused (403).

--login USER prompts (hidden) for that user's password and signs in once,
re-checks the protected paths while signed in, opens the Settings page if the
site has one, and signs out. A wrong password counts towards that user's
lockout like any other failed sign-in.

Exit status is 0 when every check passes, 1 otherwise.
"""
import argparse
import getpass
import http.cookiejar
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

PROTECTED = [
    "auth/users.php", "auth/", "auth/.htaccess", "auth/ratelimit/",
    "auth/ratelimit/lockouts.log", "auth/ratelimit/passwords.json",
    "auth/ratelimit/password-changes.log", "users.php", "site.json", ".htaccess",
]
HEADERS = ["Strict-Transport-Security", "Content-Security-Policy",
           "X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy"]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar), _NoRedirect())

    def fetch(self, url, data=None):
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        req = urllib.request.Request(url, data=body, headers={"User-Agent": "verify_site.py"})
        try:
            with self.opener.open(req, timeout=20) as r:
                return r.status, r.headers, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read().decode("utf-8", "replace")


class Report:
    def __init__(self):
        self.failed = 0

    def check(self, ok, label, detail=""):
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" ({detail})" if detail else ""))
        if not ok:
            self.failed += 1


def csrf_of(html):
    m = re.search(r'name="_csrf" value="([0-9a-f]+)"', html)
    return m.group(1) if m else ""


def leaks(body):
    return "$2y$" in body or "$2b$" in body or '"replaces"' in body


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", help="public HTTPS address of the site (its rewrite base)")
    ap.add_argument("--site-dir", help="local site directory, to find .qdpx files to probe")
    ap.add_argument("--login", metavar="USER", help="sign in once as USER (password prompted)")
    args = ap.parse_args()
    base = args.url if args.url.endswith("/") else args.url + "/"
    if not base.startswith("https://"):
        sys.exit("Give the site's https:// address.")
    rep = Report()
    c = Client()

    print("Gate and headers")
    status, headers, body = c.fetch(base + "index.html")
    rep.check(status == 200 and "Sign in" in body, "unauthenticated request shows the sign-in page", f"HTTP {status}")
    for h in HEADERS:
        rep.check(bool(headers.get(h)), f"header {h}")
    cookie = headers.get("Set-Cookie", "")
    for flag in ("secure", "httponly", "samesite=strict"):
        rep.check(flag in cookie.lower(), f"session cookie flag {flag}")

    print("Transport")
    status, headers, _ = Client().fetch("http://" + base[len("https://"):] + "index.html")
    loc = headers.get("Location", "") if headers else ""
    rep.check(status in (301, 302, 307, 308) and loc.startswith("https://"),
              "plain HTTP redirects to HTTPS", f"HTTP {status} -> {loc or '-'}")

    probes = list(PROTECTED)
    if args.site_dir:
        for root, _dirs, files in os.walk(args.site_dir):
            probes += [os.path.relpath(os.path.join(root, f), args.site_dir).replace(os.sep, "/")
                       for f in files if f.lower().endswith(".qdpx")]

    def probe_all(client, label):
        print(f"Protected paths ({label})")
        for p in probes:
            status, _, body = client.fetch(base + p)
            rep.check(status in (403, 404) and not leaks(body), p, f"HTTP {status}")
        for p in ("auth/users.php", "site.json"):
            status, _, body = client.fetch(base + "gate.php?_file=" + urllib.parse.quote(p))
            rep.check(not leaks(body) and "canary" not in body, f"gate.php?_file={p} does not leak", f"HTTP {status}")

    probe_all(Client(), "signed out")

    if args.login:
        print(f"Sign-in as {args.login}")
        pw = getpass.getpass(f"Password for {args.login} (a wrong one counts towards lockout): ")
        _, _, form = c.fetch(base + "index.html")
        status, headers, _ = c.fetch(base + "index.html", {
            "_csrf": csrf_of(form), "_dest": "index.html", "username": args.login, "password": pw})
        rep.check(status == 302, "sign-in succeeds", f"HTTP {status}")
        if status == 302:
            status, _, body = c.fetch(base + "index.html")
            rep.check(status == 200 and "Sign in" not in body, "index.html served after sign-in", f"HTTP {status}")
            probe_all(c, "signed in")
            status, _, body = c.fetch(base + "settings.html")
            if status == 200 and "Change password" in body:
                rep.check("Signed in as" in body, "Settings page renders account details")
            _, _, card = c.fetch(base + "?logout")
            c.fetch(base, {"_action": "logout", "_csrf": csrf_of(card)})
            status, _, body = c.fetch(base + "index.html")
            rep.check("Sign in" in body, "sign-out (POST with CSRF token) ends the session")

    print("All checks passed." if not rep.failed else f"{rep.failed} check(s) FAILED.")
    return 0 if not rep.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
