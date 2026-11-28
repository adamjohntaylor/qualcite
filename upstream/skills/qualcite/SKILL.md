---
name: "qualcite"
description: "Work with Qualcite, Adam's local qualitative coding app: prepare transcripts from Zoom (review anonymisation, tidy wording), do AI thematic coding, set up projects, or extend the app. Use for 'Qualcite', 'review the anonymised transcripts', 'tidy the transcripts', 'code the AI export'."
---

# Qualcite

Qualcite is Adam's own local qualitative coding app. It is separate from, and does not depend on, the `qdpx-augment`, `qdpx-to-website`, `qdpx-media-sync` and `qdpx-auto-code` skills. It replaces that chain for local work: transcripts in two versions, synced recordings, a codebook, coding by hand, search, and AI coding.

This skill is the short guide to the app. The app's code is not in this skill.

## Where things are

- **Program:** `D:\Users\adam\Utilities\Qualcite` on Hannah. Since 0.6.1 the folder is laid out by kind, and new files go in the matching folder, never loose at the top:
  - top level: only `Qualcite.cmd` (the launcher), `README.md` and Adam's `desktop.ini` (leave it alone).
  - `app/`: the program. `app/qualcite.py` is the server and all logic (Python standard library only); `app/ui/index.html`, `app/ui/app.js`, `app/ui/app.css` are the interface (plain JavaScript, no build step), `app/ui/help.html` is the Help page text and `app/ui/icon.svg` the icon the pages use; `app/pipeline/` holds the anonymising and turn-building scripts and `app/pipeline/references/`.
  - `config/`: `projects.json`, the projects opened on that computer.
  - `images/`: `Qualcite.ico` and `Qualcite-icon.png`.
  - `tools/`: `Install-pipeline-requirements.cmd` and `Create-desktop-shortcut.cmd`.
  - `docs/`: `CHANGELOG.md`.

  Wherever this skill writes `qualcite.py`, `ui/...` or `pipeline/...`, the file is under `app/`: run commands as `python -B app/qualcite.py ...` from the program folder (`-B` keeps `__pycache__` out of it), and read the references at `app/pipeline/references/`.
- **Projects:** each is a folder kept with the research data, holding `project.json` (codebook, sources, codings), `anonymised/`, `identifiable/`, `backups/` and, after an export, `ai_export/`.
- **First project:** GenIFER PST interviews, at `O:\Research\GenIFER\Interview_Data\PSTs\Qualcite`.

Adam starts it by double-clicking `Qualcite.cmd`; it serves `http://localhost:8765` to this computer only. Claude cannot see his browser, and a server started in a remote shell is not reachable from his browser, so do not offer to launch it for him.

## How the two versions of a transcript work

Each source can hold an anonymised text, an identifiable text (real names), or both, and a recording that stays where it is on disk. Coding is stored once, against the anonymised text. For the identifiable view the app pairs the turns of the two versions on their timestamps, cuts both texts at each change of speaker, and aligns the words in between ignoring case and punctuation, so a coding made in either view appears in both. A boundary that falls inside a replaced name moves outward to take in the whole name.

## Where the transcripts come from

Since 0.6.0 the usual route is Qualcite's own **Prepare** page, which runs the anonymise-first pipeline inside the project (see 'Preparing transcripts' below). Transcripts prepared outside Qualcite by the `anonymise-transcripts` v2 and `nvivo-transcript` v2 skills still come in through Import / export. In a study folder that outside pipeline writes `nvivo/*_anon_NVivo.docx` (anonymised, naturalised) and `identifiable/*_NVivo.docx` (twins with the same rows and times but Zoom's raw words, named after the raw transcript so recordings match by name). What that means for Qualcite:

- **One-step import.** 'Add a study folder' on the Import page, or `python qualcite.py add-study <project_folder> <study_folder>`, takes the folder holding `nvivo` and `identifiable` and brings in the anonymised transcripts, pairs the twins by turn times, and attaches any recordings found in the study folder or its `recordings`, `media`, `video` or `raw` subfolders. `nvivo/txt/` (corpus text for AntConc) is not imported.
- **The two versions differ in more than names.** The anonymised text is tidied and the twin is raw speech, and a sentence that runs across rows sits whole in one row of the anonymised text. The alignment is built for that; do not go back to exact-word or per-turn matching.
- **Re-anonymising is routine.** The pipeline fixes a gap by adding a table row and re-running, so transcripts are rebuilt after coding has started. Importing a transcript that is already in the project replaces its text, carries every coding across to the new wording, keeps the old text in `backups/texts/`, and lists any coding it could not place in `backups/lost-codings-*.json`. A rebuilt transcript under a new file name is recognised by its wording (anonymised) or its turn times (twin) and shown as 'new version of' before import. Add the study folder again after every pipeline re-run, and report the 'codings carried over' and 'codings lost' counts.
- **Same rules as the pipeline.** Never open `raw/`, `_anonymisation/` or `identifiable/`. If a missed identifier shows up in the AI export, do not edit Qualcite's text: report it for step 2b of `anonymise-transcripts`, then re-run the pipeline and re-import.

## Rules that do not bend

1. **The AI reads the anonymised text only.** In a Qualcite project, read only `ai_export/`, `prep/anonymised/` and `prep/_nvivo_work/`. Never open `prep/_anonymisation/` (the table, the review workbook, audit logs and `manifest.json` all hold real names), the raw Zoom `.vtt` files, or `prep/_qualcite_in/`. Never open, print, search or stage anything in `identifiable/`, the recordings, any non-anonymised transcript, or an anonymisation table. `project.json` holds no transcript text, but it does hold the real file names of identifiable sources: do not print its `ident_name` values or state which pseudonym goes with which recording.
2. **Command-line work on a project prints counts only.** The CLI is written that way; do not add output that shows identifiable text, speaker names or pairings.
3. **Qualcite makes no network connections** and listens on 127.0.0.1 only. Keep it so: no API calls, no external scripts or fonts, no binding to other addresses.
4. **Do not touch the four `qdpx-*` skills or their sites** when working on Qualcite.

## Preparing transcripts (the Prepare page)

The Prepare page takes raw Zoom `.vtt` files to a finished project in six steps: (1) choose the folders, (2) find names and build the anonymisation table from Adam's decisions in Excel, (3) anonymise, (4) a second look by Claude, (5) tidying by Claude, (6) build both versions and bring them in. The anonymising and turn-building are done by three scripts in the program's `pipeline/` folder (`anon_table.py`, `anonymise_vtt.py`, `nvivo_build.py`), copied unchanged from the anonymise-transcripts and nvivo-transcript skills. Do not edit them in place: if those skills change, copy the new scripts over and test. Working files are in the project's `prep/` folder. Word transcripts for NVivo are an optional extra written to `NVivo-formatted-transcripts/`; Qualcite never reads them.

Since 0.6.2 each step folds away when its heading is clicked, and steps 2 to 5 each have a **Skip** box (stored in the project as `prep.skip`; from the command line `prep <project_folder> status --skip 2,3`, and `--skip none` clears). Skipping is Adam's decision; never set it for him. `prep status` prints the skipped steps, so check it before starting a review or a tidy:

- **Step 3 skipped** (step 2 goes with it): the `.vtt` files in the step 1 folder are taken as already anonymised and copied unchanged into `prep/anonymised/` as `*_anon.vtt` (listed in `prep/supplied.json`). There is no anonymisation table, no audit and no identifiable version. Nothing has checked those files for names, so if Claude reviews or tidies them and finds a real name, stop and tell Adam; there is no table to add a row to, and the fix is made in his own files. Qualcite refuses to skip step 3 in a project where step 3 has already written transcripts.
- **Step 4 skipped:** Adam does not want the anonymised text reviewed by Claude. Do not review it.
- **Step 5 skipped:** no tidying. Step 6 uses Zoom's own turns whatever mode is asked for. Do not write `rows-NN.json`.

Steps 1, 2, 3 and 6 are Adam's, in the app. Every step can also be run as `python qualcite.py prep <project_folder> <step>` (`status`, `scan`, `build`, `check`, `apply`, `add`, `prepare`, `rowcheck`, `finish [--mechanical]`), which prints counts and anonymised file names only. Never fill in or open the review workbook or the table for him: every entry is his decision.

Claude has two jobs, both on anonymised text only. Whether anonymised text may go to an AI at all is a matter for the project's ethics approval; if Adam has not said it is covered, ask once.

### Step 4: review the anonymised transcripts

Asked to 'review the anonymised transcripts':

1. Read `pipeline/references/identifier-taxonomy.md` and `pipeline/references/public-figures-allowlist.md` in the program folder. Then read every `prep/anonymised/*_anon.vtt` in full, and `prep/anonymised/_review/candidates.md`. Do not skim: a missed identifier is the failure this step exists to prevent.
2. List everything that still identifies a person or organisation, or could with other details: names of people, schools, organisations, networks, programmes and places; misheard or partial forms of names already replaced; user names; contact details; specific dates; unique role descriptions ('the only Steiner principal in southern Tasmania'); distinctive quotes or events.
3. Present them as **suggested rows**: the term exactly as it appears | sheet | proposed replacement | where (cue time and speaker). Follow `pipeline/references/pseudonym-conventions.md` for the replacement. Say which are certain and which are judgement calls.
4. Adam adds the rows he approves in step 4 of the Prepare page (or `prep <project> add --sheet ... --term ... --substitution ...`), then runs step 3 again. Never add a row he has not approved. A term that contains a replacement marker (e.g. 'the [independent school A] principal') is not the raw wording: give him the phrase and ask him to add the raw wording to the table himself.
5. Read the new output and repeat until nothing new turns up.

### Step 5: tidy the wording

Asked to 'tidy the transcripts', after Adam has clicked 'Get the transcripts ready for Claude' (or run `prep <project> prepare`):

1. For each transcript, `prep/_nvivo_work/<name>/` holds `chunk-01.md`, `chunk-02.md`... Each line is one cue: `[12] 00:01:02.340 Speaker: text`. Read one chunk in full and write `rows-NN.json` beside it with the same number:

   ```json
   [
     {"cue": 1, "content": "Hi Hannah, thanks for joining. I'm [Researcher 1]. Can you tell us about your work at [independent secondary school A]?"},
     {"cue": 3, "content": "Sure. So I've been at [independent secondary school A] for six years."}
   ]
   ```

2. A row **starts at a cue** and runs to the cue before the next row. The first row of a chunk starts at the chunk's first cue. A row never crosses a change of speaker. Speaker and time come from the start cue; do not write them.
3. **One row per speaker turn**, or per natural paragraph in a long turn: break long turns at about 100 to 150 words, at a topic shift or completed thought. A sentence that runs across cues goes whole into the row where it starts.
4. **Do:** join fragments into flowing sentences; correct punctuation; remove stutters and doubled words; correct a misheard word when context makes the intended word obvious, unless the correction would be a name.
5. **Do not:** change word order; skip, omit or summarise anything; add words that were not spoken; touch bracketed markers (`[Researcher 1]`, `[independent school A]`) or pseudonyms. Never 'correct' a word into a proper noun.
6. **Unclear words:** mark `[UNCLEAR]` only when a word is truly indecipherable or a garbled acronym. Otherwise leave it and mention it in the report.
7. Finish every chunk of every transcript; do not stop to ask whether to continue. For many or long transcripts, give each transcript to a subagent with this section as its brief.
8. Run `python qualcite.py prep <project_folder> rowcheck` (or have Adam click 'Check Claude's work'). **Errors** must be fixed: a missing or out-of-order cue, a row across a change of speaker, an empty row, a dropped marker. **Warnings** are to be read and judged: words missing or added beyond a quarter of a row, a new capitalised word, a time nudged forward.
9. If you notice a name while tidying, do not fix it in the rows: report it for step 4, so it goes into the table and step 3 is run again (then 'Get the transcripts ready' and tidy again).
10. Report: transcripts tidied, rows per transcript, warnings accepted and why, words left or marked unclear, possible missed identifiers. Adam then runs step 6.

## AI coding from the export

Adam writes the export in the app (AI coding page, 'Write AI export'), or it can be written with `python qualcite.py ai-export <project_folder>`. Then:

1. **Read everything in `ai_export/` before coding anything:** every file in `ai_export/turns/` in full, and `ai_export/codebook.md`. Each turn is numbered and marked P (participant) or R (researcher). Do not sample or keyword-search.
2. **Code (hybrid).**
   - Start from the existing codebook. Where a passage fits an existing code as described, use it. Do not rename, merge or redefine the researcher's codes.
   - Add a code where the data does not fit: a short noun-phrase name and a one-sentence description of what belongs in it, placed under a fitting parent. Two levels; roughly 20 to 35 codes for a small interview study.
   - With no codebook, note candidate codes while reading, then consolidate into a two-level codebook before placing any coding.
   - The unit is a passage inside one participant turn, usually one to four sentences. Not whole long turns, not single words. A passage may take several codes.
   - Code participants' words only. Where a participant merely assents to the interviewer's wording, do not code it; where they elaborate on the interviewer's term, code the elaboration and say so in the note.
   - Code disagreement and flag it in the note as a contrasting case.
   - Stay at the level of what is said. No psychological inference about participants.
   - Leave consent and housekeeping exchanges uncoded.
3. **Write `ai_export/codings.json`:**

   ```json
   {
    "codebook": [
     {"code": "Preparedness", "description": "How ready participants felt and why."},
     {"code": "Preparedness > Theory-practice gap", "description": "Coursework described as not usable in front of a class."}
    ],
    "codings": [
     {"source": "PST_Arjun", "t": "00:08:28", "from": "it's good to design all these", "to": "would have worked",
      "codes": ["Preparedness > Theory-practice gap"], "note": "optional reason or flag"}
    ]
   }
   ```

   `code` is the full path with levels joined by ` > `. A passage is located by its turn (`t`, the turn's time, or `n`, its number) and its words: `from` and `to` are the first and last few words, copied exactly; or `quote` is the whole passage when short; or `"whole": true` takes the whole turn. Choose distinctive phrases and avoid starting or ending on an ellipsis character.
4. **Import:** Adam uses the AI coding page ('Import codings'), or run `python qualcite.py ai-import <project_folder> <project_folder>/ai_export/codings.json`. It lists each code with its codings and sources, and any coding it could not place, with the reason. Fix every failure in the file and import again; codings already present are skipped. Codings are recorded under `Claude (auto)`.
5. **Report:** the codebook as a table (code, description, codings, sources); what is common and what rests on one or two sources; contrasting cases; which codes follow interviewer prompts; what you were unsure of. State the number of sources. Do not present counts as findings from a small sample, and do not call codes themes until Adam has reviewed them.

## Setting up a project from the command line

```bash
python -c "import qualcite as q; q.Project('<project_folder>', create_name='<name>')"   # run in the program's app folder
python qualcite.py add-study       <project_folder> <study_folder>          # pipeline output: nvivo/ + identifiable/ + recordings
python qualcite.py import-qdpx     <project_folder> <anonymised.qdpx>
python qualcite.py add-transcripts <project_folder> <file_or_folder> --track anon
python qualcite.py add-transcripts <project_folder> <file_or_folder> --track ident --contains _NVivo.docx
python qualcite.py attach-media    <project_folder> <recordings_folder>
python qualcite.py export-qdpx     <project_folder> <out.qdpx>
```

- Transcripts may be Word tables (Timestamp | Speaker | Content), `.vtt`, or `.txt` with one turn per paragraph (`[00:01:15.260] Speaker: words` or `00:01:15 Speaker: words`).
- A transcript whose turn times match a source that lacks that version is attached to it as its other version. One that matches a source already holding that version (same name, or a rebuilt transcript recognised by wording or turn times) replaces it and carries the coding across. Anything else becomes a new source. On the identifiable track, files with `anon` in their name are skipped.
- `qualcite.py new` also adds the folder to `projects.json` using the path as the shell sees it. From a remote shell that path is wrong for Windows, so create the project with the one-line Python above and add the Windows path to `config/projects.json` by hand, or let Adam open it in the app by pasting the path.
- `.qdpx` import and export carry anonymised text, codebook and codings only. This is a convenience for NVivo and similar tools, not a round-trip guarantee.

## Changing the app

- Read `qualcite.py` and the three `ui/` files before changing anything; they are the whole app.
- Keep it dependency-free, pure ASCII in `.py` and `.cmd` files, CRLF line ends in `.cmd`.
- Every write endpoint requires the `X-Qualcite: 1` header and every request must come with a localhost `Host`; keep both checks.
- Test before handing over: run the server on a spare port against a copy of a project or a synthetic one, and drive the interface with a headless browser (source page renders, select text and code it, remove a coding, switch versions, click a timestamp, codebook edits, search, AI export and import). Say plainly what was and was not tested; Claude cannot watch it run in Adam's browser.
- Bump `VERSION` in `app/qualcite.py` and note the change in `docs/CHANGELOG.md`; update the Files list in `README.md` if a file is added or moved.

## Not built yet

Memos and annotations; case attributes; undo; coding comparison between coders; drag-and-drop file import (paths are browsed to or pasted); a beside-the-results position for the search pane. Offer these as next steps when relevant; do not assume they exist.

## Conventions to keep when changing the interface

- **Search follows PDFSearch** (`D:\Users\adam\Utilities\pdfSearch`): the same query language (implicit AND, AND / OR / NOT, "phrases", prefix*, `w/N`, `pre/N`, parentheses; proximity binds tightest, then NOT, AND, OR), Stemming (Porter) or Exact, and the same page: query box with an i button, a filter row, example chips and recent searches when empty, results folded by source with a summary line (Export CSV, copy names, expand all, query as read, search within these results), a context pane at the foot of the window, and arrow-key navigation. The unit is the turn, where PDFSearch's is the page. Qualcite's own filters are speakers, source name contains, and coded as. If PDFSearch's search changes, bring Qualcite's into line; do not let the two query languages drift apart. The parser and evaluator are in `qualcite.py`; no search index is kept on disk.
- **Every element that takes a decision has an i button** opening a pop-up (`infoDialog` and `info` in `ui/app.js`). The Import / export page has one on every card and field. Add one whenever a new card, field or filter is added.
- **The Help page is `ui/help.html`**, a plain HTML fragment shown at `#/help`, with one `h2` (with an `id`) per topic; the contents list is built from those headings. Write it in plain language for a researcher, not a developer: say what to click and what happens, no jargon. Update it in the same change as any feature it describes.