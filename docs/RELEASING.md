# Making a release of Qualcite

A release is the production copy of Qualcite: a zip holding only what a researcher needs to run it. The repository keeps everything, the development material included; the release leaves that out.

## What is in the release

Built by `tools/make_release.py` from a list of what goes **in** (`FOLDERS` and `FILES` at the top of the script). A file added to the repository later stays out of the release until it is added to that list on purpose.

- In: `app/`, `gatehouse/`, `updater/` (the updater, 6.5.0), `images/`, `Qualcite.cmd`, `Setup.cmd` with `tools/setup.ps1` (sets a new computer up: `docs/HOWTO-setup.md`), `README.md`, `LICENSE`, `CITATION.cff`, `docs/ethics/` (the ethics pack), `docs/CHANGELOG.md`, `docs/DESIGN.md` (the design as it is; the dated record, `docs/DESIGN-history.md`, is not in a release), every `docs/HOWTO-*.md`, `docs/security/`, and the tools a researcher runs: `Install-pipeline-requirements.cmd`, `Create-desktop-shortcut.cmd`, `word_to_vtt.py`, `recordings_check.py`, `table_added.py`.
- Out: `CLAUDE*.md`, `tests/`, `upstream/`, the git routines (`Qualcite-PUSH.cmd`, `Qualcite-UPDATE.cmd`, `tools/push.ps1`, `tools/pull.ps1`), the measuring and test tools, `docs/archive/`, `docs/prototypes/`, `docs/PHASE-*.md`, `docs/ROADMAP.md`, this note, `media/`, every `archive/` folder, `.github/`, git's own files.
- Written by the build, at the top of the release: `release.json`, the release's list of itself (see *What the updater needs of a release*, below).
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

## What the updater needs of a release

Since 6.5.0 a copy of Qualcite can update itself from the Settings page (`docs/HOWTO-update.md`; `updater/updater.py`). It takes **the latest published release**: a draft or a pre-release is not offered, and neither is a commit on `main` that has no release. So a release, once published, is what every copy that presses the link will install. Four things it relies on:

- **The zip's name** is `Qualcite-<version>.zip`, its one top folder is `Qualcite-<version>`, and the tag is `v<version>`. The workflow does all three.
- **GitHub's digest for the zip.** GitHub gives a SHA-256 for a file uploaded to a release. The updater checks the download against it and stops if there is none. A zip attached by hand is given one too; do not replace a published zip with another under the same version, or a copy that had already checked would refuse it.
- **`release.json`**, written by `tools/make_release.py` into the zip: the version, every file with its SHA-256, and `needs`. The updater uses the list to move away a file a later release no longer has and to notice a file the researcher changed. **`NEEDS` at the top of `make_release.py` must be kept true:** `python` is the oldest Python the program runs on, `packages` the packages it imports, and `setup` a whole number to be **raised by one whenever `tools/setup.ps1` comes to install something it did not before** (a newer model, a newer llama.cpp, another program). A raised number makes the updater tell the researcher to run `Setup.cmd`.
- **`Qualcite.cmd` keeps its lines about `updates\unfinished.txt`,** which put the old version back after an update that a power cut interrupted.

Never put anything into a release under `config`, `updates`, `scratch`, `dist` or `media`: the updater refuses the whole zip.

**Before tagging a version that changes the updater itself,** make one whole update in a scratch copy, in a real window, with an Edge profile kept from an earlier start (as for 6.4.1): the copy that makes the swap is the OLD version's updater, so a fault in a released updater can only be put right by hand on each computer.

**On this computer:** `python -B tools/make_release.py --check` builds `dist/` (git-ignored) and starts the released copy; `--version` prints the number; `--notes FILE` writes the changelog entry.
