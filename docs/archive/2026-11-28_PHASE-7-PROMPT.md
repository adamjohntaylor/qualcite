# Prompt to start Phase 7 of Qualcite

Paste everything below the line into a new chat in the Claude.ai Project "Qualcite", from the Claude desktop app on Hannah. Written 2026-11-28 by the session that built Phase 6.

---

You are continuing the build of Qualcite, my local qualitative research app. Phases 1 to 6 of the roadmap are done (version 0.12.0, tag `v0.12.0`). Build **Phase 7: hand-over and AI routes.** Work through it without stopping to ask whether to continue; stop only for the questions listed under "Ask me first" and for anything that cannot be undone.

## 1. Get set up

1. Connect the folder `D:\Projects\Qualcite` on Hannah, and nothing else. Never connect or request the OneDrive folder, `O:\`, `Qualcite-locked`, or any study folder. In the Phase 6 session the request for the folder was refused by the session's permission check until I added the folder myself (the + menu, "Add folder"); if it is refused, say so at once and I will add it.
2. Attach the private GitHub repository `adamjohntaylor/qualcite` with push access. It was refused in Phases 4 and 5 and granted in Phase 6. If it is refused, say so and carry on: I will push `main` and the tag myself.
3. Read, in this order and in full: `CLAUDE.md`, `CLAUDE-reference.md`, `CLAUDE-log.md` (the last rows are Phase 6), `app/pipeline/README.md`, `docs/DESIGN.md` (sections 7, 9, 10 and 11 especially), `docs/ROADMAP.md`, `README.md`, `docs/CHANGELOG.md`. Then the whole of `app/exchange.py`, `app/sources.py`, `app/study.py`, `app/model.py`, `app/qualcite.py`, `app/ui/app.js` (the Prepare and AI coding pages especially), `app/ui/help.html`, `tests/test_app.py` and `tests/browser_check.py`. Then, in `upstream/anontranscripts/`: `README.txt` (the account of step 4 and of the Spark route), `scripts/handover.py`, `scripts/spark/spark.py`, `scripts/spark/kit/rows_tool.py`, `scripts/spark/kit/cohorts.py` (for what must not be carried over), `spark.json`, `4_Handover.bat`, and the Handover part of `ui/index.html` and `ui/server.py`. Then `upstream/skills/anonymise-transcripts/SKILL.md` and `upstream/skills/qdpx-auto-code/SKILL.md`, for what Claude is asked to do on the Claude route. If you read anything by outline or by comparison instead of in full, say which.
4. Check the state before changing anything: `git status` is clean, `git log` ends at the commit tagged `v0.12.0` or later, and `python3 -B -m unittest discover -s tests` passes (162 checks at 0.12.0; three are skipped without `lxml`). If anything differs, tell me before going on.
5. Work as the earlier sessions did: clone the repository in your cloud workspace (from GitHub if it is attached and agrees with Hannah; otherwise from a bundle made on Hannah, `git bundle create scratch/<name>.bundle --all`), and do the editing, the tests and the headless-browser run there. Return commits to Hannah by a bundle written to `scratch/` and `git pull --ff-only` from it. Give every bundle a new file name. Git on Hannah needs permission to delete in the folder (its own lock files); ask once.

## 2. Rules that do not bend

- You read anonymised text only. Never open a raw `.vtt`, a recording, an Anonymisation Table, a review workbook, an audit log or a manifest from a real study. Everything is developed and tested on the synthetic study (`python3 -B tools/make_synthetic_study.py`, output in `scratch/synthetic`).
- `config/projects.json` and `config/archive/` on Hannah are mine. Do not print them and do not open any folder they name.
- Qualcite listens on 127.0.0.1 only and makes no outbound connections. No external scripts, fonts or API calls, in the app or in any page of a site it builds. **Qualcite never calls an AI itself.** Both AI routes are things I do: connecting a folder to Claude, or pasting into Spark.
- Do not edit `upstream/`. Do not touch the `qdpx-*` skills, the `anonymise-transcripts` skill or the `qualcite` skill (corrected in Phase 9).
- Python standard library for the app. Packages only inside `app/pipeline`: `openpyxl` and `lxml`. Plain JavaScript, no build step. Pure ASCII in `.py` and `.cmd`; CRLF in `.cmd`.
- New files go in the folder for their kind. Superseded files go to an `archive\` folder with a `YYYY-MM-DD_` prefix.
- Interface and Help are written in plain language for a researcher. Every element that takes a decision has an i button. Help is updated in the same change as the feature. Australian spelling.
- Whatever is printed or logged about a project is counts only.
- A test that stands in a second computer gives it its own stand-in OneDrive folder; otherwise on Windows it finds my real one.
- No GenIFER cohorts, names or wording anywhere in what is built (`handover.py` and `spark.py` carry both: a default list of cohorts, "Strong Beginnings", "GenIFER"). Groups are the project's own, and a project may have none.

## 3. What is settled (do not reopen)

- Everything in `CLAUDE.md` decisions 1 to 13 and `docs/DESIGN.md`.
- **The AI reads the project folder and nothing else.** It holds anonymised material only, so it is connected whole.
- **One route for AI coding inside the app:** `ai-export` and `ai-import` (`app/exchange.py`), on the project file. No second store, and no route that edits a `.qdpx`.
- **Tidying** is prepared and checked by the app (Prepare, step 5; `app/sources.py`), and wording tidied before a transcript was anonymised again is never used.
- No identifiable outputs, no identifiable view, nothing identifiable written into the project root.

## 4. The work

**a. The hand-over report, in the app.** What is waiting for an AI, worked out from the project root alone, in counts and anonymised names: transcripts anonymised but not reviewed; not yet made ready for tidying; made ready but not tidied, or tidied in part; anonymised again since they were tidied; not built into the project; built but with no coding; with no group (where the project has groups). And, from the locked store, in numbers only: raw transcripts that have no anonymised transcript. Decide where it lives (a Hand-over page, or the top of the Prepare and AI coding pages) and say why in `docs/DESIGN.md`. `qualcite.py handover` prints the same counts.

**b. The Claude route.** For each thing waiting, the page says exactly what to do: which folder to connect (the project folder, shown, with a button that copies its path), the sentence to give Claude (with a copy button), and what Claude will write and where. The sentences must match what the skills actually respond to; since the skills are not to be touched until Phase 9, record any mismatch for Phase 9 instead of fixing the skill.

**c. The Spark route** (only if my answer to question 1 is yes). From `spark.py` and `rows_tool.py`: for a transcript at a time, the app prepares what I paste into Spark and takes back what Spark returns, by paste, for tidying and for coding, with the same checks the Claude route's results pass (`tidy-check`; `ai-import`'s rule that a passage must be found in the turn it names). Nothing is sent anywhere by Qualcite. Remove every GenIFER word; the dataset's name and the wording come from the project.

**d. One copy of each.** Bring into `app/pipeline` only what cannot be done with the standard library beside the app, and record in `app/pipeline/README.md` what was taken, from which version, and what was left.

**e. Words.** Help (a section on handing over to an AI, covering both routes), README, `docs/CHANGELOG.md`, a row in `CLAUDE-log.md`, `CLAUDE.md` (phase line), `CLAUDE-reference.md`, `docs/ROADMAP.md` (Phase 7 done), `docs/DESIGN.md`. Version 0.13.0.

## 5. Testing

- Keep all existing checks passing and add checks for everything in section 4: the report's counts at each stage of the synthetic study; that the report reads nothing from the locked store but numbers; that nothing printed or shown names a file in the locked store; that the sentences name the project folder and never the locked store or the OneDrive folder; and, for the Spark route, that what is prepared for pasting holds anonymised text only, that what comes back passes the same checks as Claude's, and that no request leaves this computer.
- Extend `tests/browser_check.py`.
- Ask me to run `tools\Check-on-Windows.cmd` and paste the output. Do not call Phase 7 finished until I have.
- Give me exact steps to try it on the synthetic study on Hannah, and a short list of what to look at and report.
- Say plainly at the end what was tested, how, and what was not.

## 6. Committing and pushing

- Commit each coherent change as it is finished, with a plain message ending in the attribution lines the session gives you.
- Push `main` from your cloud workspace if the repository is attached. Otherwise ask me to: `git push origin main --tags` in PowerShell in `D:\Projects\Qualcite`.
- Tags cannot be pushed from your side. Create the tag `v0.13.0` on Hannah after my Windows run is clean.
- At the close, update the project brief in the Claude.ai Project (`claude/Qualcite-project-brief.md`) so it matches the repository, and write the prompt for Phase 8.

## 7. Ask me first

Put these to me in one message before you start section 4, as a card of choices, then proceed on my answers. Give your recommendation with each, and explain each in plain terms: say what the thing is in the app today before asking what should become of it.

1. **The Spark route** (roadmap question 6). Today the only AI route in the app is Claude with the project folder connected. AnonTranscripts also has a route for the University's Spark AI, by copy and paste. Carry it into Qualcite as a second route, or leave it in AnonTranscripts for GenIFER only?
2. **Where the hand-over report lives.** A page of its own, or part of the Prepare and AI coding pages?
3. **The second look by Claude** (Prepare, step 4). Today the page tells me what to say to Claude, and I type each accepted suggestion into four boxes. Should Claude's suggestions come back as a file the app reads, for me to accept or reject row by row, or stay as they are?
4. **From Phase 6, still awaiting your word:** the choices listed at the end of `docs/DESIGN.md` section 11 (every code has a page; the Groups page counts interviews; coders' names and notes shown on the site; the link to `localhost:8791` on a page opened from disk). Keep them, or change any?

## 8. Done means

For any project, the app shows what is waiting for an AI and what to do about it, by the Claude route and (if chosen) the Spark route, in counts and anonymised names only; the results of either route pass the same checks; the checks pass in your shell and on Hannah; I have tried it on the synthetic study and told you what it shows; Help and the README describe it; and it is committed, pushed and tagged. Then tell me what Phase 8, the Governance project, needs from me, bearing in mind that Claude takes no part on the locked side.
