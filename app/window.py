#!/usr/bin/env python3
"""window.py - Qualcite in a window of its own (6.0.0; Adam, 2026-12-20;
docs/ADVICE-standalone-window.md).

Qualcite is still a Python program serving pages to this computer only. This module
shows those pages in a window that looks like a program's: Microsoft Edge, which is on
every Windows 11 computer, started in its "app mode" (--app=<address>). The window is
titled by the page, carries the page's icon, and has no tabs and no address bar.

WHAT THIS MODULE DOES, and nothing else:
  - finds msedge.exe where Windows records it;
  - starts it with a profile folder of Qualcite's own (%LOCALAPPDATA%\\Qualcite\\window),
    so that the window is apart from the researcher's everyday Edge, and with the
    switches that keep that profile from signing in to an account or synchronising
    (tried on the university laptop on 2026-12-20: without them a new profile signed
    itself in to the university account; with them it did not);
  - says whether a window of that profile is still open (Edge keeps a file named
    `lockfile` in the profile folder for as long as it runs, and takes it away when the
    last window closes: seen on the laptop the same day);
  - brings Qualcite's window to the front;
  - shows a plain Windows message box, for a start with no console to print to.

It makes no connection of any kind: it starts a program, as gatehousedoor.py does.
Standard library only. Off Windows, or where Edge is not found, find() is None and the
caller opens the browser as before.
"""
import os
import subprocess
import sys
import threading
import time

sys.dont_write_bytecode = True

TITLE = "Qualcite"                         # the page's <title>, so the window's
WINDOW_CLASS = "Chrome_WidgetWin_1"        # the class of an Edge (Chromium) window
APP_PATHS = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"
USUAL = (r"Microsoft\Edge\Application\msedge.exe", )
# No first-run page, no question about the default browser, no sign-in, no synchronising;
# maximised (Adam, 2026-12-20).
SWITCHES = ("--no-first-run", "--no-default-browser-check", "--disable-sync",
            "--disable-features=msImplicitSignin,msEdgeImplicitSignin", "--start-maximized")
START_WAIT = 30                            # seconds for the window to be there after it is asked for


def profile(name="window"):
    """The folder Edge keeps a window's own profile in. Qualcite's windows (and Gatehouse's)
    share the profile `window`; a built site's windows have another, `window-site` (6.1.0),
    so that its Edge is its own and the site's program can tell when its last window is
    closed. QUALCITE_WINDOW_PROFILE names another folder, for the checks."""
    given = os.environ.get("QUALCITE_WINDOW_PROFILE")
    if given:
        return given if name == "window" else given + "-" + name[len("window-"):]
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Qualcite", name)


def find():
    """The path of msedge.exe, or None. QUALCITE_WINDOW_BROWSER names another program,
    for the checks; set to nothing it means 'no Edge here'."""
    if "QUALCITE_WINDOW_BROWSER" in os.environ:
        given = os.environ["QUALCITE_WINDOW_BROWSER"]
        return given if given and os.path.isfile(given) else None
    if os.name != "nt":
        return None
    try:
        import winreg
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(root, APP_PATHS) as k:
                    path = winreg.QueryValue(k, None)
                if path and os.path.isfile(path):
                    return path
            except OSError:
                pass
    except ImportError:
        pass
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        for tail in USUAL:
            path = os.path.join(base or "", tail)
            if base and os.path.isfile(path):
                return path
    return None


def command(browser, url, folder):
    """The command a window is opened with, as a list."""
    return [browser, "--app=" + url, "--user-data-dir=" + folder] + list(SWITCHES)


class Window:
    """The windows this run of Qualcite has opened. They share one profile, so one Edge."""

    def __init__(self, name="window"):
        self.lock = threading.Lock()
        self.proc = None
        self.name = name                     # of its profile folder: "window", or "window-site" for a site

    def open(self, url):
        """Open a window on this address. True if Edge was started (or handed the address
        to the Edge of this profile that is already running)."""
        browser = find()
        if not browser:
            return False
        folder = profile(self.name)
        try:
            os.makedirs(folder, exist_ok=True)
            proc = subprocess.Popen(command(browser, url, folder), stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return False
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self.proc = proc
        return True

    def alive(self):
        """True while a window of Qualcite's profile is open: the Edge this run started is
        still running, or Edge's own mark is in the profile folder (an Edge of this profile
        that was running already takes the address and the one just started ends)."""
        with self.lock:
            proc = self.proc
        if proc is not None and proc.poll() is None:
            return True
        return os.path.exists(os.path.join(profile(self.name), "lockfile"))

    def pid(self):
        """The process of the Edge this run started, while it runs; else 0."""
        with self.lock:
            proc = self.proc
        return proc.pid if proc is not None and proc.poll() is None else 0

    def wait_until_there(self, seconds=START_WAIT):
        end = time.time() + seconds
        while time.time() < end:
            if self.alive():
                return True
            time.sleep(0.2)
        return self.alive()


def to_front(pid=0, title=TITLE, seconds=6.0):
    """Bring Qualcite's window to the front, restoring it if it is minimised: the window
    with exactly this title that belongs to the process `pid` (the Edge that Qualcite
    started), or, where that is not known, any with the title. With no title (a site's
    window is titled by its page), any window of that process. True if one was found. Only
    the program the researcher has just started may do this: Windows lets a program that
    was just clicked put a window in front."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user = ctypes.windll.user32
        found = []
        proto = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

        def each(hwnd, _l):
            if user.IsWindowVisible(hwnd):
                text, cls = ctypes.create_unicode_buffer(300), ctypes.create_unicode_buffer(100)
                user.GetWindowTextW(hwnd, text, 300)
                user.GetClassNameW(hwnd, cls, 100)
                owner = wintypes.DWORD(0)
                user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
                if cls.value == WINDOW_CLASS and (text.value == title if title else bool(pid and text.value)) \
                        and (not pid or owner.value == pid):
                    found.append(hwnd)
            return True
        end = time.time() + seconds
        while True:
            del found[:]
            user.EnumWindows(proto(each), 0)
            if found or time.time() >= end:
                break
            time.sleep(0.3)
        for hwnd in found[:1]:
            if user.IsIconic(hwnd):
                user.ShowWindow(hwnd, 9)                 # SW_RESTORE
            user.SetForegroundWindow(hwnd)
        return bool(found)
    except Exception:
        return False


def close(pid=0, title=TITLE):
    """Ask Qualcite's own window to close, as a click on its X does (6.5.0: before an
    update puts a new version in place): every visible window with exactly this title that
    belongs to the Edge Qualcite started, or, where that is not known, any with the title.
    True if one was asked."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user = ctypes.windll.user32
        found = []
        proto = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

        def each(hwnd, _l):
            if user.IsWindowVisible(hwnd):
                text, cls = ctypes.create_unicode_buffer(300), ctypes.create_unicode_buffer(100)
                user.GetWindowTextW(hwnd, text, 300)
                user.GetClassNameW(hwnd, cls, 100)
                owner = wintypes.DWORD(0)
                user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
                if cls.value == WINDOW_CLASS and text.value == title and (not pid or owner.value == pid):
                    found.append(hwnd)
            return True
        user.EnumWindows(proto(each), 0)
        for hwnd in found:
            user.PostMessageW(hwnd, 0x0010, 0, 0)        # WM_CLOSE
        return bool(found)
    except Exception:
        return False


def box(text, title=TITLE, warn=False):
    """A plain Windows message box with an OK button; returns when it is pressed. For a
    start with no console to print to. Off Windows it prints."""
    if os.name != "nt":
        print(text)
        return
    try:
        import ctypes
        # MB_OK, with the information or the warning sign; MB_SETFOREGROUND
        ctypes.windll.user32.MessageBoxW(0, text, title, (0x30 if warn else 0x40) | 0x10000)
    except Exception:
        pass
