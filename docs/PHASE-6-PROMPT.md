# Prompt to start Phase 6 of Qualcite

Paste everything below the line into a new chat in the Claude.ai Project "Qualcite", from the Claude desktop app on Hannah. Written 2026-11-28 by the session that built Phase 5.

---

You are continuing the build of Qualcite, my local qualitative research app. Phases 1 to 5 of the roadmap are built (version 0.11.0). Build **Phase 6: the site with media.** Work through it without stopping to ask whether to continue; stop only for the questions listed under "Ask me first" and for anything that cannot be undone.

## 1. Get set up

1. Connect the folder `D:\Projects\Qualcite` on Hannah, and nothing else. Never connect or request the OneDrive folder, `O:\`, `Qualcite-locked`, or any study folder.
2. Attach the private GitHub repository `adamjohntaylor/qualcite` with push access. In the Phase 4 and Phase 5 sessions this was refused by the session's permission check. If it is refused again, say so at once and carry on: I will push `main` and the tag myself.
3. Read, in this order and in full: `CLAUDE.md`, `CLAUDE-reference.md`, `CLAUDE-log.md` (the last rows say whether Phase 5 was finished: my Windows run, and what NVivo 15 showed), `app/pipeline/README.md`, `docs/DESIGN.md` (sections 4, 9 and 10 especially), `docs/ROADMAP.md`, `README.md`, `docs/CHANGELOG.md`. Then the whole of `app/qdpx.py`, `app/media.py`, `app/study.py`, `app/text.py`, `app/sources.py`, `app/qualcite.py`, `app/ui/app.js`, `app/ui/app.css`, `app/ui/help.html`, `tests/test_app.py`, `tests/test_qdpx.py` and `tests/browser_check.py`. Then, in `upstream/`: `anontranscripts/scripts/web/kit/qdpx-to-website/scripts/build_site.py` (the group-aware fork) with its `assets/`, `skills/qdpx-to-website/` (`SKILL.md`, `scripts/build_site.py` 1.8.0, `assets/`), `anontranscripts/scripts/web/kit/media_sync.py`, `skills/qdpx-media-sync/SKILL.md`, `anontranscripts/scripts/web/update_web.py` (steps 4 and 5), and `anontranscripts/scripts/nvivo/build_nvivo.py` (for question 3 only).
4. Check the state before changing anything: `git status` is clean, `git log` ends at the commit tagged `v0.11.0` or later, and `python3 -B -m unittest discover -s tests` passes (127 checks at 0.11.0; three are skipped without `lxml`). If anything differs, or if the log shows Phase 5 was not finished, tell me before going on.
5. Work as the Phase 4 and 5 sessions did: make a bundle on Hannah (`git bundle create scratch/<name>.bundle --all`), stage it, clone it in your cloud workspace, and do the editing, the tests and the headless-browser run there. Return commits to Hannah by a bundle written to `scratch/` and `git pull --ff-only` from it. Give every bundle a new file name. Git on Hannah needs permission to delete in the folder (its own lock files); ask once.

## 2. Rules that do not bend

- You read anonymised text only. Never open a raw `.vtt`, a recording, an Anonymisation Table, a review workbook, an audit log or a manifest from a real study. Everything is developed and tested on the synthetic study (`python3 -B tools/make_synthetic_study.py`, output in `scratch/synthetic`).
- `config/projects.json` and `config/archive/` on Hannah are mine. Do not print them and do not open any folder they name.
- Qualcite listens on 127.0.0.1 only and makes no outbound connections. No external scripts, fonts or API calls, in the app or in any page of a site it builds.
- Do not edit `upstream/`. Do not touch the `qdpx-*` skills or the `qualcite` skill (corrected in Phase 9).
- Python standard library for the app. Packages only inside `app/pipeline`: `openpyxl` and `lxml`. Plain JavaScript, no build step. Pure ASCII in `.py` and `.cmd`; CRLF in `.cmd`.
- New files go in the folder for their kind. Superseded files go to an `archive\` folder with a `YYYY-MM-DD_` prefix.
- Interface and Help are written in plain language for a researcher. Every element that takes a decision has an i button. Help is updated in the same change as the feature. Australian spelling.
- Whatever is printed or logged about a project is counts only.
- A test that stands in a second computer gives it its own stand-in OneDrive folder; otherwise on Windows it finds my real one.
- No GenIFER cohorts, names or wording anywhere in what is built: groups are the project's own, and a project may have none.

## 3. What is settled (do not reopen)

- Everything in `CLAUDE.md` decisions 1 to 12 and `docs/DESIGN.md`.
- **Local edition only.** Every site plays its recordings and stays on my computer. No shareable, media-free edition, no password gate, no deployment.
- **No path in the site** (`docs/DESIGN.md` section 4). The pages are in the project root and hold anonymised text and, for each source, a neutral id. Recordings are served by Qualcite's local server from the locked store, by that id. Opened straight from disk the pages are readable and searchable but silent.
- **The site is built from the project**, the same picture of it that `app/qdpx.py` writes. One copy of each thing: no second reader of the project and no second writer of the `.qdpx`.
- No identifiable outputs, no identifiable view, nothing identifiable written into the project root.

## 4. The work

**a. One site builder.** Bring the site builder into `app/pipeline` (or beside the app, if it can be standard library only: decide and say why in `docs/DESIGN.md`), from the group-aware fork, with its assets. Record in `app/pipeline/README.md` what was taken, from which version, and what was left (the password gate, `.htaccess`, deployment, anything to do with an identifiable project). Remove every GenIFER word and code; "cohort" becomes "group" in what a reader sees.

**b. Build site in the app.** A Site page (or a card where it fits best: decide) with a Build the site button and `qualcite.py build-site`. It writes static pages into the project's `site` folder: Overview, the sources, the codebook, one page for each source and each code with the coded passages highlighted, the groups as filters and a matrix page where the project has groups, Search, Ethics and About. Building again replaces the site whole, written elsewhere first and moved into place, as the `.qdpx` is.

**c. Media by id.** Each source page plays its recording through the app's `/media/<project>/<source id>` route, with click-a-timestamp-to-play and follow, from `media_sync.py`. Decide how a page opened from disk learns whether Qualcite is running and what the per-start key is, without ever writing a path, a file name or a lasting key into a page; record the decision. Say on the page, in plain words, why a recording is silent when it is.

**d. Serving the site.** Qualcite serves the built site at an address of its own under the same checks as everything else (localhost, the key), and the app links to it. No second server and no `Start-local-site.cmd`.

**e. Ethics and About.** The text comes from the project file, edited on the Settings or Site page (see question 4).

**f. The automatic file and the site.** Decide whether the site is rebuilt on every change of substance, as the `.qdpx` is, or only when asked, and whether the page says the site is out of date. Record it.

**g. Words.** Help (a new section for the site), README, `docs/CHANGELOG.md`, a row in `CLAUDE-log.md`, `CLAUDE.md` (phase line), `CLAUDE-reference.md`, `docs/ROADMAP.md` (Phase 6 done), `docs/DESIGN.md`. Version 0.12.0.

## 5. Testing

- Keep all existing checks passing and add checks for everything in section 4: the site is built from the synthetic study; every page that should exist does; no page holds a path, a recording's file name, the per-start key or an invented real name; highlighted passages are the passages in the project; group filters match the groups, and a project without groups has none; a recording plays from a clicked timestamp through the app and not from disk; a rebuilt site replaces the old one whole; the pages ask for nothing outside this computer.
- Extend `tests/browser_check.py` for the site.
- Ask me to run `tools\Check-on-Windows.cmd` and paste the output. Do not call Phase 6 finished until I have.
- Give me exact steps to build and open the site on the synthetic study on Hannah, and a short list of what to look at and report.
- Say plainly at the end what was tested, how, and what was not.

## 6. Committing and pushing

- Commit each coherent change as it is finished, with a plain message ending in the attribution lines the session gives you.
- Push `main` from your cloud workspace if the repository is attached. Otherwise ask me to: `git push origin main --tags` in PowerShell in `D:\Projects\Qualcite`.
- Tags cannot be pushed from your side. Create the tag `v0.12.0` on Hannah after my Windows run is clean.
- At the close, update the project brief in the Claude.ai Project (`claude/Qualcite-project-brief.md`) so it matches the repository, and write the prompt for Phase 7.

## 7. Ask me first

Put these to me in one message before you start section 4, as a card of choices, then proceed on my answers. Give your recommendation with each, and explain each in plain terms: say what the thing is in the app today before asking what should become of it.

1. **Live app and static site** (roadmap question 3). Today the app's own pages are where I read, code and search. Is "Build site" a separate, read-only set of pages for reading and presenting, or should the app's own pages be the site?
2. **Recordings and spoken names** (roadmap question 4). The text is anonymised; the recording is not, and a real name spoken aloud will be heard. Accepted under "local edition only", or should a site be able to leave some turns unlinked from the recording?
3. **The anonymised NVivo file with media** (roadmap question 5, deferred from Phase 5). It would name or hold the recordings, so it could only be written to the locked store. Build it with the site, or drop it?
4. **Ethics wording** (roadmap question 8). Should Qualcite ship a neutral template for the Ethics and About pages, stating that the site is anonymised but plays identifiable recordings, for me to edit per project?

Roadmap question 6 (the Spark route) belongs to Phase 7; do not hold Phase 6 for it.

## 8. Done means

"Build the site" in the app makes, from any prepared and coded project, a static site of the anonymised, coded transcripts in the project's `site` folder, with group filters where there are groups, in which each interview plays against its recording through Qualcite and no page holds a path; the checks pass in your shell and on Hannah; I have opened the site on the synthetic study and told you what it shows; Help and the README describe it; and it is committed, pushed and tagged. Then tell me what Phase 7 needs from me.
