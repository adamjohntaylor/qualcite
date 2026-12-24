#!/usr/bin/env python3
"""updater.py - Qualcite's updater: a program of its own (6.5.0; Adam, 2026-12-24).

The main program (the folder `app`) connects to nothing but the language model on this
computer. Looking for a newer version means asking GitHub, so that is done here, by a
program apart, started by the main program only when the researcher presses the link
*Check latest version* on the Settings page. It imports nothing of `app`, and `app`
imports nothing of it (app/updatedoor.py starts it and reads what it prints).

WHERE IT CONNECTS, and nowhere else (tests/test_updater.py holds this):
  - https://api.github.com, for the latest published release of adamjohntaylor/qualcite
    and for that release's zip;
  - https://release-assets.githubusercontent.com, where GitHub sends the download of the
    zip on (found 2026-12-24). One redirect, to that host only; any other is refused.
  - In a copy that is a git clone, git itself fetches from https://github.com (only if
    the clone's origin is that repository; with no credential helper, so nothing is sent
    but the request).
It sends no key, no identifier and nothing of any project: a request is the address, the
words "Qualcite-updater", and what kind of answer is wanted. GitHub sees this computer's
internet address, as any website does. The computer's own proxy settings are honoured
(the environment's, or the one set in Windows; not an automatic configuration script).
It is never given the path of a project, a locked store or a settings file, and opens
nothing in `config`.

WHAT IT DOES, each printed as lines of JSON:

    updater.py check     which version this copy is, and which is the latest published
    updater.py fetch     make everything ready for an update, changing nothing of the
                         program: download the zip, check its SHA-256 against the digest
                         GitHub gives, unzip it into a dated folder in `updates`, check
                         the version inside. (A clone: fetch the release's tag with git.)
    updater.py swap PID MODE   run from the COPY of this file in that dated folder, so
                         that it is not running from a file it replaces: wait until
                         Qualcite (PID) has ended, keep the old program files in the
                         dated folder, put the new ones in place, start Qualcite, and
                         put the old ones back if anything fails. (A clone: git merge,
                         fast-forward only.)
    updater.py recover   run from that copy by Qualcite.cmd after a power cut in the
                         middle: put the old files back.

NO HALF-UPDATED COPY. Every old file is first COPIED into the dated folder. Only then is
each new file put in place, by one rename over the old one, so that at every moment each
file of the program is whole: the old one or the new one. The journal in the dated folder
says how far it got, and `updates\\unfinished.txt`, which Qualcite.cmd looks for before it
starts Qualcite, is there for exactly as long as the program folder may hold a mixture.

NOTHING OF THE RESEARCHER'S. Only files that a release supplies are replaced; a file the
new release no longer has is moved into the dated folder; anything else in the program
folder is left alone. `config`, `updates`, `.git`, `scratch`, `dist` and `media` are
never touched, and a zip that names any of them is refused whole.

Standard library only. Pure ASCII.
"""
import datetime
import hashlib
import http.client
import importlib.util
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from urllib.parse import urlsplit

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "adamjohntaylor/qualcite"
API_HOST = "api.github.com"                          # asked for the latest release and for its zip
DOWNLOAD_HOST = "release-assets.githubusercontent.com"   # where GitHub sends the zip's download on
ORIGINS = ("https://github.com/%s" % REPO, "https://github.com/%s.git" % REPO)
LATEST = "/repos/%s/releases/latest" % REPO
ASSET = "/repos/%s/releases/assets/%%d" % REPO
NOTES = "https://github.com/%s/releases/tag/v%%s" % REPO     # what has changed: opened in the browser, by the researcher
AGENT = "Qualcite-updater"
ASK_WAIT = 6                                         # seconds for GitHub to answer a question
GET_WAIT = 30                                        # seconds of silence allowed during the download
MOST_ANSWER = 2 * 1024 * 1024                        # bytes of an answer read
MOST_ZIP = 200 * 1024 * 1024
MOST_UNZIPPED = 600 * 1024 * 1024
MOST_FILES = 5000
UPDATES = "updates"                                  # in the program folder: the dated folders, and last.json
MANIFEST = "release.json"                            # in a release: its files with their SHA-256, and what it needs
JOURNAL = "journal.json"
UNFINISHED = "unfinished.txt"
LAST = "last.json"
NEVER_TOUCHED = ("config", UPDATES, ".git", "scratch", "dist", "media")
NEVER_NAMES = ("projects.json", "model.json", "model-key.txt", "model-last.json", "key.txt", "settings.json")
WORDS_FILES = ("app/ui/wording.txt", "app/ui/help.txt")
STANDIN_ENV = "QUALCITE_UPDATE_STANDIN"              # for the checks only: see stand_in()
QUIET_ENV = "QUALCITE_UPDATE_QUIET"                  # for the checks only: no message box
CLOSE_WAIT = 120                                     # seconds for Qualcite to end
START_WAIT = 90                                      # seconds for the new version to be running


class Refused(Exception):
    """Plain words for the researcher. `why` is one word the page chooses its own words by."""

    def __init__(self, said, why="refused"):
        Exception.__init__(self, said)
        self.why = why


# ==========================================================================
# Which copy this is
# ==========================================================================
def program_folder():
    """Qualcite's folder: the one this file's folder is in."""
    return os.path.dirname(HERE)


def parse_version(text):
    """(6, 10, 0) for '6.10.0' or 'v6.10.0'; None for anything else. Compared as numbers."""
    m = re.fullmatch(r"v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})", str(text or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def version_in(folder):
    """The version of the Qualcite in this folder, read from app/model.py; '' if none."""
    try:
        with open(os.path.join(folder, "app", "model.py"), encoding="utf-8") as f:
            m = re.search(r'^VERSION = "([^"]+)"', f.read(), re.M)
        return m.group(1) if m and parse_version(m.group(1)) else ""
    except OSError:
        return ""


def kind_of(folder):
    """'clone' where git keeps this copy (a .git is there), else 'release'."""
    return "clone" if os.path.lexists(os.path.join(folder, ".git")) else "release"


def stand_in(program=None):
    """For the checks only: (host, port) of a stand-in for GitHub on this computer, or None.

    The checks may not ask the real GitHub, so they point this program at
    tests/fake_github.py. That is possible only where BOTH hold: the environment names an
    address on this computer (http://127.0.0.1:<port> and nothing else), and the stand-in's
    own file is in the program folder (tests/fake_github.py). A release has no `tests`
    folder, so in a release this is always None; and the page cannot set the environment."""
    given = os.environ.get(STANDIN_ENV) or ""
    m = re.fullmatch(r"http://127\.0\.0\.1:(\d{2,5})", given)
    if not m or not os.path.isfile(os.path.join(program or program_folder(), "tests", "fake_github.py")):
        return None
    return "127.0.0.1", int(m.group(1))


# ==========================================================================
# The one connection out
# ==========================================================================
def permitted(url, download=False, standin=None):
    """(scheme, host, port, path) if this address is one the updater may ask, else Refused.
    https to GitHub's API; for a download sent on, https to GitHub's download host."""
    try:
        u = urlsplit(str(url or ""))
        port = u.port
    except ValueError:
        raise Refused("The address is not one Qualcite can read.")
    host = (u.hostname or "").lower()
    if u.username is not None or u.password is not None or u.fragment:
        raise Refused("Refused: an address with a name or a password in it.")
    path = (u.path or "/") + ("?" + u.query if u.query else "")
    if standin:
        if u.scheme == "http" and (host, port) == standin:
            return "http", host, port, path
        raise Refused("Refused: %s is not the stand-in the checks named." % (host or "that address"))
    want = DOWNLOAD_HOST if download else API_HOST
    if u.scheme != "https" or host != want or port not in (None, 443):
        raise Refused("Refused: Qualcite's updater asks only GitHub (%s), over https. It was sent to %s."
                      % (want, host or "nowhere"))
    return "https", host, 443, path


def proxy_for(host):
    """(host, port, authorization) of the proxy this computer is set to use for https, or
    None. The environment's, or the one set in Windows."""
    try:
        if urllib.request.proxy_bypass(host):
            return None
        given = urllib.request.getproxies().get("https") or ""
    except Exception:
        return None
    if not given:
        return None
    u = urlsplit(given if "://" in given else "http://" + given)
    if not u.hostname:
        return None
    auth = None
    if u.username:
        import base64
        auth = "Basic " + base64.b64encode(("%s:%s" % (u.username, u.password or "")).encode("utf-8")).decode("ascii")
    return u.hostname, u.port or 8080, auth


def _connect(scheme, host, port, wait):
    if scheme == "http":                             # the checks' stand-in, on this computer: never by a proxy
        return http.client.HTTPConnection(host, port, timeout=wait)
    context = ssl.create_default_context()           # GitHub's certificate must be good, by the computer's own list
    proxy = proxy_for(host)
    if proxy:
        conn = http.client.HTTPSConnection(proxy[0], proxy[1], timeout=wait, context=context)
        conn.set_tunnel(host, port, headers={"Proxy-Authorization": proxy[2]} if proxy[2] else {})
        return conn
    return http.client.HTTPSConnection(host, port, timeout=wait, context=context)


def ask(url, accept, wait=None, sink=None, each=None, standin=None):
    """One GET of one permitted address. Returns (status, headers, body); with `sink` (a
    file) the body is written there a block at a time and its SHA-256 and length returned
    in place of it. A download may be sent on once, to GitHub's download host and to no
    other; any other redirect is refused and not followed."""
    download = sink is not None
    wait = wait or ASK_WAIT
    scheme, host, port, path = permitted(url, False, standin)
    hops = 0
    while True:
        conn = _connect(scheme, host, port, wait)
        try:
            conn.request("GET", path, headers={"User-Agent": AGENT, "Accept": accept, "Accept-Encoding": "identity",
                                                "X-GitHub-Api-Version": "2022-11-28"})
            r = conn.getresponse()
            head = {k.lower(): v for k, v in r.getheaders()}
            if r.status in (301, 302, 303, 307, 308):
                r.read(MOST_ANSWER)
                if not download or hops:
                    raise Refused("Refused: GitHub answered by sending Qualcite on to another address, "
                                  "which it does not follow here.", "redirect")
                scheme, host, port, path = permitted(head.get("location"), True, standin)
                hops += 1
                continue
            if not download or r.status != 200:
                return r.status, head, r.read(MOST_ANSWER)
            digest, got = hashlib.sha256(), 0
            while True:
                try:
                    block = r.read(262144)
                except (http.client.IncompleteRead, ConnectionError):
                    raise Refused("The download was cut short. Nothing has been changed.", "download")
                if not block:
                    break
                got += len(block)
                if got > MOST_ZIP:
                    raise Refused("The download is larger than a release of Qualcite can be. Stopped.", "download")
                digest.update(block)
                sink.write(block)
                if each:
                    each(got)
            return r.status, head, (digest.hexdigest(), got)
        finally:
            conn.close()


def _github(url, accept, standin, **kw):
    """ask(), with what can go wrong on the way said in plain words."""
    try:
        return ask(url, accept, standin=standin, **kw)
    except Refused:
        raise
    except ssl.SSLError:
        raise Refused("The connection to GitHub could not be made safely.", "unreachable")
    except (OSError, http.client.HTTPException):
        raise Refused("GitHub could not be reached. This computer may not be on the internet.", "unreachable")


def latest_release(standin=None):
    """The latest published release, as {version, asset, size, digest, notes}. Drafts and
    pre-releases do not count (GitHub's 'latest' leaves them out; checked again here)."""
    base = "http://%s:%d" % standin if standin else "https://" + API_HOST
    status, head, raw = _github(base + LATEST, "application/vnd.github+json", standin)
    if status in (403, 429) and (head.get("x-ratelimit-remaining") == "0" or status == 429 or "retry-after" in head):
        raise Refused("GitHub is limiting how often this computer's internet address may ask. Try again in an hour.",
                      "limited")
    if status == 404:
        raise Refused("GitHub has no published version of Qualcite to offer.", "unreadable")
    if status != 200:
        raise Refused("GitHub did not give an answer Qualcite could use (it answered %d)." % status, "unreadable")
    try:
        d = json.loads(raw.decode("utf-8"))
    except ValueError:
        d = None
    v = parse_version(d.get("tag_name")) if isinstance(d, dict) else None
    if not v or d.get("draft") is not False or d.get("prerelease") is not False:
        raise Refused("GitHub answered, but not in a way Qualcite could read.", "unreadable")
    version = "%d.%d.%d" % v
    out = {"version": version, "notes": NOTES % version, "asset": 0, "size": 0, "digest": ""}
    for a in d.get("assets") if isinstance(d.get("assets"), list) else []:
        if isinstance(a, dict) and a.get("name") == "Qualcite-%s.zip" % version and a.get("state") == "uploaded" \
                and isinstance(a.get("id"), int) and isinstance(a.get("size"), int):
            m = re.fullmatch(r"sha256:([0-9a-f]{64})", str(a.get("digest") or ""))
            out.update(asset=a["id"], size=a["size"], digest=m.group(1) if m else "")
    return out


def check(program=None):
    """What the first press of the link asks. This copy's version against the latest
    published one, as numbers; a copy that is newer than the latest release has the latest."""
    program = program or program_folder()
    have = version_in(program)
    if not have:
        raise Refused("Qualcite could not read its own version number.", "broken")
    rel = latest_release(stand_in(program))
    return {"ok": True, "have": have, "latest": rel["version"], "kind": kind_of(program),
            "newer": parse_version(rel["version"]) > parse_version(have), "notes": rel["notes"]}


# ==========================================================================
# A release copy: the zip made ready in a dated folder
# ==========================================================================
def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(262144), b""):
            h.update(block)
    return h.hexdigest()


def good_rel(rel):
    """True for a path a release may hold: inside the program folder, and none of the
    places and names that are the researcher's or this computer's."""
    parts = rel.split("/")
    if not rel or "\\" in rel or ":" in rel or rel.startswith("/") or any(p in ("", ".", "..") for p in parts):
        return False
    if any(p != p.strip() or p.endswith(".") for p in parts):
        return False
    return parts[0].lower() not in NEVER_TOUCHED and parts[-1].lower() not in NEVER_NAMES


def unzip(zpath, version, into):
    """Unzip a release into `into` (new, empty), refusing the whole zip if any entry would
    land outside it or names something no release holds. Returns the files, as paths
    relative to the program folder."""
    top, rels, seen, total = "Qualcite-%s" % version, [], set(), 0
    try:
        z = zipfile.ZipFile(zpath)
    except (zipfile.BadZipFile, OSError):
        raise Refused("The download is not a zip Qualcite can open. Nothing has been changed.", "download")
    with z:
        infos = z.infolist()
        if len(infos) > MOST_FILES:
            raise Refused("The download holds more files than a release of Qualcite can. Nothing has been changed.", "download")
        for info in infos:
            name = info.filename
            if name.endswith("/") and "\\" not in name:
                continue                             # a folder's own entry: made when a file needs it
            parts = name.split("/")
            rel = "/".join(parts[1:])
            if parts[0] != top or not good_rel(rel) or (info.external_attr >> 16) & 0o170000 == 0o120000 \
                    or rel.lower() in seen:
                raise Refused("The download holds a file that does not belong in a release of Qualcite. "
                              "Nothing has been changed.", "download")
            total += info.file_size
            if total > MOST_UNZIPPED:
                raise Refused("The download is larger than a release of Qualcite can be. Nothing has been changed.", "download")
            seen.add(rel.lower())
            rels.append((info, rel))
        root = os.path.realpath(into)
        for info, rel in rels:
            dest = os.path.realpath(os.path.join(into, *rel.split("/")))
            if os.path.commonpath([root, dest]) != root or dest == root:
                raise Refused("The download holds a file that would land outside its folder. Nothing has been changed.",
                              "download")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            try:
                with z.open(info) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out, 262144)
            except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, EOFError, ValueError):
                raise Refused("The download could not be unzipped. Nothing has been changed.", "download")
    return sorted(rel for _i, rel in rels)


def read_manifest(folder):
    """A release's own list (release.json): {version, files: {path: sha256}, needs}; None if
    it is not there or cannot be read."""
    try:
        with open(os.path.join(folder, MANIFEST), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    files = d.get("files") if isinstance(d, dict) else None
    if not isinstance(files, dict) or not parse_version(d.get("version")):
        return None
    if not all(isinstance(k, str) and isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for k, v in files.items()):
        return None
    return {"version": d["version"], "files": files, "needs": d.get("needs") if isinstance(d.get("needs"), dict) else {}}


def lacking(needs):
    """What a release says it needs that this computer lacks: (python too old, [things to
    say after the update]). Nothing is installed here: the researcher runs Setup.cmd."""
    py = needs.get("python")
    too_old = isinstance(py, list) and len(py) == 2 and all(isinstance(x, int) for x in py) \
        and tuple(sys.version_info[:2]) < tuple(py)
    out = []
    for name in needs.get("packages") if isinstance(needs.get("packages"), list) else []:
        if isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_]{1,40}", name):
            try:
                found = importlib.util.find_spec(name) is not None
            except (ImportError, ValueError):
                found = False
            if not found:
                out.append("the Python package %s" % name)
    return too_old, out


def setup_level(manifest):
    level = (manifest or {}).get("needs", {}).get("setup")
    return level if isinstance(level, int) else 1


def work_name(have, to, now=None):
    now = now or datetime.datetime.now()
    return "%s_%s-to-%s" % (now.strftime("%Y-%m-%d_%H%M%S"), have, to)


def write_json(path, obj):
    """Written whole or not at all: beside the file, made sure of, then renamed over it."""
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def tidy_updates(program):
    """Dated folders of updates that were made ready and never begun are taken away: they
    hold a copy of a download and nothing of the old program. One that was begun is kept."""
    base = os.path.join(program, UPDATES)
    for name in os.listdir(base) if os.path.isdir(base) else []:
        folder = os.path.join(base, name)
        j = read_json(os.path.join(folder, JOURNAL)) if os.path.isdir(folder) else None
        if os.path.isdir(folder) and (j is None or j.get("state") in ("ready", "abandoned")) \
                and not os.path.exists(os.path.join(folder, "old")):
            shutil.rmtree(folder, ignore_errors=True)


def fetch_release(program, rel, say):
    have = version_in(program)
    if not rel["asset"]:
        raise Refused("GitHub's release of version %s has no zip of Qualcite in it. Nothing has been changed."
                      % rel["version"], "download")
    if not rel["digest"]:
        raise Refused("GitHub gave no SHA-256 for the download, so it could not be checked. Nothing has been changed.",
                      "download")
    standin = stand_in(program)
    base = "http://%s:%d" % standin if standin else "https://" + API_HOST
    tmp = tempfile.mkdtemp(prefix="qualcite-update-")
    work = ""
    try:
        zpath = os.path.join(tmp, "Qualcite-%s.zip" % rel["version"])
        say({"step": "download", "done": 0, "of": rel["size"]})
        with open(zpath, "wb") as f:
            status, _head, got = _github(base + ASSET % rel["asset"], "application/octet-stream", standin, wait=GET_WAIT,
                                         sink=f, each=lambda n: say({"step": "download", "done": n, "of": rel["size"]}))
        if status != 200:
            raise Refused("GitHub did not give the download (it answered %d). Nothing has been changed." % status, "download")
        say({"step": "verify"})
        if got[1] != rel["size"]:
            raise Refused("The download was cut short. Nothing has been changed.", "download")
        if got[0] != rel["digest"] or sha256_of(zpath) != rel["digest"]:
            raise Refused("The download is not the file GitHub published: its SHA-256 does not match. "
                          "Nothing has been changed.", "download")
        say({"step": "unpack"})
        tidy_updates(program)
        work = os.path.join(program, UPDATES, work_name(have, rel["version"]))
        new = os.path.join(work, "new")
        os.makedirs(new)
        put = unzip(zpath, rel["version"], new)
        manifest = read_manifest(new)
        if version_in(new) != rel["version"] or not manifest or manifest["version"] != rel["version"]:
            raise Refused("The download is not version %s of Qualcite. Nothing has been changed." % rel["version"], "download")
        listed = dict(manifest["files"])
        if sorted(listed) != [p for p in put if p != MANIFEST] or \
                any(sha256_of(os.path.join(new, *p.split("/"))) != h for p, h in listed.items()):
            raise Refused("The download does not hold the files its own list names. Nothing has been changed.", "download")
        too_old, lacks = lacking(manifest["needs"])
        if too_old:
            raise Refused("Version %s needs a newer Python than this computer has. Nothing has been changed. Download "
                          "the release from GitHub and run its Setup.cmd." % rel["version"], "needs")
        old = read_manifest(program)
        if setup_level(manifest) > setup_level(old):
            lacks.append("what Setup.cmd installs has changed since version %s" % have)
        gone = sorted(p for p in (old["files"] if old else {}) if p not in put and good_rel(p))
        shutil.copy2(os.path.abspath(__file__), os.path.join(work, "updater.py"))
        write_json(os.path.join(work, JOURNAL), {
            "format": 1, "kind": "release", "from": have, "to": rel["version"], "state": "ready",
            "program": os.path.realpath(program), "put": put, "gone": gone, "was": {}, "edited": [],
            "listed": old["files"] if old else {}, "needs": lacks})
        return {"ok": True, "kind": "release", "to": rel["version"], "work": os.path.basename(work)}
    except Refused:
        if work:
            shutil.rmtree(work, ignore_errors=True)
        raise
    except OSError as err:
        if work:
            shutil.rmtree(work, ignore_errors=True)
        raise Refused("The new version could not be made ready on this computer (%s). Nothing has been changed."
                      % err.__class__.__name__, "disk")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ==========================================================================
# A git clone: by git, fast-forward only
# ==========================================================================
def git(program, *args, wait=120):
    """Run git in the program folder. Returns (exit code, what it printed). It is given no
    credential helper and may not ask anything: the repository is public."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    try:
        r = subprocess.run(["git", "-c", "credential.helper=", "-c", "core.askPass=", "-c", "advice.detachedHead=false"]
                           + list(args), cwd=program, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=wait, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        raise Refused("This copy of Qualcite is kept by git, and git was not found on this computer. "
                      "Nothing has been changed.", "git")
    except (subprocess.TimeoutExpired, OSError):
        raise Refused("git did not answer. Nothing has been changed.", "git")
    return r.returncode, r.stdout.decode("utf-8", "replace").strip()


def clone_ready(program, standin=None):
    """What must hold before a clone is touched. Refused, naming Qualcite-PUSH.cmd, where
    there are changes not committed; and where its origin is not Qualcite's repository."""
    code, branch = git(program, "rev-parse", "--abbrev-ref", "HEAD")
    if code or branch != "main":
        raise Refused("This copy of Qualcite is a git clone that is not on its main branch. Nothing has been changed.", "git")
    code, origin = git(program, "remote", "get-url", "origin")
    # With the checks' stand-in for GitHub, the origin must be a folder on this computer: a check can never
    # move a clone of the real repository. Without it, the origin must be Qualcite's repository on GitHub.
    if code or not (os.path.isdir(origin) if standin else origin in ORIGINS):
        raise Refused("This copy of Qualcite is a git clone whose origin is not Qualcite's repository on GitHub. "
                      "Nothing has been changed.", "git")
    code, changes = git(program, "status", "--porcelain", "--untracked-files=no")
    if code or changes:
        raise Refused("This copy of Qualcite has changes that are not committed. Nothing has been changed. "
                      "Commit and push them first (Qualcite-PUSH.cmd), then check again.", "uncommitted")


def fetch_clone(program, rel, say):
    standin = stand_in(program)
    have, tag = version_in(program), "v" + rel["version"]
    clone_ready(program, standin)
    say({"step": "git"})
    code, _out = git(program, "fetch", "--quiet", "--no-tags", "origin", "main", "refs/tags/%s:refs/tags/%s" % (tag, tag))
    if code:
        raise Refused("git could not fetch version %s from GitHub. Nothing has been changed." % rel["version"], "git")
    code, ahead = git(program, "rev-list", "--count", "refs/remotes/origin/main..HEAD")
    if code or ahead != "0":
        raise Refused("This copy of Qualcite has commits that GitHub does not have. Nothing has been changed. "
                      "Push them first (Qualcite-PUSH.cmd), then check again.", "unpushed")
    code, shown = git(program, "show", "%s:app/model.py" % tag)
    m = re.search(r'^VERSION = "([^"]+)"', shown, re.M) if not code else None
    if not m or m.group(1) != rel["version"]:
        raise Refused("The tag %s on GitHub is not version %s of Qualcite. Nothing has been changed."
                      % (tag, rel["version"]), "git")
    if git(program, "merge-base", "--is-ancestor", "HEAD", "refs/tags/" + tag)[0]:
        raise Refused("This copy of Qualcite cannot be moved straight forward to version %s. Nothing has been changed. "
                      "Use Qualcite-UPDATE.cmd." % rel["version"], "git")
    tidy_updates(program)
    work = os.path.join(program, UPDATES, work_name(have, rel["version"]))
    os.makedirs(work)
    shutil.copy2(os.path.abspath(__file__), os.path.join(work, "updater.py"))
    write_json(os.path.join(work, JOURNAL), {
        "format": 1, "kind": "clone", "from": have, "to": rel["version"], "state": "ready",
        "program": os.path.realpath(program), "tag": tag, "head": git(program, "rev-parse", "HEAD")[1], "needs": []})
    return {"ok": True, "kind": "clone", "to": rel["version"], "work": os.path.basename(work)}


def fetch(program=None, say=None):
    """What the second press asks, as far as it can go while Qualcite is still open.
    Asks GitHub again which version is the latest: it is never told by the page."""
    program = program or program_folder()
    say = say or (lambda d: None)
    have = version_in(program)
    if not have:
        raise Refused("Qualcite could not read its own version number.", "broken")
    say({"step": "ask"})
    rel = latest_release(stand_in(program))
    if not parse_version(rel["version"]) > parse_version(have):
        raise Refused("This is already the latest version.", "latest")
    return (fetch_clone if kind_of(program) == "clone" else fetch_release)(program, rel, say)


# ==========================================================================
# The swap, after Qualcite has ended: run from the copy in the dated folder
# ==========================================================================
def copy_whole(src, dest):
    """Copy a file so that `dest` is whole or not there: beside it, then renamed over it."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".qc-part"
    shutil.copy2(src, tmp)
    os.replace(tmp, dest)


def keep_old(program, work, j):
    """Before anything is replaced: a copy of every program file that will be, and of every
    one the new release no longer has, in `old` in the dated folder. Nothing of the
    program changes here."""
    old = os.path.join(work, "old")
    was, edited = {}, []
    for rel in sorted(set(j["put"]) | set(j["gone"])):
        src = os.path.join(program, *rel.split("/"))
        if os.path.isfile(src):
            dest = os.path.join(old, *rel.split("/"))
            copy_whole(src, dest)
            was[rel] = sha256_of(dest)
            if sha256_of(src) != was[rel]:
                raise OSError("a file changed while it was being kept")
            listed = j.get("listed", {}).get(rel)
            if listed and listed != was[rel]:
                edited.append(rel)                   # not as its release supplied it: changed on this computer
    j["was"], j["edited"] = was, edited


def write_unfinished(program, work):
    """updates\\unfinished.txt, which holds the name of the dated folder and is there for as
    long as the program folder may hold a mixture of two versions. Qualcite.cmd looks for
    it before it starts Qualcite, and runs `recover` from the copy in that folder."""
    path = os.path.join(program, UPDATES, UNFINISHED)
    with open(path + ".part", "w", encoding="ascii", newline="") as f:
        f.write(os.path.basename(work) + "\r\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".part", path)


def drop_unfinished(program):
    try:
        os.remove(os.path.join(program, UPDATES, UNFINISHED))
    except OSError:
        pass


def put_new(program, work, j, each=None):
    """Each new file put in place by one rename over the old one; then the files the new
    release no longer has taken away (their copies are in `old`)."""
    new = os.path.join(work, "new")
    for i, rel in enumerate(j["put"]):
        dest = os.path.join(program, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if each:
            each(i, rel)
        os.replace(os.path.join(new, *rel.split("/")), dest)
    for rel in j["gone"]:
        path = os.path.join(program, *rel.split("/"))
        if os.path.isfile(path):
            os.remove(path)


def put_back(program, work, j):
    """The program folder as it was before the swap began: every file that was there is
    there again, as it was; every file the new version brought that was not there is gone.
    Safe to run any number of times, from any point."""
    old = os.path.join(work, "old")
    for rel, digest in j.get("was", {}).items():
        dest = os.path.join(program, *rel.split("/"))
        if not os.path.isfile(dest) or sha256_of(dest) != digest:
            copy_whole(os.path.join(old, *rel.split("/")), dest)
    for rel in j.get("put", []):
        if rel not in j.get("was", {}):
            path = os.path.join(program, *rel.split("/"))
            if os.path.isfile(path):
                os.remove(path)
                folder = os.path.dirname(path)
                while os.path.realpath(folder) != os.path.realpath(program) and not os.listdir(folder):
                    os.rmdir(folder)
                    folder = os.path.dirname(folder)


def held(work):
    """The swapper holds this file locked for as long as it runs, so that a start of
    Qualcite in the middle can tell an update under way from one a power cut left."""
    f = open(os.path.join(work, "swapping.lock"), "a+b")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def ended(pid, seconds):
    """True once the process `pid` has ended; False if it is still there after `seconds`."""
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p
        h = k.OpenProcess(0x00100000, False, int(pid))                 # SYNCHRONIZE
        if not h:
            return True
        try:
            return k.WaitForSingleObject(ctypes.c_void_p(h), int(seconds * 1000)) == 0
        finally:
            k.CloseHandle(ctypes.c_void_p(h))
    end = time.time() + seconds
    while time.time() < end:
        try:
            os.kill(int(pid), 0)
        except OSError:
            return True
        time.sleep(0.3)
    return False


def start_qualcite(program, mode):
    """Start Qualcite as its shortcut does: Qualcite.cmd, in a window of its own, or
    (where it was running in the blue console window) that way again."""
    if os.name != "nt":
        return
    launcher = os.path.join(program, "Qualcite.cmd")     # by its whole path: Windows can be set not to look in the folder
    if mode == "console":
        subprocess.Popen(["cmd", "/c", launcher, "console"], cwd=program,
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    else:
        subprocess.Popen(["cmd", "/c", launcher], cwd=program, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def running_since(when, seconds=START_WAIT):
    """True once a Qualcite started after `when` is answering: it keeps a file named for its
    port in this computer's own folder while it runs (only the file's name and time are read)."""
    base = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Qualcite", "run")
    end = time.time() + seconds
    while time.time() < end:
        try:
            for name in os.listdir(base):
                if name.startswith("qualcite-") and os.path.getmtime(os.path.join(base, name)) >= when - 1:
                    return True
        except OSError:
            pass
        time.sleep(0.5)
    return False


def box(text, warn=False):
    """A plain Windows message box, for what must be said when no page of Qualcite is open
    to say it. Not shown to the checks."""
    if os.environ.get(QUIET_ENV) or os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, "Qualcite", (0x30 if warn else 0x40) | 0x10000 | 0x40000)
    except Exception:
        pass


def note_last(program, work, j, ok, why=""):
    """updates\\last.json: how the last update went, for the Settings page."""
    try:
        write_json(os.path.join(program, UPDATES, LAST), {
            "when": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "kind": j.get("kind"),
            "from": j.get("from"), "to": j.get("to"), "ok": bool(ok), "why": why,
            "kept": "%s\\%s\\old" % (UPDATES, os.path.basename(work)) if j.get("was") else "",
            "edited": [p for p in j.get("edited", []) if ok], "needs": list(j.get("needs", [])) if ok else []})
    except OSError:
        pass


def said_after(j, ok, why, kept):
    """What the box says once Qualcite has opened again; '' where nothing needs saying."""
    if not ok:
        return ("The update to version %s did not go through. %s\n\nQualcite is as it was, version %s, and nothing "
                "of yours was changed. You can try again from the Settings page." % (j.get("to"), why, j.get("from")))
    lines = []
    words = [p for p in j.get("edited", []) if p in WORDS_FILES]
    if words:
        lines.append("Qualcite is now version %s.\n\nYou had changed %s. The new version's file is in use now, and "
                     "yours is kept, as you left it, in:\n%s\nCopy your changes from it into the new file if you "
                     "still want them." % (j.get("to"), " and ".join(os.path.basename(p) for p in words), kept))
    if j.get("needs"):
        lines.append("Version %s needs something this computer may lack: %s. Run Setup.cmd in Qualcite's folder "
                     "before the next run. It is safe to run again, and installs only what is missing."
                     % (j.get("to"), "; ".join(j["needs"])))
    return "\n\n".join(lines)


def swap(work, pid=0, mode="window", start=start_qualcite, started=running_since, wait=CLOSE_WAIT, each=None):
    """Put the new version in place and start it; put the old one back if anything fails.
    Returns (ok, why)."""
    work = os.path.realpath(work)
    program = os.path.dirname(os.path.dirname(work))
    jpath = os.path.join(work, JOURNAL)
    j = read_json(jpath)
    if not j or j.get("state") != "ready" or os.path.realpath(str(j.get("program"))) != program \
            or os.path.basename(os.path.dirname(work)) != UPDATES:
        return False, "The update was not made ready."
    lock = held(work)
    if lock is None:
        return False, "The update is already being made."
    try:
        if pid and not ended(pid, wait):
            j["state"] = "abandoned"
            write_json(jpath, j)
            why = "Qualcite did not close."
            note_last(program, work, j, False, why)
            box(said_after(j, False, why, ""), warn=True)
            return False, why
        time.sleep(2 if pid else 0)                  # the window that ran Qualcite.cmd ends a moment after it
        ok, why = True, ""
        if j["kind"] == "clone":
            code, _out = git(program, "merge", "--ff-only", "--quiet", "refs/tags/" + j["tag"])
            if code or version_in(program) != j["to"]:
                ok, why = False, "git could not move this copy forward to version %s." % j["to"]
            j["state"] = "done" if ok else "rolled-back"
            write_json(jpath, j)
        else:
            try:
                keep_old(program, work, j)
                j["state"] = "swapping"
                write_json(jpath, j)
                write_unfinished(program, work)
                put_new(program, work, j, each)
                if version_in(program) != j["to"]:
                    raise OSError("the version in place is not the new one")
                j["state"] = "done"
                write_json(jpath, j)
                drop_unfinished(program)
            except Exception as err:
                ok, why = False, "A program file could not be replaced (%s)." % err.__class__.__name__
                if j.get("state") != "ready":
                    put_back(program, work, j)
                j["state"] = "rolled-back"
                write_json(jpath, j)
                drop_unfinished(program)
        began = time.time()
        start(program, mode)
        if ok and j["kind"] == "release" and not started(began):
            ok, why = False, "The new version did not start."
            write_unfinished(program, work)
            put_back(program, work, j)
            j["state"] = "rolled-back"
            write_json(jpath, j)
            drop_unfinished(program)
            start(program, mode)
        if ok:
            shutil.rmtree(os.path.join(work, "new"), ignore_errors=True)
        note_last(program, work, j, ok, why)
        kept = os.path.join(work, "old")
        text = said_after(j, ok, why, kept)
        if text:
            box(text, warn=not ok)
        return ok, why
    finally:
        lock.close()


def recover(work):
    """Run by Qualcite.cmd (where updates\\unfinished.txt is there) before Qualcite starts. Returns
    0 where Qualcite may start (the old version is back, or there was nothing to undo), 3
    where an update is being made at this moment and Qualcite must not be started yet."""
    work = os.path.realpath(work)
    program = os.path.dirname(os.path.dirname(work))
    jpath = os.path.join(work, JOURNAL)
    j = read_json(jpath)
    if not j or os.path.realpath(str(j.get("program"))) != program:
        drop_unfinished(program)
        return 0
    lock = held(work)
    if lock is None:
        print("Qualcite is being updated. It will open by itself in a moment.")
        return 3
    try:
        if j.get("state") == "swapping":
            put_back(program, work, j)
            j["state"] = "rolled-back"
            write_json(jpath, j)
            why = "It was interrupted before it had finished (the computer may have been turned off)."
            note_last(program, work, j, False, why)
            drop_unfinished(program)
            print("An update of Qualcite was interrupted. The earlier version, %s, has been put back." % j.get("from"))
            box(said_after(j, False, why, ""), warn=True)
        else:
            drop_unfinished(program)
        return 0
    finally:
        lock.close()


# ==========================================================================
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if sys.stdout is None:                           # started with no console (pythonw)
        sys.stdout = open(os.devnull, "w", encoding="utf-8")

    def say(d):
        print(json.dumps(d), flush=True)
    do = argv[0] if argv else ""
    try:
        if do == "check" and len(argv) == 1:
            say(check())
            return 0
        if do == "fetch" and len(argv) == 1:
            say(fetch(say=say))
            return 0
        if do == "swap" and len(argv) == 3 and argv[1].isdigit() and argv[2] in ("window", "console"):
            ok, _why = swap(HERE, int(argv[1]), argv[2])       # the copy's own folder is the dated folder
            return 0 if ok else 1
        if do == "recover" and len(argv) == 1:
            return recover(HERE)
    except Refused as err:
        say({"ok": False, "why": err.why, "said": str(err)})
        return 2
    except Exception as err:                         # never a traceback for the researcher
        say({"ok": False, "why": "broken", "said": "The updater stopped (%s). Nothing has been changed."
             % err.__class__.__name__})
        return 2
    say({"ok": False, "why": "refused", "said": "Not understood."})
    return 2


if __name__ == "__main__":
    sys.exit(main())
