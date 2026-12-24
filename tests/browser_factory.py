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
from test_app import Server, lets_in    # noqa: E402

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
            lets_in(browser, lambda: [server])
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
            check("6.1.1: where nothing is chosen the page is Both, side by side", page.locator("#factory").count() == 1
                  and "workflow_display" not in machine_file())
            page.goto(base + "#/p/%s/settings" % pid)
            page.wait_for_selector("#sd-card")
            check("the Settings page has the choice, with its i button, Both, side by side chosen",
                  W("settings.display.heading") in page.locator("#sd-card h2").inner_text()
                  and page.locator('#sd-card button.info').count() == 1
                  and page.locator('input[name="sd-display"][value="both"]').is_checked())
            page.click('#sd-card button.info')
            check("its pop-up opens", page.locator("#se-i-display").is_visible()
                  and W("settings.display.pop-up-title") in page.locator("#se-i-display").inner_text())
            page.keyboard.press("Escape")
            page.check('input[name="sd-display"][value="factory"]')
            page.wait_for_function("() => document.querySelector('#toast') && !document.querySelector('#toast').hidden")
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
            page.wait_for_function("() => document.querySelector('#toast') && !document.querySelector('#toast').hidden")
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
                page.wait_for_function("() => document.querySelector('#run-parts li')")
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
            # 3.6.7: the picture replaces the cards. At first no card is shown; a station shows its card alone.
            CARDS = ("#wf-store", "#st-1", "#st-2", "#st-3", "#st-side", "#st-gate", "#st-bundle")

            def shown():
                return [x for x in CARDS if page.locator(x).is_visible()]
            check("the picture replaces the cards: every card is on the page, none is shown",
                  all(page.locator(x).count() == 1 for x in CARDS) and shown() == [] and not page.locator("#run-parts").is_visible(), str(shown()))
            check("the notices above the picture are still shown", page.locator("#wf-need").count() == 1)
            ok = True
            for i in range(8):
                page.dispatch_event("#fp-%d" % (i + 3), "click")
                ok = ok and page.locator("#part-%d" % i).is_visible() and shown() == ["#st-3"]
            check("a click on each machine shows step 4's card alone, with that part's panel open", ok, str(shown()))
            page.dispatch_event("#fp-10", "click")
            check("a second click on the same machine closes it", shown() == [] and page.locator("#stages .stage:not([hidden])").count() == 0)
            page.focus("#fp-6")
            page.keyboard.press("Enter")
            check("a machine answers to the keyboard as a segment does", page.locator("#part-3").is_visible())
            page.keyboard.press("Enter")
            check("the report's station is not a button until a run has ended", page.get_attribute("#fp-11", "data-part") is None)
            check("each machine says what its segment says when the pointer rests on it",
                  page.locator("#fp-t-6").text_content() == page.evaluate("document.querySelector('#run-parts li[data-part=\"3\"]').title"))
            page.dispatch_event("#fp-2", "click")
            check("a click on a workbench shows its card alone, open", shown() == ["#st-2"] and "folded" not in (page.get_attribute("#st-2", "class") or ""), str(shown()))
            page.dispatch_event("#fp-0", "click")
            check("a click on another station shows that card instead", shown() == ["#wf-store"], str(shown()))
            page.dispatch_event("#fp-svg .fp-step4", "click")
            check("a click on 4 Build the project shows step 4's card, with Start the run", shown() == ["#st-3"], str(shown()))
            page.dispatch_event("#fp-dock-bundle", "click")
            check("a click on a dock shows its card alone", shown() == ["#st-bundle"], str(shown()))
            page.dispatch_event("#fp-dock-nvivo", "click")
            check("the dock of the NVivo file with recordings opens it, under qdpx", page.locator("#opt-nv").is_visible() and shown() == ["#st-3"])
            page.click("#now .go") if page.locator("#now .go").count() else None
            check("the Now line's Go to button shows the card it names", len(shown()) == 1, str(shown()))

            def fits():
                return page.evaluate("""() => { const r = document.querySelector('#fp-svg').getBoundingClientRect();
                    return r.width > 0 && r.bottom <= innerHeight + 1 && r.right <= innerWidth + 1 ? Math.round(r.height) : 0; }""")
            page.evaluate("scrollTo(0, 0)")
            sizes = []
            for w, h in ((1280, 900), (1920, 1080), (900, 700), (640, 900), (500, 600)):
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(250)
                page.evaluate("scrollTo(0, 0)")
                sizes.append(fits())
                if a.shots and (w, h) in ((1920, 1080), (500, 600)):
                    page.screenshot(path=os.path.join(a.shots, "f-window-%dx%d.png" % (w, h)))
            check("in every shape of window the whole picture is in view, growing and shrinking with it",
                  all(sizes) and sizes[1] > sizes[0] > sizes[2] and sizes[4] < sizes[2], str(sizes))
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
            # the four belts and the chains of the three lifts roll; the wheels of the three lifts and tidy's brush spin
            check("while tidy is being done the belts, the lifts and tidy's own brush move, and nothing else",
                  sorted(moving) == ["fp-roll"] * 7 + ["fp-spin"] * 4, str(moving))
            where = "() => [...document.querySelectorAll('#fp-parcels > *')].map(e => e.getAttribute('transform')).join(' ')"
            before = page.evaluate(where)
            page.wait_for_timeout(400)
            check("and the parcels and the lifts' carriers run with the belt, still eleven parcels and one in hand",
                  page.evaluate(where) != before and page.locator("#fp-parcels .fp-parcel").count() == 11 and page.locator("#fp-parcels .fp-inhand").count() == 1)
            check("a parcel tidy has finished goes down the lift after it on a carrier, and the lift's other carriers are empty",
                  page.locator("#fp-parcels .fp-parcel.fp-in-lift").count() >= 1 and page.locator("#fp-parcels > .fp-carrier-empty").count() >= 8)
            if a.shots:
                for k in range(4):
                    page.locator("#fp-svg").screenshot(path=os.path.join(a.shots, "f-motion-%d.png" % k))
                    page.wait_for_timeout(350)
            page.evaluate("""() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                document.dispatchEvent(new Event('visibilitychange')); }""")
            page.wait_for_timeout(200)
            check("while the tab is hidden nothing moves", page.evaluate("() => document.getAnimations().filter(a => a instanceof CSSAnimation).length") == 0)
            before = page.evaluate(where)
            page.wait_for_timeout(300)
            check("nor the parcels", page.evaluate(where) == before)
            page.evaluate("""() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                document.dispatchEvent(new Event('visibilitychange')); }""")
            page.wait_for_timeout(200)
            check("and it moves again when the tab is shown", page.evaluate("() => document.getAnimations().filter(a => a instanceof CSSAnimation).length") == 11)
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
                site = dict(alone, only="site", inner=1, what="making the pages")
                same("8-the-site-by-itself", run=site, then=lambda: check(
                    "the site counts its steps, and the interviews still run through it as parcels, none in hand, none numbered",
                    page.locator("#fp-parcels .fp-parcel").count() == 11 and page.locator("#fp-parcels .fp-inhand").count() == 0
                    and all(t.endswith(" in the project") and not t.startswith("0") for t in page.locator("#fp-parcels title").all_text_contents())))
            finally:
                fake.stop()
            # ---- 3.6.8: both side by side ------------------------------------------------------------
            page.set_viewport_size({"width": 1800, "height": 1000})
            show("both")
            halves = page.evaluate("""() => { const l = document.querySelector('.fp-left').getBoundingClientRect(),
                r = document.querySelector('.fp-right').getBoundingClientRect(), m = document.querySelector('#main').getBoundingClientRect();
                const s = document.querySelector('#fp-svg').getBoundingClientRect();
                return [Math.round(l.width), Math.round(r.width), Math.round(m.width), innerWidth, l.right <= r.left,
                        Math.round(s.width), Math.round(s.width / s.height * 1000), Math.round(s.bottom), innerHeight]; }""")
            # 5.0.0 (Adam): no empty space beside the picture: its column is as wide as the picture, never more than half
            # the page, and the words and bars have the rest (two equal halves from 3.6.8 until then)
            check("side by side: words and bars on the left, the picture on the right in a column of its own width, the page the width of the window",
                  halves[4] and halves[1] == halves[5] and halves[1] <= halves[0] + 2 and halves[2] >= halves[3] - 40
                  and abs(halves[6] - round(698 / 872 * 1000)) < 6 and halves[7] <= halves[8], str(halves))
            page.set_viewport_size({"width": 1000, "height": 1000})
            page.wait_for_timeout(200)
            narrow = page.evaluate("""() => { const l = document.querySelector('.fp-left').getBoundingClientRect(),
                r = document.querySelector('.fp-right').getBoundingClientRect(), s = document.querySelector('#fp-svg').getBoundingClientRect();
                return [Math.round(l.width), Math.round(r.width), Math.round(s.width), Math.round(s.width / s.height * 1000)]; }""")
            check("side by side in a narrow window: the picture has half the page at most, its shape kept, nothing empty beside it",
                  narrow[1] == narrow[2] and narrow[1] <= narrow[0] + 2 and abs(narrow[3] - round(698 / 872 * 1000)) < 6, str(narrow))
            page.set_viewport_size({"width": 1800, "height": 1000})
            page.wait_for_timeout(200)
            # 5.0.0 (Adam): with the cards closed, the foot of the last card is level with the foot of the picture, the space
            # between the cards the same between each, whatever the window's height
            level = []
            for hh in (930, 760, 1150):            # 930: this laptop's window at its largest
                page.set_viewport_size({"width": 1707 if hh == 930 else 1800, "height": hh})
                page.click('[data-foldpage="1"]')
                page.wait_for_timeout(300)
                if a.shots:
                    page.screenshot(path=os.path.join(a.shots, "f-both-closed-%d.png" % hh))
                level.append(page.evaluate("""() => { const c = [...document.querySelectorAll('.fp-left .card.wf')].filter(x => x.offsetParent),
                    r = c.map(x => x.getBoundingClientRect()), s = document.querySelector('#fp-svg').getBoundingClientRect(),
                    g = r.slice(1).map((x, i) => Math.round((x.top - r[i].bottom) * 10) / 10);
                    p = c.map(x => parseFloat(getComputedStyle(x).paddingTop)), pad = Math.round(p[0] * 10) / 10;
                    return [Math.round(r[r.length - 1].bottom - s.bottom), Math.max(...g) - Math.min(...g) <= 1, Math.min(...g) >= 3, c.length,
                            pad, Math.max(...p) - Math.min(...p) <= 0.1, g[0]]; }"""))
            check("side by side: the last card's foot is level with the picture's at every height of the window, the cards evenly spaced",
                  all(abs(v[0]) <= 2 and v[1] and v[2] and v[3] == 7 for v in level), str(level))
            # the room is shared in balance: the space above and below a card's heading is the space between two cards,
            # from 8 to 30 pixels, and it grows with the window
            check("side by side: the space inside a card and the space between cards are in balance, and both grow with the window",
                  all(v[5] and 8 <= v[4] <= 30 and (abs(v[4] - v[6]) <= 1 or v[4] in (8, 30)) for v in level)
                  and level[1][4] < level[0][4] < level[2][4], str(level))
            # 5.0.3 (Adam): each gate stands with the belt in its middle, where the belt goes through its wall
            gates = page.evaluate("""() => { const belt = document.querySelector('#fp-belt'), n = belt.getTotalLength();
                return [['#fp-gate-1', 380], ['#fp-gate-2', 605]].map(([q, wall]) => { let best = 0, far = 1e9;
                    for (let l = 0; l <= n; l += 0.5) { const p = belt.getPointAtLength(l), d = Math.abs(p.y - wall); if (d < far && (q === '#fp-gate-1' ? p.x < 100 : p.x > 600)) { far = d; best = p.x; } }
                    const b = document.querySelector(q).getBBox(); return Math.round((b.x + b.width / 2 - best) * 10) / 10; }); }""")
            check("each gate of the picture stands with the belt in its middle", all(abs(g) <= 0.5 for g in gates), str(gates))
            # 5.0.0 (Adam): where the attention is among the cards, it is in the picture too: darker, with thicker lines
            lit = "() => [...document.querySelectorAll('#fp-svg [data-focus]:not(.fp-back)')].map(g => g.id || g.getAttribute('class').split(' ')[0]).sort().join(' ')"
            page.mouse.move(5, 5)
            none = page.evaluate(lit)
            page.click('#st-1 > h2')
            page.mouse.move(5, 5)
            page.wait_for_timeout(200)
            one = page.evaluate(lit)
            thick = page.evaluate("() => ['#fp-b-1 .fp-person', '#fp-b-2 .fp-person'].map(q => parseFloat(getComputedStyle(document.querySelector(q)).strokeWidth))")
            page.hover('#st-side > h2')
            other = page.evaluate(lit)
            page.mouse.move(5, 5)
            back = page.evaluate(lit)
            page.click('#st-3 > h2')
            page.mouse.move(5, 5)
            page.wait_for_timeout(200)
            run = page.evaluate(lit)
            # step 4 open and no one part in hand: the run's stretch of the belt and nothing else; a part of the bar under
            # the pointer, or pressed, is its one machine
            page.hover('#run-parts li[data-part="0"]')
            hover_model = page.evaluate(lit)
            page.hover('#run-parts li[data-part="3"]')
            hover_tidy = page.evaluate(lit)
            page.mouse.move(5, 5)
            away = page.evaluate(lit)
            page.click('#run-parts li[data-part="1"]')
            page.hover('#st-3 > h2 .wf-name')            # off the bar, still on the card
            page.wait_for_timeout(200)
            pressed = page.evaluate(lit)
            page.mouse.move(5, 5)                        # off the card: all nine again, though the part's panel is still open
            page.wait_for_timeout(200)
            left_card = page.evaluate(lit)
            still_open = page.locator('#run-parts li.sel[data-part="1"]').count()
            page.click('#run-parts li[data-part="1"]')
            page.mouse.move(5, 5)
            page.wait_for_timeout(200)
            released = page.evaluate(lit)
            check("side by side: within step 4 a part under the pointer, or pressed, is its one machine; once the card is left, all nine again",
                  [hover_model, hover_tidy, away, pressed, left_card, still_open, released] == ["fp-3", "fp-6", run, "fp-4", run, 1, run],
                  str([hover_model, hover_tidy, away, pressed, left_card, still_open, released]))
            page.hover('#fp-dock-gate')
            hot = page.evaluate("() => [...document.querySelectorAll('.card.wf[data-hot]')].map(c => c.id).join(' ')")
            page.mouse.move(5, 5)
            check("side by side: the open card's station is drawn darker with thicker lines; the pointer on another card does it for that one; step 4 is the run's machines",
                  none == "" and one == "fp-1" and other == "fp-dock-side" and back == "fp-1" and thick[0] >= 2 > thick[1]
                  and run == " ".join(sorted("fp-%d" % k for k in range(3, 12))), str([none, one, other, back, run, thick]))
            check("side by side: the pointer on a station marks its card", hot == "st-gate"
                  and page.evaluate("document.querySelectorAll('.card.wf[data-hot]').length") == 0, hot)
            if a.shots:
                page.screenshot(path=os.path.join(a.shots, "f-both-focus-step4.png"))
                page.hover('#run-parts li[data-part="3"]')
                page.screenshot(path=os.path.join(a.shots, "f-both-focus-part.png"))
                page.mouse.move(5, 5)
                page.click('#st-1 > h2')
                page.mouse.move(5, 5)
                page.wait_for_timeout(200)
                page.screenshot(path=os.path.join(a.shots, "f-both-focus.png"))
            page.click('[data-foldpage="0"]')
            page.wait_for_timeout(300)
            over = page.evaluate("""() => { const c = [...document.querySelectorAll('.fp-left .card.wf')].filter(x => x.offsetParent),
                r = c.map(x => x.getBoundingClientRect()); return Math.round(r[1].top - r[0].bottom); }""")
            check("side by side: with the cards open and taller than the picture they keep their usual space", 8 <= over <= 12, str(over))
            page.set_viewport_size({"width": 1800, "height": 1000})
            page.click('[data-foldpage="1"]')
            page.click('#st-3 > h2')
            page.wait_for_timeout(300)
            check("side by side: the Now line, the cards and the bar are shown on the left",
                  page.locator(".fp-left #now").is_visible() and page.locator(".fp-left #run-parts").count() == 1
                  and all(page.locator(".fp-left " + x).is_visible() for x in ("#wf-store", "#st-1", "#st-2", "#st-3")))
            check("side by side: the bar and the picture say the same", bar()[0][:9] == picture()[0], "%s | %s" % (bar()[0], picture()[0]))
            page.evaluate("scrollTo(0, 0)")
            check("side by side: the whole picture is in view", page.evaluate("""() => { const r = document.querySelector('#fp-svg').getBoundingClientRect();
                return r.height > 300 && r.bottom <= innerHeight + 1; }"""))
            page.dispatch_event("#fp-6", "click")
            check("side by side: a click on a machine opens its part's panel in step 4 on the left", page.locator(".fp-left #part-3").is_visible())
            page.evaluate("scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(300)
            check("side by side: the picture stays in view while the left half scrolls", page.evaluate("""() => { const r = document.querySelector('#fp-svg').getBoundingClientRect();
                return r.top >= 0 && r.bottom <= innerHeight + 1; }"""))
            if a.shots:
                page.evaluate("scrollTo(0, 0)")
                page.screenshot(path=os.path.join(a.shots, "f-both-1800x1000.png"))
            # ---- 6.3.0: the two size buttons in the top bar ---------------------------------------------
            page.evaluate("scrollTo(0, 0)")
            fits = "() => { const r = document.querySelector('#fp-svg').getBoundingClientRect(); return r.height > 300 && r.bottom <= innerHeight + 1 && r.right <= innerWidth + 1; }"
            order = page.evaluate("[...document.querySelector('#top').children].map(e => e.id || e.className)")
            check("6.3.0: the - and + buttons stand just to the left of 'runs on this computer'", order.index("zoom") + 1 == order.index("anon"), str(order))
            name_h = lambda: page.evaluate("document.querySelector('#st-1 .wf-name').getBoundingClientRect().height")
            h100 = name_h()
            page.click("#zoom-in"); page.click("#zoom-in")
            page.wait_for_timeout(300)
            check("6.3.0: + twice makes the page a quarter larger, and the whole picture is still in view",
                  abs(name_h() / h100 - 1.25) < 0.03 and page.evaluate(fits) and "125%" in page.get_attribute("#zoom-in", "title"), "%s %s" % (name_h() / h100, page.evaluate(fits)))
            if a.shots:
                page.screenshot(path=os.path.join(a.shots, "f-zoom-125.png"))
            page.reload()
            page.wait_for_selector("#fp-svg")
            page.wait_for_timeout(300)
            check("6.3.0: the size is kept when the page is opened again", abs(name_h() / h100 - 1.25) < 0.03 and page.evaluate(fits))
            for k in range(4):
                page.click("#zoom-out")
            page.wait_for_timeout(300)
            check("6.3.0: - four times makes it 80%, and the picture fills the height it is given",
                  abs(name_h() / h100 - 0.8) < 0.03 and page.evaluate(fits)
                  and page.evaluate("document.querySelector('#fp-svg').getBoundingClientRect().bottom > innerHeight - 80"), str(name_h() / h100))
            if a.shots:
                page.screenshot(path=os.path.join(a.shots, "f-zoom-80.png"))
            page.click("#zoom-in"); page.click("#zoom-in")
            page.wait_for_timeout(300)
            check("6.3.0: and back at 100% the page is as it was", abs(name_h() / h100 - 1) < 0.01 and page.evaluate("document.documentElement.style.zoom") == "" and page.evaluate(fits))
            def open_cards():
                return page.evaluate("[...document.querySelectorAll('#main .card.wf.foldable:not(.folded)')].map(c => c.id)")
            page.dispatch_event("#fp-1", "click")
            page.wait_for_timeout(200)
            check("3.6.11 side by side: a station opens its card on the left and closes the others", open_cards() == ["st-1"], str(open_cards()))
            page.click("#fp-b-2 .fp-person")
            page.wait_for_timeout(200)
            check("3.6.12: a click on the drawing of a workbench (step 3) opens its card", open_cards() == ["st-2"], str(open_cards()))
            page.click("#fp-b-1 .fp-person")
            page.wait_for_timeout(200)
            check("3.6.12: a click on the drawing of a workbench (step 2) opens its card", open_cards() == ["st-1"], str(open_cards()))
            # ---- 3.6.13: step 3's station works while the table is built ---------------------------
            page.dispatch_event("#fp-2", "click")
            page.wait_for_timeout(200)
            held = []
            page.route("**/prep/build", lambda rt: held.append(rt))
            page.click('#st-2 [data-act="build"]')
            page.wait_for_function("() => document.querySelector('#fp-2').classList.contains('fp-doing')", timeout=10000)
            moving = page.evaluate("""() => [document.querySelector('#fp-picture').classList.contains('fp-moving'),
                getComputedStyle(document.querySelector('#fp-b-2 .fp-m-tick')).animationName]""")
            check("3.6.13: while the table is built, station 3 is amber and its tick is drawn over and over", moving == [True, "fp-tick"], str(moving))
            check("and while the table is built the parcels run through its station, none in hand",
                  page.locator("#fp-parcels .fp-parcel").count() > 0 and page.locator("#fp-parcels .fp-inhand").count() == 0)
            for _ in range(50):
                if held: break
                page.wait_for_timeout(100)
            held[0].continue_()
            page.wait_for_function("() => !document.querySelector('#fp-2').classList.contains('fp-doing')", timeout=120000)
            page.unroute("**/prep/build")
            check("3.6.13: when the table is built, station 3 stops", not page.evaluate("document.querySelector('#fp-picture').classList.contains('fp-moving')"))
            # ---- 3.6.14: step 2's station works while the names are found ---------------------------
            page.dispatch_event("#fp-1", "click")
            page.wait_for_timeout(200)
            held = []
            page.route("**/prep/scan", lambda rt: held.append(rt))
            page.click('#st-1 [data-act="scan"]')
            page.wait_for_function("() => document.querySelector('#fp-1').classList.contains('fp-doing')", timeout=10000)
            moving = page.evaluate("""() => [document.querySelector('#fp-picture').classList.contains('fp-moving'),
                getComputedStyle(document.querySelector('#fp-b-1 .fp-m-sweep')).animationName]""")
            check("3.6.14: while the names are found, station 2 is amber and its glass sweeps", moving == [True, "fp-sweep"], str(moving))
            check("and while the names are found the parcels run through its station, none in hand",
                  page.locator("#fp-parcels .fp-parcel").count() > 0 and page.locator("#fp-parcels .fp-inhand").count() == 0)
            for _ in range(50):
                if held: break
                page.wait_for_timeout(100)
            held[0].continue_()
            page.wait_for_function("() => !document.querySelector('#fp-1').classList.contains('fp-doing')", timeout=120000)
            page.unroute("**/prep/scan")
            check("3.6.14: when the names are found, station 2 stops", not page.evaluate("document.querySelector('#fp-picture').classList.contains('fp-moving')"))
            # ---- 3.6.15: step 1's station works while the inbox is sorted ---------------------------
            page.dispatch_event("#fp-0", "click")
            page.wait_for_timeout(200)
            held = []
            page.route("**/prep/sort", lambda rt: held.append(rt))
            page.click('#wf-store [data-act="sort"]')
            page.wait_for_function("() => document.querySelector('#fp-0').classList.contains('fp-doing')", timeout=10000)
            moving = page.evaluate("""() => [document.querySelector('#fp-picture').classList.contains('fp-moving'),
                getComputedStyle(document.querySelector('#fp-0 .fp-m-drop')).animationName]""")
            check("3.6.15: while the inbox is sorted, station 1 is amber and a sheet drops into its hopper", moving == [True, "fp-drop"], str(moving))
            check("and while the inbox is sorted the parcels run through its station, none in hand",
                  page.locator("#fp-parcels .fp-parcel").count() > 0 and page.locator("#fp-parcels .fp-inhand").count() == 0)
            for _ in range(50):
                if held: break
                page.wait_for_timeout(100)
            held[0].continue_()
            page.wait_for_function("() => !document.querySelector('#fp-0').classList.contains('fp-doing')", timeout=120000)
            page.unroute("**/prep/sort")
            check("3.6.15: when the inbox is sorted, station 1 stops", not page.evaluate("document.querySelector('#fp-picture').classList.contains('fp-moving')"))
            held = []
            page.route("**/inbox/upload", lambda rt: held.append(rt))
            up = os.path.join(a.shots, "x-upload.vtt")
            open(up, "w").write("WEBVTT\n")
            page.set_input_files("#up-files", up)
            page.wait_for_function("() => document.querySelector('#fp-0').classList.contains('fp-doing')", timeout=10000)
            check("3.6.15: while Zoom files are added, station 1 is amber", True)
            for _ in range(50):
                if held: break
                page.wait_for_timeout(100)
            held[0].fulfill(status=400, json={"error": "a check's stand-in"})
            page.wait_for_function("() => !document.querySelector('#fp-0').classList.contains('fp-doing')", timeout=60000)
            page.unroute("**/inbox/upload")
            check("3.6.15: when the files are in, station 1 stops", True)
            # ---- 3.6.11: one card open at a time, but for Expand all ---------------------------
            page.set_viewport_size({"width": 1280, "height": 900})
            show("words")
            check("the page opens with one card open at most", len(open_cards()) <= 1, str(open_cards()))
            page.click('[data-foldpage="0"]')
            check("Expand all opens every card and what is inside them",
                  len(open_cards()) == 7 and page.evaluate("[...document.querySelectorAll('#main .card.wf details')].every(d => d.open)"), str(open_cards()))
            page.click('[data-foldpage="1"]')
            check("Collapse all closes every card and what is inside them",
                  open_cards() == [] and page.evaluate("[...document.querySelectorAll('#main .card.wf details')].every(d => !d.open)"))
            page.click("#st-1 > h2")
            page.click("#st-3 > h2")
            check("opening one card by its heading closes the one that was open", open_cards() == ["st-3"], str(open_cards()))
            page.click('#now [data-goto]')
            page.wait_for_timeout(200)
            check("a Go to button opens its card and closes the others", len(open_cards()) == 1, str(open_cards()))
            server.post("/api/display", {"workflow": "words"})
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
