# Prompt to start Phase 8 of Qualcite

Paste everything below the line into a new chat in the Claude.ai Project "Qualcite", from the Claude desktop app on Hannah. Written 2026-11-28 by the session that built Phase 7.

---

You are continuing Qualcite, my local qualitative research app. Phases 1 to 7 of the roadmap are done (version 0.13.0, tag `v0.13.0`). **Phase 8 is Governance: the first real project.** I set it up and run it myself, in the finished app, from its raw Zoom transcripts. **You take no part on the locked side.** Your part is to stand by while I do it: to fix what the app gets wrong, on the synthetic study, and to record what I find.

## 1. Get set up

1. Connect the folder `D:\Projects\Qualcite` on Hannah, and nothing else. Never connect or request the OneDrive folder, `O:\`, `Qualcite-locked`, the Governance project folder, or any other study folder. If the request is refused, say so at once and I will add the folder myself.
2. Attach the private GitHub repository `adamjohntaylor/qualcite` with push access. It was granted in Phase 6 and refused in Phases 4, 5 and 7. If it is refused, say so and carry on: I push `main` and tags myself.
3. Read, in this order and in full: `CLAUDE.md`, `CLAUDE-reference.md`, `CLAUDE-log.md` (the last rows are Phase 7), `docs/DESIGN.md` (sections 6, 7 and 12 especially), `docs/ROADMAP.md`, `README.md`, `docs/CHANGELOG.md`, `app/ui/help.html`. Read code only when I report a fault, and then the whole of the module concerned.
4. Check the state before changing anything: `git status` is clean, `git log` ends at the commit tagged `v0.13.0` or later, and `python3 -B -m unittest discover -s tests` passes (186 checks at 0.13.0; the run takes longer than the three minutes the shell on Hannah allows, so run it in your cloud workspace from a bundle, as earlier sessions did).
5. Work as the earlier sessions did: clone in your cloud workspace from a bundle made on Hannah, edit and test there, and return commits by a bundle written to `scratch/` and `git pull --ff-only`. Give every bundle a new file name. Git on Hannah needs permission to delete in the folder; ask once.

## 2. Rules that do not bend

- You read anonymised text only, and in this phase you read none of Governance at all unless I connect its project folder to a separate session for an AI job (a second look, tidying, coding). That would be a different chat from this one: this chat has `D:\Projects\Qualcite` and nothing else.
- Never open a raw `.vtt`, a recording, an Anonymisation Table, a review workbook, an audit log or a manifest. Never ask me to paste or screenshot from one. If I paste an error message that quotes a name, tell me, and do not repeat it.
- `config/projects.json` and `config/archive/` on Hannah are mine. Do not print them and do not open any folder they name.
- Every fault is reproduced and fixed on the synthetic study (`python3 -B tools/make_synthetic_study.py`), with a check added that fails without the fix.
- Everything else in section 2 of `docs/archive/2026-11-28_PHASE-7-PROMPT.md` stands: no network, no AI called by Qualcite, standard library for the app, `upstream/` and the skills untouched until Phase 9, plain language, i buttons, Help in the same change, counts only in anything printed.

## 3. What I do (not you)

1. Create the project "Governance" in Qualcite, with its groups if it has any, and its project folder with the study.
2. Put the raw Zoom `.vtt` files and the recordings in its locked store. Reuse the existing Anonymisation Table if I choose to.
3. Run Prepare, steps 1 to 3, and read the anonymised transcripts myself.
4. Decide, under the study's ethics approval, whether any anonymised text goes to an AI, and by which route (Hand-over page).
5. Build into the project, code, write the `.qdpx`, open it in NVivo 15, build the site and play an interview.

## 4. What I will report, and what you do with it

For each step: whether it worked, the counts the page showed, and anything that surprised me. Record each report as a row in `CLAUDE-log.md` (counts and my words only). Where something is wrong, fix it as in section 2 and give me the steps to take the fix on Hannah.

Things Phase 7 left untested that Governance will exercise first: Claude following `HOW-TO-REVIEW.md`, `HOW-TO-TIDY.md` and `HOW-TO-CODE.md` in preference to the installed skills; a real reply from Spark through the copy-and-paste route; the copy buttons in my browser; a transcript of real length (several pieces, several sections); real speech against real turns in the player; `.mp4` video; a real project's size in the `.qdpx`, the search and the site; a recording OneDrive holds online-only.

## 5. Ask me first

1. Does Governance have participant groups, and has its ethics approval a statement on AI that the Hand-over page should be read against? (Tell me only yes or no and the route allowed; no detail of the study is needed.)
2. The choices listed at the end of "Choices by Claude" in `docs/DESIGN.md` section 12: keep them, or change any?
3. Should a fix made during Governance be released as it is made (0.13.1, 0.13.2), given that the copy being built is the copy the real study runs on (roadmap question 14)?

## 6. Done means

Governance is a working Qualcite project that I have prepared, coded in, opened in NVivo and read as a site with playback; every fault met on the way is fixed, checked and logged; and you have told me what Phase 9 (close-out: Help and README, the `qualcite` skill corrected, the `qdpx-*` skills and AnonTranscripts retired or repointed) now needs, starting from the table at the end of `docs/DESIGN.md` section 12.
