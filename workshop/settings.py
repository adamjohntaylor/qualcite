#!/usr/bin/env python3
"""settings.py - the prompt workshop's own settings and the API key (docs/DESIGN.md section 18).

TWO FILES, in a folder that is this computer's own and is neither in Qualcite's
program folder nor in any project folder nor in OneDrive:

    settings.json   the provider, the address and the model
    key.txt         the API key, as the researcher typed it on the Settings card

On Windows the folder is  %LOCALAPPDATA%\\Qualcite-prompt-workshop ; elsewhere
~/.config/qualcite-prompt-workshop . (The checks put it somewhere of their own
with the environment variable QUALCITE_WORKSHOP_SETTINGS.)

The key is read only to be sent to the one address. It is never returned by a
function that the page can reach, never printed and never written anywhere but
key.txt. An AI session never opens either file. Standard library only.
"""
import json
import os
import re
import sys

sys.dont_write_bytecode = True

import outside                             # noqa: E402
import wall                                # noqa: E402

FOLDER_NAME = "Qualcite-prompt-workshop"
ENV = "QUALCITE_WORKSHOP_SETTINGS"
MODEL_SHAPE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@-]{0,99}$")
KEY_SHAPE = re.compile(r"^[\x21-\x7e]{8,400}$")           # printing characters, no space


class NotKept(Exception):
    """A setting or a key that is not kept, with the reason in plain words."""


def folder():
    given = os.environ.get(ENV)
    if given:
        return os.path.abspath(given)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(base, FOLDER_NAME)
    return os.path.join(os.path.expanduser("~"), ".config", FOLDER_NAME.lower())


def check_place(place, keep_out):
    """Refuse a settings folder that is inside, or holds, any folder of `keep_out`
    (Qualcite's program folder; the project folder), or that is in OneDrive."""
    p = wall.norm(place)
    for other in keep_out:
        o = wall.norm(other)
        if wall.inside(p, o) or wall.inside(o, p):
            raise NotKept("The workshop's settings and key must be kept outside Qualcite's own folder and outside "
                          "the project folder.")
    for name in ("OneDrive", "OneDriveCommercial", "OneDriveConsumer"):
        root = os.environ.get(name)
        if root and wall.inside(p, wall.norm(root)):
            raise NotKept("The workshop's settings and key must not be kept in a OneDrive folder.")
    return place


class Settings:
    def __init__(self, place=None):
        self.place = place or folder()
        p = outside.PROVIDERS[outside.DEFAULT_PROVIDER]
        self.d = {"format": 1, "provider": outside.DEFAULT_PROVIDER, "address": p["address"], "model": p["model"]}
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                self.set(d.get("provider", self.d["provider"]), d.get("address", self.d["address"]),
                         d.get("model", self.d["model"]), keep=False)
        except (OSError, ValueError, NotKept):
            pass

    file = property(lambda self: os.path.join(self.place, "settings.json"))
    key_file = property(lambda self: os.path.join(self.place, "key.txt"))
    provider = property(lambda self: self.d["provider"])
    address = property(lambda self: self.d["address"])
    model = property(lambda self: self.d["model"])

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
        self.d.update(provider=provider, address=address, model=model)
        wall.set_address(host, port)
        if keep:
            about = ("This computer's own. The prompt workshop's provider, address and model. The API key is in "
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

    def forget_key(self):
        try:
            os.remove(self.key_file)
        except FileNotFoundError:
            pass
