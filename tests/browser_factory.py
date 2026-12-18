#!/usr/bin/env python3
"""Checks of the factory picture on the Workflow page (3.6.3 onwards), in a headless browser,
on the invented study. Run it by itself, not beside tests/browser_check.py:

    python -B tests/browser_factory.py [--shots FOLDER]

The present page (Words and bars) is checked, unchanged, by tests/browser_check.py. This file
checks the choice between the two, and that the picture says what the bar says.
Playwright and a Chromium; not part of unittest discover.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
import wording                          # noqa: E402
from test_app import Server             # noqa: E402

RESULTS = []
W = wording.text


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    print("%s  %s%s" % ("ok  " if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    tmp = tempfile.mkdtemp(prefix="qualcite-factory-")
    p = syn.build(os.path.join(tmp, "study"), "raw", quiet=True)
    os.environ["QUALCITE_GATEHOUSE_SETTINGS"] = os.path.join(tmp, "this-computer", "Qualcite-gatehouse")
    server = Server(p["machine"])
    base = "http://localhost:%d/" % server.port
    pid = model.Project(p["root"]).id
    errors, outside = [], []

    def machine_file():
        with open(p["machine"], encoding="utf-8") as f:
            return json.load(f)

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "status of 400" not in m.text else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: outside.append(r.url) if not r.url.startswith(base) else None)

            def workflow():
                page.goto(base + "#/p/" + pid)
                page.reload()
                page.wait_for_selector("#now", timeout=120000)

            # ---- the setting ----------------------------------------------------------
            workflow()
            check("by default the page is Words and bars: no picture", page.locator("#factory").count() == 0
                  and page.locator("#main > #wf-now #now").count() == 1)
            page.goto(base + "#/p/%s/settings" % pid)
            page.wait_for_selector("#sd-card")
            check("the Settings page has the choice, with its i button, Words and bars chosen",
                  W("settings.display.heading") in page.locator("#sd-card h2").inner_text()
                  and page.locator('#sd-card button.info').count() == 1
                  and page.locator('input[name="sd-display"][value="words"]').is_checked())
            page.click('#sd-card button.info')
            check("its pop-up opens", page.locator("#se-i-display").is_visible()
                  and W("settings.display.pop-up-title") in page.locator("#se-i-display").inner_text())
            page.keyboard.press("Escape")
            page.check('input[name="sd-display"][value="factory"]')
            page.wait_for_function("document.querySelector('#toast') && !document.querySelector('#toast').hidden")
            check("the choice is kept in this computer's file, not in the project", machine_file().get("workflow_display") == "factory"
                  and "factory" not in open(os.path.join(p["root"], "qualcite-project.json"), encoding="utf-8").read())
            page.reload()
            page.wait_for_selector("#sd-card")
            check("the choice survives a reload", page.locator('input[name="sd-display"][value="factory"]').is_checked())
            workflow()
            check("with the factory picture chosen, the Now line is the heading of the picture",
                  page.locator("#factory #wf-now #now").count() == 1 and page.locator("#main > #wf-now").count() == 0)
            if a.shots:
                os.makedirs(a.shots, exist_ok=True)
                page.screenshot(path=os.path.join(a.shots, "f01-factory-chosen.png"), full_page=True)
            page.goto(base + "#/p/%s/settings" % pid)
            page.wait_for_selector("#sd-card")
            page.check('input[name="sd-display"][value="words"]')
            page.wait_for_function("document.querySelector('#toast') && !document.querySelector('#toast').hidden")
            workflow()
            check("Words and bars chosen again: the page as it was", page.locator("#factory").count() == 0
                  and machine_file().get("workflow_display") == "words")
            check("no request left this computer", outside == [], str(outside[:3]))
            check("no errors in the browser console", errors == [], str(errors[:3]))
            browser.close()
    finally:
        server.stop()
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d of %d checks passed" % (sum(RESULTS), len(RESULTS)))
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
