"""Warn when a .qdpx is about to be written somewhere a web server may serve it.

A .qdpx carries the whole corpus, codebook and codings. Written inside a web
root (as happened when a project was saved into a qdpx-to-website site's
sources/ folder), it can be downloaded by anyone who can reach the site,
or by any signed-in user if the site's password gate predates v1.2.0.
"""
import os
import sys

_WEB_ROOT_NAMES = {"public_html", "htdocs", "www", "wwwroot", "html"}
_WEB_ROOT_PREFIXES = ("/var/www", "/srv/www", "/usr/share/nginx")
_SITE_MARKERS = (".htaccess", "gate.php", "index.html", "index.php", "web.config")


def web_exposure(path):
    """Return the directory that makes `path` look web-served, or None."""
    d = os.path.dirname(os.path.abspath(path))
    if d.replace("\\", "/").startswith(_WEB_ROOT_PREFIXES):
        return d
    for _ in range(8):
        if os.path.basename(d).lower() in _WEB_ROOT_NAMES:
            return d
        if any(os.path.exists(os.path.join(d, m)) for m in _SITE_MARKERS):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def warn_if_web_served(path):
    where = web_exposure(path)
    if where:
        print(f"[warn] {path} is inside what looks like a web-served directory ({where}). "
              f"A .qdpx contains the full corpus and codings; keep it outside the web root "
              f"(qdpx-to-website reads it from any path).", file=sys.stderr)
