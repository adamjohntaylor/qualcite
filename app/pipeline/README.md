# app/pipeline: the one pipeline

These are the scripts that take raw Zoom `.vtt` transcripts to anonymised text, and (since 0.11.0) the check of a `.qdpx` against the REFI-QDA schema. Qualcite runs them from the Prepare page and from the command line (`qualcite.py scan`, `build`, `check`, `add`, `apply`, `tidy-prepare`, `tidy-check`). **This folder holds the only copy Qualcite uses.** The copies in the skills and in AnonTranscripts are frozen in `upstream/` for reference and are not run.

| Script | Version | Does | Began as | Changed here |
|---|---|---|---|---|
| `anon_table.py` | 2.4.0 | `scan` lists speakers and candidate identifiers in the review workbook; `build` copies the researcher's decisions into the Anonymisation Table; `check`; `add` | 2.0.0, `anonymise-transcripts` skill | 2.2.0: fills the Interview date column from the date in the file name (taken from AnonTranscripts 2.1.1). 2.3.0: `--groups` gives the project's group codes; a Group column and drop-down only then; a blank stays blank and is reported. 2.4.0: the number only, for the change to `nvivo_build.py` |
| `anonymise_vtt.py` | 2.4.0 (takes its number from `anon_table.py`) | Applies the table: writes `*_anon.vtt`, the audit and the review candidates | 2.0 line, `anonymise-transcripts` skill | 2.2.0: says plainly when a transcript was not anonymised, and exits with code 2 when none was written (taken from AnonTranscripts). 2.3.0: `--name-by-pseudonym` names outputs `<Group>_<Pseudonym>_anon.vtt` and not after the raw file; `--sources-out` records each output's group and pseudonym for the project; `--candidates`; `--groups` |
| `nvivo_build.py` | 2.1.0 | Builds speaker turns from the cues of an anonymised transcript: `prepare` cuts pieces for Claude to tidy, `check` checks the rows Claude wrote. `app/sources.py` calls its functions to build each source's text | 2.0.0, `nvivo-transcript` skill | 2.1.0 (Phase 4): the `twin` command, which rebuilt each transcript from its raw file, is gone, and with it the only place this script read a raw transcript. Word tables (`python-docx`) and corpus text are gone too, so `build` is now `check`. The record of the cut pieces holds the transcript's file name, not its full path. Standard library only |
| `references/` | | Guidance on what to replace and how to name replacements | `anonymise-transcripts` skill | Nothing |
| `qdpx_validate.py` | (Qualcite 0.11.0) | Checks a `project.qde` against `schema/Project.xsd`; `app/qdpx.py` calls it on every file written. The only file that uses `lxml` | `validate_qdpx.py`, `qdpx-augment` skill 1.4.0 (scripts 1.3.2) | Works on bytes in memory, not a file unpacked to a temporary folder; answers `not validated` when `lxml` is missing instead of stopping; entities and network access off; reports at most 20 problems, each cut short |
| `schema/Project.xsd` | QDA-XML 1.0, 18 March 2019 (MIT licence) | The REFI-QDA project schema | `assets/Project.xsd`, `qdpx-augment` skill | Nothing: byte for byte the same |

## Deliberately not taken from AnonTranscripts 2.1.1

The cohort work: the fixed list `PST`, `BT`, `MT`, `ITE`, the default of `PST` for a blank cell, the Excel drop-down built from that list, the question asked at build, and the `_cohorts.json` file written beside the anonymised transcripts. Participant groups belong to each project (`docs/DESIGN.md` section 8): since 2.3.0 the scripts take the project's codes with `--groups` and have none of their own. A table brought from elsewhere with a Cohort column is read as if the column were Group, and a code in it counts only if the project defines it. `tests/test_pipeline.py` fails if any of it appears here.

## The `.qdpx` writer is not in this folder

`app/qdpx.py` writes the file, because it is part of the app proper and uses the standard library only. It was written for Qualcite, not copied, but what NVivo needs was taken from `build_qdpx.py` of the `qdpx-augment` skill 1.4.0 (scripts 1.3.2), which built the GenIFER files that NVivo opened:

| Taken from `build_qdpx.py` | Where in `app/qdpx.py` |
|---|---|
| The root's attributes (`name`, `origin`, creating and modifying user and time, `basePath=""`) and the `xsd` and `xsi` name spaces declared on it | `build` |
| `TextSource` with `plainTextPath="internal://<guid>.txt"`, the text in `Sources/<guid>.txt`, creating and modifying user and time, and an empty `Description` first | `build` |
| `PlainTextSelection` with its attributes, a `Description`, then `Coding` holding a `CodeRef` | `build` |
| `Sets` of `Set` with a `Description` and `MemberSource` | `build` |
| The fixed order of the top-level elements (Users, CodeBook, Sources, Sets) | `build` |
| No `CodeBook` at all when there are no codes (an empty `Codes` is not valid) | `build` |
| Stripping the characters XML 1.0 forbids from every text, which NVivo otherwise rejects | `clean`, `BAD_XML` |
| Deflate compression | `write_picture` |

Not taken: pre-coding by phrase, proximity or lemma (and spaCy); case classifications from spreadsheets (and `openpyxl` there); reading a folder of `.txt` files; re-iteration from an earlier `.qdpx` with `preserve_user_codings` and its name marker; new GUIDs at every build (Qualcite's are the same every time); `output_guard.py`. Qualcite's file is written from the project file and needs none of them.

## AI coding: `auto_code.py` is not taken

Compared in Phase 5: `auto_code.py` 1.0.0 (AnonTranscripts kit; the same text is embedded in the `qdpx-auto-code` skill) with the app's `ai-export` and `ai-import` (`app/exchange.py`). The app's route is kept and is the only one.

- `export` and `apply` do on a `.qdpx` what the app does on the project file, with the same file layout, the same way of finding a passage (`locate`) and the same rule that researchers' turns are not coded. In Qualcite the project file is the working store and the `.qdpx` is written from it, so a second route that edits a `.qdpx` would be a second store.
- `transfer` carries codings from the anonymised project to an identifiable one. Qualcite has no identifiable project, and the tests fail if its `TurnMap` appears in `app/`.
- Two safeguards of `apply` were missing from the app and were taken into `exchange.ai_import` in 0.11.0: a coding whose code is neither in the codebook nor declared in the AI's file is reported as not placed, where before it quietly made a new code; and codes the file declares but no coding uses are listed.

## The site builder is not in this folder either

`app/sitebuild.py` builds the site (0.12.0; `docs/DESIGN.md` section 11), with what every site carries in `app/sitekit/`. It is beside the app, not here, because it needs no package: it builds from the same picture of the project that `app/qdpx.py` writes the `.qdpx` from, so it reads no `.qdpx` and parses no XML. It was written for Qualcite, drawing on two things in `upstream/`: the group-aware fork of `build_site.py` in the AnonTranscripts kit (`scripts/web/kit/qdpx-to-website/`, the fork of the `qdpx-to-website` skill 1.8.0 that adds cohorts), and `media_sync.py` 1.0.1 (the same text as in the `qdpx-media-sync` skill).

| Taken | From | Where now |
|---|---|---|
| The pages and their layout: Overview with the top-level codes, the list of sources by Set, the codebook tree with counts, a source page with a legend, marked passages (the first code's colour, every code in the tooltip) and a list of the codes used, a code page of extracts with context and links back | `build_site.py` (fork): `render_index`, `render_corpus`, `render_codebook`, `render_source_page`, `_render_source_segments`, `segment_codings`, `render_code_page`, `_render_extract_context` | `sitebuild.Site.page_*`, `body_html`, `extract` |
| Page file names from names, kept apart where two would be one file on Windows | `slugify`, `assign_unique_slugs` | `slugify`, `unique_slugs` |
| The filter that shows one cohort at a time, extracts grouped by cohort, and the code-by-cohort matrix with its two measures and "across the cohorts" | `cohort_filter_bar`, `render_cohorts_page`, `assets/cohort.js` | `filter_bar`, `page_groups`, `sitekit/group.js`; every cohort is a group, and the groups are the project's own |
| The search: PDFSearch's query language run in the browser, the page, its help, example queries picked from the texts, and the text shipped as one script so it works from disk | `emit_search_payload` (local form), `search_profile`, `_example_terms`, `render_search_page`, `assets/search/` | `search_data`, `example_terms`, `page_search`, `sitekit/search/` |
| The styles | `assets/style.css`, `assets/search/search.css` | `sitekit/style.css`, `sitekit/search/search.css` |
| The player: timestamps that play from there, the turn being spoken marked and followed, speed, the clock, arriving at `#t=` or at a coded passage | `media_sync.py`: `SYNC_JS`, `SYNC_CSS` | `sitekit/site.js`, `sitekit/style.css` |
| Serving a recording in ranges, so it can be played from any point | `media_sync.py`: `Handler.send_media` | already in `app/qualcite.py` since 0.10.0 (`send_file`) |

**Left behind**, and why:

- The password gate, `.htaccess`, the Settings page for passwords, bcrypt, the reserve administrator, proxies and deployment (`emit_auth_bundle` and all it needs; `gate.php`; the server target): every Qualcite site is a local edition.
- Reading a `.qdpx` (`load_qdpx`, `parse_project_qde`, and `lxml` with them): the site is built from the project.
- `site.json` and `cohorts.json`: the project file holds the groups and the site's words. With them went intro blocks and call-outs, source labels, a palette of its own (the codes' colours are the app's), custom CSS, the "paper" kind of search (sources are always interviews), and `schedule_specific` (codes only some cohorts were asked about), for which Qualcite has no setting.
- From `media_sync.py`: finding recordings by file name beside the site, `media.json` and `sync-data.js` (which record the recordings' folder and file names in the site), patching pages after the build, the copy of the script inside the site, `Start-local-site.cmd` and the `serve` command. Qualcite finds recordings in the locked store (`app/media.py`), serves them by source id, and is the only server.
- From `update_web.py`, steps 4 and 5: the separate Ethics step that rewrote every page's menu after the build (Ethics is now a page like any other), and the media step.
- `build_nvivo.py` (the NVivo file with recordings): dropped by Adam's decision of 2026-11-28 (roadmap question 5).
- Every GenIFER word and code. `tests/test_site.py` fails if "cohort" or a GenIFER cohort code appears in `sitebuild.py` or `sitekit/`.

**Changed on the way in:** positions in the search data are counted as a browser counts them (in the fork a character outside the Basic Multilingual Plane shifted every later interview); the search's rule for a researcher's turn is the app's; a search hit links to its turn by the turn's id.

## Still to come into this folder

| Script | From | Phase |
|---|---|---|
| `handover.py`, `spark.py`, `rows_tool.py` | AnonTranscripts | 7 |

## Rules

- What these scripts print holds counts, file paths and anonymised file names only: never transcript text or a name from a transcript.
- Pure ASCII. Two packages: `openpyxl` (the table) and `lxml` (`qdpx_validate.py` only). `tools\Install-pipeline-requirements.cmd` installs both.
- After any change: bump `VERSION` in `anon_table.py`, note it in the table above and in `docs/CHANGELOG.md`, and run `python -B -m unittest discover -s tests`.
