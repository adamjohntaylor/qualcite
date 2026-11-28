---
name: "qdpx-media-sync"
description: "Adds synced audio/video playback to a LOCAL qdpx-to-website build: click a transcript timestamp to play the recording from there. Use for 'sync the video with the transcript', 'media sync', 'play the recording on the local site'."
---

# QDPX media sync

The third REFI-QDA skill, after `qdpx-augment` (builds and augments a `.qdpx`) and `qdpx-to-website` (renders a `.qdpx` as a static site). This one runs **after** `qdpx-to-website` and layers synced recordings onto the source pages of a **local** build, the way NVivo plays a Zoom MP4 against its transcript:

- every turn's timestamp becomes a link that plays the recording from that turn;
- while the recording plays, the turn being spoken is marked and the page follows it (a **follow** tick box turns that off);
- a floating player has speed, size and hide controls, and remembers them;
- arriving from a code page (`#sel-...`) cues the recording at the turn holding that extract, and `#t=75` or `#t=00:01:15` cues a time;
- codings, highlights, tooltips and the search page are untouched: the page text is not changed, so offsets and `#:~:text=` links still work.

It does not modify the `.qdpx` and makes no attempt at NVivo compatibility.

## Rules that do not bend

1. **Local builds only.** The script refuses a folder holding `gate.php`, `.htaccess` or `auth/` (a server build) and any folder under a web root. The page script also does nothing unless the page was opened from disk (`file://`) or from `localhost`. Never add recordings to a published site, and never work around these checks.
2. **Recordings stay outside the site.** The site only points at them (a relative path, or `--media-url`). The script refuses a media folder inside the site, so zipping or copying the site never takes the recordings along.
3. **A synced site is identifiable data.** Faces, voices and spoken names are in the recording whatever the transcript says. Before building, confirm with the user that the site folder sits where the project's ethics conditions allow the recordings themselves to sit (normally beside them, in the same research folder). Say plainly that the folder must not be shared, and that anything shared should be built from the anonymised project without this skill.

## Where the files are

`<transcripts>` is the folder holding the original Zoom `.vtt` files and the recordings.

| Place | Holds | Used by this skill? |
|---|---|---|
| `<transcripts>/` itself | recordings (`.mp4`, `.m4a`), raw `.vtt`, the anonymisation table and audit | the recordings: pass this folder as `--media` |
| `<transcripts>/identifiable/` | `*_NVivo.docx` twins with real names | yes: the identifiable project and site are built from these |
| `<transcripts>/anonymised/` | `*_anon.vtt`, the anonymised transcripts | no |

The anonymised transcripts live in the child folder `anonymised` and belong to the anonymised project, which is where coding is done. This skill never uses them: a synced site is built from the identifiable project, whose turns carry the same times, so coding reaches it by `qdpx-auto-code`'s `transfer`. Do not build a synced site from `anonymised/`, and do not mix files from the two folders into one project.

All work on `identifiable/` is done by script on the user's computer, printing file names and turn counts only. Never open, print or stage its text.

## What the transcripts must look like

Each turn is one paragraph that starts with its timestamp, measured from the start of the recording:

```
[00:01:15.260] Speaker name: what was said
```

This bracketed form is preferred: it is also what the `qdpx-to-website` search page reads as a speaker turn, and it keeps the milliseconds. The bare form `00:01:15 Speaker name: what was said` (as in the anonymised GenIFER project) is recognised too.

Adam's `nvivo-transcript` skill produces `.docx` files holding one table (Timestamp | Speaker | Content). To turn a folder of those into source texts in the bracketed form (run it in `<transcripts>/identifiable/`, where the `*_NVivo.docx` twins are; print nothing but file names and counts):

```python
import docx, glob, os, re
BAD = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]')   # XML-illegal characters
os.makedirs('txt', exist_ok=True)
for f in sorted(glob.glob('*_NVivo.docx')):
    turns = []
    for row in docx.Document(f).tables[0].rows[1:]:
        ts, speaker, said = [BAD.sub('', ' '.join(c.text.split())) for c in row.cells[:3]]
        if re.match(r'\d\d:\d\d:\d\d', ts):
            turns.append('[%s] %s: %s' % (ts, speaker, said))
    open(os.path.join('txt', f[:-5] + '.txt'), 'w', encoding='utf-8').write('\n\n'.join(turns) + '\n')
```

Build the `.qdpx` from that folder with `qdpx-augment`, keeping each source's name equal to the transcript's file name: the recordings are matched to sources by name.

## Steps

1. **Have a local build.** If there is none, build one with `qdpx-to-website` using `--target local`. Put it beside the recordings (same drive), outside any web root.
2. **Save the script.** Write the code block under **The script** below, exactly as it is, to `media_sync.py` in a working folder. It needs Python 3.8+ and nothing else.
3. **Link the recordings.**

   ```bash
   python3 media_sync.py add <site_dir> --media <folder holding the recordings>
   ```

   It prints one line per source page: the recording matched and the number of turns found. Check that every page you expected is matched and that the turn count is the number of turns in the transcript.
4. **Tell the user how to open it:** double-click `index.html` in the site folder, open a source from the Corpus page, click any timestamp. No web server is needed. `Start-local-site.cmd` in the site folder is an optional alternative that serves the site on `http://localhost:8000`, bound to this computer only.
5. **After every rebuild of the site, run `add` again.** `build_site.py` rewrites the source pages, which removes the two lines this skill adds to them. `add` is safe to repeat, and from version 1.0.1 it can be run from the copy the site already holds (`<site_dir>/media-sync/media_sync.py`). If that copy is older than 1.0.1, or is empty (0 bytes), save the script again from this skill to a working folder and run `add` from there: version 1.0.0 emptied its own copy when run from inside the site, which left `Start-local-site.cmd` with nothing to run.

### How recordings are matched to sources

By file name. A recording matches a source when one name begins with the other, after lower-casing, treating punctuation as equal, and dropping Zoom's resolution suffix (`_640x360`). So `GMT20261111-225527_Recording_640x360.mp4` matches the source `GMT20261111-225527_Recording.transcript_NVivo`. Where a source has both video and audio, video wins (`--prefer audio` reverses that; the `.m4a` files are a fifth the size and sync identically).

Where names do not correspond (for example sources named by pseudonym), pass `--map map.json`:

```json
{"PST_Arjun": "GMT20261114-005924_Recording_640x360.mp4"}
```

Keys are source names or page slugs. A map from pseudonym to recording is itself a re-identification key: keep it with the anonymisation table, never in the site folder.

### Other commands and options

- `--media-url file:///O:/Research/Project/Recordings/` when the recordings are on a different drive from the site, where no relative path exists.
- `media_sync.py remove <site_dir>` unlinks the recordings from the source pages.
- `media_sync.py serve <site_dir> [--port 8000]` serves the site on localhost with byte-range support (plain `python -m http.server` cannot seek within a recording). It serves only the recordings that `add` linked.

### What `add` writes

- two lines in each matched `sources/*.html`, between `<!--media-sync:start-->` and `<!--media-sync:end-->` markers;
- `media-sync/sync.js`, `sync.css`, `sync-data.js` (which page plays which file), `media.json`, and a copy of `media_sync.py`;
- `Start-local-site.cmd` in the site folder.

## Failure modes to flag to the user

- **"no recording matched"**: names do not correspond. Use `--map`.
- **"SKIPPED ... the page has N turn timestamps"**: the transcript has no timestamp at the start of each turn. Rebuild the source text in the form above.
- **The player shows "The recording could not be opened"**: the recordings moved, or the site was copied somewhere else. Run `add` again with the new `--media` folder. A OneDrive file that is cloud-only must be downloaded first.
- **The recording drifts from the transcript**: the timestamps were not measured from the start of this recording (a trimmed or re-encoded file). There is no offset option; fix the timestamps.
- **The current turn is underlined only in Chromium browsers and Safari** (CSS Custom Highlight API). Elsewhere the active timestamp is still highlighted and everything else works.

## The script

Save as `media_sync.py`. Pure ASCII, standard library only.

```python
#!/usr/bin/env python3
"""media_sync.py - add synced recordings to a LOCAL qdpx-to-website build.

    media_sync.py add    <site_dir> --media <media_dir> [--map map.json]
                         [--prefer video|audio] [--media-url URL_BASE]
    media_sync.py remove <site_dir>
    media_sync.py serve  [site_dir] [--port 8000] [--media <media_dir>]

`add` patches the source pages of a site built with
`build_site.py --target local` so each transcript plays against its
recording: every turn's timestamp becomes a link that plays from there, the
turn being spoken is marked as the recording plays, and the page follows it.
The recordings stay where they are; the site only points at them.

It refuses a server build (password gate present, or a folder under a web
root), and the page script does nothing unless the page was opened from disk
(file://) or from localhost.

Standard library only. Version 1.0.1.
"""
import argparse
import json
import os
import re
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote

VERSION = "1.0.1"
WEB_ROOTS = ("/var/www", "/srv/www", "/usr/share/nginx", "/srv/http")
SERVER_MARKERS = ("gate.php", ".htaccess", "auth")
VIDEO_EXT = (".mp4", ".m4v", ".webm", ".mov")
AUDIO_EXT = (".m4a", ".mp3", ".wav", ".ogg", ".oga", ".aac", ".flac")
DIR = "media-sync"
START, END = "<!--media-sync:start-->", "<!--media-sync:end-->"
HEAD_BLOCK = START + '<link rel="stylesheet" href="../%s/sync.css">' % DIR + END
BODY_BLOCK = (START + '<script src="../%s/sync-data.js"></script>'
              '<script src="../%s/sync.js"></script>' % (DIR, DIR) + END)
BLOCK_RX = re.compile(re.escape(START) + ".*?" + re.escape(END) + r"\n?", re.S)
# A turn's timestamp as it appears in the page text: [00:01:02.345] or 00:01:02
TS_RX = re.compile(r"(?:^|>|\s)\[?(\d\d:\d\d:\d\d(?:\.\d+)?)\]?\s+[^\n<]{1,160}?:\s")

# --------------------------------------------------------------------------
# Browser side
# --------------------------------------------------------------------------
SYNC_CSS = r"""
/* media-sync: synced recording on local source pages */
.ms-ts{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.82em;
  color:var(--muted,#57606a);text-decoration:none;cursor:pointer;border-radius:3px;padding:0 2px}
.ms-ts:hover{color:var(--link,#0969da);text-decoration:underline}
.ms-ts.ms-now{background:#0969da;color:#fff;text-decoration:none}
::highlight(ms-turn){text-decoration:underline;text-decoration-color:#0969da;
  text-decoration-thickness:2px;text-underline-offset:3px}
#ms-panel{position:fixed;right:16px;bottom:16px;z-index:50;background:#111;color:#eee;
  border-radius:8px;box-shadow:0 6px 24px #0006;overflow:hidden;font:13px/1.4 system-ui,sans-serif}
#ms-panel.ms-s{width:300px}#ms-panel.ms-m{width:460px}#ms-panel.ms-l{width:720px}
#ms-panel video{display:block;width:100%;background:#000}
#ms-panel audio{display:block;width:100%}
#ms-panel.ms-min video,#ms-panel.ms-min audio,#ms-panel.ms-min .ms-err{display:none}
.ms-bar{display:flex;align-items:center;gap:8px;padding:6px 10px;background:#1c1c1c}
.ms-bar .ms-clock{font-family:ui-monospace,Consolas,monospace;margin-right:auto}
.ms-bar label{display:inline-flex;align-items:center;gap:4px;cursor:pointer}
.ms-bar select,.ms-bar button{background:#2b2b2b;color:#eee;border:1px solid #444;border-radius:4px;
  font:inherit;padding:1px 6px;cursor:pointer}
.ms-err{padding:10px 12px;background:#3b1212;color:#ffd7d7;word-break:break-all}
body.ms-on main{padding-bottom:340px}
"""

SYNC_JS = r"""
/* media-sync %(version)s: plays a source page's transcript against its recording.
   Runs only on pages opened from disk or from localhost. */
(function () {
  'use strict';
  var host = location.hostname;
  var local = location.protocol === 'file:' || host === 'localhost' ||
              host === '127.0.0.1' || host === '[::1]' || host === '::1';
  var cfg = window.QDPX_MEDIA;
  if (!local || !cfg) return;
  var slug = decodeURIComponent(location.pathname.split('/').pop()).replace(/\.html?$/i, '');
  var item = cfg.sources[slug];
  var box = document.querySelector('.source-text');
  if (!item || !box) return;

  function secs(s) {
    var p = s.split(':');
    return (+p[0]) * 3600 + (+p[1]) * 60 + parseFloat(p[2]);
  }
  function clock(t) {
    t = Math.max(0, Math.floor(t));
    function z(n) { return (n < 10 ? '0' : '') + n; }
    return z(Math.floor(t / 3600)) + ':' + z(Math.floor(t / 60) %% 60) + ':' + z(t %% 60);
  }
  function store(k, v) {
    try {
      if (v === undefined) return localStorage.getItem('ms-' + k);
      localStorage.setItem('ms-' + k, v);
    } catch (e) { return null; }
  }

  /* 1. Turn the timestamps in the transcript into links. */
  var BRACKETED = /\[(\d\d:\d\d:\d\d(?:\.\d+)?)\]/g;
  var BARE = /^\s*(\d\d:\d\d:\d\d(?:\.\d+)?)(?=\s+\S[^\n]{0,160}?:\s)/;
  var walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT, null);
  var nodes = [], n;
  while ((n = walker.nextNode())) nodes.push(n);
  var turns = [];
  function afterBreak(node) {            /* is this text the start of a paragraph? */
    var p = node;
    while (p && p !== box) {
      var prev = p.previousSibling;
      while (prev && prev.nodeType === 1 && prev.tagName === 'A' && !prev.firstChild) prev = prev.previousSibling;
      if (prev) return prev.nodeType === 1 && prev.tagName === 'BR';
      p = p.parentNode;
    }
    return true;
  }
  function wrap(node, start, len, stamp) {
    var mid = node.splitText(start);
    var rest = mid.splitText(len);
    var a = document.createElement('a');
    a.className = 'ms-ts';
    a.href = '#t=' + secs(stamp);
    a.title = 'Play the recording from here';
    a.setAttribute('data-t', secs(stamp));
    mid.parentNode.insertBefore(a, mid);
    a.appendChild(mid);
    turns.push({ t: secs(stamp), el: a });
    return rest;
  }
  nodes.forEach(function (node) {
    var m, cur = node, found = 0;
    for (;;) {
      BRACKETED.lastIndex = 0;
      m = BRACKETED.exec(cur.nodeValue);
      if (!m) break;
      cur = wrap(cur, m.index, m[0].length, m[1]);
      found++;
    }
    if (!found) {
      m = BARE.exec(node.nodeValue);
      if (m && afterBreak(node)) wrap(node, m[0].length - m[1].length, m[1].length, m[1]);
    }
  });
  if (!turns.length) return;

  /* 2. The player. */
  var isAudio = item.kind === 'audio';
  var url = location.protocol === 'file:'
    ? (cfg.fileBase || cfg.httpBase) + encodeURIComponent(item.file)
    : cfg.httpBase + encodeURIComponent(item.file);
  var panel = document.createElement('div');
  panel.id = 'ms-panel';
  panel.className = 'ms-' + (store('size') || 'm') + (store('min') === '1' ? ' ms-min' : '');
  panel.innerHTML =
    '<div class="ms-bar"><span class="ms-clock">00:00:00</span>' +
    '<label title="Keep the turn being spoken in view"><input type="checkbox" class="ms-follow"> follow</label>' +
    '<select class="ms-rate" title="Playback speed"><option>0.75</option><option selected>1</option>' +
    '<option>1.25</option><option>1.5</option><option>2</option></select>' +
    (isAudio ? '' : '<button class="ms-size" title="Player size">size</button>') +
    '<button class="ms-hide" title="Hide or show the player">&#8211;</button></div>';
  var media = document.createElement(isAudio ? 'audio' : 'video');
  media.controls = true;
  media.preload = 'metadata';
  media.src = url;
  panel.appendChild(media);
  document.body.appendChild(panel);
  document.body.classList.add('ms-on');
  var clockEl = panel.querySelector('.ms-clock');
  var follow = panel.querySelector('.ms-follow');
  var rate = panel.querySelector('.ms-rate');
  follow.checked = store('follow') !== '0';
  follow.onchange = function () { store('follow', follow.checked ? '1' : '0'); };
  if (store('rate')) { rate.value = store('rate'); }
  media.playbackRate = parseFloat(rate.value) || 1;
  media.addEventListener('loadedmetadata', function () { media.playbackRate = parseFloat(rate.value) || 1; });
  rate.onchange = function () { media.playbackRate = parseFloat(rate.value); store('rate', rate.value); };
  var sizeBtn = panel.querySelector('.ms-size');
  if (sizeBtn) sizeBtn.onclick = function () {
    var order = ['s', 'm', 'l'], now = (panel.className.match(/ms-([sml])\b/) || [0, 'm'])[1];
    var next = order[(order.indexOf(now) + 1) %% 3];
    panel.className = panel.className.replace(/ms-[sml]\b/, 'ms-' + next);
    store('size', next);
  };
  panel.querySelector('.ms-hide').onclick = function () {
    panel.classList.toggle('ms-min');
    store('min', panel.classList.contains('ms-min') ? '1' : '0');
  };
  media.addEventListener('error', function () {
    if (panel.querySelector('.ms-err')) return;
    var e = document.createElement('div');
    e.className = 'ms-err';
    e.textContent = 'The recording could not be opened: ' + decodeURIComponent(url) +
      '. It is kept outside this site; if it has moved, run media-sync again.';
    panel.appendChild(e);
  });

  /* 3. Keep the transcript in step with the recording. */
  var current = -1;
  var canMark = typeof Highlight === 'function' && window.CSS && CSS.highlights;
  function indexAt(t) {
    var lo = 0, hi = turns.length - 1, at = -1;
    while (lo <= hi) {
      var mid = (lo + hi) >> 1;
      if (turns[mid].t <= t + 0.05) { at = mid; lo = mid + 1; } else { hi = mid - 1; }
    }
    return at;
  }
  function show(i, scroll) {
    if (i === current) return;
    if (current >= 0) turns[current].el.classList.remove('ms-now');
    current = i;
    if (i < 0) { if (canMark) CSS.highlights.delete('ms-turn'); return; }
    var el = turns[i].el;
    el.classList.add('ms-now');
    if (canMark) {
      var r = document.createRange();
      r.setStartAfter(el);
      if (turns[i + 1]) r.setEndBefore(turns[i + 1].el); else r.setEnd(box, box.childNodes.length);
      CSS.highlights.set('ms-turn', new Highlight(r));
    }
    if (scroll && follow.checked) {
      var b = el.getBoundingClientRect(), h = window.innerHeight;
      if (b.top < 90 || b.bottom > h * 0.6) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
  }
  media.addEventListener('timeupdate', function () {
    clockEl.textContent = clock(media.currentTime);
    show(indexAt(media.currentTime), !media.paused);
  });
  function seek(t, play) {
    function go() {
      media.currentTime = t;
      show(indexAt(t), false);
      clockEl.textContent = clock(t);
      if (play) { var p = media.play(); if (p && p.catch) p.catch(function () {}); }
    }
    if (media.readyState >= 1) go(); else media.addEventListener('loadedmetadata', go, { once: true });
  }
  box.addEventListener('click', function (ev) {
    var a = ev.target.closest ? ev.target.closest('a.ms-ts') : null;
    if (!a) return;
    ev.preventDefault();
    panel.classList.remove('ms-min');
    seek(parseFloat(a.getAttribute('data-t')), true);
  });

  /* 4. Arriving with #t=75, #t=00:01:15 or a coded extract (#sel-...) cues the recording there. */
  function fromHash() {
    var h = decodeURIComponent(location.hash.slice(1));
    var m = /^t=([\d:.]+)$/.exec(h);
    if (m) {
      var t = m[1].indexOf(':') >= 0 ? secs(m[1]) : parseFloat(m[1]);
      seek(t, false);
      var i = indexAt(t);
      if (i >= 0) turns[i].el.scrollIntoView({ block: 'center' });
      return;
    }
    var target = h && document.getElementById(h);
    if (target && box.contains(target)) {
      var at = -1;
      for (var k = 0; k < turns.length; k++) {
        if (turns[k].el.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_FOLLOWING) at = k; else break;
      }
      if (at >= 0) seek(turns[at].t, false);
    }
  }
  fromHash();
  window.addEventListener('hashchange', fromHash);
  window.QDPX_MEDIA_STATE = { turns: turns.length, media: media, url: url };
})();
"""

START_CMD = (
    "@echo off\r\n"
    "rem Serves this site on http://localhost:8000 (this computer only) and opens it.\r\n"
    "rem Not needed for normal use: double-clicking index.html works too.\r\n"
    "cd /d \"%~dp0\"\r\n"
    "where py >nul 2>nul && (py -3 media-sync\\media_sync.py serve . --open) "
    "|| (python media-sync\\media_sync.py serve . --open)\r\n"
    "pause\r\n"
)


# --------------------------------------------------------------------------
# add / remove
# --------------------------------------------------------------------------
def _key(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def _media_key(stem):
    stem = re.sub(r"[_-]\d{3,4}x\d{3,4}$", "", stem)        # Zoom's _640x360
    return _key(stem)


def check_local_site(site):
    site = os.path.realpath(site)
    for need in ("index.html", "sources", os.path.join("assets", "style.css")):
        if not os.path.exists(os.path.join(site, need)):
            raise SystemExit("%s does not look like a qdpx-to-website build (no %s)." % (site, need))
    for root in WEB_ROOTS:
        if site == root or site.startswith(root + os.sep):
            raise SystemExit("Refusing: %s is under the web root %s. Synced recordings are for "
                             "local builds only." % (site, root))
    for marker in SERVER_MARKERS:
        if os.path.exists(os.path.join(site, marker)):
            raise SystemExit("Refusing: %s holds %s, so it is a server build. Build a local copy "
                             "first (build_site.py --target local) and add the recordings to that."
                             % (site, marker))
    return site


def find_media(media_dir):
    out = []
    for name in sorted(os.listdir(media_dir)):
        stem, ext = os.path.splitext(name)
        ext = ext.lower()
        if ext in VIDEO_EXT or ext in AUDIO_EXT:
            out.append({"file": name, "key": _media_key(stem),
                        "kind": "video" if ext in VIDEO_EXT else "audio"})
    return out


def page_identity(path):
    """(slug, heading, number of turn timestamps) for one source page."""
    with open(path, encoding="utf-8") as f:
        html = f.read()
    m = re.search(r"<h1>(.*?)</h1>", html, re.S)
    body = html.split('<div class="source-text">', 1)[-1].split("</div></div>", 1)[0]
    body = BLOCK_RX.sub("", body)
    return (os.path.splitext(os.path.basename(path))[0],
            re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else "",
            len(TS_RX.findall(body)), html)


def match_media(slug, heading, media, prefer, explicit):
    for name in (slug, heading):
        if name in explicit:
            want = explicit[name]
            for m in media:
                if m["file"] == want:
                    return m
            raise SystemExit("--map names %r for %r, but it is not in the media folder." % (want, name))
    keys = [_key(slug), _key(heading)]
    hits = [m for m in media
            if any(k and (k.startswith(m["key"]) or m["key"].startswith(k)) for k in keys)]
    if not hits:
        return None
    hits.sort(key=lambda m: (m["kind"] != prefer, -len(m["key"]), m["file"]))
    return hits[0]


def cmd_add(a):
    site = check_local_site(a.site)
    media_dir = os.path.realpath(a.media)
    if not os.path.isdir(media_dir):
        raise SystemExit("Media folder not found: %s" % media_dir)
    if media_dir == site or media_dir.startswith(site + os.sep):
        raise SystemExit("The media folder is inside the site. Keep recordings outside it, so "
                         "copying or zipping the site never takes them along.")
    media = find_media(media_dir)
    if not media:
        raise SystemExit("No audio or video files in %s" % media_dir)
    explicit = {}
    if a.map:
        with open(a.map, encoding="utf-8") as f:
            explicit = json.load(f)

    try:
        rel = os.path.relpath(media_dir, site)
    except ValueError:                      # different drives on Windows
        rel = None
    file_base = None
    if a.media_url:
        file_base = a.media_url.rstrip("/") + "/"
    elif rel is not None:
        file_base = "../" + "/".join(quote(p) for p in rel.replace(os.sep, "/").split("/")) + "/"
    else:
        print("[warn] the media folder is on another drive: pass --media-url file:///X:/path/ "
              "or the recordings will only play through `serve`.", file=sys.stderr)

    sources, report = {}, []
    src_dir = os.path.join(site, "sources")
    for name in sorted(os.listdir(src_dir)):
        if not name.endswith(".html"):
            continue
        path = os.path.join(src_dir, name)
        slug, heading, n_ts, html = page_identity(path)
        html = BLOCK_RX.sub("", html)
        hit = match_media(slug, heading, media, a.prefer, explicit)
        if hit and n_ts < 3:
            report.append((slug, "SKIPPED: %s matched but the page has %d turn timestamps"
                           % (hit["file"], n_ts)))
            hit = None
        if hit:
            if "</head>" not in html or "</body>" not in html:
                raise SystemExit("%s: unexpected page structure" % path)
            html = html.replace("</head>", HEAD_BLOCK + "\n</head>", 1)
            html = html.replace("</body>", BODY_BLOCK + "\n</body>", 1)
            sources[slug] = {"file": hit["file"], "kind": hit["kind"]}
            report.append((slug, "%s (%s), %d turns" % (hit["file"], hit["kind"], n_ts)))
        else:
            if not any(r[0] == slug for r in report):
                report.append((slug, "no recording matched"))
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(html)

    out = os.path.join(site, DIR)
    os.makedirs(out, exist_ok=True)
    data = {"version": VERSION, "fileBase": file_base, "httpBase": "/_media/", "sources": sources}
    with open(os.path.join(out, "sync-data.js"), "w", encoding="utf-8") as f:
        f.write("window.QDPX_MEDIA = " + json.dumps(data, indent=1, ensure_ascii=False) + ";\n")
    with open(os.path.join(out, "sync.js"), "w", encoding="utf-8") as f:
        f.write(SYNC_JS % {"version": VERSION})
    with open(os.path.join(out, "sync.css"), "w", encoding="utf-8") as f:
        f.write(SYNC_CSS.lstrip())
    with open(os.path.join(out, "media.json"), "w", encoding="utf-8") as f:
        json.dump({"media_dir_relative_to_site": rel,
                   "files": sorted({s["file"] for s in sources.values()})}, f, indent=1)
    own_copy = os.path.join(out, "media_sync.py")
    with open(__file__, encoding="utf-8") as f:
        code = f.read()
    # Run from the site's own copy, source and destination are one file: opening it
    # for writing first would empty it. Read first, and write only a different file.
    if os.path.realpath(__file__) != os.path.realpath(own_copy):
        with open(own_copy, "w", encoding="utf-8") as g:
            g.write(code)
    if os.path.getsize(own_copy) == 0:
        raise SystemExit("%s is empty, so Start-local-site.cmd cannot work. Save media_sync.py "
                         "again from the skill and run add from that copy." % own_copy)
    with open(os.path.join(site, "Start-local-site.cmd"), "w", encoding="ascii", newline="") as f:
        f.write(START_CMD)

    width = max(len(r[0]) for r in report) if report else 0
    for slug, what in report:
        print("  %-*s  %s" % (width, slug, what))
    used = {s["file"] for s in sources.values()}
    spare = [m["file"] for m in media if m["file"] not in used]
    if spare:
        print("[info] not used: " + ", ".join(spare))
    print("[ok] %d of %d source pages now play against a recording. Open %s"
          % (len(sources), len(report), os.path.join(site, "index.html")))
    if not sources:
        return 1
    return 0


def cmd_remove(a):
    site = os.path.realpath(a.site)
    n = 0
    src_dir = os.path.join(site, "sources")
    for name in sorted(os.listdir(src_dir)):
        if name.endswith(".html"):
            path = os.path.join(src_dir, name)
            with open(path, encoding="utf-8") as f:
                html = f.read()
            new = BLOCK_RX.sub("", html)
            if new != html:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new)
                n += 1
    print("[ok] unlinked %d source pages. The %s folder and Start-local-site.cmd can be "
          "deleted by hand." % (n, DIR))
    return 0


# --------------------------------------------------------------------------
# serve: localhost only, with Range support so the recording can be seeked
# --------------------------------------------------------------------------
class Handler(SimpleHTTPRequestHandler):
    media_dir = None
    allowed = ()

    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path.startswith("/_media/"):
            return self.send_media(head=False)
        return super().do_GET()

    def do_HEAD(self):
        if self.path.startswith("/_media/"):
            return self.send_media(head=True)
        return super().do_HEAD()

    def send_media(self, head):
        name = unquote(self.path[len("/_media/"):].split("?", 1)[0])
        if not self.media_dir or name not in self.allowed:
            return self.send_error(404)
        path = os.path.join(self.media_dir, name)
        if not os.path.isfile(path):
            return self.send_error(404)
        size = os.path.getsize(path)
        start, end = 0, size - 1
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", "").strip())
        partial_ = False
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
            else:
                start = max(0, size - int(m.group(2)))
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.end_headers()
                return
            partial_ = True
        self.send_response(206 if partial_ else 200)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if partial_:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        if head:
            return
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(262144, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass


def cmd_serve(a):
    site = os.path.realpath(a.site)
    if os.path.basename(site) == DIR:
        site = os.path.dirname(site)
    info = {}
    try:
        with open(os.path.join(site, DIR, "media.json"), encoding="utf-8") as f:
            info = json.load(f)
    except OSError:
        pass
    media_dir = a.media or (os.path.normpath(os.path.join(site, info["media_dir_relative_to_site"]))
                            if info.get("media_dir_relative_to_site") else None)
    Handler.media_dir = media_dir
    Handler.allowed = tuple(info.get("files", ()))
    httpd = ThreadingHTTPServer(("127.0.0.1", a.port), partial(Handler, directory=site))
    url = "http://localhost:%d/index.html" % a.port
    print("Serving %s\n  recordings from %s\n  at %s (this computer only). Ctrl+C to stop."
          % (site, media_dir or "(none: pass --media)", url))
    if a.open:
        import webbrowser
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("add", help="link recordings into a local build")
    s.add_argument("site")
    s.add_argument("--media", required=True, help="folder holding the recordings (outside the site)")
    s.add_argument("--map", help='JSON {"source name or page slug": "media file name"} for pages '
                                 "that cannot be matched by file name")
    s.add_argument("--prefer", choices=("video", "audio"), default="video")
    s.add_argument("--media-url", help="URL of the media folder as the browser should see it, "
                                       "e.g. file:///O:/Research/Project/Recordings/ (default: a "
                                       "path relative to the site)")
    s.set_defaults(fn=cmd_add)
    s = sub.add_parser("remove", help="unlink recordings from the source pages")
    s.add_argument("site")
    s.set_defaults(fn=cmd_remove)
    s = sub.add_parser("serve", help="serve the site on http://localhost (this computer only)")
    s.add_argument("site", nargs="?", default=".")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--media", help="media folder, if not the one recorded by `add`")
    s.add_argument("--open", action="store_true", help="open the site in the default browser")
    s.set_defaults(fn=cmd_serve)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
```

## Changelog

### v1.0.1 (November 2026)

- **Fixed** `add` run from the site's own copy (`media-sync/media_sync.py`) emptied that file: it opened the destination for writing before reading the source, and the two were the same file. `Start-local-site.cmd` then failed because the server script was 0 bytes. `add` now reads first, skips the copy when source and destination are the same file, and stops with a message if the site's copy is empty.
- **Docs** States where the files are in the anonymise-first layout: recordings in the folder of original transcripts, identifiable twins in its `identifiable` child folder (used here), anonymised transcripts in its `anonymised` child folder (not used here).

### v1.0.0 (November 2026)

- First release, built for the GenIFER pre-service teacher interviews: clickable timestamps, current-turn marking and follow, floating player with speed/size/hide, cueing from `#t=` and from coded extracts, name-based matching with `--map`, local-only guards, `remove`, and a localhost server with byte-range support.