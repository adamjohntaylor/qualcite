# Qualcite

A local qualitative research app. It takes the transcript files Zoom gives you, replaces the names in them, and gives you anonymised transcripts to read, play against their recordings, code by hand, search, and hand to an AI for a first pass at coding. It runs on this computer only and connects to nothing outside it. Since 2.9.0 it can speak to a language model running on this same computer, once you set that up on the Settings page; no step of the workflow uses the model yet (version 3 is being built: `docs/DESIGN.md` section 16).

Version 2.9.0. Needs Python 3.8 or later. Two add-ons are installed once with `tools\Install-pipeline-requirements.cmd`: `openpyxl`, which steps 1 to 3 need, and `lxml`, which checks each `.qdpx` file against the REFI-QDA standard (without it the file is still written, and reported as not validated).

## Start

Double-click `Qualcite.cmd`. A blue window opens and stays open while Qualcite runs; your browser opens at http://localhost:8791. Close the window to stop. If another program is already using that port, Qualcite takes the next free one and says so in its window. The Help page inside the app covers every page in plain language.

## Where things are kept

Every project has two places, and neither is inside the other.

- **The project folder** holds anonymised material only: the anonymised transcripts (`anonymised/`), the text that is read and coded and the tidying work (`work/`), the project's `.qdpx` file (`qdpx/`), the AI export (`ai_export/`), the site's pages (`site/`), numbers-only records of each run (`records/`), backups (`backups/`), and one project file, `qualcite-project.json`, with the groups, sources, codebook and codings. Keep it with the study, not in this program folder.
- **The locked store** holds everything identifiable: new Zoom downloads waiting to be sorted (`inbox/`; *Sort the inbox* files each by its kind), the raw Zoom `.vtt` transcripts (`raw/`), the video recordings (`recordings/`), Zoom's audio-only files (`audio/`) and chat files (`chat/`), both kept for later use, `Anonymisation_Table.xlsx` (the audit key), the review workbook, and the audit records (`audit/`, including the record of each second-look suggestion and what was decided). Qualcite makes it in the OneDrive folder at `Qualcite-locked\<project>`. A local disk is not accepted.
- Qualcite refuses any arrangement in which one place is inside the other, and stops if a raw transcript, a recording or an anonymisation workbook is found in the project folder.
- Where a project's locked store is on this computer is recorded in `config/projects.json` here, never in the project. On a second computer steps 4 and 6 work at once (the site, step 5, needs the locked store); steps 1 to 3, deciding a second-look suggestion, and playback on the site wait until the locked store is confirmed on the Settings page.

**What must never be connected to an AI:** the OneDrive folder, a drive letter that stands for it (such as `O:`), or `Qualcite-locked`. An AI is given the project folder and nothing else.

Projects made by Qualcite 0.6.2 or earlier are not opened and are left untouched. A study is brought forward by starting a new project from its raw Zoom transcripts; an existing Anonymisation Table can be reused.

## The workflow

Qualcite is the tool that makes an anonymised, coded project, its `.qdpx` file and its site. It does not present them. A project has one working page, **Workflow**, with six steps in three zones, and each thing is done in one place. The line at the top of the page says what most needs doing now.

*Your computer, real names, no AI*

1. **Scan.** Find the names: Qualcite writes a review workbook of every speaker and likely identifier, which you fill in in Excel. Since 2.9.1, if a language model is set up on this computer, *Add what the model on this computer finds* has it read the raw transcripts for what a scan cannot see and for mishearings of names already known. Nothing leaves the computer.
2. **Build.** Your decisions go into the Anonymisation Table. Everything that adds a row is here: the workbook, a row of your own, and the suggestions of the model on this computer (step 1) and of a second look (4a), in one list, accepted or rejected one by one or together. Rows the model put into the table itself (mishearings of names the table holds) are listed here for review.
3. **Apply.** The table is applied to every transcript, and the anonymised copies are written into the project folder. Read them yourself before anything goes to an AI.

*The lock: from here on, anonymised text only*

4. **Hand over.** Four jobs in order: (a) a second look at the anonymised text, (b) tidying the wording, (c) building into the project, (d) a first pass at coding. For each job an AI can do, one switch says how it is done: with Claude (given the project folder and one sentence), by copy and paste (for an AI such as Spark), or with no AI. Qualcite itself never contacts an AI.

*Your computer: what the project gives you*

5. **Site.** Builds the site, with the real wording put back, into the locked store, and opens it.
6. **NVivo file.** One `.qdpx` (REFI-QDA) file in the project's `qdpx` folder, rewritten a moment after any change of substance and checked against the schema; and the narrow way back for codes and codings made in NVivo, onto interviews whose text is unchanged.

Step by step this follows the AnonTranscripts routines it replaces (1 Scan, 2 Build, 3 Apply, 4 Hand-over, 5 the site, 6 the NVivo file).

## The site

The site is separate from Qualcite, with a program of its own. **Since version 2 (1.9.x on the way to 2.0.0; `docs/DESIGN.md` section 15) it shows the interviews as they were spoken, with real names,** in the look of the site AnonTranscripts built, and is written in one place only: the folder `web` in the project's locked store. The real wording is put back at step 5, on the researcher's computer, from a record step 3 keeps in the locked store (`restore`); no AI takes part, and the project folder still holds anonymised text only. On a computer that does not know the locked store there is no site.

- **Built when asked,** from the project as it is at that moment, and replaced whole. Everything in its folder is Qualcite's to replace.
- **Opened with `Open-site.cmd`** in its folder (or *Open the site* in step 5, which does the same), the site's own program starts in a window of its own, on `localhost:8792`. Qualcite need not be running. The pages then show the project as it is now, each interview plays against its recording, and passages are coded by hand: select words, click a code. The codebook is kept on its Codebook page. Each change is written into the project file, and the `.qdpx` follows.
- **A turn can be corrected against its recording** (1.9.1): *Correct* under a turn's speaker opens its words in a box. What is typed is kept in the locked store (`edits`) and shown at once; the anonymised project receives the turn only as step 3's own routine anonymises it. A capitalised word the table does not hold, and the interview does not already have, holds the correction back, and step 2 lists the word for a decision: replace, keep, or ignore the correction. Codings in the turn are placed again by their words; one that cannot be placed is named on the page and listed in `backups`. *Back to the wording before any correction* undoes it. Step 4c keeps corrections (`work/edits`, anonymised), and sets one aside, counted, where the transcript has changed under it.
- **Opened from `index.html`,** the pages are as last built: readable and searchable, silent, and not codable.
- **No path in the site.** An interview's page holds the interview's id: no recording, no file name, no folder, no key. The folder says which project it was built for, by id; where the project folder and the locked store are is read from this computer's `config/projects.json`.
- **Coding is kept anonymised.** A passage is selected in the real wording and stored in the project as positions in the anonymised text (`app/restore.py`, `Map`); only the positions and the code cross to the project folder.
- **Real names, in the text and in the recordings.** The site is for the research team on the researcher's computer. It is not to be published or shared, and nothing from it is to be pasted into, or shown to, an AI.
- The words of the Ethics and About pages are the researcher's, edited in step 5 from a neutral template and kept in the project file.

## Command line

One entry point: `python app\qualcite.py --help`. Commands: `serve`, `new`, `open`, `confirm-locked`, `status`, `scan`, `build`, `check`, `add`, `apply`, `run`, `look`, `tidy-prepare`, `tidy-check`, `sources`, `handover`, `ai-export`, `ai-import`, `export-qdpx`, `import-qdpx`, `build-site`, `model` (the language model on this computer: `--setup`, and how things stand), `draft` (that model reads the raw transcripts and adds to the scan), `tidy` (that model tidies the wording of every raw transcript, a piece at a time, into the locked store; since 2.9.13), `twin` (since 2.9.14: makes each interview's anonymised twin from its tidied wording and builds the project's text from the twins). A built site is opened with `python app\siteserve.py <site folder> --open`. What they print about a project is counts only.

## Files

- `Qualcite.cmd`: the launcher. The only thing here you need to double-click.
- `app/qualcite.py`: the workflow's entry point, its web server and the command line.
- `app/siteserve.py`: a built site's own program: shows the project as it is now in its real wording, plays the recordings, takes coding. Started by `Open-site.cmd` in a site's folder.
- `app/restore.py`: puts back what step 3 replaced, from the locked store's record, and maps positions between the anonymised and the restored wording. `app/edits.py`: a turn corrected on the site: kept as typed in the locked store, taken to the project through the table by step 3's own function, held where it brings in a word the table does not know.
- `app/model.py`: the two places and the checks that keep them apart, the project file, the machine file, and steps 1 to 3 run between the two places. Also where a project's site is written on this computer.
- `app/unattended.py`: the run, from a settled table to a built site (mishearings, step 3, tidying, twins, the project, the `.qdpx`, the site), its report and its record in the locked store (`run`). `app/modelserver.py`: starts llama.cpp's server for a run with the words that keep it shut in, starts it again if it falls over, and stops only what it started.
- `app/secondlook.py`: the second look at the anonymised twins by the model on this computer, before an export for outside coding: Qualcite's own replacements taken off, the rest to step 2's list; the export waits for it.
- `app/nvivo.py`: the identifiable NVivo file with synchronised recordings, written into the locked store (step 6).
- `app/localmodel.py`: the language model on this computer: the only module that makes an outgoing connection, and only to a model server on this same computer, with a key. `app/tidy.py`: the named checks every answer of that model is put to before any of it is kept, and the placeholders that hide the table's wordings from it (`hide`, `show`). `app/tidying.py` (since 2.9.13): the wording tidied by that model, a piece at a time, each answer kept only where every check passes, into the locked store (`tidied`). `app/twin.py` (since 2.9.14): the anonymised twin of each interview, made from its tidied wording by step 3's own function, with the exact list of what was replaced kept in the locked store (`twin`); `app/restore.py` puts the real wording back from that list. `app/draft.py`: the table drafted by that model (what it finds in the raw transcripts, tied together and given replacements by code; mishearings of names the table holds). `app/prompts/`: the model's working prompts, a text file for each version.
- `app/text.py` (turns; carrying positions to a newer wording), `app/search.py` (the query language; kept, and no longer used by a page: the site has its own search), `app/study.py` (codebook, codings and the views the pages show), `app/sources.py` (each source's text; tidying; carrying codings across), `app/media.py` (recordings by source id), `app/exchange.py` (AI coding: export and import), `app/handover.py` (what is waiting for an AI; the instructions an AI is given; the second look as a file), `app/paste.py` (the copy-and-paste route: tidying and coding), `app/qdpx.py` (the `.qdpx` file: the one writer, and the narrow reading back), `app/sitebuild.py` (the site: its pages, built from the same picture of the project the `.qdpx` is written from).
- `app/sitekit/`: what every built site carries: its styles (`style.css`), its own script with the player (`site.js`), coding (`code.js`), the group filter (`group.js`) and the search (`search/`).
- `app/ui/`: the interface (`index.html`, `app.js`, `app.css`, `icon.svg`) and the Help page (`help.html`).
- `app/pipeline/`: the scripts that find names, build the table, anonymise and build turns (`anon_table.py`, `anonymise_vtt.py`, `nvivo_build.py`), the check of a `.qdpx` against the standard (`qdpx_validate.py`, with `schema/Project.xsd`), their reference notes and `README.md`.
- `config/`: `projects.json`, the projects opened on this computer and where each locked store is; `model.json` and `model-key.txt`, where the model server is and the key Qualcite sends it. Not shared and not version-controlled. `config/archive/` holds a list left by an earlier version, if there was one.
- `images/`: the icon.
- `tools/`: `Install-pipeline-requirements.cmd` (one-off install of `openpyxl` and `lxml`), `Create-desktop-shortcut.cmd`, `Check-on-Windows.cmd` with `check_on_windows.py` (runs the checks on this computer and prints five facts), `measure_run.py` (tries the unattended run and the second look with the real model on the invented study), and `make_synthetic_study.py` (builds the invented study Qualcite is tested on, in `scratch/synthetic`), and `phase0_model_test.py` (version 3, Phase 0: measures a language model running on this computer, on the invented study; `docs/PHASE-0.md`), and `measure_draft.py` (version 3, step 2: measures that model's drafting of the table on the invented study with its two harder interviews).
- `tests/`: `python -B -m unittest discover -s tests` runs the checks on the invented study; `python -B tests/browser_check.py` drives the interface and a built site in a headless browser (needs Playwright and Chrome).
- `docs/`: `CHANGELOG.md`, `DESIGN.md`, `ROADMAP.md`.
