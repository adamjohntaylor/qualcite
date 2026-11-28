# Prompt to start Phase 5 of Qualcite

Paste everything below the line into a new chat in the Claude.ai Project "Qualcite", from the Claude desktop app on Hannah. Written 2026-11-28 at the close of the session that built Phase 4.

---

You are continuing the build of Qualcite, my local qualitative research app. Phases 1 to 4 of the roadmap are done (version 0.10.0, tag `v0.10.0`). Build **Phase 5: the `.qdpx` as the interchange.** Work through it without stopping to ask whether to continue; stop only for the questions listed under "Ask me first" and for anything that cannot be undone.

## 1. Get set up

1. Connect the folder `D:\Projects\Qualcite` on Hannah, and nothing else. Never connect or request the OneDrive folder, `O:\`, `Qualcite-locked`, or any study folder.
2. Attach the private GitHub repository `adamjohntaylor/qualcite` with push access. In the Phase 4 session this was refused by the session's permission check. If it is refused again, say so at once and carry on: I will push `main` and the tag myself.
3. Read, in this order and in full: `CLAUDE.md`, `CLAUDE-reference.md`, `CLAUDE-log.md`, `app/pipeline/README.md`, `docs/DESIGN.md` (section 9 especially), `docs/ROADMAP.md`, `README.md`, `docs/CHANGELOG.md`. Then the whole of `app/exchange.py`, `app/study.py`, `app/model.py`, `app/sources.py`, `app/qualcite.py`, `app/ui/app.js`, `app/ui/help.html`, and `tests/test_app.py`. Then, in `upstream/skills/qdpx-augment/`: `SKILL.md`, `assets/Project.xsd`, and the scripts `build_qdpx.py`, `validate_qdpx.py`, `qdpx.py`; and `upstream/anontranscripts/scripts/web/kit/auto_code.py`.
4. Check the state before changing anything: `git status` is clean, `git log` ends at the commit tagged `v0.10.0` or later, and `python3 -B -m unittest discover -s tests` passes (94 checks at 0.10.0). If anything differs, tell me before going on.
5. Work as the Phase 4 session did: make a bundle on Hannah (`git bundle create scratch/<name>.bundle --all`), stage it, clone it in your cloud workspace, and do the editing, the tests and the headless-browser run there. Return commits to Hannah by a bundle written to `scratch/` and `git pull --ff-only` from it. Give every bundle a new file name: a second bundle written to the same name reached Hannah stale. Git on Hannah needs permission to delete in the folder (its own lock files); ask once.

## 2. Rules that do not bend

- You read anonymised text only. Never open a raw `.vtt`, a recording, an Anonymisation Table, a review workbook, an audit log or a manifest from a real study. Everything is developed and tested on the synthetic study (`python3 -B tools/make_synthetic_study.py`, output in `scratch/synthetic`).
- `config/projects.json` and `config/archive/` on Hannah are mine. Do not print them and do not open any folder they name.
- Qualcite listens on 127.0.0.1 only and makes no outbound connections. No external scripts, fonts or API calls.
- Do not edit `upstream/`. Do not touch the `qdpx-*` skills or the `qualcite` skill (corrected in Phase 9; it still describes 0.6.2).
- Python standard library for the app. Packages only inside `app/pipeline`: `openpyxl`, and now one package for schema validation (see 4b). Plain JavaScript, no build step. Pure ASCII in `.py` and `.cmd`; CRLF in `.cmd`.
- New files go in the folder for their kind. Superseded files go to an `archive\` folder with a `YYYY-MM-DD_` prefix.
- Interface and Help are written in plain language for a researcher. Every element that takes a decision has an i button. Help is updated in the same change as the feature. Australian spelling.
- Whatever is printed or logged about a project is counts only.
- A test that stands in a second computer gives it its own stand-in OneDrive folder; otherwise on Windows it finds my real one.

## 3. What is settled (do not reopen)

- Everything in `CLAUDE.md` decisions 1 to 11 and `docs/DESIGN.md`.
- Coding lives in the project file; the `.qdpx` is written from it on every change of substance. The project file remains the working store.
- **One fixed automatic file** (my answer, 2026-11-28): the automatic `.qdpx` is a single file in the project's `qdpx` folder, replaced each time. No dated copies.
- **A validation package is acceptable inside `app/pipeline` only** (my answer, 2026-11-28).
- **Import is narrow** (confirmed 2026-11-28): a `.qdpx` is read back for its codebook and codings onto sources already in the project. It never adds a source, never replaces a source's text, and never brings in text that Qualcite did not anonymise.
- **I will open a Qualcite-made `.qdpx` in NVivo 15 and report what it shows** (my answer, 2026-11-28). You cannot run NVivo; do not claim the file works there until I have.
- No Word transcripts, no identifiable NVivo file, no import of transcripts.

## 4. The work

**a. One writer.** Move the `.qdpx` writing out of `app/exchange.py` into a module of its own, drawing on `qdpx-augment`'s `build_qdpx.py` for what NVivo needs (it is known to open in NVivo from the GenIFER work). Record in `app/pipeline/README.md` what was taken and from which version. One copy of each thing.

**b. Valid REFI-QDA.** Bring `Project.xsd` into the repository (from `upstream/skills/qdpx-augment/assets/`) and validate every `.qdpx` Qualcite writes against it. Choose the package (`lxml` or `xmlschema`), say why in `docs/DESIGN.md`, add it to `tools\Install-pipeline-requirements.cmd`, and keep it out of the app proper: if the package is missing, Qualcite still writes the file and says plainly that it was not validated. Strip the control characters XML 1.0 forbids. Positions are counted in Unicode code points, as the standard requires: check a transcript with characters outside the Basic Multilingual Plane and with accented letters.

**c. Sets per group.** Each participant group becomes a REFI-QDA Set, named by the group's Set name, holding that group's sources. A project without groups writes no Sets. A source with no group is in none.

**d. Stable identities.** Sources, codes, selections and codings keep the same GUIDs from one writing to the next, so that NVivo sees the same things again and a file can be read back. A selection's GUID must not change merely because the file was rewritten.

**e. Written on every change of substance.** A change to the codebook, a coding, a source's text, the groups or the project's name rewrites the fixed file. Decide and record how (after each save, debounced, written to a temporary name and moved into place, never blocking a request, never leaving a half-written file). The manual Download stays and gives the same file. Show on the Export page when the file was last written and whether it validated.

**f. The narrow import.** An Import card on the Export page and `qualcite.py import-qdpx`. It matches each source by GUID and requires the text in the file to be identical to the project's text for that source; anything else is refused for that source and counted. Codes are matched by GUID, then by name and place in the tree. Codings already present are skipped. A Check step shows the counts before anything is changed; Import then applies them and backs up the project file first. Nothing in the file is ever written into the project root as text.

**g. AI coding.** Compare `auto_code.py` (AnonTranscripts kit) with the app's `ai-export` and `ai-import`. Keep one route. If `auto_code.py` adds something worth having, take it into `app/pipeline` and record its origin; otherwise say why not in `app/pipeline/README.md`.

**h. Words.** Help ("Working with NVivo and other programs", rewritten), README, `docs/CHANGELOG.md`, a row in `CLAUDE-log.md`, `CLAUDE.md` (phase line), `CLAUDE-reference.md`, `docs/ROADMAP.md` (Phase 5 done), `docs/DESIGN.md`. Version 0.11.0.

## 5. Testing

- Keep all existing checks passing and add checks for everything in section 4: the file validates; Sets match the groups; GUIDs are stable across two writings; positions are right for accented and astral characters; the file is rewritten after a coding, a code edit and a re-anonymisation; an export read back into the same project adds nothing; codings added to the file elsewhere come in; a file whose text differs is refused for that source; a file with an unknown source adds no source; no invented real name is in any file written.
- Extend `tests/browser_check.py` for the Export page (last written, validated, Check and Import).
- Ask me to run `tools\Check-on-Windows.cmd` and paste the output. Do not call Phase 5 finished until I have.
- Give me exact steps to open the file in NVivo 15 and a short list of what to look at and report: the sources and their text, the codebook tree with descriptions and colours, three passages whose highlight I should compare with Qualcite's, the Sets, and the coder names. Then, if I code something in NVivo and export, the steps to bring it back.
- Say plainly at the end what was tested, how, and what was not.

## 6. Committing and pushing

- Commit each coherent change as it is finished, with a plain message ending in the attribution lines the session gives you.
- Push `main` from your cloud workspace if the repository is attached. Otherwise ask me to.
- Tags cannot be pushed from your side. Create the tag `v0.11.0` on Hannah after my Windows run is clean and ask me to run `git push origin main --tags` in PowerShell in `D:\Projects\Qualcite`.
- At the close, update the project brief in the Claude.ai Project (`claude/Qualcite-project-brief.md`) so it matches the repository, and write the prompt for Phase 6.

## 7. Ask me first

Put these to me in one message before you start section 4, then proceed on my answers. Give your recommendation with each, and explain each in plain terms: say what the thing is in the app today before asking what should become of it.

1. **A code that differs between the file and the project.** When a `.qdpx` coming back has a code with the same identity but a new name, description or place in the tree (I renamed it in NVivo), does Qualcite take the file's version, keep its own, or show me the differences and let me choose?
2. **Codings removed in NVivo.** The import adds codings. Should it also remove a coding that is in the project but no longer in the file, or never remove?
3. **The anonymised NVivo file with media** (roadmap question 5). `build_nvivo.py --edition anonymised` writes pseudonym text beside linked recordings. Belongs to Phase 5, to Phase 6 with the site, or dropped?

The other open roadmap questions (3, 4, 6, 8) belong to later phases; do not hold Phase 5 for them.

## 8. Done means

Every change of substance leaves one valid, current `.qdpx` in the project's `qdpx` folder, with a Set for each group and identities that hold from one writing to the next; a `.qdpx` can be read back for its codebook and codings and for nothing else; the checks pass in your shell and on Hannah; I have opened the file in NVivo 15 and told you what it shows; Help and the README describe it; and it is committed, pushed and tagged. Then tell me what Phase 6 needs from me.
