# Qualcite — roadmap for the merge

Drafted 2026-11-28 at setup. Phases 1 to 8 are a **proposal** for Adam to amend; only the decisions in `CLAUDE.md` are settled.

## Where the merge is going

One application, started by `Qualcite.cmd`, that for any interview study:

1. takes raw Zoom `.vtt` files from a locked folder;
2. builds the Anonymisation Table from the researcher's decisions (the audit key);
3. writes anonymised transcripts to a separate anonymised folder;
4. hands the anonymised text to an AI (Claude, or Spark by paste) for review, tidying and first-pass coding, and takes hand coding in the app;
5. keeps the work as a REFI-QDA `.qdpx` that NVivo, ATLAS.ti and MAXQDA can open;
6. builds a localhost site of the anonymised, coded transcripts, each playing against its recording.

What falls away from the GenIFER model: identifiable twins, the identifiable project, the transfer of codings by turn time (and its "NOT PLACED" losses), the identifiable NVivo file, and the app's identifiable view.

## Phases

| # | Phase | Outcome | Main sources |
|---|---|---|---|
| 0 | Setup | Hub files, frozen `upstream/`, decisions recorded | done 2026-11-28 |
| 1 | Baseline and safety net | Git repository with 0.6.2 tagged; a synthetic study (invented `.vtt`, table, recording) for all testing; port clash with the AnonTranscripts UI resolved | `_fixture_SYNTHETIC` idea from GenIFER's anonymised folder (rebuild, do not copy) |
| 2 | One pipeline | `app/pipeline/` holds the single copy of each script, at the AnonTranscripts versions (cohort-aware `anon_table.py` 2.1.1 and `anonymise_vtt.py`) | `upstream/anontranscripts/scripts/` |
| 3 | Project model and configuration | One project file replaces `settings.json`, `update_web.json`, `build_nvivo.json` and `spark.json`: locked folder, anonymised folder, site folder, media folder, project names, groups. Cohorts generalised to researcher-defined participant groups | AnonTranscripts configs; `cohorts.py` |
| 4 | Anonymised only | Identifiable view, twins and word alignment removed from the app; the table kept and backed up as audit key; audit logs retained on the locked side | `app/qualcite.py`, `app/ui/app.js` |
| 5 | `.qdpx` as the interchange | The anonymised project is written and read as valid REFI-QDA (Sets per group, codebook, codings), validated against `Project.xsd` | `qdpx-augment`, `qdpx-auto-code` |
| 6 | Site with media | "Build site" in the app: static pages from the anonymised coded project, group filters, Ethics and About pages, synced recordings, local server | `build_site.py` fork, `media_sync.py`, `update_web.py` steps 4 and 5 |
| 7 | Hand-over and AI routes | The Handover report inside the app; Claude route (anonymised folder only) and Spark route (paste and copy) | `handover.py`, `spark.py` |
| 8 | Close-out | Help page and README rewritten; `qualcite` skill corrected; decision on retiring or repointing the `qdpx-*` skills and AnonTranscripts; migration note for existing projects | all |

Each phase ends with a version bump, a CHANGELOG line, a log row, and a test on the synthetic study.

## Open questions for Adam

1. **Existing 0.6.2 projects.** `config/projects.json` lists the GenIFER PST project and `O:\Research\Governance`, both holding identifiable text. Leave them on 0.6.2 (kept runnable from a git tag), or migrate them and drop their identifiable track?
2. **Where coding lives.** 0.6.2 keeps codings in `project.json` and treats `.qdpx` as an export; AnonTranscripts treats the coded `.qdpx` as the record. Proposal: `project.json` stays the working store and the `.qdpx` is written on every change of substance, so the two never drift. Alternative: the `.qdpx` becomes the only store.
3. **Live app and static site.** Proposal: the app is the working interface (prepare, code, search); "Build site" produces the static, read-only site for reading and presenting. Or should the app's own pages be the site?
4. **Recordings and spoken names.** The text is anonymised but the recording is not: a real name spoken aloud will be heard. Accepted under "local edition only", or should a site be able to leave named turns unlinked?
5. **Anonymised NVivo file with media.** `build_nvivo.py --edition anonymised` writes pseudonym text beside linked recordings. It is the NVivo counterpart of a Qualcite site. Keep as an optional export, or drop with the identifiable edition?
6. **Spark route.** Carry into Qualcite as a first-class route, or leave it in AnonTranscripts for GenIFER only?
7. **Groups.** Is one primary group per interview enough in general, or must one participant be able to hold two roles (noted as unhandled in the AnonTranscripts README)?
8. **Ethics wording.** Each site's Ethics and About text comes from a per-project settings file. Should Qualcite ship a neutral template that states the site is anonymised but plays identifiable recordings?
9. **Source of truth after the merge.** Proposal: this repository is the source; the skills become thin guides that point at it (as `qualcite` already does) and stop carrying their own script copies.
10. **Git and GitHub.** Private GitHub repository, as for Aristides? Qualcite is local-only, so no VM deployment applies.
11. **Run location.** Is `D:\Projects\Qualcite` both the development copy and the copy you run, or should a released copy be installed elsewhere (the Desktop shortcut and the skill currently disagree)?
