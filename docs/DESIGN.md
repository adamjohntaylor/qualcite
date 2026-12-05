# Qualcite — design

The settled design. Decisions are Adam's (dates given); anything marked *proposal* is Claude's and awaits his word. Phasing is in `ROADMAP.md`.

## 1. Two places, never one inside the other

Decided 2026-11-28: there is no identifiable view, and the un-anonymised raw transcripts and the recordings are kept **outside the root of the research folder** in which a project is set up.

Every Qualcite project therefore has two locations.

| | **Project root** (the research folder) | **Locked store** (outside that root) |
|---|---|---|
| Holds | Anonymised material only | Everything identifiable |
| Contents | project file; `*_anon.vtt`; tidying work; codebook and codings; the anonymised `.qdpx`; AI export; the site's pages; numbers-only run records; backups of anonymised text | raw Zoom `.vtt` files; recordings (`.mp4`, `.m4a`); `Anonymisation_Table.xlsx` (the audit key); the review workbook; audit logs; dated backups of the table; the record of which recording belongs to which source |
| Who reads it | the researcher, Qualcite, and an AI session | the researcher and Qualcite only. Never an AI |
| May be shared or synced | yes, as anonymised research data | under the study's ethics approval and data management plan only |

Why outside the root, not beside it inside one parent: in GenIFER the two folders (`Data_locked`, `Data_anonymised`) are siblings under the project folder, so connecting the project folder to an AI session exposes both. With the locked store outside the root, the whole research folder can be connected, shared or backed up as one thing and nothing identifiable goes with it.

## 2. Rules Qualcite enforces

1. **Separation.** When a project is created or opened, Qualcite refuses a locked store that is the project root, lies inside it, or contains it. Paths are compared after resolving drive mappings (`O:` and its OneDrive path are the same place), junctions and letter case.
2. **One-way flow.** Identifiable files are read from the locked store and nothing identifiable is written into the project root. The anonymising step is the only crossing, and it writes anonymised text.
3. **What crosses back.** Only numbers-only records: counts, step results, and each transcript's anonymised name. No transcript text, speaker name, real file name or error message that could quote one.
4. **Raw files stay where they are put.** Qualcite does not copy raw `.vtt` files or recordings anywhere. On the Prepare page the researcher points at the locked store; a raw file found inside the project root stops the step with an instruction to move it out.
5. **The table is the only identifiable thing Qualcite makes**, and it is made in the locked store. It exists for research auditing (tracing anonymised data back to the raw data), not as a research tool. Nothing in the app displays its contents; the researcher opens it in Excel.
6. **No identifiable text anywhere in the app.** No twins, no identifiable project, no version switch, no word alignment between versions.

## 3. Where the locked store is, and where its path is recorded

Decided 2026-11-28.

**Location.** The locked store is on OneDrive, at `\Qualcite-locked\<project>` directly under the OneDrive root. On Hannah that is `D:\OneDrive - The University of Melbourne\Qualcite-locked\<project>`, on the university laptop `C:\Users\attaylo\OneDrive - The University of Melbourne\Qualcite-locked\<project>`, and on both `O:\Qualcite-locked\<project>`. Local storage is not acceptable: Qualcite does not offer a local disk and refuses a locked store that is not under `<OneDrive root>\Qualcite-locked`.

- Qualcite finds the OneDrive root from Windows (the `OneDriveCommercial` setting, then `OneDrive`) and shows it for confirmation; it creates `Qualcite-locked\<project>` when a project is set up.
- A research folder is normally elsewhere under the same OneDrive root (for example `O:\Research\<study>`). That satisfies rule 2.1, because neither folder is inside the other. It follows that a project root can never be the OneDrive root itself, nor `Qualcite-locked` or anything inside it; Qualcite refuses both.
- The protection depends on what is connected to an AI session: a research folder, never the OneDrive root or `O:\` as a whole, which would take `Qualcite-locked` with it. Qualcite cannot enforce that; it is stated in the Help page and in `CLAUDE.md`.
- OneDrive may hold recordings online only. Playback needs the file on the computer, so Qualcite reports a recording that is not downloaded instead of failing silently, and the researcher sets `Qualcite-locked` to "Always keep on this device" where playback is wanted.

**Where the path is recorded.** In Qualcite's machine-specific config (outside version control), keyed by the project's id: `config/projects.json` (since 0.10.0; a 0.6.2 list of projects found under that name is moved, unread, to `config/archive/` the first time the file is written). Each locked store also holds a small marker, `qualcite-store.json`, naming the project it belongs to, so two projects cannot share a store and a second computer can confirm it has the right one. Not in the project file. The research folder then says nothing about where the identifiable material is, and a shared copy carries no path. On a second computer the researcher confirms the store once. A project opened with no known store works fully for reading, coding, search and AI coding; only Prepare and playback are unavailable, and the app says why.

## 4. Media without a path in the site

Agreed 2026-11-28. Synced playback is a core feature and every site is a local edition, but the recordings are now outside the root, and the site's pages sit inside it.

- The site's pages hold anonymised text and, for each source, a neutral media id. They hold no file path and no recording file name.
- Qualcite's local server (127.0.0.1) serves a recording by that id, looking it up in the record kept in the locked store. Range requests are supported so that clicking a timestamp plays from there.
- Consequence: playback works only while Qualcite is running on a computer that has the locked store. Pages opened straight from disk are readable and searchable but silent. This replaces GenIFER's `media.json`, which records the recordings' folder relative to the site.
- The text is anonymised; the recording is not. A real name spoken aloud will be heard. Accepted under "local edition only" (Adam, 2026-11-28, roadmap question 4): every interview plays in full, and nothing is left unlinked. How it is built is in section 11.

## 5. Layout on disk (built in 0.9.0; folder names still open to change)

```
<research folder>\<project>\            PROJECT ROOT - anonymised only
    qualcite-project.json               id, name, groups, sources, codebook, codings
    anonymised\                         <Group>_<Pseudonym>_anon.vtt, one per interview
    work\                               text\<source id>.txt, the text that is read and coded;
                                        tidy\<name>\, pieces for an AI and the rows it writes; tidy\HOW-TO-TIDY.md;
                                        review\candidates.md, HOW-TO-REVIEW.md, guidance\, suggestions.json;
                                        paste\<source id>\, sections and codings of the copy-and-paste route;
                                        site-building\ while a site is being built
    qdpx\                               <project name>.qdpx: the project as REFI-QDA, one file, replaced
                                        each time (section 10)
    ai_export\                          what an AI is asked to code; HOW-TO-CODE.md; export.json
    site\                               the built pages (anonymised text), replaced whole at each build
                                        (section 11); qualcite-site.json marks the folder as Qualcite's
    records\                            numbers-only records of each run; sources.json; qdpx.json; site.json; review.json
    backups\                            earlier anonymised texts; lost-codings lists

<OneDrive root>\Qualcite-locked\<project>\             LOCKED STORE - identifiable
    raw\                                Zoom *.vtt as downloaded
    recordings\                         *.mp4, *.m4a
    Anonymisation_Table.xlsx            the audit key
    Anonymisation_Review.xlsx           the researcher's working sheet
    audit\                              per-transcript audit, manifest.json, media.json,
                                        second_look.csv (each suggestion of a second look, and the decision)
    backups\                            dated copies of the table and review workbook
```

The location of the locked store is fixed by section 3. The folder names inside the two locations remain a proposal.

**Names of sources (built 0.9.0; confirmed by Adam 2026-11-28).** A Zoom file name carries the date and time of the interview, and a researcher's own file name may start with a participant's initials. Neither belongs in the project root. An anonymised transcript is therefore named from the table: `<Group>_<Pseudonym>_anon.vtt`, or `<Pseudonym>_anon.vtt` without a group, with `_2`, `_3` for further interviews with one participant. Which raw file made which output is recorded only in the locked store's manifest. If a participant's group changes, the file is renamed and the source keeps its id, so its codings stay with it.

## 6. Version 0.6.2 and its projects

Decided 2026-11-28: **0.6.2 is retired.** Qualcite starts again; there is no compatibility with 0.6.2, no migration of its projects, and no runnable copy kept alongside. Its code stays in the repository history at the tag `v0.6.2` as a source to draw on, not as a version to maintain.

- The merged app does not open a 0.6.2 project. It recognises one, says so, and changes nothing in it.
- An old project is brought forward by **starting a new Qualcite project from its raw data**: the researcher places the raw Zoom `.vtt` files and recordings in the new project's locked store (`<OneDrive root>\Qualcite-locked\<project>`) and runs Prepare afresh. The new project has a new root, anonymised only.
- Nothing is read from the old project's `project.json`, texts or codings. Old project folders are left as they are; what becomes of them is the researcher's decision.
- **Governance is the first project** to be made this way, and the first real use of the new Qualcite.

Decided 2026-11-28:

- **An existing Anonymisation Table can be reused.** The researcher places it in the new locked store, and Scan and Build add to it; decisions already made are not asked again. Qualcite checks that it has the sheets and columns it expects before using it, backs it up first, and never changes an existing row. A table carrying a GenIFER cohort column is read under section 8: the column is used only if the project defines matching groups.
- **Coding done in 0.6.2 is not carried across.** There is no import from an old `project.json`; coding in a new project starts afresh.
- **The 0.6.2 code is material, not a commitment.** Its coding interface, search and Prepare page may be reused in the merged app; nothing obliges the new app to behave as 0.6.2 did.

## 7. What an AI session is given

The project root, and nothing else. Because the root holds no identifiable material and no path to any, connecting it whole is safe by construction, not by habit. The rule that the AI never opens raw transcripts, recordings or a table stands unchanged; the layout now makes it the default.

## 8. Participant groups, not GenIFER's cohorts

Decided 2026-11-28: the cohort list hard-coded in AnonTranscripts' `anon_table.py` 2.1.1 (`PST`, `BT`, `MT`, `ITE`, with blank cells read as `PST` and an Excel drop-down built from those four) is **not** to be built into Qualcite or into the generalised skills. `anonymise_vtt.py` names the same four in the record it writes and is covered by the same decision.

What Qualcite does instead:

1. **Groups belong to the project.** The researcher defines them when setting the project up: for each, a short code, a label, and the name of its REFI-QDA Set. They are stored in the project file. Nothing about any group is written into the code.
2. **A project may have no groups.** Then the table has no group column, the build step asks no group question, source names carry no prefix, and the site has no group filter or matrix page.
3. **No default group.** A blank cell is blank. Qualcite reports sources with no group and asks; it never assigns one, and never infers one from what a participant says. One primary group per interview (decided 2026-11-28). The researcher enters the group in Excel: in the Speakers sheet of the review workbook for a new participant, or in the Participants sheet of the table for one already there. A group already in the table is never changed by Qualcite.
4. **The table's drop-down is built from the project's own groups**, and is absent when there are none.
5. **A group is not an identifier**, so it may cross to the project root, as the cohort does in GenIFER. The researcher should still weigh whether a very small group makes a participant recognisable.

Consequences for the merge: the cohort-aware `anon_table.py` and `anonymise_vtt.py` are not adopted as they stand. Phase 2 takes the 2.0.0 line already in `app/pipeline/` as the base and Phase 3 adds project-defined groups to it, drawing on the 2.1.1 logic but not its list. The site builder's fork and `cohorts.py` already read groups from a settings file and need only their GenIFER wording removed. GenIFER itself becomes a Qualcite project that happens to define four groups.

## 9. How the app is put together (built 0.10.0)

Decided by Claude in Phase 4, as the brief asked, and recorded here.

**Small modules, one job each, beside `model.py`.** `qualcite.py` is the one entry point and holds only the web server and the command line. `text.py` parses turns and carries positions from one wording to a newer one; `search.py` is the query language; `study.py` is the codebook, the codings and the views the pages show; `sources.py` builds each source's text, runs tidying and carries codings across; `media.py` finds recordings; `exchange.py` writes the AI export and imports an AI's codings; `qdpx.py` (since 0.11.0) writes the `.qdpx` file and reads one back (section 10); `sitebuild.py` (since 0.12.0) builds the site (section 11); `handover.py` and `paste.py` (since 0.13.0) are the hand-over (section 12). Only `model.py` and `media.py` touch the locked store, and only `model.py` runs the pipeline scripts that read raw transcripts.

**A source's working text.** Each source has one text, `work/text/<source id>.txt`, one turn per paragraph. It is built from the source's `*_anon.vtt`: from the tidied rows where Claude has tidied every piece of that transcript, from Zoom's own turns otherwise. Codings are character positions in it. The project file records, for each source, the fingerprint of the `.vtt` its text was built from, so the Prepare page can say which sources have changed since.

**Anonymising again.** The new text is built, the codings are carried to the new wording by aligning old and new turn by turn and word by word (the alignment that 0.6.2 used between its two versions, now used only between an older and a newer anonymised text), the old text goes to `backups/texts/`, and codings that cannot be placed are listed in `backups/`. Rows tidied from the earlier wording are never used, because they could still hold what has since been replaced: the pieces cut for Claude record the cues they were cut from, and tidied rows count only while those cues are the transcript's current ones. Earlier texts in `backups/` and earlier AI exports are not purged; Help tells the researcher to delete them after fixing a missed name.

**Recordings.** `media.py` writes `audit/media.json` in the locked store: for each source id, the recording's file name, found through the anonymiser's manifest (which raw file made which output) and Zoom's file names. Pages receive only a state (`ok`, `none`, `gone`, `online`, `nostore`) and a kind (audio or video). A file whose Windows attributes mark it as held online by OneDrive is reported as not downloaded and is not opened, since opening it would start a download.

**Requests.** A request must be addressed to `localhost` or `127.0.0.1` at Qualcite's own port. Everything except the interface's own files and `/api/ping` must carry the key made at that start, which the page is given when it loads; a recording or a download carries it in its address because a page cannot give those a header. Writes also need the `X-Qualcite` header and take the key from the header only.

**What goes to the page from Prepare.** The counts each step returns, and the pipeline's own output, which names files in the locked store. That output is for the researcher's screen only: the record kept in the project root holds the counts and nothing else, and the command line prints counts only.

## 10. The `.qdpx` as the interchange (built 0.11.0)

Adam's decisions (2026-11-28): the project file is the working store and the `.qdpx` is written from it on every change of substance; the automatic file is one fixed file with no dated copies; a package for schema validation is acceptable inside `app/pipeline` only; a `.qdpx` is read back for its codebook and codings onto sources already in the project and for nothing else; when a returning code differs from the project's, Qualcite keeps its own; the import never removes. How each is met was decided by Claude in Phase 5 and is recorded here.

**One writer.** `app/qdpx.py` writes the file and nothing else does. It is standard library only. What NVivo needs was taken from `build_qdpx.py` of the `qdpx-augment` skill (`app/pipeline/README.md` lists it): the attributes on the root, sources and passages, an empty `Description` where one is expected, the fixed order of the top-level elements, no `CodeBook` when there are no codes, text files named by GUID in `Sources/`, and stripping what XML 1.0 forbids from the text.

**The fixed file.** `<root>/qdpx/<project name>.qdpx`, with spaces as underscores. If the project is renamed the file takes the new name and the old-named file is removed, so there is always one.

**Written on every change of substance.** Every write request to a project touches a timer; 1.5 seconds after the last touch a background thread takes a copy of what the file is made from (holding the project's lock only for that), builds the file, and compares its fingerprint with the last one written. Only if it differs is the file written: to `<name>.qdpx.writing`, then moved over the real name in one step, so no half-written file ever has the file's name, and no request waits. Opening a project touches it too, which brings the file up to date after a change made while Qualcite was not running. The fingerprint is of everything in the file except the time of writing, so "of substance" means exactly "would change the file": the codebook, a coding or its note, a source's text, name or group, the groups, the project's name, the coder's name. Download and the command line write at once and do not wait for the timer. If the file cannot be replaced (another program has it open) the attempt is repeated four times, then reported on the Export page and made again at the next change; the earlier file is left whole. A change made in the last second and a half before Qualcite is closed is picked up the next time the project is opened.

**Valid REFI-QDA.** Every file is validated before it is moved into place, by `app/pipeline/qdpx_validate.py` against `app/pipeline/schema/Project.xsd` (QDA-XML 1.0, 18 March 2019; the copy from the `qdpx-augment` skill). **Package: `lxml`**, not `xmlschema`. Reasons: it is what validated the files of the GenIFER work that NVivo opened, so the check is the same check; the site builder of Phase 6 was expected to need `lxml` too (it does not: section 11); it is quick enough to run on every writing; and it installs on Windows as a ready-made wheel. `xmlschema` is pure Python but brings a second package (`elementpath`) and is slower on a large project. Only `qdpx_validate.py` imports it. If it is missing the file is still written, the record says `not validated`, and the Export page says so with the instruction to install it. A file that fails the check is still written and is flagged `not valid` with what the schema said; a stale file would mislead more quietly.

**Positions** are character positions in the source's text counted in Unicode code points, as REFI-QDA requires and as Python counts. The browser counts in UTF-16, so the page converts where a text has a character outside the Basic Multilingual Plane. If forbidden characters are stripped from a text on its way into the file, positions are shifted to match, and shifted back when the file is read.

**Sets.** One Set for each participant group, named by the group's Set name, with the group's label as its description, holding the sources of that group that are in the file. A group with no sources yet is an empty Set. No groups, no `Sets` element. A source with no group is in none.

**Identities.** Each GUID is either the item's own id or made from it, so it is the same in every writing: a code and a coding carry their own id (a GUID); a source's is made from the source's id; a user's from the project's id and the coder's name; a Set's from the project's id and the group's code; a passage (selection) from its source and its start and end. A passage therefore keeps its GUID for as long as it is the same passage, however many times the file is written; if the text is re-anonymised and the passage moves, it is a new passage, while its codings keep theirs.

**Times** are written in UTC and marked `Z` (0.11.1). The project file records some times as the computer's local time with no zone; NVivo 15 reads a time with no zone as UTC, so they are converted on the way into the file.

**The record.** `records/qdpx.json` holds the file's name, when it was written, the result of validation, counts, and the fingerprint. Numbers and a file name only.

**Reading back.** `qdpx.read_back` runs the same pass for Check and for Import; Import backs up the project file first and then adds.

- *Sources* are matched by GUID, and failing that by their text: a source in the file whose GUID is unknown is matched when its text is the text of exactly one source in the project. This is the route every file from NVivo takes, because NVivo 15 gives every source, code, passage and coding a new GUID when it exports (seen 2026-11-28); it never adds a source or a text, so it is within the narrow form. Either way the text in the file must be the project's text for that source, or the source is refused and counted. *The same text* means the same characters once each line end is written as a single line feed and a leading byte-order mark is set aside: NVivo writes each line end as carriage return and line feed, counts both in its positions, and puts a byte-order mark at the head of each text (seen 2026-11-28; proposed by Claude in 0.11.1 and decided by Adam the same day). Positions from such a file are brought back to Qualcite's counting. No other difference is allowed. A source with the name of one in the project but other words is counted as refused; a source like nothing in the project is counted as not in the project, as is ignored any source that is not a text source.
- *Codes* are matched by GUID, then by name under the same parent (the route every code from NVivo takes, so a code renamed in NVivo arrives as a new code beside the old one, and the Check step shows it as new). A code not matched is new and is added under its parent. A code matched is left as it is in Qualcite; differences of name, description or place are counted and listed.
- *Codings* are added when the project has no coding of that passage with that code; otherwise skipped. A coding takes its coder's name from the file ("Imported" if the file names none) and the passage's description as its note. A passage outside the text, or a coding whose code is not in the file's codebook, is counted as not placed.
- *Never:* a new source; a change to any text; a change to an existing code; a removal. Codings in the project but not in the file are counted only.
- The file being read may be anywhere on this computer and is only read. A file with a document type declaration, or larger than the limits in `qdpx.py`, is refused.

**AI coding: one route.** The app's own (`exchange.py`: `ai-export`, `ai-import`), which works on the project file. `auto_code.py` does the same on a `.qdpx`, and its third command carries codings to an identifiable project, which Qualcite does not have. It is not brought into `app/pipeline`; two safeguards of its `apply` were taken (`app/pipeline/README.md`).

**In NVivo 15 (Adam, 2026-11-28, on the synthetic study).** The file opens without error: sources, text, turns, codes with descriptions, passages on exactly the right characters, Sets as static sets, the coder as an initial; colours become NVivo's nearest standard colour. A project exported from NVivo 15.7 comes back through Check and Import, and codings made there arrive on the words they were made on. Not seen in NVivo: a sub-code, a colour chosen by hand, a note on a coding, a code made or renamed there. Not tested at all: ATLAS.ti, MAXQDA.

## 11. The site (built 0.12.0)

Adam's decisions (2026-11-28, at the start of Phase 6): the site is a **separate, read-only set of pages**, and the app stays the place where the work is done (roadmap question 3); recordings and spoken names are **accepted as they are**, every interview playing in full (question 4); the **anonymised NVivo file with media is dropped** (question 5); Qualcite ships an **editable template** for the Ethics and About pages (question 8). Settled earlier and not reopened: local edition only, no path in the site, the site built from the project, nothing identifiable in the project root. How each is met was decided by Claude in Phase 6 and is recorded here.

**One builder, beside the app.** `app/sitebuild.py`, standard library only, with what every site carries in `app/sitekit/`. It is not in `app/pipeline` because it needs no package: the builder it descends from parsed a `.qdpx` with `lxml`, and this one reads no `.qdpx` at all. `sitebuild.picture` is `qdpx.picture` (the same copy of the project the `.qdpx` is written from) with the two things a page shows that the `.qdpx` does not carry: which speakers the project names as researchers, and the site's own words. So there is one reader of the project and one writer of the `.qdpx`, and the site and the file cannot disagree about a passage. `app/pipeline/README.md` lists what was taken from the group-aware fork of `qdpx-to-website` and from `media_sync.py`, and what was left.

**The pages.** In `<root>/site/`: `index.html` (Overview), `sources.html`, `codebook.html`, `search.html`, `ethics.html`, `about.html`; `sources/<name>.html` for each interview that has been built into the project, as turns with each coded passage marked; `codes/<name>.html` for every code, with every passage coded directly to it; and, only where the project has groups, `groups.html` (each code against each group) and group filters on the Sources page, each code's page and the search. File names are made from the anonymised names (letters and digits, numbered where two would be the same file on Windows). A passage is the passage in the project: the same positions, counted the same way, and a passage that runs across turns is marked in each turn and never on a speaker's name. A coding whose passage is not inside its text, or whose code is not in the codebook, is not shown, as it is not written to the `.qdpx`.

**No path in the site.** An interview's page holds the interview's id in one attribute, and nothing else about its recording: no file name, no folder, no project id, no address of a recording, no key. The tests fail if a page holds the locked store's path, a recording's or a raw transcript's file name, the run's key, the pass, or an invented real name.

**Replaced whole.** A build is written to `<root>/work/site-building/`, the present `site` is moved to `work/site-previous/`, the new one is moved to `site`, and the previous one is removed; if the last move fails the previous site is put back. Both moves are within the project root, so each is one step. Everything in `site` is replaced. To make that safe, the folder carries a marker, `qualcite-site.json` (when it was built and counts): a `site` folder that has files in it and no marker was not made by Qualcite, and a build refuses it and changes nothing.

**Built when asked, not at every change.** Unlike the `.qdpx`, which is one file written in a moment, a site is many files in a folder that may be open in a browser, may be being presented from, and is usually inside OneDrive, where every rebuild would be synchronised file by file. So the site is built by the button and by `qualcite.py build-site`, and only then. What it would be built from has a fingerprint (the project's name, groups, researcher labels and site words; each source's id, name, group and text; the codebook; the codings; and the builder's own format number, so a site built by an earlier Qualcite shows as out of date). `records/site.json` keeps the fingerprint of the last build. The Site page compares the two and says *out of date*, and a page of the site opened through Qualcite is told the same and says so at its top.

**Qualcite serves the site; there is no second server.** The built site is at `/site/<project id>/...` on Qualcite's own port, under the localhost check that every request passes. Only files inside `site`, of the kinds a site holds, are ever served from that address.

**The pass.** Pages of a static site are fetched by the browser as it follows links, and cannot carry the header that the app's own requests carry the key in. Putting the key in every address would leave it in the browser's history. So a browser is *let in*: the app's Site page, which has the key, asks for it (`POST site/enter`), and Qualcite answers with a cookie holding a **pass** for that project. The pass is made from the run's key (HMAC) and is not the key. It opens two things: the pages at `/site/<that project>/` and that project's recordings at `/media/<that project>/<source id>`. It opens nothing of the app's own and no request that changes anything; the tests fail if it does. It is a session cookie, `HttpOnly` and `SameSite=Strict`, named for the port and the project, and it is worth nothing once Qualcite is restarted, because the key it was made from is gone. Cookies on `localhost` are shared between ports, which is why the cookie holds the pass and never the key: another program on this computer that was sent it could read anonymised pages and play recordings while this run lasts, and nothing more.

A request for a page of the site with neither key nor pass (a bookmark, a link from a page opened from disk, a tab left open across a restart) is not refused: it is sent to the app's Site page, which lets the browser in and returns it to the page it asked for. Another website cannot use this to read anything, since it cannot read what comes back.

**How a page learns whether Qualcite is showing it, and where its recording is.** Every page loads one script of the site's own (`assets/site.js`).

- *Opened from disk* (`file:`), it asks nothing of anyone. An interview's page says that it was opened straight from its folder, that the recordings are not part of the site, and how to open the site through Qualcite. A page on disk is never given the key or the pass, and never plays.
- *Served by something*, it makes one request, to its own address: `_qualcite/state`, beside the site's pages. Qualcite answers that address (to a browser with the pass) with its name, whether the site is out of date, the address recordings are played from, and for each interview where its recording stands (`ok`, `none`, `gone`, `online`, `nostore`), its kind, and the plain words for why not. No file name and no folder. If the answer is not Qualcite's (the pages are being shown by some other program), the page is silent and says why.
- With a recording that is `ok`, the page makes the player and points it at `/media/<project>/<source id>`, which the browser asks for with the pass. Clicking a timestamp plays from there; the turn being spoken is marked and followed; a link to a coded passage or to a turn cues the recording there. Beside the player the page says that the text is anonymised and the recording is not.

**The words.** The site's title, the introduction on the Overview page, and the Ethics and About pages are kept in the project file (`site`), and edited on the Site page. Until edited, a template in `sitebuild.py` is used; an empty box goes back to it. The template states that the text is anonymised, that the recordings are not and are played only through Qualcite on the researcher's computer, and that the site is not to be published or shared; it leaves two paragraphs in square brackets for the researcher (the ethics approval; the use of AI), and the Site page counts those still unreplaced. The words are plain text: blank lines make paragraphs, `##` a heading, a hyphen a list item. Everything is escaped, so nothing typed there can run in a page or bring anything in from outside.

**Nothing from outside.** The pages load only their own styles and scripts, with addresses relative to the site. No fonts, images, scripts or requests from anywhere else; the one address a page names is `http://localhost:8791/`, as a link for the reader to click on a page opened from disk, never asked for by the page itself.

**Choices by Claude, for Adam to overrule.** (a) Every code has a page, including a code with sub-codes that nothing is coded to directly (the fork gave those none). (b) The Groups page counts *interviews*, not participants, since a participant interviewed twice is two interviews; the fork's "schedule-specific" marking (codes only some groups were asked about) is not taken, because Qualcite has no such setting. (c) The player sits in the page's side column, as in the app, not in a floating panel. (d) A search hit links to its turn by the turn's own id, not by a text fragment. (e) Positions in the search data are counted as browsers count them, which fixes a fault in the fork: a character outside the Basic Multilingual Plane in one interview shifted where the next began. (f) The search's rule for which turns are researchers' is made the same as the app's (`text.py`). (g) A page opened from disk links to `http://localhost:8791/`, Qualcite's usual address; if Qualcite has taken another port the link does not find it, and the words beside it say to use the Site page. (h) Coders' names and codings' notes are shown on code pages.

## 12. Handing over to an AI (built 0.13.0)

Adam's decisions (2026-11-28, at the start of Phase 7): the **Spark route** comes into Qualcite as a second route, for tidying and for coding, by copy and paste, without the Spark dataset of coded examples (roadmap question 6); the hand-over report has **a page of its own**; Claude's **second look returns as a file** the app reads, accepted or rejected row by row, the four boxes staying for the researcher's own rows; the Phase 6 choices on the site are kept. Settled earlier and not reopened: the AI reads the project folder and nothing else; one route for AI coding inside the app (`ai-export`, `ai-import`), on the project file; tidying is prepared and checked by the app; wording tidied before a transcript was anonymised again is never used; **Qualcite never calls an AI itself**. How each is met was decided by Claude in Phase 7 and is recorded here.

**Two modules, beside the app.** `app/handover.py` (the report; the instructions an AI is given; the second look) and `app/paste.py` (the copy-and-paste route). Both are standard library only, so neither is in `app/pipeline`. Both work on the project root alone: neither asks where the locked store is, and the tests fail if either names the machine file, the manifest, the table or a network module.

**The report: from the project root, plus one number.** `handover.report` reads the project file, the anonymised transcripts and `work/`, and gives counts and anonymised names for: transcripts whose present wording has had no second look; not made ready for tidying; ready but not tidied; tidied in part; anonymised again since they were made ready; not built into the project; changed since they were built; built with no coding; with no group (only where the project has groups). The one thing from the locked store is how many raw transcripts have no anonymised transcript. `model.Prepare.n_not_anonymised` works that out (file names in `raw` against the anonymiser's manifest) and returns a number; `handover.report` is handed the number and never the names. Where the locked store is not known the number is absent and the page says so. A step ticked Skip on the Prepare page (4, the second look; 5, tidying) lists nothing as waiting for an AI. `qualcite.py handover` prints the counts and no names.

**Why a page of its own.** The work an AI can be given spans two existing pages: the second look and tidying belong to Prepare, coding to AI coding. A researcher asking "what is waiting?" should not have to visit both, and the two routes need room side by side for each job. The Hand-over page therefore holds the report and both routes; Prepare (steps 4 and 5) and AI coding keep their own controls, show the same sentences, and point to it. Since 0.15.3 each of those places also makes its own job ready (step 4: *Make it ready for Claude*; step 5: *Get the transcripts ready for Claude*; AI coding: *Write AI export*), and Prepare shows a sentence only once the instruction file it names is in the project folder: the Hand-over page is an overview, never a step that must come first. The instructions for the second look are written again whenever step 3 is run, once they exist. The page is second in the menu, after Prepare, because that is where it falls in the work.

**The Claude route: instructions in the folder, not in a skill.** The skills that answer to "review the anonymised transcripts", "tidy the transcripts" and "code the AI export" describe other layouts (below), and they are not to be changed until Phase 9. So Qualcite does not rely on them. *Making a job ready* writes a plain instruction file into the project root: `work/review/HOW-TO-REVIEW.md` (with the transcripts still to read, and a copy of `app/pipeline/references/` as `work/review/guidance/`), `work/tidy/HOW-TO-TIDY.md` (after cutting the pieces), `ai_export/HOW-TO-CODE.md` (after writing the export). Each states the rules (read only this folder; write only the file named; this file is right where a skill differs; ask once about ethics), what to read, exactly what to write and where, and what to tell the researcher at the end. The sentence the page gives begins with the words the skills answer to and then names the project folder and the instruction file: *Review the anonymised transcripts in the Qualcite project folder "<root>". Follow the file work/review/HOW-TO-REVIEW.md in that folder: where a skill says otherwise, that file is right.* The same sentences are shown on Prepare and AI coding, from one place in the code (`handover.say`).

**The AI export knows whether it is behind.** Writing the export also writes `ai_export/export.json`: a fingerprint of the texts and the codebook it was written from. The report compares it with the project and says *behind* when either has changed.

**The second look as a file.** Claude writes `work/review/suggestions.json`: `reviewed` (the transcripts it read in full) and `suggestions` (term exactly as it appears, sheet, substitution, where, certain, why). Everything in it is anonymised text that is already in the root.

- *Accept all (0.15.4, Adam).* Above the list, one button accepts every row still on it, after the researcher has rejected the rows that are wrong. Each row goes in by the same `add` and is recorded, as *accepted with the rest*, so the record distinguishes rows decided singly from rows decided together. Only rows the page was showing are taken, with the sheet and replacement in each row's boxes; a row that cannot be accepted, or that the table refuses, stays on the list with the reason given.
- *Which transcripts have been looked at.* When the file has been written by someone other than Qualcite, each transcript it names is recorded in `records/review.json` with the fingerprint of its `*_anon.vtt` at that moment, unless the transcript was anonymised after the file was written. A transcript counts as looked at only while its fingerprint is still the one recorded, so anonymising it again puts it back on the list. Qualcite's own rewriting of the file is not a second look and records nothing.
- *Deciding.* Step 4 of Prepare lists each row with its sheet and substitution open to change. Accept runs the same `add` on the table, in the locked store, that the four boxes run; the table's own refusals (a term already there with another substitution; a substitution that is a real name) reach the researcher's screen as worded. Reject records the row's fingerprint (a hash of sheet and term, not the term) so that the same suggestion is not offered again.
- *A row leaves the file once decided*, accepted or rejected, so that a phrase which has been dealt with does not stay in the project root in a file of its own. (It may still be in an earlier text in `backups/`: Help says to delete those.) `records/review.json` holds fingerprints and counts only.
- *A term that contains a replacement in square brackets* is not the wording of the raw transcript and would never match there. It is shown, flagged, and cannot be accepted; the researcher finds the raw wording and adds it with the four boxes.
- The page also says in how many transcripts the phrase is found now, so a suggestion already overtaken by a later anonymising is visible as such.

**The copy-and-paste route (Spark).** For an AI that cannot be given a folder. Offered for tidying and coding, not for the second look, which needs every transcript read whole.

- *Every paste carries its own instructions.* AnonTranscripts relied on two projects set up in Spark, with the rules in their Instructions and a dataset of coded examples. Qualcite puts the rules at the head of every piece it prepares (and, for coding, the codebook), so nothing has to be set up or kept current in the AI, and the route serves any AI the researcher is allowed to use. The AI's name is a setting of the project (`paste_ai`, "Spark" unless changed); there is no address, and no link.
- *Tidying.* The pieces are the pieces Claude would be given (`work/tidy/<name>/chunk-NN.md`). A pasted reply is searched for its list of rows; the rows are checked for this piece (in range, in order, starting at the piece's first cue) and then by `nvivo_build.validate`, the check behind "Check Claude's work", together with the pieces already saved. Errors cannot be accepted; warnings can, by the researcher. Rows that pass are saved as `rows-NN.json`, the file Claude writes, so "Check Claude's work" and "Build into the project" cannot tell the two routes apart. Pieces are taken in order. A transcript anonymised again since it was made ready is refused until made ready again.
- *Coding.* The interview's working text is cut into sections of about 2,500 words (`work/paste/<source id>/`), cut again if the text changes. A pasted reply is searched for its codings; each is placed by `exchange.locate`, the rule the import applies (the words must be found in the turn named, and the turn must be a participant's), and its codes must be in the codebook or proposed in the reply. What cannot be placed is listed with a correction request to paste back, or left out at the researcher's word. What is kept is imported by `exchange.ai_import`, so every coding passes the rule a second time and nothing reaches the project by another door.
- *Nothing is sent.* The page copies with the browser's clipboard; the reply is pasted into a box. The tests run both routes with every network call replaced by a failure, and the browser check fails if any page asks for anything outside this computer.

**Choices by Claude, for Adam to overrule.** (a) Codings that arrive by paste are recorded under "<AI's name> (auto)", for example "Spark (auto)", not under the researcher's own name as in AnonTranscripts: in Qualcite an AI's codings are always told apart from a person's. (b) The second look is not offered by copy and paste. (c) No address of Spark is held and no link to it is shown. (d) A decided suggestion is removed from Claude's file. (e) "Reviewed" lapses whenever a transcript is anonymised again, even if the change was small. (f) A step ticked Skip lists nothing as waiting for an AI, though "not built" and "no group" are still shown. (g) Pieces for tidying must be pasted in order. (h) "Write AI export" on the AI coding page and `ai-export` now also write the instructions and `export.json`. (i) The section size for coding (2,500 words) and the piece size for tidying (2,000) are fixed in the code, not settings.

**Decided by Adam (2026-11-29, at the start of Phase 8; built 0.14.0).** He went through the nine choices above.

- *(a) changed in part.* "Spark (auto)" stays for the copy-and-paste route. The name Claude's codings are recorded under is a setting of the project (`ai_user`), "Claude (auto)" until changed. Qualcite accepts any name; where it equals the researcher's own coder name the Settings page says that the two can no longer be told apart, and does not refuse.
- *(c) changed.* An optional address for the copy-and-paste AI is a setting of the project (`paste_url`). With one given, each copy-and-paste job on the Hand-over page shows a link that opens it in a new tab. Only `http` or `https` with a host is accepted, and nothing that could break out of a link. It is a link the researcher clicks: no page and no module asks for it, so "Qualcite never calls an AI" and "no network" stand, and the tests that refuse every network call still pass with an address set.
- *(d) kept, with a record added.* A decided row still leaves `work/review/suggestions.json`. Before it does, the phrase and the decision are written to `audit/second_look.csv` in the locked store (`model.Prepare.note_decision`; `handover.py` still knows nothing of the locked store, so `qualcite.suggest_do` does the ordering). In the locked store because a suggested phrase may be a name the table missed. Consequences: a decision is refused if the record cannot be written, checked before a row goes into the table; a suggestion can be neither accepted nor rejected where the locked store is not known (rejecting was possible there before); a cell beginning `=`, `+`, `-` or `@` is written with a leading apostrophe so that Excel does not read a phrase as a formula. What crosses back to the project root is a number: how many decisions the record holds.
- *(b), (e), (f), (g), (h), (i) kept as built.* On (e) he chose the stricter rule: a transcript goes back on the list whenever it is anonymised again.

**For Phase 9: where the skills and the app now differ.** Recorded, not fixed, since the skills are not to be touched until then.

| Skill | Says | Qualcite 0.13.0 |
|---|---|---|
| `qualcite` | The program is at `D:\Users\adam\Utilities\Qualcite`, port 8765; a project has `project.json`, `identifiable/` and `prep/`; anonymised transcripts are in `prep/anonymised/`, pieces in `prep/_nvivo_work/`; commands are `prep <project> prepare`, `rowcheck`, `finish`; an identifiable view and `add-study` exist | `D:\Projects\Qualcite`, port 8791; `qualcite-project.json`; `anonymised/`, `work/tidy/`; `tidy-prepare`, `tidy-check`, `sources`; no identifiable view; nothing is imported |
| `qualcite` | Step 4: present suggested rows in the chat; Adam types them in | Write `work/review/suggestions.json`; Adam accepts or rejects on the page |
| `anonymise-transcripts` | `*_anon.vtt` at the top of the connected folder; work in `_nvivo_work/`; suggestions to `_review/suggested_rows.md`; run `_scripts/nvivo_build.py build --check`; `rows.final.json`, Word tables; `5_UpdateWeb.bat` next | `anonymised/*_anon.vtt`; `work/tidy/`; `work/review/suggestions.json`; Claude runs no script (the researcher clicks Check); none of the rest exists |
| `qdpx-auto-code` | Export from and apply to a `.qdpx` with `auto_code.py`; `transfer` to an identifiable project | `ai_export/` and `ai_export/codings.json` on the project file; no `.qdpx` is edited; there is no identifiable project |
| all three | References at `pipeline/references/` in the program folder, which Claude can read | The program folder is not connected; the guidance is copied to `work/review/guidance/` |

## 13. One workflow, and the site apart (built 1.0.0)

Adam's review of 0.18.0 (2026-12-02) found two faults, and 1.0.0 answers both. Where this section differs from sections 9, 11 and 12, this section is the design.

**The faults.** (1) Qualcite had drifted from the simple line of steps in AnonTranscripts: nine pages, three of them numbered by themselves, and each of the three jobs an AI can be given could be started from two or three pages (the second look and tidying from Prepare and from Hand-over; coding from AI coding and from Hand-over). (2) Qualcite exists to make sites like GenIFER Web, and had instead become a second such site itself: it served the built site, and its own Sources, Codebook and Search pages showed the same material again.

**Adam's decisions (2026-12-02).** The version is 1.0.0. The six numbers of AnonTranscripts are kept. The site is written to a separate place and is not part of Qualcite; it may be linked from Qualcite, no more. Plain coding by hand goes to the built site. The site has its own launcher for recordings (replacing "playback through the app only", section 4). Its folder defaults to `web` beside the project folder. These reverse three decisions of 2026-11-28: "the hand-over report has a page of its own" (Phase 7), "merge the live coding app into Qualcite" as a page of Qualcite, and "Qualcite serves the site; there is no second server" (section 11).

**One page, six steps, three zones.** `app/ui/app.js` has one working page for a project, Workflow, with Settings and Help beside it. Every other address of a project leads to it.

| | Step | What is in it |
|---|---|---|
| Your computer, real names, no AI | (above the steps) | where the locked store is, counts, the buttons that open its folders |
| | 1 Scan | Find the names; the review workbook |
| | 2 Build | Build the table; a row of your own; the suggestions of a second look, with Accept, Reject, Accept all, and the record of decisions |
| | 3 Apply | Anonymise; the audit folder; the anonymised transcripts; the phrases worth a look; the notes on groups |
| The lock | | from here on, anonymised text only |
| Anonymised text | 4 Hand over | the folder an AI is given; 4a a second look; 4b tidy the wording; 4c build into the project; 4d a first pass at coding |
| Your computer, outputs | 5 Site | where it is written; Build; Open; the words of the site |
| | 6 NVivo file | the `.qdpx` and its check; bringing codes and codings back |

- **Every button exists once.** A test counts them (`tests/test_handover.py`, 04c; `tests/browser_check.py`).
- **Everything that adds a row to the table is in step 2,** whoever proposed the row. In 0.18.0 the researcher's own row sat inside the optional second-look step and vanished when that step was skipped.
- **One switch for each job** (`settings.route`: `review`, `tidy`, `code`; each `claude`, `paste` where offered, or `none`) replaces the two Skip boxes and the choice of wording in the old step 6. It is a working choice, not a record of what an ethics approval allows (decision of 2026-11-29 stands: there is no such record). `none` for the second look and for tidying is kept in step with `settings.skip` (4 and 5), which `handover.py`, `sources.py` and a project last used in 0.18.0 still read; a 0.18.0 project's Skip boxes are read as `none`.
- **The line at the top** names the one thing that most needs doing, in the order of the steps, with a button to it. It is worked out in the page from `prep/status`, `handover` and `site/status`.
- **Drawn once.** The page's skeleton is drawn once and each part that changes is drawn into its own box, so a reply being pasted, the words of the site or a file's path are not swept away when a step reports.
- Nothing under `app/handover.py`, `paste.py`, `sources.py`, `exchange.py`, `qdpx.py` or `model.Prepare` changed in what it does; only the words that named a page.

**What Qualcite no longer does.** It shows no interview, no codebook and no search, plays no recording and serves no page of a site: the routes `source/`, `search`, `context`, `matrix`, `code/*`, `coding/*`, `/media/` and `/site/` are gone from `app/qualcite.py`, and a test fails if they return. `app/search.py` and `Study.search` are kept and unused by any page (the site has its own search, `app/sitekit/search/`); whether to remove them is for the close-out.

**The site's folder.** `model.Machine.site_for(project)`: the folder the researcher chose (kept in `config/projects.json` under the project, as the locked store's path is, because it is a path on this computer), else `web` beside the project folder, else `<project folder's name>-web` where `web` is taken by another project or by files Qualcite did not make. `model.check_site_place` refuses the project folder and anything in it, a folder that holds the project folder, the OneDrive folder itself, `Qualcite-locked` and anything in or around it, the locked store, another project's site, and a folder of someone else's files. A build is written beside the folder (`web.qualcite-building`) and moved into place, the last site going to `web.qualcite-previous` and then removed. `qualcite-site.json` in the site now says which project it was built for, by id. A site an earlier Qualcite built inside the project (`<root>/site`) is left alone and reported in step 5; new projects have no such folder.

**The site's own program.** `app/siteserve.py`, standard library only, started by `Open-site.cmd` in the site's folder (written at each build; it names the Qualcite program folder and nothing of the project) or by *Open the site* in step 5, which starts that same file and takes no further part. It listens on 127.0.0.1, port 8792 or the next free one, in a window of its own, and the workflow program need not be running.

- **It finds the project by id.** The site's marker gives the project's id; the project folder and the locked store are read from `config/projects.json`. So "no path in the site" (section 4) still holds: a copy of the site's folder names no project folder, no locked store and no recording.
- **The project as it is now.** Every page is made afresh from the project (`sitebuild.Site.routes`), by the same builder that writes the folder, and made again only when the project file or a text has changed. The pages in the folder are what `index.html` shows from disk; when they are older than the project, a line at the top of each served page says so and offers *Write the pages to the folder* (the same build).
- **Recordings** are played by interview id from the locked store (`_qualcite/media/<id>`), with ranges, as before.
- **Coding** (`app/sitekit/code.js`): on an interview's page, a selection is placed in the text by the turn's own position (`data-o` on each turn) plus the code points before it, and sent with a code; a click on a highlight shows its codings, with a note to save and a way to remove each. On the Codebook page a code is added, renamed, described, moved, coloured, merged or deleted (the last two on a second click; no browser dialog). Each change goes through `Study` (the same `add_codings`, `add_code` and the rest that the app's pages used), is saved in the project file, and the `.qdpx` is written a moment later (`Desk.touch`).
- **Who may ask.** Requests must be addressed to this computer at this port. The program opens the browser at an address carrying a key made at that start, and answers with a pass: a session cookie, `HttpOnly`, `SameSite=Strict`, which is not the key. A page the reader opens themselves (a bookmark, a typed address) is given the pass too; a visit that arrives from another website is not. The pages themselves, being anonymised text, are readable without it. The state of the project, the recordings and every change need it; a change also needs a header a form cannot send (`X-From-Site`) and, where the browser says where it came from, the site's own origin. The pass opens nothing of the workflow program's.
- **Two programs, one project file.** Each reads the project file again when the other has written it (`Study.fresh`) before it changes anything. Two changes in the same instant from the two programs could still lose one; the researcher works in one at a time.

**Not tested on Windows at the time of writing:** `Open-site.cmd` itself, *Open the site* (which uses `os.startfile`), and replacing the site's folder while the site's window is open (the program moves its working folder out of the site so that the folder can be replaced, but a Command Prompt window started in the folder may hold it).

**Choices by Claude, for Adam to overrule.** (a) Step 4 keeps "build into the project" as 4c, between tidying and coding, although no AI takes part in it, because that is its place in the order of work. (b) The suggestions of a second look are decided in step 2, not in 4a. (c) The second look is still not offered by copy and paste. (d) The site's port is 8792. (e) A change to the codebook reloads the Codebook page; a coding redraws the turns in place. (f) Coding on the site is recorded under the project's "your name as coder". (g) The words of the site and its folder are under folding headings in step 5.

## 14. The inbox, and a folder for each kind of download (built 1.1.0)

Asked for by Adam (2026-12-03): Zoom gives two artefacts Qualcite had no place for, the audio-only `.m4a` and the chat file; each is to have a store of its own, kept for possible later use; and new downloads are to be dropped in one place from which Qualcite, as an initial step, sorts them into their folders. He gave the rule that tells a chat from a transcript: the second half of the name, `_RecordingnewChat.vtt` against `_Recording.transcript.vtt`.

**The locked store** (`model.LOCKED_DIRS`) is now `inbox`, `raw`, `recordings`, `audio`, `chat`, `audit`, `backups`. A store made before 1.1.0 gains the new folders the first time the Workflow page reads it. All are identifiable; none is ever in the project folder or connected to an AI.

**The rule** (`model.kind_of_download`), applied to the file's name alone, in this order: a name containing `newChat`, or a file called `chat.txt` or `chat.vtt`, is a chat; any other `.vtt` is a transcript; a video ending (`.mp4`, `.m4v`, `.mov`, `.webm`) is a recording; any other recording ending (`.m4a` and the rest) is audio; anything else is not Zoom's and is left alone. No file is opened to decide.

**Sort the inbox** (`Prepare.sort`, the button above step 1; not a numbered step, so the six numbers stand). Each file in `inbox` is moved to its folder. It is moved, never copied, and never put in place of another: where one of that name is already stored the newcomer stays in the inbox, as does anything the rule does not place. The same click puts right a file in the wrong folder: a chat among the transcripts, an audio file among the video. It reports counts only. The line at the top of the page asks for it whenever the inbox holds anything.

**A chat is never read as an interview.** It ends in `.vtt`, and the scripts of steps 1 and 3 read every `.vtt` in `raw`. So a chat is not counted as a transcript, and Scan and Apply stop with a plain message while one is in `raw` (`Prepare.no_chat_in_raw`), until it is sorted.

**Recordings.** `media.py` looks in `recordings` and then `audio`: the video where an interview has one, else the audio. The record in the locked store now holds `folder/name`; a bare name from before is read as being in `recordings`. Qualcite does nothing with a chat file but keep it.

**Choices by Claude.** The name is `inbox` (Adam's word was "clearinghouse", and he asked for a better one). Audio files already in `recordings` are moved to `audio` by the sort, since that is now their place. A duplicate is left in the inbox, not compared and not deleted. The synthetic study's recordings, which are audio, are now made in `audio`.

## 15. Version 2: the site shows the words as spoken, restored on this computer (stages 1 to 3 built in 1.9.0, stage 4 in 1.9.1; 5 to come)

Adam, 2026-12-04: "I've changed my mind about the web site appearance. It should be like what AnonTranscripts builds, with the anon transcripts mapped back to non-anon transcripts in the web build stage (maintaining non AI exposure). This is a major change, so we are going to version 2." Where this section differs from sections 1, 2, 4, 11 and 13 and from fixed decisions 3, 6, 7 and 16 in `CLAUDE.md`, this section is the design. The build order is at the end, with what is built so far.

**Adam's decisions (2026-12-04).**

1. The version is 2.0.0.
2. The site looks like the one AnonTranscripts step 5 builds (the `qdpx-to-website` pages in `upstream/`).
3. The site shows identifiable text. It is made at the site step, on the researcher's computer, with no AI.
4. The text is the **tidied** wording with the real wording put back from the table ("reverse the table"), not twins rewritten from the raw `.vtt`.
5. The site has an **edit transcript** feature: on an interview's page, beside the recording, the researcher corrects a turn from what is seen and heard.
6. The site is written **in the locked store**.
7. Coding by hand stays on the site and is **carried back** to the anonymised project.
8. Step 6 writes an **identifiable NVivo file with synchronised recordings**, as AnonTranscripts step 6 does.

**What does not change.** Steps 1 to 4, the lock, the inbox, the one switch for each AI job. The project folder holds anonymised material only, and the project file remains the record of the text an AI reads, the codebook and every coding. An AI session is given what it was given before. The anonymised `.qdpx` is still written at every change of substance and is still the only file read back.

**What is reversed.** "Every Qualcite site shows anonymised transcripts" (fixed decision 3). "No identifiable outputs" (6) and "no identifiable view" (7), for the site and the NVivo file; Qualcite's own Workflow page still shows no transcript. Rule 2.5 (the table is the only identifiable thing Qualcite makes) and rule 2.6 (no identifiable text anywhere). The site's folder beside the project folder (16, section 13). Rule 2.2 is restated below, since there are now three crossings, not one.

**Two zones, as before; the site changes sides.**

| | Project folder | Locked store |
|---|---|---|
| Gains | nothing | `restore` (what step 3 replaced, occurrence by occurrence), `edits` (the researcher's corrections as typed), `web` (the site), `nvivo` (the identifiable NVivo file) |
| Loses | the site's default place, `web` beside it | |

`model.check_site_place` is turned round: a site must be inside its project's locked store. A site that 1.x wrote beside the project folder holds anonymised text; it is left alone and reported in step 5, as a site inside the project was in 1.0.0.

**Restoring (step 5, no AI).** The table alone cannot be run backwards: several spoken forms share one pseudonym, and `[a name]` stands for whoever it replaced. So step 3 keeps, in `restore/`, a record for each transcript of every substitution it makes: the cue, its time, the order within the cue, what was written and what it replaced. The audit already lists these for reading; this is the same list for a program. The anonymised output of step 3 is unchanged by it, so a transcript already tidied and coded is not sent back for anything. At step 5 each tidied turn (which knows the cues it was made from) has its pseudonyms and markers matched, in order, against the record for those cues, and the original wording put back. Where tidying has dropped, moved or joined them so that the count does not agree, the builder restores what is unambiguous from the table and leaves the rest as the marker, shown as not restored; the build reports how many, and the researcher puts them right with the edit feature. Restoring yields, for every turn, an exact map between positions in the anonymised text and positions in the restored text, because each difference is a known replacement. Everything below rests on that map.

**The look.** The pages and their names are the upstream builder's: Overview, Corpus, Codebook, the code-by-group page (upstream's Cohorts, for the project's own groups, and absent where it has none), Search, About, Ethics; the recording plays in the floating panel. The coding controls of 1.0.0 and the new edit control are added in that style. Every page says at its top that it holds real names and is not to be shared, published, pasted or shown to an AI.

**The site's program.** `siteserve.py` stays, started by `Open-site.cmd` in the site's folder, because coding, editing and playback need a program. Pages opened from disk are read-only and silent, as now.

**Coding carried back.** A selection on a page is in restored text. The program maps its ends to the anonymised text through the turn's map and stores the coding there, in the project file, exactly as 1.0.0 does. An end that falls inside a restored name is moved out to the whole name. Shown codings are mapped the other way. Because the map is exact there is no "not placed" remainder of the kind AnonTranscripts step 3 reports. Only positions and a code cross; no text.

**Editing a turn.** The corrected wording, as typed, is kept in `edits/` in the locked store and shown on the site at once. It reaches the anonymised project only through the table: the edited turn is anonymised by the same function step 3 uses, and the result replaces that turn's text in the project. If the edit brings in a capitalised word that is neither in the table nor already in the turn, nothing crosses: the edit is held on the identifiable side, the page says so, and step 2 lists it for a decision (replace, keep, ignore), after which it crosses or does not. Codings in an edited turn are placed again by their words; any that cannot be are listed, never dropped silently. Proposed by Claude and accepted by Adam (2026-12-04, "go ahead"); built in 1.9.1, as set out under "Stage 4 as built" below, where "the turn" in the rule above became "the interview".

**Rule 2.2, restated.** Three things cross from the identifiable side to the project folder, and nothing else: anonymised transcripts (step 3); positions and codes (coding on the site); an edited turn after it has passed through the table. What crosses back for an AI to read remains numbers only.

**Step 6.** Two files. The anonymised `.qdpx` in the project folder, as now. The identifiable NVivo file in `nvivo/` in the locked store: restored text, one row per turn split where a coded passage begins or ends, the recording linked and not copied, a Case for each participant with the group as an attribute, a Set for each group. The NVivo limits found on 2026-11-22 (parts of at most 30,000 characters) are kept.

**For an AI session.** Unchanged, and more important: the site is now identifiable in every page. Never connect the locked store; never accept a screenshot or a paste from the site. Development is on the synthetic study, whose "real" names are invented, so restoring, the map, editing and the NVivo file can all be tested in a session.

**Build order.** (1) Step 3 writes the restore record; tests that the anonymised output is byte for byte what it was. (2) `restore`: the restored text and its map; the site built from it, in the locked store, in the upstream look. (3) Coding through the map. (4) Editing a turn. (5) The identifiable NVivo file. (6) Help, README, changelog, the Windows check; the version becomes 2.0.0 when (1) to (5) pass.

**Choices by Claude, for Adam to overrule.** (a) Restoring goes by the record of each substitution, not by the table read backwards. (b) A marker that cannot be restored is left as the marker and counted, not guessed. (c) The anonymised `.qdpx` is kept beside the identifiable NVivo file, and only the anonymised one is read back. (d) An edit made by the researcher from the recording does not send the transcript back for a second look. (e) The folders are named `restore`, `edits`, `web` and `nvivo`. (f) Upstream's "schedule-specific" marking of codes is still not taken.

**Built so far (1.9.0, 2026-12-04).** Stages 1 to 3: `anonymise_vtt.py --restore` and `Prepare.apply`; `app/restore.py`; the site in `<locked>/web` (`model.site_place`, `check_site_place`), built from `sitebuild.restored`; `siteserve.Desk.change` takes a selection through `restore.Map`. In 1.9.0 `app/edits.py` was a placeholder that said no turn is corrected; stage 4 filled it in (below). Step 6 is as it was in 1.1.0.

**Found in the building.**

- *Without the locked store there is no hand coding.* The site is the only place interviews are read and coded, and it now needs the store. A project opened on a second computer before OneDrive has brought the store down can use steps 4 and 6 and nothing of step 5. This follows from decisions 6 and 7 together.
- *The restored wording is the raw wording.* On the synthetic study, each interview restored from Zoom's own turns is, word for word, the text those turns give when made straight from the raw transcript (`tests/test_restore.py`). With tidied wording it is the tidied text with the names back.
- *The mark kept in the project folder* (`records/site.json`, to tell whether the site is out of date) is one SHA-1 over the project's own fingerprint and the hashes of the records in the locked store. It is a number; no text can be read from it.
- *Speaker labels* come back from the record's own cue, so two labels that step 3 gave one name are told apart again; a restored label is known as a researcher where its anonymised label was.
- *A marker spoken as itself* (a pseudonym that is also an ordinary word in the transcript) is recognised from where step 3 made its replacements in the cue, and left alone.

**Stage 4 as built (1.9.1, 2026-12-04).** Accepted by Adam beforehand: the rule for crossing; that 4c must keep corrections (`work/edits`); that an edit does not send the transcript back for a second look. Decided by him at the start of the build: step 2 shows the held word itself, with the interview's anonymised name and the turn's time, and no sentence around it; undo is one step, back to the wording before any correction.

- *Two records.* `<locked>/edits/<source id>.json` (identifiable): for each corrected turn, by its time, the wording as typed, where it stands (`crossed`, `held`, `ignored`), the map to its anonymised form, and earlier wordings. `<root>/work/edits/<source id>.json` (anonymised): the turn as it was built (`was`), as corrected (`now`), and which writing of the anonymised transcript the correction was made for.
- *The same function.* `anonymise_vtt.anonymise_cues` is the body of step 3's `anonymise_file`, unchanged; `Turns.turn` gives it the typed turn as one more cue of its own transcript, with that transcript's speaker labels (from step 3's record) and participant code (from the manifest), so the interviewee and a shared first name are settled as step 3 settles them. Put to it, every restored turn of the synthetic study comes back as the anonymised turn the project has (one exception, which is an improvement: a name Zoom split over two cues is replaced once).
- *The map of a corrected turn is exact,* because the function reports each replacement it made: `edits.pieces_of`. If the typed turn cannot be rebuilt from its anonymised form and those replacements, nothing crosses.
- *What holds a correction* (`edits.new_words`): in what the table left unreplaced, a capitalised word, or a run of them, that is not a term of the table, not a word the researcher has kept, not on the scan's own list of ordinary words, and not already in the interview's anonymised text; and any e-mail address, web address or phone number not already there. A word that begins a sentence passes if it is used in lower case anywhere in the project's anonymised texts. **Not caught:** a name typed without its capital.
- *Held, ignored.* Nothing is written to the project. On the site the typed turn stands for the whole turn of the project (a map of one piece), so a selection in it takes the whole turn. Step 2 reads the held words from the locked store for the researcher's screen (`prep/status` gives them; they are never written to the project folder). Replace puts a row into the table by the same `add` as a row of the researcher's own, then every held correction is tried again; Keep adds the word to `edits/_kept-words.json` in the locked store.
- *Codings* (`edits.put`): outside the turn, untouched or moved by the change in length; inside it, exact where the words before or after the change are the same, otherwise by `text.Carry` on the two wordings. Those that cannot be placed go to `backups/lost-codings-*.json` (anonymised passages) and to the page (the words as the page showed them).
- *4c* (`sources.with_corrections`): a correction is put back only where the turn is word for word its `was` **and** the anonymised transcript is the writing the correction was made for. Otherwise it is set aside and counted, and only its time is kept in the project (not its wording, since the transcript has been anonymised since). The reason for the second condition: 4c runs without the table, so it cannot anonymise a correction again; a term added to the table after a correction crossed could otherwise come back into the project through it.
- *Step 3 again* (`edits.recross`, after Apply): every correction goes through the table as it now is, and its record in the project then names the new writing of the transcript, which is what lets 4c put it back.
- *Set aside on the site.* A correction whose turn in the project is no longer the wording it was made for is not shown; the turn is marked, and the editor offers the earlier typed wording to use again.
- *The site's program* takes `turn` and `turn/undo` under the same checks as a coding (the pass, the header, the origin), and gives the editor a turn's state at `turn/<source id>?t=<time>`.

**Choices by Claude in stage 4, for Adam to overrule.** (a) "Already in the interview" is judged on the interview's anonymised text, word by word, case kept. (b) Words side by side are one phrase and one decision. (c) *Keep* is remembered for the project, in the locked store, and is not a row of the table; a word that should be on the *Retained verbatim* sheet is put there with *A row of your own*. (d) A sentence-initial word unknown to the project in lower case is held. (e) Typing a turn back to its original wording is the same as undo. (f) A turn whose time another turn shares cannot be corrected. (g) An interview anonymised before 1.9.0 (no record) cannot be corrected until step 3 is run once. (h) The speaker and the time of a turn cannot be changed, and turns cannot be split or joined.

**Still to come: stage 5,** the identifiable NVivo file (step 6, above). It will take corrected turns from the same picture the site is built from (`sitebuild.restored`).

## 16. Version 3: drafted and tidied by a model on this computer; anonymised afterwards, and only for an outside AI (approved 2026-12-06; nothing built)

Adam, 2026-12-05: Qualcite should be "semi automated to build from dump of Zoom data into the inbox through to generation of website with synced normalised transcripts and video. While doing this, it creates anon twins which can stand as a separate step to go through AI to generate the autocodes, which another feature of Qualcite then incorporates into the website." And on 2026-12-06: "The user checks and edits the table, but the table is to the largest extent possible created by the Open LLM." Where this section differs from section 15 and from fixed decisions 11, 14 and 17 in `CLAUDE.md`, this section is the design. The proposal as put to him, and his answers, are in the Claude.ai Project: `claude/Qualcite-3.0.0-design.md` and `claude/Qualcite-3.0.0-decisions.md`.

**Why.** A language model that runs on the researcher's own computer can read the real wording without any text leaving the machine. So the two jobs that waited on the researcher or on an outside AI, drafting the table and tidying the wording, can be done here. Anonymising is still needed, but only for what is sent out to be coded.

**Adam's decisions (2026-12-05 and 06).**

1. The version is 3. 1.9.2 is the last of the version 2 line; version 2's stage 5 (the identifiable NVivo file) is built as part of version 3.
2. Two lines. A main line from the inbox to the site, on this computer, with no outside AI. A side line that sends anonymised twins to an outside AI for coding and brings the codings back to the site.
3. The table is drafted by the local model: what identifies, what kind of thing it is, which spellings are one person or place, and the normal form of a name Zoom misheard. The researcher checks and edits.
4. The wording is tidied by the local model, checked mechanically.
5. After the researcher has settled the table, Qualcite runs unattended to a built site: every tidied row that passes the checks is kept, any that fails goes back to Zoom's wording, and a report is left to review.
6. One table serves normalising and anonymising.
7. A twin is always made during the run.
8. **The only job of an outside AI** is to take a prompt Qualcite generates, auto-code the anonymised twins, and return the codings in a form Qualcite puts into the site. There is no second look by an outside AI and no tidying by one.
9. Governance is carried forward.
10. The approach is acceptable to his ethics approval. The laptop is as it is (Intel Core Ultra 7 356H, 32 GB, integrated graphics, no discrete card): the work is fitted to it.
11. From his start prompt of 2026-12-05, still standing: the only outgoing connection Qualcite may make is to a model server on this same computer that he has configured (loopback only, checked after resolution, no proxy, no redirect, standard library); full tidy is the default and light rewording is acceptable for thematic analysis; fillers are removed; coding by a local model is out of scope.
12. Left to Claude: which model, after Phase 0; the interim numbers 2.9.x.

**The main line.** (1) The inbox is sorted. (2) The table is drafted, unattended: the scan as now, then the model's additions, each arriving as a suggestion in the list step 2 already has. (3) The researcher checks the table: the one thing that waits for him. (4) The run, unattended, for each transcript: names set to their normal form by the table; the model tidies a chunk at a time; each row checked; the twin made from the tidied turn by the table; the project and its `.qdpx` brought up to date, codings carried; the site built. (5) A report: rows kept and reverted and by which check, the share of words changed, the time, and the record of the run (model and its file digest, server, settings, prompt version, thresholds). (6) The site, as in 1.9.x.

**The side line.** Before a twin can be exported, the local model reads the twin itself and reports anything that still identifies someone; what it finds goes to the table as suggestions. This takes the place of the outside second look (proposed by Claude; everything stays on this computer). Then the coding hand-over, the import, and the codings on the site through the map, as built.

**What changes underneath.**

- *The order is turned round.* Until now: anonymise, tidy the anonymised text, put the real wording back at the site. Now: tidy the real wording, then derive the twin.
- *The two places keep their meaning.* The project folder holds anonymised text, the codebook and every coding, and is the only thing an AI session is given. The locked store gains the normalised transcripts.
- *The map comes from anonymising forward.* 1.9.1 already anonymises one turn by step 3's own function, which reports each replacement, and builds an exact map from that (`anonymise_vtt.Turns`, `edits.pieces_of`). Every turn is now treated so. Restoring by step 3's record (`restore.Record`) is retired; `restore.Map` stays.
- *The table.* The Participants sheet's pattern (canonical name, variants) is extended to the other sheets, with the replacement and where the row came from (scan, local model, researcher).
- *Replacements are written by code,* by the conventions in `app/pipeline/references`, from what the model found and grouped: one across all interviews, never another participant's real name, never one marker for two people.
- *The scan stays underneath:* the model adds to its list and takes nothing off.
- *Tidying.* The approved table is applied and each entry hidden behind a placeholder before a chunk goes to the model, so tidying cannot undo what the researcher approved; a spelling the table does not list, met while tidying, is proposed to the table, not changed silently. The checks: every source cue accounted for; shrinkage within a bound; nothing added; negations, numbers and quantities kept; placeholders intact; no new capitalised word; alignment good enough to keep the transcript in step with its recording; and one hash over everything outside the model's reach, before and after.
- *A turn corrected on the site* keeps the rule of 1.9.1: shown at once; its twin held where it brings in a name the table does not know.

**Phase 0, before anything is built.** On the laptop: a model server bound to 127.0.0.1 in a folder outside OneDrive (llama.cpp's own server, Vulkan build, unless its documentation at install says otherwise); two or three models of different sizes; on the synthetic study, the tidy prompt with its checks (speed, time per interview-hour, pass rate by check, words changed) and the finding prompt against the study's key (what the scan finds, what the scan with the model finds, false alarms). With the outside second look gone, the model's recall is the main protection of a twin, so it decides the choice ahead of speed. Real wording is never shown to a session: Adam reads the result on a real interview himself.

**Build order.** (1) The model client, the connection rule, `config/model.json`, a scripted fake model. (2) Drafting the table. (3) The normal-form column, normalising, placeholders. (4) Tidying with its checks. (5) The twin and its map; the project built from twins. (6) The run, its report and record; the Workflow page in two lines. (7) The local second look at the twins. (8) The site from the normalised text; corrections. (9) The identifiable NVivo file. (10) Governance; Help, README, changelog, the Windows check. Interim numbers 2.9.x; then 3.0.0.

**Open.** Claude's reading of Adam's answer on normalising is that the model proposes the normal form at the table stage and the tidying pass does not also correct names on the fly; he has been asked to say if he meant otherwise.
