# app/pipeline: the one pipeline

These are the scripts that take raw Zoom `.vtt` transcripts to anonymised text, and (since 0.11.0) the check of a `.qdpx` against the REFI-QDA schema. Qualcite runs them from the Workflow page and from the command line (`qualcite.py scan`, `build`, `check`, `codes`, `codes-undo`, `add`, `apply`, `run`). Since 4.2.1 nothing in Qualcite runs `nvivo_build.py prepare` or `check` (tidying by an outside AI left the page at 2.9.16); the script still reads rows a project holds from then. **This folder holds the only copy Qualcite uses.** The copies in the skills and in AnonTranscripts are frozen in `upstream/` for reference and are not run.

| Script | Version | Does | Began as | Changed here |
|---|---|---|---|---|
| `anon_table.py` | 2.9.5 | `scan` lists speakers and candidate identifiers in the review workbook; `build` copies the researcher's decisions into the Anonymisation Table; `check`; `add` and `add-many`; `codes` (participants known by a code; `--undo`); `review` and `remove` for a row the local model made | 2.0.0, `anonymise-transcripts` skill | 2.2.0: fills the Interview date column from the date in the file name (taken from AnonTranscripts 2.1.1). 2.3.0: `--groups` gives the project's group codes; a Group column and drop-down only then; a blank stays blank and is reported. 2.4.0: the number only, for the change to `nvivo_build.py`. 2.5.0: `read_vtt` also reads a transcript whose speaker is on a line of its own below the timing, and a timing line that gives the start time alone. 2.6.0 (Qualcite 0.16.0): `add --note` keeps a note beside the row, in a Notes column added to the sheet if it has none; reading the table is unchanged. 2.6.1 (Qualcite 0.17.2): `add` no longer takes a pseudonym already in use for a real name merely because an earlier row lists that pseudonym as a term. 2.7.0 (Qualcite 2.9.1, version 3 step 2): four more columns on the other sheets, read where a row has them and added when first needed (Normal form, Source, Reviewed, Only at); a row with a normal form and no substitution is kept apart (`Table.normals`) and replaces nothing; a row limited to certain cues (`Only at`, `Table.limited`) stands beside any other row for the same wording and is no clash; `add --normal --source --only --reviewed`, with the cues of a limited row met again added to the row that is there; `review` marks a model-made row as reviewed and `remove` takes one out; `review_terms` gives what the scan listed, for counting |
| `anonymise_vtt.py` | 2.9.5 (takes its number from `anon_table.py`) | Applies the table: writes `*_anon.vtt`, the audit and the review candidates | 2.0 line, `anonymise-transcripts` skill | 2.2.0: says plainly when a transcript was not anonymised, and exits with code 2 when none was written (taken from AnonTranscripts). 2.3.0: `--name-by-pseudonym` names outputs `<Group>_<Pseudonym>_anon.vtt` and not after the raw file; `--sources-out` records each output's group and pseudonym for the project; `--candidates`; `--groups`. Qualcite 0.15.1: the interviewee is also found from a speaker label that holds one participant's name with something added; a renamed output records the name it had (`was`) in `--sources-out`; prints how many transcripts have no identified interviewee. Qualcite 2.9.1: a row limited to certain cues is applied at those cues of that raw transcript, before any other row for the same wording, and nowhere else (it is not applied to a turn corrected on the site, which has no cue); prints how many rows made by the local model are not yet reviewed |
| `nvivo_build.py` | 2.1.0 | Builds speaker turns from the cues of an anonymised transcript: `prepare` cuts pieces for Claude to tidy, `check` checks the rows Claude wrote. `app/sources.py` calls its functions to build each source's text | 2.0.0, `nvivo-transcript` skill | 2.1.0 (Phase 4): the `twin` command, which rebuilt each transcript from its raw file, is gone, and with it the only place this script read a raw transcript. Word tables (`python-docx`) and corpus text are gone too, so `build` is now `check`. The record of the cut pieces holds the transcript's file name, not its full path. Standard library only |
| `references/` | | Guidance on what to replace and how to name replacements | `anonymise-transcripts` skill | Nothing |
| `qdpx_validate.py` | (Qualcite 0.11.0) | Checks a `project.qde` against `schema/Project.xsd`; `app/qdpx.py` calls it on every file written. The only file that uses `lxml` | `validate_qdpx.py`, `qdpx-augment` skill 1.4.0 (scripts 1.3.2) | Works on bytes in memory, not a file unpacked to a temporary folder; answers `not validated` when `lxml` is missing instead of stopping; entities and network access off; reports at most 20 problems, each cut short |
| `schema/Project.xsd` | QDA-XML 1.0, 18 March 2019 (MIT licence) | The REFI-QDA project schema | `assets/Project.xsd`, `qdpx-augment` skill | Nothing: byte for byte the same |

The sections that follow, down to *Rules*, record what was taken and what was left at versions 0.8.0 to 0.13.0, and are kept as written. Since then the site has its own program and shows the real wording (1.9.0), an identifiable NVivo file is written (`app/nvivo.py`, 2.9.19), and the pages they name (Prepare, Hand-over, Site) are one Workflow page (1.0.0).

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

## Handing over to an AI is not in this folder either

Phase 7 (0.13.0) was to bring `handover.py`, `spark.py` and `rows_tool.py` here. None of them needs a package, so, by the rule that this folder holds only what cannot be done with the standard library beside the app, what was wanted from them was written into two modules beside the app: `app/handover.py` and `app/paste.py` (`docs/DESIGN.md` section 12). Nothing more is to come into this folder.

| Taken | From | Where now |
|---|---|---|
| The survey of what is waiting for an AI, worked out from the anonymised side alone | `handover.py` 1.2.0: `survey` | `handover.report`, on the project file and `work/`, with more stages (second look, ready, part tidied, anonymised again, built, coded) |
| The count of raw transcripts with no anonymised transcript, by way of the anonymiser's manifest | `handover.py`: `not_anonymised` | `model.Prepare.n_not_anonymised`: the same reckoning, but a number only, never a file name |
| A sentence to give Claude, with a way to copy it | `handover.py`: `SAY_NEW`, `sentence`, `--prompt-only`; `ui/index.html`: `drawHandover` | `handover.say` and the Hand-over page; the sentences are Qualcite's own, and name an instruction file in the project folder |
| Finding the answer inside a pasted reply | `spark.py` 1.2.0: `find_json`, `tidy_notes` | `paste.find_json`, `paste.notes_of` |
| Checking tidied rows piece by piece (in range, in order, starting at the piece's first cue), then with the whole-transcript check, keeping only the messages that concern this piece | `spark.py`: `chunk_range`, `hard_check`, `in_chunk`, `collect_rows` | `paste.hard_check`, `paste._in_piece`, `paste.tidy_reply` |
| The correction request to paste back to the AI, for rows and for codings | `spark.py`: `collect_rows`, `collect_codings` | `paste.tidy_reply`, `paste.code_reply` |
| Cutting an interview into sections of about 2,500 words for coding, as numbered turns marked P or R | `spark.py`: `make_sections` | `paste._sections`, `paste.code_piece` |
| Placing each coding on its passage before it is kept; a code must be known or proposed; drop what cannot be placed; choose which proposed codes to keep | `spark.py`: `check_codings`, `collect_codings`, `cmd_code` | `paste.check_codings` (which calls `exchange.locate`, the import's own rule), `paste.code_reply`, `paste.code_import` |
| Carrying on from the next piece after stopping; the AI's notes kept beside each piece | `spark.py`: `collect_rows`, `cmd_naturalise` | `paste.tidy_piece`, `paste.code_piece`; `work/tidy/<name>/notes-NN.txt` |

**Left behind**, and why:

- Every cohort: `DEFAULT_COHORTS`, `COHORT_WORD`, `cohorts.json`, `_cohorts.json`, "changed cohort", and the whole of `cohorts.py` (`sets`, `place`, `add`, `retext`, `sync`). Groups are in the project file, a source keeps its id when its group changes, and the `.qdpx` is written from the project. `tests/test_handover.py` fails if a cohort or a GenIFER word appears in `handover.py`, `paste.py` or the interface.
- "GenIFER coded examples", `cmd_examples`, `refresh_examples`, `dataset_behind`, `cmd_dataset` and `dataset_uploaded.json`: the Spark dataset of coded examples and its upkeep (Adam, 2026-11-28: not taken). The codebook travels with each section instead.
- `spark.json` and its settings (the Spark addresses, the two project names "Qualcite 1 Naturalise" and "Qualcite 2 Code", the coder's name, the file names of the `.qdpx` projects): Qualcite needs no project set up in the AI, because every paste carries its own instructions; the one setting kept is the AI's name, in the project file.
- The clipboard driven through PowerShell, the prompts in a console window, and `SPARK_FAKE_CLIPBOARD`: the page copies with the browser, and the reply is pasted into a box.
- Everything that edited a `.qdpx` or filed a text by cohort: `add_to_projects`, `finish_rows` (`rows.final.json`, the corpus text, the Word copy, `rows_tool.py source`, `cohorts.py place`), `auto_code.py apply`, the master codings file, backups to `~archive`. Tidied rows go where Claude's go and step 6 builds from them; codings go through `exchange.ai_import`.
- `rows_tool.py`: `json` turned "cue|content" lines into JSON, and `source` wrote a source text. Replies are read as JSON, and `sources.py` builds the text.
- `last_run.json`, `history.jsonl`, `README_AI.md`, `last_update.json` and "is the site behind": the Site page says when the site is out of date.
- Codings recorded under the researcher's own name: in Qualcite an AI's codings are always under a name of their own.
- From `4_Handover.bat`, `AnonTranscripts.ps1` and `ui/server.py`: nothing but the idea of two routes side by side.

## Rules

- What these scripts print holds counts, file paths and anonymised file names only: never transcript text or a name from a transcript.
- Pure ASCII. Two packages: `openpyxl` (the table) and `lxml` (`qdpx_validate.py` only). `tools\Install-pipeline-requirements.cmd` installs both.
- After any change: bump `VERSION` in `anon_table.py`, note it in the table above and in `docs/CHANGELOG.md`, and run `python -B -m unittest discover -s tests`.

## Since 1.9.0: the record step 3 keeps (version 2, `docs/DESIGN.md` section 15)

`anonymise_vtt.py --restore DIR` writes, for each anonymised transcript, `<DIR>/<name>_anon.vtt.json`: every cue's start, its speaker label as Zoom gave it, and each substitution made in it (where it sits in the anonymised cue, what was found, what was written). `model.Prepare.apply` passes the locked store's `restore` folder. The record is identifiable. It is what `app/restore.py` reads to put the spoken wording back for the site. The anonymised output is byte for byte what it was without the option (`tests/test_restore.py`), and the option refuses a folder that is, or is inside, the folder of anonymised transcripts.

**Since 1.9.1** the body of `anonymise_file` is `anonymise_cues`, which takes cues already read; `anonymise_file` reads the file and calls it, so step 3 does exactly what it did (the same byte-for-byte check passes). `Turns` holds the table ready and gives one turn to `anonymise_cues` as one more cue of its own transcript (the transcript's speaker labels, and the participant code from its raw file's name, come with it). This is how a turn corrected on the site is anonymised (`app/edits.py`): by step 3's function, not by a second one. A name Zoom split across two cues, which step 3 replaced a cue at a time, is one name in a turn and is replaced once (`tests/test_edits.py`, 01).

The site builder now takes the names of its pages from upstream as well (Corpus, `corpus.html`), and the player is upstream's floating panel.

`anonymise_vtt.py --normalised DIR` (2.8.0, Qualcite 2.9.8) writes, for each anonymised transcript, `<DIR>/<name>_norm.vtt`: the raw transcript with each wording of the table set to its normal form (`normalise_cues`, which finds a wording and chooses its row exactly as `anonymise_cues` does, and writes `anon_table.normal_of`). IDENTIFIABLE. `model.Prepare.apply` passes the locked store's `normalised` folder. The anonymised output is the same with and without it. 2.8.0 of `anon_table.py` also: reads a normal form as a wording of its row where no row lists it (`implied`); `case_fits` (the rule on capitals, stated once); `Table.normal_clashes` and its count in `check`; `add` accepts a row that differs from one already there only in the capital that row must match.

`anon_table.py` 2.9.0 (Qualcite 2.9.11): a participant is known by a code. `build` gives each participant whose *Pseudonym or code* cell is blank the code of their group and the next number, in the order of the interviews (`next_participant_code`; a number once given is fixed); `codes --table T [--groups ...]` changes a table made with pseudonyms over, once, with a backup, and prints counts only. `anonymise_vtt.source_base` names a transcript by the code alone where the code begins with the group.

`anon_table.py` 2.9.5 (Qualcite 2.9.24): after `build`, `add`, `add-many` (once, at its end) and `codes` have saved the table, `sort_table` sorts every sheet by its wording (Participants by canonical real name; capitals and a leading *the* aside; equal wordings keep their order; quite empty rows dropped), writes the result beside the table, reads it with `Table` and replaces the table only if `_reading` is unchanged: the same entries, the same winner of every conflict, the same order of rows limited to cues. Otherwise each sheet is tried by itself and a sheet that changes the reading is left, counted on the output.

`anon_table.py` 2.9.4 (Qualcite 2.9.23): in `build`, a candidate marked *replace* whose Sheet cell is Participants and whose substitution is a participant's pseudonym or code is added to that participant's *Real-name variants* (the scan itself offers that sheet and substitution for a wording like a participant's name). Where the substitution is a pseudonym the table no longer has (a workbook filled in before the change-over to codes), the participant is found from the scan's note *similar to ... (Participants)*, if exactly one participant has that name. Counted as *participant name forms added*; already anywhere in the table, as already there; no such participant, skipped as in 2.9.3.

`anon_table.py` 2.9.3 (Qualcite 2.9.22): `build` no longer writes a row for a candidate marked *replace* whose Sheet cell names a sheet with no column for a wording and what replaces it (Participants, Retained verbatim, Summary). It counts it as *replacements on a sheet that cannot hold one (skipped)*. Until then an empty row was appended to that sheet at every build and counted under *replacements*, and nothing replaced the wording.

`anon_table.py` 2.9.2 (Qualcite 2.9.16): `add-many --table T --rows FILE` adds the rows listed in a JSON file, each exactly as `add` adds one (the same refusals), with one backup of the table for the whole list, and prints counts only. The unattended run uses it for the rows the model makes for mishearings (`model.Prepare.add_many`); the file is written to the locked store and taken away afterwards.

`anonymise_vtt.py` (Qualcite 6.4.0; its number unchanged): before it writes an anonymised transcript it takes away whatever already has that name, so that a link put there is replaced and never written through (`docs/DESIGN.md` section 24). Nothing it writes is different.
