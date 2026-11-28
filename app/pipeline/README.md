# app/pipeline: the one pipeline

These are the scripts that take raw Zoom `.vtt` transcripts to anonymised text. Qualcite runs them from the Prepare page and from the command line (`qualcite.py scan`, `build`, `check`, `add`, `apply`, `tidy-prepare`, `tidy-check`). **This folder holds the only copy Qualcite uses.** The copies in the skills and in AnonTranscripts are frozen in `upstream/` for reference and are not run.

| Script | Version | Does | Began as | Changed here |
|---|---|---|---|---|
| `anon_table.py` | 2.4.0 | `scan` lists speakers and candidate identifiers in the review workbook; `build` copies the researcher's decisions into the Anonymisation Table; `check`; `add` | 2.0.0, `anonymise-transcripts` skill | 2.2.0: fills the Interview date column from the date in the file name (taken from AnonTranscripts 2.1.1). 2.3.0: `--groups` gives the project's group codes; a Group column and drop-down only then; a blank stays blank and is reported. 2.4.0: the number only, for the change to `nvivo_build.py` |
| `anonymise_vtt.py` | 2.4.0 (takes its number from `anon_table.py`) | Applies the table: writes `*_anon.vtt`, the audit and the review candidates | 2.0 line, `anonymise-transcripts` skill | 2.2.0: says plainly when a transcript was not anonymised, and exits with code 2 when none was written (taken from AnonTranscripts). 2.3.0: `--name-by-pseudonym` names outputs `<Group>_<Pseudonym>_anon.vtt` and not after the raw file; `--sources-out` records each output's group and pseudonym for the project; `--candidates`; `--groups` |
| `nvivo_build.py` | 2.1.0 | Builds speaker turns from the cues of an anonymised transcript: `prepare` cuts pieces for Claude to tidy, `check` checks the rows Claude wrote. `app/sources.py` calls its functions to build each source's text | 2.0.0, `nvivo-transcript` skill | 2.1.0 (Phase 4): the `twin` command, which rebuilt each transcript from its raw file, is gone, and with it the only place this script read a raw transcript. Word tables (`python-docx`) and corpus text are gone too, so `build` is now `check`. The record of the cut pieces holds the transcript's file name, not its full path. Standard library only |
| `references/` | | Guidance on what to replace and how to name replacements | `anonymise-transcripts` skill | Nothing |

## Deliberately not taken from AnonTranscripts 2.1.1

The cohort work: the fixed list `PST`, `BT`, `MT`, `ITE`, the default of `PST` for a blank cell, the Excel drop-down built from that list, the question asked at build, and the `_cohorts.json` file written beside the anonymised transcripts. Participant groups belong to each project (`docs/DESIGN.md` section 8): since 2.3.0 the scripts take the project's codes with `--groups` and have none of their own. A table brought from elsewhere with a Cohort column is read as if the column were Group, and a code in it counts only if the project defines it. `tests/test_pipeline.py` fails if any of it appears here.

## Still to come into this folder

| Script | From | Phase |
|---|---|---|
| `.qdpx` building and validation | `qdpx-augment` skill | 5 |
| `auto_code.py` | AnonTranscripts kit, `qdpx-auto-code` skill | 5 |
| `build_site.py`, site assets | AnonTranscripts fork of `qdpx-to-website` | 6 |
| `media_sync.py` | AnonTranscripts kit, `qdpx-media-sync` skill | 6 |
| `handover.py`, `spark.py`, `rows_tool.py` | AnonTranscripts | 7 |

## Rules

- What these scripts print holds counts, file paths and anonymised file names only: never transcript text or a name from a transcript.
- Pure ASCII. `openpyxl` is the only package needed.
- After any change: bump `VERSION` in `anon_table.py`, note it in the table above and in `docs/CHANGELOG.md`, and run `python -B -m unittest discover -s tests`.
