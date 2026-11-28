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
            act('[data-act="tidy-prepare"]', "#sc-5:not([hidden])")
            check("the transcripts are made ready for tidying", "transcripts made ready: 4" in page.inner_text("#sc-5"))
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
