# Qualcite: changes

- 0.6.2: on the Prepare page each step folds away when its heading is clicked, and steps 2 to 5 have a Skip box. Skipping step 3 takes the transcripts in the step 1 folder as already anonymised (anonymised only, no identifiable version). From the command line: `prep <project> status --skip 2,3` (`--skip none` clears).
- 0.6.1: the program folder is tidied. Code is in `app/`, the list of projects in `config/`, the icon in `images/`, the two set-up helpers in `tools/`, and this list in `docs/`. `Qualcite.cmd` stays at the top. Nothing changes inside projects.
- 0.6.0: Prepare page. The whole route from Zoom `.vtt` files to a project (find names, build the anonymisation table, anonymise, optional review and tidying by Claude, build both versions) now runs inside Qualcite. Word transcripts for NVivo are optional and go to `NVivo-formatted-transcripts`, which Qualcite does not read.
- 0.5.1: app icon and Desktop shortcut; the server window is Qualcite blue.
- 0.5.0: Help page (top right) with plain-language documentation; an info button on every element of the Import / export page.
- 0.4.0: search rebuilt in the form of PDFSearch. The same query language (AND / OR / NOT, phrases, prefix*, w/N, pre/N, parentheses, stemming or exact), the same page: filters, examples, recent searches, results folded by source, search within results, CSV export, a context pane and arrow-key navigation. The unit is the turn.
- 0.3.0: works with the v2 anonymise-first pipeline. Add a study folder; re-import replaces a transcript and carries its coding across; alignment between the two versions no longer depends on identical wording; consecutive rows by one speaker are shown as one turn.
- 0.2.0: folder and file picker. Every path box has a Browse button; pasting a path still works.
- 0.1.0: first version.
