# Qualcite — CLAUDE.md (hub)

**Project:** Qualcite — one local application that takes raw Zoom `.vtt` interview transcripts through anonymisation, tidying, coding (by hand and by AI on anonymised text only) to a REFI-QDA (`.qdpx`) project and a localhost research site with synced recordings. It generalises the specialist work that produced GenIFER Web.

**Owner:** Dr Adam Taylor, Faculty of Education, The University of Melbourne.

**Home:** `D:\Projects\Qualcite` on Hannah. Claude.ai Project: "Qualcite".

**Phase:** Setup complete (2026-11-28). Next: Phase 1 of `docs/ROADMAP.md`. No code has been merged yet; the app in `app/` is still Qualcite 0.6.2, unchanged and working.

## Read order for any session

1. This file.
2. `CLAUDE-reference.md` — folder map, the three inputs and their versions, script provenance, the lock, conventions.
3. `CLAUDE-log.md` — status log and decisions; append, never overwrite.
4. `docs/ROADMAP.md` — the merge plan, phase by phase, and the open questions.
5. Before changing the app: `README.md`, `docs/CHANGELOG.md`, and the whole of `app/qualcite.py` and `app/ui/`.

## Fixed assumptions and decisions (Adam, 2026-11-28)

1. Source transcripts are always raw Zoom `.vtt` files.
2. Synced media (click a timestamp, play the recording from there) is a core feature.
3. Every Qualcite site shows **anonymised** transcripts. This is the difference from GenIFER Web, which shows identifiable text.
4. **One merged app.** The 0.6.2 live coding app and the AnonTranscripts workflow (with its static-site build) become a single application.
5. **Local edition only.** Every site plays the recordings, so every site is treated as identifiable in use and stays on the researcher's computer. No shareable, media-free edition is built.
6. **No identifiable outputs.** No identifiable twin texts, no identifiable project, no identifiable NVivo file. The one exception is the **Anonymisation Table** (`.xlsx`), which Qualcite builds and keeps so that anonymised data can be audited back to the raw data. It is a research-audit record, not a research tool.

## Hard constraints

- **The AI reads anonymised text only.** Never open raw `.vtt` files, recordings, an Anonymisation Table, a review workbook, audit logs or any identifiable transcript. Command-line work on a real project prints counts only.
- **Develop against synthetic data.** Never run or test Qualcite against a real study folder from an AI session. Sessions for this project connect `D:\Projects\Qualcite` only; everything needed from AnonTranscripts and the skills is snapshotted in `upstream/`.
- **No network.** Qualcite listens on 127.0.0.1 only and makes no outbound connections: no API calls, no external scripts or fonts.
- **Do not break 0.6.2 until its replacement is tested.** It is in use (see `config/projects.json`). Do not edit `upstream/`; it is a frozen baseline.
- **Dependency-light.** Python standard library for the app; `openpyxl` (table) and `lxml` (site builder) only where already required. Plain JavaScript, no build step. Pure ASCII in `.py` and `.cmd`; CRLF in `.cmd`.
- **Folder hygiene.** New files go in the folder for their kind, never loose at the top. Superseded files go to an `archive\` folder with a `YYYY-MM-DD_` prefix; never delete.

## Keep this file lean

Substance goes in `CLAUDE-reference.md`, `docs/ROADMAP.md` or the code's own docs. When something changes, append an ISO-dated row to `CLAUDE-log.md`; if a canonical fact changes, update `CLAUDE-reference.md`.
