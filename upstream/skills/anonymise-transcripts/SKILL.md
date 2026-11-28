---
name: "anonymise-transcripts"
description: "Naturalise transcripts: naturalises anonymised Zoom interview transcripts (the *_anon.vtt files) into tidy speaker turns ready for the anonymised project, after checking that each has been anonymised and offering a review for missed identifiers. The AI reads only anonymised text, kept in a separate anonymised folder beside the transcripts folder (for GenIFER, Data_anonymised beside Data_locked) that is the only one connected to it. Also documents the researcher's own Scan, Build and Apply anonymisation steps. Use for 'naturalise transcripts', 'normalise transcripts', 'tidy transcripts', 'anonymise transcripts', 'review the anonymised transcripts', 'de-identify', 'pseudonymise interviews', 'build the anonymisation table', 're-anonymise', or HREC-standard anonymisation."
---

# Naturalise transcripts (v2.1)

This skill was called `anonymise-transcripts`, and then briefly `normalise transcripts`, until November 2026. Other skills and documents may still refer to it by either name; 'normalise transcripts' still means this skill.

Steps 1 and 2 of a pipeline that takes Zoom interview transcripts to NVivo **without an AI ever reading identifiable text**. Step 1 builds the anonymisation table with code and the researcher's own decisions. Step 2 applies it by script. Step 3, **which this skill now does itself**, is where the AI first works on the text: it naturalises the anonymised transcript into tidy speaker turns. Naturalising is the point of this skill; steps 0 to 2b exist to make sure only anonymised text reaches it. NVivo is optional: nothing here needs it.

The researcher usually does steps 1 and 2 himself, with no AI, using his AnonTranscripts routines (`AnonTranscripts.bat`, `1_Scan.bat`, `2_Build.bat`, `3_Apply.bat`), which run the same scripts as this skill. **So this skill starts by checking what has already been done (Step 0) and does not repeat it.**

## The lock (takes precedence over every path below)

From 18 November 2026 the anonymised material has a folder of its own, written `<anonymised>` here: a separate folder beside the transcripts folder (GenIFER: `Interview_Data\Data_anonymised` beside `Interview_Data\Data_locked`, which were called `PSTs_anonymised` and `PSTs` until 19 November 2026; the name is the project's choice, and `README_AI.md` in the folder says what it is). It holds the `*_anon.vtt` files, `_review/`, `_nvivo_work/`, `qdpx_source/`, the anonymised projects and `_web_update/`. The child folder `<transcripts>/anonymised/` is no longer used: wherever this file still says `<transcripts>/anonymised/`, `<transcripts>/_nvivo_work/` or `<transcripts>/nvivo/`, read `<anonymised>/`, `<anonymised>/_nvivo_work/` and `<anonymised>/nvivo/`. The researcher connects **only `<anonymised>`** to an AI session, so the AI cannot reach identifiable files at all. `<anonymised>/README_AI.md` describes the folder.

- **Never ask for access to `<transcripts>`, the site folder or a parent of either** (no `device_request_folder_access` for them), and never suggest connecting them or ask the researcher to paste or screenshot from them. If they are connected anyway, say so once, recommend disconnecting them, and still follow the rules below.
- **Steps 0, 1 and 2 are the researcher's.** `anon_status.py`, `anon_table.py` and `anonymise_vtt.py` need the raw transcripts and the table, which are not connected. Step 0 becomes: list `<anonymised>/*_anon.vtt`. A transcript with a file there is READY. One without has not finished: tell the researcher to run `1_Scan.bat`, `2_Build.bat` and `3_Apply.bat` in his AnonTranscripts folder (Apply offers the anonymised folder as its output and refuses a folder inside the transcripts folder). The review workbook cannot be checked from this side.
- **Step 2b writes suggestions, not table rows.** Do not run `anon_table.py add`. Write the suggested rows to `<anonymised>/_review/suggested_rows.md` (term exactly as it appears | sheet | proposed substitution | cue time and speaker | certain or judgement call) and list them in the reply. The researcher enters the ones he accepts in the Candidates sheet or the table himself, then runs Build and Apply.
- **Step 3, the naturalising, is done by this skill** (see **Step 3: naturalise**). It reads `<anonymised>/*_anon.vtt` and keeps its work in `<anonymised>/_nvivo_work/`. Identifiable twins, the identifiable project, the site and the recordings are made by the researcher's `5_UpdateWeb.bat` (called `4_UpdateWeb.bat` until 19 November 2026), never by the AI. His routines run in this order: `1_Scan.bat`, `2_Build.bat`, `3_Apply.bat`, `4_Handover.bat` (which reads the anonymised folder and tells him what to ask the AI for), then, once the AI has finished, `5_UpdateWeb.bat`.

## Rules that do not bend

1. **Never read identifiable files.** Everything directly in the transcripts folder is identifiable, whatever it is called. Do not open, print, `cat`, `head`, `grep`, summarise or stage into a cloud workspace: the raw `.vtt` transcripts, the recordings, `Anonymisation_Table.xlsx`, `Anonymisation_Review.xlsx`, anything in `audit/` (audit logs, `manifest.json`, `table_check.md`) or `backups/`, or the twins in `identifiable/`. The scripts print only counts and anonymised file names so that you can run them without seeing names. Do not add print statements to them or write snippets that read those files.
2. **Read only** the scripts' console output, the `*_anon.vtt` files in `<anonymised>`, and `<anonymised>/_review/candidates.md` (which is built from the anonymised text).
3. **The researcher decides.** Every entry in the table is the researcher's decision, made in step 1 or approved by them in step 2b. Never add a table row they have not approved.
4. **Never modify inputs.** Raw transcripts are read-only; the scripts back up the table before every change.
5. **Do not repeat finished work.** A transcript that Step 0 reports as READY has been through scan, build and apply. Do not scan, build or apply it again unless the researcher asks.
6. **Say what this is.** Anonymised means names and the identifiers in the table replaced, not unidentifiable. Occupations, circumstances and stories remain, and Claude reads those in steps 2b and 3.
7. **Ethics.** Whether anonymised transcripts may be sent to an AI service at all is a question for the project's ethics approval, not for this skill. If the user has not said it is covered, ask once.

## Where the files are

`<transcripts>` is the folder the Zoom files were downloaded to. The anonymised transcripts go in the separate anonymised folder beside it, `<anonymised>` (see **The lock**), and nowhere else.

```
<transcripts>/                      raw Zoom .vtt, recordings                       IDENTIFIABLE
  Anonymisation_Table.xlsx          the table (every decision; the re-identification key)
  Anonymisation_Review.xlsx         the workbook the researcher fills in
  audit/                            *_audit.md, manifest.json, table_check.md
  backups/                          dated copies of the table and the review workbook
  identifiable/                     *_NVivo.docx twins from step 3
<transcripts>/anonymised/           *_anon.vtt, _review/candidates.md               anonymised
<transcripts>/_nvivo_work/          step-3 working files (chunks, rows)              anonymised
<transcripts>/nvivo/                *_anon_NVivo.docx, txt/*_anon.txt                anonymised
```

- **Always pass `--table` and `--out` explicitly.** Left to its default, `anonymise_vtt.py` writes to an `anonymised` folder *beside* the transcripts folder (one level up), which is not where anything else looks. The right value is `--out <anonymised>`, the separate folder beside the transcripts folder, never a folder inside it.
- The review workbook, `audit/` and `backups/` always sit beside the table, wherever the transcripts are.
- One table serves the whole project and grows as transcripts arrive. A transcript may be worked on in any folder, but it must use the project's table.
- Projects set up before November 2026 may use the older layout (`raw/`, `_anonymisation/` holding the table, and `anonymised/` beside `raw/`). Work with such a project as it is, passing its paths explicitly. Do not move its files unless asked.
- Keep the identifiable material where the project's ethics conditions allow identifiable data to sit (normally beside the recordings). Name raw files by participant code (`AR20260331_Recording.transcript.vtt`) or leave Zoom's own date name, not a person's name; step 2 anonymises output file names too, but a code is safer. A code at the start of the file name is how step 2 finds the interviewee.

Scripts need Python 3.8+ with `openpyxl` (steps 0 to 2) and `python-docx` (step 3): `pip install openpyxl python-docx`. On Windows type `python` where this file says `python3`. Run with `-B` inside the user's folders so no `__pycache__` is left behind.

## Step 0: what has already been done?

Run this first, every time, for the transcripts the user has asked about. Save the code block under **The status script** to `anon_status.py` in a working folder, then:

```bash
python3 -B anon_status.py <transcripts> --scripts <skill>/scripts [--pattern 'GMT20261117-*.vtt']
```

For each raw transcript it makes two checks and prints one line:

- **review**: the transcript's file name is listed in `Anonymisation_Review.xlsx` (the Files column of the Speakers or Candidates sheet), so scan has seen it;
- **anon**: `<transcripts>/anonymised/<name>_anon.vtt` exists, so the table has been applied to it.

| Status | Means | Do |
|---|---|---|
| READY (review yes, anon yes) | scan, build and apply are done | Skip steps 1 and 2. **Go directly to the AI naturalisation phase, Step 3 below, for these transcripts.** |
| PART DONE (review yes, anon no) | scanned, not yet applied | Run `build` (it prints counts and adds nothing that is already there), then step 2 for that file only with `--pattern`. If step 2 says NOT WRITTEN, a speaker is still undecided: the researcher fills in the Speakers sheet. |
| PART DONE (review no, anon yes) | an anonymised file exists that this review workbook does not know about (another table was used, or the workbook was replaced) | Do not guess. Tell the researcher and ask whether to use the file as it is or redo it from step 1. |
| NOT STARTED | nothing done | Step 1: run `scan` for that file with `--pattern`, then wait for the researcher. |

- A READY line may end with `(table saved after this file was written)`. The table has been saved since that transcript was applied, which happens whenever any transcript is added. Mention it in one line. Re-applying is safe (the same table always gives the same output) but do it only if the researcher asks, because it can change a transcript that later steps were built from.
- If some transcripts are READY and others are not, take the READY ones to step 3 and report the rest. Do not hold READY transcripts back.
- Step 2b (Claude's review) is not run automatically for READY transcripts: the researcher has had the chance to read them. Offer it once; run it when asked. In step 3, anything that looks like a missed identifier is still reported.

## The pipeline end to end

```
<transcripts>/*.vtt  (Zoom transcripts: IDENTIFIABLE)
   |
   |  STEP 0  anon_status.py -> READY / PART DONE / NOT STARTED per transcript
   |
   |  STEP 1  anon_table.py scan  -> Anonymisation_Review.xlsx
   |          researcher fills it in (Excel, by hand)
   |          anon_table.py build -> Anonymisation_Table.xlsx                        NO AI
   |
   |  STEP 2  anonymise_vtt.py   -> anonymised/*_anon.vtt (same cues, same times)
   |                               audit/*_audit.md, audit/manifest.json            scripts only
   |  STEP 2b (on request) Claude reads anonymised/*_anon.vtt + _review/candidates.md
   |          -> suggested rows -> researcher approves -> anon_table.py add -> re-run step 2
   |
   |  STEP 3  nvivo-transcript skill: Claude naturalises anonymised/*_anon.vtt
   |          -> nvivo/*_anon_NVivo.docx, nvivo/txt/*_anon.txt
   |          -> identifiable/*_NVivo.docx (same rows and times, real text, by script)
   v
downstream: qdpx-augment builds the anonymised project from the nvivo output and the identifiable one
from identifiable/; qdpx-auto-code codes the anonymised project and transfers codings by timestamp;
qdpx-media-sync plays the recordings against the identifiable site; AntConc / LancsBox read nvivo/txt/.
```

| Component | Where | Who runs it | Reads | Writes |
|---|---|---|---|---|
| `anon_status.py` (step 0) | code block in this file | Claude | file names, the Files columns of the review workbook | nothing; prints a status per transcript |
| `anon_table.py` (step 1) | `anonymise-transcripts/scripts/` | researcher (his routines), or Claude (prints counts only) | raw `.vtt`, table | review workbook, table, `audit/table_check.md` |
| `anonymise_vtt.py` (step 2) | `anonymise-transcripts/scripts/` | researcher (his routines), or Claude | raw `.vtt`, table | `anonymised/*_anon.vtt`, audit logs, manifest, review candidates |
| review (step 2b) | this SKILL.md | Claude, on request | anonymised text only | suggested rows; `anon_table.py add` after approval |
| `nvivo_build.py` (step 3) | `nvivo-transcript/scripts/` | Claude | `*_anon.vtt`, Claude's rows; `twin` also raw `.vtt` via the manifest | NVivo `.docx`, corpus `.txt`, identifiable twins |

How the parts connect:

- **The table** is the only place a decision lives. Step 2 is deterministic: the same table gives the same output every run, so fixing a gap means adding a row and re-running, never hand-editing an output.
- **Cues are preserved one for one.** Step 2 changes text inside cues and never adds, drops or merges a cue, so cue *n* in `*_anon.vtt` is cue *n* in the raw `.vtt` with the same times. Step 3 builds rows from cue ranges, and `twin` replays those exact ranges over the raw file. That is why the anonymised and identifiable NVivo transcripts carry identical timestamps, which `qdpx-auto-code transfer` and `qdpx-media-sync` rely on.
- **`audit/manifest.json`** (written by step 2) records which raw file produced which anonymised file, by its full path at the time. Only `twin` reads it. It is a re-identification key.
- **The table format** is that of `process_corpus.py` version 2, so a table from an earlier project works unchanged. `process_corpus.py` itself (which worked on NVivo `.docx` files) is superseded by this pipeline.

## Step 1: build the table (no AI)

The researcher can do all of this alone. Claude may run the two commands (their output is counts only) but never opens the workbooks.

```bash
python3 -B <skill>/scripts/anon_table.py scan <transcripts> --table <transcripts>/Anonymisation_Table.xlsx [--pattern 'NAME*.vtt']
```

`scan` reads the matching `.vtt` files and writes `Anonymisation_Review.xlsx` beside the table:

- **Speakers**: every speaker label, its files, its share of the words, and a suggested role (researcher: in several files with a minority of the words; participant: the majority speaker). A filled `In table as` column means the table already covers that speaker. Where it is blank the researcher sets **Role** (researcher / participant / other / generic), **Same person as** (the full real name, when the label is a user name like `zara.quill`), **Participant code** and **Pseudonym or code**. A participant code must not already be in use: build would attach the new speaker to the existing participant. Researchers get `[Researcher 1]`, `[Researcher 2]`... automatically.
- **Candidates**: every possible identifier not yet in the table, with how it was found, a count, its files and an example in context: capitalised names and phrases, parts of speakers' names, emails, phone numbers, web addresses, dates, user-name forms, and close spellings of terms already in the table (misheard variants, e.g. 'Wollumai' for 'Wallamai', with that term's substitution suggested). `--ner` adds spaCy named entities if spaCy and an English model are installed. The researcher sets **Decision**: `replace` (with Substitution, and Sheet naming the table sheet it belongs on), `keep` (goes to *Retained verbatim*, protected: public figures, unproblematic names) or `ignore` (an ordinary word; never suggested again).

```bash
python3 -B <skill>/scripts/anon_table.py build --table <transcripts>/Anonymisation_Table.xlsx
```

`build` copies the decisions into the table (creating it if needed; a term already in the table is skipped, never changed; the old table is backed up to `backups/`) and runs `check`, which reports conflicts (one term, two substitutions), shared first names, one pseudonym used for two people, and substitutions that are themselves real names. Details go to `audit/table_check.md` for the researcher. A build line reading `participant name forms added` when a new person was added means a participant code was reused.

Best order: decide the **Speakers** sheet first, `build`, then `scan` again. The speakers' own names (now in the table, with first names derived from their canonical names) drop out of the candidates, leaving a shorter list.

Re-running `scan` keeps every decision already made and adds only new rows, so new transcripts are handled the same way.

What the scan cannot see: identifying descriptions with no capital letters ('the only female principal in the diocese'), and names Zoom transcribed in lower case or as ordinary words. Those are found by the researcher reading the anonymised transcript, or in step 2b.

The decisions themselves follow `references/`: `anonymisation-principles.md` (the motivated-intruder test, generalisation over deletion), `identifier-taxonomy.md` (what counts as an identifier), `pseudonym-conventions.md` (how to form pseudonyms and descriptors) and `public-figures-allowlist.md` (theorists cited, not people met). Point the researcher to them.

## Step 2: apply the table

```bash
python3 -B <skill>/scripts/anonymise_vtt.py <transcripts> --table <transcripts>/Anonymisation_Table.xlsx --out <anonymised> [--pattern 'NAME*.vtt']
```

Use `--pattern` to apply only the transcripts that need it. Without it every transcript in the folder is regenerated, including ones that later steps were built from. The audit goes to `audit/` beside the table. Every file prints one line: cues, substitutions, ambiguous decisions, possible leftovers. Then:

- **NOT WRITTEN: N speaker label(s) not in the table**: the file has a speaker the table does not cover (probably a real name), so nothing was written for it. Ask the researcher to run step 1 again for it (`scan`, fill in the new speaker, `build`) and re-run. Do not ask what the label is.
- **interviewee not identified**: the file name has no participant code in the table and no speaker matched a participant. Shared-first-name decisions and the interviewee's own name forms then fall back to table precedence.
- **ambiguous > 0**: a first name shared by a researcher and the interviewee, decided by who said it (said by a researcher: the interviewee's pseudonym; said by anyone else: the researcher's code). Tell the researcher to read the AMBIGUOUS section of that transcript's audit log (`audit/<raw name>_audit.md`) themselves.
- **possible leftovers > 0**: a table term is still in the output in another case (often an ordinary word, e.g. 'mark' when 'Mark' is a name). Tell the researcher to check the Possible leftovers section of the audit log.
- **Table conflicts**: run `anon_table.py check` and tell the researcher to read `audit/table_check.md`. Precedence when they are not resolved: Retained verbatim > Researchers > Participants > other sheets.
- **--out must not be the folder of raw transcripts**: the output folder was given as `<transcripts>`. Use `<anonymised>`.

How matching works (so you can explain it): one pass, longest term first, so a replacement is never replaced again; whole words, possessives included (Matt's becomes Nathan's); a term with a capital first letter matches only with that capital ('Cross' does not catch 'cross'), otherwise case is ignored; lower-case terms ('adam.richter') and first names derived from canonical names match in any case; a leading 'The' in a term is optional in the text; a parenthetical in a table cell that starts in lower case is a note and is ignored ('Hemet (transcription variant of Hamilton)'), one that starts with a capital is part of the name and yields each shorter form. Matching is within a cue: a name split across two cues is caught only through its single words.

## Step 2b: review the anonymised output (Claude, on request)

Run this when the researcher asks for a review, not automatically.

1. Read `references/identifier-taxonomy.md` and `references/public-figures-allowlist.md`. Then read every requested `<transcripts>/anonymised/*_anon.vtt` in full, and `anonymised/_review/candidates.md`. Do not skim: a missed identifier is the failure this step exists to prevent.
2. List everything that still identifies, or could with other details, a person or organisation: names (people, schools, organisations, networks, programmes, places), misheard or partial forms of names already replaced, user names, contact details, specific dates, unique role descriptions ('the only Steiner principal in southern Tasmania', 'National Director of Schools'), and distinctive quotes or events.
3. Present them to the researcher as **suggested rows**: term exactly as it appears | sheet | proposed substitution | where (cue time and speaker). Follow `references/pseudonym-conventions.md` for the substitution. Mark which are certain and which are judgement calls.
4. For each row the researcher approves:

   ```bash
   python3 -B <skill>/scripts/anon_table.py add --table <transcripts>/Anonymisation_Table.xlsx --sheet Organisations --term Wollumai --substitution '[community network A]' --form 'misheard variant'
   ```

   `add` refuses a term already in the table with a different substitution, and a substitution that is a real name in the table; it reports which, without showing the table. For *Retained verbatim*, pass the term as its own substitution.
   A term that contains a replacement (e.g. 'the [independent school A] principal') is not the raw wording. Give the researcher the phrase and ask them to add the raw wording to the table themselves.
5. Re-run step 2 for those transcripts with `--pattern`. Repeat until the review finds nothing new.

You will see whatever step 1 missed: that is the cost of the review, and the reason it is the researcher's choice.

## Step 3: naturalise (this skill does it)

Do this for every transcript that is READY. Do not hand over to another skill. The `nvivo-transcript` skill is kept only as the home of the script and for a researcher who wants Word transcripts for NVivo; its instructions are repeated here so that this skill is complete without it.

**The script** is `nvivo_build.py` (version 2.0.0). Use the project's working copy at `<anonymised>/_scripts/nvivo_build.py`; if it is not there, take it from the `nvivo-transcript` skill's `scripts/` folder and save a copy to `<anonymised>/_scripts/`. It needs `python-docx`. Run everything inside `<anonymised>` with `-B`.

First say which transcripts need work. For each `<anonymised>/*_anon.vtt`: TO DO (no folder in `_nvivo_work/`), PART DONE (chunks, not yet built), DONE (`rows.final.json` present and newer than the `.vtt`), REDO (the `.vtt` is newer than `rows.final.json`: the table was applied again). Leave DONE ones alone. Ask before redoing a REDO. An interview with a source text in `qdpx_source/` but no rows was tidied before the lock: leave it unless its `.vtt` is newer than that text or the researcher asks.

### 3a. Prepare

```bash
python3 -B _scripts/nvivo_build.py prepare <name>_anon.vtt --work _nvivo_work
```

It writes `_nvivo_work/<name>/chunk-01.md`, `chunk-02.md`... (about 2,000 words each, split at a change of speaker). Each line is one cue: `[12] 00:01:02.340 Hannah: text`.

### 3b. Naturalise, chunk by chunk

Read one chunk in full and write `rows-NN.json` beside it (same number):

```json
[
  {"cue": 1, "content": "Hi Hannah, thanks for joining. I'm [Researcher 1]. Can you tell us about your work at [independent secondary school A]?"},
  {"cue": 3, "content": "Sure. So I've been at [independent secondary school A] for six years; I started in [early 2020]."}
]
```

- A row **starts at a cue** and runs to the cue before the next row. The first row of a chunk starts at the chunk's first cue. A row never crosses a change of speaker. The speaker and time come from the start cue; do not write them.
- **One row per speaker turn**, or per natural paragraph in a long turn: break long turns at about 100-150 words, at a topic shift or completed thought, starting the new row at the cue where that paragraph begins.
- **A sentence that runs across cues goes whole into the row where it starts.** That is the only time words move between cues.

What naturalising means:

- **Do:** join fragments into flowing sentences; correct punctuation; remove stutters and doubled words; correct a misheard or misspelled word when context makes the intended word obvious, unless the correction would be a name.
- **Do not:** change word order; skip, omit or summarise anything; add words that were not spoken; touch bracketed markers or pseudonyms. Never turn a word into a proper noun that was not spoken.
- **Unclear words:** mark with `[UNCLEAR]` only when a word is truly indecipherable, an unidentifiable acronym, or garbled. If the meaning is clear from context, correct it; otherwise leave it and mention it in the report.
- **A gap in anonymisation is fixed upstream.** If a name shows through, do not fix it in the rows: report it as a suggested row (step 2b), and after the researcher has re-run Apply, run `prepare` again.

Finish every chunk; do not stop to ask whether to continue. For many or long transcripts, give each transcript to a subagent with this section as its brief.

### 3c. Check, then build

```bash
python3 -B _scripts/nvivo_build.py build <name>_anon.vtt --work _nvivo_work --out nvivo --check
```

**Errors** (nothing is written until they are fixed): a missing or out-of-order cue, a row across a change of speaker, an empty row, a dropped bracketed marker, a time that cannot be made unique. **Warnings** to read and judge: a row missing more than a quarter of its spoken words, a row with more than a quarter new words, a new capitalised word not in the transcript (an introduced name?), a time nudged forward to stay 0.1 s after the previous row. Fix the rows and check again, then run the same command without `--check`.

It writes two things that matter, both in `<anonymised>`:

- `_nvivo_work/<name>/rows.final.json`: where each row starts (cue numbers and times, no text). **Keep it.** The researcher's `5_UpdateWeb.bat` needs it to write the identifiable text with the same rows and times.
- `nvivo/<name>_NVivo.docx`: the tidied turns as a table (Timestamp | Speaker | Content). `qdpx-augment` reads this to make the source text for the anonymised project. It is also what NVivo would import, but no step here depends on NVivo. `nvivo/txt/` holds participant-only text for AntConc or LancsBox.

**Do not run `twin`.** It reads the raw transcript, which is on the researcher's side of the lock.

**No AI at all:** `build --mechanical` skips naturalising and uses Zoom's own turns, split near 150 words, with doubled words removed.

### 3d. What comes next

If the researcher also asked for the interviews to be added to the project or coded, go on to `qdpx-augment` (rebuild the anonymised project from `qdpx_source/`) and `qdpx-auto-code`. When the anonymised side is finished, tell the researcher to run `5_UpdateWeb.bat`.

## Report to the user

One or two sentences on the outcome, then only what needs action: what Step 0 found (how many READY, PART DONE, NOT STARTED), what was run and what was skipped as already done, files written and any not written, ambiguous and leftover counts to check in the audit, suggested rows awaiting approval, and a reminder that the transcripts folder itself holds real names. For step 3 add: rows per transcript, warnings accepted and why, words left or marked unclear, anything that looked like a missed identifier, and that `5_UpdateWeb.bat` is the researcher's next step.

## Validation checklist

- [ ] Step 0 run first; steps 1 and 2 skipped for READY transcripts.
- [ ] `--table` and `--out <transcripts>/anonymised` passed explicitly; `--pattern` used so finished transcripts were not regenerated.
- [ ] Where step 1 was run: `check` run; conflicts reported to the researcher.
- [ ] Step 2 wrote every file it was asked for (none NOT WRITTEN), or the researcher knows which and why.
- [ ] Ambiguous and leftover counts passed to the researcher to check in the audit.
- [ ] Step 2b run only on request; approved rows added with `add`; step 2 re-run.
- [ ] READY transcripts taken on to step 3.
- [ ] No identifiable file opened, printed or staged at any point.
- [ ] No `__pycache__` or scratch files left in the user's folders.

## The status script

Save as `anon_status.py`. It imports `anon_table.py` from this skill's `scripts` folder (`--scripts`).

```python
#!/usr/bin/env python3
# anon_status.py - which transcripts have already been through scan, build and apply?
#
#     anon_status.py <transcripts_folder> [--table T] [--pattern GLOB] [--scripts DIR]
#
# For every raw .vtt in the folder it checks two things:
#   review  the transcript's file name is listed in Anonymisation_Review.xlsx (the Files
#           column of the Speakers or Candidates sheet), so scan has seen it;
#   anon    <transcripts_folder>/anonymised/<name>_anon.vtt exists, so the table has been
#           applied to it.
# READY means both. It reads file names, the Files columns of the review workbook and the
# table's terms (to work out the anonymised file name). It prints no transcript text and no
# names from the table or the workbook, and withholds a raw file name that looks like a
# person's name. Needs openpyxl. Version 1.0.0.
import argparse
import datetime
import os
import re
import sys

SAFE_WORDS = re.compile('recording|transcript|newchat|gmt|vtt|anon', re.I)
NOT_IN_NAMES = set('/:*?<>|' + chr(92) + chr(34))


def shown(name):
    # the file name, unless what is left after the usual Zoom words could be a person's name
    return name if not re.search('[A-Za-z]{3,}', SAFE_WORDS.sub('', name)) else '(name withheld)'


def main(argv=None):
    p = argparse.ArgumentParser(description='Which transcripts have been through scan, build and apply?')
    p.add_argument('folder', help='folder of raw Zoom .vtt transcripts')
    p.add_argument('--table', default=None, help='default: Anonymisation_Table.xlsx in the folder')
    p.add_argument('--pattern', default='*.vtt')
    p.add_argument('--scripts', default=os.path.dirname(os.path.abspath(__file__)),
                   help='folder holding anon_table.py (the scripts folder of this skill)')
    a = p.parse_args(argv)
    sys.dont_write_bytecode = True
    sys.path.insert(0, os.path.abspath(a.scripts))
    try:
        from anon_table import Table, compile_terms, norm_key, list_vtt, TABLE_NAME, REVIEW_NAME
    except ImportError:
        sys.exit('anon_table.py not found: pass --scripts <the scripts folder of this skill>.')
    import openpyxl

    folder = os.path.abspath(a.folder)
    table = a.table
    if table is None:
        table = os.path.join(folder, TABLE_NAME)
        for cand in (table, os.path.join(folder, '_anonymisation', TABLE_NAME),
                     os.path.join(os.path.dirname(folder), '_anonymisation', TABLE_NAME)):
            if os.path.exists(cand):
                table = cand
                break
    review = os.path.join(os.path.dirname(os.path.abspath(table)), REVIEW_NAME)
    out = os.path.join(folder, 'anonymised')

    listed = set()
    if os.path.exists(review):
        wb = openpyxl.load_workbook(review, read_only=True, data_only=True)
        for sheet in ('Speakers', 'Candidates'):
            if sheet not in wb.sheetnames:
                continue
            rows = wb[sheet].iter_rows(values_only=True)
            header = [str(c or '').strip().lower() for c in next(rows, [])]
            if 'files' not in header:
                continue
            col = header.index('files')
            for row in rows:
                if col < len(row) and row[col]:
                    listed.update(n.strip().lower() for n in str(row[col]).split(';') if n.strip())
        wb.close()

    regex, kept = None, {}
    if os.path.exists(table):
        t = Table(table)
        kept = t.conflicts()[0]
        regex = compile_terms([(e['term'], e['any_case']) for e in t.entries])

    def swap(m):
        entry = kept.get(norm_key(m.group(0)))
        word = entry['repl'] if entry else m.group(0)
        return word.replace('[', '').replace(']', '').replace(' ', '-')

    def anon_name(stem):                       # the same rule as anonymise_vtt.py
        new = regex.sub(swap, stem) if regex else stem
        return ''.join('-' if ch in NOT_IN_NAMES else ch for ch in new) + '_anon.vtt'

    files = list_vtt(folder, a.pattern)
    print('Table: %s' % ('found' if os.path.exists(table) else 'NOT FOUND'))
    print('Review workbook: %s' % ('found' if os.path.exists(review) else 'NOT FOUND'))
    print('Anonymised folder: %s' % (out if os.path.isdir(out) else 'NOT FOUND (%s)' % out))
    if not files:
        print('No raw .vtt transcripts match %s in %s' % (a.pattern, folder))
        return 0
    counts = {'READY': 0, 'PART DONE': 0, 'NOT STARTED': 0}
    table_time = os.path.getmtime(table) if os.path.exists(table) else None
    for i, path in enumerate(files, 1):
        base = os.path.basename(path)
        name = anon_name(os.path.splitext(base)[0])
        target = os.path.join(out, name)
        in_review, has_anon = base.lower() in listed, os.path.exists(target)
        status = 'READY' if in_review and has_anon else 'PART DONE' if in_review or has_anon else 'NOT STARTED'
        counts[status] += 1
        note = ''
        if status == 'READY' and table_time and os.path.getmtime(target) < table_time:
            note = '  (table saved after this file was written)'
        when = datetime.datetime.fromtimestamp(os.path.getmtime(path)).strftime('%Y-%m-%d %H:%M')
        print('[%d/%d] %-11s review:%-3s anon:%-3s  %s  (raw file dated %s)%s'
              % (i, len(files), status, 'yes' if in_review else 'no', 'yes' if has_anon else 'no',
                 name if has_anon else shown(base), when, note))
    print('')
    print('READY %d, PART DONE %d, NOT STARTED %d.' % (counts['READY'], counts['PART DONE'], counts['NOT STARTED']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
```

## Changelog

### v2.1.2 (November 2026)
- Renamed from `normalise-transcripts` to `naturalise-transcripts`. No change to the scripts or the steps.

### v2.1.1 (November 2026)
- Renamed from `anonymise-transcripts` to `normalise-transcripts`. No change to the scripts or the steps.

### v2.1.0 (November 2026)
- **Layout**: anonymised transcripts go in the child folder `anonymised` of the transcripts folder; the table, review workbook, `audit/` and `backups/` sit in the transcripts folder. Commands now pass `--table` and `--out` explicitly, because the script's own default output folder is beside the transcripts folder, not inside it. The older `raw/` and `_anonymisation/` layout is still worked with as found.
- **New Step 0** and `anon_status.py`: checks each transcript for (1) its file name in `Anonymisation_Review.xlsx` and (2) its `*_anon.vtt` in `anonymised/`. Where both exist, scan, build and apply are skipped and the transcript goes directly to step 3 (naturalisation).
- Step 2b (Claude's review of the anonymised output) is now run on request, not automatically.
- `--pattern` is recommended in steps 1 and 2 so finished transcripts are not regenerated.

### v2.0.0 (November 2026)
- Rebuilt around raw Zoom `.vtt` input and an anonymise-first pipeline: the AI never reads identifiable text.
- New `scripts/anon_table.py` (step 1: `scan`, `build`, `check`, `add`) builds the table from a review workbook, with no AI.
- New `scripts/anonymise_vtt.py` (step 2) applies the table to `.vtt` with process_corpus.py v2's matching rules, preserving every cue and time; writes audit logs, a manifest for step 3's identifiable twins, and review candidates from the anonymised text.
- Mode A (Claude reading identifiable transcripts to build the keyfile) and its scripts are removed; Mode B's `process_corpus.py` on NVivo `.docx` is superseded. Both remain in the git history (tag `v1`).

### v1 (September 2026)
- Mode A (Claude builds keyfile and table from NVivo `.docx`) and Mode B (`process_corpus.py` applies the table).