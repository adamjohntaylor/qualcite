#!/usr/bin/env python3
"""Checks of the link *Check latest version* (6.5.0; on the Projects page since 6.6.0), in a headless
browser, in each of its states. Run it by itself:

    python -B tests/browser_update.py [--shots FOLDER]

Qualcite is started from a COPY of the program in a temporary folder, as a release unzips,
and the updater is pointed at a stand-in for GitHub on this computer (tests/fake_github.py):
no check asks the real GitHub, and none can touch the program folder itself. The update that
is pressed here is one the stand-in makes fail (a wrong SHA-256), so nothing is replaced;
the whole update is made by tests/test_updater.py and, in a real window, by hand.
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
for sub in ("app", "tools", "tests", "updater"):
    sys.path.insert(0, os.path.join(ROOT, sub))
import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
import test_updater as tu               # noqa: E402
import updater as upd                   # noqa: E402
import wording                          # noqa: E402
from fake_github import Github          # noqa: E402
from test_app import lets_in            # noqa: E402

RESULTS = []
OLD, NEW = tu.OLD, tu.NEW


def W(name, **fill):
    text = wording.text(name)
    for k, v in fill.items():
        text = text.replace("{%s}" % k, v)
    return text.replace("**", "")


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    print("%s  %s%s" % ("ok  " if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    tu.setUpModule()
    tmp = tempfile.mkdtemp(prefix="qualcite-update-page-")
    p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True)
    os.environ["QUALCITE_GATEHOUSE_SETTINGS"] = os.path.join(tmp, "this-computer", "Qualcite-gatehouse")
    gh = Github(OLD, tu.ZIPS[NEW])
    os.environ[upd.STANDIN_ENV], os.environ[upd.QUIET_ENV] = gh.url, "1"
    program = tu.a_copy(tmp)
    before = tu.snapshot(program, but=())
    server = tu.Copy(program, p["machine"])
    base = "http://localhost:%d/" % server.port
    pid = model.Project(p["root"]).id
    errors, outside, n = [], [], [0]

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            lets_in(browser, server)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "status of 400" not in m.text else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: outside.append(r.url) if not r.url.startswith(base) else None)

            def shot(name):
                if a.shots:
                    n[0] += 1
                    os.makedirs(a.shots, exist_ok=True)
                    page.screenshot(path=os.path.join(a.shots, "%02d-%s.png" % (n[0], name)))

            def settings():                    # the page that has the link: the Projects page since 6.6.0
                page.goto(base)
                page.reload()
                page.wait_for_selector("#upd-go")
                page.wait_for_function("() => document.querySelector('#upd-info').textContent.trim() !== ''")

            def line():
                return page.locator("#upd-info").inner_text().strip()

            def more():
                return page.locator("#upd-more").inner_text().strip()

            def press():
                """Press the link; what it reads, and whether it can be pressed, at that very moment."""
                return page.evaluate("() => { const b = document.querySelector('#upd-go'); b.click(); "
                                     "return [b.textContent, b.disabled, document.querySelector('#upd-info').textContent]; }")

            def settled(act="check"):
                page.wait_for_function("(act) => { const b = document.querySelector('#upd-go'); return !b.disabled && "
                                       "(act === 'any' || b.dataset.act === act) && "
                                       "(document.querySelector('#upd-info').textContent + document.querySelector('#upd-more').textContent).trim() !== ''; }",
                                       arg=act, timeout=40000)

            # ---- nowhere else, and nothing asked until it is pressed --------------------
            page.goto(base)
            page.reload()
            page.wait_for_selector("#main h1")
            words = W("projects.update.check.button")
            check("the header bar says nothing of updates", words not in page.locator("#top").inner_text())
            page.goto(base + "#/p/" + pid)
            page.wait_for_selector("#now", timeout=120000)
            check("the Workflow page says nothing of updates",
                  words not in page.locator("body").inner_text() and page.locator("#upd-go").count() == 0
                  and words not in page.locator("#top").inner_text())
            page.goto(base + "#/p/%s/settings" % pid)
            page.wait_for_selector("#upd-moved")
            moved = page.locator("#upd-moved")
            check("the Settings page has no link of its own, and one line that points to the Projects page",
                  page.locator("#upd-go").count() == 0 and words in moved.inner_text()
                  and moved.locator("a").get_attribute("href") == "#/" and page.locator("#main .card").count() >= 6, moved.inner_text())
            moved.locator("a").click()
            page.wait_for_selector("#upd-go")
            settings()
            first = page.evaluate("() => { const m = document.querySelector('#main'); const k = [...m.children]; "
                                  "return [k[0].tagName, k[1].className, k[2].id, m.querySelectorAll('.card').length, "
                                  "[...m.querySelectorAll('.card, .foldbar, table')].every(c => c.compareDocumentPosition("
                                  "document.querySelector('#upd')) & Node.DOCUMENT_POSITION_PRECEDING)]; }")
            check("the link is the first entry on the Projects page, above the list of projects and every card",
                  first[0] == "H1" and first[1] == "lede" and first[2] == "upd" and first[3] >= 2 and first[4] is True, str(first))
            check("normal: the link says Check latest version, a link and not a button to look at",
                  page.locator("#upd-go").inner_text() == words and page.locator("#upd-go").is_enabled()
                  and "link" in page.locator("#upd-go").get_attribute("class"))
            check("normal: beside it, the version in use", line() == W("projects.update.in-use.label", have=OLD), line())
            check("opening the pages asked GitHub nothing", gh.asked == [], str(gh.asked))
            shot("normal")
            page.click("#upd-line button.info")
            check("its i button opens a pop-up that says what is sent", page.locator("#h-i-update").is_visible()
                  and "internet address" in page.locator("#h-i-update").inner_text())
            page.keyboard.press("Escape")

            # ---- this is the latest version -----------------------------------------------
            gh.mode = "slow"
            now = press()
            check("after a press, while asking: Checking, and it cannot be pressed",
                  now[0] == W("projects.update.checking.button") and now[1] is True, str(now))
            shot("checking")
            settled()
            check("this is the latest version: the link says Check latest version again",
                  page.locator("#upd-go").inner_text() == words and page.locator("#upd-go").is_enabled())
            check("this is the latest version: it says so, with the number",
                  line() == W("projects.update.latest.label", have=OLD), line())
            check("one press asked GitHub once", len(gh.asked) == 1, str(len(gh.asked)))
            shot("latest")

            # ---- a newer version is published ------------------------------------------------
            gh.mode, gh.version = "ok", NEW
            press()
            settled("go")
            check("a newer version is published: the link says Update available",
                  page.locator("#upd-go").inner_text() == W("projects.update.available.button"))
            check("beside it, both numbers", W("projects.update.newer.label", have=OLD, latest=NEW) in line()
                  and OLD in line() and NEW in line(), line())
            notes = page.locator("#upd-notes")
            check("a link to what has changed, which opens outside the page",
                  notes.count() == 1 and notes.inner_text() == W("projects.update.changed.label")
                  and notes.get_attribute("href") == "https://github.com/adamjohntaylor/qualcite/releases/tag/v" + NEW
                  and notes.get_attribute("target") == "_blank")
            again = more()
            check("a sentence says that pressing again installs it and that Qualcite will close and open again",
                  again == W("projects.update.again.label") and "close" in again and "open again" in again, again)
            shot("available")
            asked = len(gh.asked)
            settings()
            check("the page opened again still says Update available, and asked GitHub nothing more",
                  page.locator("#upd-go").inner_text() == W("projects.update.available.button") and len(gh.asked) == asked)

            # ---- after the second press ------------------------------------------------------
            gh.mode = "wrong-digest"                   # an update that will stop before anything is replaced
            now = press()
            check("after the second press: Updating, and it cannot be pressed",
                  now[0] == W("projects.update.updating.button") and now[1] is True, str(now))
            check("with what it is doing, in plain words", now[2].strip() == W("projects.update.step.ask.label"), now[2])
            check("no box asks for confirmation", page.locator("dialog[open]").count() == 0)
            shot("updating")
            settled()
            said = more()
            check("an update that could not be made says so, and that nothing has been changed",
                  W("projects.update.failed.label") in said and "SHA-256" in said and "Nothing has been changed" in said, said)
            check("and the link says Check latest version again", page.locator("#upd-go").inner_text() == words)
            check("nothing of the program was changed by it", tu.snapshot(program, but=()) == before)
            shot("not-made")

            # ---- GitHub could not be reached ---------------------------------------------------
            gh.stop()
            press()
            settled()
            said = more()
            check("GitHub could not be reached: the link says Check latest version",
                  page.locator("#upd-go").inner_text() == words and page.locator("#upd-go").is_enabled())
            check("it says it could not check and that nothing has been changed, not a technical error",
                  W("projects.update.could-not.label") in said and "Nothing has been changed" in said
                  and not any(w in said for w in ("Errno", "Traceback", "WinError", "Exception", "refused")), said)
            shot("could-not")
            page.click("#np-open")
            check("the rest of the page stays usable", page.locator("#np").is_visible()
                  and page.locator('#main a[href="#/p/%s"]' % pid).count() == 1)
            page.keyboard.press("Escape")

            # ---- how the last update went ---------------------------------------------------------
            kept = "updates\\2026-12-24_101500_6.8.0-to-%s\\old" % OLD
            os.makedirs(os.path.join(program, "updates"), exist_ok=True)

            def last(d):
                with open(os.path.join(program, "updates", "last.json"), "w", encoding="utf-8") as f:
                    json.dump(d, f)
                settings()
            last({"when": "2026-12-24T10:15:30+11:00", "kind": "release", "from": "6.8.0", "to": OLD, "ok": True, "why": "",
                  "kept": kept, "edited": ["app/ui/wording.txt", "app/qualcite.py"], "needs": ["the Python package example"]})
            said = more()
            check("after an update: the Projects page shows the new number, and says where the earlier files are kept",
                  line() == W("projects.update.in-use.label", have=OLD) and "from version 6.8.0 to version " + OLD in said
                  and os.path.join(program, kept) in said and "24 December 2026" in said, said)
            check("edited words are not lost silently: it says which file and where it is kept",
                  page.locator("#upd-edited").count() == 1 and "wording.txt" in page.locator("#upd-edited").inner_text()
                  and "qualcite.py" not in page.locator("#upd-edited").inner_text()
                  and os.path.join(program, kept) in page.locator("#upd-edited").inner_text())
            check("what the new version needs is said, pointing to Setup.cmd",
                  "Setup.cmd" in page.locator("#upd-needs").inner_text() and "example" in page.locator("#upd-needs").inner_text())
            shot("after-update")
            last({"when": "2026-12-24T10:15:30+11:00", "kind": "release", "from": OLD, "to": NEW, "ok": False,
                  "why": "The new version did not start.", "kept": "", "edited": [], "needs": []})
            said = more()
            check("an update that did not go through is said, with why",
                  "did not go through" in said and "The new version did not start." in said and NEW in said, said)
            last({"when": "<img src=x onerror=alert(1)>", "from": "6.8.0", "to": OLD, "ok": True, "why": "<b>x</b>",
                  "kept": "..\\..\\elsewhere", "edited": ["<script>alert(1)</script>/wording.txt"], "needs": ["<i>y</i>"]})
            check("what the file says is shown as words, never as markup, and a folder outside is not shown",
                  page.locator("#upd-more img, #upd-more script, #upd-more i, #upd-more b").count() == 0
                  and "elsewhere" not in more())

            check("the page asked for nothing outside this computer", outside == [], str(outside[:3]))
            check("no errors in the browser's console", errors == [], str(errors[:3]))
            browser.close()
    finally:
        server.stop()
        try:
            gh.stop()
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%d of %d passed" % (sum(RESULTS), len(RESULTS)))
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
