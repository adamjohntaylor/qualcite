# Qualcite — status log and decisions

Append ISO-dated rows, most recent last. Never overwrite.

| Date | Subject | Entry |
|---|---|---|
| 2026-11-16 | Prior state | Qualcite 0.6.2 in this folder (see `docs/CHANGELOG.md`): live coding app with Prepare page, anonymised and identifiable views, search, AI export and import. Generalisation paused here while GenIFER-specific work continued in `D:\Users\adam\Utilities\AnonTranscripts` (to 2026-11-27). |
| 2026-11-28 | Setup — survey | First session of the Claude.ai Project "Qualcite". Surveyed the three inputs: this folder (0.6.2); AnonTranscripts (six numbered routines, browser UI 1.2.0, Spark route, cohorts, NVivo build); GenIFER Web (structure and scripts only; no source page, transcript, table or search corpus opened); and the synced skills. Findings in `CLAUDE-reference.md`. |
| 2026-11-28 | Setup — decisions | Adam's decisions: (1) merge the 0.6.2 app and the AnonTranscripts workflow into one app; (2) local edition only, every site plays its recordings; (3) no identifiable outputs, except that Qualcite builds and keeps the `.xlsx` Anonymisation Table for research auditing only. Standing assumptions: raw Zoom `.vtt` input always; media a core feature; anonymised transcripts on every site. Recorded in `CLAUDE.md`. |
| 2026-11-28 | Setup — files | Created `CLAUDE.md`, `CLAUDE-reference.md`, `CLAUDE-log.md`, `docs/ROADMAP.md`, `.gitignore`, and `upstream/` (frozen snapshots of AnonTranscripts and seven skills, with a manifest in `upstream/README.md`). Nothing in `app/`, `config/`, `images/`, `tools/`, `README.md` or `docs/CHANGELOG.md` was changed. No git repository initialised (awaiting Adam's instruction). |
| 2026-11-28 | Flags | (a) The `qualcite` skill still gives the program folder as `D:\Users\adam\Utilities\Qualcite`, which no longer exists; correct when the layout settles. (b) Qualcite and the AnonTranscripts UI both default to port 8765. (c) The session had the GenIFER root connected, which is the parent of `Data_locked` and `web`; future Qualcite sessions should connect this folder only. (d) Decision 3 removes the identifiable view that existing 0.6.2 projects use; see ROADMAP open question 1. |
