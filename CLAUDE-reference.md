# Qualcite — reference

Canonical facts for the project. Update when a fact changes; log the change in `CLAUDE-log.md`.

## 1. Folder map (`C:\Users\attaylo\Utilities\Qualcite` on the university laptop; `D:\Projects\Qualcite` on Hannah)

| Path | What it is | Status |
|---|---|---|
| `Qualcite.cmd` | Launcher: `py -3 -B app\qualcite.py serve --open`, http://localhost:8791 (next free port if taken) | 0.7.0, live |
| `README.md` | User-facing description of the app | 0.15.0 |
| `app/qualcite.py` | The one entry point: web server and command line (`serve`, `new`, `open`, `confirm-locked`, `status`, `scan`, `build`, `check`, `add`, `apply`, `tidy-prepare`, `tidy-check`, `sources`, `handover`, `ai-export`, `ai-import`, `export-qdpx`, `import-qdpx`, `build-site`). Request checks: localhost `Host` with the port, `X-Qualcite` header on writes, per-start key on everything but the interface files and `/api/ping`; a project's built site (`/site/<project>/`) and its recordings also open to a browser holding that project's pass. Its `Keeper` keeps each open project's `.qdpx` file current | 0.13.0 |
| `app/handover.py`, `app/paste.py` | Handing over to an AI (`docs/DESIGN.md` section 12). `handover.py`: the report of what is waiting, from the project root alone; the instructions an AI is told to follow, written into the root; Claude's suggestions read from `work/review/suggestions.json` and decided row by row. `paste.py`: the copy-and-paste (Spark) route for tidying and coding. Neither asks where the locked store is; standard library only | new 0.13.0 |
| `app/text.py`, `search.py`, `study.py`, `sources.py`, `media.py`, `exchange.py` | One job each: turns and carrying positions to a newer wording; the query language; codebook, codings and views; each source's text, tidying and carrying codings; recordings by source id from the locked store; AI coding (export, and import of an AI's codings) | new 0.10.0 |
| `app/restore.py`, `app/edits.py` | Version 2 (`docs/DESIGN.md` section 15). `restore.py`: the spoken wording put back from step 3's record in the locked store, and the exact map between the two wordings. `edits.py`: a turn corrected on the site: `<locked>/edits/<source id>.json` (as typed), through the table by `anonymise_vtt.Turns`, held words for step 2, codings placed again, `recross` after Apply. The anonymised side of a correction is `sources.py`'s (`work/edits`) | new 1.9.0; `edits.py` built 1.9.1 |
| `app/localmodel.py`, `app/tidy.py` | Version 3, step 1 (`docs/DESIGN.md` section 16). `localmodel.py`: the language model on this computer: the connection rule (loopback only), the client (`Server.ask`), `config/model.json` with its key and the key file the server reads, `status` and `ready`. The only module of the app that makes an outgoing connection. `tidy.py`: the named checks every answer of the model is put to (`check_rows`, `check_turn`), and since 2.9.8 the placeholders (`hide`, `show`); speaks to nothing | new 2.9.0 |
| `app/unattended.py`, `app/modelserver.py` | Version 3, step 6. `unattended.py`: the run (`run`: the model, mishearings, apply, tidy, twins, project, qdpx, site), safe to start again; `report`; the record of each run in `<locked>/run/record.json` and a numbers-only record in the project folder. `modelserver.py`: `command` (the words that shut the server in; no key), `check_paths` (both files there, neither in OneDrive), `Running` (use a server found, or start one; `again` after a fall; `stop` only what it started). `BEFORE` is empty in use: the tests put a stand-in script there. `tests/test_run.py` (25 checks), `tests/fake_server.py` | new 2.9.16 |
| `app/nvivo.py` | Version 3, step 9 (version 2's stage 5): the identifiable NVivo file with synchronised recordings: `build` (from the picture of `sitebuild.restored`: a video or audio source linked to its recording, a transcript in rows with sync points, codings as transcript selections, cases, sets, memos; parts of 30,000 characters), `write` (into `<locked>/nvivo`, one file replaced each time, checked against the schema), `status`. IDENTIFIABLE output; never read back. `tests/test_nvivo.py` (10 checks) | new 2.9.19 |
| `app/secondlook.py` | Version 3, step 7: the second look at the twins by the local model (`run`: each current twin read with `twin-note-1` before `find-1`; Qualcite's own replacements taken off; the rest placed in the raw transcript and handed to `draft.work_out`, added to `<locked>/draft/suggestions.json`); `gate` (the export waits for an interview built from a twin not yet read in its present wording); `state`. In the project folder: `work/twin/looked.json` (names and digests) and `work/twin/second-look.json` (anonymised wording that could not be placed). `tests/test_look.py` (11 checks) | new 2.9.17 Since 2.9.28 the look is started by *Write the AI export* (`qualcite.export_do`; `NOT_LOOKED` is how the gate's refusal starts), and the export also waits for every waiting suggestion to be decided. |
| `app/draft.py`, `app/prompts/` | Version 3, step 2. `draft.py`: the table drafted by the local model: `Reader` (the two passes, a piece at a time), `work_out` (what code makes of the answers: forms tied, replacements written by `Markers`, mishearings and the three limits), `run`, and the list as step 2 shows it (`rows`, `edit`, `reject`, `accepted`, `removed`). Everything it keeps is in `<locked>/draft` (identifiable). `prompts/`: the working prompts, a text file for each version (`find-1`, `mishear-1`, `twin-note-1`) | new 2.9.1 |
| `app/qdpx.py` | The `.qdpx` file: the one writer (one fixed file in `qdpx/`, the same identities every time, a Set per group) and the narrow reading back (codebook and codings onto existing sources). Standard library only; `docs/DESIGN.md` section 10 | new 0.11.0 |
| `app/sitebuild.py`, `app/sitekit/` | The site: read-only pages built when asked into `<root>/site` from `qdpx.picture`, replaced whole; the words of its Ethics and About pages. `sitekit/` is what every site carries: `style.css`, `site.js` (the player), `group.js`, `search/`. Standard library only; `docs/DESIGN.md` section 11 | new 0.12.0 |
| `app/model.py` | The project model: project root and locked store, the separation checks, `qualcite-project.json`, groups, the machine file, and Prepare (scan, build, apply) run between the two places. No command line of its own since 0.10.0 | 0.9.0; used by everything since 0.10.0 |
| `model.carry`, `model.thin_backups` (in `app/model.py`) | Version 3, step 10. `carry`: a study brought forward into a NEW project from an older locked store (copied: `raw`, `chat`, the table, the review workbook, `draft`, `audit/second_look.csv`, `edits/_kept-words.json`; moved: `recordings`, `audio`; never replaces; counts only). `thin_backups`: older backups of the table moved to `backups/archive` (all of 7 days, then the last of each day to 90 days, then the last of each month). Commands `qualcite.py carry` and `backups`. `tests/test_carry.py` (8 checks; 432 in all) | new 2.9.20 |
| `app/ui/` | `index.html` (carries the per-start key), `app.js`, `app.css`, `help.html`, `icon.svg` (plain JavaScript). Pages: Projects (New project dialog), Prepare, Hand-over, Sources, Codebook, Search, AI coding, Export, Site, Settings, Help | 0.13.0 |
| `app/pipeline/` | `anon_table.py` 2.9.5 (since 2.9.24: `sort_sheet`, `sort_table`: every sheet in alphabetical order at each write, kept only where the table then reads exactly as before, `tests/test_sort.py`, 4 checks, 444 in all; since 2.9.23: a *replace* candidate on the sheet Participants whose substitution is a participant's code joins that participant's name forms; since 2.9.22: the build skips and counts a *replace* candidate whose sheet cannot hold a replacement, where it used to add an empty row at every build; since 2.9.16: `add-many`, rows added together with one backup; since 2.9.1: the columns Normal form, Source, Reviewed, Only at; rows limited to cues; since 2.9.8: `normal_of`, `case_fits`, a normal form read as a wording of its row, `normal_clashes`), `anonymise_vtt.py` (since 2.9.8: `normalise_cues`, `--normalised`), `nvivo_build.py` 2.1.0 (turns only), `qdpx_validate.py` with `schema/Project.xsd` (the only use of `lxml`), `references/`, `README.md` (origin of each script, and what was taken from `build_qdpx.py` and `auto_code.py`) | Qualcite's own since 0.8.0; the only copy it uses |
| `config/model.json`, `config/model-key.txt` | Where the model server is on this computer and the key Qualcite sends it; the same key alone in a file for the server's `--api-key-file`. Made by *Set up* on the Settings page or `qualcite.py model --setup`. Machine-specific, untracked, **never opened by a session** | 2.9.0 |
| `config/projects.json` | The machine file: the OneDrive folder, and each project's root and locked store on this computer (machine-specific, untracked). A 0.6.2 list found under this name is moved, unread, to `config/archive/YYYY-MM-DD_projects-0.6.2.json` the first time the file is written | 0.10.0 |
| `images/`, `tools/` | Icon; one-off installers and shortcut maker | live |
| `docs/CHANGELOG.md` | Version history | live |
| `docs/DESIGN.md` | The settled design: project root and locked store, enforced rules, media, migration | new 2026-11-28 |
| `docs/PHASE-8-PROMPT.md` | The brief for the session that accompanies Phase 8 (Governance): what Adam does, what Claude may and may not do | new 2026-11-28 |
| `docs/archive/` | Superseded documents, dated: the briefs that Phases 4, 5, 6 and 7 were built from |  |
| `docs/ROADMAP.md` | The merge plan and open questions | new 2026-11-28 |
| `tools/make_synthetic_study.py` | Builds the invented study "Shared-Ground" in `scratch/synthetic` (git-ignored): a project root and a locked store laid out as `DESIGN.md` section 5, four interviews, recordings, table, anonymised transcripts, and `SYNTHETIC_KEY.json` (answer key and the list of strings that must never reach the root) | new 2026-11-28 |
| `tests/` | `unittest` checks on the synthetic study, the model, the pipeline, the port and (`test_app.py`) the server's API over HTTP: `python -B -m unittest discover -s tests` (246 checks at 1.9.2; 243 at 1.9.1; `test_restore.py` and `test_edits.py` hold those on version 2; 188 at 0.15.0; `test_handover.py` holds those on handing over; `test_qdpx.py` holds those on the `.qdpx`, and the checks against the schema are skipped without `lxml`; `test_site.py` holds those on the site). `browser_check.py` drives the interface and a built site in a headless browser (93 checks at 2.9.0; Playwright and Chrome; not part of discover) | 0.13.0 |
| `tools/phase0_model_test.py`, `docs/PHASE-0.md`, `tests/fake_model.py` | Version 3, Phase 0 (`docs/DESIGN.md` section 16): measures a language model on this computer on the synthetic study (tidy, find, twin), loopback only, counts only on screen, record in `scratch/phase0`; the methods record of the server, the models and the results; a scripted stand-in for a model server, for the tests (`tests/test_phase0.py`, 9 checks; 255 in all). Since 2.9.0 the tool uses the app's client and checks and holds no copy; the fake answers a passage in eleven ways and can ask for a key; `tests/test_localmodel.py` (17 checks; 272 in all) | new 2026-12-06; 2.9.0 |
| `qualcite.py codes`, `codes-undo`; `docs/HOWTO-participant-codes.md` | `codes`: a participant whose *Pseudonym (first name)* cell is not a code of the row's group (a pseudonym; or a code of another group) gets the group's next code (highest used plus one), on every row sharing the old value and wherever it stood as a substitution on other sheets; backup first; counts only. `codes-undo` puts back the newest backup. A build gives a code only where *Pseudonym or code* on the Speakers sheet was left empty. No button. Help: *Changing a participant's code* (2.9.35). |
| `tools/recordings_check.py`, `tests/test_recordings_check.py` | Since 2.9.30: recordings against the `.vtt` files of `raw` by `media.name_key`, as the site matches them: counts (no file name; may be sent to a session), then file names for the researcher's own screen: recordings with no transcript, transcripts with several recordings (the played one first), transcripts with none. Reads only. |
| `tools/word_to_vtt.py`, `tests/test_word_to_vtt.py`, `docs/HOWTO-word-transcript.md` | For an interview with no Zoom transcript; a tool beside the program, run by the researcher only. Three commands, listed by `--help` (2.9.33): `--audio "project"`, `--all "project"`, and `"file.docx" --speaker ...`. Used on Governance 2026-12-13. **Job A** (2.9.31), `--audio "project"` (`--yes` asks nothing): for each video in `<locked>/recordings` that goes with no `.vtt` in `raw` (by `media.name_key`) and has no audio yet, asks, then has ffmpeg (a program on the PATH; `winget install Gyan.FFmpeg`; on the laptop since 2026-12-13) write `<locked>/audio/<name without Zoom's size label>.mp3` at 96 kbit/s by way of a `.part` file; several videos of one meeting get one; never replaces. **Job B** (2.9.29), `"file.docx" --speaker "label=name"`: a Word transcript in the layout of Word's Transcribe (a paragraph of time and speaker label, then speech) to a `.vtt` in Zoom's shape beside it; nothing written until every label has a name; never replaces; standard library. Since 2.9.32: `--keep-names` (a label that is not one Word gives by itself, `GENERIC`, stands as the name) and `--all "project"` (every `.docx` in `<locked>/raw` with no `.vtt` of its name, with `keep`; says made or not for each). Both print counts that hold no file name; file names and unnamed labels appear above them, for the researcher's screen. |
| The run's progress bars; `docs/HOWTO-run-progress.md` | Since 2.9.36, step 3 shows two bars of segments while a run is going: the eight parts, and the interviews of the part in hand. Drawn by `drawRun` in `app/ui/app.js` from four numbers in the run's status (`inner`, `inner_of`, `piece`, `pieces`), which `unattended.run` passes out through `within`. Numbers only. |
| `tools/table_added.py`, `tests/test_table_added.py` | What a change added to the Anonymisation Table: the table compared with a backup of it (the newest by default), each added row given by its sheet's number, its row's number and yes/no facts (the same wording on another sheet before; the same substitution there; the normal form of another row). Prints no wording, so its output may be pasted to a session. Since 2.9.22 also, for each sheet whose rows changed, its rows, its quite empty rows and whether it can hold a replacement. Reads only. 7 checks (439 in all). Since 2.9.21 `check_on_windows.py` keeps Windows awake while it runs | new 2.9.21 |
| `tools/measure_run.py` | Version 3, steps 6 and 7, tried with the real model and the real server on the invented study (hard and long interviews): whether Qualcite starts and stops the server, the rows made for mishearings against the key, each part's counts and time, the report, the second look. Counts on screen; record in `scratch/run` (invented; may be read) | new 2.9.17 |
| `tools/measure_draft.py`, `tests/test_draft.py` | Version 3, step 2. `measure_draft.py`: the real model's drafting scored against the key of the synthetic study with its two harder interviews (`make_synthetic_study.py --harder`; `build(hard=True, speakers_only=True)`), counts on screen, record in `scratch/draft`. `test_draft.py`: 30 checks with the scripted fake, whose mishear job is answered from a script the test hands in (302 in all; `browser_check.py` 104) | new 2.9.1 |
| `tests/test_normal.py` | Version 3, step 3: 19 checks on normalising, the rule on capitals, a normal form as a wording of its row, and placeholders, on the synthetic study with its harder interviews (324 in all) | new 2.9.8 |
| `tests/test_corrections.py` | Version 3, step 8: 8 checks: a correction written into the twin, kept through a table change and a re-made twin, held, undone, set aside where the turn is cut differently; names sorted by their numbers (414 in all) | new 2.9.18 |
| `tests/test_codes.py` | Participant codes: 3 checks (given at build in the order of the interviews; an older table changed over and step 3 renaming; numbers never given twice) (328 in all) | new 2.9.11 |
| `tools/Check-on-Windows.cmd`, `tools/check_on_windows.py` | Runs the checks on the computer it is started on and prints five facts: Python version, pass and fail counts, OneDrive found, subst drive resolved, `lxml` installed | 0.11.0 |
| `upstream/` | Frozen snapshots of the merge inputs. Read, never edit. Manifest: `upstream/README.md` | new 2026-11-28 |
| `CLAUDE.md`, `CLAUDE-reference.md`, `CLAUDE-log.md` | Hub, this file, log | new 2026-11-28 |

`desktop.ini` at the top is Adam's; leave it alone.

## 2. The three inputs

### 2a. Qualcite 0.6.2 (retired; in the history at the tags `v0.6.2` and `v0.9.0`, last changed 2026-11-16)

No longer in the working tree: since 0.10.0 `app/` holds none of it that concerned identifiable text. What follows describes it as a source to draw on.

A live local coding app. Command line: `serve`, `new`, `import-qdpx`, `add-transcripts`, `add-study`, `prep` (`status`, `scan`, `build`, `check`, `apply`, `add`, `prepare`, `rowcheck`, `finish`), `attach-media`, `ai-export`, `ai-import`, `export-qdpx`.

- A project is a folder kept with the research data: `project.json` (codebook, sources, codings), `anonymised/`, `identifiable/`, `backups/`, `prep/`, `ai_export/`.
- Coding is stored once, against the anonymised text, and shown on the identifiable text by word alignment between speaker changes.
- Prepare page: six steps from raw `.vtt` to a project. Search follows PDFSearch's query language. Every decision element has an i button; Help is `app/ui/help.html`.
- Has: hand coding, live search, dual view, re-import that carries codings across.
- Lacks: cohorts, hand-over step, Spark route, static site, NVivo-with-media export, a `.qdpx` as the canonical store.

### 2b. AnonTranscripts (`D:\Users\adam\Utilities\AnonTranscripts`, last changed 2026-11-27)

Snapshot: `upstream/anontranscripts/`. Its `README.txt` (eighth revision) is the fullest account of the GenIFER workflow and should be read in full before Phase 2.

| Step | Routine | Script | Who | Does |
|---|---|---|---|---|
| 1 | `1_Scan.bat` | `scripts/anon_table.py` 2.1.1 | researcher | lists speakers and candidate identifiers into `Anonymisation_Review.xlsx` |
| 2 | `2_Build.bat` | `scripts/anon_table.py` | researcher | copies decisions, and the cohort, into `Anonymisation_Table.xlsx` |
| 3 | `3_Apply.bat` | `scripts/anonymise_vtt.py` | researcher | writes `*_anon.vtt` and `_cohorts.json` to the anonymised folder |
| 4 | `4_Handover.bat` | `scripts/handover.py` 1.2.0, `scripts/spark/spark.py` 1.2.0 | researcher | reports what is waiting for an AI; Claude route or Spark route |
| (AI) | | skills, or Spark by paste | AI, anonymised only | tidy, add to the anonymised `.qdpx`, code |
| 5 | `5_UpdateWeb.bat` | `scripts/web/update_web.py` 1.2.0 | researcher | twins, identifiable project, transfer of codings, cohort Sets, site, media |
| 6 | `6_BuildNVivo.bat` | `scripts/nvivo/build_nvivo.py` 1.0.0 | researcher | NVivo `.qdpx` with synchronised recordings |

- Front ends: `AnonTranscripts.ps1` (menu, about 34 KB) and `ui/server.py` 1.2.0 with `ui/index.html` (browser UI on 127.0.0.1:8765, per-start key, runs the same scripts).
- Build kit: `scripts/web/kit/` holds `qdpx-to-website/scripts/build_site.py` (a cohort-extended fork, see section 3), `media_sync.py` 1.0.1, `auto_code.py` 1.0.0, `nvivo_build.py` 2.0.0, and `assets/` (`cohort.js`, `style.css`, search).
- Cohorts: `scripts/spark/kit/cohorts.py` 1.3.0 and the site builder read them from `cohorts.json` (codes, prefixes, Sets, site labels, schedule-specific codes). **Not so `anon_table.py` 2.1.1**, which hard-codes GenIFER's four codes (`PST`, `BT`, `MT`, `ITE`), defaults blanks to `PST` and builds the Excel drop-down from that list; `anonymise_vtt.py` names the same four in `_cohorts.json`. Both must be made configurable before they serve another study (corrected 2026-11-28).
- Configuration surface, all GenIFER paths: `settings.json` (Part A folders, table, pattern), `update_web.json`, `build_nvivo.json`, `spark.json`, `ui/ui_settings.json`.
- Hard-coded "GenIFER" strings in code: `build_nvivo.py` lines 156 and 162 (default output names); `spark.py` lines 65, 1054, 1055 (dataset name and wording). Nothing else.

### 2c. GenIFER Web (`O:\Research\GenIFER\web`) — IDENTIFIABLE, not to be opened by an AI

A static `qdpx-to-website` build with `media-sync`: pages Overview, Corpus, Codebook, Cohorts, Search, Ethics, About; one page per source and per code; `media-sync/` (`media.json`, `sync.js`, `sync.css`, `sync-data.js`, `media_sync.py`); `Start-local-site.cmd` serves it on http://localhost:8000. Recordings stay in the locked folder and are linked, not copied. Everything needed to rebuild a site of this kind is in the kit (2b); the site folder itself is never needed.

### 2d. Skills (snapshot: `upstream/skills/`)

| Skill | Version | Role |
|---|---|---|
| `anonymise-transcripts` ("Naturalise transcripts") | v2.1; scripts `anon_table.py` 2.0.0 | review and tidy anonymised `.vtt`; documents Scan, Build, Apply |
| `nvivo-transcript` | 2.0.0 | Word tables and twins from `*_anon.vtt` |
| `qdpx-augment` | 1.4.0 (scripts 1.3.2) | build and augment `.qdpx`; Sets; preserve codings across rebuilds; validates against `Project.xsd` |
| `qdpx-auto-code` | 1.0.0 (script embedded in SKILL.md) | AI thematic coding on the anonymised project |
| `qdpx-media-sync` | 1.0.1 (script embedded in SKILL.md) | synced playback on a local site |
| `qdpx-to-website` | 1.8.0 | static site from a `.qdpx`; git repo at `Q:\.claude\skills\qdpx-to-website` |
| `qualcite` | (no version) | guide to the 0.6.2 app; program path in it is stale |

## 3. Script provenance (md5 compared 2026-11-28)

| Script | Skill | Qualcite `app/pipeline` | AnonTranscripts | Newest |
|---|---|---|---|---|
| `anon_table.py` | 2.0.0 | **2.3.0** (Qualcite's own: 2.0.0 plus interview dates and project-defined groups; no cohorts) | 2.1.1 (adds cohorts) | Qualcite |
| `anonymise_vtt.py` | (2.0 line) | **Qualcite's own**: 2.0 line plus the not-anonymised warning and exit code 2 | differs (writes `_cohorts.json`) | Qualcite |
| `nvivo_build.py` | 2.0.0 | identical | identical (`scripts/web/kit/`) | same everywhere |
| `build_site.py` | 1.8.0 | not taken as a script: `app/sitebuild.py` is Qualcite's own, drawing on the fork (0.12.0) | **fork** with cohort filters and Cohorts page | Qualcite; the skill has not received the cohort work and is left as it is |
| `media_sync.py` | 1.0.1, inside SKILL.md | not taken as a script: its player is in `app/sitekit/site.js`; recordings are found and served by the app (0.12.0) | 1.0.1 as a file | Qualcite |
| `handover.py`, `spark.py`, `rows_tool.py` | none | not taken as scripts: `app/handover.py` and `app/paste.py` are Qualcite's own, drawing on them (0.13.0) | 1.2.0, 1.2.0, unversioned | Qualcite |
| `auto_code.py` | 1.0.0, inside SKILL.md | not taken: the app's `ai-export` and `ai-import` are the one route; two safeguards taken (0.11.0) | 1.0.0 as a file | Qualcite's own route |
| `build_qdpx.py`, `validate_qdpx.py`, `Project.xsd` | 1.4.0 (scripts 1.3.2) | `app/qdpx.py` (Qualcite's own writer, drawing on `build_qdpx.py`); `qdpx_validate.py`; `schema/Project.xsd` unchanged (0.11.0) | not present | Qualcite |

The merged app must hold **one** copy of each. Since 0.8.0 that is true of the three scripts in `app/pipeline/`; the `.qdpx` rows since 0.11.0; the site rows since 0.12.0; the hand-over and Spark rows since 0.13.0, as `app/handover.py` and `app/paste.py`, which needed no package and so sit beside the app (`app/pipeline/README.md`). The AnonTranscripts copies remain the reference for GenIFER's cohort logic only.

## 4. The lock, as Qualcite will keep it

Full statement: `docs/DESIGN.md`. In brief:

- **Project root** (the research folder): anonymised material only. The only folder an AI session is given, and safe to connect whole.
- **Locked store** (on OneDrive at `<OneDrive root>\Qualcite-locked\<project>`, outside the project root, never inside it or containing it; path recorded in Qualcite's machine-specific config): raw Zoom `.vtt`, recordings, `Anonymisation_Table.xlsx` (the audit key, and the only identifiable artefact Qualcite itself produces), the review workbook, audit logs, backups of the table.
- **The site (built 0.12.0):** its pages are in the project root (`site/`) and hold anonymised text and, for each interview, its id. Recordings are served by Qualcite's local server from the locked store, so playback is identifiable in use and local only. Opened from disk the site is silent.
- **Since 2.9.1 the locked store has `draft`:** what the local model found in the raw transcripts, its suggestions waiting for the researcher, and the record of its runs. Identifiable; never opened by a session. Step 2 of the Workflow page shows those suggestions, and the rows the model put into the table, with real wording, on the researcher's screen only.
- **Since 2.9.19 the locked store's `nvivo` is written:** `<project>_NVivo_identifiable.qdpx`, the interviews with real names beside their recordings, for NVivo (`app/nvivo.py`). Identifiable; never opened by a session. The project folder gets counts and one mark (`records/nvivo.json`).
- **Since 2.9.16 the locked store has `run`:** the record of each unattended run (`record.json`): counts and facts about the program (model file and digest, server command without the key, prompts, bounds). No wording; all the same it stays in the locked store, and the project folder gets whole numbers only. `config/model.json` also holds where the server's program and the model file are; still never opened by a session.
- **Since 2.9.14 the locked store has `twin`:** for each anonymised twin (`<anonymised file name>.json`) the real wording of each row, the anonymised wording, the speaker label as Zoom gave it and exactly what was replaced where. Written by `qualcite.py twin` (`app/twin.py`); read by `app/restore.py` for the site. Identifiable; never opened by a session. The twin itself, anonymised wording only, is in the project folder (`work/twin/<name>_anon.json`) and may be read.
- **Since 2.9.13 the locked store has `tidied`:** each interview as tidied by the local model, piece by piece (`<raw file name>.json`: the wording that stands, real names and all, and what each check decided), the model's answers kept so that a piece is not asked twice (`read/`), and the record of each run. Written by `qualcite.py tidy` (`app/tidying.py`). Identifiable; never opened by a session.
- **Since 2.9.8 the locked store has `normalised`:** each raw transcript with the table's wordings set to their normal form (`<name>_norm.vtt`), written by step 3. Identifiable; never opened by a session.
- Only numbers-only records cross back from the locked store.
- Anonymised is not unidentifiable: occupations, circumstances and stories remain, and a small cohort can make a participant recognisable.
- GenIFER differs: its `Data_locked` and `Data_anonymised` are siblings inside the project folder, and its site is identifiable. Do not take GenIFER's layout as the model.

## 5. Conventions carried forward

- Plain-language interface and Help written for a researcher, not a developer.
- Search stays in line with PDFSearch (`D:\Users\adam\Utilities\pdfSearch`): same query language and page design.
- Every decision element has an i button; Help is updated in the same change as the feature.
- Every request must be addressed to localhost at Qualcite's own port and carry the per-start key (header `X-Qualcite-Key`; in the address only for a recording or a download); every write also needs the `X-Qualcite` header. This is the stronger of the 0.6.2 and AnonTranscripts checks combined. One exception, for reading only: a browser the app has let in holds a pass for one project (a session cookie made from the key, not the key), which opens that project's built site and its recordings and nothing else (`docs/DESIGN.md` section 11).
- Bump `VERSION`, note the change in `docs/CHANGELOG.md`, update the Files list in `README.md` when a file is added or moved.
- Test before hand-over on a synthetic project with a headless browser, and say plainly what was and was not tested.
- Personal scripts and utilities live on D:, not C:.
