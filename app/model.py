#!/usr/bin/env python3
"""model.py - the Qualcite project model (docs/DESIGN-history.md sections 1 to 5 and 8).

A project has two places, and neither is inside the other:

  PROJECT ROOT   the research folder. Anonymised material only. Holds the one
                 project file, qualcite-project.json.
  LOCKED STORE   <OneDrive root>/Qualcite-locked/<project>. Everything
                 identifiable: raw Zoom .vtt files, recordings, the
                 Anonymisation Table, the review workbook, audit logs.

Where a project's locked store is on this computer is recorded in the
machine file (config/projects.json), never in the project.

This module has no command line of its own: qualcite.py is the one entry
point (qualcite.py new, status, scan, build, check, add, apply).

Standard library only; the Prepare steps run the scripts in app/pipeline,
which need openpyxl.
"""
import csv
import datetime
import json
import ntpath
import os
import re
import stat
import subprocess
import sys
import threading
import uuid

sys.dont_write_bytecode = True

APP_DIR = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.path.dirname(APP_DIR)
PIPE = os.path.join(APP_DIR, "pipeline")
MACHINE_FILE = os.path.join(PROGRAM, "config", "projects.json")

VERSION = "6.5.1"           # of Qualcite: the workflow program (qualcite.py) and a site's own program (siteserve.py)
FORMAT = 1
PROJECT_FILE = "qualcite-project.json"
OLD_PROJECT_FILE = "project.json"            # Qualcite 0.6.2 and earlier
LOCKED_PARENT = "Qualcite-locked"
STORE_FILE = "qualcite-store.json"           # in the locked store: which project it belongs to
ROOT_DIRS = ("anonymised", "work", "qdpx", "ai_export", "records", "backups")
SITE_NAME = "web"                            # the site's folder, in the locked store (since 2.0.0)
SITE_MARKER = "qualcite-site.json"           # in a site's folder: says the folder is Qualcite's to replace, and whose it is
LOCKED_DIRS = ("inbox", "raw", "recordings", "audio", "chat", "audit", "backups", "restore", "edits", "nvivo", "draft",
               "normalised", "tidied", "twin")
# inbox: where new Zoom downloads are dropped; "Sort the inbox" files each by its kind.
# raw: transcripts (.vtt). recordings: video. audio: Zoom's audio-only files, played where
# an interview has no video. chat: Zoom's chat files, kept and not read by Qualcite.
# normalised (since 2.9.8): each raw transcript with the table's wordings set to their normal form.
# tidied (since 2.9.13): each interview as tidied by the model on this computer, and the model's answers.
# twin (since 2.9.14): for each anonymised twin, its real wording and exactly what was replaced where.
TABLE_NAME = "Anonymisation_Table.xlsx"
REVIEW_NAME = "Anonymisation_Review.xlsx"
UNREVIEWED_COUNT = "rows made by the local model, not yet reviewed"
UNREVIEWED_NAME = "unreviewed.json"          # in the project's records: how many model-made rows wait for review (a number)
DECISIONS_NAME = "second_look.csv"           # in the locked store's audit folder: each suggestion, and what was decided
DECISIONS_HEAD = ["when", "decision", "phrase", "sheet", "replace with", "where it was seen", "judgement call",
                  "why it was suggested", "decided by"]
_TABLE_WORDS, _RAW_COUNTS = {}, {}           # kept in this process only: see Prepare.table_words, raw_counts
_MODEL_ROWS = {}                             # likewise: table path -> (its stamp, the unreviewed rows the model made)
_RAW_CUES = {}                               # likewise: raw transcript -> (its stamp, its cues). IDENTIFIABLE
RECORDING_EXT = (".mp4", ".m4v", ".mov", ".webm", ".m4a", ".mp3", ".wav", ".ogg", ".aac", ".flac")
GROUP_CODE = re.compile(r"^[A-Za-z][A-Za-z0-9]{0,11}$")


class ModelError(Exception):
    """Something the researcher has to put right. The message is plain language
    and never contains a name from a transcript."""


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


# --------------------------------------------------------------------------
# Paths: the same place must compare equal however it is written
# --------------------------------------------------------------------------
def apply_drive_map(path, mapping):
    """'O:\\Research' with {'O:': 'D:\\OneDrive - X'} -> 'D:\\OneDrive - X\\Research'.
    Windows 'subst' drives are another name for a folder; this puts the folder back."""
    for _ in range(5):
        drive, rest = ntpath.splitdrive(path)
        target = mapping.get(drive.upper())
        if not target:
            break
        path = target.rstrip("\\/") + rest
    return path


def subst_drives():
    """The subst drives on this computer, e.g. {'O:': 'D:\\OneDrive - ...'}. Windows only."""
    found = {}
    if os.name != "nt":
        return found
    try:
        import ctypes
        import string
        buf = ctypes.create_unicode_buffer(1024)
        for letter in string.ascii_uppercase:
            if ctypes.windll.kernel32.QueryDosDeviceW(letter + ":", buf, 1024) and buf.value.startswith("\\??\\"):
                found[letter + ":"] = buf.value[4:]
    except Exception:
        pass
    return found


def canon(path):
    """One spelling for a place: absolute, subst drives and junctions resolved,
    letter case folded where the system ignores it."""
    p = os.path.abspath(os.path.expanduser(str(path).strip().strip('"')))
    if os.name == "nt":
        p = apply_drive_map(p, subst_drives())
    try:
        p = os.path.realpath(p)
    except OSError:
        pass
    p = os.path.normcase(p)
    return p.rstrip("\\/") if len(p) > 3 else p


def inside(child, parent):
    """True if child is parent or lies anywhere under it."""
    c, p = canon(child), canon(parent)
    return c == p or c.startswith(p.rstrip("\\/") + os.sep)


def onedrive_roots(env=None):
    """OneDrive folders Windows knows about, the work or school one first."""
    env = os.environ if env is None else env
    out = []
    for key in ("OneDriveCommercial", "OneDrive", "OneDriveConsumer"):
        v = env.get(key)
        if v and os.path.isdir(v) and canon(v) not in [canon(x) for x in out]:
            out.append(v)
    return out


def safe_name(name):
    s = re.sub(r"[^A-Za-z0-9 _.-]+", "-", str(name or "")).strip(" .-")
    if not s:
        raise ModelError("The project needs a name made of letters or numbers.")
    return s


def locked_path(onedrive_root, name):
    return os.path.join(onedrive_root, LOCKED_PARENT, safe_name(name))


def check_places(root, locked, onedrive_root):
    """Refuse any arrangement in which identifiable material could end up inside
    the research folder (docs/DESIGN-history.md sections 2.1 and 3)."""
    if not onedrive_root or not os.path.isdir(onedrive_root):
        raise ModelError("Qualcite keeps identifiable material on OneDrive, and no OneDrive folder was found "
                         "on this computer. Sign in to OneDrive, or tell Qualcite where the OneDrive folder is.")
    all_locked = os.path.join(onedrive_root, LOCKED_PARENT)
    if canon(os.path.dirname(os.path.abspath(locked))) != canon(all_locked):
        raise ModelError("The locked store must be a folder directly inside '%s' in your OneDrive folder. "
                         "A local disk or any other place is not accepted." % LOCKED_PARENT)
    if canon(root) == canon(onedrive_root):
        raise ModelError("The project folder cannot be the OneDrive folder itself, because '%s' is inside it. "
                         "Choose a folder for this study, for example a folder under Research." % LOCKED_PARENT)
    if inside(root, all_locked):
        raise ModelError("The project folder cannot be '%s' or anything inside it. That place is for "
                         "identifiable material only." % LOCKED_PARENT)
    if inside(all_locked, root):
        raise ModelError("The project folder cannot contain '%s'. Choose a folder for this study that does "
                         "not have the locked stores inside it." % LOCKED_PARENT)
    if inside(locked, root) or inside(root, locked):
        raise ModelError("The project folder and the locked store cannot be inside one another.")


def find_identifiable(root):
    """Counts of files in the project root that belong in the locked store. Counts only."""
    found = {}
    for _d, _dirs, files in os.walk(root):
        for name in files:
            low = name.lower()
            if low.endswith(".vtt") and not low.endswith("_anon.vtt"):
                kind = "raw transcripts"
            elif low.endswith(RECORDING_EXT):
                kind = "recordings"
            elif low.endswith(".xlsx") and low.startswith("anonymisation_"):
                kind = "anonymisation workbooks"
            else:
                continue
            found[kind] = found.get(kind, 0) + 1
    return found


def is_old_project(folder):
    """A Qualcite 0.6.2 project: recognised, refused, and left exactly as it is."""
    return os.path.isfile(os.path.join(folder, OLD_PROJECT_FILE)) and \
        not os.path.isfile(os.path.join(folder, PROJECT_FILE))


def new_file(path):
    """A name beside `path` to write to first. Whatever has that name is taken away before it
    is written: were it a link, writing would go through it to another place (6.4.0)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    clear(tmp)
    return tmp


def clear(path):
    """Take away whatever has this name, before a file is written under it. A link is taken
    away itself, not followed; where it cannot be taken away the error stops the writing."""
    if os.path.lexists(path):
        os.remove(path)


def write_json(path, data):
    tmp = new_file(path)
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def write_text(path, text):
    """Write a text file by writing a new file beside it and putting that in its place, so
    that a link someone has put where the file should be is replaced, never written through
    (6.4.0)."""
    tmp = new_file(path)
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


# --------------------------------------------------------------------------
# The project folder holds the project's own files and nothing else (6.4.0).
# The project file is plain text in a folder an AI may be given, so what it says
# about where a file is cannot be trusted: a changed line, or a link put where a
# file or folder should be, must never lead Qualcite to read or write anywhere
# else (the locked store above all).
# --------------------------------------------------------------------------
class Tampered(ModelError):
    """The project file or the project folder is not as Qualcite leaves it."""


ID_RX = re.compile(r"^[A-Za-z0-9_-]{1,80}$")                      # a source's id
TEXT_RX = re.compile(r"^work/text/[A-Za-z0-9_-]{1,80}\.txt$")     # a source's text, as sources.bring_in writes it
BAD_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
PUT_BACK = ("Nothing has been read from it or written. If you did not do this yourself, something other than "
            "Qualcite has changed the project folder: look at what has had access to it.")


def bare_name(name):
    """True for the name of one file, with no folder, drive or stream in it."""
    return isinstance(name, str) and 0 < len(name) <= 200 and name not in (".", "..") \
        and not BAD_NAME.search(name) and name == name.strip() and not name.endswith(".")


def _said(name):
    """A name from the project file, made fit to show in a message."""
    return " ".join(str(name if isinstance(name, str) else "").split())[:80] or "(no name)"


def check_sources(d):
    """Refuse a project file that names an interview's files in any shape Qualcite does not
    write: an id that could be part of a path, a transcript that is not a bare file name, a
    text that is not work/text/<id>.txt."""
    for s in d.get("sources") or []:
        if not isinstance(s, dict):
            raise Tampered("The project file has been changed by something other than Qualcite: its list of "
                           "interviews is not a list of interviews. Qualcite has not opened the project. "
                           "The folder 'backups' in the project folder holds earlier copies of the file.")
        what = None
        if not isinstance(s.get("id"), str) or not ID_RX.match(s["id"]):
            what = "its id is not one Qualcite gives"
        elif s.get("file") is not None and not (bare_name(s["file"]) and s["file"].lower().endswith(".vtt")):
            what = "its transcript is not named as a file in the folder 'anonymised'"
        elif s.get("text") is not None and not (isinstance(s["text"], str) and TEXT_RX.match(s["text"])):
            what = "its text is not named as a file in the folder 'work/text'"
        if what:
            raise Tampered("The project file has been changed by something other than Qualcite. For the interview "
                           "%s, %s, so it could lead to a file outside the project folder. Qualcite has not "
                           "opened the project, and nothing has been written. The folder 'backups' in the project "
                           "folder holds earlier copies of the project file (project-<date>.json): the newest one "
                           "made before the change can be put in its place." % (_said(s.get("name")), what))


def _is_link(st):
    """True for a symbolic link or a Windows junction. A OneDrive file that is not on this
    computer yet is neither."""
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) in (
        getattr(stat, "IO_REPARSE_TAG_SYMLINK", 0xA000000C), getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003))


def own_path(root, *parts):
    """The path of something of the project's own, under its folder `root`. Refused where
    any folder on the way, or the thing itself, is a link to another place, or is a file that
    is also known by another name somewhere else (a hard link): reading it would read, and
    writing it would write, a file that may be outside the project folder."""
    names = [n for p in parts for n in re.split(r"[\\/]", str(p)) if n not in ("", ".")]
    path = root
    for i, name in enumerate(names):
        if name == ".." or ":" in name:
            raise Tampered("Qualcite was asked for a place outside the project folder and has refused. " + PUT_BACK)
        path = os.path.join(path, name)
        try:
            st = os.lstat(path)
        except OSError:
            break                                        # not there (yet): nothing under it can be either
        rel = "/".join(names[:i + 1])
        if _is_link(st):
            raise Tampered("'%s' in the project folder is a link to another place, not a file or folder of the "
                           "project's own, and Qualcite has refused to use it. %s Take the link away (delete it, "
                           "not what it leads to), then try again." % (rel, PUT_BACK))
        if stat.S_ISREG(st.st_mode) and st.st_nlink > 1:
            raise Tampered("'%s' in the project folder is also a file somewhere else under another name (a hard "
                           "link), and Qualcite has refused to use it. %s Delete it from the project folder, "
                           "then try again." % (rel, PUT_BACK))
    return os.path.join(root, *names)


def check_open(f, rel=""):
    """Looked at once more with the file open: an ordinary file, known by one name."""
    st = os.fstat(f.fileno())
    if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
        raise Tampered("'%s' in the project folder is not a file of the project's own, and Qualcite has refused "
                       "to read it. %s" % (rel or "A file", PUT_BACK))


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# --------------------------------------------------------------------------
# Participant groups: the project's own, optional, no default
# --------------------------------------------------------------------------
def clean_groups(groups):
    """[{code, label, set}] checked and tidied. An empty list is a project without groups."""
    out = []
    for g in groups or []:
        code = str(g.get("code", "")).strip()
        if not GROUP_CODE.match(code):
            raise ModelError("A group code is a short word of letters and numbers starting with a letter "
                             "(up to 12 characters). '%s' is not." % code[:30])
        if code.lower() in [x["code"].lower() for x in out]:
            raise ModelError("The group code '%s' is used twice." % code)
        label = " ".join(str(g.get("label") or code).split())
        out.append({"code": code, "label": label, "set": " ".join(str(g.get("set") or label).split())})
    return out


# --------------------------------------------------------------------------
# The machine file: where each project's locked store is on this computer
# --------------------------------------------------------------------------
VIDEO_EXT = (".mp4", ".m4v", ".mov", ".webm")


def is_chat(name):
    """True for a Zoom chat file, whatever its ending: ..._RecordingnewChat.vtt (or .txt),
    or a file called chat.txt. A chat ends in .vtt as a transcript does, so the name decides."""
    low = name.lower()
    return "newchat" in low or bool(re.search(r"(^|[^a-z])chat\.(txt|vtt)$", low))


def kind_of_download(name):
    """Which folder of the locked store a Zoom download belongs in, or None."""
    low = name.lower()
    if is_chat(name):
        return "chat"
    if low.endswith(".vtt"):
        return "raw"
    if low.endswith(VIDEO_EXT):
        return "recordings"
    if low.endswith(RECORDING_EXT):
        return "audio"
    return None


def site_owner(folder):
    """The id of the project a site folder was built for, '' where the marker does not
    say (a site built before 1.0.0), or None where the folder is not a Qualcite site."""
    try:
        d = read_json(os.path.join(folder, SITE_MARKER))
    except (OSError, ValueError):
        return None
    return str(d.get("project") or "") if isinstance(d, dict) else None


def _foreign(folder):
    """True if the folder holds files and is not a site Qualcite built."""
    try:
        return bool(os.listdir(folder)) and site_owner(folder) is None
    except OSError:
        return False


def site_place(locked):
    """Where a project's site is written: the folder 'web' in its locked store."""
    return os.path.join(locked, SITE_NAME) if locked else ""


def check_site_place(project, folder, locked="", onedrive_root=""):
    """Since 2.0.0 a site shows the words as they were spoken, with real names
    (docs/DESIGN-history.md section 15). So it is written in one place only: the folder
    'web' in the project's locked store. Never the project folder, and never a
    folder of the researcher's choosing."""
    if not locked:
        raise ModelError("Qualcite does not know where this project's locked store is on this computer, or the "
                         "folder is not there. The site holds real names and is written in the locked store, so "
                         "it cannot be built until the store is confirmed (Settings).")
    root = project.root
    if canon(folder) == canon(root) or inside(folder, root) or inside(root, folder):
        raise ModelError("The site cannot be written into the project folder. It holds real names, and the "
                         "project folder holds anonymised material only.")
    if canon(folder) != canon(site_place(locked)):
        raise ModelError("The site holds real names, so it is written in the project's locked store, in the "
                         "folder '%s', and nowhere else." % SITE_NAME)
    owner = site_owner(folder)
    if owner and owner != project.id:
        raise ModelError("That folder holds the site of another project.")
    if _foreign(folder):
        raise ModelError("The folder '%s' in the locked store holds files that Qualcite did not put there. Building "
                         "a site replaces everything in its folder, so move them out first." % SITE_NAME)


class Machine:
    """config/projects.json: the OneDrive folder and, for each project opened on this
    computer, its root and its locked store. Never shared and never in version control.

    Qualcite 0.6.2 kept a plain list of project folders under the same file name. Such
    a list is not read: it is moved, unopened, to config/archive/ the first time this
    file is written."""

    def __init__(self, path=None):
        self.path = path or MACHINE_FILE
        self.d = {"format": 1, "onedrive_root": "", "projects": {}}
        d = self._read(self.path)
        self.old_list = d is None and os.path.isfile(self.path)      # a 0.6.2 list, or something unreadable
        if d is not None:
            self.d.update(d)

    @staticmethod
    def _read(path):
        try:
            d = read_json(path)
        except (OSError, ValueError):
            return None
        return d if isinstance(d, dict) and isinstance(d.get("projects"), dict) else None

    def _archive(self, path, label):
        folder = os.path.join(os.path.dirname(self.path), "archive")
        os.makedirs(folder, exist_ok=True)
        base = "%s_%s" % (datetime.date.today().isoformat(), label)
        dest, n = os.path.join(folder, base + ".json"), 1
        while os.path.exists(dest):
            n += 1
            dest = os.path.join(folder, "%s-%d.json" % (base, n))
        os.replace(path, dest)

    def save(self):
        if self.old_list and os.path.isfile(self.path):
            self._archive(self.path, "projects-0.6.2")
        self.old_list = False
        write_json(self.path, self.d)

    def onedrive_root(self, env=None):
        """The OneDrive folder confirmed on this computer, else the one Windows reports."""
        r = self.d.get("onedrive_root")
        if r and os.path.isdir(r):
            return r
        found = onedrive_roots(env)
        return found[0] if found else ""

    def set_onedrive_root(self, path):
        if not os.path.isdir(path):
            raise ModelError("That OneDrive folder was not found on this computer.")
        self.d["onedrive_root"] = os.path.abspath(path)
        self.save()

    def register(self, project, locked):
        e = self.d["projects"].get(project.id) or {}
        self.d["projects"][project.id] = {"name": project.name, "root": os.path.abspath(project.root),
                                          "locked": os.path.abspath(locked) if locked else "",
                                          "site": e.get("site") or ""}
        self.save()

    def open(self, project):
        """Note a project opened on this computer. What is already known about its
        locked store is kept; a project that is new here has none until it is confirmed."""
        e = self.d["projects"].get(project.id) or {}
        self.d["projects"][project.id] = {"name": project.name, "root": os.path.abspath(project.root),
                                          "locked": e.get("locked") or "", "site": e.get("site") or ""}
        self.save()

    def root_of(self, project_id):
        return (self.d["projects"].get(project_id) or {}).get("root") or ""

    # -- how the Workflow page shows where things stand (3.6.3) -------------
    # A display preference of this computer, for every project: it holds nothing of a
    # study, so it is kept here and never in a project folder. 'words' (the Now line and
    # the run's bar, as Qualcite came), 'factory' (the factory picture) or 'both'. Since 6.1.1
    # a computer where nothing has been chosen shows 'both' (Adam: each new install).
    DISPLAYS = ("words", "factory", "both")     # both: words and bars on the left, the picture on the right (3.6.8)

    DISPLAY_DEFAULT = "both"

    def display(self):
        v = self.d.get("workflow_display")
        return v if v in self.DISPLAYS else self.DISPLAY_DEFAULT

    def set_display(self, value):
        if value not in self.DISPLAYS:
            raise ModelError("Choose words, factory or both.")
        self.d["workflow_display"] = value
        self.save()

    # -- where Gatehouse keeps its settings and key on this computer (4.2.0) --
    # Empty: the usual folder (O:\Qualcite-gatehouse on Windows). Gatehouse itself reads and
    # writes there; the main program only remembers the folder and names it when it runs
    # Gatehouse. It is never a folder of Qualcite's, of a project, or of a locked store.
    def gatehouse_place(self):
        v = self.d.get("gatehouse_settings")
        return v if isinstance(v, str) else ""

    def set_gatehouse_place(self, folder):
        folder = str(folder or "").strip().strip('"').strip()
        if not folder:
            self.d.pop("gatehouse_settings", None)
            self.save()
            return ""
        if not os.path.isabs(folder):
            raise ModelError("Give the whole path of the folder, from the drive letter.")
        folder = os.path.abspath(folder)
        if not os.path.isdir(os.path.dirname(folder)):
            raise ModelError("The folder that would hold it is not there: %s. Choose a folder in a place "
                             "that exists." % os.path.dirname(folder))
        if os.path.exists(folder) and not os.path.isdir(folder):
            raise ModelError("That is a file, not a folder.")
        keep_out = [(PROGRAM, "Qualcite's own folder")]
        for e in (self.d.get("projects") or {}).values():
            if e.get("root"):
                keep_out.append((e["root"], "a project folder"))
            if e.get("locked"):
                keep_out.append((e["locked"], "a locked store"))
        for place, what in keep_out:
            if inside(folder, place) or inside(place, folder):
                raise ModelError("Gatehouse's settings and key cannot be kept in %s, nor in a folder that "
                                 "holds one. Choose another folder." % what)
        if LOCKED_PARENT.lower() in [part.lower() for part in re.split(r"[\\/]+", folder)]:
            raise ModelError("Gatehouse's settings and key cannot be kept inside %s. Choose another "
                             "folder." % LOCKED_PARENT)
        self.d["gatehouse_settings"] = folder
        self.save()
        return folder

    def suggested_locked(self, project):
        """Where this project's locked store would normally be on this computer."""
        od = self.onedrive_root()
        return locked_path(od, project.name) if od else ""

    # -- the site's folder (docs/DESIGN-history.md section 15) ---------------------
    def site_for(self, project):
        """Where this project's site is written on this computer: 'web' in its locked
        store. '' where the locked store is not known here."""
        return site_place(self.locked_for(project))

    def earlier_sites(self, project):
        """Sites Qualcite 1 built for this project outside the locked store: beside the
        project folder, or where the researcher chose. They hold anonymised text and
        are no longer written; they are reported and left alone."""
        root = os.path.abspath(project.root)
        e = self.d["projects"].get(project.id) or {}
        seen, out = set(), []
        for folder in (e.get("site") or "", os.path.join(os.path.dirname(root), SITE_NAME),
                       os.path.join(os.path.dirname(root), "%s-%s" % (os.path.basename(root), SITE_NAME)),
                       os.path.join(root, "site")):
            if folder and canon(folder) not in seen and site_owner(folder) in ("", project.id) \
                    and canon(folder) != canon(self.site_for(project) or "-"):
                seen.add(canon(folder))
                out.append(folder)
        return out

    def forget(self, project_id):
        if self.d["projects"].pop(project_id, None) is not None:
            self.save()

    def listing(self):
        out = []
        for pid, e in sorted(self.d["projects"].items(), key=lambda kv: kv[1].get("name", "").lower()):
            out.append({"id": pid, "name": e.get("name", ""), "root": e.get("root", ""),
                        "found": os.path.isfile(os.path.join(e.get("root", ""), PROJECT_FILE)),
                        "locked_known": bool(e.get("locked")) and os.path.isdir(e.get("locked", ""))})
        return out

    def locked_for(self, project):
        """The project's locked store on this computer, or '' if it is not known or
        not there. Without it the project can be read, coded and searched; only
        Prepare and playback need it."""
        e = self.d["projects"].get(project.id) or {}
        locked = e.get("locked") or ""
        return locked if locked and os.path.isdir(locked) else ""

    def confirm_locked(self, project, locked):
        """On a second computer: the researcher points at the project's locked store once."""
        check_places(project.root, locked, self.onedrive_root() or os.path.dirname(os.path.dirname(locked)))
        if not os.path.isdir(locked):
            raise ModelError("That folder was not found. If it is on OneDrive, wait for it to appear here.")
        check_store(locked, project, claim=False)
        self.register(project, locked)


def check_store(locked, project, claim):
    """A locked store belongs to one project. With claim, an unmarked store is marked as
    this project's; without, the mark must already be this project's."""
    mark = os.path.join(locked, STORE_FILE)
    if os.path.isfile(mark):
        try:
            owner = read_json(mark).get("project_id")
        except (OSError, ValueError):
            owner = None
        if owner != project.id:
            raise ModelError("That locked store belongs to a different Qualcite project. "
                             "Each project has a locked store of its own.")
        return
    if not claim:
        raise ModelError("That folder is not the locked store of this project.")
    write_json(mark, {"app": "Qualcite", "project_id": project.id, "project": project.name, "marked": now(),
                      "_about": "IDENTIFIABLE material is kept in this folder. Never share it and never "
                                "connect it, or any folder above it, to an AI."})


# --------------------------------------------------------------------------
# The project: one file in the root, anonymised material only
# --------------------------------------------------------------------------
class Project:
    def __init__(self, root):
        self.root = os.path.abspath(os.path.expanduser(str(root).strip().strip('"')))
        self.file = os.path.join(self.root, PROJECT_FILE)
        if not os.path.isfile(self.file):
            if is_old_project(self.root):
                raise ModelError("This folder is a project made by Qualcite 0.6.2 or earlier, which this version "
                                 "does not open. Nothing in it has been changed. To bring the study forward, "
                                 "start a new project and put its raw Zoom transcripts and recordings in the "
                                 "new project's locked store.")
            raise ModelError("There is no Qualcite project in that folder.")
        self.d = read_json(self.file)
        if self.d.get("app") != "Qualcite" or int(self.d.get("format", 0)) > FORMAT:
            raise ModelError("That project was made by a newer version of Qualcite. Update Qualcite to open it.")
        for key, empty in (("groups", []), ("sources", []), ("codebook", []), ("codings", []), ("settings", {})):
            self.d.setdefault(key, empty)
        check_sources(self.d)                            # 6.4.0: nothing in it may name a place outside the folder

    id = property(lambda self: self.d["id"])
    name = property(lambda self: self.d["name"])
    groups = property(lambda self: self.d["groups"])
    sources = property(lambda self: self.d["sources"])

    def path(self, *parts):
        """The path of something in the project folder. Since 6.4.0 refused (Tampered) where
        a link has been put on the way to it: own_path."""
        return own_path(self.root, *parts)

    def save(self):
        self.d["saved"] = now()
        write_json(self.file, self.d)

    def group_codes(self):
        return [g["code"] for g in self.groups]

    def set_groups(self, groups):
        groups = clean_groups(groups)
        codes = {g["code"] for g in groups}
        used = sorted({s["group"] for s in self.sources if s.get("group")} - codes)
        if used:
            raise ModelError("%d group(s) still have interviews in them and cannot be removed: %s."
                             % (len(used), ", ".join(used)))
        self.d["groups"] = groups
        self.save()

    def ungrouped(self):
        """Sources with no group, when the project has groups. Qualcite reports them; it never assigns one."""
        return [s for s in self.sources if not s.get("group")] if self.groups else []

    def unidentified(self):
        """Sources whose participant the anonymiser could not identify: no speaker label in
        the transcript is a name on the Participants sheet, so there is no pseudonym and no
        group to take from it. Filling in the Group column does not help these."""
        return [s for s in self.sources if not s.get("pseudonym") and not s.get("missing")]

    def sync_sources(self, record):
        """Bring the list of sources into line with the anonymised transcripts just
        written. `record` is what anonymise_vtt.py wrote with --sources-out: for each
        file its group, pseudonym and number of cues. A source whose file was renamed
        because its group changed keeps its id, so its codings stay with it."""
        codes = set(self.group_codes())
        counts = {"added": 0, "updated": 0, "renamed": 0, "missing": 0}
        by_file = {s["file"]: s for s in self.sources}
        gone = [s for s in self.sources if s["file"] not in record]
        for fname in sorted(record):
            rec = record[fname]
            group = rec.get("group") if rec.get("group") in codes else None
            s = by_file.get(fname)
            if s is None:
                s = next((x for x in gone if rec.get("was") and x["file"] == rec.get("was")), None) or \
                    next((x for x in gone if x.get("pseudonym") and x.get("pseudonym") == rec.get("pseudonym")), None)
                if s is not None:
                    gone.remove(s)
                    counts["renamed"] += 1
                else:
                    s = {"id": uuid.uuid4().hex[:12], "added": now()}
                    self.d["sources"].append(s)
                    counts["added"] += 1
            elif (s.get("group"), s.get("cues")) != (group, rec.get("cues")):
                counts["updated"] += 1
            s.update({"file": fname, "name": fname[:-len("_anon.vtt")] if fname.endswith("_anon.vtt") else fname,
                      "group": group, "pseudonym": rec.get("pseudonym"), "cues": rec.get("cues")})
            s.pop("missing", None)
        for s in gone:
            s["missing"] = True               # kept, with its codings, until the researcher removes it
            counts["missing"] += 1
        self.d["sources"].sort(key=lambda s: [int(x) if x.isdigit() else x for x in
                                             re.split(r"(\d+)", s["name"].lower())])   # P2 before P10 (text.natural)
        self.save()
        return counts

    def summary(self):
        """Counts only: safe to print anywhere."""
        by_group = {}
        for s in self.sources:
            if not s.get("missing"):
                by_group[s.get("group") or ""] = by_group.get(s.get("group") or "", 0) + 1
        return {"sources": sum(by_group.values()), "by_group": by_group, "groups": len(self.groups),
                "no_group": len([s for s in self.ungrouped() if not s.get("missing")]),
                "not_identified": len(self.unidentified()),
                "codes": len(self.d["codebook"]), "codings": len(self.d["codings"])}


def create_project(root, name, groups=None, machine=None, onedrive_root=None):
    """Set up a new project: the root with its folders and project file, and the locked
    store on OneDrive. Returns (project, locked store)."""
    machine = machine or Machine()
    root = os.path.abspath(os.path.expanduser(str(root).strip().strip('"')))
    name = " ".join(str(name or "").split())
    onedrive_root = onedrive_root or machine.onedrive_root()
    locked = locked_path(onedrive_root or "", name)
    check_places(root, locked, onedrive_root)
    if os.path.isfile(os.path.join(root, PROJECT_FILE)):
        raise ModelError("There is already a Qualcite project in that folder.")
    if is_old_project(root):
        raise ModelError("That folder holds a project made by Qualcite 0.6.2 or earlier. Choose a new, "
                         "empty folder for the new project; the old one is left as it is.")
    if inside(root, PROGRAM) and not inside(root, os.path.join(PROGRAM, "scratch")):
        raise ModelError("Keep the project with the research data, not inside the Qualcite program folder.")
    if os.path.isdir(root):
        found = find_identifiable(root)
        if found:
            raise ModelError("That folder holds files that must not be in a project folder (%s). Move them "
                             "to the locked store first; a project folder holds anonymised material only."
                             % ", ".join("%d %s" % (n, k) for k, n in sorted(found.items())))
    groups = clean_groups(groups)
    for d in ROOT_DIRS:
        os.makedirs(os.path.join(root, d), exist_ok=True)
    data = {"app": "Qualcite", "format": FORMAT, "id": uuid.uuid4().hex[:12], "name": name, "created": now(),
            "groups": groups, "sources": [], "codebook": [], "codings": [], "settings": {}}
    write_json(os.path.join(root, PROJECT_FILE), data)
    project = Project(root)
    for d in LOCKED_DIRS:
        os.makedirs(os.path.join(locked, d), exist_ok=True)
    try:
        check_store(locked, project, claim=True)
    except ModelError:
        os.remove(project.file)               # do not leave a project that has no store
        raise
    if canon(machine.onedrive_root()) != canon(onedrive_root):
        machine.d["onedrive_root"] = os.path.abspath(onedrive_root)
    machine.register(project, locked)
    return project, locked


# --------------------------------------------------------------------------
# Backups of the table: thinned, never deleted (Adam, 2026-12-09)
# --------------------------------------------------------------------------
BACKUP_NAME = re.compile(r"^(.+)\.(\d{8})-(\d{6})\.xlsx$")
KEEP_ALL_DAYS, KEEP_DAILY_DAYS = 7, 90


def thin_backups(locked, today=None):
    """Every change to the table leaves a copy in <locked>/backups (1,595 on one study).
    Kept there: every backup of the last 7 days; before that the last of each day; beyond
    90 days the last of each month. The rest are MOVED to backups/archive, never deleted.
    A copy kept by 'codes-undo' (before-undo) is not a dated backup and stays. Counts only."""
    folder = os.path.join(locked, "backups")
    counts = {"backups kept": 0, "backups moved to the archive": 0, "could not be moved": 0}
    if not os.path.isdir(folder):
        return counts
    today = today or datetime.date.today()
    last = {}                                      # (workbook, day or month) -> the newest name in it
    names = []
    for name in sorted(os.listdir(folder)):
        m = BACKUP_NAME.match(name)
        if not m or not os.path.isfile(os.path.join(folder, name)) or ".before-undo-" in name:
            continue
        try:
            day = datetime.datetime.strptime(m.group(2), "%Y%m%d").date()
        except ValueError:
            continue
        age = (today - day).days
        slot = None if age <= KEEP_ALL_DAYS else (m.group(1), m.group(2) if age <= KEEP_DAILY_DAYS else m.group(2)[:6])
        names.append((name, slot))
        if slot:
            last[slot] = name                      # sorted by name, so by time: the last one stands
    for name, slot in names:
        if slot is None or last[slot] == name:
            counts["backups kept"] += 1
            continue
        dest = os.path.join(folder, "archive", name)
        try:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if os.path.exists(dest):
                raise OSError("one of that name is already archived")
            os.replace(os.path.join(folder, name), dest)
            counts["backups moved to the archive"] += 1
        except OSError:
            counts["could not be moved"] += 1
    return counts


# --------------------------------------------------------------------------
# A study brought forward: a new project from an older project's locked store
# (docs/DESIGN-history.md sections 6 and 16, "Governance built again")
# --------------------------------------------------------------------------
CARRY_COPY_DIRS = ("raw", "chat", "draft")         # draft: what the model read, and the rows rejected or removed
CARRY_COPY_FILES = (TABLE_NAME, REVIEW_NAME, os.path.join("audit", DECISIONS_NAME),
                    os.path.join("edits", "_kept-words.json"))
CARRY_MOVE_DIRS = ("recordings", "audio")
CARRY_SKIP = ("rows-to-add.json",)


def carry(prep, old, move_recordings=True):
    """Bring what the researcher gave and decided from an older project's locked store into
    this project's new one. COPIED: the raw transcripts, the chat files, the Anonymisation
    Table, the review workbook (it alone holds 'ignore'), the folder draft (what the model
    read, and which of its rows were rejected or removed), the record of the second look,
    the words kept in corrections. MOVED (or copied): recordings and audio. NOT brought:
    everything Qualcite makes again (audit, restore, normalised, tidied, twin, run, edits,
    web, nvivo, backups, the inbox). Nothing in the new store is ever replaced, and the old
    store loses nothing but the recordings that were moved. Counts only."""
    import shutil
    old = os.path.abspath(os.path.expanduser(str(old).strip().strip('"')))
    new = prep.locked
    if not os.path.isdir(old):
        raise ModelError("That folder was not found. If it is on OneDrive, wait for it to appear here.")
    if not os.path.isfile(os.path.join(old, STORE_FILE)):
        raise ModelError("That folder is not a locked store made by Qualcite.")
    if inside(old, new) or inside(new, old) or inside(old, prep.p.root) or inside(prep.p.root, old):
        raise ModelError("The older locked store must be a different folder from this project's own locked "
                         "store and from the project folder.")
    if os.path.isfile(prep.table) or prep.n_raw():
        raise ModelError("This project's locked store already has a table or raw transcripts. A study is "
                         "brought forward into a new project only, so that nothing is replaced.")
    counts = {}

    def put(label, src, dest, move=False):
        base = os.path.basename(src)
        if base.lower() == "desktop.ini" or base.startswith("~$") or base in CARRY_SKIP or base.endswith(".tmp"):
            return
        if os.path.exists(dest):
            counts["left where they were: one of that name is already there"] = \
                counts.get("left where they were: one of that name is already there", 0) + 1
            return
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        try:
            if move:
                shutil.move(src, dest)
            else:
                shutil.copy2(src, dest)
                if os.path.getsize(src) != os.path.getsize(dest):
                    raise OSError("not the same size")
            counts[label] = counts.get(label, 0) + 1
        except OSError:
            counts["could not be brought"] = counts.get("could not be brought", 0) + 1

    for name in CARRY_COPY_FILES:
        if os.path.isfile(os.path.join(old, name)):
            put({TABLE_NAME: "table copied", REVIEW_NAME: "review workbook copied"}.get(name, "records of decisions copied"),
                os.path.join(old, name), os.path.join(new, name))
    for sub in CARRY_COPY_DIRS:
        for d, _dirs, files in os.walk(os.path.join(old, sub)):
            for f in sorted(files):
                src = os.path.join(d, f)
                put({"raw": "raw transcripts copied", "chat": "chat files copied"}.get(sub, "files of the model's reading copied"),
                    src, os.path.join(new, os.path.relpath(src, old)))
    for sub in CARRY_MOVE_DIRS:
        for f in (sorted(os.listdir(os.path.join(old, sub))) if os.path.isdir(os.path.join(old, sub)) else []):
            src = os.path.join(old, sub, f)
            if os.path.isfile(src):
                put("%s %s" % ("recordings" if sub == "recordings" else "audio files", "moved" if move_recordings else "copied"),
                    src, os.path.join(new, sub, f), move=move_recordings)
    inbox = os.path.join(old, "inbox")
    waiting = len([f for f in os.listdir(inbox) if f.lower() != "desktop.ini"]) if os.path.isdir(inbox) else 0
    if waiting:
        counts["files still in the older store's inbox (not brought)"] = waiting
    ok = not counts.get("could not be brought")
    result = {"step": "carry", "ok": ok, "counts": counts}
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    write_json(prep.p.path("records", "%s_carry.json" % stamp), dict(result, when=now()))
    return result


# --------------------------------------------------------------------------
# Prepare: the pipeline, run between the two places
# --------------------------------------------------------------------------
class Prepare:
    """Scan, build and apply for one project. Identifiable files are read from, and
    written to, the locked store only; anonymised transcripts are written to the root.
    The record of each run kept in the root holds numbers and nothing else."""

    def __init__(self, project, machine=None):
        self.p = project
        self.machine = machine or Machine()
        self.locked = self.machine.locked_for(project)
        if not self.locked:
            raise ModelError("Qualcite does not know where this project's locked store is on this computer, "
                             "or the folder is not there. Preparing transcripts needs it. Reading, coding and "
                             "searching do not.")
        check_places(project.root, self.locked, os.path.dirname(os.path.dirname(self.locked)))
        check_store(self.locked, project, claim=False)
        j = os.path.join
        for d in LOCKED_DIRS:                        # a store made before 1.0.0 gains inbox, audio and chat
            os.makedirs(j(self.locked, d), exist_ok=True)
        self.raw, self.audit = j(self.locked, "raw"), j(self.locked, "audit")
        self.table, self.review = j(self.locked, TABLE_NAME), j(self.locked, REVIEW_NAME)
        self.anon = project.path("anonymised")
        self.candidates = project.path("work", "review", "candidates.md")
        self.sources_file = project.path("records", "sources.json")

    def guard(self):
        found = find_identifiable(self.p.root)
        if found:
            raise ModelError("Stopped: the project folder holds files that belong in the locked store (%s). "
                             "Move them there and try again. The project folder holds anonymised material only."
                             % ", ".join("%d %s" % (n, k) for k, n in sorted(found.items())))

    def n_raw(self):
        return len([f for f in os.listdir(self.raw) if f.lower().endswith(".vtt")
                    and not f.lower().endswith("_anon.vtt") and not is_chat(f)]) if os.path.isdir(self.raw) else 0

    # -- the inbox: new downloads, filed by kind (docs/DESIGN-history.md section 14) ----
    def _files(self, sub):
        d = os.path.join(self.locked, sub)
        return sorted(f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))) if os.path.isdir(d) else []

    def misplaced(self):
        """[(folder it is in, file, folder it belongs in)]: a chat among the transcripts,
        an audio-only file among the video recordings."""
        out = [("raw", f, "chat") for f in self._files("raw") if is_chat(f)]
        out += [("recordings", f, "audio") for f in self._files("recordings")
                if kind_of_download(f) == "audio"]
        return out

    def no_chat_in_raw(self):
        n = len([1 for f in self._files("raw") if is_chat(f)])
        if n:
            raise ModelError("Stopped: %d Zoom chat file%s in the raw folder. A chat ends in .vtt as a transcript "
                             "does, and would be read as an interview. Click Sort the inbox, which moves chat "
                             "files to the chat folder, and try again." % (n, " is" if n == 1 else "s are"))

    # -- files put into the inbox from the page (3.1.0) ----------------------
    INCOMING = ".incoming"                             # inside the inbox: a file is written here, then moved in whole
    RESERVED = ("con", "prn", "aux", "nul") + tuple("com%d" % i for i in range(1, 10)) + \
        tuple("lpt%d" % i for i in range(1, 10))

    def inbox_why_not(self, name):
        """'' if a file of this name may be put into the inbox from the page, or why not, in
        plain words. Only the name is looked at, and only the names of files in the store."""
        name = name if isinstance(name, str) else ""
        if (not name or name != name.strip() or len(name) > 200 or name in (".", "..") or name.startswith((".", "~$"))
                or name.endswith(".") or re.search(r'[\\/:*?"<>|\x00-\x1f]', name)
                or os.path.basename(name) != name or ntpath.basename(name) != name
                or os.path.splitext(name)[0].lower() in self.RESERVED or name.lower() == "desktop.ini"):
            return "Its name cannot be used for a file in the store."
        kind = kind_of_download(name)
        if not kind:
            return "Not a Zoom transcript (.vtt), recording or chat file."
        if os.path.exists(os.path.join(self.locked, "inbox", name)):
            return "A file of that name is already in the inbox."
        if os.path.exists(os.path.join(self.locked, kind, name)):
            return "A file of that name is already in the store (in '%s')." % kind
        return ""

    def inbox_offer(self, names):
        """For each name offered: may it be put into the inbox? [{ok, why}], in the order given."""
        seen, out = set(), []
        for name in list(names or [])[:500]:
            why = self.inbox_why_not(name)
            if not why and str(name).lower() in seen:
                why = "Two of the files chosen have this name."
            seen.add(str(name).lower())
            out.append({"ok": not why, "why": why})
        return out

    def inbox_take(self, name, stream, size):
        """Write `size` bytes from `stream` into the inbox as `name`: under another name first,
        in a folder of its own, and moved into place only when every byte has arrived, so a
        copy that is cut short leaves nothing in the inbox. Never replaces a file. Returns
        numbers only."""
        why = self.inbox_why_not(name)
        if why:
            raise ModelError(why)
        if size <= 0:
            raise ModelError("That file is empty.")
        inbox = os.path.join(self.locked, "inbox")
        hold = os.path.join(inbox, self.INCOMING)
        os.makedirs(hold, exist_ok=True)
        tmp = os.path.join(hold, "%s.%s" % (uuid.uuid4().hex, "part"))
        got = 0
        try:
            with open(tmp, "wb") as f:
                while got < size:
                    block = stream.read(min(1 << 20, size - got))
                    if not block:
                        break
                    f.write(block)
                    got += len(block)
            if got != size:
                raise ModelError("The file did not arrive whole, so nothing was kept. Try it again.")
            target = os.path.join(inbox, name)
            if os.path.exists(target):
                raise ModelError("A file of that name is already in the inbox.")
            os.rename(tmp, target)
        finally:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
                os.rmdir(hold)                         # goes when it is empty; left when another copy is under way
            except OSError:
                pass
        return {"ok": True, "bytes": got}

    def sort(self):
        """File what is in the inbox by kind, and put right anything in the wrong folder.
        A file is moved, never copied and never replaced: where one of the same name is
        already stored, the newcomer stays in the inbox. Counts only."""
        import shutil
        counts = {"transcripts to raw": 0, "video to recordings": 0, "audio to audio": 0, "chat to chat": 0,
                  "left in the inbox: not a Zoom transcript, recording or chat": 0,
                  "left in the inbox: one of that name is already stored": 0, "could not be moved": 0}
        label = {"raw": "transcripts to raw", "recordings": "video to recordings", "audio": "audio to audio",
                 "chat": "chat to chat"}
        moves = [("inbox", f, kind_of_download(f)) for f in self._files("inbox")] + self.misplaced()
        for src, name, dest in moves:
            if name.lower() == "desktop.ini" or name.startswith("~$"):
                continue
            if not dest:
                counts["left in the inbox: not a Zoom transcript, recording or chat"] += 1
                continue
            target = os.path.join(self.locked, dest, name)
            if os.path.exists(target):
                counts["left in the inbox: one of that name is already stored"] += 1
                continue
            try:
                shutil.move(os.path.join(self.locked, src, name), target)
                counts[label[dest]] += 1
            except OSError:
                counts["could not be moved"] += 1
        ok = not counts["could not be moved"]
        out = "" if ok else ("Some files could not be moved. Another program may have them open, or OneDrive may "
                             "be busy with them. Try again in a moment.")
        return {"ok": ok, "counts": {k: v for k, v in counts.items() if v or k in label.values()}, "out": out}

    def n_not_anonymised(self):
        """How many raw transcripts in the locked store have no anonymised transcript in
        the project folder. Only file names are read there, and only a number comes back."""
        if not os.path.isdir(self.raw):
            return 0
        raws = [f.lower() for f in os.listdir(self.raw) if f.lower().endswith(".vtt")
                and not f.lower().endswith("_anon.vtt")]
        have = {f.lower() for f in os.listdir(self.anon) if f.lower().endswith("_anon.vtt")} \
            if os.path.isdir(self.anon) else set()
        try:
            manifest = read_json(os.path.join(self.audit, "manifest.json"))
        except (OSError, ValueError):
            manifest = {}
        made = set()
        for name, info in (manifest.items() if isinstance(manifest, dict) else ()):
            if name.lower() in have and isinstance(info, dict) and info.get("raw"):
                made.add(os.path.basename(str(info["raw"]).replace("\\", "/")).lower())
        return len([f for f in raws if f not in made])

    def groups_arg(self):
        return ["--groups", ",".join(self.p.group_codes())] if self.p.groups else []

    def _run_told(self, cmd, env, each, limit=1800):
        """The script run as run() runs it, with `each(i, n)` told as it goes: the script prints
        a line that starts [i/n] as it finishes each transcript (3.1.0, for the bar of the run).
        Numbers only are passed on. Returns (what it printed, its exit code)."""
        env = dict(env, PYTHONUNBUFFERED="1")          # so that each line arrives as it is printed
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.Popen(cmd, cwd=self.locked, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1,
                                env=env, creationflags=flags)
        late, errs, lines = [], [], []

        def too_long():
            late.append(1)
            try:
                proc.kill()
            except OSError:
                pass
        timer = threading.Timer(limit, too_long)
        timer.daemon = True
        reader = threading.Thread(target=lambda: errs.append(proc.stderr.read()), daemon=True)
        timer.start()
        reader.start()
        try:
            for line in proc.stdout:
                lines.append(line)
                m = re.match(r"\[(\d+)/(\d+)\]", line)
                if m:
                    i, n = int(m.group(1)), int(m.group(2))
                    if 0 < i < n:                      # i are finished: the next one is in hand
                        try:
                            each(i, n)
                        except Exception:              # the bar must never stop the step
                            pass
            code = proc.wait()
            reader.join(10)
        finally:
            timer.cancel()
            for pipe in (proc.stdout, proc.stderr):
                try:
                    pipe.close()
                except OSError:
                    pass
        if late:
            raise subprocess.TimeoutExpired(cmd, limit)
        err = "".join(errs)
        return ("".join(lines) + ("\n" + err if err.strip() else "")).strip(), code

    def run(self, step, script, args, counts_from, each=None):
        self.guard()
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        cmd = [sys.executable, "-B", os.path.join(PIPE, script)] + args
        try:
            if each:
                out, code = self._run_told(cmd, env, each)
            else:
                r = subprocess.run(cmd, cwd=self.locked, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=1800, env=env)
                out, code = ((r.stdout or "") + ("\n" + r.stderr if (r.stderr or "").strip() else "")).strip(), r.returncode
        except subprocess.TimeoutExpired:
            out, code = "This step took more than 30 minutes and was stopped.", -1
        counts = counts_from(out) if code in (0, 2) else {}
        result = {"step": step, "ok": code == 0, "counts": counts}
        # what crosses back into the root: numbers only (docs/DESIGN-history.md section 2.3)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        write_json(self.p.path("records", "%s_%s.json" % (stamp, step)), dict(result, when=now()))
        return dict(result, out=out)          # `out` is for the researcher's screen; it names the locked store

    @staticmethod
    def _numbers(patterns):
        def parse(out):
            counts = {}
            for label, rx in patterns:
                m = re.search(rx, out, re.M)
                if m:
                    counts[label] = int(m.group(1))
            return counts
        return parse

    @staticmethod
    def _build_counts(out):
        counts = {}
        for m in re.finditer(r"^  ([a-z][a-z ()'-]{2,60}?)\s+(\d+)\s*$", out, re.M):
            counts[m.group(1).strip()] = int(m.group(2))
        return counts

    def scan(self):
        self.no_chat_in_raw()
        if not self.n_raw():
            raise ModelError("There are no Zoom .vtt transcripts in the locked store's 'raw' folder yet.")
        return self.run("scan", "anon_table.py", ["scan", self.raw, "--table", self.table, "--review", self.review]
                        + self.groups_arg(), self._numbers([
                            ("transcripts", r"^Scanned (\d+) transcript"),
                            ("speaker labels", r"transcript\(s\): (\d+) speaker labels"),
                            ("candidate identifiers", r"(\d+) candidate identifiers"),
                            ("candidates still to decide", r"\((\d+) still to decide\)"),
                            ("speaker labels still to decide", r"^Speaker labels still to decide: (\d+)")]))

    def build(self):
        r = self.run("build", "anon_table.py", ["build", "--table", self.table, "--review", self.review]
                     + self.groups_arg(), self._build_counts)
        thin_backups(self.locked)                  # older backups of the table go to backups/archive
        return r

    def codes(self, undo=False):
        """Give every participant a code in place of a pseudonym, once, in a table made before
        2.9.11 (anon_table.py codes). Step 3 then renames the anonymised transcripts. With
        undo, the newest backup of the table is put back."""
        if not os.path.isfile(self.table):
            raise ModelError("There is no Anonymisation Table yet.")
        if undo:
            return self.run("codes-undo", "anon_table.py", ["codes", "--table", self.table, "--undo"],
                            self._numbers([("table put back from its newest backup", r"^Table put back from its newest backup: (\d+)"),
                                           ("backups of the table kept", r"^Backups of the table kept: (\d+)"),
                                           ("participant codes in the table now", r"^Participant codes in the table now: (\d+)")]))
        return self.run("codes", "anon_table.py", ["codes", "--table", self.table] + self.groups_arg(),
                        self._numbers([("participants given a code", r"^Participant codes: (\d+) given"),
                                       ("rows of the Participants sheet given a code", r"sheet given a code\s+(\d+)"),
                                       ("participants with more than one row", r"with more than one row\s+(\d+)"),
                                       ("participants whose rows have different groups", r"have different groups .*?\)\s+(\d+)"),
                                       ("participants who had a code already", r"had a code already\s+(\d+)"),
                                       ("participants with no group, left as they are", r"with no group \(left as they are\)\s+(\d+)"),
                                       ("substitutions on other sheets changed to the code", r"changed to the code\s+(\d+)")]))

    def check(self):
        return self.run("check", "anon_table.py", ["check", "--table", self.table], self._numbers(
                            [("terms", r"^Table check: (\d+) term"), ("conflicts", r"^Table check: .*?(\d+) conflict"),
                                  ("normal forms whose own row has a different substitution",
                                   r"^Normal forms with a row of their own that has a different substitution: (\d+)")]))

    def add(self, sheet, term, substitution, form="", note="", normal="", source="", only="", reviewed=False):
        """One row into the table. `term` goes in exactly as given: it is the original wording.
        `form` says where the row came from; `note` is kept in a Notes column beside it.
        Since 2.9.1: `normal` is the normal form of the name or term, `source` is where the
        row came from (scan, local model, researcher), and `only` ("file#cue; ...") limits
        the row to those cues. With a normal form the substitution may be empty."""
        return self.run("add", "anon_table.py", ["add", "--table", self.table, "--sheet", sheet, "--term", term,
                                                 "--substitution=" + substitution, "--form", form]
                        + (["--note=" + note] if note else []) + (["--normal=" + normal] if normal else [])
                        + (["--source=" + source] if source else []) + (["--only=" + only] if only else [])
                        + (["--reviewed"] if reviewed else []),
                        lambda out: {"rows added": 1 if out.startswith("Added") else 0})

    def add_many(self, rows):
        """Rows into the table together, each as `add` adds one (anon_table.py add-many), with
        one backup of the table. The list is written to the locked store for the script to
        read and taken away again. Counts only come back."""
        path = os.path.join(self.locked, "draft", "rows-to-add.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False)
        try:
            return self.run("add-many", "anon_table.py", ["add-many", "--table", self.table, "--rows", path],
                            self._numbers([("rows added", r"^Rows added: (\d+)"),
                                           ("rows already there given more cues", r"given more cues: (\d+)"),
                                           ("rows already in the table", r"^Rows already in the table: (\d+)"),
                                           ("rows not added (a clash with the table)", r"^Rows not added .*: (\d+)")]))
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    # -- rows the local model made (docs/DESIGN-history.md section 16). What is read here is for
    #    the researcher's own screen; only numbers go to the project folder.
    def table_object(self):
        return self._pipeline().Table(self.table, self.p.group_codes()) if os.path.isfile(self.table) else None

    def model_rows(self):
        """The rows the local model made that the researcher has not reviewed. IDENTIFIABLE.
        Read again only when the table has changed: the Workflow page asks often."""
        try:
            st = os.stat(self.table)
        except OSError:
            return []
        stamp = (st.st_mtime_ns, st.st_size)
        hit = _MODEL_ROWS.get(self.table)
        if not hit or hit[0] != stamp:
            hit = _MODEL_ROWS[self.table] = (stamp, self.table_object().model_rows())
        return list(hit[1])

    def n_unreviewed(self):
        n = len(self.model_rows())
        self.note_unreviewed(n)
        return n

    def note_unreviewed(self, n):
        """A number for the project folder: how many model-made rows wait for review. The
        export for an outside AI reads it (a twin may not go out while it depends on one)."""
        path = self.p.path("records", UNREVIEWED_NAME)
        try:
            if read_json(path)["counts"][UNREVIEWED_COUNT] == n:
                return
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            pass
        write_json(path, {"step": "unreviewed", "ok": True, "counts": {UNREVIEWED_COUNT: n}, "when": now()})

    def review_row(self, sheet="", term="", everything=False):
        r = self.run("review", "anon_table.py", ["review", "--table", self.table]
                     + (["--all"] if everything else ["--sheet", sheet, "--term", term]),
                     self._numbers([("rows marked as reviewed", r"^Marked as reviewed: (\d+)")]))
        self.n_unreviewed()
        return r

    def remove_row(self, sheet, term):
        r = self.run("remove", "anon_table.py", ["remove", "--table", self.table, "--sheet", sheet, "--term", term],
                     self._numbers([("rows removed", r"^Removed from .*: (\d+) row")]))
        self.n_unreviewed()
        return r

    # -- checks on a suggestion before it is accepted. They read the table and the raw
    #    transcripts here, on this computer, and give back words already in use as
    #    replacements and numbers. Nothing from them is written to the project folder.
    @staticmethod
    def _pipeline():
        if PIPE not in sys.path:
            sys.path.insert(0, PIPE)
        import anon_table
        return anon_table

    def table_words(self):
        """{"pseudonyms": [...], "third": [...], "terms": {...}}: the replacements in the table that are a
        name and not a description in square brackets (so a phrase holding one is not raw
        wording), and the replacements on the Third parties sheet, in lower case."""
        try:
            st = os.stat(self.table)
        except OSError:
            return {"pseudonyms": [], "third": [], "terms": {}}
        stamp = (st.st_mtime_ns, st.st_size)
        hit = _TABLE_WORDS.get(self.table)
        if hit and hit[0] == stamp:
            return hit[1]
        table = self._pipeline().Table(self.table, self.p.group_codes())
        pseudonyms, third = set(), set()
        for e in table.entries:
            repl = " ".join(str(e["repl"] or "").split())
            if not repl or e["kind"] == "retained":
                continue
            if e["sheet"].strip().lower().startswith("third"):
                third.add(repl.casefold())
            if "[" not in repl and len(repl) > 1 and repl.casefold() != e["term"].casefold():
                pseudonyms.add(repl)
        kept, _conflicts, _shared = table.conflicts()
        at = self._pipeline()
        # every term the table holds, as the table compares them, with a fingerprint of its replacement:
        # enough to tell that a phrase is already there with another replacement, without holding either
        terms = {k: at.norm_key(str(e["repl"] or "")) for k, e in kept.items()}
        words = {"pseudonyms": sorted(pseudonyms, key=lambda w: (-len(w), w)), "third": sorted(third), "terms": terms}
        _TABLE_WORDS[self.table] = (stamp, words)
        return words

    def raw_cues(self, files):
        """{file: its cues} for these raw transcripts, each read again only when it has changed.
        Reading and parsing thirty transcripts takes seconds; the Workflow page asks often.
        IDENTIFIABLE: kept in this process and nowhere else."""
        at = self._pipeline()
        out = {}
        for f in files:
            path = os.path.join(self.raw, f)
            try:
                st = os.stat(path)
                stamp = (st.st_mtime_ns, st.st_size)
                hit = _RAW_CUES.get(path)
                if not hit or hit[0] != stamp:
                    hit = _RAW_CUES[path] = (stamp, at.read_vtt(path))
                out[f] = hit[1]
            except (OSError, ValueError):
                continue
        return out

    def raw_counts(self, terms):
        """For each phrase, numbers only: `n`, how many times the table would find it in the
        words spoken in the raw transcripts; `files`, in how many transcripts; `lower`, how
        many times it is there written all in lower case (a sign of an ordinary word)."""
        at = self._pipeline()
        files = sorted(f for f in os.listdir(self.raw) if f.lower().endswith(".vtt")
                       and not f.lower().endswith("_anon.vtt")) if os.path.isdir(self.raw) else []
        sig = []
        for f in files:
            st = os.stat(os.path.join(self.raw, f))
            sig.append((f, st.st_mtime_ns, st.st_size))
        hit = _RAW_COUNTS.get(self.raw)
        if not hit or hit[0] != sig:
            hit = _RAW_COUNTS[self.raw] = (sig, {})
        known = hit[1]
        todo = [t for t in dict.fromkeys(terms) if t and t not in known]
        if todo:
            if "texts" not in hit[1]:                # one text for each transcript, spaces single, kept with the counts
                cues = self.raw_cues(files)
                hit[1]["texts"] = [" ".join(" ".join(c["text"] for c in cues[f]).split()) for f in files if f in cues]
                hit[1]["lowered"] = [t.lower().replace("\u2019", "'") for t in hit[1]["texts"]]
            texts, lowered = hit[1]["texts"], hit[1]["lowered"]
            for term in todo:
                words = term.lower().split()
                # as the table's pattern reads a term: either apostrophe, and a leading "the" may be absent
                plain = " ".join(words[1:] if len(words) > 1 and words[0] == "the" else words).replace("\u2019", "'")
                rx = at.compile_terms([(term, not term[:1].isupper())])
                low = None
                if term != term.lower():
                    low = re.compile(r"(?<![\w@])%s(?![\w@])" % r"\s+".join(re.escape(w) for w in words))
                n = nfiles = nlow = 0
                for text, lw in zip(texts, lowered):
                    if plain not in lw:
                        continue
                    if len(lw) != len(text):             # a letter whose lower case is longer: count the slow way
                        k = len(rx.findall(text))
                        nlow += len(low.findall(text)) if low is not None else 0
                    else:
                        # Look the wording up as plain text first, then put the table's own pattern to each
                        # place with the letter either side of it. Running the pattern over a whole
                        # transcript for every phrase took tens of seconds on a real study.
                        k, at_char = 0, lw.find(plain)
                        while at_char >= 0:
                            piece = text[max(0, at_char - 5):at_char + len(plain) + 1]       # room for "the "
                            k += 1 if rx.search(piece) else 0
                            nlow += 1 if low is not None and low.search(piece) else 0
                            at_char = lw.find(plain, at_char + len(plain))
                    n += k
                    nfiles += 1 if k else 0
                known[term] = {"n": n, "files": nfiles, "lower": nlow, "of": len(texts)}
        return {t: known[t] for t in terms if t in known and t not in ("texts", "lowered")}

    # -- the record of the second look: kept here, in the locked store ------------
    def decisions_file(self):
        return os.path.join(self.audit, DECISIONS_NAME)

    def _decisions_open(self):
        """Open the record to add to it, with its heading if it is new."""
        path = self.decisions_file()
        os.makedirs(self.audit, exist_ok=True)
        new = not os.path.isfile(path) or os.path.getsize(path) == 0
        try:
            f = open(path, "a", encoding="utf-8-sig" if new else "utf-8", newline="")
        except OSError:
            raise ModelError("The record of the second look (%s, in the audit folder of the locked store) could "
                             "not be written. If it is open in Excel, close it and try again. Nothing has been "
                             "changed." % DECISIONS_NAME)
        return f, new

    def can_note_decision(self):
        """Raise, in plain words, if the record cannot be written now. Asked before a row
        goes into the table, so that a decision is never made without its record."""
        f, _new = self._decisions_open()
        f.close()

    def note_decision(self, decision, row, sheet="", substitution="", who=""):
        """Add one line to the record of the second look: a phrase an AI suggested and
        what the researcher decided. The phrase may be a name the table missed, which
        is why the record is kept here and not in the project folder."""
        def cell(v):
            v = " ".join(str(v or "").split())
            return "'" + v if v and v[0] in "=+-@" else v        # a spreadsheet must not read a phrase as a formula
        f, new = self._decisions_open()
        with f:
            w = csv.writer(f, lineterminator="\r\n")
            if new:
                w.writerow(DECISIONS_HEAD)
            w.writerow([now(), decision, cell(row.get("term")), cell(sheet or row.get("sheet")),
                        cell(substitution if decision.startswith(("accepted", "replacement changed"))
                             else row.get("substitution")),
                        cell(row.get("where")), "" if row.get("certain") else "yes", cell(row.get("why")), cell(who)])

    def n_decisions(self):
        """How many decisions the record holds. A number only."""
        try:
            with open(self.decisions_file(), encoding="utf-8-sig", newline="") as f:
                return max(0, sum(1 for _ in csv.reader(f)) - 1)
        except OSError:
            return 0

    def apply(self, each=None):
        self.no_chat_in_raw()
        if not self.n_raw():
            raise ModelError("There are no Zoom .vtt transcripts in the locked store's 'raw' folder yet.")
        if each:
            each(0, self.n_raw())                      # 3.1.0: how far, for the bar of the run; numbers only
        r = self.run("apply", "anonymise_vtt.py",
                     [self.raw, "--table", self.table, "--out", self.anon, "--audit", self.audit,
                      "--name-by-pseudonym", "--sources-out", self.sources_file, "--candidates", self.candidates,
                      "--restore", os.path.join(self.locked, "restore"),
                      "--normalised", os.path.join(self.locked, "normalised")]
                     + self.groups_arg(), self._numbers([
                         ("transcripts written", r"^Written: (\d+) file"),
                         ("transcripts not written", r"^NOT written: (\d+) file"),
                         ("substitutions", r"^Substitutions (\d+)"),
                         ("ambiguous", r"ambiguous (\d+)"),
                         ("possible leftovers", r"possible leftovers (\d+)"),
                         ("renamed", r"^Renamed: (\d+)"),
                         ("interviewee not identified", r"^Interviewee not identified: (\d+)"),
                         (UNREVIEWED_COUNT, r"^Rows made by the local model and not yet reviewed: (\d+)"),
                         ("review candidates", r"^Review candidates \(anonymised text\): (\d+)"),
                         ("wordings set to their normal form", r"^Normal forms written: (\d+)"),
                         ("transcripts with a wording set to its normal form", r"^Normal forms written: \d+, in (\d+)"),
                         ("normal forms whose own row has a different substitution",
                          r"^Normal forms with a row of their own that has a different substitution: (\d+)")]),
                     each=each)
        if r.get("ok"):
            self.note_unreviewed(r["counts"].get(UNREVIEWED_COUNT, 0))
        if os.path.isfile(self.sources_file):
            r["sources"] = self.p.sync_sources(read_json(self.sources_file).get("transcripts", {}))
            r["no_group"] = len([s for s in self.p.ungrouped() if not s.get("missing")])
            r["not_identified"] = len(self.p.unidentified())
        return r

    def status(self):
        """Counts only."""
        recs = len([f for f in os.listdir(os.path.join(self.locked, "recordings"))
                    if f.lower().endswith(RECORDING_EXT)]) if os.path.isdir(os.path.join(self.locked, "recordings")) else 0
        return {"raw transcripts": self.n_raw(), "recordings": recs,
                "inbox": len([f for f in self._files("inbox") if f.lower() != "desktop.ini"]),
                "audio": len([f for f in self._files("audio") if f.lower().endswith(RECORDING_EXT)]),
                "chat": len([f for f in self._files("chat") if f.lower() != "desktop.ini"]),
                "misplaced": len(self.misplaced()),
                "review workbook": os.path.isfile(self.review), "table": os.path.isfile(self.table)}
