# Making a release of Qualcite

A release is the production copy of Qualcite: a zip holding only what a researcher needs to run it. The repository keeps everything, the development material included; the release leaves that out.

## What is in the release

Built by `tools/make_release.py` from a list of what goes **in** (`FOLDERS` and `FILES` at the top of the script). A file added to the repository later stays out of the release until it is added to that list on purpose.

- In: `app/`, `gatehouse/`, `images/`, `Qualcite.cmd`, `Setup.cmd` with `tools/setup.ps1` (sets a new computer up: `docs/HOWTO-setup.md`), `README.md`, `LICENSE`, `docs/CHANGELOG.md`, `docs/DESIGN.md` (the design as it is; the dated record, `docs/DESIGN-history.md`, is not in a release), every `docs/HOWTO-*.md`, `docs/security/`, and the tools a researcher runs: `Install-pipeline-requirements.cmd`, `Create-desktop-shortcut.cmd`, `word_to_vtt.py`, `recordings_check.py`, `table_added.py`.
- Out: `CLAUDE*.md`, `tests/`, `upstream/`, the git routines (`Qualcite-PUSH.cmd`, `Qualcite-UPDATE.cmd`, `tools/push.ps1`, `tools/pull.ps1`), the measuring and test tools, `docs/archive/`, `docs/prototypes/`, `docs/PHASE-*.md`, `docs/ROADMAP.md`, this note, `media/`, every `archive/` folder, `.github/`, git's own files.
- The build stops if anything in the list looks like research data or a settings file (`.vtt`, `.mp4`, `.m4a`, `.mp3`, `.xlsx`, `.qdpx`, `.docx`, `projects.json`, `model.json`, `model-key.txt`, `key.txt`, `settings.json`).
- `media/` holds the film about Qualcite (*How Qualcite works*). It stays on Adam's computer: git ignores the whole folder, so it does not reach GitHub, and the build stops if anything from it is in the list (`NEVER_FOLDERS`).

## How a release is made

1. The version in `app/model.py` (and `gatehouse/gatehouse.py`) is the release's number, with its entry in `docs/CHANGELOG.md`.
2. Adam, or since 2026-12-19 a session in Claude Code on the laptop at his word, tags that version and pushes the tag, in PowerShell in the Qualcite folder:

   ```
   git tag v4.0.2
   git push origin v4.0.2
   ```

3. GitHub runs `.github/workflows/release.yml` (the *Actions* tab of the repository shows it running, about two minutes). It:
   - stops if the tag is not `v` plus the version in `app/model.py`;
   - runs quick checks: every `.py` compiles, `node --check app/ui/app.js`, `tests.test_wording`, and the checks that Gatehouse stays apart from the app and has the program's version;
   - builds `dist/Qualcite-<version>.zip`, unzips it elsewhere and starts Qualcite from the unzipped copy, which must answer with the right version;
   - publishes a release named *Qualcite \<version\>* with the zip attached and this version's changelog entry as its description.
4. The release is on the repository's *Releases* page. The repository has been public since 2026-12-23 (Adam), so the release is too: anyone can download it.

The full set of checks is not run on GitHub; it is still `tools\Check-on-Windows.cmd` on the laptop.

**A trial without a release:** on the *Actions* tab choose *Release*, then *Run workflow*. Everything runs but the publishing; the zip is kept for seven days as a download on the run's page.

**On this computer:** `python -B tools/make_release.py --check` builds `dist/` (git-ignored) and starts the released copy; `--version` prints the number; `--notes FILE` writes the changelog entry.
