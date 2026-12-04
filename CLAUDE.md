# Qualcite — CLAUDE.md (hub)

**Project:** Qualcite — one local application that takes raw Zoom `.vtt` interview transcripts through anonymisation, tidying, coding (by hand and by AI on anonymised text only) to a REFI-QDA (`.qdpx`) project and a localhost research site with synced recordings. It generalises the specialist work that produced GenIFER Web.

**Owner:** Dr Adam Taylor, Faculty of Education, The University of Melbourne.

**Home:** `D:\Projects\Qualcite` on Hannah. Claude.ai Project: "Qualcite".

**Phase:** Version 1.1.0 (2026-12-03: the inbox, and stores for audio and chat, `docs/DESIGN.md` section 14) on top of 1.0.0 (2026-12-02), on `main` since 2026-12-03 at Adam's word (no branch is kept); not yet run on Windows: after his review of 0.18.0, Qualcite is one Workflow page of six steps (1 Scan, 2 Build, 3 Apply, the lock, 4 Hand over, 5 Site, 6 NVivo file) with each thing done in one place, and the site is apart from Qualcite: its own folder (`web` beside the project folder), its own program (`app/siteserve.py`, started by `Open-site.cmd`), where interviews are read, played and coded by hand. `docs/DESIGN.md` section 13 is the design and prevails over sections 9, 11 and 12 where they differ. Phase 8 (Governance, run by Adam) continues on this version; Phases 1 to 7 are in `docs/ROADMAP.md` and the log.

## Read order for any session

1. This file.
2. `CLAUDE-reference.md` — folder map, the three inputs and their versions, script provenance, the lock, conventions.
3. `CLAUDE-log.md` — status log and decisions; append, never overwrite.
4. `app/pipeline/README.md` — the one pipeline: each script, its origin and what has changed.
5. `docs/DESIGN.md` — the settled design: the project root and the locked store, the rules Qualcite enforces, media, migration.
6. `docs/ROADMAP.md` — the merge plan, phase by phase, and the open questions.
7. Before changing the app: `README.md`, `docs/CHANGELOG.md`, and the whole of `app/*.py` and `app/ui/`.

## Fixed assumptions and decisions (Adam, 2026-11-28)

1. Source transcripts are always raw Zoom `.vtt` files.
2. Synced media (click a timestamp, play the recording from there) is a core feature.
3. Every Qualcite site shows **anonymised** transcripts. This is the difference from GenIFER Web, which shows identifiable text.
4. **One merged app.** The 0.6.2 live coding app and the AnonTranscripts workflow (with its static-site build) become a single application.
5. **Local edition only.** Every site plays the recordings, so every site is treated as identifiable in use and stays on the researcher's computer. No shareable, media-free edition is built.
6. **No identifiable outputs.** No identifiable twin texts, no identifiable project, no identifiable NVivo file. The one exception is the **Anonymisation Table** (`.xlsx`), which Qualcite builds and keeps so that anonymised data can be audited back to the raw data. It is a research-audit record, not a research tool.
7. **No identifiable view.** The app shows anonymised text only. Existing 0.6.2 projects are not a reason to keep the view.
8. **Identifiable material lives outside the research folder.** Raw `.vtt` files, recordings and the Anonymisation Table are kept in a locked store that is outside the root of the folder where the project is set up. The project root holds anonymised material only. The locked store is on OneDrive at `\Qualcite-locked\<project>` under the OneDrive root; local storage is not acceptable. Its path is recorded in Qualcite's machine-specific config, not in the project.
9. **No GenIFER cohorts in Qualcite or in the generalised skills.** The four codes hard-coded in AnonTranscripts' `anon_table.py` 2.1.1 (`PST`, `BT`, `MT`, `ITE`), its default of `PST` for a blank cell and its fixed Excel drop-down are not to be carried over. Participant groups are defined by the researcher for each project, and a project may have none (`docs/DESIGN.md` section 8).
10. **0.6.2 is retired; Qualcite starts again.** No compatibility with 0.6.2 and no migration. The new app does not open a 0.6.2 project; a new project is started from an old project's raw data. **Governance is the first project.** The 0.6.2 code remains at the tag `v0.6.2` to draw on (`docs/DESIGN.md` section 6).
11. **Decided at the start of Phase 4 (2026-11-28).** Every transcript is anonymised by Qualcite from its raw Zoom file: there is no route for transcripts anonymised elsewhere. Nothing is imported (no Word, text or study-folder transcripts; `.qdpx` import returns in Phase 5 for codebook and codings onto existing sources only). No Word transcripts for NVivo: the `.qdpx` is the route. One copy of the program: `D:\Projects\Qualcite` is both the development copy and the copy that is run; revisit at close-out.
12. **Decided for Phase 5 (2026-11-28).** The automatic `.qdpx` is one fixed file, replaced each time. A validation package is acceptable inside `app/pipeline` only. A `.qdpx` is read back for its codebook and codings onto sources already in the project, and for nothing else: never a source, never a text. For reading back, the same text means the same words however line ends are written (NVivo rewrites them). A code that differs in a returning file keeps Qualcite's version. The import never removes a coding. The anonymised NVivo file with media is left to Phase 6. Adam opens Qualcite's `.qdpx` in NVivo 15 himself; nothing is claimed to work there until he has.

13. **Decided for Phase 6 (2026-11-28).** The site is a separate, read-only set of pages; the app stays the place where the work is done. Every interview plays in full against its recording: spoken names are accepted under "local edition only", and no turn is left unlinked. The anonymised NVivo file with media is dropped. Qualcite ships an editable template for the Ethics and About pages, kept in the project file once edited.

14. **Decided for Phase 7 (2026-11-28).** The Spark route comes into Qualcite as a second AI route, for tidying and for coding, by copy and paste; the upkeep of a Spark dataset of coded examples is not taken. The hand-over report has a page of its own. Claude's second look returns as a file the app reads, accepted or rejected row by row; the four boxes stay for the researcher's own rows. The Phase 6 choices on the site (every code has a page; the Groups page counts interviews; coders' names and notes shown; the link to `localhost:8791` on a page opened from disk) are kept.

15. **Decided at the start of Phase 8 (2026-11-29).** Nothing about Governance shapes the program: groups and what an ethics approval allows belong to each project's settings. Of the Phase 7 choices: the name Claude's codings are recorded under is a setting ("Claude (auto)" until changed); the copy-and-paste AI may be given a web address, shown as a link on the Hand-over page; every second-look suggestion and its decision is recorded in the locked store (`audit/second_look.csv`); the rest are kept, including that a transcript anonymised again goes back for a second look. Fixes made while Governance runs are not released one by one with tags: each upgrade replaces the copy before it, with the version number and changelog kept.

16. **Decided on review of 0.18.0 (2026-12-02).** Version 1.0.0. The six steps of AnonTranscripts are the workflow, and every action has one place. Qualcite writes the site to a separate location and does not present it: no Sources, Codebook, Search or Site page, no serving of the site, no playback in Qualcite. Plain coding by hand is done on the built site. The site has its own launcher, which plays recordings from the locked store found through this computer's `config/projects.json`; the site's folder defaults to `web` beside the project folder. This replaces "the hand-over report has a page of its own" (14), "playback through the app only" and "Qualcite serves the site" (13), and the app as the place where coding is done (4, 13).
17. **Version 2 (2026-12-04; design in `docs/DESIGN.md` section 15, not yet built).** The site is to look like the one AnonTranscripts builds and to show identifiable text: the tidied wording with the real wording restored at step 5, on the researcher's computer, with no AI. It is written in the locked store. Coding by hand stays on the site and is carried back to the anonymised project; a turn can be corrected on its page beside the recording; step 6 also writes an identifiable NVivo file with synchronised recordings. This reverses 3, 6 and 7 for the site and the NVivo file, and the site's folder in 16. The project folder still holds anonymised material only, and an AI still reads nothing else.

## Hard constraints

- **No forks or branches** (Adam, 2026-12-03). Work goes onto `main`: a session's clone stays on `main` and returns its commits to `main`.

- **The AI reads anonymised text only.** Never open raw `.vtt` files, recordings, an Anonymisation Table, a review workbook, audit logs or any identifiable transcript. Command-line work on a real project prints counts only.
- **Develop against synthetic data** (`python -B tools/make_synthetic_study.py` builds it in `scratch/synthetic`; `python -B -m unittest discover -s tests` checks it). Never run or test Qualcite against a real study folder from an AI session. Sessions for this project connect `D:\Projects\Qualcite` only, and never the OneDrive root, `O:\` or `Qualcite-locked`; everything needed from AnonTranscripts and the skills is snapshotted in `upstream/`.
- **No network.** Qualcite listens on 127.0.0.1 only and makes no outbound connections: no API calls, no external scripts or fonts, in the app or in any page of a site it builds.
- **Do not edit `upstream/`;** it is a frozen baseline. The skills are left as they are until Qualcite is the source of truth.
- **Commit routinely.** Commit each coherent change as it is finished, with a plain message. The remote `origin` is the private GitHub repository `adamjohntaylor/qualcite` (Adam, 2026-11-28). The shell on Hannah cannot push: a Claude session pushes by bundling the repository into `scratch/`, staging the bundle to its cloud workspace and pushing from there (branches only; tags are refused, so Adam pushes those with `git push origin --tags`). Nothing from a real study is ever committed.
- **Dependency-light.** Python standard library for the app; packages only inside `app/pipeline`: `openpyxl` (table) and `lxml` (schema validation of the `.qdpx` since 0.11.0; the site builder turned out to need no package). Plain JavaScript, no build step. Pure ASCII in `.py` and `.cmd`; CRLF in `.cmd`.
- **Folder hygiene.** New files go in the folder for their kind, never loose at the top. Superseded files go to an `archive\` folder with a `YYYY-MM-DD_` prefix; never delete.

## Keep this file lean

Substance goes in `CLAUDE-reference.md`, `docs/ROADMAP.md` or the code's own docs. When something changes, append an ISO-dated row to `CLAUDE-log.md`; if a canonical fact changes, update `CLAUDE-reference.md`.
