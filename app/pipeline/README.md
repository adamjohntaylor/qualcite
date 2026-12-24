# app/pipeline: the anonymisation pipeline

This folder holds the scripts that take raw Zoom `.vtt` transcripts to anonymised text by way of the
Anonymisation Table, and the check of a `.qdpx` file against the REFI-QDA schema. It is written for
a technical reader. A researcher does not run these scripts directly: Qualcite runs them from the
Workflow page and from its own command line (`app\qualcite.py scan`, `build`, `check`, `codes`,
`codes-undo`, `add`, `apply`, `run`).

No script here uses an AI or makes a network connection. The language model on the researcher's own
computer is used elsewhere (`app/draft.py`, `app/tidying.py`, `app/secondlook.py`), and what it
finds reaches the table through `anon_table.py add` and `add-many`.

This folder is also the only place in Qualcite that needs Python packages. Everything else in the
program uses the standard library.

## What is here

| File | Version | What it does | Packages |
|---|---|---|---|
| `anon_table.py` | 2.9.5 | Builds and keeps the Anonymisation Table (`Anonymisation_Table.xlsx`) and the review workbook (`Anonymisation_Review.xlsx`) from the raw transcripts | `openpyxl`; `spaCy` optional and not used by Qualcite |
| `anonymise_vtt.py` | takes its number from `anon_table.py` | Applies the table to the raw transcripts: writes the anonymised `.vtt` files, the audit, and the records the later steps read | `openpyxl`, through `anon_table.py` |
| `nvivo_build.py` | 2.1.0 | Reads an anonymised `.vtt` into numbered cues and checks speaker turns built from them | none |
| `qdpx_validate.py` | | Checks the `project.qde` inside a `.qdpx` against `schema/Project.xsd` | `lxml` |
| `schema/Project.xsd` | QDA-XML 1.0, 18 March 2019 | The REFI-QDA project schema, unchanged, under its MIT licence | |
| `references/` | | Four notes on what to replace in a transcript and how replacements are written. Reading matter for the researcher; no script reads them | |

## Packages

Two: `openpyxl` (the table and the review workbook) and `lxml` (`qdpx_validate.py` only).
`Setup.cmd` installs both. `tools\Install-pipeline-requirements.cmd` installs them by themselves:

    py -3 -m pip install openpyxl lxml

Without `openpyxl`, steps 2 to 4 of the Workflow page cannot run. Without `lxml` nothing fails: a
`.qdpx` is still written, and it is reported as *not validated*.

## Where the files are in a Qualcite project

The scripts take every path as an argument. Qualcite passes these (`app/model.py`, `Prepare`):

| What | Where | Identifiable |
|---|---|---|
| Raw Zoom transcripts | `<locked store>\raw\*.vtt` | yes |
| The Anonymisation Table | `<locked store>\Anonymisation_Table.xlsx` | yes |
| The review workbook | `<locked store>\Anonymisation_Review.xlsx` | yes |
| Backups of the table | `<locked store>\backups\` | yes |
| The audit and the manifest | `<locked store>\audit\` | yes |
| The record of every substitution | `<locked store>\restore\` | yes |
| The normalised transcripts | `<locked store>\normalised\` | yes |
| The anonymised transcripts | `<project>\anonymised\*_anon.vtt` | no |
| The record of each anonymised transcript | `<project>\records\sources.json` | no |
| The candidates for a second look | `<project>\work\review\candidates.md` | no |

The locked store is outside the project folder. The project folder holds anonymised material only.

## `anon_table.py`

    anon_table.py scan  <vtt_folder> [--table T] [--review R] [--ner] [--groups A,B]
    anon_table.py build [--table T] [--review R] [--groups A,B]
    anon_table.py check [--table T]
    anon_table.py add   --sheet S --term X --substitution Y [--form F] [--table T]
                        [--normal N] [--source S] [--only "file#cue; ..."] [--note TEXT] [--reviewed]
    anon_table.py add-many --table T --rows FILE
    anon_table.py codes --table T [--groups A,B] [--undo]
    anon_table.py review --sheet S --term X [--table T]     (or --all)
    anon_table.py remove --sheet S --term X [--table T]

| Command | Reads | Writes | Notes |
|---|---|---|---|
| `scan` | every `.vtt` in the folder; the table, if there is one; an earlier review workbook | the review workbook | Lists every speaker label, and every candidate identifier not already in the table: capitalised names, e-mail addresses, web addresses, phone numbers, dates, user-name forms, and near-misspellings of names already in the table. Decisions made in an earlier review workbook are kept, so a second scan adds only what is new. `--ner` adds named entities found by spaCy where it is installed; Qualcite does not pass it. |
| `build` | the review workbook | the table (made if it is not there) | Copies the researcher's decisions into the table. A row already in the table is never changed. Gives each participant with no code the code of their group and the next number. Fills in the interview date from the date in the transcript's file name. |
| `check` | the table | `audit\table_check.md` | Reports a wording with two substitutions, a shared first name, one pseudonym or code that stands for two people, a substitution that is itself a real name in the table, and a normal form whose own row has a different substitution. |
| `add` | the table | the table | Adds one row. Refuses a second, different substitution for a wording the table already holds. |
| `add-many` | the table; a JSON file of rows | the table | Adds each row exactly as `add` does, with one backup for the whole list. |
| `codes` | the table | the table | Brings the Participants sheet into line with participant codes; `--undo` puts back the newest backup made before any code was given. See `docs/HOWTO-participant-codes.md`. |
| `review` | the table | the table | Marks a row the local model made as reviewed by the researcher. |
| `remove` | the table | the table | Takes a row the local model made out of the table. |

Every command that changes the table keeps a dated copy first, in `backups` beside the table. After
`build`, `add`, `add-many` and `codes`, every sheet is sorted alphabetically (Participants by real
name). The sorted table replaces the table only if it reads exactly as before: the same entries, the
same winner of every conflict.

### The table's sheets

| Sheet | Columns |
|---|---|
| Researchers | Name in transcripts, Form, Canonical name, Anonymised code |
| Participants | Participant code, Canonical real name, Real-name variants in transcripts (separated by `;`), Pseudonym (first name), Interview date, and Group where the project has groups |
| Any other sheet (Third parties, Organisations, Places, Dates, Contacts, Other identifiers, or one the researcher adds) | Name in transcripts, Form, Substitution; and, where a row has them, Normal form, Source, Reviewed, Only at, Notes |
| Retained verbatim | Name, Rationale. A sheet with no substitution column protects its terms: they are never changed |
| Summary | Ignored |

The header row is found automatically; title rows above it are ignored.

- **Participant codes.** The Participants sheet keeps its older heading, *Pseudonym (first name)*,
  but what stands there is the participant's code: the code of their group and a number (`P1`,
  `SL2`), or `P` and a number in a project with no groups. A value the researcher typed is used as
  it stands. A number once given is never given again or changed.
- **Groups.** No participant group is built in. The project's group codes are passed with
  `--groups`. Only then does the review workbook have a Group column with a drop-down of those
  codes, and the Participants sheet a Group column. A blank cell stays blank and is counted. A table
  from elsewhere that has a Cohort column is read as if the column were Group, and a code in it
  counts only if the project defines it.
- **Normal form.** The correct form of the name or term that a row's wording stands for. Rows that
  share one are one person or thing. A normal form is itself a wording of its row. A row with a
  normal form and no substitution replaces nothing: it records a mishearing of a term that is kept.
- **Source.** Where the row came from: `scan`, `local model` or `researcher`.
- **Reviewed.** For a row the local model made: `yes` once the researcher has looked at it.
- **Only at.** `file#cue; file#cue`: the row is applied at those cues of those raw transcripts and
  nowhere else. It is for a wording that is also an ordinary word or name.

## `anonymise_vtt.py`

    anonymise_vtt.py <vtt_folder> [--table T] [--out DIR] [--audit DIR] [--pattern GLOB]
                     [--groups A,B] [--name-by-pseudonym] [--sources-out FILE] [--candidates FILE]
                     [--restore DIR] [--normalised DIR]

For every `.vtt` in the folder (not in folders inside it; `*_anon.vtt` skipped) it writes
`<out>/<name>_anon.vtt`: the same cues with the same times, with the speaker labels and the text
anonymised from the table. It exits with code 2 when no transcript was written.

### How a wording is matched

- One pass, longest wording first. A replacement is never replaced again.
- Whole words only. A possessive matches: `Dana's` becomes `P3's`.
- A wording that starts with a capital must match that capital (`Cross` does not catch `cross`); the
  rest is matched in any case. A wording in lower case, and a first name derived from a canonical
  name, match in any case.
- A leading *The* in a wording is optional in the text.
- The interviewee is found from a code in the file name, or from the speaker labels. Their own name
  forms take precedence.
- A first name shared by a researcher and the interviewee is decided by who says it. Each such
  decision is marked as ambiguous in the audit.
- A speaker label the table does not cover stops that file being written, since it is probably a
  real name. Labels such as `Speaker 1` pass through.
- A row with cues in *Only at* is applied at those cues and nowhere else.

**Limit:** matching works within one cue. A name Zoom split across two cues is matched word by word
only if the table holds the single words. The script lists capitalised words that are not
replacements, for the researcher to look at, because of this.

### What it writes

| Output | Option | Identifiable | Holds |
|---|---|---|---|
| `<out>/<name>_anon.vtt` | `--out` | no | The anonymised transcript. Whatever already has that name is removed first, so a link placed there is replaced and never written through. |
| `<audit>/<name>_audit.md` | `--audit` | yes | Every substitution with its time, the speaker map, ambiguous decisions, possible leftovers. |
| `<audit>/manifest.json` | `--audit` | yes | Which raw file made which output. |
| the candidates file | `--candidates` | no | Capitalised words in the anonymised text that are not replacements. |
| the sources record | `--sources-out` | no | For each output: its participant's group and code, the number of cues, and the name it had before if it was renamed. No real name and no raw file name. |
| `<restore>/<output name>.json` | `--restore` | yes | Every substitution, cue by cue: the cue's start, its speaker label as Zoom gave it, where each substitution sits, what was found and what was written. `app/restore.py` reads it to put the spoken wording back for the site. |
| `<normalised>/<name>_norm.vtt` | `--normalised` | yes | The raw transcript with each wording of the table set to its normal form and nothing else changed. It is the wording the local model tidies. |

`--name-by-pseudonym` names each output from the table and not from the raw file: the participant's
code (`P3_anon.vtt`), or `<Group>_<name>_anon.vtt` where the value is not a code of that group, or
`Interview_anon.vtt` where the interviewee is not identified; `_2`, `_3` are added for a
participant's later interviews. A raw file name carries the date and time of the interview, so it
does not belong on the anonymised side. A transcript keeps its name from run to run. If its
participant's group or code changes, the output is renamed and the old file removed.

`--restore` and `--normalised` change nothing in the anonymised output. Each refuses a folder that
is the folder of anonymised transcripts or inside it.

### Functions other modules call

- `anonymise_cues` takes cues already read and anonymises them. `anonymise_file` reads a file and
  calls it. `app/twin.py` and `app/edits.py` call the same function, so a tidied interview and a
  turn corrected on the site are anonymised by exactly the rules above, not by a second
  implementation.
- `normalise_cues` finds a wording and chooses its row as `anonymise_cues` does, and writes the
  normal form. `app/tidying.py` calls it.

## `nvivo_build.py`

    nvivo_build.py prepare <anon.vtt|folder> [--work DIR] [--chunk-words 2000]
    nvivo_build.py check   <anon.vtt|folder> [--work DIR] [--mechanical]

Qualcite loads this script as a module and calls four of its functions (`app/sources.py`,
`app/tidy.py`): `read_vtt` (an anonymised `.vtt` as numbered cues), `mechanical_rows` (Zoom's own
speaker turns, split near 150 words, doubled words removed), `load_rows` and `validate` (every cue
covered, one speaker to a row, times ascending and unique, bracketed markers all kept, nothing large
dropped or added, no new capitalised words).

The two commands cut an anonymised transcript into pieces for tidying and check the rows written for
them. Nothing in Qualcite runs them now: the wording is tidied by the local model
(`app/tidying.py`). They remain for a project that still holds rows made that way.

The script reads anonymised transcripts only, writes nothing outside `--work`, and uses the standard
library only. Its name is historical: it writes no NVivo file.

## `qdpx_validate.py`

    qdpx_validate.py <file.qdpx>

Validates `project.qde` against `schema/Project.xsd`. `app/qdpx.py` calls its `check()` on every
`.qdpx` Qualcite writes. It works on bytes in memory, with XML entities and network access turned
off, and reports at most 20 problems. What it prints names elements and attributes of the file's
structure, never a source's text. Without `lxml` it answers *not validated* and says why.

## What is not in this folder

Only what needs a package, or applies the table, is here. The rest of the program is beside it in
`app/`, on the standard library:

| Job | Module |
|---|---|
| Writing the `.qdpx` | `app/qdpx.py` |
| Building the site | `app/sitebuild.py`, with `app/sitekit/` |
| The NVivo file with recordings | `app/nvivo.py` |
| The export for an outside AI, and the import of its codings | `app/exchange.py`, `app/paste.py` |
| The local model: drafting the table, tidying, the optional check | `app/draft.py`, `app/tidying.py`, `app/secondlook.py`, through `app/localmodel.py` |

## Rules these scripts keep

- What a script prints holds counts, file paths and anonymised file names only: never transcript
  text or a name from a transcript. (`add` also prints the wording it was given.) Details that
  identify go to files in the locked store.
- No participant group is built in.
- Pure ASCII source.
- `tests/test_pipeline.py` checks these, with the invented study that
  `tools/make_synthetic_study.py` builds. After a change to a script here, raise `VERSION` in
  `anon_table.py`, record the change in `docs/CHANGELOG.md`, and run the whole suite:
  `python -B -m unittest discover -s tests`.

## What these scripts do not do

- They replace what the table holds and nothing else. A name the table does not hold stays in the
  text. The researcher's review of the table, and of the anonymised transcripts, is what catches it.
- They do not judge indirect identifiers: a role, a place and a date that together point to one
  person. See `references/anonymisation-principles.md`.
- They do not anonymise recordings. A recording is identifiable and stays in the locked store.

## Where to read more

- `references/`: what counts as an identifier, and how a replacement is written.
- `docs/DESIGN.md`: the design as a whole, the locked store and the project folder.
- `docs/HOWTO-participant-codes.md`, `docs/HOWTO-mishearings-rerun.md`: two jobs that touch the
  table.
- `app/prompts/README.md`: the prompts given to the local model.
