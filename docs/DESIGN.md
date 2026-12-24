# Qualcite: the design

This document describes Qualcite as it is at version 6.6.0. It is written for a reader who was not present while Qualcite was built: a researcher deciding whether to use it, a research-software engineer who has to find a way round the code, or a reviewer who has to judge what it does with interview data.

It is a description, not a history. The dated record of the decisions that led here is kept in the repository as `docs/DESIGN-history.md`; it is not part of a release. Where this document and the code differ, the code is right.

## Contents

1. What Qualcite is, and who it is for
2. The two places
3. The three programs
4. The Workflow page
5. Step 1: Zoom files
6. Step 2: Draft the table
7. Step 3: Check the table
8. Step 4: Build the project (the run)
9. The Anonymisation Table
10. The local language model, and how it is shut in
11. Tidying, and the checks every answer is put to
12. Anonymised twins, the project's text, and the exact map
13. AI Coding: an outside AI codes anonymised copies
14. Gatehouse and its wall
15. The site
16. The `.qdpx` files
17. A package for a co-researcher
18. The rules Qualcite enforces
19. Who is let in
20. What Qualcite does not defend against
21. Settings, and the words the researcher can change
22. Setup, updates and releases
23. The command line
24. A map of the code
25. Glossary

---

## 1. What Qualcite is, and who it is for

Qualcite is a program for qualitative researchers who interview people over Zoom. It runs on the researcher's own Windows computer. It takes the files Zoom gives for a set of interviews (a `.vtt` transcript and a recording for each) and makes from them:

- **a research site**, on the same computer, in which every interview is read in tidied wording with real names, played in step with its recording, searched, corrected against the recording and coded by hand;
- **an anonymised copy** (a *twin*) of each interview, with the exact list of what was replaced, so that an outside AI can be asked for a first pass at coding without being given a real name;
- **a REFI-QDA project file** (`.qdpx`) for NVivo and similar programs: an anonymised one kept up to date by itself, and on request an identifiable one with synchronised recordings;
- **an Anonymisation Table** (an Excel workbook), which is the audit key between the raw data and the anonymised data.

Two ideas shape everything else.

**The work that needs real names is done on this computer.** A language model that runs on the researcher's own computer drafts the table of names and tidies the wording. No transcript text leaves the machine for that.

**An outside AI reads anonymised text only.** Anonymising is done afterwards, by the table, for what is sent out to be coded. The outside AI's codings come back onto the site through each twin's list of replacements.

Qualcite is for one researcher, or a small team, working on one computer at a time. It is not a multi-user service and has no accounts. It is written in Python (standard library, with two packages inside `app/pipeline`) and plain JavaScript with no build step.

"Anonymised" here means that the names and other identifiers the table holds have been replaced. It does not mean that a participant cannot be recognised: occupations, circumstances and stories remain, and a small group can make a person recognisable. That judgement stays with the researcher and the study's ethics approval.

## 2. The two places

Every project has two places on disk, and neither is ever inside the other.

| | **Project folder** | **Locked store** |
|---|---|---|
| Holds | anonymised material only | everything identifiable |
| Where | with the study's research files, chosen by the researcher | `<OneDrive folder>\Qualcite-locked\<project>` |
| Who reads it | the researcher, Qualcite, and an AI the researcher gives it to | the researcher and Qualcite only. Never an AI |

The reason for two places, and not two folders side by side under one parent, is that a research folder is the natural thing to share, back up or connect to an AI tool. With the identifiable material outside it, the whole project folder can be handed over and nothing identifiable goes with it.

### 2.1 The project folder

```
<project folder>\
    qualcite-project.json     the project file: id, name, groups, sources, codebook,
                              codings, settings, the site's words, archived themes
    anonymised\               <Group>_<code>_anon.vtt, one for each interview
    work\
        text\<source id>.txt  the text that is coded: one turn to a paragraph
        twin\<name>_anon.json the twin of each interview (anonymised wording);
                              looked.json, second-look.json (the optional check)
        edits\                corrections made on the site, in anonymised form
        paste\<source id>\    sections and codings of the copy-and-paste route
        review\candidates.md  phrases worth a look after anonymising
    qdpx\                     <project name>.qdpx: one file, replaced each time
    ai_export\                what an outside AI is asked to code (section 13)
    gatehouse\                Gatehouse's own folder: dialogues, prompts, answers
    records\                  numbers-only records of each step and each run
    backups\                  earlier copies of the project file (the last 40),
                              earlier texts, the codebook's dated copies,
                              lists of codings that could not be placed
```

A source's text is plain text, one turn to a paragraph, in the form `[00:01:15.200] P3: what was said`. Codings are character positions in that text, counted in Unicode code points.

An anonymised transcript is named from the table, not from Zoom's file: `<Group>_<code>_anon.vtt`, or `<code>_anon.vtt` where the project has no groups, with `_2`, `_3` for further interviews with one participant. A Zoom file name carries the date and time of the interview, which does not belong in the project folder. Which raw file made which anonymised file is recorded only in the locked store.

### 2.2 The locked store

```
<OneDrive folder>\Qualcite-locked\<project>\
    qualcite-store.json           the marker: which project this store belongs to
    inbox\                        new Zoom downloads, waiting to be sorted
    raw\                          Zoom transcripts (.vtt), as downloaded
    recordings\                   video
    audio\                        Zoom's audio-only files
    chat\                         Zoom's chat files: kept, never read
    Anonymisation_Table.xlsx      the audit key (section 9)
    Anonymisation_Review.xlsx     the researcher's working sheet for step 2
    audit\                        the audit of each transcript, manifest.json (which raw
                                  file made which anonymised one), media.json (which
                                  recording goes with which interview), second_look.csv
                                  (each suggestion and its decision), bundles.json
    backups\                      dated copies of the table; older ones in backups\archive
    draft\                        what the local model found, and its suggestions
    normalised\                   <name>_norm.vtt: each transcript with the table's
                                  wordings set to their normal form
    tidied\                       each interview as tidied, and the model's answers
    twin\                         for each twin, the real wording and what was replaced
    restore\                      what anonymising replaced, cue by cue
    edits\                        turns corrected on the site, as typed
    run\                          record.json: the record of each run
    web\                          the site (section 15)
    nvivo\                        the NVivo file with recordings (section 16)
```

Everything here is identifiable. Qualcite's own pages never display the contents of the table or of a transcript, with one exception that the researcher needs: step 3 shows each suggestion in the sentence it stands in, on the researcher's own screen.

### 2.3 Where the locked store is, and how Qualcite finds it

The locked store is on OneDrive, directly inside a folder called `Qualcite-locked` at the top of the OneDrive folder. A local disk is not accepted. Qualcite finds the OneDrive folder from Windows (`OneDriveCommercial`, then `OneDrive`, then `OneDriveConsumer`), or from the folder confirmed on the Settings page.

Where a project's locked store is on a given computer is written in that computer's **machine file**, `config/projects.json` in Qualcite's own folder, keyed by the project's id. It is never written in the project folder. So the project folder says nothing about where the identifiable material is, and a copy of it carries no path. On a second computer the researcher confirms the store once, on the Settings page (`model.Machine.confirm_locked`). The marker file in the store names its project, so two projects cannot share a store and a wrong folder cannot be confirmed (`model.check_store`).

A project opened on a computer that does not know its store can still be given to an outside AI for coding and can still write its `.qdpx`. The steps that prepare transcripts, the site and playback need the store, and the page says so.

OneDrive may hold a recording online only. Qualcite reads the file's Windows attributes and reports such a recording as not downloaded; it does not open it, since opening would start a download (`media.online_only`).

### 2.4 What crosses between the two places

From the locked store into the project folder, three things and nothing else:

1. **Anonymised transcripts and twins**, written by the anonymising routine from the table.
2. **Positions and codes.** A passage coded on the site is selected in the real wording and stored in the project as positions in the anonymised text. The words do not cross.
3. **Words typed on the site** (a corrected turn, a code's name or description, a coding's note), after they have been through the table by the same anonymising function.

Beside those, only **numbers**: counts of what each step did, kept in `records/`. No transcript text, speaker name, raw file name or error message that could quote one. The command line prints counts only for the same reason.

### 2.5 What is in neither place

- **Gatehouse's settings and the API key** for the outside AI: by default `O:\Qualcite-gatehouse` (the top of OneDrive where `O:` stands for it), or another folder chosen for a computer on its Settings page. Never Qualcite's folder, a project folder or a locked store.
- **The local model's settings and key**: `config/model.json` and `config/model-key.txt` in Qualcite's folder, with `config/model-last.json` (how the last use of the model server went).
- **The model server, the model file and ffmpeg**: `%LOCALAPPDATA%\Qualcite`, outside OneDrive.
- **A package for a co-researcher** (section 17): written wherever the researcher says, except the project folder, the site's folder and Qualcite's folder.

## 3. The three programs

Qualcite is three programs, each answering on `127.0.0.1` only, each at its own port, each opening in a window of its own.

| | The workflow | A built site | Gatehouse |
|---|---|---|---|
| File | `app/qualcite.py` | `app/siteserve.py` | `gatehouse/gatehouse.py` |
| Started by | `Qualcite.cmd` | `Open-site.cmd` in the site's folder, or *Open the site* | *Start Gatehouse* on the Workflow page |
| Port | 8791 | 8792 | 8795 |
| Shows | Projects, Workflow, Settings, Help | the interviews with real names, the recordings, coding | a dialogue with an outside AI |
| Connects out to | a model server on this computer | nothing | the one address in its settings |
| Window profile | `window` | `window-site` | `window` (shared with the workflow) |

If a port is taken by another program, each tries the next ones, up to ten in all. If it is taken by a copy of itself, the second start does not start a second copy: it asks the one already running to show itself (section 19).

**The window.** Each program opens in Microsoft Edge's "app mode" (`msedge --app=<address>`), maximised, with no tabs and no address bar, started with no console window (`app/window.py`). Edge is given a profile folder of Qualcite's own under `%LOCALAPPDATA%\Qualcite`, with switches that keep that profile from signing in to an account or synchronising. The profile is separate from the researcher's everyday Edge so that the program can tell when its own window has been closed: Edge keeps a file named `lockfile` in a profile folder for as long as a window of that profile is open.

Closing the window stops the program. It is never stopped while it is working: a run can take many hours, so the workflow goes on with no window and stops by itself when the work is done, and starting Qualcite again brings the window back (`qualcite.watch_window`, `busy`). A site waits in the same way for a change that is being saved. A Gatehouse that a run of Qualcite started is stopped when that Qualcite stops.

Where Edge is not found, the program opens in the default browser and shows a small box that stops it. `Qualcite.cmd console` and `Open-site.cmd console` start each with a console window and the browser.

**Why the site is a separate program.** The workflow is where transcripts are prepared; the site is where they are read and coded. The site needs a program behind it only for three things pages on a disk cannot do: show the project as it is now, play recordings from the locked store, and save coding and corrections. The workflow need not be running. Both programs change the same project file, so each reads it again when the other has written it (`Study.fresh`) before changing anything; the researcher works in one at a time.

**A fourth program, with no page: the updater** (`updater/updater.py`, section 22). It listens on nothing and shows nothing. The workflow starts it when the researcher presses *Check latest version* on the Projects page, reads the lines it prints, and it ends. It is the only part of Qualcite that asks GitHub anything.

**Why Gatehouse is a separate program.** It is the only part of Qualcite that may reach an outside AI. Keeping it apart, with no code shared with `app/` and a wall round it (section 14), means that the main program's rule, "connects to nothing but a model server on this computer", can be checked by reading the main program alone. The updater is a separate program for the same reason.

## 4. The Workflow page

A project has one working page. It has four numbered steps and three optional cards.

| | Card | What it does |
|---|---|---|
| 1 | *Zoom files* | brings transcripts and recordings into the locked store |
| 2 | *Draft the table* | lists the names in the transcripts |
| 3 | *Check the table* | the researcher decides what replaces each name |
| 4 | *Build the project* | anonymises, tidies and builds everything, unattended |
| optional | *AI Coding* | exports the anonymised copies, imports the codings |
| optional | *AI Gatehouse* | a dialogue with an outside AI that ends in a prompt |
| optional | *Export the project* | a read-only package for a co-researcher |

Steps 1 to 4 are the main line: this computer, real names, no outside AI. Step 3 is the one thing that waits for the researcher. The two optional cards about AI work on anonymised copies only; the third carries real names and recordings.

A line at the top of the page says what most needs doing now. One card is open at a time. Step 4 keeps a **bar of nine segments**: the eight parts of the run and *report*. Each segment is coloured by how its part ended, and a click on one opens what that part counted and a button to do it by itself. Everything the run makes is reached from that bar: the site under the *site* segment, the NVivo files under the *qdpx* segment.

The page can show where things stand in three ways, chosen for the computer on the Settings page: words and bars, a **factory picture** (a belt running through a station for each step and each part of the run), or both side by side. The picture is drawn from the same state as the bar and moves only while something is being done. `docs/HOWTO-workflow-page.md` and `docs/HOWTO-factory-picture.md` describe the page in use.

Every step answers the page with counts, and with the routine's own printed output, which may name files in the locked store. That output is for the researcher's screen only. The record kept in the project folder holds the counts and nothing else.

## 5. Step 1: Zoom files

*Add Zoom files from this computer* copies the files the researcher chooses into the store's `inbox`; the files can also be put there by hand. The page first offers the names alone (`inbox/offer`), then sends each file's bytes with its name in a header, so that no file name is in an address (`Handler.inbox_upload`, `Prepare.inbox_take`). A file is written under another name in a folder of its own and moved into the inbox only when every byte has arrived. Nothing is ever replaced.

*Sort the inbox* moves each file to the folder for its kind (`Prepare.sort`). The kind is decided from the file's name alone, in this order (`model.kind_of_download`):

1. a name containing `newChat`, or a file called `chat.txt` or `chat.vtt`: a chat, to `chat`;
2. any other `.vtt`: a transcript, to `raw`;
3. `.mp4`, `.m4v`, `.mov`, `.webm`: video, to `recordings`;
4. any other recording ending (`.m4a` and the rest): audio, to `audio`;
5. anything else is not Zoom's and stays in the inbox.

A file is moved, never copied, and never put in place of another of the same name. A chat file ends in `.vtt` as a transcript does, so the steps that read `raw` stop with a plain message while one is there (`Prepare.no_chat_in_raw`).

**Qualcite reads Zoom `.vtt` transcripts and nothing else.** For an interview with no Zoom transcript, a tool beside the program, `tools/word_to_vtt.py`, turns a Word transcript into a `.vtt` in Zoom's shape (`docs/HOWTO-word-transcript.md`).

**Recordings** are matched to interviews by file name: a recording's name begins as its transcript's does (`media.name_key`). The video is used where an interview has one, else the audio. The match is kept in `audit/media.json` in the locked store.

## 6. Step 2: Draft the table

Two things draft the table. Neither writes into it.

**Find the names** (`Prepare.scan`, which runs `app/pipeline/anon_table.py scan`) reads every raw transcript by rule and writes the review workbook, `Anonymisation_Review.xlsx`: a sheet of every speaker label and a sheet of candidate identifiers (capitalised phrases, e-mail and web addresses, phone numbers, dates). The researcher opens it in Excel and decides each row: replace and with what, keep, or ignore. Decisions already made are kept when the scan is run again.

**Add what the local model finds** (`app/draft.py`, `draft.run`) is optional. The language model on this computer reads the raw transcripts for what a rule cannot see. It reads in pieces of about 1,200 words, in two passes:

- **find**: what identifies someone, what kind of thing it is, which forms are one person or thing, and the normal form of a name;
- **mishear**: with the names already known for the whole study beside each piece, which words are mishearings of them. The first pass reads a piece alone, so a right form early and a wrong one late may never be seen together. The second pass ties them, across interviews as well as within one.

The model proposes; code decides what to make of it (`draft.work_out`):

- an item is kept only if its words are in the transcript as written;
- forms are tied into one person or thing only where that is safe: the model's own key within a piece, the same normal form, or a shorter form that stands as whole words in one longer form and no other;
- a wording counts as a mishearing of a name only if the two are alike enough by their letters (`draft.ALIKE`, 0.45), and the model can only choose the right form from the list of names it was given, so it cannot invent one;
- every replacement is written by code, by the conventions in `app/pipeline/references`: one marker for one person or thing across all interviews (`[third party 4]`, `[council A]`), never a name;
- what the table already holds is left out.

Everything the model finds becomes a **suggestion** for step 3. What it returned for each transcript is kept in `<locked>/draft` against the transcript's digest, the prompt and the model file, so an unchanged transcript is not read again and a stopped reading takes up where it stopped. After a change to the names in the table, the second pass asks only about the new names (`docs/HOWTO-mishearings-rerun.md`).

## 7. Step 3: Check the table

This is where the researcher decides. The card gathers, in one place, everything that puts a row into the table:

- **Build the table from my decisions** (`Prepare.build`) copies the decisions in the review workbook into the Anonymisation Table. It never changes an existing row.
- **Suggestions from the local model**: each shown in the sentence it stands in, with its sheet and replacement open to change, and *Accept* or *Reject*. *Accept all* takes every row still on the list. Each decision is recorded in `audit/second_look.csv` in the locked store before the row goes into the table, and a decision is refused if the record cannot be written.
- **Rows the local model added during the run** (section 8): each to be marked *Reviewed* or removed.
- **Add a row of your own.**
- **Corrections that need a decision**: a word from a turn corrected on the site that the table does not know (section 15).

Accepting a suggestion runs the same `add` on the table as a row of the researcher's own (`Prepare.add`), so the table's own refusals apply to both: a term already there with another replacement, or a replacement that is a real name.

**A participant is known by a code**, not a pseudonym: the code of the participant's group and a number (`SL2`), or `P` and a number in a project without groups. Qualcite gives the code when the table is built. `docs/HOWTO-participant-codes.md` covers changing one.

## 8. Step 4: Build the project (the run)

*Start the run* does the rest with nobody watching (`app/unattended.py`). It has eight parts, in this order:

| Part | What it does | Reads | Writes |
|---|---|---|---|
| *the model* | checks the model server; starts one if none is running | `config/model.json` | nothing |
| *mishearings* | the model reads every raw transcript for mishearings of the names in the table | `raw`, the table | rows in the table, marked as the model's and not reviewed |
| *apply* | anonymises and normalises every transcript from the table | `raw`, the table | `anonymised/*_anon.vtt`; `normalised`, `restore`, `audit` in the store |
| *tidy* | the model tidies the normalised wording, a piece at a time | `raw`, the table | `tidied` in the store |
| *twins* | makes each interview's anonymised twin from its tidied wording | `tidied`, the table | `work/twin` in the project; `twin` in the store |
| *project* | builds each source's text from its twin; carries codings across | `work/twin`, `anonymised` | `work/text`, the project file |
| *qdpx* | writes the anonymised `.qdpx` | the project | `qdpx/` |
| *site* | builds the site | the project, `twin`, `edits` | `web` in the store |

**Mishearings come before *apply*** so that anonymising runs once, and the anonymised transcript a twin belongs to is made from the same table as the twin.

**Rows the model makes in the run go into the table at once.** Nobody is there to ask. Each row is marked with its source (*local model*) and as not reviewed, and is listed in step 3 afterwards. Two things keep that safe. A wording that is also an ordinary word or name is applied only at the cues where it was found, never everywhere (the table's *Only at* column). And an export for an outside AI is refused while any such row is unreviewed (`handover.export_gate`); the site, which stays on this computer, does not wait.

**It can be stopped, and started again.** No part keeps a place of its own. Each is safe to run again and does again only what has changed: the model's answers are kept as they arrive, and the other parts give the same result from the same table and the same answers. So "take up where it stopped" is: run it again. `qualcite.py run "project" --only PART`, or a click on a segment of the bar, does one part by itself; that is not counted as a run.

**If the model server falls over**, a server Qualcite started is started again (up to five times in a run) and the part goes on from what was answered. A server Qualcite did not start is not its to restart: the run stops and says so.

**What a run records.** In the project folder, a record of numbers. In the locked store, `run/record.json`: for each run, when, how long each part took, the counts, the model file and its SHA-256, the server's build and command (the key is not in it), the names of the prompts, the seed, the size of piece and the bounds of the checks. This is what a methods section needs. No wording from an interview is in either. The *report* segment of the bar shows the totals: pieces kept and reverted and by which check, the share of words changed, rows added for mishearings, twins made, possible leftovers.

Windows is kept from sleeping while a run lasts. `docs/HOWTO-run-progress.md` describes the progress bars.

## 9. The Anonymisation Table

`Anonymisation_Table.xlsx` is one workbook that serves two jobs: setting each wording to its normal form, and replacing it. It is kept in the locked store, because it maps real names to their replacements, and it exists so that anonymised data can be audited back to the raw data.

Its sheets:

- **Researchers** and **Participants**. A participant's row holds the participant code, the canonical real name, the variants of the name found in the transcripts, and the interview date.
- **Organisations, Places, Third parties, Roles and descriptions, Dates, Contacts**: a wording as it appears, and its replacement.
- **Retained verbatim**: a name that is kept, with the reason.
- **Normal forms**: a wording that is kept and replaced by nothing, with its right form. This is for a mishearing of a term that is not a name, or of a public name.

A row on the replacement sheets may carry four more columns. *Normal form* is the correct form of the name the row's wording stands for; rows that share one are one person or thing. *Source* says where the row came from (scan, local model, researcher). *Reviewed* is for a row the model made. *Only at* limits a row to the cues listed (`file#cue; file#cue`).

Rules the table keeps:

- **Capitals.** A term that starts with a capital must match that capital. That is what tells the surname "Cross" from the word "cross". The rest of a term matches in any case.
- **A normal form is itself a wording of its row.** Once a mishearing reads as its normal form, the normal form still gets the row's replacement. So the normalised wording is anonymised to exactly what Zoom's wording is anonymised to.
- **Groups are the project's own.** The researcher defines them (a short code, a label, the name of its Set in the `.qdpx`). A project may have none. Qualcite never assigns a group and never infers one; a source with no group is reported.
- **Kept in order.** Every sheet is sorted alphabetically each time Qualcite writes the table. The sorted order is kept only where the table then says exactly what it said before; a sheet whose order decides which of two rows wins is left as it stands.
- **Backed up at every change.** Dated copies go to `backups` in the store. They are thinned, never deleted: every copy of the last 7 days stays, then the last of each day to 90 days, then the last of each month; the rest move to `backups\archive` (`model.thin_backups`).

The routines that read and write the table are in `app/pipeline` (`anon_table.py`, `anonymise_vtt.py`) and need the package `openpyxl`. `model.Prepare` runs them as separate processes with the locked store as their working folder.

## 10. The local language model, and how it is shut in

The model is llama.cpp's server (`llama-server`) with a model file in GGUF form. The model Qualcite was measured with, and which `Setup.cmd` installs, is `Qwen3.5-9B-Q4_K_M.gguf`; the measurements are in `docs/PHASE-0.md`. Another model file is not refused, and the Settings page says whether the file the server has loaded is that one.

The model reads real wording, so four things keep it on this computer.

**One module makes the connection.** `app/localmodel.py` is the only module of `app/` that makes an outgoing connection, and the only address it will talk to is a model server on the same computer:

- the address must begin `http://` and its host must be `127.0.0.1`, `::1` or `localhost`;
- every address that host resolves to must be a loopback address;
- the connected socket's own peer is checked again;
- no proxy is used, whatever the computer's settings say;
- a redirect is an error and is never followed;
- every call has a timeout.

**A key.** A model server started without a key answers any program on the computer, and any web page open in a browser on it. So Qualcite makes a key, keeps it in `config/model.json` and alone in `config/model-key.txt`, sends it with every request, and starts the server so that it reads the key from that file. The key is never typed, never on a command line and never on screen. Before any wording is sent, `localmodel.ready` checks that the server is answering, accepts the key, and **refuses a request that carries no key**. A server that answers without one is not given real wording.

**The words the server is started with** (`modelserver.command`):

| Switch | Why |
|---|---|
| `--host 127.0.0.1` | it listens on this computer only |
| `--offline` | the server's own switch against any use of the network |
| `--no-webui` | its chat page is off |
| `--no-slots` | the page that shows what a slot is working on is off: it would show a transcript's wording to any program that asked |
| `--api-key-file` | the key is read from a file |
| `-c 16384 -np 1` | the context and single slot the model was measured with |

**Where its files are.** The server's program and the model file may not be in a OneDrive folder (`modelserver.check_paths`).

A server already running at the configured address, that takes the key and refuses without it, is used as it is found and never stopped. Otherwise Qualcite starts one for the work in hand and stops it afterwards. It stops only what it started.

Every question is asked at temperature 0 with a fixed seed, with the model's "thinking" off, and with the answer held to a JSON schema where one applies. The working prompts are text files in `app/prompts`, one file for each version (`find-1`, `mishear-2`, `tidy-2`, `twin-note-1` are in use). A prompt file is never edited once used; a change is a new file, and the record of each run names the prompts it used.

The card *The local model* on the Settings page says whether the model is ready and how its last use went, and *Test the model now* starts the server, makes four checks (set up; answering; takes the key; refuses without it) and stops it.

## 11. Tidying, and the checks every answer is put to

Zoom's wording is full of repeats, false starts and broken sentences. The *tidy* part has the model clean it, and trusts nothing it returns (`app/tidying.py`, `app/tidy.py`).

For each raw transcript:

1. **The table is applied first.** Every wording of the table is set to its normal form, so what is tidied is the normalised wording.
2. **The cues are cut into pieces by code.** A piece is one speaker's, is about 40 words where the turn is longer than that, and ends at the end of a sentence wherever Zoom's cues allow. A small piece means that one failed check loses little.
3. **Every wording of the table in the piece is hidden behind a token** (`@@M3@@`) before the model sees it (`tidy.hide`). The model cannot respell, drop or "correct" a name the researcher has settled, and it never has to be trusted with one.
4. **The model is given one piece**, told which tokens it holds, and returns plain wording.
5. **The answer is put to every check.** Where all pass, the tokens are put back (`tidy.show`) and the model's wording stands. Where any fails, the piece stands exactly as the normalised transcript has it. The model's wording is never partly used.

The checks, each with a name that the report counts by (`tidy.CHECKS`):

| Check | What it requires |
|---|---|
| an answer that can be used | there is an answer, and it has a row for the passage |
| answer within its length | the model was not cut off |
| cues accounted for | no row is empty or runs across a change of speaker |
| placeholders intact | every token and marker is there, the same number of times, and none invented |
| shrinkage within bound | at least 60% of the words remain |
| nothing left out | no more than a quarter of the spoken words are missing |
| nothing added | no more than a quarter of the answer's words are new |
| negations kept | the same negations, the same number of times |
| numbers and quantities kept | the same numbers, written as they were said |
| no new capitalised word | no capitalised word that was not in the passage |
| alignment with the recording | the order of the words is close enough to keep the transcript in step with its recording |
| no run of new words | no more than three new words in a row |
| a short passage kept as said | under eight words: at most one new word, and at least half the words still there, in order |

A piece of fewer than four words is not sent. A piece that already holds something written like a token is not sent either, and is counted.

The tidied wording goes to `<locked>/tidied/<raw file name>.json`, with what each check decided. The model's answers are kept there too, against the exact words asked, the prompt and the model file. A piece already answered is not asked again; after a change to the table only the pieces the change touched are asked again.

## 12. Anonymised twins, the project's text, and the exact map

A **twin** is the anonymised copy of an interview, made from its tidied wording (`app/twin.py`):

```
<locked>\tidied\<raw file name>.json      tidied wording, real names and all
        |
        |   anonymise_vtt.anonymise_cues: the anonymising function, one row at a time
        v
<project>\work\twin\<name>_anon.json      the twin: anonymised wording only
<locked>\twin\<name>_anon.vtt.json        for each row: the real wording, the anonymised
                                          wording, the speaker as Zoom labelled them,
                                          and exactly what was replaced and where
```

**The map is exact because nothing is matched afterwards.** The twin is made by replacing, and every replacement is written down as it is made. So for every row there is an exact map between positions in the anonymised wording and positions in the real wording (`restore.Twin`, `restore.Map`). Everything the site does rests on that map: it shows the real wording, takes a selection in it, and stores the coding in anonymised positions. No real wording is ever written to the project folder to do so.

**The project's text** of an interview is built from its twin (`sources.bring_in`), or from Zoom's own turns where the interview has no current twin; in that case the real wording is put back from the record anonymising keeps in `restore` (`restore.Record`). When a text is replaced because the transcript was anonymised or tidied again, the codings are carried to the new wording by aligning old and new, turn by turn and word by word (`text.Carry`). The old text goes to `backups/texts`, and a coding that cannot be placed is listed in `backups`, never dropped silently.

**The same function everywhere.** The run's *apply* part, the twins, a turn corrected on the site and a code's name typed on the site all pass through one anonymising function (`anonymise_cues`). There is one place where "what the table replaces" is decided.

## 13. AI Coding: an outside AI codes anonymised copies

This card is optional. Its one job is a first pass at coding, on anonymised text. The main program never contacts an AI: it writes files, and reads files back.

**Write the AI export** (`qualcite.export_do`) first checks what holds an export:

- a row the local model added that the researcher has not reviewed;
- a suggestion from the local model not yet decided.

Either refuses the export with the reason. Then the names of codes, their descriptions and the codings' notes are put through the table (`edits.sweep`), since they were typed on the site where real names are in view. Then `exchange.ai_export` writes, in `ai_export/`:

| File | What it holds |
|---|---|
| `turns/<interview>.txt` | the interview in numbered turns: time, `P` or `R`, speaker, what was said |
| `codebook.md` | the existing codes, with descriptions and counts |
| `HOW-TO-CODE.md` | the instructions an AI is told to follow |
| `codings.template.json` | the form the answer is to take |
| `export.json` | a fingerprint, so the page can say when the export is behind the project |
| `about.json`, `holds.json` | for Gatehouse (section 14) |

**Two routes out.** With an AI that can be given a folder, the researcher gives it the project folder and one sentence, which names the instruction file. With an AI that cannot, the card prepares each interview in sections of about 2,500 words, each carrying its own rules and the codebook, to copy and paste; the reply is pasted back into the page (`app/paste.py`). Which route is offered is one setting of the project (`route`).

**Import codings** (`exchange.ai_import`) places each coding by its words: they must be found in the turn it names, and the turn must be a participant's. A code must be in the codebook or declared in the answer, so a misspelt code is reported, not quietly made. A coding that cannot be placed is listed and left out. An AI's codings are recorded under a name of their own (`Claude (auto)` until changed in the project's settings; `<AI's name> (auto)` for the paste route), so they are always told apart from a person's.

**An optional check of the twins first** (`app/secondlook.py`). Before an export, the researcher may have the local model read each twin and list anything that could still identify someone. What Qualcite itself wrote (markers, participant codes, the table's replacements) is taken off its list by code. What is left is looked up in the raw transcript and, where found as written, comes to step 3 as a suggestion. It is the researcher's choice, not a gate: the export does not wait for it, and each export records in numbers how many twins had been checked.

## 14. Gatehouse and its wall

Gatehouse is for a different job from coding: working out a good prompt. The researcher has a dialogue with an outside AI, by API, about the project. The dialogue ends in a detailed prompt, which the researcher copies into their own subscription AI. That AI does the work on the anonymised collection, and its answer is pasted back into Qualcite. So API use, which is charged, is kept to the dialogue. `docs/HOWTO-gatehouse.md` describes it in use.

There are four kinds of prompt: theme development, a question of the data, reorganising the codebook, and improving the coding prompt.

### 14.1 What is sent

Every turn of a dialogue sends Gatehouse's instructions, the study's description as the researcher typed it, the codebook, numbers about the collection, and the dialogue so far. **Transcript text is sent only where the researcher adds it** (a named interview, or the passages coded to a code), with its words counted and shown before the send. It is never sent while the export is held: the main program writes `ai_export/holds.json` (two whole numbers: rows not reviewed, suggestions not decided), and a missing file holds.

What the researcher types is sent as typed and is not checked for real names; the page says so beside the box. Nothing in a dialogue is checked against the transcripts.

Each dialogue is kept, dated, in `<project>/gatehouse/dialogues/<date-time>-<kind>/`, with each prompt written from it. Qualcite adds a fixed **return form** to the end of every prompt; the dialogue cannot change it and editing does not remove it.

### 14.2 The wall

Gatehouse is given two folders of the project and no other path: `ai_export`, which it only reads, and `gatehouse`, the only place in the project it writes. It knows nothing of the locked store, the machine file or the table. `gatehouse/wall.py` then makes Python itself refuse, for as long as Gatehouse runs:

- **files**: reading anywhere but its own program folder, those two folders, its settings folder and Python's own files; writing anywhere but its own folder in the project and its settings folder; and any file in those folders that is also a file somewhere else under another name (a hard link);
- **addresses**: looking up or connecting to any address but the one in its settings; listening anywhere but `127.0.0.1`;
- **programs**: starting any other program.

The wall is an audit hook (`sys.addaudithook`), which Python calls before each of those acts and which cannot be removed in the same run. A refusal is counted; no path or address is written anywhere.

**The wall is by construction, not by the operating system.** Both programs run under the same Windows account. A separate account or a sandbox would enforce it; Qualcite does not claim that.

### 14.3 The one connection out

`gatehouse/outside.py` is the only file of Gatehouse that speaks beyond this computer, and it speaks to one address. The address must begin `https://` and be a host and optional port only: no name and password, no path, no query. The provider's certificate must be good for that host. No proxy is used. A redirect is an error. The API key is sent in one header to that one address and appears nowhere else: not in an error, not in what a call returns. (Plain `http://` is accepted for an address on this same computer only, which is what the checks' stand-in for a provider uses, since no check may make a paid call.)

### 14.4 The two programs never connect to each other

What passes between the main program and Gatehouse (`app/gatehousedoor.py`):

- the command, which names the two folders (and the settings folder where one was chosen);
- one line Gatehouse writes when it has started: its port, or why it did not start;
- a ticket for its page, asked for and answered down the same pipe (section 19);
- the closing of Gatehouse's input, which tells it to stop.

Gatehouse's settings (provider, address, model, the API key) are set on Qualcite's Settings page, but the main program never reads or writes those files. It runs `gatehouse.py --settings` once for each thing asked: one line of JSON in, one line out, behind a wall that allows the settings folder and the one address. The key passes through and is kept nowhere in the main program.

**The key belongs to its address.** When the provider or the address changes, Gatehouse forgets the saved key before the new address is kept, and it must be typed again (`Settings.set`). A key is saved only for the provider and address the card was showing. Otherwise anything able to change the address could have the key sent to an address of its choosing.

### 14.5 What comes back: *Answers from your AI*

The paste box belongs to the main program (`app/answers.py`). It reads one answer, for one kept prompt, in one of three return forms:

- **themes, memos and notes** (`themes-1`): kind, heading, a brief summary, body, and cited passages, each with a participant code, a time and the words quoted. Kept as they are. **The words quoted are not checked**: the researcher checks them.
- **codebook changes** (`codebook-1`): new, rename, describe, move, merge. Applied at once, all or none, after a dated copy of the codebook and its codings is kept in `backups/codebook`. No change removes a coding: two codes made one keep one coding with both notes joined. *Roll back the codebook* restores a copy, after first keeping a copy of the present, and carries over later coding whose code is in the copy. Copies are never deleted.
- **codings**: the form the coding import already reads, imported the same way.

What does not fit is refused with a plain reason and nothing is changed. What fits is kept as a dated file beside the prompt that produced it.

## 15. The site

The site is the place where interviews are read. It shows each interview in its tidied wording **with real names**, so it is written in one place only: the folder `web` in the project's locked store (`model.check_site_place`). It is for the research team on the researcher's computer. Every page says at its top that it holds real names and is not to be shared, published, or pasted or shown to an AI.

### 15.1 The pages

Built by `app/sitebuild.py` from the same picture of the project the `.qdpx` is written from (`qdpx.picture`), with the real wording put back (`sitebuild.restored`). So the site and the file cannot disagree about a passage.

| Page | File |
|---|---|
| Overview | `index.html` |
| Corpus: every interview, with the participant's real name beside the code | `corpus.html` |
| An interview: turns, coded passages marked, the player | `sources/<name>.html` |
| Codebook | `codebook.html` |
| A code: every passage coded to it | `codes/<name>.html` |
| Groups: each code against each group (only where the project has groups) | `groups.html` |
| Search | `search.html` |
| Themes (once anything has been pasted back) | `themes.html`, `themes/<name>.html` |
| Ethics, About | `ethics.html`, `about.html` |

`app/sitekit/` holds what every site carries: its styles, the player (`site.js`), coding and correcting (`code.js`), the group filter and the search. The pages load only their own files, by addresses relative to the site. Nothing is fetched from anywhere else.

**No path in the site.** An interview's page holds the interview's id and nothing else about its recording: no file name, no folder, no key. The site's folder says which project it was built for, by id (`qualcite-site.json`); where the project folder and the locked store are is read from the machine file. So a copy of the site's folder names no recording and no place.

**Built when asked, and replaced whole.** The run builds the site; *Build the site again* builds it by itself. A build is written beside the folder and moved into place, and the earlier site is put back if the move fails. Everything in `web` is Qualcite's to replace: a folder with files in it and no marker was not made by Qualcite, and a build refuses it.

### 15.2 The site's own program

`Open-site.cmd` in the site's folder (or *Open the site* on the Workflow page, which starts that same file) starts `app/siteserve.py`. It then does what pages on a disk cannot:

- **Shows the project as it is now.** Each page is made afresh from the project, and made again only when the project, a text, a correction, a pasted answer or the table's names have changed. Where the pages in the folder are older than the project, a line at the top says that coding and corrections are saved and offers to update the pages in the folder.
- **Plays the recordings**, by interview id, from the locked store, with range requests so that a click on a time plays from there. The turn being spoken is marked and followed. On the Search page a hit is read in context in a pane and can be played from there.
- **Takes coding.** A passage is selected in the real wording; the program maps its two ends to the anonymised text and stores the coding there (`restore.Map.span_to_anon`). Only the two numbers and the code cross. On the Codebook page a code is added, renamed, described, moved, coloured, merged or deleted. Each change is saved in the project file and the `.qdpx` follows a moment later.
- **Takes corrections** (below).
- **Archives and restores themes.** The marks are kept in the project file, so they survive a rebuild.

Opened straight from `index.html` on disk, the pages are as last built: readable and searchable, silent, and not codable.

### 15.3 Correcting a turn against its recording

*Correct* under a turn's speaker opens its words in a box (`app/edits.py`). Two things are kept: the wording as typed, with real names, in `<locked>/edits`, shown on the site at once; and its anonymised form in `work/edits` in the project.

**A correction crosses only through the table.** The typed turn is given to the anonymising function as one more cue of its own transcript, and what that function writes replaces the turn's text in the project.

**What holds a correction.** If the typed turn brings in a capitalised word (or an e-mail address, web address or phone number) that the table does not hold and that is not already in the interview's anonymised text, nothing crosses. The correction stays in the locked store, the page says so, and step 3 lists the word for a decision: *replace* (a row goes into the table and the correction crosses with the word replaced), *keep* (an ordinary word, which may cross), or *ignore* (the correction stays on the site only). **A name typed without its capital is not caught**, as it is not caught anywhere else in Qualcite.

A correction is written into the interview's twin and stays through later runs. After the table changes, every correction is put through it again (`edits.recross`). Codings in a corrected turn are placed again by their words; one that cannot be placed is named on the page and listed in `backups`. A correction whose turn the transcript has since changed under it is set aside and counted, not applied.

**Codes and notes typed on the site** go through the table too before they are kept (`edits.through_table`), and the page says in one line when something was replaced. Only what the table holds is replaced: a name the table does not hold passes. A capitalised word is not held back here as it is in a corrected turn, since the names of codes are full of them.

### 15.4 The Themes page

Themes, memos and notes pasted back through *Answers from your AI* appear on every built site: a landing page of the entries not archived, and a page for each with its body, its cited passages and the prompt that produced it. A cited passage is linked to its turn by participant code and time alone, found in the anonymised picture (`sitebuild.find_turn`). Participants appear by code, as pasted; nothing is restored into a theme.

### 15.5 The words on the site

The site's title, the Overview's introduction and the Ethics and About pages are the researcher's, kept in the project file and edited on the Workflow page from a neutral template. They are plain text: blank lines make paragraphs, `##` a heading, a hyphen a list item. Everything is escaped, so nothing typed there can run in a page. A built site carries no licence.

## 16. The `.qdpx` files

**The anonymised file** is `<project>/qdpx/<project name>.qdpx`: one fixed file, replaced each time, holding the anonymised text of every source, the codebook, the codings, and a Set for each participant group (`app/qdpx.py`).

- **Kept current by itself.** Every change made through the workflow or the site touches a timer; 1.5 seconds after the last change the file is built in the background and compared, by fingerprint, with the last one written. It is written only if it differs, under another name first and then moved into place, so no half-written file ever has the file's name (`qualcite.Keeper`, `siteserve.Desk.touch`).
- **The same identities every time.** Every GUID is the item's own id or made from it, so a source, code, passage and coding are the same things from one writing to the next.
- **Checked against the standard.** Each file is checked against the REFI-QDA schema (`app/pipeline/schema/Project.xsd`) by `qdpx_validate.py`, which needs the package `lxml`. Without it the file is still written and is reported as not validated.

**Reading back is narrow.** *Bring codes and codings back from a `.qdpx`* reads a file's codebook and codings onto sources already in the project, and nothing else (`qdpx.read_back`). A source in the file is used only if its text is the project's text for that source, line ends and a byte-order mark aside (NVivo rewrites both). No source is ever added, no text replaced, nothing removed. A code that differs in the returning file keeps Qualcite's version. A file with a document type declaration, or larger than the limits in `qdpx.py`, is refused.

**The NVivo file with recordings** is written only by its button, never by the run: `<locked>/nvivo/<project name>_NVivo_identifiable.qdpx` (`app/nvivo.py`). It is made from the same picture as the site: each interview in its real wording, linked to its recording where it lies in the locked store (never copied into the file), with a transcript in rows tied to their times, the codings, a Case for each interview and a Set for each group. A transcript is stored in parts of at most 30,000 characters, a limit of NVivo's. This file is identifiable and is **never read back**: codes and codings return to Qualcite through the anonymised file only.

## 17. A package for a co-researcher

The last card, *Export the project*, writes a **package**: a read-only copy of the site with the recording of every interview, as a dated folder and a zip, that a co-researcher unzips on their own Windows computer (`app/bundle.py`; the command is `bundle`). `docs/HOWTO-bundle.md` describes it in use.

- **No program inside.** It needs no Qualcite and no Python. `LAUNCH.cmd` makes a shortcut on the co-researcher's computer and opens the first page; a page plays its recording from the package's own `media` folder.
- **Read only.** Nothing in a package can be changed, so nothing that would change something is in its pages: no coding, no *Correct*, no archive buttons, no word of Open-site or the locked store. `code.js` is not in it at all.
- **What is in it:** `LAUNCH.cmd`, `README.txt`, `bundle.json` (date, version, approval, holders, counts and a SHA-256 of every file), an icon, and `site\` with the pages and `media\<id>.<ext>`.
- **What is never in it:** the project folder, raw transcripts, the table, the review workbook, the store's working folders, the model and its key, Gatehouse and its key.

A package holds real wording and recordings, on another person's computer, and cannot be recalled. This is the one deliberate exception to "identifiable material stays in the locked store". So two things are required before one is written and are printed on every page: **the ethics approval reference** (entered once on the Settings page, card *This project*) and **who may hold the copy** (typed for each package). The record of packages written is kept in the locked store (`audit/bundles.json`), because it names people and folders.

## 18. The rules Qualcite enforces

Each rule below is kept by code and has checks that fail if it is broken. The checks run on an invented study (`tools/make_synthetic_study.py`), never on a real one.

### 18.1 The two places stay apart

- A locked store must be a folder directly inside `Qualcite-locked` in the OneDrive folder. The project folder cannot be the OneDrive folder, `Qualcite-locked`, anything inside it, or anything that contains it (`model.check_places`). Paths are compared after resolving `subst` drive letters, junctions and letter case (`model.canon`), so `O:\Research` and its OneDrive path are the same place.
- A raw transcript, a recording or an anonymisation workbook found in the project folder stops a step, with an instruction to move it out (`model.find_identifiable`, `Prepare.guard`).
- A site is written only in `web` in its project's locked store. A package is never written into the project folder.
- The modules that prepare material for an outside AI (`handover.py`, `paste.py`, `exchange.py`, `answers.py`) work on the project folder alone and never ask where the locked store is.

### 18.2 The network

- All three programs listen on `127.0.0.1` only.
- In `app/`, only `localmodel.py` makes an outgoing connection, and only to a model server on this computer (section 10). The one other connection is the question a second start puts to `127.0.0.1`, whether Qualcite or the site is already running. `tests/test_localmodel.py` fails if any other module of `app/` gains the means to connect, and if any socket leaves the computer while the client works, whatever the proxy settings.
- In `gatehouse/`, only `outside.py` connects, to one address (section 14). Nothing in `gatehouse/` imports from `app/`, nor `app/` from `gatehouse/`. `tests/test_gatehouse.py` holds this, and tries the wall from inside in a process of its own. Its checks run against a stand-in provider; none makes a paid call.
- In `updater/`, the one file `updater.py` connects, over `https` only, to GitHub's API (`api.github.com`) and to the one host GitHub passes a release's download on to (`release-assets.githubusercontent.com`); any other redirect is refused. It runs only when the researcher presses the link on the Settings page, sends no key, no identifier and nothing of any project, and is never given the path of a project, a locked store or a settings file. Unlike the other two connections it honours the computer's proxy settings, since a university network may need them. Nothing in `updater/` imports from `app/` or `gatehouse/`, nor they from it. `tests/test_updater.py` holds this; its checks run against a stand-in for GitHub on this computer, which the updater accepts only where the stand-in's own file is in the program folder (a release has no `tests` folder). This is the third exception to "no network", after the local model and Gatehouse, decided on 24 December 2026 (section 22).
- No page of Qualcite, Gatehouse or a built site loads a script, font or image from anywhere else.
- `Setup.cmd` uses the internet only while it runs.

### 18.3 The project folder cannot lead anywhere else

The project folder is the one an AI may be given, perhaps with leave to write in it. So what is in it cannot be trusted to say where a file is.

- **The shape of the project file is checked each time it is read** (`model.check_sources`): a source's id is letters, digits, `_` and `-`; its transcript is a bare file name ending `.vtt`; its text is `work/text/<id>.txt`. Anything else and the project is not opened.
- **Every path in the project folder is made by `Project.path`** (`model.own_path`), which walks down from the project folder and refuses a symbolic link or junction on the way, and a file that is also a file elsewhere under another name (a hard link). A file is looked at once more when open (`model.check_open`).
- **Nothing is written through a link.** A file is written under another name beside it and put in its place, and whatever already has that other name is taken away first (`model.write_text`, `write_json`, `clear`). A new writer in a project folder must use these.
- **Gatehouse** is not started on an `ai_export` or `gatehouse` folder that is a link.

Refusals are loud and nothing is written. `tests/test_security.py` holds these.

### 18.4 An outside AI is held back until the table is settled

An export, and the sending of transcript text from Gatehouse, are refused while a model-made row is unreviewed or a suggestion is undecided (sections 13 and 14).

### 18.5 Dependencies are few

The app uses the Python standard library. Two packages are used, inside `app/pipeline` only: `openpyxl` for the table and `lxml` for schema validation. The pages are plain JavaScript with no build step. `docs/security/` holds the list of parts.

## 19. Who is let in

Answering on `127.0.0.1` keeps other computers out. It does not keep out **another program on the same computer**, or **a page of another website open in a browser there**: either can ask `127.0.0.1` for a page. A site's pages hold real names, and the workflow's key opens step 3's list and a folder picker. So each program lets in only the window it opened itself (`app/entry.py`).

**A ticket.** Each time a program opens a window or a browser, or prints its address, it makes a long random word and puts it in the address: `/enter?t=<ticket>` (a site: `_qualcite/enter?t=`). A ticket is good **once**. One given to a browser runs out after 90 seconds if never used; one printed in a console after ten minutes.

**What a ticket gives.**

- *The workflow and Gatehouse:* the page with this run's **key** in it. The key is a random word made at each start; every request but the interface's own files and a ping must carry it in a header (`X-Qualcite-Key`; the workflow also takes it in the address of a download, which a page cannot give a header). The page keeps the key in the window's own **session storage**, which the browser keeps apart for each port.
- *A site:* its **place**, a long random word made at each start that is the first part of the path of everything the site serves (`/<place>/index.html`). Nothing of the site is served outside the place: no page, script, style, recording or state. The pages' links are relative, so they carry the place with no change to any page.

**The landing.** The ticket's address does not give the workflow's page itself. It answers a good ticket with a redirect, once, to a **landing** (`/in/<a long random word>`), and the landing gives the page with the key as often as it is asked for 20 seconds (`entry.Landings`). The reason is practical: Edge, started on an address in a profile it has used before, can load that address a second time at once. Without the landing, that second load would present the ticket again and be taken for another program. The landing is told only to whoever presented the ticket and is on no command line. Gatehouse's page is let in the same way, by its own copy of the code. A site needs no landing: its ticket's address already sends the browser on, into the place.

**No cookie is used anywhere, and none may be added.** A browser sends a cookie for `localhost` to every port of the computer, so any other program listening there would be handed it as soon as the browser was pointed at that program. The place is in the address instead, which the browser sends to nobody else (`Referrer-Policy: no-referrer`).

**A ticket used twice.** Windows shows the address a browser was started with to other programs of the same account, so another program can read a ticket and use it before the browser does. That cannot be prevented from here. It is noticed: when a spent ticket is presented again, something else used it first. The workflow or Gatehouse then **changes its key**, a site **moves to a new place**, each throws away its unused tickets, and the browser is told so in plain words. The researcher starts the program again.

**A second start.** Starting a program that is already running cannot let a browser in, having no ticket to give. It asks the running program to show itself, and the running program opens its window again at an address with a ticket of its own. So that no other program can have a ticket made at will, the request must carry **this run's word**: a random word the running program keeps in a file under `%LOCALAPPDATA%\Qualcite\run`, which the second start reads (`entry.keep_word`, `read_word`). The one asking is told only that it was done.

**The consequence the researcher sees:** a bookmark, a typed address or an address copied from another window does not open Qualcite, a site or Gatehouse. It shows a plain page that says how the program is opened.

**Other checks on every request.**

- The `Host` header must name this computer at the program's own port.
- A request that changes anything must carry a header that a form on another website cannot send (`X-Qualcite: 1`; on a site, `X-From-Site: 1`). On a site it must also come from a page in the place, and where the browser says where the request came from, that must be the site's own origin.
- Every answer carries `Cross-Origin-Resource-Policy: same-origin`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` and a `Content-Security-Policy`: scripts from the program itself only, nothing fetched from, sent to or framed by anywhere else (`entry.headers`; Gatehouse sets the same itself).

That policy has a consequence for anyone changing the pages: **no inline script or inline event handler may be added to a page.** The one script written into a site's Search page is allowed by its hash.

A package, and a site's page opened from disk, have no program behind them and none of this applies to them.

## 20. What Qualcite does not defend against

This section is to be read as plainly as it is written. Nothing in this document says that Qualcite is secure. What was tested, on an invented study, and what was not, is in `docs/security/`.

- **A program running under the researcher's own Windows account** can read the researcher's files directly, the locked store included, whatever Qualcite does. Section 19 stops reading by accident, by another website, and by a program that asks addresses and starts browsers. It does not stop a program that reads files or other programs' memory, which is to say malware.
- **Gatehouse's wall is by construction.** It is Python refusing its own acts, not the operating system refusing a process.
- **Between a check and a use there is a moment.** A program able to write in the project folder at exactly that moment is the malware above.
- **What the researcher connects to an AI.** The protection of the two places depends on the project folder being what is connected, never the OneDrive folder, a drive letter that stands for it, or `Qualcite-locked`. Qualcite cannot enforce that.
- **Only what the table holds is replaced.** A name the table does not hold stays in the anonymised text. The scan, the local model and the researcher's reading are what find names; none is complete. The model was measured to miss some things, in particular a mishearing that came out as an ordinary first name in an interview where someone really bears that name, and a role that fits one person.
- **A name typed without its capital** is not caught in a corrected turn.
- **What is typed into Gatehouse** (the study's description, the dialogue) is sent as typed.
- **Words quoted in a pasted theme** are not checked against the transcripts.
- **Earlier copies.** The project folder's `backups` hold earlier copies of the project file and of texts. After a missed name is put right, those copies, and an earlier AI export already given out, still hold it.
- **Recordings are not anonymised.** A real name spoken aloud is heard.
- **OneDrive.** The locked store is synchronised by OneDrive under the institution's arrangements. Gatehouse's API key, kept in its default folder, is synchronised with it.
- **Edge.** What Microsoft Edge itself sends to Microsoft is not Qualcite's to control; the switches it is started with reduce it.
- **An update is as trustworthy as what GitHub publishes under the repository's name.** The SHA-256 check shows that the download is the file GitHub published; it does not show that the file is good. Whoever could publish a release there could have it installed on each computer whose researcher pressed the link twice. The link *What has changed* is there to be read first.
- **A check for a newer version tells GitHub this computer's internet address,** and that the question came from Qualcite's updater. Nothing else is sent, and nothing is asked until the link is pressed.
- **A package** leaves the researcher's hands and cannot be recalled.
- **Anonymised is not unidentifiable** (section 1).

## 21. Settings, and the words the researcher can change

Settings live in three places, by what they are about.

| Where | What |
|---|---|
| The project file (`settings`) | the researcher's name as coder; which speaker labels are researchers; the name an AI's codings are recorded under; the copy-and-paste AI's name and optional address; the coding route; the ethics approval reference |
| The machine file (`config/projects.json`) | the OneDrive folder; each project's folder and locked store on this computer; how the Workflow page is shown; the folder chosen for Gatehouse's settings |
| Their own files | the local model (`config/model.json`); Gatehouse (`settings.json` and `key.txt` in its settings folder) |

The machine file and the model's files are this computer's own. They are not version-controlled and are never part of a release.

The Settings page has a card for each: *This project*, *Participant groups*, *The locked store on this computer*, *The local model*, *Gatehouse: the outside AI*, *Workflow Page User Interface*.

**The words of the pages are not in the code.** The headings, sub-headings, words on buttons, short labels and pop-ups of the Projects, Workflow and Settings pages are entries in one plain text file, `app/ui/wording.txt`: a name in square brackets, then its words.

```
[step1.heading]
Zoom files
```

Help is kept the same way in `app/ui/help.txt`. The researcher edits either in a text editor and reloads the page; Qualcite is not restarted. A name missing from the file shows on the page as that name in square brackets. `app/wording.py` reads the files and gives the page each entry as HTML. Sentences put together from counts, Gatehouse's own page and the site are not in these files. New fixed words go in the file: `tests/test_wording.py` fails otherwise. `docs/HOWTO-wording.md` says how.

Two buttons in the top bar make Qualcite's own pages smaller or larger, from 50% to 200%, remembered on the computer.

## 22. Setup, updates and releases

**Setup.** From a release zip, unzipped outside OneDrive, `Setup.cmd` runs `tools/setup.ps1`. For the Windows user only, with no administrator rights, it installs whatever is missing: Python 3.13 with `openpyxl` and `lxml`; llama.cpp's server; Microsoft's Visual C++ runtime files beside the server where Windows lacks them; the model file; and ffmpeg (used only by `tools/word_to_vtt.py --audio`). Each download is pinned at the top of `setup.ps1`, and the server and model are checked by SHA-256. It then tells Qualcite where the server and the model are, maps `O:` to OneDrive where that letter is free, puts a shortcut on the Desktop, and starts the model once to see that it works. It refuses to run from inside OneDrive, is safe to run again, and writes a log with no research data. `docs/HOWTO-setup.md` describes it.

**Updates (6.5.0; the link on the Projects page since 6.6.0).** The first entry on the Projects page, above the list of projects, is the link *Check latest version*: an update is of the program and not of a project, and no project need be open to make one. The Settings page has one line that points to it. Nothing else about updates is anywhere, and nothing is asked of GitHub until the link is pressed: no check at start, no timer.

- **The first press checks.** The workflow runs `updater.py check` (`app/updatedoor.py`, which makes no connection itself). The updater asks GitHub's API for the latest published release of the repository (drafts and pre-releases do not count) and compares its number with this copy's, as numbers, so that 6.10.0 is later than 6.9.0. A copy that is newer than the latest release has the latest version; nothing ever goes backwards. With no internet the question is given up after six seconds and the page says that it could not check and that nothing has been changed.
- **The second press updates.** The page sends nothing with either press that is used: no version, no address, no path. `updater.py fetch` asks GitHub again, downloads the release's zip to a temporary folder, checks its SHA-256 against the digest GitHub gives for that file (no digest, or no match: stop), and unzips it into a dated folder, `updates/<date>_<old>-to-<new>/new`, refusing the whole zip if any entry would land outside that folder or names `config`, `updates`, `.git` or a settings file. It checks that the version inside is the one offered and that the files are those the release's own list names (`release.json`, written by `tools/make_release.py`: every file with its SHA-256, and what the version needs). Up to here nothing of the program has changed.
- **The swap is made by a copy of the updater** placed in that dated folder, so that it is not running from a file it replaces. The workflow starts it, closes its own window and ends. The copy waits for the workflow's process to end, copies every program file that will be replaced into `old` in the dated folder, and only then puts each new file in place by one rename over the old one. At every moment each file of the program is whole: the old one or the new one. A file the new release no longer has is moved into the dated folder. Only files a release supplies are touched; `config` and anything unrecognised are left alone.
- **No half-updated copy.** If any step fails, or the new version is not running within ninety seconds, the old files are put back from `old`, the old version is started, and a message box says that the update did not go through. While the program folder may hold a mixture, the name of the dated folder is kept in `updates/unfinished.txt`; `Qualcite.cmd` looks for that file before it starts Qualcite and, where it is there, has the copy of the updater put the old version back. That is how a power cut in the middle is recovered: the researcher starts Qualcite as usual.
- **Not while Qualcite is working.** An update is refused, with words that say what to finish or close, while a draft, a run, a second look or a package is under way, a change is in hand, the `.qdpx` file is being brought up to date, Gatehouse is open, a built site is open, or another Qualcite is running (`qualcite.update_blocked`: the test that stops the window closing during work, and what that test does not cover).
- **Edited words are not lost silently.** A file that is not as its release supplied it was changed on this computer. Where that is `wording.txt` or `help.txt`, the new file goes in, the edited one is in `old`, and the researcher is told where, in a box when Qualcite opens again and on the Projects page (`updates/last.json`).
- **What a new version needs.** `release.json` names the oldest Python the version runs on, the packages it imports, and a number raised whenever `Setup.cmd` comes to install something new. An update is not made on a Python that is too old. Anything else that is lacking is said after the update, with a pointer to `Setup.cmd`. The updater installs nothing.
- **A git clone** (a `.git` is there) is never overwritten from the zip. git fetches the release's tag and the clone is moved to it, fast-forward only: to the release's commit, not to the tip of `main`, because the link promises the latest release and `main` may hold work not yet released. With uncommitted changes or unpushed commits nothing is changed and the page names `Qualcite-PUSH.cmd`. git is run with no credential helper and only where the clone's origin is Qualcite's repository on GitHub.
- **Known limits.** A proxy set by an automatic configuration script (a PAC file) is not read; on such a network the link says that GitHub could not be reached. Copies of version 6.4.3 or earlier have no link and are brought to this version once by hand. `docs/HOWTO-update.md` describes all of it for a researcher.

**Releases.** `tools/make_release.py` builds `dist/Qualcite-<version>.zip` from a list of what goes in: `app`, `gatehouse`, `updater`, `images`, the launchers, `README.md`, `LICENSE`, the changelog, this document, the how-to notes, `docs/security/`, and the tools a researcher runs, and writes `release.json` at its top, the list of its files that the updater reads. It stops if it finds anything that looks like research data or a settings file. A version tag pushed to the repository runs `.github/workflows/release.yml`, which checks the tag against the version in `app/model.py`, runs quick checks, builds the zip, starts Qualcite from the unzipped copy, and publishes a release. `docs/RELEASING.md` describes it. The version number is `model.VERSION`; Gatehouse's is kept equal to it by a check.

**Licence.** Qualcite and Gatehouse are licensed under CC BY-NC-SA 4.0 (`LICENSE`). The sites Qualcite builds, and packages made from them, carry no licence.

## 23. The command line

One entry point: `python app\qualcite.py --help`. What a command prints about a project is counts only.

| Commands | For |
|---|---|
| `serve` | starts the workflow (`--window`, `--open`, `--port`) |
| `new`, `open`, `confirm-locked`, `status` | projects on this computer |
| `carry` | brings a study forward into a new project from an older locked store |
| `scan`, `draft`, `build`, `check`, `add`, `codes`, `codes-undo`, `backups` | the table |
| `run` (`--only PART`), `apply`, `tidy`, `twin`, `sources` | the run and its parts |
| `look`, `handover`, `ai-export`, `ai-import` | coding by an outside AI |
| `export-qdpx`, `import-qdpx`, `nvivo` | the `.qdpx` files |
| `build-site`, `bundle` | the site and a package |
| `model` | the local model: `--setup`, `--test`, `--digest` |

A built site is started with `python app\siteserve.py <site folder> --window`.

Projects made by Qualcite 0.6.2 or earlier are recognised, not opened, and left untouched. A study is brought forward by starting a new project from its raw Zoom files; `carry` copies the raw files, the table, the review workbook and the decisions already made, and moves the recordings.

## 24. A map of the code

| File | Its one job |
|---|---|
| `app/qualcite.py` | the workflow's entry point: its web server and the command line |
| `app/model.py` | the two places and the checks that keep them apart; the project file; the machine file; the steps that run between the two places (`Prepare`) |
| `app/entry.py` | tickets, landings, the run's word, the headers of every answer |
| `app/window.py` | a window of the program's own, in Edge's app mode |
| `app/pipeline/` | `anon_table.py` (scan, build, the table), `anonymise_vtt.py` (anonymise and normalise), `nvivo_build.py` (turns from cues), `qdpx_validate.py` with `schema/Project.xsd`, `references/` |
| `app/localmodel.py` | the one connection: the client of the model server on this computer |
| `app/modelserver.py` | starts and stops llama.cpp's server |
| `app/draft.py`, `app/prompts/` | the table drafted by the model; the prompts |
| `app/tidy.py`, `app/tidying.py` | the checks and placeholders; the tidying |
| `app/twin.py`, `app/restore.py` | the twins; the real wording put back, and the map |
| `app/unattended.py` | the run, its report and its record |
| `app/secondlook.py` | the optional check of the twins |
| `app/text.py`, `study.py`, `sources.py`, `media.py` | turns and carrying positions; codebook and codings; each source's text; recordings |
| `app/exchange.py`, `handover.py`, `paste.py` | the AI export and import; what is waiting and the instructions; the copy-and-paste route |
| `app/answers.py` | what is pasted back for a prompt Gatehouse wrote |
| `app/gatehousedoor.py` | all the main program has to do with Gatehouse |
| `app/updatedoor.py` | all the main program has to do with the updater |
| `app/qdpx.py`, `app/nvivo.py` | the anonymised `.qdpx`; the NVivo file with recordings |
| `app/sitebuild.py`, `app/sitekit/` | the site's pages; what every site carries |
| `app/siteserve.py` | a built site's own program |
| `app/edits.py` | a turn corrected on the site; words typed there put through the table |
| `app/bundle.py` | a package for a co-researcher |
| `app/wording.py`, `app/ui/` | the words of the pages; the interface |
| `gatehouse/` | `gatehouse.py`, `wall.py`, `outside.py`, `settings.py`, `dialogue.py`, `ui/` |
| `updater/` | `updater.py`: asks GitHub for the latest release, makes an update ready, and puts it in place |
| `tools/` | setup, the release builder, the invented study, and tools the researcher runs |
| `tests/` | `python -B -m unittest discover -s tests`; `browser_check.py`, `browser_factory.py` and `browser_update.py` drive the pages in a headless browser |

Conventions an engineer should know before changing anything: `.py` and `.cmd` files are pure ASCII; a message for the researcher is plain language and never contains a name from a transcript (`model.ModelError`); the checks build their invented study with `make_synthetic_study.copy_of()`.

## 25. Glossary

**Anonymisation Table.** The Excel workbook that says what replaces each name, and each name's normal form. The audit key. In the locked store.

**Cue.** One timed line of a `.vtt` transcript, as Zoom wrote it.

**Gatehouse.** The separate program, and the only part of Qualcite, that may reach an outside AI.

**Group.** A participant group the researcher defines for a project. A project may have none.

**Key.** A random word made at each start of the workflow or Gatehouse, which every request must carry. Also: the key Qualcite sends the model server; and the API key for an outside AI, which is Gatehouse's alone.

**Landing.** The address a good ticket sends a window on to, which gives the page with the key for a few seconds.

**Local model.** The language model that runs on the researcher's own computer.

**Locked store.** The folder on OneDrive, outside the project folder, that holds everything identifiable.

**Machine file.** `config/projects.json`: where each project's two places are on this computer.

**Marker.** A replacement in square brackets, such as `[third party 4]`.

**Normal form.** The correct form of a name or term that Zoom may have written several ways.

**Package.** A read-only copy of the site with its recordings, for a co-researcher. Called a bundle in the code.

**Participant code.** How a participant is known in anonymised text: a group's code and a number, such as `SL2`.

**Piece.** The part of a transcript the model is given at one time.

**Place.** The random first part of every path a running site serves.

**Project folder.** The folder that holds anonymised material only, and the one an AI may be given.

**Return form.** The fixed form Qualcite adds to a prompt so that the answer can be pasted back.

**Run.** The eight unattended parts of step 4, *Build the project*.

**Source.** One interview in a project.

**Ticket.** A random word in the address a program opens its own window at. Good once.

**Turn.** What one speaker said before the next speaker began.

**Twin.** The anonymised copy of an interview, made from its tidied wording, with the exact list of what was replaced.
