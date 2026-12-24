#!/usr/bin/env python3
"""fake_github.py - a stand-in for GitHub, for the checks of the updater (updater/; 6.5.0).

No check may ask the real GitHub about releases, and none may update the program folder
itself. The updater is pointed at this, on 127.0.0.1, in place of GitHub, which it allows
only where this very file is in the program folder it runs from (tests/fake_github.py) and
the environment names an address on this computer: a release has no `tests` folder.

It answers the two things the updater asks, as GitHub's API answered on 2026-12-24:

    GET /repos/adamjohntaylor/qualcite/releases/latest      the latest release, with its zip's
                                                            id, size and "digest": "sha256:..."
    GET /repos/adamjohntaylor/qualcite/releases/assets/ID   302 to the download (/download/ID
                                                            here; another host at GitHub)

and keeps every request it was sent in `asked` (path and headers), so that a test can see
exactly what left the updater. Modes: "ok"; "down" (500); "unreadable" (200, not JSON);
"limited" (403 with x-ratelimit-remaining: 0); "none" (404); "silent" (takes the request
and never answers); "draft" and "prerelease" (so marked); "no-digest"; "wrong-digest";
"short" (the download ends early); "away" (the download is sent on to another host);
"twice" (sent on, and on again); "no-zip" (a release with no zip of Qualcite); "slow" (as "ok",
after a moment).
"""
import hashlib
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.dont_write_bytecode = True

REPO = "/repos/adamjohntaylor/qualcite"
ASSET_ID = 932955455


class Github:
    def __init__(self, version="9.9.9", zipped=b"", mode="ok", port=0):
        self.version, self.zipped, self.mode, self.asked = version, zipped, mode, []
        me = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def answer(self, status, data, ctype="application/json", headers=(), length=None):
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data) if length is None else length))
                for k, v in headers:
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                me.asked.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}})
                mode = me.mode
                if mode == "silent":
                    time.sleep(60)
                    return
                if mode == "slow":                       # answers as "ok" does, after a moment
                    time.sleep(1.5)
                if self.path == REPO + "/releases/latest":
                    if mode == "down":
                        return self.answer(500, b'{"message": "Server Error"}')
                    if mode == "unreadable":
                        return self.answer(200, b"<html>Sign in to the network</html>", "text/html")
                    if mode == "limited":
                        return self.answer(403, b'{"message": "API rate limit exceeded"}',
                                           headers=[("x-ratelimit-remaining", "0"), ("x-ratelimit-limit", "60")])
                    if mode == "none":
                        return self.answer(404, b'{"message": "Not Found"}')
                    name = "Qualcite-%s.zip" % me.version
                    digest = hashlib.sha256(me.zipped).hexdigest()
                    if mode == "wrong-digest":
                        digest = hashlib.sha256(me.zipped + b"x").hexdigest()
                    asset = {"id": ASSET_ID, "name": "notes.txt" if mode == "no-zip" else name, "state": "uploaded",
                             "size": len(me.zipped), "digest": None if mode == "no-digest" else "sha256:" + digest,
                             "url": "http://example.invalid/not-used", "browser_download_url": "http://example.invalid/not-used"}
                    return self.answer(200, json.dumps({
                        "tag_name": "v" + me.version, "name": "Qualcite " + me.version, "draft": mode == "draft",
                        "prerelease": mode == "prerelease", "assets": [asset],
                        "html_url": "http://example.invalid/not-used"}).encode("utf-8"))
                if self.path == REPO + "/releases/assets/%d" % ASSET_ID:
                    to = "/download/%d?signed=1" % ASSET_ID
                    if mode == "away":
                        to = "http://192.0.2.9/download"
                    return self.answer(302, b"", headers=[("Location", to if to.startswith("http") else
                                                           "http://127.0.0.1:%d%s" % (me.port, to))])
                if self.path.startswith("/download/"):
                    if mode == "twice":
                        return self.answer(302, b"", headers=[("Location", "http://127.0.0.1:%d/download/again" % me.port)])
                    if mode == "short":
                        self.answer(200, me.zipped[:len(me.zipped) // 2], "application/octet-stream", length=len(me.zipped))
                        self.close_connection = True
                        return
                    return self.answer(200, me.zipped, "application/octet-stream")
                return self.answer(404, b'{"message": "Not Found"}')

        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.url = "http://127.0.0.1:%d" % self.port
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
