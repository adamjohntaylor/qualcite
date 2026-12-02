#!/usr/bin/env python3
"""browser_check.py - drive the interface in a headless browser, on the synthetic
study, on a spare port. Not part of `unittest discover`: it needs Playwright
and a Chrome or Chromium on this computer.

    python -B tests/browser_check.py [--shots FOLDER]

Prints one line per check and exits 1 if any failed. Nothing here reads a
real study.
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
import qdpx                             # noqa: E402
from test_app import Server             # noqa: E402
from test_qdpx import NS, altered       # noqa: E402

RESULTS = []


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
    server = Server(p["machine"])
    base = "http://localhost:%d/" % server.port
    pid = model.Project(p["root"]).id
    errors = []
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
            page = browser.new_page(viewport={"width": 1380, "height": 900})
            # a refusal (status 400) is an answer the page shows, not a fault; Chrome logs it all the same
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "status of 400" not in m.text else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            outside = []
            page.on("request", lambda r: outside.append(r.url) if not r.url.startswith(base) else None)
            page.on("dialog", lambda d: d.accept())

            def act(selector, wait_for):
                page.click(selector)
                page.wait_for_selector(wait_for, timeout=120000)

            # ---- home, and the New project dialog ---------------------------------
            page.goto(base)
            page.wait_for_selector("text=Start a new project")
            check("home lists the synthetic project", page.locator("table a b", has_text="Shared-Ground").count() == 1)
            check("no version switch and no amber bar", page.locator("#track, #banner").count() == 0)
            page.click("#np-open")
            page.fill("#np-name", "Second Study")
            page.fill("#np-folder", p["onedrive"])
            check("the dialog shows where the locked store will be",
                  "Qualcite-locked" in page.inner_text("#np-locked") and "Second Study" in page.inner_text("#np-locked"))
            page.click("#np-go")
            page.wait_for_selector("#np-err:not([hidden])")
            check("a refusal is shown as the model words it", "cannot be the OneDrive folder itself" in page.inner_text("#np-err"))
            page.click('#np [data-browse="np-folder"]')
            page.wait_for_selector(".picker .pk-item, .picker .pk-list p")
            box = page.locator(".picker").bounding_box()
            on_top = page.evaluate("([x, y]) => !!document.elementFromPoint(x, y).closest('.picker')",
                                   [box["x"] + box["width"] / 2, box["y"] + 20])
            check("Browse opens the folder picker in front of the dialog", on_top)
            page.click(".picker .pk-cancel")
            page.fill("#np-folder", os.path.join(tmp, "research2", "Second"))
            page.click("#np-addg")
            page.fill('#np-groups input[data-k="code"]', "PRIN")
            page.fill('#np-groups input[data-k="label"]', "Principals")
            shot(page, "01-new-project")
            page.click("#np-go")
            page.wait_for_selector("text=Prepare transcripts")
            check("a new project is made in two places",
                  os.path.isfile(os.path.join(tmp, "research2", "Second", model.PROJECT_FILE))
                  and os.path.isdir(os.path.join(p["onedrive"], "Qualcite-locked", "Second Study", "raw")))
            check("its Prepare page shows an empty locked store", "0 Zoom transcripts" in page.inner_text("#ss-1"))
            page.click('button.info[data-dialog="p-1"]')
            check("an i button opens its explanation", page.locator("dialog#p-1[open]").count() == 1)
            page.click("dialog#p-1 [data-close]")

            # ---- Prepare, on the synthetic study -----------------------------------
            page.goto(base + "#/p/%s/prepare" % pid)
            page.wait_for_selector("#ss-1")
            check("step 1 counts the raw transcripts and recordings",
                  "4 Zoom transcripts" in page.inner_text("#ss-1") and "4" in page.inner_text("#st-1 .grid"))
            act('[data-act="scan"]', "#sc-2:not([hidden])")
            check("Find the names reports counts", "transcripts: 4" in page.inner_text("#sc-2"), page.inner_text("#sc-2"))
            syn.fill_review(p["review"])                  # the researcher's decisions, as made in Excel
            page.click('[data-act="build"]')
            page.wait_for_function("document.querySelector('#ss-2').textContent === 'table built'", timeout=120000)
            check("Build the table", True)
            for sheet, term, sub in syn.REPLACE + [("Retained verbatim", k, k) for k in syn.KEEP]:
                page.fill("#pa-sheet", sheet)
                page.fill("#pa-term", term)
                page.fill("#pa-sub", sub)
                page.click('[data-act="add"]')
                page.wait_for_function("document.querySelector('#pa-term').value === ''", timeout=60000)
            check("rows are added to the table from step 4", True)
            page.click('[data-act="apply"]')
            page.wait_for_function("document.querySelector('#ss-3').textContent.indexOf('4 anonymised') === 0", timeout=120000)
            check("Anonymise reports counts and no missing group",
                  "transcripts written: 4" in page.inner_text("#sc-3") and page.locator("#nogroup").count() == 0,
                  page.inner_text("#sc-3"))
            # steps 4 and 5 make their own job ready: no sentence is offered for a file that is not there (0.15.3)
            brief4 = os.path.join(p["root"], "work", "review", "HOW-TO-REVIEW.md")
            check("before step 4 is made ready it offers no sentence, and says why",
                  page.locator("#pp-say-review").count() == 0 and page.locator("#pp-nosay-review").count() == 1
                  and "not made ready" in page.inner_text("#pp-ready-review") and not os.path.exists(brief4))
            act('[data-act="review-ready"]', "#sc-4:not([hidden])")
            page.wait_for_selector("#pp-ready-review.ok")
            check("Make it ready for Claude, in step 4, writes the instructions and then shows the sentence",
                  os.path.isfile(brief4) and "transcripts to read: 4" in page.inner_text("#sc-4")
                  and "HOW-TO-REVIEW.md" in page.inner_text("#pp-say-review") and page.locator("#pp-nosay-review").count() == 0,
                  page.inner_text("#sc-4"))
            shutil.rmtree(os.path.join(p["root"], "work", "review", "guidance"))
            os.remove(brief4)                             # so the Hand-over page, below, is seen to write it too
            check("before step 5 is made ready it offers no sentence either",
                  page.locator("#pp-say-tidy").count() == 0 and page.locator("#pp-nosay-tidy").count() == 1)
            act('[data-act="tidy-prepare"]', "#sc-5:not([hidden])")
            check("the transcripts are made ready for tidying", "transcripts made ready: 4" in page.inner_text("#sc-5"))
            check("and step 5 then shows its sentence", "HOW-TO-TIDY.md" in page.inner_text("#pp-say-tidy"))
            page.click('[data-act="finish"]')
            page.wait_for_function("document.querySelector('#ss-6').textContent.indexOf('4 of 4') === 0", timeout=120000)
            check("Build into the project", "new: 4" in page.inner_text("#sc-6"), page.inner_text("#sc-6"))
            shot(page, "02-prepare")

            # ---- sources and one source -----------------------------------------------
            page.goto(base + "#/p/%s" % pid)
            page.wait_for_selector("table td a b")           # the Sources table, not the Prepare page's list
            names = page.locator("table td a b").all_inner_texts()
            check("sources carry anonymised names", sorted(names) == ["COORD_Helena", "COORD_Sylvia", "VOL_Agnes", "VOL_Julian"], str(names))
            shot(page, "03-sources")
            page.click("text=VOL_Julian")
            page.wait_for_selector("#tx .turn")
            check("a source opens as turns of anonymised text",
                  "Anonymised text" in page.inner_text("#s-lede") and "[Researcher 1]" in page.inner_text("#tx"))
            page.fill("#cb-new", "Not consulted")
            page.click("#cb-add")
            page.wait_for_selector("#cb-tree [data-code]")
            # select a sentence with the mouse, then click the code
            box = page.evaluate("""() => {
                const span = [...document.querySelectorAll('#tx span[data-o]')].find(s => s.textContent.includes('nobody asked us'));
                const node = span.firstChild, i = node.textContent.indexOf('The roster'), j = node.textContent.indexOf('asked us.') + 9;
                const r = document.createRange(); r.setStart(node, i); r.setEnd(node, j);
                const rects = r.getClientRects(); const a = rects[0], b = rects[rects.length - 1];
                span.scrollIntoView({block: 'center'});
                const a2 = r.getClientRects()[0], b2 = r.getClientRects()[r.getClientRects().length - 1];
                return [a2.left + 1, a2.top + a2.height / 2, b2.right - 1, b2.top + b2.height / 2];
            }""")
            page.mouse.move(box[0], box[1])
            page.mouse.down()
            page.mouse.move(box[2], box[3], steps=8)
            page.mouse.up()
            page.wait_for_selector("#selbox:not([hidden]) q")
            check("selecting text shows the passage", "The roster comes out and nobody asked us." in page.inner_text("#selbox q"),
                  page.inner_text("#selbox q"))
            page.click("#cb-tree [data-code] .nm")
            page.wait_for_selector("#tx span.c")
            check("clicking a code codes the passage",
                  page.inner_text("#tx span.c") == "The roster comes out and nobody asked us.", page.inner_text("#tx span.c"))
            page.click("#tx span.c")
            page.wait_for_selector("#selbox [data-del]")
            page.click("#selbox [data-del]")
            page.wait_for_function("document.querySelectorAll('#tx span.c').length === 0")
            check("a coding can be removed", True)
            # code it again so later pages have something to show
            page.mouse.move(box[0], box[1])
            page.mouse.down()
            page.mouse.move(box[2], box[3], steps=8)
            page.mouse.up()
            page.wait_for_selector("#selbox:not([hidden]) q")
            page.click("#cb-tree [data-code] .nm")
            page.wait_for_selector("#tx span.c")
            # the recording
            page.wait_for_selector("#player audio, #player video")
            src = page.get_attribute("#player audio, #player video", "src")
            check("the player asks for the recording by source id, with no file name",
                  src.startswith("/media/%s/" % pid) and "Recording" not in src and ".m4a" not in src and ".wav" not in src, src)
            page.locator("#tx .turn .ts").nth(3).click()
            page.wait_for_function("(() => { const m = document.querySelector('#player audio, #player video'); return m && m.currentTime > 1; })()",
                                   timeout=20000)
            t = page.evaluate("document.querySelector('#player audio, #player video').currentTime")
            want = float(page.locator("#tx .turn .ts").nth(3).get_attribute("data-t"))
            check("clicking a timestamp plays the recording from there", abs(t - want) < 3, "%s vs %s" % (t, want))
            check("the turn being played is marked", page.locator("#tx .turn.now").count() == 1)
            shot(page, "04-source")

            # ---- codebook ---------------------------------------------------------------
            page.goto(base + "#/p/%s/codes" % pid)
            page.wait_for_selector("#ct [data-code]")
            page.fill("#nc-name", "Council")
            page.fill("#nc-desc", "dealings with the council")
            page.click("#nc-go")
            page.wait_for_function("document.querySelectorAll('#ct [data-code]').length === 2")
            page.fill("#ec-name", "Local council")
            page.click("#ec-save")
            page.wait_for_function("[...document.querySelectorAll('#ct .nm')].some(n => n.textContent === 'Local council')")
            check("a code is added and renamed on the Codebook page", True)
            page.wait_for_selector("#mx table")
            check("the matrix shows codings by source", "vol_julian" in page.inner_text("#mx").lower(), page.inner_text("#mx")[:80])
            page.click("#ct .nm >> text=Not consulted")
            page.click("#ce a >> text=Passages")
            page.wait_for_selector(".extract")
            check("a code's passages are listed", "nobody asked us" in page.inner_text(".extract .txt"))

            # ---- search -------------------------------------------------------------------
            page.goto(base + "#/p/%s/search" % pid)
            page.fill("#sq", "roster w/5 appeared")
            page.press("#sq", "Enter")
            page.wait_for_selector("article.doc")
            check("a proximity search finds its turn", page.locator("article.doc").count() == 1
                  and "VOL_Agnes" in page.inner_text("article.doc .title"))
            page.click("article.doc .title a")
            page.wait_for_selector("#spane .cturn.here mark")
            check("the hit opens in context with its words marked", page.locator("#spane .cturn.here mark").count() >= 2)
            check("the context pane offers playback", page.locator("#spane a", has_text="play from here").count() == 1)
            shot(page, "05-search")
            page.fill("#sq", "roster AND")
            page.press("#sq", "Enter")
            page.wait_for_selector("#sr .error")
            check("a bad query is explained", "Query:" in page.inner_text("#sr .error"))

            # ---- AI coding ----------------------------------------------------------------
            page.goto(base + "#/p/%s/ai" % pid)
            page.click("#ai-ex")
            page.wait_for_selector("#ai-exo:not([hidden])")
            check("the AI export is written", "4 sources" in page.inner_text("#ai-exo"), page.inner_text("#ai-exo"))
            with open(os.path.join(p["root"], "ai_export", "codings.json"), "w", encoding="utf-8") as f:
                json.dump({"codebook": [{"code": "Council > Lease", "description": "the yearly lease"}],
                           "codings": [{"source": "COORD_Helena", "n": 3, "whole": True, "codes": ["Council > Lease"]}]}, f)
            page.click("#ai-im")
            page.wait_for_selector("#ai-imo table")
            check("an AI's codings are imported", "1 codings added" in page.inner_text("#ai-imo").replace("\n", " "),
                  page.inner_text("#ai-imo"))

            # ---- export, settings, help -----------------------------------------------------
            page.goto(base + "#/p/%s/export" % pid)
            page.wait_for_selector("text=Download .qdpx")
            page.wait_for_function("(() => { const t = document.querySelector('#qx-status').textContent; "
                                   "return t.includes('Last written') && !t.includes('brought up to date'); })()",
                                   timeout=30000)
            check("the Export page says when the file was last written, and what is in it",
                  "Last written:" in page.inner_text("#qx-written") and "4 interviews" in page.inner_text("#qx-written")
                  and "2 Sets" in page.inner_text("#qx-written"), page.inner_text("#qx-written"))
            if have_lxml:
                check("and that it is valid REFI-QDA", page.locator("#qx-valid .pill.ok", has_text="valid").count() == 1,
                      page.inner_text("#qx-valid"))
            else:
                check("and that it was not validated, with what to do", "Install-pipeline-requirements.cmd"
                      in page.inner_text("#qx-valid"), page.inner_text("#qx-valid"))
            with page.expect_download() as dl:
                page.click("text=Download .qdpx")
            check("the .qdpx downloads", dl.value.suggested_filename.endswith(".qdpx"))
            got = os.path.join(tmp, "downloaded.qdpx")
            dl.value.save_as(got)
            with open(got, "rb") as f1, open(os.path.join(p["root"], "qdpx", "Shared-Ground.qdpx"), "rb") as f2:
                check("the download is the file the project keeps", f1.read() == f2.read())
            check("the Import page is gone", page.locator("#nav a", has_text="Import").count() == 0)
            for dialog in ("i-qout", "i-qin", "i-qfile", "i-qcheck"):
                page.click('button.info[data-dialog="%s"]' % dialog)
                opened = page.locator("dialog#%s[open]" % dialog).count() == 1
                page.click("dialog#%s [data-close]" % dialog)
                check("the i button %s opens its explanation" % dialog, opened)

            def elsewhere(root, texts):                    # work done in another program: one code, one coding
                codes = root.find(NS + "CodeBook").find(NS + "Codes")
                ET.SubElement(codes, NS + "Code", {"guid": "aaaaaaaa-0000-4000-8000-0000000000aa", "name": "Tools",
                                                   "isCodable": "true"})
                src = next(x for x in root.iter(NS + "TextSource") if x.get("name") == "COORD_Sylvia")
                at = texts["Sources/%s.txt" % src.get("guid")].index("tool budget")
                sel = ET.Element(NS + "PlainTextSelection", {"guid": "aaaaaaaa-0000-4000-8000-0000000000ab",
                                                             "startPosition": str(at), "endPosition": str(at + 11)})
                cod = ET.SubElement(sel, NS + "Coding", {"guid": "aaaaaaaa-0000-4000-8000-0000000000ac"})
                ET.SubElement(cod, NS + "CodeRef", {"targetGUID": "aaaaaaaa-0000-4000-8000-0000000000aa"})
                src.insert(1, sel)
            back = altered(got, os.path.join(tmp, "from-elsewhere.qdpx"), elsewhere)
            n_codes = len(server.get("/api/p/%s/summary" % pid)["codes"])
            page.fill("#qi-path", back)
            page.click("#qi-check")
            page.wait_for_selector("#qi-go")
            check("Check counts what would come in", "Import 1 new code and 1 new coding" in page.inner_text("#qi-go")
                  and "Tools" in page.inner_text("#qi-out"), page.inner_text("#qi-out")[:200])
            check("Check changes nothing", len(server.get("/api/p/%s/summary" % pid)["codes"]) == n_codes)
            shot(page, "06a-export-check")
            page.click("#qi-go")
            page.wait_for_selector("#qi-done")
            names = [c["name"] for c in server.get("/api/p/%s/summary" % pid)["codes"]]
            check("Import brings the code and the coding in", "1 new code and 1 new coding" in page.inner_text("#qi-done")
                  and "Tools" in names, page.inner_text("#qi-done"))
            page.click("#qi-check")
            page.wait_for_selector("#qi-none")
            check("a second import of the same file has nothing to add", True)
            page.wait_for_function("document.querySelector('#qx-written').textContent.includes('4 codes')", timeout=30000)
            check("the project's own file follows the import", True)

            # ---- the site: built from the project, opened through Qualcite, and opened from disk ----------
            page.goto(base + "#/p/%s/site" % pid)
            page.wait_for_selector("#si-built")
            check("the Site page is in the menu and says the site is not built yet",
                  page.locator("#nav a", has_text="Site").count() == 1 and "Not built yet" in page.inner_text("#si-built")
                  and page.is_disabled("#si-open"))
            check("it says two paragraphs of the template wait to be replaced", "2 paragraphs" in page.inner_text("#si-todo"))
            for dialog in ("si-i-site", "si-i-build", "si-i-open", "si-i-folder", "si-i-words", "si-i-title", "si-i-lede",
                           "si-i-ethics", "si-i-about", "si-i-reset"):
                page.click('button.info[data-dialog="%s"]' % dialog)
                opened = page.locator("dialog#%s[open]" % dialog).count() == 1
                page.click("dialog#%s [data-close]" % dialog)
                check("the i button %s opens its explanation" % dialog, opened)
            page.click("#si-build")
            page.wait_for_selector("#si-fresh", timeout=60000)
            check("Build the site builds it and says what is in it", "4 interviews" in page.inner_text("#si-built")
                  and "2 groups" in page.inner_text("#si-built"), page.inner_text("#si-built"))
            ethics = page.input_value("#si-ethics")
            ethics = ethics.replace(ethics[ethics.index("[Name the committee"):ethics.index("## Use of AI")],
                                    "Approved by the committee of an invented university, number 2026-001.\n\n")
            ethics = ethics[:ethics.index("[Say whether")] + "An AI made a first pass at coding, on anonymised text only.\n"
            page.fill("#si-ethics", ethics)
            page.click("#si-save")
            page.wait_for_selector("#si-stale")
            check("saving my own words clears the reminder and marks the site out of date",
                  page.locator("#si-todo").count() == 0 and "out of date" in page.inner_text("#si-built"))
            page.click("#si-build")
            page.wait_for_selector("#si-fresh", timeout=60000)
            shot(page, "09-site-page")
            site_out = []
            with page.expect_popup() as pop:
                page.click("#si-open")
            site = pop.value
            site.on("pageerror", lambda e: errors.append(str(e)))
            site.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            site.on("request", lambda r: site_out.append(r.url) if not r.url.startswith(base) else None)
            site.wait_for_url("**/site/%s/index.html" % pid)
            site.wait_for_selector("h1")
            check("Open the site opens it through Qualcite, in a new tab",
                  site.url == base + "site/%s/index.html" % pid and "Shared-Ground" in site.inner_text("h1"), site.url)
            check("the site's menu has Groups, Search, Ethics and About",
                  [a for a in site.locator(".site-nav a").all_inner_texts()]
                  == ["Overview", "Sources (4)", "Codebook", "Groups", "Search", "Ethics", "About"],
                  str(site.locator(".site-nav a").all_inner_texts()))
            site.click(".site-nav a >> text=Ethics")
            site.wait_for_selector(".prose")
            check("the Ethics page carries my words and the statement about recordings",
                  "number 2026-001" in site.inner_text(".prose") and "The recordings are not anonymised" in site.inner_text(".prose"))
            site.click(".site-nav a >> text=Sources")
            site.wait_for_selector(".group-filter")
            site.click('.group-filter button[data-group="COORD"]')
            shown = site.evaluate("[...document.querySelectorAll('[data-group-of]')].filter(s => !s.hidden).map(s => s.dataset.groupOf)")
            check("a group filter shows that group's interviews and hides the rest", shown == ["COORD"], str(shown))
            site.click('.group-filter button[data-group=""]')
            site.click("text=VOL_Julian")
            site.wait_for_selector("#player audio, #player video", timeout=20000)
            marks = site.locator("#tx mark").all_inner_texts()
            check("the interview's coded passage is highlighted on the site",
                  marks == ["The roster comes out and nobody asked us."], str(marks))
            src = site.get_attribute("#player audio, #player video", "src")
            julian = site.get_attribute("#player", "data-source")
            check("the site's player asks Qualcite for the recording by source id, with no file name",
                  src == "/media/%s/%s" % (pid, julian) and "Recording" not in src and "." not in src, src)
            check("the page says the recording is not anonymised", "A real name spoken aloud will be heard" in site.inner_text("#player"))
            site.locator("#tx .turn a.ts").nth(3).click()
            site.wait_for_function("(() => { const m = document.querySelector('#player audio, #player video'); return m && m.currentTime > 1; })()",
                                   timeout=20000)
            t = site.evaluate("document.querySelector('#player audio, #player video').currentTime")
            want = float(site.locator("#tx .turn a.ts").nth(3).get_attribute("data-t"))
            check("on the site, clicking a timestamp plays the recording from there, through Qualcite", abs(t - want) < 3,
                  "%s vs %s" % (t, want))
            check("and the turn being played is marked", site.locator("#tx .turn.now").count() == 1)
            site.evaluate("document.querySelector('#player audio, #player video').pause()")
            shot(site, "10-site-source")
            site.goto(base + "site/%s/codes/Not-consulted.html" % pid)
            site.wait_for_selector(".extract")
            check("a code's page shows its passage", "nobody asked us" in site.inner_text(".extract .hit"))
            site.click(".extract .src a")
            site.wait_for_selector("#tx .turn.flash")
            check("and its link goes to the passage in the interview", "#sel-" in site.url
                  and "nobody asked us" in site.inner_text("#tx .turn.flash"))
            site.goto(base + "site/%s/groups.html" % pid)
            site.wait_for_selector("#matrix")
            check("the Groups page sets each code against each group",
                  "Not consulted" in site.inner_text("#matrix") and site.locator("#matrix thead th.group-col").count() == 2)
            site.click('.matrix-controls button[data-measure="c"]')
            check("and switches between interviews and codings", site.locator("#matrix.show-c").count() == 1)
            shot(site, "11-site-groups")
            site.goto(base + "site/%s/search.html" % pid)
            site.wait_for_function("!document.querySelector('#go').disabled", timeout=20000)
            site.fill("#q", "roster w/5 appeared")
            site.press("#q", "Enter")
            site.wait_for_selector("article.doc")
            check("the site's search finds the same turn as the app's", site.locator("article.doc").count() == 1
                  and "VOL_Agnes" in site.inner_text("article.doc"), site.inner_text("#results")[:120])
            href = site.get_attribute("article.doc li.hit .snip a", "href")
            check("a hit links to its turn in the interview", re.match(r"^sources/VOL-Agnes\.html#ts-[\d-]+$", href or "") is not None, href)
            site.goto(base + "site/%s/%s" % (pid, href))
            site.wait_for_selector("#tx .turn.flash")
            check("and the link lands on that turn", "roster" in site.inner_text("#tx .turn.flash").lower())
            shot(site, "12-site-search")
            # the project changes: every page of the site says it is out of date
            extra = server.post("/api/p/%s/code" % pid, {"name": "Made after the build"})["id"]
            site.goto(base + "site/%s/index.html" % pid)
            site.wait_for_selector("#qc-note:not([hidden])")
            check("a page of the site says when the project has changed since it was built",
                  "changed since this site was built" in site.inner_text("#qc-note"))
            server.post("/api/p/%s/code/delete" % pid, {"id": extra})
            check("the site asked for nothing outside this computer", site_out == [], str(site_out[:3]))
            site.close()
            # a browser Qualcite has not let in is sent to the app, let in, and returned to its page
            fresh = browser.new_context(viewport={"width": 1380, "height": 900})
            page3 = fresh.new_page()
            page3.on("pageerror", lambda e: errors.append(str(e)))
            page3.goto(base + "site/%s/sources/VOL-Julian.html" % pid)
            page3.wait_for_selector("#player audio, #player video", timeout=30000)
            check("a site page asked for afresh comes back by way of the app, and plays",
                  page3.url == base + "site/%s/sources/VOL-Julian.html" % pid, page3.url)
            # opened straight from its folder: readable, searchable, silent, and nothing asked of anyone
            disk_out = []
            page3.on("request", lambda r: disk_out.append(r.url) if not r.url.startswith("file://") else None)
            page3.goto("file://" + os.path.join(p["root"], "site", "sources", "VOL-Julian.html").replace(os.sep, "/"))
            page3.wait_for_selector("#player .silent")
            page3.wait_for_timeout(600)
            check("opened from its folder the interview is readable, with its highlights",
                  page3.locator("#tx mark").all_inner_texts() == ["The roster comes out and nobody asked us."])
            check("and silent, and says why",
                  page3.locator("#player audio, #player video").count() == 0
                  and "opened straight from its folder" in page3.inner_text("#player"), page3.inner_text("#player"))
            page3.goto("file://" + os.path.join(p["root"], "site", "search.html").replace(os.sep, "/") + "?q=roster")
            page3.wait_for_selector("article.doc", timeout=20000)
            check("and the search works from the folder too", page3.locator("article.doc").count() >= 1)
            check("a page opened from its folder asks nothing of Qualcite or anyone else", disk_out == [], str(disk_out[:3]))
            shot(page3, "13-site-from-disk")
            fresh.close()

            # ---- a character JavaScript counts as two: the passage coded is the passage selected --------
            sylvia = next(x for x in model.Project(p["root"]).sources if x["name"] == "COORD_Sylvia")
            tpath = os.path.join(p["root"], "work", "text", sylvia["id"] + ".txt")
            with open(tpath, encoding="utf-8") as f:
                text = f.read()
            with open(tpath, "w", encoding="utf-8", newline="\n") as f:
                f.write(text.replace("We have what we call", "\U0001F331 We have what we call \U0001D11E", 1))
            page.goto(base + "#/p/%s/s/%s" % (pid, sylvia["id"]))
            page.wait_for_selector("#tx .turn")
            box = page.evaluate("""() => {
                const span = [...document.querySelectorAll('#tx span[data-o]')].find(s => s.textContent.includes('First Sunday'));
                const node = span.firstChild, i = node.textContent.indexOf('First Sunday'), j = node.textContent.indexOf('welcome.') + 8;
                span.scrollIntoView({block: 'center'});
                const r = document.createRange(); r.setStart(node, i); r.setEnd(node, j);
                const rs = r.getClientRects(), a = rs[0], b = rs[rs.length - 1];
                return [a.left + 1, a.top + a.height / 2, b.right - 1, b.top + b.height / 2];
            }""")
            page.mouse.move(box[0], box[1])
            page.mouse.down()
            page.mouse.move(box[2], box[3], steps=8)
            page.mouse.up()
            page.wait_for_selector("#selbox:not([hidden]) q")
            page.click("#cb-tree [data-code] .nm >> text=Tools")
            page.wait_for_selector("#tx span.c >> text=First Sunday")
            want = "First Sunday of the month, everyone's welcome."
            shown = [t for t in page.locator("#tx span.c").all_inner_texts() if "Sunday" in t]
            view = server.get("/api/p/%s/source/%s" % (pid, sylvia["id"]))
            new_text = open(tpath, encoding="utf-8").read()
            kept = [new_text[c["start"]:c["end"]] for c in view["codings"]]
            check("after an emoji, the passage highlighted is the passage selected", shown == [want], str(shown))
            check("and the passage kept in the project is the same", want in kept, str(kept))
            shot(page, "06b-astral")
            page.goto(base + "#/p/%s/settings" % pid)
            page.wait_for_selector("#sg input")
            page.wait_for_selector("#sl .locked-line")
            check("the settings show the locked store as known", "Known on this computer" in page.inner_text("#sl"))
            page.locator("#sg [data-gx]").first.click()
            page.click("#sg-save")
            page.wait_for_selector("#sg-err:not([hidden])")
            check("a group with interviews cannot be removed", "cannot be removed" in page.inner_text("#sg-err"))
            shot(page, "06-settings")
            page.click("#helplink")
            page.wait_for_selector(".help h2#places")
            text = page.inner_text(".help")
            check("Help has 'Where things are kept' and no two-versions section",
                  "Where things are kept" in text and "two versions of each transcript" not in text.lower())
            shot(page, "07-help")

            # ---- 0.15.0: the footer on every page, and folding on every page that has sections ----
            credit = page.inner_text("#credit")
            check("the footer names the author, Claude Code and the version",
                  re.fullmatch(r"By ajt, developed with Claude Code\. Version \d+\.\d+\.\d+", credit) is not None, credit)
            check("Help has Fold all and Unfold all, once", page.locator("#main [data-foldpage]").count() == 2)
            sections = page.locator(".help section.foldable").count()
            page.click('#main [data-foldpage="1"]')
            check("Fold all folds every section of Help, leaving the headings",
                  sections >= 10 and page.locator(".help section.folded").count() == sections
                  and not page.locator(".help section.foldable > p").first.is_visible()
                  and page.locator(".help h2#places").is_visible())
            shot(page, "07b-help-folded")
            page.click(".help h2#places")
            check("a click on a heading unfolds that section only",
                  page.locator(".help section.folded").count() == sections - 1
                  and page.locator("#places button.fold").get_attribute("aria-expanded") == "true")
            page.evaluate("location.hash = '#/help/handover'")
            page.wait_for_function("!document.querySelector('#handover').parentNode.classList.contains('folded')")
            check("a link into a folded section of Help opens it", True)
            page.click('#main [data-foldpage="0"]')
            check("Unfold all opens them all", page.locator(".help section.folded").count() == 0)
            page.goto(base + "#/p/%s/settings" % pid)
            page.wait_for_selector("#main .card.foldable")
            check("the footer is on a project's pages too", page.inner_text("#credit") == credit)
            cards = page.locator("#main .card.foldable").count()
            page.locator("#main .card.foldable > h2").first.click()
            check("a card folds on a click of its heading",
                  cards >= 3 and page.locator("#main .card.folded").count() == 1
                  and not page.locator("#main .card.folded > :not(h2):not(dialog)").first.is_visible())
            shot(page, "07c-settings-folded")
            page.locator("#main .card.foldable").nth(1).locator("button.info").click()
            check("the i button in a heading opens its note and folds nothing",
                  page.locator("dialog[open]").count() == 1 and page.locator("#main .card.folded").count() == 1)
            page.keyboard.press("Escape")
            page.reload()
            page.wait_for_selector("#main .card.foldable")
            check("what is folded is remembered", page.locator("#main .card.folded").count() == 1)
            page.click('#main [data-foldpage="0"]')
            check("and Unfold all clears it", page.locator("#main .card.folded").count() == 0)
            for where, h1 in (("", ""), ("ai", "AI coding"), ("handover", "Hand over to an AI"), ("export", "Export"), ("site", "Site")):
                page.goto(base + ("#/p/%s/%s" % (pid, where)).rstrip("/"))
                page.wait_for_function("h => { var e = document.querySelector('#main h1'); return e && (h ? e.textContent === h : e.textContent !== 'Settings'); }", arg=h1)
                page.wait_for_load_state("networkidle")       # each page finishes drawing before the next is asked for
                page.wait_for_timeout(200)
                n, bars = page.locator("#main .card.foldable").count(), page.locator('#main [data-foldpage="1"]').count()
                check("page '%s': Fold all is offered wherever there are sections, once" % (where or "sources"),
                      bars == (1 if n else 0) and (n > 0) == (where != ""), "%d cards, %d bars" % (n, bars))
            page.goto(base + "#/p/%s/prepare" % pid)
            page.wait_for_selector("#st-1")
            check("Prepare keeps its own Fold all, and gains no second one",
                  page.locator("#main [data-foldall]").count() == 2 and page.locator("#main [data-foldpage]").count() == 0)
            page.goto(base + "#/help")
            page.wait_for_selector(".help h2#places")

            # ---- hand-over: what is waiting for an AI, the Claude route, the second look, copy and paste ----
            page.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=base.rstrip("/"))

            def clip():
                return page.evaluate("navigator.clipboard.readText()")
            page.goto(base + "#/p/%s/handover" % pid)
            page.wait_for_selector("#ho-n")
            check("the Hand-over page is in the menu and counts the anonymised transcripts",
                  page.locator("#nav a", has_text="Hand-over").count() == 1 and page.inner_text("#ho-n") == "4")
            check("it says how many are waiting for an AI, by job",
                  "4 waiting" in page.inner_text("#hs-review") and "4 waiting" in page.inner_text("#hs-tidy")
                  and "waiting" in page.inner_text("#hs-code"), page.inner_text("#ho-sum"))
            check("the folder an AI is given is the project folder", page.inner_text("#ho-path") == p["root"], page.inner_text("#ho-path"))
            page.click('#ho-folder [data-copy="ho-path"]')
            check("Copy the path puts the project folder on the clipboard", clip() == p["root"], clip())
            for dialog in ("ho-i-folder", "ho-i-review", "ho-i-tidy", "ho-i-code", "ho-i-claude", "ho-i-paste", "ho-i-ready",
                           "ho-i-src"):
                page.locator('button.info[data-dialog="%s"]' % dialog).first.click()
                opened = page.locator("dialog#%s[open]" % dialog).count() == 1
                page.click("dialog#%s [data-close]" % dialog)
                check("the i button %s opens its explanation" % dialog, opened)
            say = page.inner_text("#ho-say-review")
            check("the sentence for Claude names the project folder and its instructions, and nothing identifiable",
                  say.startswith("Review the anonymised transcripts") and p["root"] in say and "HOW-TO-REVIEW.md" in say
                  and "Qualcite-locked" not in say and p["onedrive"] not in say, say)
            page.click('#hc-review [data-copy="ho-say-review"]')
            check("Copy the sentence puts it on the clipboard", clip() == say, clip())
            page.click('[data-ready="review"]')
            page.wait_for_selector("#ho-ready-review.ok")
            check("Make it ready writes the instructions into the project folder",
                  os.path.isfile(os.path.join(p["root"], "work", "review", "HOW-TO-REVIEW.md")))
            with open(os.path.join(p["root"], "work", "review", "suggestions.json"), "w", encoding="utf-8") as f:
                json.dump({"reviewed": ["COORD_Helena", "VOL_Julian"], "suggestions": [      # stands in for Claude
                    {"term": "post office", "sheet": "Roles and descriptions", "substitution": "[former workplace]",
                     "where": "VOL_Julian 00:00:21 Julian", "certain": False, "why": "a former employer"},
                    {"term": "bless him", "sheet": "Places", "substitution": "[x]", "where": "COORD_Helena"},
                    {"term": "[suburb A] hall", "sheet": "Places", "substitution": "[hall A]", "where": "COORD_Sylvia"}]}, f)
            page.reload()
            page.wait_for_selector("#ho-sug")
            check("what Claude wrote is taken in: two transcripts fewer wait, and three suggestions do",
                  "2 waiting" in page.inner_text("#hs-review") and "3 suggestions are waiting" in page.inner_text("#ho-sug"),
                  page.inner_text("#hs-review") + " / " + page.inner_text("#ho-sug"))
            shot(page, "14-handover")
            page.click("#ho-sug a")
            page.wait_for_selector("#pg table.sug tr[data-row]")
            check("step 4 of Prepare lists the suggestions", page.locator("#pg tr[data-row]").count() == 3
                  and "post office" in page.inner_text("#pg") and "judgement call" in page.inner_text("#pg"))
            check("a phrase that holds a replacement is marked, and its row asks for the raw wording (0.16.0)",
                  page.locator('#pg tr:has-text("[suburb A] hall") input[data-raw]').count() == 1
                  and page.locator('#pg input[data-raw]').count() == 1
                  and "contains a replacement" in page.inner_text('#pg tr:has-text("[suburb A] hall")'))
            check("the sentence for the second look is on the Prepare page too", page.inner_text("#pp-say-review") == say)
            check("Accept all is above the list and counts every row that can go into the table, flagged words included",
                  page.inner_text("#pg-all button") == "Accept all (2)" and "1 cannot go into your table" in page.inner_text("#pg-all")
                  and "asks nothing more" in page.inner_text("#pg-all")
                  and page.locator("#pg-all + table.sug").count() == 1, page.inner_text("#pg-all"))
            check("an ordinary phrase says how often the raw transcripts have it",
                  "Your table would replace it once, in 1 of the 4 raw transcripts"
                  in page.inner_text('#pg tr:has-text("post office")'), page.inner_text('#pg tr:has-text("post office")'))
            page.click('#pg tr:has-text("bless him") [data-sug="reject"]')
            page.wait_for_function("document.querySelectorAll('#pg tr[data-row]').length === 2")
            check("a rejected suggestion leaves the list", "bless him" not in page.inner_text("#pg"))
            page.fill('#pg tr:has-text("post office") input[data-sub]', "[former employer]")
            page.click('#pg tr:has-text("post office") [data-sug="accept"]')     # it asks first; the answer is yes
            page.wait_for_selector("#sc-4:not([hidden])", timeout=60000)
            check("an accepted suggestion is added to the table and leaves the list",
                  "Added to the table" in page.inner_text("#sc-4") and "post office" not in page.inner_text("#pg"),
                  page.inner_text("#sc-4"))
            shot(page, "15-prepare-suggestions")
            # tidying by copy and paste
            page.goto(base + "#/p/%s/handover" % pid)
            page.wait_for_selector("#pt-src")
            agnes = next(x for x in model.Project(p["root"]).sources if x["name"] == "VOL_Agnes")
            page.select_option("#pt-src", agnes["id"])
            page.wait_for_selector("#pt-copy")
            check("a transcript chosen for copy and paste shows its first piece", "Piece 1 of 1" in page.inner_text("#pt-which"))
            page.click("#pt-copy")
            copied = clip()
            check("Copy puts the rules and the piece on the clipboard, anonymised text only",
                  "Reply with a JSON list of rows" in copied and "[1] 00:00:" in copied
                  and not [x for x in syn.LEAKS if x in copied], copied[:80])
            page.click('button.info[data-dialog="ho-i-reply"]')
            check("the i button ho-i-reply opens its explanation", page.locator("dialog#ho-i-reply[open]").count() == 1)
            page.click("dialog#ho-i-reply [data-close]")
            with open(os.path.join(p["root"], "work", "tidy", "VOL_Agnes_anon", "cues.json"), encoding="utf-8") as f:
                cues = json.load(f)["cues"]
            rows, prev = [], None                      # stands in for the AI
            for c in cues:
                if c["speaker"] != prev:
                    rows.append({"cue": c["n"], "content": c["text"]})
                else:
                    rows[-1]["content"] += " " + c["text"]
                prev = c["speaker"]
            bad = json.loads(json.dumps(rows))
            at = next(i for i, x in enumerate(bad) if "[" in x["content"])
            bad[at]["content"] = re.sub(r"\[[^\]]+\]", "someone", bad[at]["content"])
            page.fill("#pt-reply", json.dumps(bad))
            page.click("#pt-go")
            page.wait_for_selector("#pt-bad")
            check("a reply that drops a replacement is not saved, and the page says why",
                  "Not saved" in page.inner_text("#pt-bad") and "dropped anonymisation marker" in page.inner_text("#pt-bad")
                  and page.locator("#pt-accept").count() == 0, page.inner_text("#pt-bad")[:160])
            page.click("#pt-fix")
            check("the correction request is copied for pasting back to the AI", "Return the complete corrected JSON" in clip())
            page.fill("#pt-reply", "Here you are.\n" + json.dumps(rows) + "\nNOTES: no names seen.")
            page.click("#pt-go")
            page.wait_for_selector("#pt-all", timeout=30000)
            check("a good reply is saved, and the page says every piece is in",
                  page.locator("#pt-saved").count() == 1 and "no names seen" in page.inner_text("#pt-notes")
                  and os.path.isfile(os.path.join(p["root"], "work", "tidy", "VOL_Agnes_anon", "rows-01.json")))
            page.click("#pt-check")
            page.wait_for_function("document.querySelector('#pt-checkout').textContent.includes('errors: 0')", timeout=60000)
            check("what was pasted passes the check Claude's work passes", "transcripts checked: 1" in page.inner_text("#pt-checkout"),
                  page.inner_text("#pt-checkout"))
            # coding by copy and paste
            helena = next(x for x in model.Project(p["root"]).sources if x["name"] == "COORD_Helena")
            page.select_option("#pc-src", helena["id"])
            page.wait_for_selector("#pc-copy")
            page.click("#pc-copy")
            copied = clip()
            check("for coding, Copy puts the rules, the codebook and a section on the clipboard",
                  "EXISTING CODEBOOK" in copied and "INTERVIEW COORD_Helena, section 1 of 1" in copied
                  and not [x for x in syn.LEAKS if x in copied], copied[:80])
            view = server.get("/api/p/%s/source/%s" % (pid, helena["id"]))
            turn = next(b for b in view["blocks"] if "Well, nobody" in b["text"])
            page.fill("#pc-reply", json.dumps({"codebook": [{"code": "Uncertainty", "description": "not knowing the criteria"}],
                                               "codings": [{"t": turn["ts"], "from": "Well, nobody", "to": "what they want",
                                                            "codes": ["Uncertainty"]},
                                                           {"t": turn["ts"], "quote": "words that were never said",
                                                            "codes": ["Uncertainty"]}]}))
            page.click("#pc-go")
            page.wait_for_selector("#pc-bad")
            check("a coding whose words are not in the turn it names is refused",
                  "1 placed, 1 could not be placed" in page.inner_text("#pc-bad") and "text not found in the turn" in page.inner_text("#pc-bad"),
                  page.inner_text("#pc-bad")[:160])
            page.click("#pc-drop")
            page.wait_for_selector("#pc-import", timeout=30000)
            check("the rest is kept, and the proposed code is listed", "1 coding kept" in page.inner_text("#pc-kept")
                  and "Uncertainty" in page.inner_text("#pc-kept"), page.inner_text("#pc-kept"))
            page.click('button.info[data-dialog="ho-i-import"]')
            check("the i button ho-i-import opens its explanation", page.locator("dialog#ho-i-import[open]").count() == 1)
            page.click("dialog#ho-i-import [data-close]")
            page.click("#pc-import")
            page.wait_for_selector("#pc-done", timeout=30000)
            check("the codings are imported under a name of their own",
                  "1 codings added" in page.inner_text("#pc-done").replace("\n", " ") and "Spark (auto)" in page.inner_text("#pc-done"),
                  page.inner_text("#pc-done"))
            check("and the import was the one the Claude route uses",
                  "Spark (auto)" in server.get("/api/p/%s/summary" % pid)["users"])
            shot(page, "16-handover-paste")
            page.goto(base + "#/p/%s/ai" % pid)
            page.wait_for_selector("#ai-say")
            check("the AI coding page points to Hand-over and gives the sentence for Claude",
                  page.locator("#ai-ho a", has_text="Hand-over").count() == 1
                  and page.inner_text("#ai-say").startswith("Code the AI export") and p["root"] in page.inner_text("#ai-say"))
            page.goto(base + "#/p/%s/settings" % pid)
            page.wait_for_selector("#st-paste")
            check("Settings names the AI used by copy and paste", page.input_value("#st-paste") == "Spark")
            page.click('button.info[data-dialog="se-i-paste"]')
            check("the i button se-i-paste opens its explanation", page.locator("dialog#se-i-paste[open]").count() == 1)
            page.click("dialog#se-i-paste [data-close]")
            # ---- 0.14.0: the name on Claude's codings, the address of the other AI, the record of decisions ----
            check("Settings gives the name Claude's codings are recorded under, and no address yet",
                  page.input_value("#st-aiuser") == "Claude (auto)" and page.input_value("#st-pasteurl") == ""
                  and page.is_hidden("#st-same"))
            page.click('button.info[data-dialog="se-i-aiuser"]')
            check("the i button se-i-aiuser opens its explanation", page.locator("dialog#se-i-aiuser[open]").count() == 1)
            page.click("dialog#se-i-aiuser [data-close]")
            page.fill("#st-aiuser", page.input_value("#st-coder"))
            check("the page says so when Claude's codings would carry the researcher's own name", page.is_visible("#st-same"))
            page.fill("#st-aiuser", "Claude for the researcher")
            check("and stops saying so when the names differ", page.is_hidden("#st-same"))
            page.fill("#st-pasteurl", "javascript:alert(1)")
            page.click("#st-go")
            page.wait_for_selector("#st-err:not([hidden])")
            check("an address that is not a web address is refused in plain words, and nothing is saved",
                  "https://" in page.inner_text("#st-err") and server.get("/api/p/%s/summary" % pid)["ai_user"] == "Claude (auto)")
            page.fill("#st-pasteurl", "https://ai.example.edu/chat")
            page.click("#st-go")
            page.wait_for_function("document.querySelector('#st-err').hidden")
            page.wait_for_timeout(300)
            got = server.get("/api/p/%s/summary" % pid)
            check("the name and the address are saved", (got["ai_user"], got["paste_url"]) ==
                  ("Claude for the researcher", "https://ai.example.edu/chat"), got)
            page.goto(base + "#/p/%s/ai" % pid)
            page.wait_for_selector("#ai-user")
            check("the AI coding page starts with the name from Settings", page.input_value("#ai-user") == "Claude for the researcher")
            page.goto(base + "#/p/%s/handover" % pid)
            page.wait_for_selector("#hp-tidy [data-open-ai] a")
            lk = page.locator("#hp-code [data-open-ai] a")
            check("with an address, Hand-over shows a link to the AI under copy and paste, opening in a new tab",
                  lk.inner_text() == "Open Spark" and lk.get_attribute("href") == "https://ai.example.edu/chat"
                  and lk.get_attribute("target") == "_blank" and "noopener" in lk.get_attribute("rel")
                  and page.locator("#hp-review [data-open-ai]").count() == 0)
            page.goto(base + "#/p/%s/prepare" % pid)
            page.wait_for_selector("#pg-recn")
            page.wait_for_function("document.querySelector('#pg-recn').textContent.length > 0")
            check("step 4 of Prepare says how many decisions are recorded in the locked store, and offers the record",
                  "2 decisions so far" in page.inner_text("#pg-rec")
                  and page.locator('#pg-rec [data-open="decisions"]:not([disabled])').count() == 1, page.inner_text("#pg-rec"))
            with open(os.path.join(p["audit"], "second_look.csv"), encoding="utf-8-sig") as f:
                kept = f.read()
            check("the record holds the phrase and the decision, and is not in the project folder",
                  "rejected,bless him" in kept and "accepted," in kept
                  and not any("second_look.csv" in fs for _d, _ds, fs in os.walk(p["root"])), kept)
            # Accept all (0.15.4): reject what is wrong, then accept the rest together
            check("with nothing left that can be accepted, Accept all is greyed out", page.locator("#pg-all button").is_disabled(),
                  page.inner_text("#pg"))
            with open(os.path.join(p["root"], "work", "review", "suggestions.json"), "w", encoding="utf-8") as f:
                json.dump({"reviewed": [], "suggestions": [      # stands in for Claude
                    {"term": "Zebulon Works", "sheet": "Organisations", "substitution": "[organisation Z]"},
                    {"term": "Marrowby Lane", "sheet": "Places", "substitution": "[street M]"},
                    {"term": "Fennimore", "sheet": "Places", "substitution": "[town F]"},
                    {"term": "[suburb A] oval", "sheet": "Places", "substitution": "[oval A]"}]}, f)
            page.reload()
            page.wait_for_selector('#pg tr:has-text("Fennimore")')
            page.click('#pg tr:has-text("Fennimore") [data-sug="reject"]')
            page.wait_for_function("document.querySelectorAll('#pg tr[data-row]').length === 3")
            page.fill('#pg tr:has-text("Marrowby Lane") input[data-sub]', "[street A]")
            check("after a rejection, Accept all counts the rest", page.inner_text("#pg-all button") == "Accept all (2)",
                  page.inner_text("#pg-all"))
            page.click("#pg-all button")                  # the question it asks is answered yes
            page.wait_for_function("document.querySelector('#sc-4').textContent.indexOf('added to the table: 2') >= 0", timeout=120000)
            check("Accept all adds every row left, and says what stays on the list",
                  "left on the list: 1" in page.inner_text("#sc-4") and "Run step 3 again" in page.inner_text("#sc-4")
                  and "square brackets" in page.inner_text("#so-4") and "Zebulon" not in page.inner_text("#pg")
                  and "Marrowby" not in page.inner_text("#pg") and page.locator("#pg tr[data-row]").count() == 1,
                  page.inner_text("#sc-4") + " / " + page.inner_text("#so-4"))
            with open(os.path.join(p["audit"], "second_look.csv"), encoding="utf-8-sig") as f:
                kept = f.read()
            check("each row is recorded as accepted with the rest, with the replacement as changed in its box",
                  "accepted with the rest,Zebulon Works" in kept and "accepted with the rest,Marrowby Lane,Places,[street A]" in kept
                  and "rejected,Fennimore" in kept, kept)
            # a row the table refuses says so at the foot of the window, not only under a long list (0.17.1)
            with open(os.path.join(p["root"], "work", "review", "suggestions.json"), "w", encoding="utf-8") as f:
                json.dump({"reviewed": [], "suggestions": [
                    {"term": syn.REPLACE[0][1], "sheet": syn.REPLACE[0][0], "substitution": "[something else]"}]}, f)
            page.reload()
            page.wait_for_selector('#pg tr[data-row] [data-sug="accept"]')
            page.click('#pg tr[data-row] [data-sug="accept"]')
            page.wait_for_function("document.querySelector('#toast').textContent.indexOf('Not added') >= 0", timeout=60000)
            check("a row the table refuses says why at the foot of the window, and stays on the list",
                  "with a different substitution" in page.inner_text("#toast") and "still on the list" in page.inner_text("#toast")
                  and page.locator("#pg tr[data-row]").count() == 1, page.inner_text("#toast"))
            check("such a row says it is already in the table, and a button offers to reject those rows together (0.18.0)",
                  page.locator("#pg .sg-intable").count() == 1 and page.inner_text("#pg-intable") == "Reject the 1 already in the table"
                  and page.inner_text("#pg-all button >> nth=0") == "Accept all (0)", page.inner_text("#pg-all"))
            page.click("#pg-intable")
            page.wait_for_selector("#pg-none")
            check("the button rejects them, and the list is empty", page.locator("#pg tr[data-row]").count() == 0)
            # people are kept apart (0.16.0): a general placeholder is refused; a person's rows are changed together
            with open(os.path.join(p["root"], "work", "review", "suggestions.json"), "w", encoding="utf-8") as f:
                json.dump({"reviewed": [], "suggestions": [      # stands in for an AI that could not name a pseudonym
                    {"term": "Zebedee", "sheet": "Third parties", "substitution": "[name]", "same_as": "tp1"},
                    {"term": "Ottoline", "sheet": "Third parties", "substitution": "[name]", "same_as": "tp2"},
                    {"term": "Zebedy", "sheet": "Third parties", "substitution": "[name]", "same_as": "tp1",
                     "why": "probably a mishearing of Zebedee"},
                    {"term": "shed", "sheet": "Places", "substitution": "[building A]"},
                    {"term": "Julian Thistlewood", "sheet": "Third parties", "substitution": "[third party 8]"}]}, f)
            page.reload()
            page.wait_for_selector('#pg tr:has-text("Ottoline")')
            order = page.locator("#pg tr[data-row] b").all_inner_texts()
            check("rows the AI marked as one person stand together and say so",
                  order[:3] == ["Zebedee", "Zebedy", "Ottoline"] and "same person: 2 rows" in page.inner_text('#pg tr:has-text("Zebedy")'),
                  str(order))
            check("a general placeholder for a person is shown as [a name], says so, and Accept all will take it (0.17.0)",
                  page.locator('#pg .sg-indef:has-text("the indefinite marker")').count() == 3
                  and page.input_value('#pg tr:has-text("Ottoline") input[data-sub]') == "[a name]"
                  and page.locator("#pg .sg-block").count() == 0
                  and page.inner_text("#pg-all button") == "Accept all (4)", page.inner_text("#pg-all"))
            check("under Accept all the page counts, by reason, the rows that will stay (0.16.2)",
                  "1 contain a pseudonym" in page.inner_text("#pg-stay") and "general" not in page.inner_text("#pg-stay"),
                  page.inner_text("#pg-all"))
            check("a very short ordinary word shows how often the raw transcripts have it",
                  "Your table would replace it 3 times, in 2 of the 4 raw transcripts" in page.inner_text('#pg tr:has-text("shed")'),
                  page.inner_text('#pg tr:has-text("shed")'))
            check("a phrase that holds a pseudonym is marked, and its row asks for the raw wording",
                  "contains the pseudonym Julian" in page.inner_text('#pg tr:has-text("Thistlewood")')
                  and page.locator('#pg tr:has-text("Thistlewood") input[data-raw]').count() == 1)
            page.fill('#pg tr:has-text("Zebedee") input[data-sub]', "Rosalind")
            page.press('#pg tr:has-text("Zebedee") input[data-sub]', "Tab")      # the offer for the other row is answered yes
            page.wait_for_function("(function(){var t=[].filter.call(document.querySelectorAll('#pg tr[data-row]'),"
                                   "function(r){return r.querySelector('b').textContent==='Zebedy';})[0];"
                                   "return t && t.querySelector('input[data-sub]').value==='Rosalind';})()", timeout=60000)
            check("a replacement typed for one row of a person is given to the other, and both can now be accepted",
                  page.locator('#pg .sg-indef').count() == 1 and page.inner_text("#pg-all button") == "Accept all (4)",
                  page.inner_text("#pg-all"))
            page.click('#pg tr:has-text("Thistlewood") [data-sug="accept"]')
            page.wait_for_function("document.querySelector('#toast').textContent.indexOf('raw wording') >= 0")
            check("without the raw wording, a phrase that holds a pseudonym is not accepted",
                  "contains a pseudonym from your table" in page.inner_text("#toast"), page.inner_text("#toast"))
            page.click("#pg-all button")
            page.wait_for_function("document.querySelector('#sc-4').textContent.indexOf('added to the table: 4') >= 0", timeout=120000)
            left = page.locator("#pg tr[data-row] b").all_inner_texts()
            check("Accept all takes every row that can go into the table, the short word and [a name] too, and asks nothing",
                  left == ["Julian Thistlewood"] and "contain a replacement" in page.inner_text("#so-4"),
                  str(left) + " / " + page.inner_text("#so-4"))
            with open(os.path.join(p["audit"], "second_look.csv"), encoding="utf-8-sig") as f:
                kept = f.read()
            check("the change of replacement and both acceptances are in the record",
                  "replacement changed (was: [name]),Zebedee,Third parties,Rosalind" in kept
                  and "replacement changed (was: [name]),Zebedy,Third parties,Rosalind" in kept
                  and "accepted with the rest,Zebedy,Third parties,Rosalind" in kept
                  and "accepted with the rest,Ottoline,Third parties,[a name]" in kept, kept[-900:])
            import openpyxl
            ws = openpyxl.load_workbook(p["table"])["Third parties"]
            cells = [[c or "" for c in r] for r in ws.iter_rows(values_only=True)]
            row = next(dict(zip([str(h).lower() for h in cells[0]], r)) for r in cells[1:] if r[0] == "Zebedy")
            check("the table holds the phrase word for word, where it came from, and the AI's reason",
                  row.get("substitution") == "Rosalind" and "transcript's wording (may be a mishearing)" in row.get("form", "")
                  and row.get("notes") == "probably a mishearing of Zebedee", str(row))
            shot(page, "15b-prepare-people")
            check("the step 4 pop-up explains people, changing a replacement, and short words",
                  all(w in page.locator("#p-4").text_content() for w in
                      ("People (the Third parties sheet)", "Changing the replacement", "Ordinary or very short words",
                       "word for word", "Contains a replacement, or a pseudonym")))
            for term in left:
                page.click('#pg tr:has-text("%s") [data-sug="reject"]' % term)
                page.wait_for_function("!Array.prototype.some.call(document.querySelectorAll('#pg tr[data-row] b'),"
                                       "function(b){return b.textContent===%s;})" % json.dumps(term))
            server.post("/api/p/%s/settings" % pid, {"ai_user": "", "paste_url": ""})
            page.goto(base + "#/p/%s/settings" % pid)
            page.wait_for_selector("#st-paste")
            page.click("#helplink")
            page.wait_for_selector(".help h2#handover")
            check("Help says how people are kept apart and that the original wording is kept",
                  all(w in page.inner_text(".help") for w in ("People are kept apart.", "The original wording is kept.",
                                                               "Swapping a marker for a pseudonym.", "Ordinary and very short words.")))
            check("Help has a section on handing over to an AI, with both routes",
                  "by copy and paste" in page.inner_text(".help").lower() and "with claude" in page.inner_text(".help").lower()
                  and "qualcite itself never contacts an ai" in page.inner_text(".help").lower())

            # ---- a computer that does not know the locked store ---------------------------------
            other = Server(os.path.join(tmp, "elsewhere", "projects.json"))
            other.post("/api/onedrive", {"folder": p["onedrive"]})      # that computer's own OneDrive folder
            try:
                page2 = browser.new_page(viewport={"width": 1380, "height": 900})
                page2.on("pageerror", lambda e: errors.append(str(e)))
                page2.goto("http://localhost:%d/" % other.port)
                page2.fill("#op-folder", p["root"])
                page2.click("#op-go")
                page2.wait_for_selector("text=COORD_Helena")
                check("without the locked store the project still opens, and says why Prepare and playback wait",
                      "locked store" in page2.inner_text(".notice"))
                page2.goto("http://localhost:%d/#/p/%s/handover" % (other.port, pid))
                page2.wait_for_selector("#ho-nostore")
                check("without the locked store, Hand-over says so and points to Settings, not Prepare",
                      page2.get_attribute("#ho-nostore a", "href").endswith("/settings")
                      and "locked store" in page2.inner_text("#ho-nostore"), page2.inner_text("#ho-yours"))
                check("and that a suggestion cannot be decided there", "accepted or rejected" in page2.inner_text("#ho-nostore"))
                page2.goto("http://localhost:%d/#/p/%s" % (other.port, pid))
                page2.wait_for_selector("text=COORD_Helena")
                page2.click("text=COORD_Helena")
                page2.wait_for_selector("#player .nomedia")
                check("the player says there is no locked store on this computer",
                      "No locked store on this computer" in page2.inner_text("#player"))
                page2.goto("http://localhost:%d/#/p/%s/settings" % (other.port, pid))
                page2.wait_for_selector("#sl-go")
                check("Confirm the locked store is offered, with the usual place filled in",
                      page2.input_value("#sl-path") == "" or "Qualcite-locked" in page2.input_value("#sl-path"))
                page2.fill("#sl-path", p["locked"])
                page2.click("#sl-go")
                page2.wait_for_selector("text=Known on this computer")
                check("confirming the locked store makes it known", True)
                shot(page2, "08-confirmed")
                old = os.path.join(tmp, "old")
                os.makedirs(old)
                with open(os.path.join(old, "project.json"), "w") as f:
                    f.write('{"name": "old"}')
                page2.goto("http://localhost:%d/" % other.port)
                page2.fill("#op-folder", old)
                page2.click("#op-go")
                page2.wait_for_selector("#toast.err")
                check("a 0.6.2 project is refused with a plain message", "0.6.2" in page2.inner_text("#toast"))
            finally:
                other.stop()
            check("the pages asked for nothing outside this computer", outside == [], str(outside[:3]))
            check("no errors in the browser console", errors == [], str(errors[:3]))
            browser.close()
    finally:
        server.stop()
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d of %d checks passed" % (sum(RESULTS), len(RESULTS)))
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
