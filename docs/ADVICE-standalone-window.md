# Advice: Qualcite as a program of its own on Windows

Written on 20 December 2026 for Adam, at version 5.0.3, by the session started from `docs/prompts/Standalone-window-advice-start-prompt.md`. **Advice only: nothing in the program is changed.** (Way A was built the same day as 6.0.0: `docs/DESIGN-history.md` section 23.) Where something was tried on the laptop it says *tried*; where it was only read about it says *not tried*.

## The short answer

**Open Qualcite in a window of Microsoft Edge's "app mode", started by Qualcite itself, with no console window.** Edge is on every Windows 11 computer, so nothing is added to what a co-researcher installs, no package is added, and the pages do not change. The window is titled *Qualcite*, carries Qualcite's icon, and has no tabs and no address bar. Where Edge cannot be used, Qualcite falls back to the browser, as today.

It is not perfect, and two things found on the laptop need your decision (the Edge profile signs itself in to the university account; links that open a new window fall into an ordinary Edge window). Both can be dealt with. If they bother you once you have seen it, the next step up is a small window made in Python (`pywebview`), which costs one added package.

**You can see it now, in ten seconds.** With Qualcite running, press Windows+R and paste:

    msedge --app=http://localhost:8791/

That is the window. (It uses your everyday Edge profile; nothing is installed or changed.)

## What was tried on the laptop

All on the invented study, at a spare port, with a throwaway Edge profile in the session's scratch folder, removed afterwards. Your own running Qualcite and Gatehouse were not touched.

| Tried | Result |
|---|---|
| Edge in app mode on a page from `127.0.0.1` | Works. Title bar reads *Qualcite* with Qualcite's icon (taken from the page's own icon), then minimise, maximise, close. No tabs, no address bar, no menu button. |
| The page knows it is in such a window | Yes (`display-mode: standalone` is true), so the page could, for instance, show its own Back arrow only there. |
| Closing the window | Every Edge process of that profile ends. So a Python launcher that started the window can tell when it is closed. |
| A link that opens a new tab (`target="_blank"`), same address or another port | **Opens an ordinary Edge window, with tabs and an address bar.** Today that is the *Open Gatehouse* button and the licence link in the footer. |
| A fresh Edge profile on this laptop | **Signed itself in to the university account without asking** (the window was named *School* and showed your account picture). The university's policy sets `BrowserSignin`, `ImplicitSignInEnabled` and `ForceSync`. |
| Back and forward by the page's history | Work (tried through the page; the keyboard, Alt+Left, not pressed by hand). |
| Qualcite started with `pythonw` (no console) | **Stops at once, exit code 1**, when it has nothing to print to. It runs when given somewhere to print. Almost certainly the `sys.stdout.flush()` calls in `cmd_serve`. A small fix, but it is needed for any way that hides the console. |
| What the laptop has | Edge and the WebView2 runtime (159.0.4402.72) are installed. `pythonw.exe` and `pyw.exe` are there. `tkinter` is there. `pywebview` and `pystray` are not. **Your default browser is Chrome, not Edge.** |

Not tried: what the taskbar shows (the session did not take a picture of your taskbar); Ctrl+F, Ctrl+P and zoom in the app window; a recording playing in it; `pywebview`, Electron and Tauri (nothing was to be installed).

## The ways, compared

| | A. Edge app mode | B. Installed web app | C. Python window (`pywebview`) | D. Electron / Tauri | E. Launcher only |
|---|---|---|---|---|---|
| Looks like a program | Yes | Yes, once installed by hand | Yes | Yes | No: still a browser tab |
| Added to install | Nothing | Nothing | One package and its helpers | A runtime and a build step | Nothing |
| Change to Qualcite | Small | Small, but fragile | Medium | Large | Very small |
| Pages change | No | A manifest | No | No | No |
| "No network" | Holds for Qualcite; the browser's own traffic as today | Same; a service worker is a risk | Holds; no account, no sync | Holds if built with care | As today |
| Recommended | **Yes** | No | Second choice | No | Part of A anyway |

### A. Edge in app mode (recommended)

- **What the researcher sees.** A Desktop shortcut with Qualcite's icon. A window titled *Qualcite* with its icon, no tabs, no address bar. No black console window. Expected, not tried: its own button on the taskbar with Qualcite's icon, apart from Edge's.
- **What changes in Qualcite.** A launcher of perhaps 150 lines of standard-library Python: start the server without a console, find `msedge.exe`, start it with `--app=` and a profile folder of Qualcite's own, wait for the window to close, then stop the server unless a run is under way. `Qualcite.cmd`, step 7 of `tools/setup.ps1` (the shortcut), the fix for `pythonw`, a line in `tools/make_release.py` for any new file, and Help's *Starting and stopping*. The pages are untouched except for links that open new windows (below).
- **Added to the install.** Nothing. `Setup.cmd` still needs no administrator rights.
- **No network.** Qualcite's code makes no new connection: the launcher starts a program, as `gatehousedoor.py` already does, and `tests/test_localmodel.py` and `tests/test_gatehouse.py` would pass unchanged (to be run when built). The pages still fetch nothing from outside. What is not Qualcite's: Edge itself talks to Microsoft, as Chrome talks to Google today. On this laptop a new Edge profile also signs in to the university account and is set to sync. See the first decision below.
- **The site and Gatehouse.** Each can be given an app window of its own by the same few lines. Gatehouse suits it. The site is less clear: it is many pages with links between them, and an app window has no Back button and no tabs, so two interviews cannot be put side by side in tabs. I would leave the site in the browser at first and let you judge it by seeing it.
- **Lost from the browser.** The Back button and the address bar (Alt+Left still goes back; the page could show its own arrow). Bookmarks and tabs. The menu: find, zoom and print are then by keyboard only (Ctrl+F, Ctrl+plus, Ctrl+P; expected to work, not tried). Extensions, which is a gain for a program that shows real names.
- **Testing.** The browser checks drive the pages with Playwright and stay as they are. New unit checks for the launcher: the command it builds, the fallback when Edge is missing, that a run is not stopped by a closed window. The window itself is checked by eye.
- **What could go wrong on a managed laptop.** A policy could forbid a second profile folder or change what `--app` does; Edge updates could change the title bar. Hence the fallback: no Edge, or Edge that will not start so, and Qualcite opens in the default browser as it does today. The default browser does not matter to this way (yours is Chrome; Chrome has the same `--app` and could be the second thing tried).

### B. An installable web app (not recommended)

The researcher would choose *Install this site as an app* in the browser's menu, once on each computer. The window is the same as A's. But the installed icon opens the page, not the Python server, so pressing it when Qualcite is not running shows an error page. The install is tied to the port, and Qualcite moves to the next port when 8791 is taken. A service worker is not needed to install in Edge today (read, not tried), and one would keep old copies of the pages after an update, which is the last thing wanted. More to explain to a co-researcher than A, for the same window.

### C. A small window made in Python (second choice)

`pywebview` opens a native window that shows the pages with the WebView2 runtime Windows 11 already has (it is on this laptop).

- **Gains over A.** No Edge profile, so no account, no sign-in and no sync. Full control of closing: Qualcite can ask "A run is under way" in its own words, or hide the window and keep working. A link to a new window can be sent wherever Qualcite chooses. No dependence on what Edge's `--app` does next year.
- **Costs.** A package in the app, against the rule "standard library for the app": `pywebview` with `pythonnet` and a few small helpers, installed by `Setup.cmd` beside `openpyxl` and `lxml` (no administrator rights needed; a few megabytes; read, not tried). It must have a build for each new Python version, which has lagged in the past. Downloads are off until switched on. Find, print and zoom by keyboard should work as in Edge (read, not tried). The taskbar would show Python's icon unless the launcher sets Qualcite's (possible, a few lines).
- **Change to Qualcite.** A launcher of about the same size as A's, the package in setup and in the release list, and a third and fourth window for Gatehouse and the site if wanted.
- **Testing.** As A.

### D. Electron or Tauri (not recommended)

Either would wrap the pages in a program with its own runtime. Electron adds Node and about 150 MB and a build step for every release; Tauri adds a Rust build. Both want a signed installer to avoid Windows warnings. Qualcite's Python would still have to be installed and started beside it. A great deal of machinery for the same window that A and C give.

### E. Launcher changes alone

No console window, a proper shortcut, and a way to stop Qualcite (a *Stop Qualcite* button on the page, or an icon by the clock, which can be made with the standard library). The pages stay in a browser tab with its address bar. This is worth having but it is the first stage of A, not an answer to your question.

## What I am sure of, and what I am not

Sure, because tried here: the look of the Edge window, its title and icon; that closing it ends its processes; where new-window links go; the sign-in; that `pythonw` stops today.

Not sure, because only read or expected: the taskbar button and pinning; keyboard find, print and zoom in the app window; recordings playing in it (it is the same engine as Edge, so they should); everything about `pywebview` in practice; how another university's policies treat Edge.

## What you must decide

1. **Which way?** Recommended: A, Edge in app mode, with the browser as the fallback.
2. **The Edge profile.** Qualcite's own profile folder keeps Qualcite's window, zoom and taskbar button apart from your everyday Edge, but on this laptop it signs in to the university account and is set to sync. The addresses it could sync hold the project's id and the titles of pages, not their contents. Recommended: Qualcite's own profile, started with Edge's switches that turn sync and background traffic off, and tested to see whether the university's policy overrides them. If it does and that troubles you, go to C.
3. **Closing the window while a run is under way.** Recommended: the run is never stopped by closing the window. The page asks first; if closed all the same, Qualcite goes on working with no window and stops by itself when the run ends; starting Qualcite from the Desktop brings the window back to the run.
4. **Closing the window otherwise.** Recommended: it ends Qualcite, and a Gatehouse it started.
5. **Gatehouse.** Recommended: its own app window, opened by Qualcite, in place of the link that opens a tab.
6. **The site.** Recommended: leave it in the browser for now; try it in an app window at the last stage and decide by seeing it.
7. **The licence link in the footer** goes to a website. Recommended: it opens in your default browser, not in Edge.
8. **A way to stop Qualcite other than closing the window** (an icon by the clock). Recommended: not at first; see whether decision 3 is enough.
9. **Version.** This changes how the program starts, so I would number it 5.1.0 when you have gone through it.

## A sketch of the work (way A)

Each stage is left uncommitted in the program folder for you to try, as 5.0.0 was.

1. **No console window.** The fix so that Qualcite runs under `pythonw`; a way to start it so, still opening the browser. *You see:* Qualcite starts with no black window, and nothing else differs. The whole suite is run, since start-up changes.
2. **The window.** The launcher opens Edge in app mode with Qualcite's profile, and falls back to the browser. Starting Qualcite again brings the window forward. *You see:* the window from the ten-second trial, from the Desktop shortcut, with its taskbar button. You look at the taskbar, try Ctrl+F, Ctrl+P and zoom, and say whether the sign-in matters.
3. **Closing.** Closing the window ends Qualcite; during a run it asks, and the run goes on. *You see:* both, on the invented study with the stand-in model.
4. **Links.** Gatehouse in its own window; the licence link to the default browser; a Back arrow on the page if you miss the browser's. *You see:* nothing falls into an ordinary Edge window any more.
5. **The site.** Tried in an app window, with a recording playing, beside the browser. *You decide* which it is to be.
6. **Setup and words.** Step 7 of `tools/setup.ps1`, `tools/make_release.py`, Help, `docs/HOWTO-setup.md`, the log. Numbered and tagged at your word.

If at stage 2 the sign-in or anything else about Edge is not to your liking, stages 1, 3 and 4 carry over to way C almost unchanged: only the few lines that open the window differ.
