#!/usr/bin/env python3
"""outside.py - Gatehouse's one connection out (docs/DESIGN-history.md section 18).

This is the only file of Gatehouse that speaks to anything beyond this
computer, and it speaks to one place: the address in Gatehouse's settings.

THE RULE.
  - The address must begin https://. (The one exception is an address on this
    same computer, http://127.0.0.1, ::1 or localhost: that is what the checks'
    stand-in for a provider uses, since no check may make a paid call.)
  - It is a host and, if wanted, a port: no name and password, no path, no query.
  - The host is looked up by the wall (wall.lookup), and the connection is made
    to the place the wall found and to no other. Over https the provider's
    certificate must be good for that host, by the computer's own list.
  - No proxy is used, whatever the settings of the computer say.
  - A redirect is an error and is never followed.
  - Every call has a timeout.

THE KEY is sent in one header to that one address and appears nowhere else: not
in an error, not in what a call returns.

What Anthropic's own pages said on 2026-12-16 (platform.claude.com/docs/en/api/
models/list and .../api/messages/create): the key goes as "Authorization: Bearer",
with "anthropic-version: 2026-10-21"; GET /v1/models lists the models and sends
no text of the researcher's. Standard library only.
"""
import http.client
import json
import socket
import ssl
import sys
from urllib.parse import urlsplit

sys.dont_write_bytecode = True

import wall                                # noqa: E402

LOCAL_HOSTS = wall.LOCAL_HOSTS
PROVIDERS = {
    "anthropic": {"label": "Anthropic (Claude)", "address": "https://api.anthropic.com",
                  "version": "2026-10-21",
                  # the current models on 2026-12-16 (platform.claude.com/docs/en/about-claude/models/overview)
                  "models": ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-2"],
                  "model": "claude-opus-5-5",
                  # US dollars per million tokens, from platform.claude.com/docs/en/about-claude/pricing and
                  # .../build-with-claude/prompt-caching, read 2026-12-16: in, out, read back (a cache hit),
                  # and written to be kept 5 minutes. Used only to tell the researcher what a send cost.
                  "prices": {"claude-opus-5-5": {"in": 4.0, "out": 20.0, "read": 0.20, "write": 5.0},
                             "claude-sonnet-5-5": {"in": 2.0, "out": 10.0, "read": 0.10, "write": 2.50},
                             "claude-haiku-5-5": {"in": 0.10, "out": 0.50, "read": 0.01, "write": 0.125,
                                                  "over": {"above": 100000, "in": 0.50, "out": 2.50,
                                                           "read": 0.05, "write": 0.625}},
                             "claude-fable-5-2": {"in": 8.0, "out": 40.0, "read": 0.20, "write": 10.0}},
                  # what the card says beside a model
                  "notes": {"claude-fable-5-2": "Needs 30-day data retention (Standard data retention) turned on "
                                                "in your Console, or every call is refused. The others do not."}},
}
# What each answer the provider may give means, in plain words (platform.claude.com/docs/en/api/errors,
# read 2026-12-16). A 400 is also what a spending limit reached, no credit left, or a model that needs data
# retention (platform.claude.com/docs/en/manage-claude/api-and-data-retention) gives; the provider's own words
# follow, so the page says which.
SAID = {400: "did not accept the request. A spending limit you set in the Console may have been reached, the "
             "credit may have run out, or the model may need data retention turned on in the Console.",
        401: "did not accept the API key. Check the key on Qualcite's Settings page.",
        402: "refused for billing: the account has no credit left. Buy credits, or claim your plan's "
             "monthly credits, in the Console.",
        403: "said the key does not have permission for this. Check the key's workspace in the Console.",
        404: "does not know what was asked for. Check the model's name on Qualcite's Settings page.",
        409: "said the request conflicts with something else in progress. Try again.",
        413: "said the request was too large. Send less transcript text.",
        429: "is limiting how fast or how much can be sent (a rate limit, or the monthly spending cap of your "
             "account's tier). Wait a minute and try again.",
        500: "had a fault of its own. Try again in a minute.",
        504: "took too long to answer. Try again, perhaps with less text.",
        529: "is overloaded just now. Try again in a few minutes."}
DEFAULT_PROVIDER = "anthropic"
TIMEOUT = 60


class Refused(Exception):
    """The rule, or the provider, said no. Plain language; never the key."""


def one_address(url):
    """(scheme, host, port) for an address Gatehouse may be set to, or Refused."""
    text = str(url or "").strip()
    try:
        u = urlsplit(text)
        port = u.port
    except ValueError:
        raise Refused("The address is not one Qualcite can read. It should look like https://api.anthropic.com")
    host = (u.hostname or "").lower()
    if u.scheme not in ("https", "http") or not host:
        raise Refused("The address must begin https:// and name the provider, like https://api.anthropic.com")
    if u.username is not None or u.password is not None:
        raise Refused("The address must not hold a name or a password.")
    if u.path not in ("", "/") or u.query or u.fragment:
        raise Refused("The address is the provider's name only, with nothing after it: like https://api.anthropic.com")
    if u.scheme == "http" and host not in LOCAL_HOSTS:
        raise Refused("The address must begin https://, so that what is sent cannot be read on the way.")
    return u.scheme, host, port or (443 if u.scheme == "https" else 80)


def tidy_address(url):
    """The address as it is kept: scheme, host and, where it is not the usual one, port."""
    scheme, host, port = one_address(url)
    usual = 443 if scheme == "https" else 80
    name = "[%s]" % host if ":" in host else host
    return "%s://%s%s" % (scheme, name, "" if port == usual else ":%d" % port)


class _Https(http.client.HTTPSConnection):
    """An https connection made to the place the wall found, checked against the
    host's own name."""

    def __init__(self, host, port, ip, timeout, context):
        super().__init__(host, port, timeout=timeout, context=context)
        self._ip, self._context = ip, context

    def connect(self):
        sock = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class Outside:
    """The outside AI at the one address of the settings."""

    def __init__(self, provider, address, key, timeout=TIMEOUT):
        if provider not in PROVIDERS:
            raise Refused("Qualcite does not know that provider.")
        self.provider = PROVIDERS[provider]
        self.scheme, self.host, self.port = one_address(address)
        self.key = str(key or "")
        self.timeout = timeout

    def call(self, method, path, body=None):
        """One request to the one address. Returns the answer, read as JSON."""
        if not self.key:
            raise Refused("No API key is kept on this computer yet. Type it on Qualcite's Settings page (Gatehouse: the outside AI).")
        wall.set_address(self.host, self.port)
        try:
            ip, port = wall.lookup()
        except wall.Refused as err:
            raise Refused(str(err))
        if self.scheme == "https":
            conn = _Https(self.host, port, ip, self.timeout, ssl.create_default_context())
        else:
            conn = http.client.HTTPConnection(ip, port, timeout=self.timeout)
        name = "[%s]" % self.host if ":" in self.host else self.host
        usual = 443 if self.scheme == "https" else 80
        headers = {"Host": name if port == usual else "%s:%d" % (name, port),
                   "Authorization": "Bearer " + self.key,
                   "anthropic-version": self.provider["version"],
                   "User-Agent": "Qualcite-gatehouse", "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        try:
            conn.request(method, path, body=data, headers=headers)
            r = conn.getresponse()
            raw = r.read()
        except ssl.SSLError as err:
            raise Refused("The connection to %s could not be made safely (%s). Nothing was sent."
                          % (self.host, err.__class__.__name__))
        except (OSError, http.client.HTTPException, wall.Refused) as err:
            raise Refused("No answer from %s: %s" % (self.host, self._clean(str(err))))
        finally:
            conn.close()
        if 300 <= r.status < 400:
            raise Refused("Refused: %s answered with a redirect (%d). Gatehouse follows none." % (self.host, r.status))
        said = ""
        try:
            d = json.loads(raw.decode("utf-8"))
            if isinstance(d, dict) and isinstance(d.get("error"), dict):
                said = "%s: %s" % (d["error"].get("type") or "", str(d["error"].get("message") or "")[:300])
        except ValueError:
            d = None
        if r.status != 200:
            plain = SAID.get(r.status, "answered %d." % r.status)
            raise Refused("%s %s (It answered %d%s.)"
                          % (self.host, plain, r.status, (": " + self._clean(said)) if said else ""))
        if not isinstance(d, dict):
            raise Refused("%s answered with something Qualcite could not read." % self.host)
        return d

    def _clean(self, text):
        return text.replace(self.key, "(the key)") if self.key else text

    def models(self):
        """The provider's list of models. Sends the key and nothing else."""
        d = self.call("GET", "/v1/models?limit=1000")
        return [str(m.get("id")) for m in (d.get("data") or []) if isinstance(m, dict) and m.get("id")]
