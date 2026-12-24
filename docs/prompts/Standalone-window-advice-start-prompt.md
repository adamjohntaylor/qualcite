You are advising Adam on how to make Qualcite look and feel like a program of its own on Windows, and not like a page open in a web browser, while it stays what it is underneath: a Python program serving plain JavaScript pages to this computer only. **This session gives advice. It builds nothing** until Adam has read the advice and said which way to go.

Written on 20 December 2026 at the end of the session that built 5.0.0 to 5.0.3, at Adam's request: "a prompt to ask the next session to advise about how to make qualcite 'appear' not be running in a browser and to appear more like a standalone program, while retaining its current code in python and java etc". By "java" he means the JavaScript of the pages.

## Before anything else

1. You are in the Qualcite program folder on the university laptop, `C:\Users\attaylo\Utilities\Qualcite`. Run `git pull` on `main`. The version is in `app/model.py` (5.0.3 or later).
2. Read `CLAUDE.md` in full and obey its hard constraints. The ones that bear most on this question:
   - **The AI reads anonymised text only**, and never opens the OneDrive folder, `O:\`, `Qualcite-locked`, Gatehouse's settings folder, `config/model.json` or `config/model-key.txt`. Never run Qualcite against a real study; use the invented study (`tools/make_synthetic_study.py`).
   - **No network.** Qualcite listens on 127.0.0.1 only; nothing it shows may fetch anything from outside (no external scripts, fonts or update checks). The only outgoing connections are `app/localmodel.py` (the model server on this computer) and `gatehouse/outside.py`. Any way of showing the pages must keep this true, and `tests/test_localmodel.py` and `tests/test_gatehouse.py` must still pass.
   - **Dependency-light.** Python standard library for the app (packages only in `app/pipeline`); plain JavaScript, no build step. A proposal that adds a package, a runtime or a build step must say so plainly and say what it costs.
   - Pure ASCII in `.py`, `.cmd` and `.ps1`; CRLF in `.cmd` and `.ps1`. No forks or branches. Tags are made by the session only at Adam's word.
3. Read, to know how Qualcite is started and shown today:
   - `Qualcite.cmd` (a console window titled *Qualcite*, which runs `app\qualcite.py serve --open`);
   - `app/qualcite.py`: `serve`, the port (8791), the question it puts to 127.0.0.1 at start (is Qualcite already running), and every use of `webbrowser.open` and `os.startfile`;
   - `app/siteserve.py` and a site's `Open-site.cmd` (a built site is a second program, port 8792, opened in the browser);
   - `app/gatehousedoor.py` and `gatehouse/gatehouse.py` (Gatehouse is a third program with its own page, started and stopped from the Workflow page);
   - `tools/setup.ps1` step 7 (the Desktop shortcut and its icon) and `docs/HOWTO-setup.md`;
   - `tools/make_release.py` and `docs/RELEASING.md` (what a co-researcher is given: a zip, then `Setup.cmd`);
   - `app/ui/index.html`, and how `app/ui/app.js` uses the address bar (`#/p/<id>/settings`, `#/help/...`), opens links in new tabs or windows, and uses its own file picker.
4. Read `docs/DESIGN-history.md` section 22 and the last rows of `CLAUDE-log.md`, to know what was done to the look on 20 December and how Adam likes to work (below).

## What Adam is asking

Today Qualcite is plainly a web page: a console window stays open, the browser shows tabs, an address bar with `127.0.0.1:8791`, bookmarks and extensions, and Qualcite's pages sit among the researcher's other tabs. Adam wants it to **appear** to be a standalone program. He is not asking for the code to be rewritten in another language or toolkit.

Take "appear standalone" apart before answering. At the least it means some of:

- a window of its own, with no tabs and no address bar, titled *Qualcite*, with Qualcite's icon in the title bar and on the taskbar, pinned and grouped as Qualcite and not as the browser;
- no console window left open; started from the Desktop or the Start menu like any program;
- one instance: starting it again brings the window forward;
- closing the window ends the program (or says why not, while a run is under way: a run can take a day and must not be killed by a closed window);
- the other two programs in keeping with it: a built site, where interviews are read and recordings played, and Gatehouse;
- nothing lost that the researcher relies on in a browser: find in page, zoom, printing, copy and paste, downloads (the `.qdpx`), the Back button's part in moving between pages, links that open Help or the licence.

## What to give Adam

An advice document, in plain English, that he can decide from. It should have:

1. **The ways it could be done, compared.** At least these, and any other you judge serious:
   - the browser already on the computer in its app mode (Microsoft Edge is on every Windows 11 computer: `msedge --app=http://127.0.0.1:8791/`), with a profile folder of its own or not;
   - an installable web app (a manifest, and what a service worker would mean for a program that must make no outside request);
   - a small window made in Python that holds the pages (for example `pywebview` over the WebView2 runtime that Windows 11 has), which adds a package;
   - a wrapper such as Electron or Tauri, which adds a runtime and a build step;
   - launcher changes alone (no console window, a tray icon to stop it, a proper shortcut), with the pages still in the browser.
   For each: what the researcher would see; what changes in Qualcite's code and how much; what it adds to what a co-researcher must install (`Setup.cmd` runs without administrator rights on a university computer, and must keep doing so); whether "no network" still holds and how you know; what happens to the built site and to Gatehouse; what is lost from the browser; how it is tested (the browser checks drive the pages with Playwright); and what could go wrong on a managed university laptop (group policy, a different default browser, Edge updates).
2. **Your recommendation**, with the reason, and what you would do first. Say what you are sure of and what you have only read about and not tried.
3. **What Adam must decide**, as a short list of plain questions, each with your recommended answer.
4. **A sketch of the work** for the recommended way, in stages small enough to check one at a time, with what each stage would let him see.

Where a claim can be checked on the laptop without harm, check it and say that you did (for example, that Edge opens a page from 127.0.0.1 in app mode with no address bar, what the taskbar shows, and whether the window keeps Qualcite's icon). Use the invented study. Do not install anything, change the Desktop shortcut or `Qualcite.cmd`, or commit program changes in this session. The advice itself may be saved as `docs/ADVICE-standalone-window.md` and committed, since it is a document.

## How Adam works (learned on 20 December)

- **Show the words or the picture before building.** Several times that day a short instruction was built on a guess and had to be redone. For anything he will see, show him what it will look like and wait for his yes.
- **Answer the question asked, briefly, with the conclusion first.** He reads on a laptop between other work.
- **Run only the checks a change could affect** (`CLAUDE.md`); the whole suite only when what the program does changes.
- He decides by seeing it on the laptop. Uncommitted work in the program folder is live as soon as the page is reloaded (or Qualcite restarted, for Python), which is how 5.0.0 was reviewed.

## Left open on 20 December, not part of this question

So that they are not lost. Do not take them up unless Adam asks.

- *Test the model now* (Settings, *The local model*) has been checked against the stand-in server only, not pressed against the real model.
- In the factory picture, the darker drawing that follows the part being done during a run is not covered by a check with a live run.
- Twice that day a browser check stopped on a Windows "access denied" while saving a settings file in its scratch folder, and passed on a second run; the save in `model.Machine` could be made to try again for a moment.
- Steps 7 and 8 of the removals (`restore.Record`), which need an invented study built from twins and a decision on what the site shows for an interview with no current twin.
- The first setup on a real second computer with OneDrive, which is the only test of the O: mapping and of starting Qualcite from the Desktop shortcut.
- The published release is 5.0.0; 5.0.1 to 5.0.3 are committed and not tagged.
