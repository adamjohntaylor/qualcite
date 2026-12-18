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
import copy                             # noqa: E402
import time                             # noqa: E402
import localmodel as lm                 # noqa: E402
import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
from fake_model import Fake             # noqa: E402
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
    p = syn.build(os.path.join(tmp, "study"), "table", quiet=True)    # a table, so that the run can be done for real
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
            # ---- the picture, still (build step 2): six states, each against the bar ------------------
            P = "/api/p/%s/" % pid
            shots = {}

            def show(mode):
                server.post("/api/display", {"workflow": mode})
                page.goto(base + "#/p/" + pid)
                page.reload()
                page.wait_for_selector("#now", timeout=120000)
                page.wait_for_function("document.querySelector('#run-parts li')")
                page.wait_for_timeout(300)

            def bar():
                """What the bar says: each of the nine segments' state, and the second bar's line."""
                out = page.evaluate("""() => [...document.querySelectorAll('#run-parts li')].map(li =>
                    ['done', 'doing', 'failed'].filter(c => li.classList.contains(c))[0] || '')""")
                c = page.locator("#run-count")
                return out, (c.text_content() if c.count() else "")

            def picture():
                out = page.evaluate("""() => [...Array(9).keys()].map(i => {
                    const g = document.querySelector('#fp-' + (i + 3));
                    return ['done', 'doing', 'failed'].filter(c => g.classList.contains('fp-' + c))[0] || ''; })""")
                return out, page.locator("#fp-count").text_content() or ""

            def still():
                return page.evaluate("() => document.getAnimations().length") == 0

            def same(name, status=None, run=None, then=None):
                """The same state of the invented study, shown both ways; the picture and the bar must agree."""
                def patch_status(route):
                    r = route.fetch()
                    d = r.json()
                    if status:
                        status(d)
                    if run is not None:
                        d["run"] = copy.deepcopy(run)
                    route.fulfill(response=r, json=d)

                def patch_run(route):
                    if route.request.method == "GET":
                        return route.fulfill(json=copy.deepcopy(run))
                    route.continue_()
                if status or run is not None:
                    page.route("**/prep/status", patch_status)
                if run is not None:
                    page.route("**/prep/run", patch_run)
                show("words")
                words = bar()
                now_words = page.locator("#now-text").text_content()
                show("factory")
                pic = picture()
                now_pic = page.locator("#factory #now-text").text_content()
                if a.shots:
                    os.makedirs(a.shots, exist_ok=True)
                    page.add_style_tag(content="#top{position:static!important}")
                    page.locator("#factory").screenshot(path=os.path.join(a.shots, "f-%s.png" % name))
                shots[name] = True
                check("%s: the picture shows the same parts done, being done and stopped as the bar" % name, words[0][:9] == pic[0], "%s | %s" % (words[0], pic[0]))
                check("%s: the heading carries the Now line and the second bar's line" % name, now_words == now_pic and words[1] == pic[1], "%r %r | %r %r" % (now_words, now_pic, words[1], pic[1]))
                if run is not None and run.get("running"):
                    page.wait_for_timeout(300)
                    check("%s: a part is being done, so the belt moves" % name,
                          "fp-roll" in page.evaluate("() => document.getAnimations().map(a => a.animationName || '')"))
                else:
                    check("%s: nothing is being done, so nothing moves" % name, still())
                if then:
                    then()
                page.unroute("**/prep/status")
                page.unroute("**/prep/run")

            def nothing(d):
                d.update(raw=0, audio=0, recordings=0, interviews=0, review=False, table=False)

            def before_the_table(d):                 # the study as it is before step 2 is done
                d.update(review=False, table=False)
            same("1-nothing-done-yet", nothing, then=lambda: check(
                "nothing done: Zoom files is the station that needs you, the rest faded", "fp-needs" in page.get_attribute("#fp-0", "class")
                and page.locator("#fp-svg .fp-st.fp-idle").count() == 11, page.get_attribute("#fp-0", "class")))
            same("2-step-2-needs-you", before_the_table)
            page.route("**/prep/status", lambda rt: (lambda r: rt.fulfill(response=r, json=dict(r.json(), review=False, table=False)))(rt.fetch()))
            show("factory")
            check("step 2 needs you: Draft the table is blue, with its marker, and nothing is amber",
                  "fp-needs" in page.get_attribute("#fp-1", "class") and page.locator("#fp-svg .fp-st.fp-doing").count() == 0
                  and page.locator("#fp-1 .fp-marker").is_visible())
            # a click on a station opens the same panel as its segment; a click on steps 1 to 3 opens the card
            ok = True
            for i in range(8):
                page.dispatch_event("#fp-%d" % (i + 3), "click")
                ok = ok and page.locator("#part-%d" % i).is_visible() and page.locator("#fp-panels #part-%d" % i).count() == 1
            check("a click on each machine opens the panel its segment opens, under the picture", ok)
            page.dispatch_event("#fp-10", "click")
            check("a second click closes it", page.locator("#stages .stage:not([hidden])").count() == 0)
            page.focus("#fp-6")
            page.keyboard.press("Enter")
            check("a machine answers to the keyboard as a segment does", page.locator("#part-3").is_visible())
            page.keyboard.press("Enter")
            check("the report's station is not a button until a run has ended", page.get_attribute("#fp-11", "data-part") is None)
            check("each machine says what its segment says when the pointer rests on it",
                  page.locator("#fp-t-6").text_content() == page.evaluate("document.querySelector('#run-parts li[data-part=\"3\"]').title"))
            page.dispatch_event("#fp-2", "click")
            check("a click on a workbench opens its card", "folded" not in (page.get_attribute("#st-2", "class") or ""))
            page.dispatch_event("#fp-dock-bundle", "click")
            check("a click on a dock opens its card", "folded" not in (page.get_attribute("#st-bundle", "class") or ""))
            page.dispatch_event("#fp-dock-nvivo", "click")
            check("the dock of the NVivo file with recordings opens it, under qdpx", page.locator("#opt-nv").is_visible())
            check("the bars are on the page but not shown; the cards are all there",
                  page.locator("#run-parts").count() == 1 and not page.locator("#run-parts").is_visible()
                  and all(page.locator(x).count() == 1 for x in ("#wf-store", "#st-1", "#st-2", "#st-3", "#st-side", "#st-gate", "#st-bundle")))
            page.set_viewport_size({"width": 660, "height": 900})
            page.wait_for_timeout(300)
            check("at the narrowest width that keeps its words readable, the picture is shown", page.locator("#fp-picture").is_visible())
            if a.shots:
                page.screenshot(path=os.path.join(a.shots, "f-narrowest.png"), full_page=False)
            page.set_viewport_size({"width": 600, "height": 900})
            page.wait_for_timeout(300)
            check("too narrow for its words to be read, the picture gives way to the bars",
                  not page.locator("#fp-picture").is_visible() and "fp-narrow" in page.get_attribute("#main", "class"))
            page.set_viewport_size({"width": 1280, "height": 900})
            page.unroute("**/prep/status")
            # the table built: the run to be started
            same("3-start-the-run")
            tidy = {"running": True, "done": 3, "of": 8, "what": "tidying the wording, 13 of 36", "error": "", "stopping": False,
                    "inner": 12, "inner_of": 36, "piece": 3, "pieces": 10, "only": "", "one": None, "last": None}
            same("4-a-run-in-tidy", run=tidy)
            show("factory")
            page.route("**/prep/run", lambda rt: rt.fulfill(json=tidy) if rt.request.method == "GET" else rt.continue_())
            page.route("**/prep/status", lambda rt: (lambda r: rt.fulfill(response=r, json=dict(r.json(), run=tidy)))(rt.fetch()))
            page.reload()
            page.wait_for_selector("#fp-6.fp-doing", timeout=60000)
            check("a run in tidy: tidy is amber, the parts before it finished, and parcels are queued before it and stacked after",
                  page.locator("#fp-svg .fp-st.fp-doing").count() == 1 and page.locator("#fp-svg .fp-st.fp-done").count() >= 6
                  and page.locator("#fp-parcels .fp-parcel").count() == 11 and page.locator("#fp-parcels .fp-inhand title").text_content() == "Interview 13 of 36: in hand")
            check("a parcel says its interview by number only", all(t.startswith("Interview ") for t in page.locator("#fp-parcels title").all_text_contents()))
            # ---- motion (build step 3): only while a part is being done --------------------------
            page.wait_for_timeout(400)
            moving = page.evaluate("""() => document.getAnimations().filter(a => a instanceof CSSAnimation).map(a => a.animationName)""")
            check("while tidy is being done the belt, the parcel in hand and tidy's own brush move, and nothing else",
                  sorted(set(moving)) == ["fp-feed", "fp-roll", "fp-spin"] and len(moving) == 3, str(moving))
            if a.shots:
                for k in range(4):
                    page.locator("#fp-svg").screenshot(path=os.path.join(a.shots, "f-motion-%d.png" % k))
                    page.wait_for_timeout(350)
            page.evaluate("""() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                document.dispatchEvent(new Event('visibilitychange')); }""")
            page.wait_for_timeout(200)
            check("while the tab is hidden nothing moves", page.evaluate("() => document.getAnimations().filter(a => a instanceof CSSAnimation).length") == 0)
            page.evaluate("""() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                document.dispatchEvent(new Event('visibilitychange')); }""")
            page.wait_for_timeout(200)
            check("and it moves again when the tab is shown", page.evaluate("() => document.getAnimations().filter(a => a instanceof CSSAnimation).length") == 3)
            page.emulate_media(reduced_motion="reduce")
            page.wait_for_timeout(200)
            check("where the computer asks for reduced motion, nothing moves while the run is going, and tidy is still amber",
                  page.evaluate("() => document.getAnimations().length") == 0 and "fp-doing" in page.get_attribute("#fp-6", "class"))
            page.emulate_media(reduced_motion="no-preference")
            page.unroute("**/prep/run")
            page.unroute("**/prep/status")
            # the run, for real, with the stand-in model, to its end
            cfg = lm.Config(lm.config_path(server.machine))
            cfg.setup()
            fake = Fake("good", key=cfg.key)
            cfg.setup(fake.url)
            try:
                server.post(P + "prep/run", {"action": "start"})
                end = time.time() + 600
                while time.time() < end and server.get(P + "prep/run")["running"]:
                    time.sleep(2)
                last = server.get(P + "prep/run")["last"]
                check("the run with the stand-in model finished", bool(last and last.get("ok")), str(last)[:200])
                same("6-a-run-finished")
                show("factory")
                check("a run finished: every machine half faded with its lamp, the report a button, nothing in colour",
                      page.locator("#fp-svg .fp-st.fp-done").count() >= 9 and page.get_attribute("#fp-11", "data-part") == "all"
                      and page.locator("#fp-svg .fp-st.fp-doing, #fp-svg .fp-st.fp-failed").count() == 0)
                stopped = copy.deepcopy(server.get(P + "prep/run"))
                stopped["last"]["ok"] = False
                stopped["last"]["stopped at"] = "qdpx"
                for k in ("qdpx", "site"):
                    stopped["last"].get("parts", {}).pop(k, None)
                    stopped["last"].get("seconds for each part", {}).pop(k, None)
                same("5-a-run-stopped", run=stopped)
                alone = dict(stopped, running=True, only="twins", inner=2, inner_of=4, piece=0, pieces=0, done=0, of=1, what="making the anonymised copies, 3 of 4")
                same("7-one-part-by-itself", run=alone)
            finally:
                fake.stop()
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
