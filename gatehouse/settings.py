#!/usr/bin/env python3
"""settings.py - Gatehouse's own settings and the API key (docs/DESIGN-history.md section 18).

TWO FILES, in a folder that is neither in Qualcite's program folder nor in any project
folder:

    settings.json   the provider, the address and the model
    key.txt         the API key, as the researcher typed it on Qualcite's Settings page

Since 3.3.2 the settings and the key are set on Qualcite's Settings page (card Gatehouse:
the outside AI). The main program does not write these files itself: it runs
`gatehouse.py --settings` once for each thing asked, which reads and writes them here,
behind the wall. A running Gatehouse reads the settings again when settings.json changes.

On Windows the folder is  O:\\Qualcite-gatehouse , at the root of OneDrive beside
Qualcite-locked, so that both of Adam's computers use the same settings and key
(Adam, 2026-12-17; until 3.3.2 it was %LOCALAPPDATA%\\Qualcite-gatehouse and OneDrive was
refused). A key kept there is synchronised by OneDrive like any other file. Elsewhere
~/.config/qualcite-gatehouse . (The checks put it somewhere of their own with the
environment variable QUALCITE_GATEHOUSE_SETTINGS.)

Since 4.2.0 (Adam, 2026-12-19) the folder can be another one, chosen on Qualcite's
Settings page for this computer: a computer with no drive O: could not use Gatehouse
at all. The main program names the chosen folder when it runs Gatehouse (--kept-in);
the same rules hold for it (check_place). Nothing is moved or copied when the folder
is changed: a key is typed again, or is already in the folder chosen.

Settings and a key kept in the earlier place on this computer are moved to the new one
the first time Gatehouse is run, if the new one has neither (carry_from_this_computer).

The key is read only to be sent to the one address. It is never returned by a
function that the page can reach, never printed and never written anywhere but
key.txt. An AI session never opens either file. Standard library only.
"""
import json
import os
import re
import shutil
import sys
import time

sys.dont_write_bytecode = True

import outside                             # noqa: E402
import wall                                # noqa: E402

FOLDER_NAME = "Qualcite-gatehouse"
WINDOWS_PLACE = "O:\\" + FOLDER_NAME            # the root of OneDrive, as O: is mapped on both computers
OLD_NAMES = (FOLDER_NAME, "Qualcite-prompt-workshop")   # in %LOCALAPPDATA%, until 3.3.2 (the second until 3.2.3)
FROM_ENV = "QUALCITE_GATEHOUSE_FROM"            # the checks name the earlier place with this
ENV = "QUALCITE_GATEHOUSE_SETTINGS"
MODEL_SHAPE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@-]{0,99}$")
KEY_SHAPE = re.compile(r"^[\x21-\x7e]{8,400}$")           # printing characters, no space


class NotKept(Exception):
    """A setting or a key that is not kept, with the reason in plain words."""


def folder():
    given = os.environ.get(ENV)
    if given:
        return os.path.abspath(given)
    if os.name == "nt":
        return WINDOWS_PLACE
    return os.path.join(os.path.expanduser("~"), ".config", FOLDER_NAME.lower())


def check_place(place, keep_out):
    """Refuse a settings folder that is inside, or holds, any folder of `keep_out`
    (Qualcite's program folder; the project folder), or whose drive is not on this
    computer (O: not mapped)."""
    p = wall.norm(place)
    for other in keep_out:
        o = wall.norm(other)
        if wall.inside(p, o) or wall.inside(o, p):
            raise NotKept("Gatehouse's settings and key must be kept outside Qualcite's own folder and outside "
                          "the project folder.")
    drive = os.path.splitdrive(os.path.abspath(place))[0]
    if drive and not os.path.isdir(drive + os.sep):
        raise NotKept("Gatehouse keeps its settings and key in %s, and the drive %s is not on this computer. Map %s "
                      "to the OneDrive folder, or choose another folder for them on Qualcite's Settings page "
                      "(card Gatehouse: the outside AI), then try again." % (place, drive, drive))
    return place


def carry_from_this_computer(place):
    """Once: if `place` holds neither file yet, move settings.json and key.txt from the
    place they were kept on this computer until 3.3.2. Nothing is copied or deleted: the
    files are moved, and the earlier folder is left where it is, empty."""
    if any(os.path.exists(os.path.join(place, n)) for n in ("settings.json", "key.txt")):
        return False
    given = os.environ.get(FROM_ENV)
    if given:
        olds = [given]
    elif os.environ.get(ENV):                   # a place of the checks' own: nothing of this computer's is moved
        olds = []
    elif os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        olds = [os.path.join(base, n) for n in OLD_NAMES]
    else:
        olds = []
    for old in olds:
        if os.path.normcase(os.path.abspath(old)) == os.path.normcase(os.path.abspath(place)):
            continue
        files = [n for n in ("settings.json", "key.txt") if os.path.isfile(os.path.join(old, n))]
        if not files:
            continue
        os.makedirs(place, exist_ok=True)
        for n in files:
            try:
                shutil.move(os.path.join(old, n), os.path.join(place, n))
            except OSError:
                pass
        return True
    return False


class Settings:
    def __init__(self, place=None):
        self.place = place or folder()
        p = outside.PROVIDERS[outside.DEFAULT_PROVIDER]
        self.d = {"format": 1, "provider": outside.DEFAULT_PROVIDER, "address": p["address"], "model": p["model"]}
        self.set(self.d["provider"], self.d["address"], self.d["model"], keep=False)    # the wall knows the address
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                self.set(d.get("provider", self.d["provider"]), d.get("address", self.d["address"]),
                         d.get("model", self.d["model"]), keep=False)
                if isinstance(d.get("changed"), dict):       # 6.4.0: a change that forgot the key, until a key is saved
                    self.d["changed"] = {k: str(d["changed"].get(k) or "")[:300] for k in ("was", "when")}
        except (OSError, ValueError, NotKept):
            pass

    file = property(lambda self: os.path.join(self.place, "settings.json"))
    key_file = property(lambda self: os.path.join(self.place, "key.txt"))
    provider = property(lambda self: self.d["provider"])
    address = property(lambda self: self.d["address"])
    model = property(lambda self: self.d["model"])

    def stamp(self):
        """What changes when settings.json is written: a running Gatehouse reads it again then."""
        try:
            st = os.stat(self.file)
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def _write(self, path, text):
        os.makedirs(self.place, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        try:
            os.chmod(tmp, 0o600)                       # on Windows this changes nothing that matters
        except OSError:
            pass
        os.replace(tmp, path)

    def set(self, provider, address, model, keep=True):
        """Check the three settings and, with keep, write them. NotKept if any is refused;
        nothing is changed then."""
        provider = str(provider or "").strip()
        if provider not in outside.PROVIDERS:
            raise NotKept("Qualcite does not know that provider.")
        try:
            address = outside.tidy_address(address)
            _scheme, host, port = outside.one_address(address)
        except outside.Refused as err:
            raise NotKept(str(err))
        model = str(model or "").strip()
        if not MODEL_SHAPE.match(model):
            raise NotKept("The model's name should be the one the provider gives it, like claude-opus-5-5: "
                          "letters, numbers, dots and hyphens, with no spaces.")
        # 6.4.0: a key belongs to the provider and the address it was typed for. Where either changes
        # the saved key is forgotten, before the new address is kept, and must be typed again: otherwise
        # anything that could change the address could have the key sent to an address of its choosing.
        moved = keep and self.has_key() and (provider, address) != (self.d.get("provider"), self.d.get("address"))
        if moved:
            self.forget_key()
            # and the card says so until a key is next saved, whoever made the change: the researcher is
            # not to type the key for an address they did not choose without being told it was changed
            self.d["changed"] = {"was": str(self.d.get("address") or ""), "when": time.strftime("%Y-%m-%d %H:%M")}
        self.forgot = bool(moved)
        self.d.update(provider=provider, address=address, model=model)
        wall.set_address(host, port)
        if keep:
            about = ("This computer's own. Gatehouse's provider, address and model. The API key is in "
                     "key.txt beside this file. Never share either file.")
            self._write(self.file, json.dumps(dict(self.d, _about=about), indent=1) + "\n")
        return self

    # -- the key ---------------------------------------------------------
    def has_key(self):
        try:
            return os.path.getsize(self.key_file) > 0
        except OSError:
            return False

    def read_key(self):
        """The key, for outside.py to send. Nothing else asks for it."""
        try:
            with open(self.key_file, encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            return ""

    def set_key(self, typed):
        key = str(typed or "").strip()
        if not KEY_SHAPE.match(key):
            raise NotKept("That does not look like an API key: it should be one unbroken run of letters, numbers "
                          "and signs, with no spaces. Nothing was kept.")
        self._write(self.key_file, key + "\n")
        if self.d.pop("changed", None) is not None:      # the researcher has seen the note and typed the key
            about = ("This computer's own. Gatehouse's provider, address and model. The API key is in "
                     "key.txt beside this file. Never share either file.")
            self._write(self.file, json.dumps(dict(self.d, _about=about), indent=1) + "\n")

    def forget_key(self):
        try:
            os.remove(self.key_file)
        except FileNotFoundError:
            pass
