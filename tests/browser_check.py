#!/usr/bin/env python3
"""browser_check.py - drive Qualcite's Workflow page, and a site it builds, in a
headless browser, on the synthetic study, on spare ports. Not part of `unittest
discover`: it needs Playwright and a Chrome or Chromium on this computer.

    python -B tests/browser_check.py [--shots FOLDER]

Prints one line per check and exits 1 if any failed. Nothing here reads a real
study. The checks of the interface as it was before 1.0.0 (nine pages) are kept
in tests/archive for reference; they are not run.
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import time

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
import localmodel as lm                 # noqa: E402
import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
import qdpx                             # noqa: E402
import unattended                       # noqa: E402
import wording                          # noqa: E402
from fake_model import Fake             # noqa: E402
from fake_provider import Provider      # noqa: E402
from test_app import Server, Site, leaks_in, lets_in       # noqa: E402

RESULTS = []
W = wording.text            # an entry of app/ui/wording.txt as it reads on the page (3.6.0): the words the checks expect


def HW(name):
    """An entry of app/ui/help.txt as it reads on the page (3.6.1)."""
    import html as _h
    return _h.unescape(re.sub(r"<[^>]+>", "", wording.page("help")["words"].get(name, "[%s]" % name)))


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    print("%s  %s%s" % ("ok  " if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    tmp = tempfile.mkdtemp(prefix="qualcite-browser-")
    p = syn.build(os.path.join(tmp, "study"), "raw", quiet=True)
    # Gatehouse keeps its settings and key on the computer; for the checks, in a place of their own
    os.environ["QUALCITE_GATEHOUSE_SETTINGS"] = os.path.join(tmp, "this-computer", "Qualcite-gatehouse")
    # the words of the pages are read from a copy of wording.txt, so that a check can change them (3.6.0)
    words_file = os.path.join(tmp, "wording.txt")
    shutil.copyfile(wording.FILE, words_file)
    os.environ[wording.ENV] = words_file
    help_file = os.path.join(tmp, "help.txt")
    shutil.copyfile(wording.HELP, help_file)
    os.environ[wording.HELP_ENV] = help_file
    server = Server(p["machine"])
    server.post("/api/display", {"workflow": "words"})     # this file checks Words and bars; since 6.1.1 a new computer shows both
    base = "http://localhost:%d/" % server.port
    pid = model.Project(p["root"]).id
    P = "/api/p/%s/" % pid
    errors, site = [], None
    have_lxml = qdpx.validator().available()

    def shot(page, name):
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
            page.screenshot(path=os.path.join(a.shots, name + ".png"), full_page=True)

    try:
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(channel="chrome", args=["--autoplay-policy=no-user-gesture-required"])
            except Exception:
                browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
            lets_in(browser, server)                     # 6.4.0: each page holds the key a ticket gave
            page = browser.new_page(viewport={"width": 1380, "height": 900})
            # a refusal (status 400) is an answer the page shows, not a fault; Chrome logs it all the same
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "status of 400" not in m.text else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            outside = []
            page.on("request", lambda r: outside.append(r.url) if not r.url.startswith(base) else None)
            page.on("dialog", lambda d: d.accept())

            def text(sel):
                return page.locator(sel).inner_text()

            def state(n):
                return text("#ss-%s" % n)

            def act(selector, wait_for):
                page.click(selector)
                page.wait_for_selector(wait_for, timeout=120000)

            def done(n):
                """Wait until step n has said what it counted."""
                page.wait_for_selector("#sc-%s:not([hidden])" % n, timeout=120000)
                return text("#sc-%s" % n)

            def unfold():
                """The page opens as a list of steps with only the next one open. The checks below
                reach into every step, so they open them all, and every optional part."""
                page.wait_for_selector("#now")
                page.evaluate("""() => { document.querySelector('[data-foldpage="0"]').click();
                    document.querySelectorAll('#main details.opt').forEach(d => { d.open = true; });
                    document.querySelectorAll('#stages .stage').forEach(d => { d.hidden = false; }); }""")

            def fresh(url, reload=False):
                """Go to a Workflow address and open everything, once the page has been drawn afresh."""
                page.evaluate("() => { const e = document.querySelector('#st-1'); if (e) e.dataset.old = '1'; }")
                if page.url == url and not reload:           # already there: nothing is drawn afresh
                    return unfold()
                page.goto(url)
                if reload:
                    page.reload()
                page.wait_for_function("() => document.querySelector('#st-1') && !document.querySelector('#st-1').dataset.old "
                                       "&& document.querySelector('#now')", timeout=120000)
                unfold()

            # ---- one page: the workflow ---------------------------------------------
            page.goto(base + "#/p/" + pid)
            page.wait_for_selector("#now")
            page.wait_for_selector("#si-built", state="attached")
            page.wait_for_function("() => document.querySelectorAll('#main .card.wf:not(.folded), #wf-store:not(.folded)').length === 1")
            open_now = page.evaluate("document.querySelector('#main .card.wf:not(.folded), #wf-store:not(.folded)').id")
            check("the page opens as a list of steps, with only the step to do next open",
                  open_now == "st-1" and "step 2" in text("#now") and page.locator("#st-2 .body").is_hidden()
                  and page.locator("#ss-2").is_visible(), open_now + " | " + text("#now"))
            check("optional parts are closed until asked for",
                  page.evaluate("[...document.querySelectorAll('#main details.opt')].map(d => d.id + ':' + d.open).join(' ')")
                  == "opt-1:false opt-2:false opt-nv:false opt-qin:false opt-site:false opt-look:false opt-ans:false opt-rb:false opt-bundle:false")
            shot(page, "00-workflow-as-opened")
            page.click("#st-3 > h2")
            check("a click on a step's heading opens it", page.locator("#run-go").is_visible())
            page.click("#wf-store > h2")
            page.wait_for_selector("#n-with")
            with_rec, n_raw = text("#n-with"), int(text("#n-raw"))
            check("Zoom files says how many interviews in the project have a recording, and how many transcripts are not in the project yet",
                  " of " in with_rec and "in the project" in text("#b0")
                  and (page.locator("#notyet").count() == 1) == (n_raw > int(with_rec.split(" of ")[1])), with_rec + " | raw " + str(n_raw))
            page.click('#now [data-goto]')
            unfold()
            nav = [x.strip() for x in text("#nav").split("\n") if x.strip()]
            check("the project has two pages: Workflow and Settings", nav == ["Shared-Ground", W("nav.workflow.label"), W("nav.settings.label")], str(nav))
            for old in ("prepare", "handover", "ai", "codes", "search", "export", "site", "s/x"):
                fresh(base + "#/p/%s/%s" % (pid, old))
                page.wait_for_selector("#st-side")
            check("every old address of a project leads to the workflow", page.locator("#st-1").count() == 1)
            names = [page.locator("#st-%d h2" % n).inner_text().split("\n")[0] for n in range(1, 4)]
            check("four steps, in order, Zoom files the first, and no more numbered steps", [x.inner_text() for x in page.locator("#main > .card.wf > h2 .num").all()] == list("1234") + ["", ""]      # the two circles after the steps hold an icon, no + (3.6.2)
                  and page.locator(".card.wf").count() == 7 and W("step1.heading") in page.locator("#wf-store h2").inner_text(), str(names))
            order = page.evaluate("""() => [...document.querySelectorAll('#main > .zone, #main > .card.wf')].map(e => e.id || e.className)""")
            check("the main line of four steps, then the side line, then the bundle with real names, and nothing else",
                  order == ["zone yours", "wf-store", "st-1", "st-2", "st-3", "st-side", "st-gate", "st-bundle"], str(order))
            # 3.5.3 (Adam): no 'Optional' banner above these cards; each has its banner's colour and words
            opts = page.evaluate("""() => ['st-side', 'st-gate', 'st-bundle'].map(id => { const c = document.getElementById(id),
                o = c.querySelector(':scope > h2 .wf-opt'), h = c.querySelector(':scope > h2').getBoundingClientRect(), r = o.getBoundingClientRect();
                return [c.className.split(' ').filter(x => x.startsWith('opt-')).join(), o.lastChild.textContent.trim(),
                        getComputedStyle(c).borderLeftColor + ' ' + getComputedStyle(o).backgroundColor, Math.round(h.right - r.right)]; })""")
            # 5.0.0: the card is white, as every card; its sign is a stripe down its left side and the colour behind its words
            check("each optional card has its sign as a stripe and behind its words, the words at the right of its heading",
                  [o[:2] for o in opts] == [["opt-lock", W("optional.anonymised.label")], ["opt-lock", W("optional.anonymised.label")],
                                            ["opt-real", W("optional.real-names.label")]]
                  and [o[2] for o in opts] == ["rgb(217, 119, 6) rgb(253, 242, 216)"] * 2 + ["rgb(194, 65, 12) rgb(253, 238, 230)"]
                  and all(o[3] == 0 for o in opts), str(opts))
            # 5.0.0: the four numbered cards are white, as every card (light green from 3.5.4 until then): green says done, and nothing else
            greens = page.evaluate("() => ['wf-store', 'st-1', 'st-2', 'st-3'].map(id => getComputedStyle(document.getElementById(id)).backgroundColor)")
            check("the four numbered steps are white cards", greens == ["rgb(255, 255, 255)"] * 4, str(greens))
            sizes = page.evaluate("() => ['#st-side > h2 .num', '#st-gate > h2 svg.gate-icon', '#st-bundle > h2 .num'].map(q => { const r = document.querySelector(q).getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height), Math.round(r.left)]; })")
            check("Gatehouse's icon is as large as the circle above it and set where it is, and the bundle's card has a circle of the same size",
                  sizes[0] == sizes[1] == sizes[2] == [26, 26, sizes[0][2]], str(sizes))
            # 3.6.2 (Adam): the two circles that held a + hold an icon each: white, in the middle of the circle, the two not the same drawing
            glyphs = page.evaluate("""() => ['#st-side', '#st-bundle'].map(q => { const n = document.querySelector(q + ' > h2 .num'), g = n.querySelector('svg.card-glyph');
                if (!g) return null; const a = n.getBoundingClientRect(), b = g.getBoundingClientRect();
                return [n.textContent.trim(), Math.round(b.width), Math.round(b.height), Math.abs((a.left + a.right) - (b.left + b.right)) < 1.01, Math.abs((a.top + a.bottom) - (b.top + b.bottom)) < 1.01,
                        getComputedStyle(g).color, g.getAttribute('aria-hidden'), g.innerHTML]; })""")
            check("the circles of Coding by an outside AI and of the export card hold an icon each, not a +: white, in the middle, two different drawings",
                  all(g and g[:7] == ["", 16, 16, True, True, "rgb(255, 255, 255)", "true"] for g in glyphs) and glyphs[0][7] != glyphs[1][7],
                  str([g and g[:7] for g in glyphs]))
            # 3.5.5 (Adam): a card's name and the smaller words after it stand on one line of writing
            lines = page.evaluate("""() => ['wf-store', 'st-1', 'st-2', 'st-3', 'st-side', 'st-bundle'].map(id => {
                const base = el => { const p = document.createElement('span'); p.style.cssText = 'display:inline-block;width:0;height:0';
                                     el.appendChild(p); const b = p.getBoundingClientRect().bottom; el.removeChild(p); return b; };
                const h = document.querySelector('#' + id + ' > h2'), n = h.querySelector('.wf-name'), w = h.querySelector('.wf-what'),
                      c = h.querySelector('.num').getBoundingClientRect(), r = n.getBoundingClientRect();
                return [Math.round((base(n) - base(w)) * 100) / 100, Math.round(((r.top + r.bottom) / 2 - (c.top + c.bottom) / 2) * 100) / 100]; })""")
            check("in each card's heading the name and the words after it stand on the same line of writing, the name still level with its circle",
                  len(lines) == 6 and all(abs(d) < 0.01 and abs(m) <= 1 for d, m in lines), str(lines))
            check("the package's card is headed as wording.txt has it",
                  W("package.heading") in page.locator("#st-bundle > h2").inner_text().split("\n")[:2], page.locator("#st-bundle > h2").inner_text())
            check("the steps are named for the main line", all(w in page.locator("#st-%d h2" % n).inner_text() for n, w in
                  ((1, W("step2.heading")), (2, W("step3.heading")), (3, W("step4.heading")))), str(names))
            # 3.6.0 (Adam): headings, sub-headings, the words on buttons and the pop-ups are read from wording.txt
            shown = page.evaluate("""() => ({h: document.querySelector('#wf-store > h2 .wf-name').textContent,
                sub: document.querySelector('#wf-store > h2 .wf-what').textContent, tip: document.querySelector('#wf-store > h2 button.info').title,
                title: document.querySelector('#p-0 .syntax-head strong').textContent, lead: document.querySelector('#p-0 p.lead').textContent,
                rows: document.querySelectorAll('#p-0 table tr').length, brackets: (document.querySelector('#main').innerHTML.match(/\\[[a-z0-9-]+(\\.[a-z0-9-]+)+\\]/g) || [])})""")
            check("a card's heading, sub-heading, i button and pop-up are the entries of wording.txt, and no entry is missing from the page",
                  [shown["h"], shown["sub"], shown["tip"], shown["title"]] == [W("step1.heading"), W("step1.sub-heading"), W("step1.pop-up-hint"), W("step1.pop-up-title")]
                  and W("step1.pop-up").startswith(shown["lead"]) and shown["rows"] == wording.words("step1.pop-up").count("<tr>") and shown["brackets"] == [], str(shown)[:300])

            def reword(whole, name, new=None):
                """The file with the first line of one entry's words changed, or with its name mistyped."""
                lines = whole.split("\n")
                i = lines.index("[%s]" % name)
                if new is None:
                    lines[i] = "[%s-mistyped]" % name
                else:
                    lines[i + 1] = new
                return "\n".join(lines)
            with open(words_file, encoding="utf-8") as f:
                as_shipped = f.read()
            changed = reword(reword(reword(reword(as_shipped, "step1.heading", "Zoom downloads"), "step1.add-files.button", "Bring files in"),
                                    "step1.pop-up-title", "About the first step"), "step1.sort.button")
            with open(words_file, "w", encoding="utf-8", newline="\r\n") as f:        # as Notepad may save it
                f.write("\ufeff" + changed)
            fresh(base + "#/p/" + pid, reload=True)
            page.wait_for_selector("#up-go")
            check("words changed in wording.txt show after the page is reloaded, with Qualcite left running",
                  "Zoom downloads" in page.locator("#wf-store > h2").inner_text() and text("#up-go") == "Bring files in"
                  and page.evaluate("document.querySelector('#p-0 .syntax-head strong').textContent") == "About the first step"
                  and W("step1.heading") == "Zoom downloads", page.locator("#wf-store > h2").inner_text())
            check("an entry whose name is gone from the file shows as that name in square brackets, and the rest of the page is as it was",
                  text('#b0 [data-act="sort"]') == "[step1.sort.button]" and W("step2.heading") in page.locator("#st-1 h2").inner_text()
                  and page.locator("#run-parts li").count() == 9, text("#b0")[-200:])
            with open(words_file, "w", encoding="utf-8", newline="\n") as f:
                f.write(as_shipped)
            fresh(base + "#/p/" + pid, reload=True)
            page.wait_for_selector("#up-go")
            check("and the words are back when the file is put back", text("#up-go") == W("step1.add-files.button") and text('#b0 [data-act="sort"]') == W("step1.sort.button")
                  and "Zoom downloads" not in text("#main"))
            page.evaluate("() => { document.querySelectorAll('#stages .stage').forEach(d => { d.hidden = true; }); }")
            check("the bar of the run is on the page before any run: eight segments, none open",
                  page.locator("#run-parts li[data-part]").count() == 8 and page.locator("#stages .stage:not([hidden])").count() == 0
                  and [x.inner_text() for x in page.locator("#run-parts .lab").all()] == ["the model", "mishearings", "apply", "tidy", "twins", "project", "qdpx", "site", "report"])
            tips = [x.get_attribute("title") for x in page.locator("#run-parts li").all()]
            check("no line of instructions under the bar; each segment says what a click gives when the pointer rests on it",
                  page.locator("#run-hint").count() == 0 and len(tips) == 9 and len(set(tips)) == 9
                  and tips[7].startswith("site: not done. Click to build the site") and "NVivo files" in tips[6]
                  and tips[8].startswith("report: not written yet") and all(t and "Click" in t or "click" in t for t in tips), str(tips[6:]))
            page.click('#run-parts li[data-part="3"]')
            check("a click on a segment opens its part underneath, with what it does and a button to do it by itself",
                  page.locator("#stages .stage:not([hidden])").count() == 1 and page.locator("#part-3").is_visible()
                  and W("step4.part.tidy.sub-heading") in text("#part-3") and text("#only-3") == W("step4.part.tidy.button") and page.locator("#only-3").is_disabled()
                  and text("#ps-3") == "no run yet" and "sel" in page.locator('#run-parts li[data-part="3"]').get_attribute("class"))
            page.click('#run-parts li[data-part="2"]')
            check("another segment takes its place; apply and project keep their own buttons",
                  page.locator("#part-2").is_visible() and not page.locator("#part-3").is_visible()
                  and page.locator("#part-2 [data-act='apply']").count() == 1 and page.locator("#part-5 [data-act='finish']").count() == 1)
            page.click('#run-parts li[data-part="2"]')
            check("a second click closes it", page.locator("#stages .stage:not([hidden])").count() == 0)
            check("the report is the last segment of the bar: grey, and not a button, until a run has ended",
                  page.locator("#run-parts li").count() == 9 and text("#run-report") == "report"
                  and page.locator("#run-report[data-part]").count() == 0 and "done" not in page.locator("#run-report").get_attribute("class")
                  and page.locator("#run-all").count() == 0 and not page.locator("#part-all").is_visible())
            unfold()
            check("the report, the site and the NVivo files are all under the bar of the run",
                  page.locator("#st-3 #part-all #b4").count() == 1 and page.locator("#st-3 #part-7 #si-open").count() == 1 and page.locator("#st-3 #part-7 #only-7").count() == 1
                  and page.locator("#si-build").count() == 0 and page.locator("#part-7 #opt-site #si-save").count() == 1 and page.locator("#st-3 #part-6 #opt-nv #nv-build").count() == 1 and page.locator("#part-6 #qx-dl").count() == 1
                  and page.locator("#part-6 #opt-qin #qi-check").count() == 1 and page.locator("#st-out").count() == 0
                  and "Results" not in text("#main"))
            check("no step 5, 6 or 7 is named anywhere on the page",
                  not [w for w in ("step 5", "step 6", "step 7", "Steps 1 to 6") if w in page.locator("#main").inner_html()])
            check("the outside second look and tidying by an outside AI are gone from the page",
                  page.locator("#job-a, #job-b, [data-act='review-ready'], [data-act='tidy-prepare'], [data-route='tidy'], [data-route='review']").count() == 0)
            check("the run cannot be started before there is a table", page.locator("#run-go").is_disabled())
            check("the line at the top says what to do first", "Find the names" in text("#now") and "Go to step 2" in text("#now"), text("#now"))
            shot(page, "01-workflow-new")

            # ---- the inbox: new downloads, sorted by kind --------------------------------
            check("the locked store shows a folder for each kind", (text("#n-raw"), text("#n-audio"), text("#n-chat"), text("#n-inbox")) == ("4", "4", "0", "0"))
            for name in ("zz-GMT20270101-010101_RecordingnewChat.vtt", "zz-GMT20270101-010101_Recording.mp4", "notes.docx"):
                with open(os.path.join(p["inbox"], name), "w", encoding="utf-8") as f:
                    f.write("x")
            page.click("[data-reload]")
            page.wait_for_function("() => document.querySelector('#n-inbox').textContent === '3'", timeout=60000)
            check("new downloads in the inbox come first", "3 new files are in the inbox" in text("#now") and "Go to step 1" in text("#now"), text("#now"))
            page.click('[data-act="sort"]')
            said = done(0)
            check("Sort the inbox files each by its kind", "chat to chat: 1" in said and "video to recordings: 1" in said and "transcripts to raw: 0" in said, said)
            check("a chat is filed as chat, not as a transcript", (text("#n-raw"), text("#n-chat"), text("#n-rec"), text("#n-inbox")) == ("4", "1", "1", "1"))
            os.remove(os.path.join(p["inbox"], "notes.docx"))
            os.remove(os.path.join(p["video"], "zz-GMT20270101-010101_Recording.mp4"))
            # ---- 3.1.0: Zoom files copied into the inbox from the page ---------------------
            page.click("[data-reload]")
            page.wait_for_function("() => document.querySelector('#n-inbox').textContent === '0'", timeout=60000)
            up = tempfile.mkdtemp(prefix="qualcite-upload-")
            ups = [os.path.join(up, n) for n in ("zy-GMT20270202-020202_Recording.mp4", "zy-notes.docx", "zz-GMT20270101-010101_RecordingnewChat.vtt")]
            for i, path in enumerate(ups):
                with open(path, "wb") as f:
                    f.write(b"x" * (300000 if i == 0 else 20))
            check("step 1 offers to add Zoom files from this computer", page.locator("#up-go").inner_text() == W("step1.add-files.button")
                  and page.locator("#up-files").is_hidden(), text("#b0")[:80])
            page.set_input_files("#up-files", ups)
            page.wait_for_selector("#up-next", timeout=60000)
            page.wait_for_function("() => document.querySelector('#n-inbox').textContent === '1'", timeout=60000)
            check("a file chosen on the page is copied into the inbox, whole", os.listdir(p["inbox"]) == ["zy-GMT20270202-020202_Recording.mp4"]
                  and os.path.getsize(os.path.join(p["inbox"], "zy-GMT20270202-020202_Recording.mp4")) == 300000, str(os.listdir(p["inbox"])))
            bad = text("#up-bad")
            check("what is not copied is listed with the reason: a kind Zoom does not make, and a name already stored",
                  text("#up-count") == "1 file copied into the inbox, 2 not copied." and "zy-notes.docx: Not a Zoom transcript" in bad
                  and "already in the store (in 'chat')" in bad and page.locator("#up-bar li").count() == 3
                  and page.locator("#up-bar li.done").count() == 1 and page.locator("#up-bar li.failed").count() == 2, text("#up-out"))
            check("the page says the originals are still where they were, and what to do next",
                  "still where they were" in text("#up-next") and "Sort the inbox" in text("#up-next") and "1 new file is in the inbox" in text("#now"), text("#up-next"))
            check("the originals are not touched", all(os.path.isfile(x) for x in ups))
            shot(page, "02b-files-added-from-the-page")
            os.remove(os.path.join(p["inbox"], "zy-GMT20270202-020202_Recording.mp4"))
            shutil.rmtree(up, ignore_errors=True)
            page.click("[data-reload]")
            page.wait_for_function("() => document.querySelector('#n-inbox').textContent === '0'", timeout=60000)

            # ---- 1 Scan, 2 Build, 3 Apply -------------------------------------------
            page.click("#now button.go")
            page.click('[data-act="scan"]')
            check("1 Scan counts the transcripts", "transcripts: 4" in done(1), text("#sc-1"))
            check("and the line moves on to the workbook", "review workbook" in text("#now") and "step 3" in text("#now"), text("#now"))
            syn.fill_review(p["review"])                       # the researcher's decisions, as made in Excel
            page.click('[data-act="build"]')
            done(2)
            check("2 Build makes the table", state(2) == "table built", state(2))
            check("the line shown while the project was being read has gone", page.locator("#wf-loading").count() == 0
                  and page.locator("#now").count() == 1)

            # ---- the model on this computer adds to the scan (version 3, build step 2) ----
            page.click("#dr-go")
            page.wait_for_selector("#toast:not([hidden])", timeout=60000)
            check("with no model set up, step 1 says so and sends nothing", "not set up" in text("#toast"), text("#toast"))
            import localmodel as lm
            from fake_model import Fake
            cfg = lm.Config(os.path.join(os.path.dirname(p["machine"]), "model.json"))
            fake = Fake("good", finds=[("shed meeting", "programme", "g-shed", "shed meeting", False),
                                       ("the hired help", "role", "g-help", "", False)])
            cfg.setup(fake.url)
            fake.key = cfg.key
            try:
                page.click("#dr-go")
                page.wait_for_selector("#pg tr[data-row]", timeout=120000)
                n_rows = page.locator("#pg tr[data-row]").count()
                check("what the model finds, and the table lacks, arrives in the list step 2 already has", n_rows == 2, str(n_rows))
                row = page.locator("#pg tr[data-row]", has_text="shed meeting").first
                check("each row is marked as the model's, and its replacement is written by Qualcite",
                      "model on this computer" in row.inner_text()
                      and row.locator("input[data-sub]").input_value() == "[programme A]", row.inner_text())
                role = page.locator("#pg tr[data-row]", has_text="the hired help").first
                check("a role is listed with no replacement: only you can word it",
                      role.locator("input[data-sub]").input_value() == "" and "say what replaces it" in role.inner_text())
                check("the line at the top asks for a decision in step 3", "need a decision" in text("#now") and "step 3" in text("#now"), text("#now"))
                check("step 1 says when it last ran, and what it counted", "Last run" in text("#dr-state")
                      and page.locator("#dr-counts").count() == 1, text("#dr-state"))
                check("no row was put into the table unasked", page.locator("#madewrap").is_hidden())
                for k in (1, 0):
                    page.locator('#pg tr[data-row] [data-sug="reject"]').first.click()
                    page.wait_for_function("() => document.querySelectorAll('#pg tr[data-row]').length === %d" % k, timeout=60000)
                check("a row of the model's is rejected like any other", True)
                # a mishearing of a name the table holds: put there by the model, waiting for review
                prep = model.Prepare(model.Project(p["root"]), model.Machine(p["machine"]))
                prep.add("Organisations", "Kessel Rich", "[neighbourhood house A]", "Local model: a mishearing, from context",
                         normal="Kestrel Ridge", source="local model", only="MC20260309_Recording.transcript.vtt#4")
                page.click("[data-reload]")
                page.wait_for_selector("#madewrap:not([hidden]) tr[data-maderow]", timeout=60000)
                made = text("#pm")
                check("a row the model put into the table is listed for review, with where it applies",
                      "Kessel Rich" in made and "Kestrel Ridge" in made and "only at 1 cue" in made.lower(), made)
                check("and the side line says nothing goes out to be coded until it is reviewed",
                      "needs checking" in text("#side-waits") and "Nothing is exported for an outside AI" in text("#side-waits"), text("#side-waits"))
                dialogs = []
                page.on("dialog", lambda d: dialogs.append(d.message))
                page.click('#pm [data-made="remove"]')
                page.wait_for_selector('#pm [data-made="undo"]', timeout=60000)
                check("Remove asks no question, and the row is out of the table",
                      not dialogs and not model.Prepare(model.Project(p["root"]), model.Machine(p["machine"])).model_rows(),
                      str(dialogs))
                page.click('#pm [data-made="undo"]')
                page.wait_for_selector("#pm tr[data-maderow]", timeout=60000)
                check("Undo puts it back", "Kessel Rich" in text("#pm") and page.locator('#pm [data-made="undo"]').count() == 0)
                # a change that cannot be made says why (2.9.25): here the row has gone from the table
                # since the page drew its list
                prep.remove_row("Organisations", "Kessel Rich")
                page.click('#pm [data-made="review"]')
                page.wait_for_function("() => document.querySelector('#toast') && !document.querySelector('#toast').hidden && /out of date/.test(document.querySelector('#toast').textContent)", timeout=60000)
                said = text("#toast")
                check("a Reviewed that could not be done says why and what to do, and the row is back on the list",
                      "back on the list" in said and "Reload the page" in said and "Kessel Rich" in text("#pm"), said)
                prep.add("Organisations", "Kessel Rich", "[neighbourhood house A]", "Local model: a mishearing, from context",
                         normal="Kestrel Ridge", source="local model", only="MC20260309_Recording.transcript.vtt#4")
                page.click("[data-reload]")
                page.wait_for_selector("#pm tr[data-maderow]", timeout=60000)
                page.click('#pm [data-made="remove"]')
                page.wait_for_selector('#pm [data-made="undo"]', timeout=60000)
            finally:
                fake.stop()
            os.remove(os.path.join(p["locked"], "draft", "suggestions.json"))      # the rest of this story is the scan's alone
            os.remove(os.path.join(p["locked"], "draft", "record.json"))
            os.remove(os.path.join(os.path.dirname(p["machine"]), "model.json"))
            page.click("[data-reload]")
            page.wait_for_function("() => document.querySelectorAll('#pg tr[data-row]').length === 0", timeout=60000)
            for sheet, term, sub in syn.REPLACE:
                server.post(P + "prep/add", {"sheet": sheet, "term": term, "substitution": sub})
            for term in syn.KEEP:
                server.post(P + "prep/add", {"sheet": "Retained verbatim", "term": term, "substitution": term})
            page.fill("#pa-sheet", "Roles and descriptions")
            page.fill("#pa-term", "post office")
            page.fill("#pa-sub", "[former workplace]")
            page.click("#pa-add")
            page.wait_for_function("() => document.querySelector('#pa-term').value === ''", timeout=60000)
            check("a row of your own goes into the table from step 2", "rows added: 1" in text("#sc-2"), text("#sc-2"))
            check("the line now asks for the run, in step 4", "start the run" in text("#now") and "step 4" in text("#now"), text("#now"))
            page.click('[data-act="apply"]')
            check("3 Apply writes the anonymised transcripts", "transcripts written: 4" in done(3), text("#sc-3"))
            check("and step 3 says the run has not been done", state(3) == "4 anonymised; not run yet", state(3))
            check("with nothing asked of the Group column", page.locator("#nogroup, #noperson").count() == 0)

            # ---- parts by themselves, and the side line ---------------------------------
            check("one part by itself does not stand in for the run", "start the run" in text("#now"), text("#now"))
            check("the folder an AI is given is the project folder", text("#ho-path") == p["root"], text("#ho-path"))
            once = page.evaluate("""() => ['finish','ai-export','sort','scan','build','apply']
                .map(a => a + ':' + document.querySelectorAll('[data-act="' + a + '"]').length).join(' ')""")
            check("every button of the workflow is there once", all(x.endswith(":1") for x in once.split()), once)
            check("the report says there has been no run", page.locator("#rp-none").count() == 1)
            page.check('input[data-route="code"][value="none"]')
            page.wait_for_function("() => document.querySelector('#ss-4d').textContent === 'by hand'", timeout=60000)
            page.click('[data-act="finish"]')
            check("the project's text is built by itself", "new: 4" in done("4c"), text("#sc-4c"))
            check("and says so", state("4c") == "4 of 4 in the project", state("4c"))
            check("coding by hand sends the researcher to the site", "site" in text("#jb-d") and page.locator('[data-act="ai-export"]').count() == 0)
            page.check('input[data-route="code"][value="claude"]')
            page.wait_for_selector('[data-act="ai-export"]', timeout=60000)
            page.click('[data-act="ai-export"]')
            check("the AI export is written from the side line", "4 interviews" in done("4d"), text("#sc-4d"))
            page.wait_for_selector("#say-code", timeout=60000)
            check("and its sentence names its instruction file", "HOW-TO-CODE.md" in text("#say-code"), text("#say-code"))
            spec = {"codebook": [{"code": "Being asked", "description": "consulted, or not, before a decision"}],
                    "codings": [{"source": "VOL_Julian", "n": 1, "whole": True, "codes": ["Being asked"]}]}
            with open(os.path.join(p["root"], "ai_export", "turns", "VOL_Julian.txt"), encoding="utf-8") as f:
                first = next(line for line in f if line.startswith("#") and line.split()[2] == "P")
            spec["codings"][0]["n"] = int(first.split()[0][1:])
            with open(os.path.join(p["root"], "ai_export", "codings.json"), "w", encoding="utf-8") as f:
                json.dump(spec, f)
            page.click("#ai-im")
            page.wait_for_selector("#ai-done", timeout=60000)
            check("Claude's codings are imported in the same place", "1 codings added" in text("#ai-done").replace("\n", " "), text("#ai-done"))
            check("the side line counts the interviews still uncoded", state("4d") == "3 waiting", state("4d"))
            page.check('input[data-route="code"][value="none"]')        # the rest will be coded by hand, on the site
            page.wait_for_function("() => document.querySelector('#ss-4d').textContent === 'by hand'", timeout=60000)
            shot(page, "02-workflow-step4")

            # ---- 6 the .qdpx file -----------------------------------------------------
            page.wait_for_function("() => (document.querySelector('#qx-written') || {textContent: ''}).textContent.indexOf('Last written') === 0 && !document.querySelector('#qx-written .pill')", timeout=60000)
            check("6: the .qdpx file keeps itself up to date, and says so under the qdpx segment",
                  page.locator("#part-6 #qx-written").count() == 1 and (not have_lxml or "valid" in text("#qx-valid")), text("#qx-status"))
            check("and is counted", "4 interviews, 1 codes, 1 codings, 2 Sets" in text("#qx-status"), text("#qx-status"))

            # ---- 5 the site: built into a folder of its own, not shown by Qualcite -----
            web = os.path.join(p["locked"], "web")
            check("5: the site's folder is in the locked store", text("#si-path") == web and text("#si-built").startswith("Not built yet"), text("#si-path"))
            check("the site cannot be opened before it is built", page.locator("#si-open").is_disabled())
            check("step 5 says the site holds real names and where it is kept",
                  "real names" in text("#si-where") and "locked store" in text("#si-where") and page.locator("#si-dir").count() == 0)
            check("the site is built by itself in one place only: its segment of the run's bar",
                  page.locator("#si-build").count() == 0 and page.locator("[data-sitebuild]").count() == 0 and text("#only-7") == W("step4.site.build.button"))
            page.click("#only-7")
            page.wait_for_selector("#si-fresh", timeout=120000)
            check("the site is built there, with its launcher",
                  os.path.isfile(os.path.join(web, "index.html")) and os.path.isfile(os.path.join(web, "Open-site.cmd"))
                  and not os.path.exists(os.path.join(p["root"], "site"))
                  and not os.path.exists(os.path.join(os.path.dirname(p["root"]), "web")), str(os.listdir(os.path.dirname(p["root"]))))
            check("and step 5 counts the real wording put back", text("#si-restored").startswith("Real wording put back in 5") and "left" not in text("#si-restored"), text("#b5"))
            check("and the line at the top still asks for the run", "start the run" in text("#now"), text("#now"))
            other = browser.new_page()
            answer = other.goto(base + "site/%s/index.html" % pid)
            check("Qualcite itself serves no page of the site", answer.status in (403, 404), str(answer.status))
            other.close()
            shot(page, "03-workflow-done")

            # ---- Help and Settings -----------------------------------------------------
            page.goto(base + "#/help")
            page.wait_for_selector(".help h2#workflow")
            toc = text("#help-toc")
            check("Help is about the main workflow, outside coding and the site", HW("help.workflow.heading") in toc and HW("help.handover.heading") in toc and HW("help.site.heading") in toc
                  and not [w for w in ("Hand-over page", "Prepare page", "AI coding page", "Sources page") if w in page.content()])
            # 3.6.1 (Adam): Help is app/ui/help.txt, laid out as wording.txt
            names = [n for n in wording.page("help")["words"] if n.endswith(".heading") and n != "help.heading"]
            got = page.evaluate("() => [...document.querySelectorAll('.help h2[id]')].map(h => [h.id, [...h.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim()])")
            check("Help's sections are those of help.txt, in its order, each with its address",
                  [g[0] for g in got] == [n.split(".")[1] for n in names] and [g[1] for g in got] == [HW(n) for n in names]
                  and text(".help h1") == HW("help.heading") and page.locator(".help ul").count() > 5 and page.locator(".help p.note").count() >= 3
                  and page.locator(".help h3#word").count() == 1, str(got[:3]))
            # 6.5.2 (Adam): each section of Help ends with a link back to the top, at the right
            page.goto(base + "#/help/keys")
            page.wait_for_selector(".help h2#keys")
            page.evaluate("document.getElementById('keys').scrollIntoView()")
            far = page.evaluate("scrollY")
            tops = page.evaluate("() => [...document.querySelectorAll('.help section.hsec')].map(s => { const a = s.lastElementChild; return [a.className, a.textContent, getComputedStyle(a).textAlign]; })")
            page.locator(".help section.hsec .totop a").last.click()
            check("each section of Help ends with a link back to the top, at the right, and it goes there",
                  len(tops) == len(names) and all(t == ["small totop", wording.text("common.back-to-top.label"), "right"] for t in tops)
                  and far > 500 and page.evaluate("scrollY") == 0, "%s %s" % (far, tops[:2]))
            with open(help_file, encoding="utf-8") as f:
                help_shipped = f.read()
            changed = help_shipped.replace("[help.places.heading]\nWhere things are kept", "[help.places.heading]\nWhere everything lives")
            changed = changed.replace("\n- **Start:** double-click", "\n- **Begin:** double-click")    # (its second line since 6.4.2)
            with open(help_file, "w", encoding="utf-8", newline="\r\n") as f:
                f.write("\ufeff" + changed)
            page.goto(base + "#/help/places")
            page.reload()
            page.wait_for_selector(".help h2#places")
            check("words changed in help.txt show after Help is reloaded, its address still leading to its section",
                  "Where everything lives" in text("#places") and "Where everything lives" in text("#help-toc") and "Begin:" in text("#start ~ ul")
                  and page.evaluate("Math.round(document.getElementById('places').getBoundingClientRect().top) < 120"), text("#help-toc")[:200])
            with open(help_file, "w", encoding="utf-8", newline="\n") as f:
                f.write(help_shipped)
            page.goto(base + "#/p/%s/settings" % pid)
            page.wait_for_selector("#st-pasteurl")
            check("Settings opens", W("settings.local-model.heading") in text("#main"))
            page.wait_for_selector("#sm-setup")
            check("the language model is not set up until asked", "Not set up on this computer yet" in text("#sm"))
            page.click("#sm-setup")
            page.wait_for_selector("#sm-words")
            check("setting up gives the words to start the server with, and not the key",
                  "--api-key-file" in text("#sm-words") and "model-key.txt" in text("#sm-words")
                  and lm.Config(lm.config_path(server.machine)).key not in page.content())
            # 5.0.0 (Adam): a server that is not running is the usual state and no fault. The card leads with whether the
            # model is ready to be used; whether it runs this minute is under the fold, in ordinary words
            check("with no server running the card raises no alarm: not ready until the files are said, never started, and no test yet",
                  page.locator("#sm-why").count() == 0 and "NO" not in text("#sm") and "Not ready" in text("#sm-start")
                  and "has not started the model" in text("#sm-last") and page.is_disabled("#sm-test")
                  and "no (it runs only while a step needs it)" in text("#sm-table"), text("#sm")[:300])
            mfake = Fake("faithful", key=lm.Config(lm.config_path(server.machine)).key)
            lm.Config(lm.config_path(server.machine)).setup(mfake.url)
            page.click("#sm-check")
            page.wait_for_function("() => document.querySelector('#sm-start') && document.querySelector('#sm-start').textContent.indexOf('Running now') === 0 && !document.querySelector('#sm-why')")
            check("with a server that wants the key the card says yes three times", text("#sm-table").count("yes") == 3, text("#sm-table"))
            check("the card asks where the server's program and the model file are, and says Qualcite cannot start it yet",
                  page.locator("#sm-server").count() == 1 and page.locator("#sm-model").count() == 1 and "cannot start" in text("#sm-start"), text("#sm-start"))
            gguf = os.path.join(tmp, "stand-in.gguf")
            open(gguf, "w").write("not a model")
            page.fill("#sm-server", sys.executable)
            page.fill("#sm-model", gguf)
            page.click("#sm-paths")
            page.wait_for_selector("#sm-cmd", state="attached", timeout=60000)
            check("with the two places saved it can, the part about the files closes, and the command is there without the key",
                  "can start the server itself" in text("#sm-start") and "--offline" in page.locator("#sm-cmd").inner_html()
                  and page.evaluate("document.querySelector('#sm-more').open") is False
                  and lm.Config(lm.config_path(server.machine)).key not in page.content(), text("#sm-start"))
            # Test the model now: the server that is running is asked what it is; the stand-in is not the model Qualcite was
            # measured with, so the test says so, and what was found is kept on the card with its time
            check("with a server running and the files said, the card says Running now and the test can be made",
                  "Running now" in text("#sm-start") and page.is_enabled("#sm-test"), text("#sm-start"))
            page.click("#sm-test")
            page.wait_for_function("() => document.querySelector('#sm-last') && document.querySelector('#sm-last').textContent.indexOf('Last tested') === 0", timeout=120000)
            check("Test the model now asks the server what it is and keeps what it found: here, not the model Qualcite was measured with",
                  "It did not pass" in text("#sm-last") and "not the model Qualcite was measured with" in text("#sm-last")
                  and "not the model" in text("#sm-name") and page.locator("#sm-why").count() == 0
                  and lm.Config(lm.config_path(server.machine)).key not in page.content(), text("#sm-last"))
            mfake.stop()
            page.evaluate("document.querySelector('#sm-more').open = true")
            page.click("#sm-check")
            page.wait_for_function("() => document.querySelector('#sm-start') && document.querySelector('#sm-start').textContent.indexOf('Ready') === 0")
            check("with the server stopped again the card says Ready, and still what the last test found",
                  "can start the server itself" in text("#sm-start") and text("#sm-last").startswith("Last tested") and "NO" not in text("#sm"), text("#sm-start"))
            mfake = Fake("faithful")
            lm.Config(lm.config_path(server.machine)).setup(mfake.url)
            page.evaluate("document.querySelector('#sm-more').open = true")
            page.click("#sm-check")
            page.wait_for_selector("#sm-why")
            check("a server started without a key is named as a fault, first on the card, with the fold open",
                  "without a key" in text("#sm-why") and "NO" in text("#sm-table") and page.evaluate("document.querySelector('#sm-more').open") is True)
            mfake.stop()
            # ---- Gatehouse's settings, on this Settings page (3.3.2) ----------------
            pfake = Provider(key="sk-test-" + "b7" * 20)
            gplace = os.environ["QUALCITE_GATEHOUSE_SETTINGS"]
            page.wait_for_selector("#sgh-save")
            check("the Settings page has Gatehouse's card, with its icon, its address and no key yet",
                  page.locator("#sgh-card h2 svg.gate-icon").count() == 1 and page.input_value("#sgh-address") == "https://api.anthropic.com"
                  and "no key is kept yet" in text("#sgh-state").lower() and page.locator("#sgh-check").is_disabled()
                  and page.locator("#sgh-forget").is_disabled() and gplace in text("#sgh-place"),
                  repr((page.locator("#sgh-card h2 svg.gate-icon").count(), page.input_value("#sgh-address"), text("#sgh-state"),
                        page.locator("#sgh-check").is_disabled(), page.locator("#sgh-forget").is_disabled(), text("#sgh-place"))))
            page.click('button[data-dialog="se-i-gate"]')
            check("its i button says where the key is kept and that it is never shown again",
                  page.locator("#se-i-gate").is_visible() and W("settings.gatehouse.pop-up-title") in page.inner_text("#se-i-gate") and "never shown" in page.inner_text("#se-i-gate"), page.inner_text("#se-i-gate")[:200])
            page.click("#se-i-gate [data-close]")
            page.fill("#sgh-address", "http://example.com")
            page.click("#sgh-save")
            page.wait_for_selector("#sgh-err:not([hidden])")
            check("an address that does not begin https:// is refused on the card, with the reason",
                  "https://" in text("#sgh-err"), text("#sgh-err"))
            page.fill("#sgh-address", pfake.url)                   # the stand-in for the provider, on this computer
            page.click("#sgh-save")
            page.wait_for_function("() => !document.querySelector('#toast').hidden && document.querySelector('#toast').textContent === \"Gatehouse's settings saved\"")
            check("an address on this computer is kept, for the checks' stand-in", page.input_value("#sgh-address") == pfake.url
                  and page.locator("#sgh-err").is_hidden(), page.input_value("#sgh-address"))
            page.fill("#sgh-key", pfake.key)
            page.click("#sgh-keygo")
            page.wait_for_function("() => document.querySelector('#sgh-state').textContent.includes('A key is kept')")
            check("a key typed on the card is kept on this computer and is not shown again",
                  pfake.key not in page.content() and page.input_value("#sgh-key") == "" and not page.locator("#sgh-check").is_disabled()
                  and os.path.isfile(os.path.join(gplace, "key.txt")))
            page.click("#sgh-check")
            page.wait_for_selector("#sgh-said")
            check("Check the key says whether the provider took it and lists the model, and sends nothing of the project",
                  "accepted the key" in text("#sgh-said") and "4 models" in text("#sgh-said")
                  and "is on the list" in text("#sgh-said") and len(pfake.asked) == 1
                  and pfake.asked[0]["body"] == "" and pfake.asked[0]["path"].startswith("/v1/models"), text("#sgh-said"))
            page.click("#sgh-forget")
            page.wait_for_function("() => document.querySelector('#sgh-state').textContent.includes('No key is kept yet')")
            check("Forget the key takes it off this computer", not os.path.exists(os.path.join(gplace, "key.txt")))
            page.fill("#sgh-key", pfake.key)
            page.click("#sgh-keygo")
            page.wait_for_function("() => document.querySelector('#sgh-state').textContent.includes('A key is kept')")
            # ---- where its settings and key are kept on this computer (4.2.0) ---------
            galt = os.path.join(tmp, "this-computer", "Gatehouse elsewhere")
            check("the card says the usual folder is in use, and offers another in a closed part",
                  "usual folder" in text("#sgh-which") and not page.evaluate("document.querySelector('#sgh-move').open")
                  and page.locator("#sgh-folderusual").is_disabled() and page.input_value("#sgh-folder") == "", text("#sgh-which"))
            page.evaluate("document.querySelector('#sgh-move').open = true")
            page.fill("#sgh-folder", "keys")
            page.click("#sgh-foldergo")
            page.wait_for_selector("#sgh-foldererr:not([hidden])")
            check("a folder that will not do is refused in plain words, and nothing changes",
                  "whole path" in text("#sgh-foldererr") and gplace in text("#sgh-place"), text("#sgh-foldererr"))
            page.fill("#sgh-folder", galt)
            page.click("#sgh-foldergo")
            page.wait_for_function("() => document.querySelector('#sgh-place').textContent.includes('Gatehouse elsewhere')")
            check("another folder is chosen: Gatehouse uses it, no key is kept there yet, and the key in the usual folder is left where it was",
                  "chosen for this computer" in text("#sgh-which") and "no key is kept yet" in text("#sgh-state").lower()
                  and os.path.isdir(galt) and os.listdir(galt) == [] and os.path.isfile(os.path.join(gplace, "key.txt"))
                  and pfake.key not in page.content(), text("#sgh-which"))
            shot(page, "00a2-settings-gatehouse-folder")
            page.evaluate("document.querySelector('#sgh-move').open = true")
            page.click("#sgh-folderusual")
            page.wait_for_function("() => document.querySelector('#sgh-which').textContent.includes('usual folder')")
            check("Go back to the usual folder: the key kept there is in use again",
                  gplace in text("#sgh-place") and "a key is kept" in text("#sgh-state").lower() and page.input_value("#sgh-address") == pfake.url,
                  text("#sgh-state"))
            shot(page, "00a-settings-gatehouse")
            # ---- Gatehouse: a program of its own, started from the page (3.2.2) -------
            fresh(base + "#/p/" + pid)
            page.wait_for_selector("#gate-start")
            check("Gatehouse is a card of its own under the outside coding card, its heading set as that card's, with its icon and i button, not started",
                  text("#ss-gate") == "not started" and page.locator("#st-gate > h2 button.info").count() == 1 and page.locator("#st-side #bgate").count() == 0
                  and W("gatehouse.heading") in text("#st-gate > h2") and W("gatehouse.sub-heading") in text("#st-gate > h2 .wf-what") and page.locator("#st-gate > h2 svg.gate-icon").is_visible()
                  and page.evaluate("[getComputedStyle(document.querySelector('#st-gate > h2')).font, getComputedStyle(document.querySelector('#st-side > h2')).font].reduce((a, b) => a === b)")
                  and page.evaluate("document.querySelector('#st-side').nextElementSibling.id") == "st-gate", text("#st-gate > h2"))
            page.click("#gate-start")
            page.wait_for_selector("#gate-open")
            href = page.get_attribute("#gate-open", "href")
            check("Start Gatehouse starts it, and the page links to its own address on this computer",
                  text("#ss-gate") == "started" and re.match(r"http://localhost:\d+/$", href) is not None
                  and href.rstrip("/").rsplit(":", 1)[1] != str(server.port) and page.locator("#gate-stop").is_visible(), str(href))
            wp = browser.new_page(viewport={"width": 1100, "height": 900})
            errors3, outside3 = [], []
            wp.on("console", lambda m: errors3.append(m.text) if m.type == "error" and "status of 400" not in m.text else None)
            wp.on("pageerror", lambda e: errors3.append(str(e)))
            wp.on("request", lambda r: outside3.append(r.url) if not r.url.startswith(href) else None)
            wp.on("requestfailed", lambda r: errors3.append("request failed: %s %s" % (r.url, r.failure)))
            wp.on("response", lambda r: errors3.append("%d %s" % (r.status, r.url)) if r.status >= 500 else None)
            try:
                # 6.4.0: Gatehouse's page opens at an address with a ticket, which Qualcite asks Gatehouse for
                wp.goto(server.post(P + "gatehouse/window")["url"])
                wp.wait_for_selector("#c-set")
                wp.wait_for_selector("#d-none")
                check("The outside AI starts closed",
                      wp.evaluate("document.querySelector('#c-set').open") is False and wp.locator("#s-address").is_hidden())
                wp.click("#c-set > summary")
                check("Gatehouse's page shows the outside AI set on Qualcite's Settings page, and the dialogue, with none kept yet",
                      wp.locator(".card").count() == 3 and pfake.url in wp.inner_text("#s-address")
                      and "A key is kept" in wp.inner_text("#k-state") and wp.locator("#c-talk").is_visible()
                      and wp.locator("#f-key").count() == 0 and "Settings page" in wp.inner_text("#c-set")
                      and wp.locator("#d-now").is_hidden() and wp.locator("#f-kind option").count() == 4,
                      repr((wp.inner_text("#s-address"), wp.inner_text("#k-state"))))
                check("What Gatehouse can see starts closed",
                      wp.evaluate("document.querySelector('#c-seen').open") is False and wp.locator("#n-export").is_hidden())
                wp.click("#c-seen > summary")
                check("opened, it gives the AI export in numbers and the wall's count",
                      wp.locator("#n-export").is_visible() and wp.inner_text("#n-refused") == "0"
                      and "4 interviews and the codebook, written" in wp.inner_text("#n-export"), wp.inner_text("#n-export"))
                check("Gatehouse's page shows its own icon, in its heading and for its tab, from Gatehouse itself",
                      wp.evaluate("() => { const i = document.querySelector('#gate-icon'); return i.complete && i.naturalWidth > 0; }")
                      and wp.get_attribute('link[rel="icon"]', "href") == "/ui/gatehouse.svg" and wp.title() == "Qualcite: Gatehouse")
                check("every part of Gatehouse's page has an i button, and each opens",
                      wp.locator("#main button.info").count() == 9 and wp.locator("dialog.say").count() == 9)
                # ---- the dialogue (step 2, 3.2.5) ----
                study = "An invented study of volunteer councils. " + " ".join(
                    "Invented sentence %d about how the councils meet, decide and report to their members." % i for i in range(1, 15))
                wp.fill("#f-study", study)
                wp.click("#b-study")
                wp.wait_for_function("() => document.querySelector('#toast').textContent === 'Description saved'")
                no_bar = "(() => { const t = document.querySelector('#f-study'); return t.scrollHeight <= t.clientHeight + 1 && t.clientHeight > 100 && getComputedStyle(t).overflowY === 'hidden'; })()"
                check("the study's box grows as it is typed in to show all its text, and its scroll bar remains hidden", wp.evaluate(no_bar))
                wp.reload()
                wp.wait_for_selector("#d-none")
                wp.wait_for_function("() => document.querySelector('#f-study').value.length > 500")
                check("opened again, the study's box shows all of its text, and its scroll bar remains hidden",
                      wp.evaluate(no_bar) and wp.input_value("#f-study") == study,
                      repr(wp.evaluate("[document.querySelector('#f-study').scrollHeight, document.querySelector('#f-study').clientHeight]")))
                check("the heading above the kinds of prompt is New dialogue, set as Kept dialogues is, with its i button",
                      wp.inner_text("#h-new").split("\n")[0].strip() == "New dialogue" and wp.evaluate(
                          "(() => { const a = getComputedStyle(document.querySelector('#h-new')), h = [...document.querySelectorAll('#c-talk h3')].find(x => x.textContent.trim() === 'Kept dialogues'); const b = getComputedStyle(h); return a.fontSize === b.fontSize && a.fontWeight === b.fontWeight && a.color === b.color; })()")
                      and wp.locator('#h-new button[data-dialog="i-kind"]').count() == 1, wp.inner_text("#h-new"))
                wp.select_option("#f-kind", "themes")
                wp.click("#b-new")
                wp.wait_for_selector("#d-now:not([hidden])")
                row = '#d-list tr:has(button[data-open])'
                check("Start a dialogue opens it under its own row of Kept dialogues, with nothing sent yet and the four interviews of the export to add",
                      "Theme development" in wp.inner_text(row) and wp.locator("#d-open-row #d-now").count() == 1
                      and wp.locator("#d-list button[data-open]").count() == 1 and wp.inner_text("#d-list button[data-open]") == "Close"
                      and wp.locator("#d-title").count() == 0 and wp.locator("#d-empty").is_visible()
                      and wp.locator("#f-int option").count() == 4 and len(pfake.asked) == 1, wp.inner_text("#d-list")[:200])
                wp.click("#d-list button[data-open]")
                check("Close on its row folds the dialogue back into the row, which stays, with Open",
                      wp.locator("#d-now").is_hidden() and wp.locator("#d-open-row").count() == 0
                      and wp.inner_text("#d-list button[data-open]") == "Open" and "Theme development" in wp.inner_text(row))
                wp.click("#d-list button[data-open]")
                wp.wait_for_selector("#d-open-row #d-now:not([hidden])")
                check("Open on the row opens it under the row again, as it was",
                      wp.locator("#b-add-int").is_visible() and wp.inner_text("#d-list button[data-open]") == "Close")
                wp.click("#b-close2")
                check("the Close button at the foot of the dialogue does the same as Close on its row",
                      wp.locator("#d-now").is_hidden() and wp.inner_text("#d-list button[data-open]") == "Open")
                wp.click("#d-list button[data-open]")
                wp.wait_for_selector("#d-open-row #d-now:not([hidden])")
                wp.click("#b-add-int")
                wp.wait_for_selector("#d-pending table")
                wp.fill("#f-say", "Themes about the council, please.")
                check("the words a send would carry are shown before it is sent, and nothing has gone yet",
                      "5 words you typed" in wp.inner_text("#d-words") and "of interview text added now" in wp.inner_text("#d-words")
                      and len(pfake.asked) == 1, wp.inner_text("#d-words"))
                wp.click("#b-send")
                wp.wait_for_selector("#d-msgs .turn.ai")
                sent = json.loads(pfake.asked[-1]["body"])
                check("Send shows the answer and what it cost, and the interview went with the turn",
                      "An invented answer" in wp.inner_text("#d-msgs") and "Cost: US$" in wp.inner_text("#d-msgs")
                      and "=== Interview" in sent["messages"][0]["content"] and wp.input_value("#f-say") == ""
                      and wp.locator("#d-pending table").count() == 0 and "volunteer councils" in sent["system"][1]["text"],
                      wp.inner_text("#d-msgs")[:300])
                wp.click("#b-prompt")
                wp.wait_for_selector("#d-prompt:not([hidden])")
                check("Write the prompt shows it to edit, with Qualcite's return form below it, apart",
                      "invented prompt" in wp.input_value("#f-prompt") and '"qualcite": "themes-1"' in wp.inner_text("#d-form")
                      and "themes-1" not in wp.input_value("#f-prompt") and wp.locator("#b-copy").is_visible())
                wp.fill("#f-prompt", "My edited prompt.")
                wp.click("#b-psave")
                wp.wait_for_function("() => document.querySelector('#toast').textContent === 'Your edits are kept'")
                kept = [os.path.join(d, n) for d, _x, ns in os.walk(os.path.join(p["root"], "gatehouse")) for n in ns if n.endswith(".md") and n.startswith("prompt-")]
                check("the edited prompt is kept in the project with the return form still at its end",
                      len(kept) == 1 and open(kept[0], encoding="utf-8").read().startswith("My edited prompt.\n\n## How to give your answer")
                      and "themes-1" in open(kept[0], encoding="utf-8").read())
                wp.click('button[data-dialog="i-add"]')
                check("the i button beside adding interview text says what holds it",
                      wp.locator("#i-add").is_visible() and "step 3" in wp.inner_text("#i-add"), wp.inner_text("#i-add")[:200])
                wp.click("#i-add [data-close]")
                shot(wp, "00c-the-gatehouse-dialogue")
                shot(wp, "00b-the-gatehouse")
                check("Gatehouse's page asked for nothing but Gatehouse itself", outside3 == [], str(outside3[:3]))
                check("no errors in Gatehouse's console", errors3 == [], str(errors3[:3]))
                check("Gatehouse left the key nowhere in the project folder, and wrote only in its own folder there",
                      leaks_in(p["root"], [pfake.key]) == [] and sorted(os.listdir(os.path.join(p["root"], "gatehouse")))
                      == ["README.txt", "dialogues", "study.md"] and leaks_in(os.path.join(p["root"], "gatehouse"), syn.LEAKS) == [])
            except Exception:
                print("Gatehouse's page when the check stopped: %r | %r" % (wp.inner_text("#c-set"), errors3[:4]))
                raise
            finally:
                wp.close()
                pfake.stop()
            page.click("#gate-stop")
            page.wait_for_selector("#gate-start")
            check("Stop Gatehouse stops it", text("#ss-gate") == "not started" and page.locator("#gate-open").count() == 0)
            # ---- Answers from your AI: the paste box (Gatehouse, step 3) -------------------
            # closed and opened again (every optional part is open in these checks), the part lists what Gatehouse kept since
            page.evaluate("() => { const d = document.querySelector('#opt-ans'); d.open = false; }")
            page.wait_for_timeout(300)
            page.click("#opt-ans > summary")
            page.wait_for_function("() => document.querySelectorAll('#ans-prompt option').length >= 1 && document.querySelector('#ans-prompt').value !== ''")
            check("the paste box lists the prompt kept in Gatehouse when it is opened, and says no codebook copy is kept yet",
                  page.locator("#ans-prompt option").count() == 1 and "Theme development" in text("#ans-prompt")
                  and "1 prompt kept" in text("#ss-ans") and page.locator("#rb-none").count() == 1, text("#ans-prompt"))
            entry = {"kind": "theme", "heading": "An invented theme", "summary": "A sentence.", "body": "A body.",
                     "passages": [{"participant": "Dorothea Pemberton", "time": "00:01:07", "quote": "x"}]}
            page.fill("#ans-text", json.dumps({"qualcite": "themes-1", "entries": [entry]}))
            page.click("#ans-read")
            page.wait_for_selector("#ans-said")
            check("an answer that does not fit is refused with the reason, and the paste is left to correct",
                  "must be a code" in text("#ans-said") and "Nothing was changed or kept" in text("#ans-said")
                  and page.input_value("#ans-text") != "", text("#ans-said"))
            entry["passages"][0]["participant"] = "VOL1"
            page.fill("#ans-text", "Here is the answer.\n```json\n" + json.dumps({"qualcite": "themes-1", "entries": [entry]}) + "\n```")
            page.click("#ans-read")
            page.wait_for_function("() => document.querySelector('#ans-said').textContent.startsWith('Kept')")
            check("an answer that fits is kept beside its prompt, and the box is emptied",
                  "1 theme" in text("#ans-said") and page.input_value("#ans-text") == ""
                  and "1 answer kept" in text("#ans-prompt")
                  and len([n for d, _x, ns in os.walk(os.path.join(p["root"], "gatehouse")) for n in ns if n.startswith("returned-")]) == 1,
                  text("#ans-said"))
            check("the paste box and Roll back each have an i button",
                  page.locator("#opt-ans > summary button.info").count() == 1 and page.locator("#opt-rb > summary button.info").count() == 1
                  and page.locator("#ans-read + button.info").count() == 1)
            check("the pages asked for nothing outside this computer", outside == [], str(outside[:3]))
            check("no errors in the browser console", errors == [], str(errors[:3]))

            # ---- the site, opened by its own program -----------------------------------
            site = Site(web, p["machine"])
            sbase = "http://localhost:%d/" % site.port
            errors2, outside2 = [], []
            sp = browser.new_page(viewport={"width": 1380, "height": 900})
            sp.on("console", lambda m: errors2.append(m.text) if m.type == "error" else None)
            sp.on("pageerror", lambda e: errors2.append(str(e)))
            sp.on("request", lambda r: outside2.append(r.url) if not r.url.startswith(sbase) else None)
            # let in as the site's program lets in the window it opens: an address with a ticket, good once (6.4.0)
            sp.goto(sbase + "_qualcite/enter?t=%s&to=sources/VOL-Julian.html" % site.desk.tickets.mint())
            sp.wait_for_selector("#coding:not([hidden])")
            sp.wait_for_selector("#player audio, #player video", timeout=60000)
            check("the site's program plays the recording", sp.locator("#player audio, #player video").count() == 1)
            words = sp.locator("#tx").inner_text()
            check("the interview is shown as it was spoken, with real names",
                  "[Researcher" not in words and "Miriam Halloran" in words, words[:160])
            check("every page says it holds real names", "Real names." in sp.locator(".qc-real").inner_text())
            check("the player is a floating panel that folds away",
                  sp.evaluate("getComputedStyle(document.getElementById('player')).position") == "fixed"
                  and sp.locator("#player .fold").count() == 1)
            check("an interview with audio only has no size button", sp.locator("#player .size").count() == 0)
            # The size button (3.5.0): the invented study has audio only, so the state is told the
            # recording is a video (a browser plays the audio in a video element just the same).
            vp = browser.new_page(viewport={"width": 1380, "height": 900})
            vp.on("pageerror", lambda e: errors2.append(str(e)))
            def as_video(route):
                resp = route.fetch()
                st = resp.json()
                for v in (st.get("sources") or {}).values():
                    if v.get("state") == "ok":
                        v["kind"] = "video"
                route.fulfill(response=resp, json=st)
            vp.route("**/_qualcite/state*", as_video)
            vp.goto(site.base() + "sources/VOL-Julian.html")
            vp.wait_for_selector("#player video", timeout=60000)
            width = lambda: vp.evaluate("document.getElementById('player').getBoundingClientRect().width")
            check("a video has a size button, medium at first", vp.locator("#player .size").count() == 1
                  and abs(width() - 460) < 2, str(width()))
            vp.click("#player .size")
            check("the size button makes the video large", abs(width() - 720) < 2, str(width()))
            vp.reload()
            vp.wait_for_selector("#player video", timeout=60000)
            check("the size chosen is kept on the next page", abs(width() - 720) < 2, str(width()))
            vp.click("#player .size")
            check("then small", abs(width() - 300) < 2, str(width()))
            vp.click("#player .fold")
            check("folded, the video is hidden and the size button stays on the bar",
                  not vp.locator("#player video").is_visible() and vp.locator("#player .size").is_visible())
            vp.click("#player .fold")
            vp.click("#player .size")
            check("and back to medium", abs(width() - 460) < 2, str(width()))
            vp.close()
            sp.locator("#tx a.ts").nth(1).click()
            sp.wait_for_function("() => document.querySelector('#player audio, #player video').currentTime > 0", timeout=60000)
            check("a clicked timestamp plays from there", True)
            sp.evaluate("document.querySelector('#player audio, #player video').pause()")
            check("the code Claude's import made is offered for coding", "Being asked" in sp.locator("#coding .cd-codes").inner_text())
            picked = sp.evaluate("""() => {
                const b = [...document.querySelectorAll('#tx .turn:not(.r) .body')].find(x => !x.querySelector('mark') && x.textContent.length > 40);
                const t = b.firstChild, r = document.createRange();
                r.setStart(t, 3); r.setEnd(t, 33);
                const s = getSelection(); s.removeAllRanges(); s.addRange(r);
                document.getElementById('tx').dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
                return t.textContent.slice(3, 33).trim(); }""")
            sp.wait_for_selector("#coding .quote")
            check("selected words are shown in the Coding box", sp.locator("#coding .quote").inner_text() == picked, picked)
            before = sp.locator("#tx mark").count()
            sp.fill("#cd-new", "Belonging")
            sp.fill("#cd-note", "made by hand")
            sp.click("#cd-add")
            sp.wait_for_function("() => document.querySelectorAll('#tx mark').length > %d" % before, timeout=60000)
            marked = [m.inner_text() for m in sp.locator("#tx mark").all()]
            check("a new code is added and applied, and the passage is highlighted", picked in marked, str(marked[-2:]))
            sp.locator("#tx mark", has_text=picked).first.click()
            sp.wait_for_selector(".cd-picked")
            on = sp.locator(".cd-picked").inner_text()
            check("clicking the highlight shows its code, coder and note",
                  "Belonging" in on and "coded by Researcher" in on and sp.locator(".cd-picked input").first.input_value() == "made by hand", on)
            time.sleep(2.2)                                    # the .qdpx file follows a moment later
            d = json.load(open(os.path.join(p["root"], model.PROJECT_FILE), encoding="utf-8"))
            check("the coding is in the project file", "Belonging" in [c["name"] for c in d["codebook"]] and len(d["codings"]) == 2)
            with open(p["key"], encoding="utf-8") as f:
                leaks = json.load(f)["leaks"]
            check("and nothing with a real name reached the project folder", leaks_in(p["root"], leaks) == [], str(leaks_in(p["root"], leaks)[:3]))
            check("and the .qdpx file followed", server.get(P + "qdpx/status")["counts"]["codings"] == 2 or site.desk.qdpx_error == "",
                  site.desk.qdpx_error)
            note = sp.locator("#qc-note")
            sp.reload()
            sp.wait_for_selector("#qc-note:not([hidden])")
            check("the site says the work is saved and only the pages in its folder are behind", "saved in the project" in note.inner_text() and "behind" in note.inner_text())
            shot(sp, "04-site-coding")
            sp.click("#qc-note button")
            sp.wait_for_function("() => document.querySelector('#qc-note').hidden", timeout=120000)
            with open(os.path.join(web, "sources", "VOL-Julian.html"), encoding="utf-8") as f:
                check("the pages are written to the folder from the site", picked.split()[0] in f.read() and "<mark" in open(os.path.join(web, "sources", "VOL-Julian.html"), encoding="utf-8").read())
            sp.locator(".cd-picked, #tx mark").first.wait_for()
            sp.locator("#tx mark", has_text=picked).first.click()
            sp.wait_for_selector(".cd-picked button.danger")
            sp.click(".cd-picked button.danger")
            sp.wait_for_function("() => document.querySelectorAll('#tx mark').length === %d" % before, timeout=60000)
            check("a coding is removed from the same place", True)
            # the search page: a turn's time in the pane plays the recording there (3.2.0)
            word = sp.evaluate("(document.querySelector('#tx .turn .body').textContent.match(/[A-Za-z]{6,}/) || [''])[0]")
            sp.goto(site.base() + "search.html?doc=VOL-Julian&q=" + word)
            sp.wait_for_selector("#pane-body .pt.focus .pt-play", timeout=60000)
            check("on the search page a turn's time in the pane is a button", sp.locator("#pane-body .pt-play").count() >= 1)
            sp.locator("#pane-body .pt.focus .pt-play").click()
            sp.wait_for_function("() => (() => { const m = document.querySelector('#pane-player audio, #pane-player video'); "
                                 "return !!m && m.currentTime > 0 && !m.paused; })()", timeout=60000)
            check("and a click on it plays the recording from there, in the pane", True)
            shot(sp, "04b-search-playing")
            sp.click("#pane-close")
            check("closing the pane stops the recording",
                  sp.evaluate("document.querySelector('#pane-player audio, #pane-player video').paused") is True
                  and sp.evaluate("document.getElementById('pane-player').hidden") is True)
            # the Themes page (Gatehouse, step 4): what was pasted back above, archived and restored on the site
            sp.goto(site.base() + "themes.html")
            sp.wait_for_selector(".theme-item .th-act:not([hidden])")
            check("the Themes page lists what was pasted back, with Archive offered by the site's program",
                  "an invented theme" in sp.inner_text("#themes").lower() and sp.locator(".th-disk").is_hidden()
                  and "Themes" in sp.inner_text("nav.site-nav"),
                  repr(("an invented theme" in sp.inner_text("#themes").lower(), sp.locator(".th-disk").is_hidden(),
                        sp.inner_text("nav.site-nav"))))
            sp.click(".theme-item [data-archive]")
            sp.wait_for_selector("#th-archive [data-restore]:not([hidden])", state="attached")
            check("Archive takes it off the list and keeps it under Archive, with Restore",
                  sp.locator(".theme-item").count() == 0 and "Archive (1)" in sp.inner_text("#th-archive summary"))
            sp.evaluate("document.getElementById('th-archive').open = true")
            sp.click("#th-archive [data-restore]")
            sp.wait_for_selector(".theme-item")
            check("Restore puts it back on the list", sp.locator(".theme-item").count() == 1
                  and "Archive (0)" in sp.inner_text("#th-archive summary"))
            sp.click(".theme-item h3 a")
            sp.wait_for_selector(".th-quote")
            check("an entry's page shows its summary, its cited passage as pasted, and its prompt",
                  "A sentence." in sp.inner_text("main") and "VOL1, 00:01:07" in sp.inner_text(".th-quote")
                  and sp.locator(".th-prompt").count() == 1, sp.inner_text("main")[:300])
            shot(sp, "04c-themes")
            # the codebook
            sp.goto(site.base() + "codebook.html")
            sp.wait_for_selector("#codebook-edit:not([hidden])")
            value = sp.evaluate("[...document.querySelectorAll('#cb-pick option')].find(o => o.textContent.trim() === 'Belonging').value")
            sp.select_option("#cb-pick", value)
            sp.fill("#cb-name", "Belonging here")
            sp.fill("#cb-desc", "feeling part of the place")
            sp.click("#cb-save")
            sp.wait_for_function("() => document.querySelector('ul.tree').textContent.indexOf('Belonging here') >= 0", timeout=60000)
            check("a code is renamed and described on the site's Codebook page", "feeling part of the place" in sp.locator("ul.tree").inner_text())
            sp.wait_for_selector("#codebook-edit:not([hidden])")
            value = sp.evaluate("[...document.querySelectorAll('#cb-pick option')].find(o => o.textContent.trim() === 'Belonging here').value")
            sp.select_option("#cb-pick", value)
            sp.click("#cb-del")
            still = "Belonging here" in sp.locator("ul.tree").inner_text()
            sp.click("#cb-del")
            sp.wait_for_function("() => document.querySelector('ul.tree').textContent.indexOf('Belonging here') < 0", timeout=60000)
            check("deleting a code takes two clicks", still)
            # ---- a turn corrected on its page, beside the recording (stage 4 of version 2) ----
            sp.goto(site.base() + "sources/COORD-Helena.html")
            sp.wait_for_selector("#coding:not([hidden])")
            turn = sp.locator("#ts-00-00-22-940")
            was = turn.locator(".body").inner_text()
            turn.hover()
            check("each turn has a Correct button", turn.locator(".edbtn").is_visible() and sp.locator("#tx .edbtn").count() == 14)
            turn.locator(".edbtn").click()
            turn.locator(".editor textarea").wait_for()
            check("the turn's words open in a box, as they are shown", turn.locator(".editor textarea").input_value() == was, was[:80])
            typed = was.replace("So I started", "I started").replace("one Saturday.", "one Saturday morning.")
            turn.locator(".editor textarea").fill(typed)
            turn.locator(".ed-save").click()
            turn.locator(".ednote").wait_for(timeout=60000)
            check("the corrected turn shows at once, with real names", turn.locator(".body").inner_text() == typed
                  and "Alasdair Fenwick" in typed and turn.locator(".edtag").inner_text() == "corrected", turn.inner_text()[:200])
            check("and the page says the project has it", "anonymised project has the corrected turn" in turn.locator(".ednote").inner_text())
            with open(os.path.join(p["root"], "work", "text", sp.locator("#coding").get_attribute("data-source") + ".txt"), encoding="utf-8") as f:
                anon = f.read()
            check("the project has the turn anonymised by the table", "one Saturday morning. And [former coordinator] was" in anon, anon[300:700])
            check("and no real name reached the project folder", leaks_in(p["root"], leaks) == [], str(leaks_in(p["root"], leaks)[:3]))
            picked = sp.evaluate("""() => {
                const b = document.querySelector('#ts-00-00-40-660 .body');     /* a turn after the corrected one */
                const t = b.firstChild, r = document.createRange();
                r.setStart(t, 4); r.setEnd(t, 22);
                const s = getSelection(); s.removeAllRanges(); s.addRange(r);
                document.getElementById('tx').dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
                return t.textContent.slice(4, 22).trim(); }""")
            sp.wait_for_selector("#coding .quote")
            sp.fill("#cd-new", "After a correction")
            sp.click("#cd-add")
            sp.wait_for_selector("#ts-00-00-40-660 mark", timeout=60000)
            check("a passage after a corrected turn is still coded where it was selected",
                  sp.locator("#ts-00-00-40-660 mark").inner_text() == picked, picked)
            turn.hover()
            turn.locator(".edbtn").click()
            turn.locator(".editor textarea").wait_for()
            turn.locator(".editor textarea").fill(typed + " We met at Brunswick Hall.")
            turn.locator(".ed-save").click()
            sp.wait_for_function("() => document.querySelector('#ts-00-00-22-940 .edtag').textContent === 'corrected: held'", timeout=60000)
            check("a new capitalised word holds the correction, and the page says so",
                  "Brunswick Hall" in turn.locator(".ednote").inner_text() and "step 3" in turn.locator(".ednote").inner_text()
                  and "Brunswick Hall" in turn.locator(".body").inner_text(), turn.locator(".ednote").inner_text())
            check("and nothing of it reached the project folder", leaks_in(p["root"], leaks + ["Brunswick"]) == [])
            shot(sp, "05-site-correcting")
            fresh(base + "#/p/%s" % pid, reload=True)
            page.wait_for_selector("#heldwrap:not([hidden]) tr[data-heldrow]", timeout=60000)
            row = page.locator("tr[data-heldrow]")
            check("step 2 lists the held word, with the word itself, the interview and the time",
                  row.count() == 1 and "Brunswick Hall" in row.inner_text() and "COORD_Helena, 00:00:22" in row.inner_text(), row.inner_text())
            check("and the line at the top asks for the decision", "correction you made on the site needs a decision" in text("#now"), text("#now"))
            row.locator("select").select_option("Places")
            row.locator("input[data-heldsub]").fill("[hall A]")
            row.locator('button[data-held="replace"]').click()
            page.wait_for_function("() => document.querySelector('#heldwrap').hidden && !document.querySelector('#sc-2').hidden", timeout=60000)
            check("replaced: a row goes into the table and the correction crosses", "now in the anonymised project" in text("#sc-2"), text("#sc-2"))
            with open(os.path.join(p["root"], "work", "text", sp.locator("#coding").get_attribute("data-source") + ".txt"), encoding="utf-8") as f:
                anon = f.read()
            check("with the word replaced in the project", "We met at [hall A]." in anon and leaks_in(p["root"], leaks + ["Brunswick"]) == [])
            shot(page, "06-workflow-held")
            sp.reload()
            sp.wait_for_selector("#coding:not([hidden])")
            turn = sp.locator("#ts-00-00-22-940")
            check("and the site still shows what was typed", "Brunswick Hall" in turn.locator(".body").inner_text()
                  and turn.locator(".edtag").inner_text() == "corrected")
            turn.hover()
            turn.locator(".edbtn").click()
            turn.locator(".ed-undo").wait_for()
            turn.locator(".ed-undo").click()
            still = "Brunswick Hall" in turn.locator(".editor textarea").input_value()
            turn.locator(".ed-undo").click()
            turn.locator(".ednote").wait_for(timeout=60000)
            check("back to the wording before any correction, in two clicks",
                  still and turn.locator(".body").inner_text() == was and turn.locator(".edtag").inner_text() == "", turn.inner_text()[:200])
            check("and the coding made meanwhile is where it was", sp.locator("#ts-00-00-40-660 mark").inner_text() == picked)
            check("the site asked for nothing outside itself", outside2 == [], str(outside2[:3]))
            check("no errors in the site's console", errors2 == [], str(errors2[:3]))
            # opened straight from its folder
            fp = browser.new_page()
            ferr = []
            fp.on("pageerror", lambda e: ferr.append(str(e)))
            fp.goto("file://" + os.path.join(web, "sources", "VOL-Julian.html"))
            fp.wait_for_selector("#player .silent")
            check("from index.html the site is silent, says why, and offers no coding and no correcting",
                  "Open-site" in fp.locator("#player").inner_text() and fp.locator("#coding").is_hidden()
                  and fp.locator(".edbtn").count() == 0 and ferr == [], str(ferr))
            fp.close()

            # 3.5.1 (Adam): step 4, the run, starts folded each time the Workflow page is opened.
            np = browser.new_page()
            np.goto(base + "#/p/" + pid)
            np.wait_for_selector("#st-3.foldable")
            check("step 4 starts folded when the Workflow page is opened",
                  "folded" in np.get_attribute("#st-3", "class"), np.get_attribute("#st-3", "class"))
            np.click("#st-3 > h2 button.fold")
            check("its fold button opens it", "folded" not in np.get_attribute("#st-3", "class"))
            np.reload()
            np.wait_for_selector("#st-3.foldable")
            check("opened once, it starts folded again the next time the page is opened",
                  "folded" in np.get_attribute("#st-3", "class"))
            np.close()

            # ---- a bundle for a co-researcher (3.4.0): written from its card, opened from its own folder ----
            fresh(base + "#/p/" + pid)
            page.wait_for_selector("#st-bundle")
            cards = page.evaluate("Array.prototype.map.call(document.querySelectorAll('#main .card.wf'), function (c) { return c.id; })")
            check("the bundle has a card of its own, the last on the Workflow page", cards[-1] == "st-bundle", str(cards))
            if "folded" in (page.get_attribute("#st-bundle", "class") or ""):
                page.click("#st-bundle > h2")
            # The bar while a bundle is written (3.4.1): shown here from a status part-way through the recordings,
            # since the invented study's recordings are copied too fast to be seen.
            mid = {"running": True, "what": "copying recording 3 of 4", "error": "", "stage": 1,
                   "stages": ["pages", "recordings", "zip"], "fill": 0.4, "bytes": 400000000, "of_bytes": 1000000000,
                   "item": 3, "items": 4, "last": None, "store": True, "written": []}
            bstat = re.compile(r".*/bundle/status(\?.*)?$")
            page.route(bstat, lambda route: route.fulfill(status=200, content_type="application/json",
                                                                       body=json.dumps(mid)))
            fresh(base + "#/p/" + pid, reload=True)
            page.wait_for_selector("#st-bundle")
            if "folded" in (page.get_attribute("#st-bundle", "class") or ""):
                page.click("#st-bundle > h2")
            page.wait_for_selector("#bd-bar")
            segs = page.evaluate("""() => Array.prototype.map.call(document.querySelectorAll('#bd-bar li'), function (li) {
                return [li.className, li.querySelector('i').style.width, li.textContent]; })""")
            check("while a bundle is written its card shows a bar, with Write a bundle closed: the pages done, the recordings filling, the zip to come",
                  segs == [["done", "100%", "pages"], ["doing", "40%", "recordings"], ["", "0%", "zip"]]
                  and "400 MB of 1.0 GB (40%)" in page.inner_text("#bd-said")
                  and page.is_disabled("#bd-write"), str(segs) + " " + page.inner_text("#bd-said"))
            shot(page, "07b-a-bundle-being-written")
            page.unroute(bstat)
            fresh(base + "#/p/" + pid, reload=True)
            page.wait_for_selector("#st-bundle")
            if "folded" in (page.get_attribute("#st-bundle", "class") or ""):
                page.click("#st-bundle > h2")
            page.evaluate("document.querySelector('#opt-bundle').open = true")
            out_dir = os.path.join(tmp, "bundles")
            os.makedirs(out_dir, exist_ok=True)
            page.click("#bd-write")
            page.wait_for_selector("#bd-said.error")
            check("without the approval reference the bundle is not written, and the page says why",
                  "ethics approval reference" in page.inner_text("#bd-said") and not os.listdir(out_dir), page.inner_text("#bd-said"))
            check("the box for the reference cannot be typed in and says where to enter it",
                  page.get_attribute("#bd-approval", "readonly") is not None and page.input_value("#bd-approval") == ""
                  and "Settings page" in (page.get_attribute("#bd-approval", "placeholder") or "")
                  and "Settings page" in page.inner_text("#bd-said"), page.get_attribute("#bd-approval", "placeholder") or "")
            page.click("#bd-approval-where a")
            page.wait_for_selector("#st-approval")
            page.fill("#st-approval", "HREC 2026-00001")
            page.click("#st-go")
            page.wait_for_function("() => document.body.innerText.indexOf('Saved') >= 0")
            fresh(base + "#/p/" + pid, reload=True)
            page.wait_for_selector("#st-bundle")
            if "folded" in (page.get_attribute("#st-bundle", "class") or ""):
                page.click("#st-bundle > h2")
            page.evaluate("document.querySelector('#opt-bundle').open = true")
            check("typed on the Settings page, the reference is shown in the package's card",
                  page.input_value("#bd-approval") == "HREC 2026-00001", page.input_value("#bd-approval"))
            page.fill("#bd-holders", "Jo Bloggs")
            page.fill("#bd-folder", out_dir)
            page.click("#bd-write")
            page.wait_for_selector("#bd-said.good", timeout=120000)
            written = [n for n in os.listdir(out_dir) if not n.endswith(".zip")]
            check("Write the bundle writes it, with its zip, and lists it",
                  len(written) == 1 and os.path.isfile(os.path.join(out_dir, written[0] + ".zip"))
                  and page.locator("#bd-table tr").count() == 1 and "Jo Bloggs" in page.inner_text("#bd-table")
                  and "with a recording" in page.inner_text("#bd-said"), page.inner_text("#bd-said"))
            shot(page, "07c-a-bundle-for-a-co-researcher")
            bp = browser.new_page()
            berr, bout = [], []
            bp.on("pageerror", lambda e: berr.append(str(e)))
            bp.on("request", lambda r: bout.append(r.url) if not r.url.startswith(("file:", "data:", "blob:")) else None)
            bdir = os.path.join(out_dir, written[0], "site")
            bp.goto("file://" + os.path.join(bdir, "sources", "VOL-Julian.html"))
            bp.wait_for_selector("#player audio, #player video", timeout=15000)
            bp.wait_for_function("() => document.querySelector('#player audio, #player video').readyState >= 1", timeout=15000)
            bp.locator("#tx a.ts").nth(2).click()
            bp.wait_for_function("() => document.querySelector('#player audio, #player video').currentTime > 0", timeout=15000)
            check("a bundle's interview, opened from its own folder, plays its recording from a clicked time",
                  "media/" in bp.evaluate("document.querySelector('#player audio, #player video').getAttribute('src')")
                  and berr == [], str(berr))
            shot(bp, "07d-a-bundle-page")
            gone = bp.evaluate("""() => ({coding: !!document.querySelector('#coding'), edbtn: document.querySelectorAll('.edbtn').length,
                code: !!document.querySelector('script[src*="code.js"]'), note: !!document.querySelector('#qc-note'),
                silent: !!document.querySelector('#player .silent'), real: document.querySelector('.qc-real').textContent})""")
            check("a bundle's page shows no coding, no Correct, no banner and no word of Open-site, and names who may hold it",
                  not gone["coding"] and gone["edbtn"] == 0 and not gone["code"] and not gone["note"] and not gone["silent"]
                  and "Jo Bloggs" in gone["real"] and "HREC 2026-00001" in gone["real"]
                  and "Open-site" not in bp.inner_text("body"), str(gone))
            # 3.5.1 (Adam): a passage reached from a code's page is centred in the window, not left at its top.
            bp.set_viewport_size({"width": 1200, "height": 600})
            bp.goto("file://" + os.path.join(bdir, "codebook.html"))
            code_href = bp.evaluate("document.querySelector('a[href^=\"codes/\"]').getAttribute('href')")
            bp.goto("file://" + os.path.join(bdir, *code_href.split("/")))
            bp.click(".extract .src a")
            bp.wait_for_load_state("load")
            bp.wait_for_timeout(400)
            spot = bp.evaluate("""() => { const t = document.getElementById(decodeURIComponent(location.hash.slice(1)));
                const r = t.getBoundingClientRect(), h = document.querySelector('.site-header').getBoundingClientRect().bottom;
                return {mid: (r.top + r.bottom) / 2, top: r.top, head: h, centre: (h + innerHeight) / 2, scrolled: scrollY}; }""")
            check("a passage reached from its code's page is centred in the window, below the header",
                  abs(spot["mid"] - spot["centre"]) < 40 and spot["top"] > spot["head"], str(spot))
            bp.set_viewport_size({"width": 1280, "height": 800})
            bp.goto("file://" + os.path.join(bdir, "search.html"))
            bp.wait_for_selector("#q")
            check("a bundle's search page opens from its folder with no error", berr == [], str(berr))
            check("a bundle's pages asked for nothing outside their own folder", bout == [], str(bout[:3]))
            bp.close()

            # ---- the unattended run, from the page (version 3, build step 6) -------------
            rcfg = lm.Config(lm.config_path(server.machine))
            rfake = Fake("good", key=rcfg.key, mishearings=[("Kessel Rich", "Kestrel Ridge Neighbourhood House", False, "")])
            rcfg.setup(rfake.url)
            try:
                fresh(base + "#/p/" + pid)
                page.wait_for_selector("#run-go:not([disabled])", timeout=60000)
                told = [0]                      # while the page asks how far the run is, it is told these in turn
                FAKES = [{"running": True, "done": 3, "of": 8, "what": "tidying the wording, 3 of 5",
                          "error": "", "stopping": False, "inner": 2, "inner_of": 5, "piece": 3,
                          "pieces": 10, "last": None},
                         {"running": True, "done": 7, "of": 8, "what": "building the site, 2 of 4",
                          "error": "", "stopping": False, "inner": 1, "inner_of": 4, "piece": 3,
                          "pieces": 12, "last": None},
                         {"running": True, "done": 2, "of": 8, "what": "anonymising, 3 of 7",
                          "error": "", "stopping": False, "inner": 2, "inner_of": 7, "piece": 0,
                          "pieces": 0, "last": None}]

                def part_way(route):
                    if route.request.method == "GET" and told[0] < len(FAKES):
                        return route.fulfill(json=FAKES[told[0]])
                    route.continue_()
                page.route("**/prep/run", part_way)
                page.click("#run-go")
                page.wait_for_selector("#ask[open]")
                fits = page.evaluate("() => { const d = document.querySelector('#ask'); return d.scrollHeight <= d.clientHeight + 1 && d.getBoundingClientRect().bottom <= innerHeight; }")
                check("the question before the run shows its whole message, with no scroll bar",
                      fits and W("step4.begin.question-title") in text("#ask") and text("#ask-ok") == W("step4.begin.button")
                      and "".join(W("step4.begin.question").split()) == "".join(page.evaluate("[...document.querySelectorAll('#ask > p:not(.ask-go)')].map(p => p.textContent).join('')").split()), text("#ask")[:120])
                shot(page, "11-start-the-run")
                page.click("#ask-no")
                check("Cancel starts nothing", page.locator("#ask").count() == 0 and page.locator("#run-go").get_attribute("data-run") == "start")
                page.click("#run-go")
                page.click("#ask-ok")
                page.wait_for_selector("#run-items li", timeout=60000)
                check("the run starts from step 3 and shows its parts, then the report", page.locator("#run-parts li").count() == 9
                      and page.locator("#run-go").inner_text() == W("step4.stop.button"), text("#run-state"))
                check("the run shows a bar of segments for its parts and one for the interviews",
                      page.locator("#run-parts li .seg i").count() == 9 and page.locator("#run-items li").count() == 5
                      and page.locator("#run-parts li.done").count() == 3 and page.locator("#run-items li.done").count() == 2
                      and page.locator("#run-items li.doing .seg i").get_attribute("style") == "width:30%"
                      and page.locator("#run-parts li.doing .seg i").get_attribute("style") == "width:46%"
                      and text("#run-count") == "Interviews in this part: 2 of 5 finished. The one in hand: 30% tidied.",
                      text("#run-count"))
                told[0] = 1                     # 3.1.0: every part has its own second bar while it is done
                page.wait_for_function("() => document.querySelector('#run-count') && document.querySelector('#run-count').textContent.indexOf('Steps') === 0", timeout=20000)
                check("the site shows its four steps in the second bar, and how far the step in hand is",
                      page.locator("#run-items li").count() == 4 and page.locator("#run-items li.done").count() == 1
                      and text("#run-count") == "Steps in this part: 1 of 4 finished. Now: making the pages, 25% done."
                      and page.locator("#run-items li.doing").get_attribute("title") == "Step 2 of 4: making the pages"
                      and page.locator("#run-parts li.doing .lab").inner_text() == "site", text("#run-count"))
                shot(page, "11b-the-site-part-way")
                told[0] = 2
                page.wait_for_function("() => document.querySelector('#run-count') && document.querySelector('#run-count').textContent.indexOf('Transcripts') === 0", timeout=20000)
                check("anonymising shows a segment for each transcript",
                      page.locator("#run-items li").count() == 7 and text("#run-count") == "Transcripts in this part: 2 of 7 finished."
                      and page.locator("#run-parts li.doing .lab").inner_text() == "apply", text("#run-count"))
                told[0] = 3
                page.unroute("**/prep/run")
                page.wait_for_selector("#rp-table", timeout=300000)
                page.wait_for_function("() => document.querySelector('#run-go').dataset.run === 'start'", timeout=300000)
                check("it ends by itself, and step 3 says finished", state(3).startswith("finished"), state(3) + " | " + text("#run-out"))
                rp = text("#rp-table")
                check("the report counts what was kept, what was reverted and the twins",
                      "interviews tidied" in rp and "pieces as the model tidied them (kept)" in rp and "twins made" in rp
                      and "share of words changed" in rp, rp)
                check("the record says what made it, and never the key", "tidy-2" in page.locator("#rp-made").inner_html()
                      and "piece words" in page.locator("#rp-made").inner_html() and rcfg.key not in page.content())
                check("the server it found running was left running", lm.status(rcfg)["answering"])
                files = text("#pf")
                check("every interview is in the project from its twin", files.count("tidied on this computer") >= 4 and "Zoom's turns" not in files, files)
                # ---- the side line: the local second look at the twins (build step 7) ----------
                n_twins = files.count("tidied on this computer")
                page.check('input[data-route="code"][value="paste"]')
                page.wait_for_selector("#look-go", timeout=60000)
                page.evaluate("() => { document.querySelector('#opt-look').open = false; }")
                check("the check of the anonymised copies is an optional part, closed, and says it has not been taken",
                      page.locator("#st-side h3").count() == 1 and not page.locator("#look-go").is_visible()
                      and text("#ss-look") == "not taken" and W("outside.check.heading") in text("#opt-look > summary"), text("#opt-look > summary"))
                check("by copy and paste nothing waits for it: an interview can be chosen at once",
                      not page.locator("#pc-src").is_disabled() and "until" not in text("#jb-d"), text("#jb-d")[:200])
                page.click("#opt-look > summary")
                check("opened, it says it is a choice and counts what has been checked",
                      text("#look-state").startswith("0 of %d anonymised copies" % n_twins) and not page.locator("#look-go").is_disabled()
                      and "does not wait" in text("#blook"), text("#look-state"))
                page.click("#look-go")
                page.wait_for_function("() => document.querySelector('#look-state').textContent.indexOf('%d of %d anonymised cop') === 0" % (n_twins, n_twins), timeout=300000)
                check("the model on this computer reads every twin, and the page counts it", page.locator("#look-counts").count() == 1
                      and "twins read" in page.locator("#look-counts").inner_html(), text("#look-out"))
                check("what Qualcite itself wrote into a twin is not offered as a find",
                      not [t for t in (page.locator("#pg").inner_text() if page.locator("#pg").count() else "").split() if t.startswith("[Researcher")])
                page.check('input[data-route="code"][value="claude"]')
                page.wait_for_selector('[data-act="ai-export"]', timeout=60000)
                check("with Claude the export has its own button, and the check stays an optional part",
                      page.locator("#jb-d #look-go").count() == 0 and page.locator("#opt-look #look-go").count() == 1
                      and text("#ss-look") == "all %d checked" % n_twins and "second look" not in text("#jb-d"), text("#ss-look"))
                page.click('[data-act="ai-export"]')
                page.wait_for_function("() => document.querySelector('#ex-why') || !document.querySelector('#sc-4d').hidden", timeout=120000)
                waiting = page.locator("#pg tr[data-row]").count() + page.locator("#pm tr[data-maderow]").count()
                why = text("#ex-why") if page.locator("#ex-why").count() else ""
                check("the export is written when nothing waits for a decision, and otherwise says what holds it up",
                      ("Not written" in why and ("checking" in why or "a decision" in why)) if waiting else "interviews" in text("#sc-4d"),
                      "%d waiting | %s | %s" % (waiting, why, text("#sc-4d") if not why else ""))
                # ---- step 6: the identifiable NVivo file with recordings (build step 9) -------
                page.wait_for_selector("#nv-build:not([disabled])", timeout=60000)
                check("step 6 offers the NVivo file with recordings, not yet written",
                      "Not written yet" in text("#nv-status") and page.locator("#nv-folder").is_disabled(), text("#nv-status"))
                page.click("#nv-build")
                page.wait_for_selector("#nv-fresh", timeout=120000)
                nv = text("#nv-status")
                made = [f for f in os.listdir(os.path.join(p["locked"], "nvivo")) if f.endswith("_NVivo_identifiable.qdpx")]
                check("it is written into the locked store and the page counts it",
                      len(made) == 1 and "with a recording" in nv and "rows" in nv and "locked" in text("#nv-path").lower(), nv)
                check("no NVivo file with real names is in the project folder",
                      not [f for _d, _s, fs in os.walk(p["root"]) for f in fs if f.endswith("identifiable.qdpx")])
                shot(page, "04-workflow-run")
                # the page as it opens when the run is done: one card open, and what the line names is there
                page.goto(base + "#/p/" + pid)
                page.reload()
                page.wait_for_selector("#now")
                page.wait_for_function("() => document.querySelectorAll('#main .card.wf:not(.folded), #wf-store:not(.folded)').length === 1")
                open_after = page.evaluate("document.querySelector('#main .card.wf:not(.folded), #wf-store:not(.folded)').id")
                check("after a run the page opens with one card open, and no step 5 to 7 anywhere",
                      open_after in ("st-2", "st-3", "st-side")
                      and not [w for w in ("step 5", "step 6", "step 7") if w in page.locator("#main").inner_html()], open_after + " | " + text("#now"))
                shot(page, "07-workflow-after-run-as-opened")
                page.evaluate("() => { document.querySelector('[data-foldpage=\"1\"]').click(); }")
                page.click("#st-3 > h2")
                if not page.locator("#part-7").is_visible():
                    page.click('#run-parts li[data-part="7"]')
                check("a click on the green site segment offers to open the site or build it again, with its details; its words stay closed",
                      page.locator("#si-open").is_visible() and not page.locator("#si-open").is_disabled()
                      and text("#only-7") == W("step4.site.build-again.button") and page.locator("#si-built").is_visible() and page.locator("#si-path").is_visible()
                      and not page.locator("#si-save").is_visible(), text("#part-7")[:200])
                shot(page, "08-the-site-segment")
                classes = [x.get_attribute("class") for x in page.locator("#run-parts li").all()]
                check("after the run the bar stays, every segment green, the report last", len(classes) == 9 and all("done" in c for c in classes), str(classes))
                check("the report does not open by itself when the run ends", not page.locator("#part-all").is_visible())
                page.click("#run-report")
                check("a click on the green report segment opens the report, under the bar", page.locator("#part-all #rp-table").is_visible())
                page.click('#run-parts li[data-part="3"]')
                check("a segment says what its part did in the last run",
                      text("#ps-3").startswith("finished") and page.locator("#part-3 #rp-part-3").is_visible()
                      and not page.locator("#part-all").is_visible() and not page.locator("#only-3").is_disabled(), text("#part-3")[:200])
                shot(page, "09-a-part-of-the-run")
                n_runs = len(unattended.record(p["locked"])["runs"])
                page.click('#run-parts li[data-part="4"]')
                page.click("#only-4")
                page.wait_for_selector("#one-4", timeout=120000)
                check("a part done by itself says so, and the report of the last run is not changed by it",
                      "Done by itself" in text("#one-4") and text("#ps-4").startswith("finished")
                      and len(unattended.record(p["locked"])["runs"]) == n_runs, text("#one-4"))
                shot(page, "10-a-part-by-itself")
                check("no name reached the project folder in the run", leaks_in(p["root"], leaks) == [], str(leaks_in(p["root"], leaks)[:3]))
            finally:
                rfake.stop()
            check("no errors in the browser console after the run", errors == [], str(errors[:3]))
            browser.close()
    finally:
        if site:
            site.stop()
        server.stop()
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d of %d checks passed" % (sum(RESULTS), len(RESULTS)))
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
