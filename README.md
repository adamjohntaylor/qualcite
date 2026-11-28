# Qualcite

A local qualitative coding app: transcripts, synced recordings, a codebook, manual coding, search, and AI coding that only ever reads anonymised text. It runs on this computer only and needs nothing but Python 3.8 or later.

## Start

Double-click `Qualcite.cmd`. A window opens and stays open while Qualcite runs; your browser opens at http://localhost:8791. Close the window to stop. If another program is already using that port, Qualcite takes the next free one and says so in its window.

## Projects

A project is a folder holding `project.json`, `anonymised/`, `identifiable/` and `backups/`. Keep it with the research data, not in this program folder. `config/projects.json` here lists the projects opened on this computer.

- Each source can have an anonymised text, an identifiable text, or both, plus a recording that stays where it is on disk.
- Coding is stored against the anonymised text. On the identifiable view it is placed by matching the two versions turn by turn, so the same coding shows in both.
- The switch at top right chooses which text is on screen. The bar turns amber in the identifiable view.

## Coding by hand

Open a source, select text, then click a code in the Codebook panel (or type a new code and press Add). Click a highlighted passage to see its codes, add a note or remove one. Clicking a code with nothing selected shows only that code's passages. Esc clears. Ctrl+Space plays or pauses the recording.

## AI coding

1. AI coding page: Write AI export. This creates `ai_export/` in the project with anonymised turns and the codebook.
2. In Claude, with the project folder connected, ask it to use the Qualcite skill to code the AI export. It writes `ai_export/codings.json`.
3. AI coding page: Import codings. They are recorded under "Claude (auto)".

The export never contains identifiable text, and Qualcite makes no network connections.

## Other tools

Import / export handles Word-table transcripts, .vtt, .txt, recordings, and REFI-QDA `.qdpx` in and out (anonymised text only). Every command is also available from the command line: `python app\qualcite.py --help`.

## Where the transcripts come from

The **Prepare** page runs the anonymise-first pipeline inside Qualcite: raw Zoom `.vtt` files, an anonymisation table built from your decisions in Excel, anonymised copies, optional review and tidying by Claude (anonymised text only), and finally both versions of each interview in the project.

- The anonymising and turn-building are done by the three scripts in `app/pipeline/` (`anon_table.py`, `anonymise_vtt.py`, `nvivo_build.py`). They began in the anonymise-transcripts and nvivo-transcript skills and are now Qualcite's own, the only copy it uses; `app/pipeline/README.md` records where each came from and what has changed. `app/pipeline/references/` holds the guidance for deciding what to replace.
- They need the Python packages `openpyxl` and (only for Word output) `python-docx`: run `tools\Install-pipeline-requirements.cmd` once. Qualcite itself still needs nothing but Python.
- Working files are in the project's `prep/` folder: `prep/_anonymisation/` (table, review workbook, audit; identifiable), `prep/anonymised/`, `prep/_nvivo_work/`.
- Qualcite builds its own text for both versions straight from the turns. Word transcripts are an optional extra written to `NVivo-formatted-transcripts/`; nothing reads them back.
- The two versions differ in more than names (one may be tidied, the other is raw speech), so Qualcite aligns them word by word, ignoring case and punctuation, between changes of speaker.
- After any change upstream, run step 6 again. A changed transcript replaces the old text, its coding is carried across, and the old text is kept in `backups/texts/`. Coding that cannot be placed is listed in `backups/lost-codings-*.json`.
- Transcripts prepared elsewhere still come in through Import / export.

## Files

- `Qualcite.cmd`: the launcher. The only thing here you need to double-click.
- `app/`: the program. `model.py` is the new project model (a project folder with anonymised material only, a locked store on OneDrive for everything identifiable, participant groups defined per project); the pages do not use it yet. `qualcite.py` is the server and all logic; `ui/` is the interface (`index.html`, `app.js`, `app.css`, `icon.svg`) and the Help page text (`help.html`); `pipeline/` holds the anonymising and turn-building scripts and their reference notes.
- `config/`: `projects.json`, the list of projects opened on this computer, and `machine.json`, where the new project model records each project's locked store on this computer. Neither is shared or version-controlled.
- `images/`: the icon (`Qualcite.ico`, `Qualcite-icon.png`).
- `tools/`: `Install-pipeline-requirements.cmd` (one-off install of `openpyxl` and `python-docx`), `Create-desktop-shortcut.cmd` (puts a Desktop shortcut with the icon on this computer) and `make_synthetic_study.py` (builds the invented study that Qualcite is tested on, in `scratch/synthetic`).
- `tests/`: checks run on the synthetic study and on start-up: `python -B -m unittest discover -s tests`.
- `docs/`: `CHANGELOG.md`, what changed in each version; `DESIGN.md` and `ROADMAP.md`, the design of the merged app and the plan for building it.
