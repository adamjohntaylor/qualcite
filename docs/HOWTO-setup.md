# Setting up a computer to run Qualcite

For a co-researcher (or anyone) running Qualcite on their own Windows computer, from a release zip.

## What you need first

- Windows 10 or 11, 64-bit. No administrator rights are needed: everything is installed for your Windows user only.
- **OneDrive, signed in.** Qualcite keeps everything identifiable (raw transcripts, recordings, the Anonymisation Table) in a locked store on OneDrive, under `Qualcite-locked`. Setup cannot sign you in; do that first.
- An internet connection for the setup, and about **8 GB free** on the drive that holds your user folder (the language model alone is 5.7 GB).
- **16 GB of memory or more** for the language model. It has been measured on a laptop with 31 GB and no graphics card: about 18 minutes to tidy an hour of interview.

## Steps

1. Download `Qualcite-<version>.zip` from the release.
2. Unzip it **outside OneDrive**, for example to `C:\Users\<you>\Qualcite`. Setup refuses to run from inside OneDrive.
3. In that folder, double-click **`Setup.cmd`**. If Windows says it protected your PC, choose *More info*, then *Run anyway*.
4. Leave it to run. The Python step can sit for a quarter of an hour with nothing new on the screen; that is the installer at work. The model download is 5.7 GB and can take an hour or more. If anything stops it (the network, a restart), double-click `Setup.cmd` again: it keeps what is done and carries on where it stopped.
5. If Setup stops, its last line in red, *Setup stopped: ...*, says why. Put that right and run it again.
6. At the end it starts the language model once, to see that it works on this computer (a few minutes), and lists each part and how it went. If the model does not work, Setup says why in red; everything else is set up all the same. Start Qualcite from the **Qualcite** shortcut it puts on the Desktop. Since 6.0.0 it opens in a window of its own (Microsoft Edge without its tabs and address bar); close that window to stop.

## What Setup does

| Part | What | Where |
|---|---|---|
| Python 3.13.17 | python.org's own installer, its signature checked (Python Software Foundation). Skipped if Python 3.13 or later is already there. | Your user's programs folder |
| openpyxl, lxml | The two Python add-ons Qualcite uses | With Python |
| llama.cpp's model server, build b13024 (Vulkan, for Windows) | The program that runs the language model on this computer, the same file as on the computer Qualcite was measured on; its SHA-256 checked | `%LOCALAPPDATA%\Qualcite\llama-b13024` |
| Microsoft's Visual C++ runtime (since 6.1.0) | The model server cannot start without three of Microsoft's files, which most computers have and a new Windows does not. Only where they are missing: the three files (`msvcp140.dll`, `vcruntime140.dll`, `vcruntime140_1.dll`), from the Python package `msvc-runtime`, each used only if it carries Microsoft's signature. Nothing is installed into Windows. Should that fail, Setup turns to Microsoft's own installer, and Windows then asks for an administrator. | Beside the model server, in `%LOCALAPPDATA%\Qualcite\llama-b13024` |
| The language model, `Qwen3.5-9B-Q4_K_M.gguf` | The model chosen for Qualcite, from Unsloth's page on Hugging Face (Apache 2.0); its SHA-256 checked against the one Qualcite was measured with | `%LOCALAPPDATA%\Qualcite\models` |
| ffmpeg | Used only by `tools\word_to_vtt.py --audio`. By winget where it can, otherwise from gyan.dev with its SHA-256 checked. If it fails, Setup carries on. | winget's place, or `%LOCALAPPDATA%\Qualcite\ffmpeg` |
| Qualcite's settings | `qualcite.py model --setup`: where the server and the model are, and the key Qualcite uses with the server. Qualcite then starts and stops the server itself. | `config` in Qualcite's folder |
| Drive O: | Gatehouse keeps its settings in `O:\Qualcite-gatehouse`, with O: standing for OneDrive. Where O: is free, Setup maps it, now and at each sign-in (a small file in your Startup folder, `Qualcite-O-drive.cmd`). Where O: already stands for your OneDrive folder it is left as it is. Where O: is used for something else, or OneDrive was not found, choose another folder for Gatehouse's settings on Qualcite's Settings page (card *Gatehouse: the outside AI*, *Keep them in another folder on this computer*; since 4.2.0); the rest of Qualcite needs nothing from O:. | |
| Desktop shortcut | Qualcite, with its icon | Desktop |
| The model, started once (since 6.1.0) | Qualcite starts the model server, checks that it answers, takes Qualcite's key, refuses a request without it and is the model Qualcite was measured with, and stops it: what *Test the model now* on the Settings page does. Nothing of a study is sent to it. | |

The server, the model and ffmpeg are kept in `%LOCALAPPDATA%\Qualcite`, outside OneDrive, as Qualcite requires. A log of the setup, with no research data in it, is in `%LOCALAPPDATA%\Qualcite\setup-log.txt`.

Setup is the only part of Qualcite that uses the internet, and only while it runs. Qualcite itself connects to nothing outside the computer, except Gatehouse, and only once you give it an API key on the Settings page.

## A newer release

Unzip it to a new folder outside OneDrive and run its `Setup.cmd`. Everything already in `%LOCALAPPDATA%\Qualcite` is checked and kept, so it takes a few minutes. Then use the new Desktop shortcut.
