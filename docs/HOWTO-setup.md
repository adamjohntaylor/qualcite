# How to set up a computer to run Qualcite

This note is for anyone putting Qualcite on a Windows computer from a release zip: a researcher on a new computer, or a co-researcher joining a study. You need it once for each computer. From version 6.5.0 a newer version is taken from Qualcite's Projects page (`docs/HOWTO-update.md`), and Setup is run again only where the new version says it needs something more. One file, `Setup.cmd`, does the work: it installs what Qualcite needs for your Windows user, tells Qualcite where it is, and puts a shortcut on the Desktop.

## Before you start

| You need | Why |
|---|---|
| 64-bit Windows 11 | Setup also runs on Windows 10 from 2018 on, but Qualcite has been checked on Windows 11 only |
| **OneDrive, signed in** | Qualcite keeps everything identifiable (Zoom transcripts, recordings, the Anonymisation Table) in a locked store in your OneDrive folder, under `Qualcite-locked`. Setup cannot sign you in |
| An internet connection | For Setup only. It fetches from python.org, pypi.org, github.com, huggingface.co and, for ffmpeg, Microsoft's winget or gyan.dev |
| About **8 GB free** on the drive that holds your user folder | The language model alone is 5.7 GB. Setup stops if there is less |
| **16 GB of memory** or more | For the language model. With less, Setup warns and carries on, and the model may run very slowly or not at all |
| Microsoft Edge | Qualcite opens in a window of Edge's. Setup does not install it. Without it Qualcite opens in your usual browser |

You do not need administrator rights. Everything is installed for your Windows user only.

## Steps

1. Download `Qualcite-<version>.zip` from the Releases page of https://github.com/adamjohntaylor/qualcite.
2. Unzip it **outside OneDrive**, for example to `C:\Users\<you>\Qualcite`. This is the Qualcite folder. Setup refuses to run from a folder inside OneDrive.
3. In the Qualcite folder, double-click **`Setup.cmd`**. If Windows says it protected your PC, choose *More info*, then *Run anyway*.
4. Leave it to run. A window shows each part as it is done.
   - The Python part can sit for a quarter of an hour with nothing new on the screen. That is the installer at work.
   - The model is a 5.7 GB download and can take an hour or more.
   - At the end Setup starts the language model once, to see that it works on this computer. This takes a few minutes, with nothing shown.
5. When it says *Finished*, read the list under it, then press a key to close the window.
6. Start Qualcite from the **Qualcite** shortcut on the Desktop.

## What you should see

Under *Finished*, Setup lists each part and how it went. On a computer where all went well:

| Line | Says |
|---|---|
| OneDrive | found |
| Python | 3.13 |
| openpyxl, lxml | installed |
| Model server | b13024 |
| Visual C++ runtime | already here, or beside the model server |
| Language model | Qwen3.5-9B-Q4_K_M.gguf |
| ffmpeg | installed |
| Qualcite settings | done |
| Drive O: | mapped to OneDrive, or already OneDrive |
| Desktop shortcut | made |
| Model works | yes |

The last line is *Start Qualcite from the shortcut on the Desktop.*

When you start Qualcite it opens in a window of its own, maximised, with no tabs and no address bar. Close that window to stop. Qualcite opens only in the window it opens for itself: start it from the shortcut or from `Qualcite.cmd` each time, not from a bookmark or an address typed into a browser.

On the Settings page, the card *The local model* should say *Ready*.

## What Setup installs, and where

| Part | What it is | Where it goes |
|---|---|---|
| Python 3.13.17 | python.org's own installer, used only if it is signed by the Python Software Foundation. Left out where Python 3.13 or later is already on the computer | Your user's programs folder |
| `openpyxl`, `lxml` | The two Python add-ons Qualcite uses: one for the table, one to check each `.qdpx` file against the REFI-QDA standard | With Python |
| The model server | llama.cpp's server, build b13024 for Windows (Vulkan): the program that runs the language model on this computer. Its SHA-256 is checked | `%LOCALAPPDATA%\Qualcite\llama-b13024` |
| Microsoft's Visual C++ runtime | Three files of Microsoft's that the model server cannot start without (`msvcp140.dll`, `vcruntime140.dll`, `vcruntime140_1.dll`). Most computers have them; a new Windows may not. Only where they are missing, Setup takes them from the Python package `msvc-runtime`, uses each only if it is signed by Microsoft, and puts them beside the model server. Nothing is installed into Windows | `%LOCALAPPDATA%\Qualcite\llama-b13024` |
| The language model | `Qwen3.5-9B-Q4_K_M.gguf`, from Unsloth's page on Hugging Face. Its SHA-256 is checked against the model Qualcite was measured with | `%LOCALAPPDATA%\Qualcite\models` |
| ffmpeg | Needed only to make audio files for an interview with no Zoom transcript (`docs/HOWTO-word-transcript.md`). By winget where it can, otherwise from gyan.dev with its SHA-256 checked | winget's place, or `%LOCALAPPDATA%\Qualcite\ffmpeg` |
| Qualcite's settings | Where the server and the model are, and a key that Qualcite and the server share so that no other program on the computer can use the server. From then on Qualcite starts and stops the server itself | `config` in the Qualcite folder |
| Drive O: | Gatehouse keeps its settings in `O:\Qualcite-gatehouse`, with O: standing for your OneDrive folder. Where O: is free, Setup makes it stand for OneDrive, now and at each sign-in to Windows (a small file in your Startup folder, `Qualcite-O-drive.cmd`). Where O: already stands for your OneDrive folder it is left as it is | |
| Desktop shortcut | *Qualcite*, with its icon | Desktop |
| The model, started once | Qualcite starts the model server, checks it, and stops it: what *Test the model now* on the Settings page does. Nothing of a study is sent to it | |

The server, the model and ffmpeg are kept in `%LOCALAPPDATA%\Qualcite`, outside OneDrive, as Qualcite requires. A log of the setup, with no research data in it, is in `%LOCALAPPDATA%\Qualcite\setup-log.txt`.

Setup uses the internet only while it runs. Qualcite's main program connects to nothing outside the computer. Two separate programs can, each only when you ask: the updater, when you press *Check latest version* on the Projects page (it asks GitHub which version is the latest, and sends nothing else: `docs/HOWTO-update.md`); and Gatehouse, once you have given it an API key on the Settings page and started it.

## When it goes wrong

Setup is safe to run again at any time. It keeps what is done and checked, and a download that was cut off carries on where it stopped.

| What you see | What to do |
|---|---|
| A red line, *Setup stopped: ...* | The line says why. Put that right and double-click `Setup.cmd` again |
| *Qualcite's folder is inside OneDrive* | Move the whole Qualcite folder out of OneDrive, for example to `C:\Users\<you>\Qualcite`, and run `Setup.cmd` from there |
| *Setup needs about 8 GB free* | Free some space on that drive and run Setup again |
| *The download ... did not complete* | The network dropped, or the computer slept or restarted. Run Setup again |
| *The file ... is not the expected one (SHA-256 differs)* | Setup deleted what it fetched. Run Setup again. If it happens twice, do not go on: say so to whoever gave you Qualcite |
| *Python was installed but cannot be found* | Restart Windows, then run Setup again |
| *OneDrive was not found* (yellow) | Setup carries on. Sign in to OneDrive before you set up a project, then run Setup again so that O: is made |
| *O: is already used for something else* (yellow) | Only Gatehouse is affected. On Qualcite's Settings page, in the card *Gatehouse: the outside AI*, open *Keep them in another folder on this computer* and choose a folder. The rest of Qualcite needs nothing from O: |
| *ffmpeg was not installed* (yellow) | Qualcite runs without it. It is needed only for `tools\word_to_vtt.py --audio` |
| Windows asks whether to allow *Microsoft Visual C++ Redistributable* | Setup could not put Microsoft's three files beside the model server and has turned to Microsoft's own installer, which needs an administrator of the computer. Choose *Yes* if you can. If you cannot, ask whoever looks after the computer to install *Microsoft Visual C++ Redistributable (x64)*, then run Setup again |
| *Model works: NO*, and a red line at the end | The lines above it say what Qualcite found. Everything else is set up, and Qualcite opens from the shortcut, but steps that use the local model will not work until this is put right. After putting it right, run Setup again, or click *Test the model now* on the Settings page |
| *Under 16 GB of memory* (yellow) | Setup carries on. Expect the model to be very slow, or not to start |
| Qualcite opens in your browser with a small box beside it | Microsoft Edge was not found. Leave the box open while you work; click *OK* in it to stop Qualcite |

## A newer release

**From version 6.5.0, use the link.** On the Projects page, the page Qualcite opens with, press *Check latest version* (in versions 6.5.0 to 6.5.3 it is the first thing on the Settings page of a project), and press it again where it reads *Update available*. The new version is put in place in the same Qualcite folder, so the list of projects, the settings of the computer and the Desktop shortcut all stay as they are, and none of the steps below is needed. `docs/HOWTO-update.md` describes it.

**By hand,** for a copy of version 6.4.3 or earlier (which has no link), or where the link cannot reach GitHub:

1. Unzip the new release to a new folder outside OneDrive.
2. Double-click its `Setup.cmd`. What is already in `%LOCALAPPDATA%\Qualcite` is checked and kept, so it takes a few minutes. The Desktop shortcut then starts the new copy.
3. Start Qualcite. A new Qualcite folder has an empty list of projects, because the list is kept in the folder's own `config`. For each project, click *Open* under *Open an existing project* on the Projects page and give its project folder; then, if the Settings page asks, click *Confirm the locked store*. Nothing in a project folder or a locked store is changed by this.
4. Settings of the computer, such as the choice on the card *Workflow Page User Interface* and another folder for Gatehouse's settings, are chosen again in the new copy.
5. A site opened with `Open-site.cmd` uses the Qualcite folder it was built from. Once you no longer keep the old folder, build each site again (Workflow page, step 4, the *site* segment, *Build the site again*).
6. If you changed `app\ui\wording.txt` or `app\ui\help.txt` in the old folder, see `docs/HOWTO-wording.md` before you delete it.

## Where to read more

- `README.md`: what Qualcite is, and where a project's files are kept.
- `docs/HOWTO-update.md`: taking a newer version from the Projects page.
- Help inside Qualcite, *Settings*, for the card *The local model*.
- `docs/HOWTO-gatehouse.md`: Gatehouse, its settings and its key.
- `docs/security/SBOM-6.4.0.md`: the list of the parts Qualcite is made of.
