# Qualcite — reference

Canonical facts for the project. Update when a fact changes; log the change in `CLAUDE-log.md`.

## 1. Folder map (`D:\Projects\Qualcite`)

| Path | What it is | Status |
|---|---|---|
| `Qualcite.cmd` | Launcher: `py -3 -B app\qualcite.py serve --open`, http://localhost:8791 (next free port if taken) | 0.7.0, live |
| `README.md` | User-facing description of 0.6.2 | live |
| `app/qualcite.py` | Server and all logic (about 2,600 lines, standard library only) | 0.6.2 |
| `app/model.py` | The project model: project root and locked store, the separation checks, `qualcite-project.json`, groups, the machine file, and Prepare (scan, build, apply) run between the two places. Command line: `new`, `status`, `scan`, `build`, `check`, `add`, `apply` | new 0.9.0; not yet used by the pages |
| `app/ui/` | `index.html`, `app.js`, `app.css`, `help.html`, `icon.svg` (plain JavaScript) | 0.6.2 |
| `app/pipeline/` | `anon_table.py` 2.3.0, `anonymise_vtt.py`, `nvivo_build.py` 2.0.0, `references/`, `README.md` (origin of each script) | Qualcite's own since 0.8.0; the only copy it uses |
| `config/projects.json` | Projects opened on this computer (machine-specific) | 0.6.2 pages only; retired in Phase 4 |
| `config/machine.json` | For the new model: the OneDrive folder and each project's locked store on this computer (machine-specific, untracked) | new 0.9.0 |
| `images/`, `tools/` | Icon; one-off installers and shortcut maker | live |
| `docs/CHANGELOG.md` | Version history to 0.6.2 | live |
| `docs/DESIGN.md` | The settled design: project root and locked store, enforced rules, media, migration | new 2026-11-28 |
| `docs/PHASE-4-PROMPT.md` | The brief for the session that builds Phase 4: set-up, rules, the work item by item, testing, pushing, questions to ask first | new 2026-11-28 |
| `docs/ROADMAP.md` | The merge plan and open questions | new 2026-11-28 |
| `tools/make_synthetic_study.py` | Builds the invented study "Shared-Ground" in `scratch/synthetic` (git-ignored): a project root and a locked store laid out as `DESIGN.md` section 5, four interviews, recordings, table, anonymised transcripts, and `SYNTHETIC_KEY.json` (answer key and the list of strings that must never reach the root) | new 2026-11-28 |
| `tests/` | `unittest` checks on the synthetic study and on the choice of port: `python -B -m unittest discover -s tests` | new 2026-11-28 |
| `upstream/` | Frozen snapshots of the merge inputs. Read, never edit. Manifest: `upstream/README.md` | new 2026-11-28 |
| `CLAUDE.md`, `CLAUDE-reference.md`, `CLAUDE-log.md` | Hub, this file, log | new 2026-11-28 |

`desktop.ini` at the top is Adam's; leave it alone.

## 2. The three inputs

### 2a. Qualcite 0.6.2 (this folder, last changed 2026-11-16)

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
| `build_site.py` | 1.8.0 | not present | **fork** with cohort filters and Cohorts page | AnonTranscripts fork; skill has not received the cohort work |
| `media_sync.py` | 1.0.1, inside SKILL.md | not present | 1.0.1 as a file | compare text before trusting |
| `auto_code.py` | 1.0.0, inside SKILL.md | not present | 1.0.0 as a file | compare text before trusting |

The merged app must hold **one** copy of each. Since 0.8.0 that is true of the three scripts in `app/pipeline/`; the remaining rows arrive in Phases 5 to 7 (`app/pipeline/README.md`). The AnonTranscripts copies remain the reference for GenIFER's cohort logic only.

## 4. The lock, as Qualcite will keep it

Full statement: `docs/DESIGN.md`. In brief:

- **Project root** (the research folder): anonymised material only. The only folder an AI session is given, and safe to connect whole.
- **Locked store** (on OneDrive at `<OneDrive root>\Qualcite-locked\<project>`, outside the project root, never inside it or containing it; path recorded in Qualcite's machine-specific config): raw Zoom `.vtt`, recordings, `Anonymisation_Table.xlsx` (the audit key, and the only identifiable artefact Qualcite itself produces), the review workbook, audit logs, backups of the table.
- **The site:** its pages are in the project root and hold anonymised text and neutral media ids. Recordings are served by Qualcite's local server from the locked store, so playback is identifiable in use and local only.
- Only numbers-only records cross back from the locked store.
- Anonymised is not unidentifiable: occupations, circumstances and stories remain, and a small cohort can make a participant recognisable.
- GenIFER differs: its `Data_locked` and `Data_anonymised` are siblings inside the project folder, and its site is identifiable. Do not take GenIFER's layout as the model.

## 5. Conventions carried forward

- Plain-language interface and Help written for a researcher, not a developer.
- Search stays in line with PDFSearch (`D:\Users\adam\Utilities\pdfSearch`): same query language and page design.
- Every decision element has an i button; Help is updated in the same change as the feature.
- Every write endpoint requires a header check and a localhost `Host`; the AnonTranscripts UI adds a per-start key. Keep the stronger of the two.
- Bump `VERSION`, note the change in `docs/CHANGELOG.md`, update the Files list in `README.md` when a file is added or moved.
- Test before hand-over on a synthetic project with a headless browser, and say plainly what was and was not tested.
- Personal scripts and utilities live on D:, not C:.
