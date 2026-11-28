# upstream — frozen merge inputs

Snapshots taken 2026-11-28 so that Qualcite sessions need only this repository connected. **Read, never edit.** The live originals continue to be used for GenIFER; if one changes before it has been merged, take a new dated snapshot and log it.

## anontranscripts/

Copy of `D:\Users\adam\Utilities\AnonTranscripts` as at 2026-11-27 (42 files). Left out: `archive/`, `scripts/before_cohorts_20261119/`, `__pycache__/`, `AnonTranscripts.lnk`.

The `.json` files here are GenIFER's own settings. They hold folder paths and project names only, no participant data, and are kept as the record of the configuration surface that Qualcite's project file must replace.

| File | Version |
|---|---|
| `scripts/anon_table.py` | 2.1.1 |
| `scripts/anonymise_vtt.py` | later than the skill copy (cohort record) |
| `scripts/handover.py` | 1.2.0 |
| `scripts/spark/spark.py` | 1.2.0 |
| `scripts/spark/kit/cohorts.py` | 1.3.0 |
| `scripts/web/update_web.py` | 1.2.0 |
| `scripts/web/kit/qdpx-to-website/scripts/build_site.py` | cohort-extended fork of the 1.8.0 skill script |
| `scripts/web/kit/media_sync.py` | 1.0.1 |
| `scripts/web/kit/auto_code.py` | 1.0.0 |
| `scripts/web/kit/nvivo_build.py` | 2.0.0 |
| `scripts/nvivo/build_nvivo.py` | 1.0.0 |
| `ui/server.py` | 1.2.0 |
| `README.txt` | eighth revision, 26 November 2026 |

## skills/

The account's skills as synced to the Claude session of 2026-11-28 (39 files; `__pycache__` and `.bak-*` files left out).

| Skill | Version |
|---|---|
| `anonymise-transcripts` | v2.1 (scripts 2.0.0) |
| `nvivo-transcript` | 2.0.0 |
| `qdpx-augment` | 1.4.0 (scripts 1.3.2) |
| `qdpx-auto-code` | 1.0.0 |
| `qdpx-media-sync` | 1.0.1 |
| `qdpx-to-website` | 1.8.0 |
| `qualcite` | guide to app 0.6.2 |

Where the copies differ and which is newest: `CLAUDE-reference.md` section 3.
