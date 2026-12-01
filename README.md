# Qualcite

A local qualitative research app. It takes the transcript files Zoom gives you, replaces the names in them, and gives you anonymised transcripts to read, play against their recordings, code by hand, search, and hand to an AI for a first pass at coding. It runs on this computer only, makes no network connections, and shows anonymised text only.

Version 0.17.1. Needs Python 3.8 or later. Two add-ons are installed once with `tools\Install-pipeline-requirements.cmd`: `openpyxl`, which the Prepare steps need, and `lxml`, which checks each `.qdpx` file against the REFI-QDA standard (without it the file is still written, and reported as not validated).

## Start

Double-click `Qualcite.cmd`. A blue window opens and stays open while Qualcite runs; your browser opens at http://localhost:8791. Close the window to stop. If another program is already using that port, Qualcite takes the next free one and says so in its window. The Help page inside the app covers every page in plain language.

## Where things are kept

Every project has two places, and neither is inside the other.

- **The project folder** holds anonymised material only: the anonymised transcripts (`anonymised/`), the text that is read and coded and the tidying work (`work/`), the project's `.qdpx` file (`qdpx/`), the AI export (`ai_export/`), the site's pages (`site/`), numbers-only records of each run (`records/`), backups (`backups/`), and one project file, `qualcite-project.json`, with the groups, sources, codebook and codings. Keep it with the study, not in this program folder.
- **The locked store** holds everything identifiable: the raw Zoom `.vtt` files (`raw/`), the recordings (`recordings/`), `Anonymisation_Table.xlsx` (the audit key), the review workbook, and the audit records (`audit/`, including the record of each second-look suggestion and what was decided). Qualcite makes it in the OneDrive folder at `Qualcite-locked\<project>`. A local disk is not accepted.
- Qualcite refuses any arrangement in which one place is inside the other, and stops if a raw transcript, a recording or an anonymisation workbook is found in the project folder.
- Where a project's locked store is on this computer is recorded in `config/projects.json` here, never in the project. On a second computer the project opens for reading, coding, search and AI coding; Prepare and playback wait until the locked store is confirmed on the Settings page.

**What must never be connected to an AI:** the OneDrive folder, a drive letter that stands for it (such as `O:`), or `Qualcite-locked`. An AI is given the project folder and nothing else.

Projects made by Qualcite 0.6.2 or earlier are not opened and are left untouched. A study is brought forward by starting a new project from its raw Zoom transcripts; an existing Anonymisation Table can be reused.

## Preparing transcripts

The **Prepare** page runs six steps: put the Zoom files in the locked store; find the names and build the Anonymisation Table from your decisions in Excel; anonymise; an optional second look by Claude; optional tidying of the wording by Claude; build into the project. Anonymised transcripts are named from the table, `<Group>_<Pseudonym>_anon.vtt`, never after the Zoom file. Participant groups are the project's own, are optional, and are never assumed.

After any change upstream, run the last step again: a changed transcript's text is replaced, its coding is carried across to the new wording, the old text is kept in `backups/texts/`, and coding that cannot be placed is listed in `backups/`.

## Coding, search, AI coding, export

- **Coding by hand:** open a source, select text, click a code. Click a highlighted passage to see its codes, add a note or remove one.
- **Search** follows PDFSearch's query language (AND, OR, NOT, phrases, `prefix*`, `w/N`, `pre/N`, parentheses; stemming or exact). The unit is the turn.
- **AI coding:** write the AI export, have Claude code it with the project folder connected, import the codings. They are recorded under "Claude (auto)".
- **Handing over to an AI:** the **Hand-over** page shows what is waiting for an AI (a second look at the anonymised text, tidying, coding), in counts and anonymised names, and two ways of handing it over. *With Claude:* make the job ready, connect the project folder, paste the sentence the page gives; Claude follows instructions Qualcite wrote into the folder. Its second look returns as a file whose suggestions are accepted or rejected row by row in step 4 of Prepare; each decision is recorded, with its phrase, in the locked store (`audit/second_look.csv`). *By copy and paste* (the University's Spark, or another AI that cannot be given a folder): for tidying and coding, Qualcite prepares each piece to paste and checks each reply pasted back, with the checks Claude's work passes. The name Claude's codings are recorded under ("Claude (auto)" unless changed), the name of the copy-and-paste AI, and an optional web address for a link to it are settings of the project. Qualcite itself never contacts an AI.
- **The `.qdpx` file:** Qualcite keeps one REFI-QDA file, `qdpx/<project name>.qdpx`, for NVivo, ATLAS.ti or MAXQDA: the anonymised text, the codebook, the codings and a Set for each participant group. It is rewritten a moment after any change of substance, checked against the REFI-QDA schema, and keeps the same identities from one writing to the next. The Export page shows when it was last written and whether it validated, and downloads the same file.
- **Bringing work back:** a `.qdpx` exported from another program is read for its codebook and codings only, onto interviews already in the project whose text is identical. Check first, then Import; the project file is backed up before anything changes. No interview and no text is ever taken from a file, a code the project already has keeps Qualcite's version, and nothing is removed.
- **Recordings** are played by the local server from the locked store, by source id. Pages hold no path and no file name. The text is anonymised; the recording is not.

## The site

The **Site** page builds a set of read-only pages of the project into its `site` folder, for reading and presenting: Overview, Sources, Codebook, a page for each interview with its coded passages highlighted, a page for each code with every passage coded there, Search, Ethics and About, and, where the project has participant groups, group filters and a Groups page that sets each code against each group.

- **Built when asked,** from the project as it is at that moment, and replaced whole: the new site is written elsewhere and moved into place. Everything in `site` is replaced each time. The Site page, and every page of the site, says when the project has changed since.
- **Opened through Qualcite** (Open the site), each interview plays against its recording: click a timestamp to play from there. Qualcite serves the pages at `http://localhost:8791/site/<project>/` to a browser it has let in, and finds each recording in the locked store by the interview's id.
- **Opened from its folder** (`site\index.html`), the site can be read and searched but is silent, and says why.
- **No path in the site.** The pages hold anonymised text and, on an interview's page, the interview's id: no recording, no file name, no folder, no key.
- **Local only.** The text is anonymised; the recordings are not, and a real name spoken aloud will be heard. There is no shareable edition, no password gate and no deployment.
- The words of the Ethics and About pages are the researcher's, edited on the Site page from a neutral template and kept in the project file.

## Command line

One entry point: `python app\qualcite.py --help`. Commands: `serve`, `new`, `open`, `confirm-locked`, `status`, `scan`, `build`, `check`, `add`, `apply`, `tidy-prepare`, `tidy-check`, `sources`, `handover`, `ai-export`, `ai-import`, `export-qdpx`, `import-qdpx`, `build-site`. What they print about a project is counts only.

## Files

- `Qualcite.cmd`: the launcher. The only thing here you need to double-click.
- `app/qualcite.py`: the one entry point, the web server and the command line.
- `app/model.py`: the two places and the checks that keep them apart, the project file, the machine file, and the Prepare steps run between the two places.
- `app/text.py` (turns; carrying positions to a newer wording), `app/search.py` (the query language), `app/study.py` (codebook, codings and the views the pages show), `app/sources.py` (each source's text; tidying; carrying codings across), `app/media.py` (recordings by source id), `app/exchange.py` (AI coding: export and import), `app/handover.py` (what is waiting for an AI; the instructions an AI is given; the second look as a file), `app/paste.py` (the copy-and-paste route: tidying and coding), `app/qdpx.py` (the `.qdpx` file: the one writer, and the narrow reading back), `app/sitebuild.py` (the site: its pages, built from the same picture of the project the `.qdpx` is written from).
- `app/sitekit/`: what every built site carries: its styles (`style.css`), its own script with the player (`site.js`), the group filter (`group.js`) and the search (`search/`).
- `app/ui/`: the interface (`index.html`, `app.js`, `app.css`, `icon.svg`) and the Help page (`help.html`).
- `app/pipeline/`: the scripts that find names, build the table, anonymise and build turns (`anon_table.py`, `anonymise_vtt.py`, `nvivo_build.py`), the check of a `.qdpx` against the standard (`qdpx_validate.py`, with `schema/Project.xsd`), their reference notes and `README.md`.
- `config/`: `projects.json`, the projects opened on this computer and where each locked store is. Not shared and not version-controlled. `config/archive/` holds a list left by an earlier version, if there was one.
- `images/`: the icon.
- `tools/`: `Install-pipeline-requirements.cmd` (one-off install of `openpyxl` and `lxml`), `Create-desktop-shortcut.cmd`, `Check-on-Windows.cmd` with `check_on_windows.py` (runs the checks on this computer and prints five facts), and `make_synthetic_study.py` (builds the invented study Qualcite is tested on, in `scratch/synthetic`).
- `tests/`: `python -B -m unittest discover -s tests` runs the checks on the invented study; `python -B tests/browser_check.py` drives the interface and a built site in a headless browser (needs Playwright and Chrome).
- `docs/`: `CHANGELOG.md`, `DESIGN.md`, `ROADMAP.md`.
