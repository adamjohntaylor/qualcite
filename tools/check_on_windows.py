#!/usr/bin/env python3
"""check_on_windows.py - run Qualcite's checks on this computer and print five facts.

Run by tools\\Check-on-Windows.cmd. Prints only: the Python version, how many
checks passed and failed, whether a OneDrive folder was found (yes or no), and
whether a subst drive was resolved to its folder (yes or no), and whether the
package that checks .qdpx files against the schema is installed (yes or no;
without it those checks are skipped). No path and no name is printed. If a check fails, what failed is written to
scratch\\check-on-windows.txt (the checks run on the invented study only).
"""
import io
import os
import platform
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
import model      # noqa: E402


def awake(on):
    """Keep Windows from sleeping while the checks run. The screen may still turn off, and a
    closed lid still sleeps. Elsewhere this does nothing."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if on else 0))
        except Exception:
            pass


def main():
    print("Python %s on %s" % (platform.python_version(), platform.system()))
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.discover(os.path.join(ROOT, "tests"), top_level_dir=os.path.join(ROOT, "tests"))
    awake(True)                                    # a check cut off by sleep reads as a failure (2026-12-10)
    try:
        result = unittest.TextTestRunner(stream=stream, verbosity=1).run(suite)
    finally:
        awake(False)
    bad = len(result.failures) + len(result.errors)
    print("Checks: %d passed, %d failed, %d skipped" % (result.testsRun - bad - len(result.skipped), bad,
                                                        len(result.skipped)))
    print("OneDrive folder found: %s" % ("yes" if model.onedrive_roots() else "no"))
    drives = model.subst_drives()
    resolved = [d for d, target in drives.items()
                if os.path.isdir(target) and model.canon(d + "\\") == model.canon(target)
                and model.canon(d + "\\x\\y") == model.canon(os.path.join(target, "x", "y"))]
    if not drives:
        print("Subst drive resolved: no (there is no subst drive on this computer)")
    else:
        print("Subst drive resolved: %s" % ("yes" if len(resolved) == len(drives) else "no"))
    try:
        import lxml.etree      # noqa: F401
        have = True
    except Exception:
        have = False
    print("Schema package (lxml) installed: %s" % ("yes" if have else "no; run tools\\Install-pipeline-requirements.cmd, "
                                                   "then this again, so the schema checks are not skipped"))
    if bad:
        out = os.path.join(ROOT, "scratch", "check-on-windows.txt")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(stream.getvalue())
        print("What failed is in scratch\\check-on-windows.txt")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
