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

**Location.** The locked store is on OneDrive, at `\Qualcite-locked\<project>` directly under the OneDrive root. On Hannah that is `D:\OneDrive - The University of Melbourne\Qualcite-locked\<project>` (`O:\Qualcite-locked\<project>`). Local storage is not acceptable: Qualcite does not offer a local disk and refuses a locked store that is not under `<OneDrive root>\Qualcite-locked`.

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
- The text is anonymised; the recording is not. A real name spoken aloud will be heard. That is accepted under "local edition only" unless Adam decides otherwise (roadmap question 4).

## 5. Layout on disk (built in 0.9.0; folder names still open to change)

```
<research folder>\<project>\            PROJECT ROOT - anonymised only
    qualcite-project.json               id, name, groups, sources, codebook, codings
    anonymised\                         <Group>_<Pseudonym>_anon.vtt, one per interview
    work\                               text\<source id>.txt, the text that is read and coded;
                                        tidy\<name>\, pieces for Claude and the rows it writes;
                                        review\candidates.md
    qdpx\                               the anonymised project, uncoded and coded
    ai_export\                          what an AI is asked to code
    site\                               the built pages (anonymised text)
    records\                            numbers-only records of each run; sources.json
    backups\                            earlier anonymised texts; lost-codings lists

<OneDrive root>\Qualcite-locked\<project>\             LOCKED STORE - identifiable
    raw\                                Zoom *.vtt as downloaded
    recordings\                         *.mp4, *.m4a
    Anonymisation_Table.xlsx            the audit key
    Anonymisation_Review.xlsx           the researcher's working sheet
    audit\                              per-transcript audit, manifest.json, media.json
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

**Small modules, one job each, beside `model.py`.** `qualcite.py` is the one entry point and holds only the web server and the command line. `text.py` parses turns and carries positions from one wording to a newer one; `search.py` is the query language; `study.py` is the codebook, the codings and the views the pages show; `sources.py` builds each source's text, runs tidying and carries codings across; `media.py` finds recordings; `exchange.py` writes the AI export, imports an AI's codings and writes the `.qdpx`. Only `model.py` and `media.py` touch the locked store, and only `model.py` runs the pipeline scripts that read raw transcripts.

**A source's working text.** Each source has one text, `work/text/<source id>.txt`, one turn per paragraph. It is built from the source's `*_anon.vtt`: from the tidied rows where Claude has tidied every piece of that transcript, from Zoom's own turns otherwise. Codings are character positions in it. The project file records, for each source, the fingerprint of the `.vtt` its text was built from, so the Prepare page can say which sources have changed since.

**Anonymising again.** The new text is built, the codings are carried to the new wording by aligning old and new turn by turn and word by word (the alignment that 0.6.2 used between its two versions, now used only between an older and a newer anonymised text), the old text goes to `backups/texts/`, and codings that cannot be placed are listed in `backups/`. Rows tidied from the earlier wording are never used, because they could still hold what has since been replaced: the pieces cut for Claude record the cues they were cut from, and tidied rows count only while those cues are the transcript's current ones. Earlier texts in `backups/` and earlier AI exports are not purged; Help tells the researcher to delete them after fixing a missed name.

**Recordings.** `media.py` writes `audit/media.json` in the locked store: for each source id, the recording's file name, found through the anonymiser's manifest (which raw file made which output) and Zoom's file names. Pages receive only a state (`ok`, `none`, `gone`, `online`, `nostore`) and a kind (audio or video). A file whose Windows attributes mark it as held online by OneDrive is reported as not downloaded and is not opened, since opening it would start a download.

**Requests.** A request must be addressed to `localhost` or `127.0.0.1` at Qualcite's own port. Everything except the interface's own files and `/api/ping` must carry the key made at that start, which the page is given when it loads; a recording or a download carries it in its address because a page cannot give those a header. Writes also need the `X-Qualcite` header and take the key from the header only.

**What goes to the page from Prepare.** The counts each step returns, and the pipeline's own output, which names files in the locked store. That output is for the researcher's screen only: the record kept in the project root holds the counts and nothing else, and the command line prints counts only.
