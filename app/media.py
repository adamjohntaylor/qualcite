#!/usr/bin/env python3
"""media.py - recordings, played from the locked store by source id.

Recordings are never copied and never leave the locked store. Since 1.0.0 a site's pages ask the
site's own program (siteserve.py) for a recording by source id, and hold no path
and no file name. Which recording belongs to which source is recorded in the locked store
(audit/media.json), worked out from the anonymiser's manifest there (which raw
transcript made which anonymised one) and Zoom's file names (a recording's
name starts as its transcript's does). Nothing about it is written to the
project root, and nothing here returns a file name to a page.

Standard library only.
"""
import os
import re
import sys

sys.dont_write_bytecode = True

import model                               # noqa: E402

RECORD = "media.json"
VIDEO_EXT = (".mp4", ".m4v", ".webm", ".mov")
ONLINE_ONLY = 0x1000 | 0x40000 | 0x400000      # Windows: offline, recall on open, recall on data access

WHY = {
    "nostore": "Qualcite does not know where this project's locked store is on this computer, so the "
               "recording cannot be played here. Confirm the locked store on the Settings page.",
    "none": "No recording was found for this interview in the locked store's 'recordings' or 'audio' folder. A "
            "recording is matched by its file name, which must begin as its Zoom transcript's does.",
    "gone": "The recording for this interview is no longer in the locked store.",
    "online": "The recording is in OneDrive but not downloaded to this computer. In File Explorer, "
              "right-click the 'Qualcite-locked' folder and choose 'Always keep on this device', wait for "
              "the green tick, then try again.",
}


def name_key(name):
    """What a transcript and its recording have in common in their file names."""
    s = os.path.splitext(name)[0]
    s = re.sub(r"\.transcript$", "", s, flags=re.I)
    s = re.sub(r"[_-]\d{3,4}x\d{3,4}$", "", s)             # Zoom's size label, e.g. _1920x1080
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def kind_of(name):
    return "video" if name.lower().endswith(VIDEO_EXT) else "audio"


FOLDERS = ("recordings", "audio")               # video first; Zoom's audio-only files are in a folder of their own


def recordings_in(locked):
    """Every recording in the locked store, as 'folder/name'."""
    out = []
    for sub in FOLDERS:
        folder = os.path.join(locked, sub)
        if os.path.isdir(folder):
            out += [sub + "/" + f for f in sorted(os.listdir(folder)) if f.lower().endswith(model.RECORDING_EXT)]
    return out


def path_of(locked, kept):
    """The file a record names. A record written before 1.0.0 holds a bare name, in 'recordings'."""
    sub, _slash, name = kept.rpartition("/")
    return os.path.join(locked, sub if sub in FOLDERS else "recordings", name)


def build_record(project, locked):
    """Work out which recording belongs to which source and write the record in the
    locked store. Returns counts only."""
    try:
        manifest = model.read_json(os.path.join(locked, "audit", "manifest.json"))
    except (OSError, ValueError):
        manifest = {}
    recs = [(name_key(f.split("/", 1)[1]), f) for f in recordings_in(locked)]
    out = {}
    for s in project.sources:
        raw = (manifest.get(s.get("file")) or {}).get("raw")
        if not raw:
            continue
        key = name_key(os.path.basename(raw.replace("\\", "/")))
        hits = [f for k, f in recs if key and k and (k == key or k.startswith(key) or key.startswith(k))]
        if hits:
            hits.sort(key=lambda f: (kind_of(f) != "video", -len(f)))     # the video where there is one, else the audio
            out[s["id"]] = hits[0]
    path = os.path.join(locked, "audit", RECORD)
    model.write_json(path, {"_about": "Which recording belongs to which source. Kept in the locked store only.",
                            "written": model.now(), "sources": out})
    return {"sources": len([s for s in project.sources if not s.get("missing")]), "with a recording": len(out),
            "recordings": len(recs)}


def record(project, locked):
    """{source id: recording file name}, rebuilt when the manifest or the recordings have changed."""
    path = os.path.join(locked, "audit", RECORD)
    newest = 0
    for p in (os.path.join(locked, "audit", "manifest.json"), os.path.join(locked, "recordings"),
              os.path.join(locked, "audio")):
        if os.path.exists(p):
            newest = max(newest, os.path.getmtime(p))
    try:
        if os.path.getmtime(path) >= newest:
            return model.read_json(path).get("sources") or {}
    except (OSError, ValueError, AttributeError):
        pass
    try:
        build_record(project, locked)
        return model.read_json(path).get("sources") or {}
    except (OSError, ValueError):
        return {}


def online_only(path, attributes=None):
    """True if OneDrive holds the file online and it is not on this computer."""
    if attributes is None:
        try:
            attributes = getattr(os.stat(path), "st_file_attributes", 0)
        except OSError:
            return False
    return bool(attributes & ONLINE_ONLY)


def states(project, locked):
    """For each source, where its recording stands: {'state', 'kind'}. No names, no paths."""
    if not locked:
        return {s["id"]: {"state": "nostore", "kind": None} for s in project.sources}
    rec = record(project, locked)
    out = {}
    for s in project.sources:
        name = rec.get(s["id"])
        if not name:
            out[s["id"]] = {"state": "none", "kind": None}
            continue
        path = path_of(locked, name)
        if not os.path.isfile(path):
            state = "gone"
        elif online_only(path):
            state = "online"
        else:
            state = "ok"
        out[s["id"]] = {"state": state, "kind": kind_of(name)}
    return out


def find(project, locked, sid):
    """(state, kind, path) for one source. The path is for the server alone."""
    st = states(project, locked).get(sid) or {"state": "none", "kind": None}
    path = None
    if st["state"] == "ok":
        path = path_of(locked, record(project, locked)[sid])
    return st["state"], st["kind"], path
