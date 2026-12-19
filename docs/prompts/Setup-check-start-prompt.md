You are checking, on Windows, the setup script of Qualcite (added in 4.1.0): `Setup.cmd` and `tools/setup.ps1`. They were written on 19 December 2026 in a session with no Windows computer; nothing in them has been run. Your job is to find and fix what does not work, without harming this computer's own Qualcite setup.

## Before anything else

1. You are in the Qualcite program folder (on the university laptop `C:\Users\attaylo\Utilities\Qualcite`; on Hannah `D:\Projects\Qualcite`). Run `git pull` on `main` so the folder is at 4.1.1 or later (`app/model.py`, `VERSION`).
2. Read `CLAUDE.md` in full and obey its hard constraints. In particular:
   - Never open, list or connect the OneDrive folder, `O:\`, `Qualcite-locked`, `O:\Qualcite-gatehouse`, `config/model.json` or `config/model-key.txt`. Never run Qualcite against a real study.
   - No forks or branches: commit to `main` and push. Tags are Adam's: do not make one.
   - Pure ASCII in `.py`, `.cmd` and `.ps1`; CRLF in `.cmd` and `.ps1`.
3. Read `tools/setup.ps1`, `Setup.cmd`, `docs/HOWTO-setup.md` and the 4.1.0 entries in `docs/CHANGELOG.md` and `CLAUDE-log.md`.

## What the script must do

Set up a co-researcher's Windows computer from a release zip, for that Windows user only, with no administrator rights. It must:
- install Python 3.13.17 from python.org, checking the signature, and skip this if 3.13 or later is already there;
- install openpyxl and lxml;
- install llama.cpp b13024 (Vulkan) and `Qwen3.5-9B-Q4_K_M.gguf`, each checked by SHA-256, into `%LOCALAPPDATA%\Qualcite`;
- install ffmpeg (optional);
- run `qualcite.py model --setup`;
- map O: to OneDrive where O: is free;
- make a Desktop shortcut;
- refuse to run from inside OneDrive;
- be safe to run again, and carry on an interrupted download.

These are Adam's decisions; keep them. Where you think one is wrong, say so in your report and leave it.

## Checks that change nothing on this computer: do all of these first

1. **Parse.** Use `[System.Management.Automation.Language.Parser]::ParseFile` in Windows PowerShell 5.1 (`powershell.exe`), and in PowerShell 7 if it is installed. There must be no errors. If PSScriptAnalyzer is available, run it too, and fix what matters.
2. **The functions on their own.** Load only the function definitions from `setup.ps1` (by its syntax tree, not by running the script). Use a scratch folder under `%TEMP%` for all of these. Then check:
   - `Run`: under `$ErrorActionPreference = 'Stop'` in 5.1, a program that writes to its error output and exits non-zero does not stop the script; it gives back its code and text.
   - `Fetch`, with the llama.cpp zip (37 MB, SHA-256 at the top of the script):
     - a whole download;
     - a download cut off part-way (stop curl, or truncate the `.part` file), then run again: it must carry on, not start over;
     - a `.part` that is already complete;
     - a wrong SHA-256: the file is deleted and the script stops.
   - `Find-Python`: finds this computer's Python, and returns nothing for a missing interpreter or the Microsoft Store's `python` stub.
   - `Inside`, `OneDrive-Roots`, `Add-UserPath`. Check `Add-UserPath` against a variable of your own, not the real user `Path`.
3. **The model settings line.** Make a scratch copy of the Qualcite folder under `%TEMP%`, and put two dummy files in place of `llama-server.exe` and the `.gguf`, outside OneDrive. Run the script's step 5 command against them and confirm the output contains `can start the server itself` followed by `yes`, which is what the script tests for. Then delete the scratch copy. Do not touch this computer's own `config` folder.
4. **What the outside sources really give.** Confirm each of these with a download into the scratch folder:
   - the python.org installer's Authenticode signer subject;
   - the file layout of the llama.cpp zip once expanded (is `llama-server.exe` at the top?);
   - the format of gyan.dev's `.sha256` file;
   - that the Hugging Face address for the model answers. Get the headers only; do not download 5.7 GB here.
   - Also check what `subst` prints for a drive that is substituted, so the O: test in step 6 matches it. Use a spare letter pointed at a scratch folder, not O:, and remove it afterwards.
5. **The release.** Run `python -B tools/make_release.py --check`. Unzip `dist/Qualcite-<version>.zip` into `%TEMP%`, and confirm that `Setup.cmd` is there with CRLF line ends and that `tools/setup.ps1` is there.

Fix every fault you find, in `tools/setup.ps1`, `Setup.cmd` or the docs, and check each fix again.

## A full run: only in a clean Windows, or with Adam's go-ahead

A full run installs things, changes the user's `Path`, may add a Startup file for O:, and replaces the **Qualcite** Desktop shortcut. So:

- **If Windows Sandbox is available** (`Get-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM`): write a `.wsb` file that maps the unzipped release read-only, start it, and run `Setup.cmd` there. That is a clean computer with no Python; the 5.7 GB model download takes a while. Report what the run prints under **Finished**. There is no OneDrive in the Sandbox, so expect the OneDrive warning and step 6 skipped.
- **If it is not available:** do not run the whole script on this computer. Tell Adam what a full run here would change, list the steps checked above, and ask him whether to go ahead. A run on this computer would skip Python and the add-ons if they are present, and would download the model again into `%LOCALAPPDATA%\Qualcite`.

## When you are done

- Fixes: raise the version by one patch number from whatever `main` holds when you finish (4.1.1 is already used, so at least 4.1.2). Change it in `app/model.py` and `gatehouse/gatehouse.py`, which must match. Add a `docs/CHANGELOG.md` entry saying what was checked on Windows and what was fixed. Append a row to `CLAUDE-log.md`, update the status of the setup script in `CLAUDE.md` (it says "not yet run on Windows"), and update `docs/HOWTO-setup.md` where it changed. Commit to `main` and push.
- Report to Adam in plain English: what was checked, what failed, what was fixed, and whether a full run has been done and where. Then tell him, step by step, what is left for him to do. Typically that is a trial zip from the Actions tab and a run on a PC without Python, then the tag for your version.
