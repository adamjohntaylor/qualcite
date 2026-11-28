# Prompt to start Phase 4 of Qualcite

Paste everything below the line into a new chat in the Claude.ai Project "Qualcite", from the Claude desktop app on Hannah. Written 2026-11-28 at the close of the session that built Phases 1 to 3.

---

You are continuing the build of Qualcite, my local qualitative research app. Phases 1 to 3 of the roadmap are done (version 0.9.0). Build **Phase 4: move the app's pages onto the new project model and make the app anonymised-only.** Work through it without stopping to ask whether to continue; stop only for the questions listed under "Ask me first" and for anything that cannot be undone.

## 1. Get set up

1. Connect the folder `D:\Projects\Qualcite` on Hannah, and nothing else. Never connect or request the OneDrive folder, `O:\`, `Qualcite-locked`, or any study folder.
2. Attach the private GitHub repository `adamjohntaylor/qualcite` with push access.
3. Read, in this order and in full: `CLAUDE.md`, `CLAUDE-reference.md`, `CLAUDE-log.md`, `app/pipeline/README.md`, `docs/DESIGN.md`, `docs/ROADMAP.md`, `README.md`, `docs/CHANGELOG.md`. Then read the whole of `app/model.py`, `app/qualcite.py`, `app/ui/app.js`, `app/ui/index.html`, `app/ui/app.css`, `app/ui/help.html`, and the four files in `tests/` and `tools/make_synthetic_study.py`. Do not skim `qualcite.py`: Phase 4 rewrites its core.
4. Check the state before changing anything: `git status` is clean, `git log` ends at the commit tagged `v0.9.0` or later, and `python3 -B -m unittest discover -s tests` passes (59 checks at 0.9.0). If anything differs, tell me before going on.

## 2. Rules that do not bend

- You read anonymised text only. Never open a raw `.vtt`, a recording, an Anonymisation Table, a review workbook, an audit log or a manifest from a real study. Everything is developed and tested on the synthetic study (`python3 -B tools/make_synthetic_study.py`, output in `scratch/synthetic`).
- `config/projects.json` on Hannah is my real 0.6.2 list of projects. You may move that file (see 4a) but do not print it, and do not open any folder it names.
- Qualcite listens on 127.0.0.1 only and makes no outbound connections. No external scripts, fonts or API calls.
- Do not edit `upstream/`. Do not touch the `qdpx-*` skills or the `qualcite` skill (the skill is corrected in Phase 9; it still describes 0.6.2, so do not follow it where it disagrees with the repository).
- Python standard library for the app (`openpyxl` only inside `app/pipeline`). Plain JavaScript, no build step. Pure ASCII in `.py` and `.cmd`; CRLF in `.cmd`.
- New files go in the folder for their kind. Superseded files go to an `archive\` folder with a `YYYY-MM-DD_` prefix; never delete tracked work.
- Interface and Help are written in plain language for a researcher. Every element that takes a decision has an i button. Help is updated in the same change as the feature. Australian spelling.
- Whatever is printed or logged about a project is counts only: no transcript text, no speaker name, no raw file name written into the project root.

## 3. What is settled (do not reopen)

- Two places per project: the project root (anonymised only, one file `qualcite-project.json`) and the locked store at `<OneDrive>\Qualcite-locked\<project>`. `app/model.py` already enforces the separation; use it, do not duplicate it.
- No identifiable view, no twins, no identifiable project or NVivo file. The Anonymisation Table is the only identifiable thing Qualcite makes, and it stays in the locked store.
- 0.6.2 is retired: no compatibility and no migration. A 0.6.2 project is recognised, refused with a plain message, and left untouched. Its code is material to reuse.
- Participant groups are the project's own, optional, one per interview, never assumed. No GenIFER cohorts anywhere.
- Coding lives in the project file; the `.qdpx` is written on every change of substance (the automatic writing belongs to Phase 5; keep the manual export working).
- Anonymised sources are named `<Group>_<Pseudonym>_anon.vtt` from the table (confirmed). The link to the raw file is kept only in the locked store.
- The machine file is to be renamed in this phase from `config/machine.json` to `config/projects.json` (confirmed).
- Recordings are played by the local server by source id from the locked store; pages carry no path.

## 4. The work

**a. Machine file.** Move my existing `config/projects.json` (0.6.2 format) to `config/archive/YYYY-MM-DD_projects-0.6.2.json` without reading it aloud, make `config/projects.json` the model's machine file, and remove `machine.json` from the code, `.gitignore`, tests and documents. If a `config/machine.json` exists, carry its contents over.

**b. One Project.** Replace the 0.6.2 `Project`, `Registry` and `Prep` classes in `app/qualcite.py` with code built on `model.Project`, `model.Machine` and `model.Prepare`. Decide, and record in `docs/DESIGN.md`, whether the server keeps one file or the logic is split into modules beside `model.py`; prefer small modules with one job each. Keep what works and is not about identifiable text: the codebook, codings, search (query language unchanged, in line with PDFSearch), extracts, matrix, AI export and import, `.qdpx` export, backups.

**c. Remove the identifiable side.** The `ident` track, `identifiable/`, `TurnMap` and word alignment, the version switch and amber bar, `add-study`, `add-transcripts --track ident`, identifiable Word output, and every `ident_name`. Nothing in the app may display or return identifiable text. After this, `grep -i ident app/` should find only prose that says the app has no identifiable view.

**d. Source text.** A source's working text is built from its `*_anon.vtt` in the project root: tidied rows where Claude has tidied (`work/`), Zoom's own turns otherwise. When a transcript is re-anonymised, its codings are carried across to the new wording (reuse `remap_codings`), the old text goes to `backups/`, and anything that cannot be placed is listed there. `nvivo_build.py` loses its identifiable twin; note the change in `app/pipeline/README.md` and bump the pipeline version.

**e. New project and opening a project.** A New project dialog: name, project folder, optional groups (code, label, Set name), and the OneDrive folder shown for confirmation. Show the model's refusals as they are worded. A project opened on a computer that does not know its locked store works for reading, coding, search and AI coding, says plainly why Prepare and playback are unavailable, and offers "Confirm the locked store" (`Machine.confirm_locked`). A settings card to edit groups, which refuses to remove a group that still has interviews.

**f. Prepare page on the model.** Step 1 no longer chooses folders: it shows where the locked store is, how many raw transcripts and recordings are in it, and buttons to open the locked store, the review workbook and the table on this computer (for me, in Explorer and Excel; the app never displays their contents). Steps: find names (scan), build the table, anonymise, review by Claude, tidy by Claude, build into the project. Show the counts each step returns, the number of interviews with no group, and the instruction for fixing them in Excel. A raw file found in the project root stops the step with the model's message.

**g. Playback from the locked store.** `/media/<project>/<source id>` serves the recording for a source from `<locked>\recordings`, with Range requests. The record of which recording belongs to which source is kept in the locked store (`audit/`), built from the manifest and the Zoom file names, never in the project root. A recording that OneDrive holds online-only is reported as "not downloaded to this computer" with what to do about it, not as a failure. No locked store on this computer: the player says so.

**h. Requests.** Keep the localhost `Host` check and the `X-Qualcite` header on every write, and add a per-start key as the AnonTranscripts UI has (`upstream/anontranscripts/ui/server.py`); `CLAUDE-reference.md` section 5 says to keep the stronger of the two.

**i. Command line.** One entry point. `qualcite.py` takes over `model.py`'s commands (`new`, `status`, `scan`, `build`, `check`, `add`, `apply`) beside `serve`, tidying, `ai-export`, `ai-import` and `export-qdpx`; drop the commands that belonged to the identifiable side.

**j. Words.** Rewrite `app/ui/help.html` and `README.md` for the new app (the section "The two versions of each transcript" goes; add "Where things are kept": the project folder, the locked store, what must never be connected to an AI). Add the `docs/CHANGELOG.md` entry, a row in `CLAUDE-log.md`, update `CLAUDE.md` (phase line), `CLAUDE-reference.md` (folder map, section 2a) and `docs/ROADMAP.md` (Phase 4 done). Version 0.10.0.

## 5. Testing

- Keep all existing checks passing and add checks for everything in section 4: the server's API on the synthetic study (create, open, refuse a 0.6.2 folder, prepare end to end, code a passage, re-anonymise and see the coding carried, search, AI export holds no invented real name, media by id with a Range request, media refused without a store, writes refused without the key).
- Drive the interface with a headless browser on a spare port against the synthetic study: new project, Prepare steps, open a source, select text and code it, remove a coding, click a timestamp, codebook edits, search, AI export and import, Help. If no headless browser can be installed, say so and tell me exactly what to click to check it myself.
- Two pieces of `model.py` have never run on Windows: recognising that `O:\` and its OneDrive path are the same place (`subst_drives`), and finding the OneDrive folder (`onedrive_roots`). Write `tools/Check-on-Windows.cmd`, which runs the test suite on Hannah and prints only: the Python version, pass or fail counts, whether a OneDrive folder was found (yes or no), and whether any subst drive was resolved (yes or no). Ask me to run it and paste the output. Do not call Phase 4 finished until I have.
- Say plainly at the end what was tested, how, and what was not.

## 6. Committing and pushing

- Commit each coherent change as it is finished, on Hannah, with a plain message ending in the attribution lines the session gives you.
- The shell on Hannah cannot push. To push: `git bundle create scratch/qualcite.bundle --all` on Hannah, stage that file to your cloud workspace, `git pull --ff-only` from the bundle into your clone of `adamjohntaylor/qualcite`, and `git push origin main` from there.
- Tags cannot be pushed from your side. Create the tag `v0.10.0` on Hannah at the end and ask me to run `git push origin --tags` in PowerShell in `D:\Projects\Qualcite`.
- At the close, update the project brief in the Claude.ai Project (`claude/Qualcite-project-brief.md`) so it matches the repository.

## 7. Ask me first

Put these to me in one message before you start section 4, then proceed on my answers. Give your recommendation with each.

1. **Skipping the anonymising step.** 0.6.2 lets me skip step 3 and take the `.vtt` files as already anonymised, with no table. Keep that route, or drop it now that source transcripts are always raw Zoom files?
2. **Import / export page.** With raw Zoom `.vtt` as the only way in, do the routes for Word-table and `.txt` transcripts and for importing a `.qdpx` stay, or does the page become export only?
3. **Word transcripts for NVivo.** Keep the optional anonymised Word tables (`NVivo-formatted-transcripts`), or leave NVivo to the `.qdpx` and drop them?
4. **Where Qualcite runs from** (roadmap question 14). Is `D:\Projects\Qualcite` both the development copy and the copy I run, or should a released copy be installed elsewhere?

The other open roadmap questions (3, 4, 5, 6, 8) belong to later phases; do not hold Phase 4 for them.

## 8. Done means

The app starts from `Qualcite.cmd`, sets up a project in two places, prepares the synthetic study from raw Zoom files to coded anonymised sources with playback, shows no identifiable text anywhere, refuses a 0.6.2 project, has no code left from the identifiable side, passes its checks in your shell and on Hannah, is documented in Help and the README, and is committed, pushed and tagged. Then tell me what Phase 5 needs from me.
