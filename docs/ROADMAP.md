# Qualcite — roadmap for the merge

Drafted 2026-11-28 at setup. Phases 1 to 9 are a **proposal** for Adam to amend; only the decisions in `CLAUDE.md` are settled.

## Where the merge is going

One application, started by `Qualcite.cmd`, that for any interview study:

1. takes raw Zoom `.vtt` files from a locked folder;
2. builds the Anonymisation Table from the researcher's decisions (the audit key);
3. writes anonymised transcripts to a separate anonymised folder;
4. hands the anonymised text to an AI (Claude, or Spark by paste) for review, tidying and first-pass coding, and takes hand coding in the app;
5. keeps the work as a REFI-QDA `.qdpx` that NVivo, ATLAS.ti and MAXQDA can open;
6. builds a localhost site of the anonymised, coded transcripts, each playing against its recording.

What falls away from the GenIFER model: identifiable twins, the identifiable project, the transfer of codings by turn time (and its "NOT PLACED" losses), the identifiable NVivo file, and the app's identifiable view.

## Phases

| # | Phase | Outcome | Main sources |
|---|---|---|---|
| 0 | Setup | Hub files, frozen `upstream/`, decisions recorded | done 2026-11-28 |
| 1 | Baseline and safety net (**done 2026-11-28, version 0.7.0**) | Git repository with 0.6.2 tagged; a synthetic study (invented `.vtt`, table, recording) for all testing, built by `tools/make_synthetic_study.py` and checked by `tests/`; port clash with the AnonTranscripts UI resolved (Qualcite on 8791, moving on if the port is taken) | `_fixture_SYNTHETIC` idea from GenIFER's anonymised folder (rebuild, do not copy) |
| 2 | One pipeline (**done 2026-11-28, version 0.8.0**; `app/pipeline/README.md`) | `app/pipeline/` holds the single copy of each script. Base: the 2.0.0 line already there. The cohort-aware 2.1.1 copies are **not** adopted as they stand, because they hard-code GenIFER's four cohorts (`DESIGN.md` section 8) | `app/pipeline/`; `upstream/anontranscripts/scripts/` for reference |
| 3 | Project model and configuration (**model done 2026-11-28, version 0.9.0**, in `app/model.py`; the app's pages move to it in Phase 4; site, NVivo and Spark settings join the project file with their phases) | The two-location model of `DESIGN.md`: a project root holding anonymised material only, and a locked store outside it, with the separation check enforced. One project file replaces `settings.json`, `update_web.json`, `build_nvivo.json` and `spark.json`. Cohorts generalised to researcher-defined participant groups, including in `anon_table.py`, which hard-codes GenIFER's four | `DESIGN.md` sections 1 to 5; AnonTranscripts configs; `cohorts.py` |
| 4 | Anonymised only (**done 2026-11-28, version 0.10.0**; the brief is kept in `docs/archive/`; the machine file is now `config/projects.json`) | Identifiable view, twins and word alignment removed from the app; the table kept and backed up in the locked store as audit key; 0.6.2 projects recognised and refused, unchanged; a new project is started from an old project's raw data | `DESIGN.md` section 6; `app/qualcite.py`, `app/ui/app.js` |
| 5 | `.qdpx` as the interchange (**done 2026-11-28, version 0.11.1**; `DESIGN.md` section 10; the brief is kept in `docs/archive/`; opened in NVivo 15 and read back from it by Adam) | The anonymised project is written as valid REFI-QDA on every change of substance (Sets per group, codebook, codings), validated against `Project.xsd`; read back in one narrow form only: codebook and codings onto sources already in the project, never new sources (decided 2026-11-28) | `qdpx-augment`, `qdpx-auto-code` |
| 6 | Site with media (**done 2026-11-28, version 0.12.0**; `DESIGN.md` section 11; the brief is kept in `docs/archive/`; built and opened by Adam on Hannah) | "Build site" in the app: static pages from the anonymised coded project, group filters, Ethics and About pages; recordings served by id from the locked store by the local server, no path in the pages | `build_site.py` fork, `media_sync.py`, `update_web.py` steps 4 and 5 |
| 7 | Hand-over and AI routes (**done 2026-11-28, version 0.13.1**; `DESIGN.md` section 12; tried by Adam on Hannah; the brief is kept in `docs/archive/`) | The Handover report inside the app; Claude route (anonymised folder only) and Spark route (paste and copy) | `handover.py`, `spark.py` |
| 8 | Governance | The first real project: Adam sets it up from its raw data in the finished app. Claude takes no part on the locked side. **Run end to end on 2026-12-14, on 2.9.41, numbered 3.0.0. Closed by Adam on 2026-12-19** | `DESIGN.md` section 6 |
| 9 | Close-out | Help page and README rewritten; `qualcite` skill corrected; decision on retiring or repointing the `qdpx-*` skills and AnonTranscripts; migration note for existing projects | all |

Each phase ends with a version bump, a CHANGELOG line, a log row, and a test on the synthetic study.

## Open questions for Adam

1. **Existing 0.6.2 projects.** *Settled 2026-11-28:* 0.6.2 is retired; no migration and no runnable copy. A new project is started from an old project's raw data, Governance first (`DESIGN.md` section 6). An existing Anonymisation Table can be reused in the new locked store; coding done in 0.6.2 is not carried across.
2. **Where coding lives.** *Settled 2026-11-28:* as proposed: the project file is the working store and the `.qdpx` is written on every change of substance. Originally asked: 0.6.2 keeps codings in `project.json` and treats `.qdpx` as an export; AnonTranscripts treats the coded `.qdpx` as the record. Proposal: `project.json` stays the working store and the `.qdpx` is written on every change of substance, so the two never drift. Alternative: the `.qdpx` becomes the only store.
3. **Live app and static site.** *Settled 2026-11-28:* a separate, read-only site; the app stays the place where the work is done. Originally asked: Proposal: the app is the working interface (prepare, code, search); "Build site" produces the static, read-only site for reading and presenting. Or should the app's own pages be the site?
4. **Recordings and spoken names.** *Settled 2026-11-28:* accepted as it is; every interview plays in full and no turn is left unlinked. Originally asked: The text is anonymised but the recording is not: a real name spoken aloud will be heard. Accepted under "local edition only", or should a site be able to leave named turns unlinked?
5. **Anonymised NVivo file with media.** *Settled 2026-11-28:* dropped. The plain `.qdpx` is the route into NVivo, and the site is where text and recording meet. Earlier (*deferred 2026-11-28*): not Phase 5; decide in Phase 6 with the site. Such a file names or holds the recordings, so it could only be written to the locked store. Originally asked: `build_nvivo.py --edition anonymised` writes pseudonym text beside linked recordings. It is the NVivo counterpart of a Qualcite site. Keep as an optional export, or drop with the identifiable edition?
6. **Spark route.** *Settled 2026-11-28:* carried into Qualcite as a second route, for tidying and for coding, by copy and paste; the Spark dataset of coded examples is not taken. Originally asked: Carry into Qualcite as a first-class route, or leave it in AnonTranscripts for GenIFER only?
7. **Groups.** *Settled 2026-11-28:* one primary group per interview. Originally asked: Is one primary group per interview enough in general, or must one participant be able to hold two roles (noted as unhandled in the AnonTranscripts README)?
8. **Ethics wording.** *Settled 2026-11-28:* yes: an editable template, kept in the project file once edited (`DESIGN.md` section 11). Originally asked: Each site's Ethics and About text comes from a per-project settings file. Should Qualcite ship a neutral template that states the site is anonymised but plays identifiable recordings?
9. **Source of truth after the merge.** Proposal: this repository is the source; the skills become thin guides that point at it (as `qualcite` already does) and stop carrying their own script copies. *Settled 2026-11-28 for `qdpx-to-website`:* it is left as it is, without the group-aware fork, until Qualcite is the source of truth.
10. **Git and GitHub.** *Settled 2026-11-28:* private GitHub repository `adamjohntaylor/qualcite`, set as the remote `origin`; public since 2026-12-23, deliberately (Adam). Code, documents and the synthetic-study generator only; never research data. Originally asked: Private GitHub repository, as for Aristides? Qualcite is local-only, so no VM deployment applies.
11. **Where the pointer to the locked store is kept.** *Settled 2026-11-28:* Qualcite's machine-specific `config/projects.json`.
12. **Playback only through the app.** *Settled 2026-11-28:* agreed.
13. **Place of the locked store.** *Settled 2026-11-28:* OneDrive only, at `\Qualcite-locked\<project>` under the OneDrive root; local storage not acceptable (`DESIGN.md` section 3).
14. **Run location.** *Settled 2026-11-28:* one copy; `D:\Projects\Qualcite` is both the development copy and the copy that is run. Revisit at close-out (Phase 9), since from Phase 8 the copy being built is the copy a real study runs on. Originally asked: Is `D:\Projects\Qualcite` both the development copy and the copy you run, or should a released copy be installed elsewhere (the Desktop shortcut and the skill currently disagree)?
15. **Skipping the anonymising step.** *Settled 2026-11-28:* dropped. Every transcript is anonymised by Qualcite from its raw Zoom file; a study anonymised elsewhere is brought in from its raw files, reusing its table.
16. **Import routes.** *Settled 2026-11-28:* none. The Import / export page is export only. `.qdpx` import returns in Phase 5 in the narrow form given there.
17. **Word transcripts for NVivo.** *Settled 2026-11-28:* dropped, with the plain-text corpus copies; the `.qdpx` is the route into NVivo.
18. **Phase 5, answered 2026-11-28.** Adam will open a Qualcite-made `.qdpx` in NVivo 15 and report; a package for schema validation is acceptable inside `app/pipeline` only; the automatic `.qdpx` is one fixed file, with no dated copies; import is limited to codebook and codings onto sources already in the project.
19. **Phase 5, answered 2026-11-28 (second set).** A code that differs between a returning `.qdpx` and the project: Qualcite keeps its own version and shows the difference. Codings removed in NVivo: the import never removes; they are counted. The anonymised NVivo file with media: see question 5.
20. **Phase 6, answered 2026-11-28.** A separate read-only site (question 3); recordings accepted as they are (question 4); the anonymised NVivo file with media dropped (question 5); an editable template for the Ethics and About pages (question 8).
21. **Phase 7, answered 2026-11-28.** The Spark route is carried in (question 6); the hand-over report has a page of its own; Claude's second look returns as a file read by the app, row by row; the Phase 6 choices on the site are kept.
22. **Phase 8, answered 2026-11-29.** Participant groups and what an ethics approval allows are matters for each project's own settings, not questions for the program: nothing about Governance is to shape Qualcite. The nine Phase 7 choices: the name on Claude's codings becomes a setting, an optional address for the copy-and-paste AI becomes a setting, a record of each second-look decision is kept in the locked store, and the other six are kept (`DESIGN.md` section 12). Question 14, on releasing fixes while a real study runs on the copy being built: no separate release for each fix; each upgrade replaces the copy before it. The version number and changelog are still kept so the running copy can be told.
23. **Ethics approval and AI routes.** *Settled 2026-11-29:* no per-project setting. Which AI route a study's ethics approval allows is the researcher's to know and keep; Qualcite records nothing about it and shows both routes in every project. The Skip boxes and the reminders in Help and in the instructions an AI is given stand as they are. Raised by Claude the same day, after Adam's point that nothing about one study belongs in the program.

## After the merge: version 3 (added 2026-12-06)

Phases 1 to 8 above are the merge and versions 1 and 2. They end at 1.9.2. What follows is `docs/DESIGN-history.md` section 16, approved by Adam on 2026-12-06.

| Step | What | State |
|---|---|---|
| Phase 0 | On the university laptop: a model server on 127.0.0.1, two or three candidate models, the tidy test and the finding test on the synthetic study. Claude chooses the model, on recall first and speed second | done 2026-12-07: Qwen3.5-9B for both jobs, tidying a turn at a time; one real interview read by Adam (`docs/PHASE-0.md`) |
| 2.9.x | The build order of section 16, ten steps, from the model client to Governance carried forward | step 1 built as 2.9.0 (2026-12-07): the model client, the connection rule, `config/model.json` and its key, the checks' home, the scripted fake model. Step 2 built as 2.9.1 (2026-12-07): drafting the table (`app/draft.py`: two passes, replacements by code, the merged list in step 2, mishearings through the table within the three limits); measured with the real model on the laptop the same day (`tools/measure_draft.py`). Steps 3 to 10 built as 2.9.8, 2.9.13, 2.9.14, 2.9.16, 2.9.17, 2.9.18, 2.9.19 and 2.9.20 (2026-12-08 and 09) |
| 3.0.0 | When the ten steps pass their checks, on Windows as well | **Numbered 3.0.0 on 2026-12-14 at Adam's word** ("the site constructs. we can go to 3.0.0"), after Governance ran end to end on the laptop (36 interviews, the site built). The code is 2.9.41 with the number changed. **Not done first, and said to him:** a Windows check on this code (the last was at 2.9.20), and the two removals left by step 8 (step 3's `restore` record for interviews built from twins; the outside second look and outside tidying that no page reaches), which follow in a later 3.0.x. |
| 3.1.0 | Asked for by Adam on 2026-12-14 | Zoom files is step 1 and the other steps move up one; files are added to the inbox from the page; every part of the run has its own second bar. Windows checks recorded as passed at Adam's word on 2026-12-17. Still to come: the two removals left by build step 8 (not made at 4.0.2). |
| 3.2.2 to 3.3.0 | Gatehouse, in five steps (`DESIGN.md` section 18) | done 2026-12-16; no real call made by a session |
| 3.4.0 | A bundle for a co-researcher (section 19) | done 2026-12-17 |
| 3.6.0, 3.6.1 | The words of the pages and Help in files Adam can edit (section 20) | done 2026-12-18 |
| 3.6.3 to 3.6.15 | The factory picture of the Workflow page (section 21) | done 2026-12-19 |
| 4.0.0 | `LICENSE`, CC BY-NC-SA 4.0; numbered at Adam's word | done 2026-12-19 |
| 4.0.2 | Releases built and published by GitHub Actions (`docs/RELEASING.md`) | done 2026-12-19 |
| 4.1.0, 4.1.2 | `Setup.cmd` for a co-researcher's computer (`docs/HOWTO-setup.md`) | written 2026-12-19; checked part by part on Windows the same day; run in full in Windows Sandbox at 4.2.4, the same day |
| 4.2.0 | The folder of Gatehouse's settings and key chosen for a computer (`DESIGN.md` section 18, "4.2.0") | done 2026-12-19 |

Still owed from the move of 2026-12-05: Hannah's copy archived and removed, on Adam's word in a session linked to Hannah; the `qualcite` skill, which described 0.6.x until 2026-12-06 (a replacement was put to Adam that day).
