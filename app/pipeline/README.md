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

## Still to come into this folder

| Script | From | Phase |
|---|---|---|
| `build_site.py`, site assets | AnonTranscripts fork of `qdpx-to-website` | 6 |
| `media_sync.py` | AnonTranscripts kit, `qdpx-media-sync` skill | 6 |
| `handover.py`, `spark.py`, `rows_tool.py` | AnonTranscripts | 7 |

## Rules

- What these scripts print holds counts, file paths and anonymised file names only: never transcript text or a name from a transcript.
- Pure ASCII. Two packages: `openpyxl` (the table) and `lxml` (`qdpx_validate.py` only). `tools\Install-pipeline-requirements.cmd` installs both.
- After any change: bump `VERSION` in `anon_table.py`, note it in the table above and in `docs/CHANGELOG.md`, and run `python -B -m unittest discover -s tests`.
