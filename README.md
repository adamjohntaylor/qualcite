# Qualcite

Qualcite is a program for qualitative research with interviews recorded in Zoom. It runs on your own Windows computer. It takes the files Zoom gives you (transcripts and recordings) to:

- a **research site** on your computer, where every interview is read in tidied wording, played in step with its recording, searched, corrected and coded by hand;
- an **anonymised project**: an anonymised copy of every interview, your codebook and your coding, kept apart from everything that identifies people;
- a **REFI-QDA project file** (`.qdpx`) for NVivo and other programs;
- when you choose, an **export of the anonymised copies** for an outside AI to code, and a way to bring its codings back.

This file says what Qualcite does and does not do, what it needs, how to install and start it, and where to read more. Help inside Qualcite covers every page in plain language.

## What it does, and what it does not

**It works on this computer.** Qualcite answers only to the computer it runs on, and none of its work is done over the internet. The names are found, the wording is tidied and misheard names are looked for by a language model that runs on this same computer (the local model). No transcript text leaves the computer in any of this.

**It contacts the internet for one thing of its own, and only when you ask.** The link *Check latest version* on the Projects page asks GitHub which version of Qualcite is the latest, and a second press installs it. GitHub sees this computer's internet address, as any website does. No research data is sent: only the question. Qualcite never checks by itself. See *Updating* below.

**An outside AI is optional, and is given anonymised text only.** There are two ways, and both are your choice:

- *AI Coding*: Qualcite writes an export of the anonymised copies and the codebook. You give it to your own AI and bring the codings back. Qualcite itself does not contact the AI.
- *AI Gatehouse*: Gatehouse is a separate program, started only if you start it. It is the one part of Qualcite that connects to an outside AI, at the one address in its settings, with your own API key. It is given the anonymised export and a folder of its own, and nothing else.

**What it does not do:**

- It does not make interviews unidentifiable. Names and other identifiers in the Anonymisation Table are replaced; jobs, circumstances and stories remain, and in a small group a participant may still be recognised. Read the anonymised copies yourself before anything goes to an outside AI, and treat them as research data.
- It does not check what you connect to an AI. See *What must never be connected to an AI* below.
- It does not protect against a program that runs under your own Windows account and reads your files. Nothing in Qualcite can. What Qualcite was tested against, and what it was not, is in `docs/security/`.
- It reads Zoom `.vtt` transcripts only. An interview with a Word transcript, or with no transcript, is brought in by a tool beside the program (`docs/HOWTO-word-transcript.md`).
- It does not publish or share anything. The site shows real names and stays on the researcher's computer. The one way a copy leaves is a package for a co-researcher, which you write yourself (`docs/HOWTO-bundle.md`).

## What it needs

| | |
|---|---|
| Windows | 64-bit Windows 11. Setup also runs on Windows 10 from 2018 on, but Qualcite has been checked on Windows 11 only |
| Microsoft Edge | Qualcite opens in a window of Edge's, without tabs or an address bar. Where Edge is not found it opens in your usual browser |
| OneDrive, signed in | The locked store, which holds everything identifiable, is kept in your OneDrive folder. A local disk is not accepted |
| Memory | 16 GB or more, for the local model |
| Disk | About 8 GB free on the drive that holds your user folder (the model file alone is 5.7 GB), and room for your recordings |
| Internet | For setting up, and for *Check latest version* when you press it. Not needed for the work itself |
| Excel | To fill in the review workbook and read the Anonymisation Table, which are `.xlsx` files |

`Setup.cmd` installs the rest for your Windows user, with no administrator rights: Python 3.13 and two add-ons (`openpyxl`, `lxml`), the model server (llama.cpp), the language model, and ffmpeg.

## Installing

1. Sign in to OneDrive.
2. Download `Qualcite-<version>.zip` from the Releases page of https://github.com/adamjohntaylor/qualcite.
3. Unzip it **outside OneDrive**, for example to `C:\Users\<you>\Qualcite`.
4. In that folder, double-click `Setup.cmd` and leave it to run. The model is a 5.7 GB download.
5. Start Qualcite from the *Qualcite* shortcut that Setup puts on the Desktop.

The whole of it, with what Setup installs and where, and what to do when it stops, is in `docs/HOWTO-setup.md`.

## Starting and stopping

- **Start:** double-click the *Qualcite* shortcut on the Desktop, or `Qualcite.cmd` in the Qualcite folder. Qualcite opens in a window of its own, maximised.
- **Stop:** close the window. Your work is saved as you go.
- **While Qualcite is working** (a run can take a day), closing the window does not stop the work. It goes on with no window, and Qualcite stops by itself when the work is done. Start Qualcite again to see how far it has got.
- **Starting Qualcite while it is running** brings its window forward, or opens it again.

**Qualcite, a built site and Gatehouse each open only in the window they open for themselves.** Start Qualcite from its shortcut or `Qualcite.cmd`; open a site with *Open the site* or `Open-site.cmd` in the site's folder; open Gatehouse with *Open Gatehouse*. An address typed into a browser, kept as a bookmark or copied from another window shows only a page that says how to open it. This is so that another program on the computer, or a page of another website, cannot ask Qualcite or a site for its pages.

`Qualcite.cmd console` starts Qualcite the other way: a blue window stays open and Qualcite opens in your browser. The address the blue window prints works once, within ten minutes; press Enter in the blue window to open Qualcite another time. Close the blue window to stop.

Qualcite uses port 8791 on this computer, and a site 8792. If another program has the port, the next free one is taken.

## Updating

On the **Projects** page, the page Qualcite opens with, the first thing above the list of projects is the link **Check latest version**. (In versions 6.5.0 to 6.5.3 it is the first thing on the Settings page of a project.)

- **The first press checks.** Qualcite asks GitHub which version is the latest published, and says beside the link whether you have it.
- **The second press updates.** Where a newer version is published the link reads **Update available**. Press it again: Qualcite downloads that version, checks that the download is the file GitHub published, closes, puts the new program files in place in the same folder, and opens again by itself.
- **Nothing of yours is touched:** not a project folder, a locked store, the `config` folder, Gatehouse's settings or the local model. The program files of the version you had are kept in a dated folder in `updates`. If the update fails, they are put back and the old version is started.
- **Qualcite contacts GitHub only when you press the link.** A check sends the question and nothing else; GitHub sees this computer's internet address.
- **A copy of version 6.4.3 or earlier has no link.** Bring it to the newest version once by hand (`docs/HOWTO-setup.md`, *A newer release*).

The whole of it is in `docs/HOWTO-update.md`.

## The workflow in brief

A project is one study. It has one working page, **Workflow**, with four numbered steps. The **Now** line at the top of the page says what to do next.

| Step | What you do | What Qualcite does |
|---|---|---|
| **1 Zoom files** | *Add Zoom files from this computer*, then *Sort the inbox* | Copies the files into the locked store and files each by its kind |
| **2 Draft the table** | *Find the names*, then fill in the review workbook in Excel. Optionally, *Add what the local model finds* | Lists every speaker and every likely name. The local model's finds are suggestions only |
| **3 Check the table** | *Build the table from my decisions*; accept or reject each suggestion; read the table through | Builds the Anonymisation Table. Each participant is known by a code, such as `P3` |
| **4 Build the project** | *Start the run* | The run, which needs no attention: looks for misheard names, anonymises every transcript, tidies the wording, makes an anonymised copy of each interview, and builds the project, the `.qdpx` file and the site |

Step 3 is the one that waits for your judgement. The run is safe to stop and start again: it carries on where it stopped and redoes only what has changed.

Everything the run makes is reached from the bar of nine segments in step 4, which stays on the page: click *site* to open the site, *qdpx* for the NVivo files, and *report* for the report of the last run, with the model and settings used, for a methods section.

Under the four steps are three optional cards:

| Card | What it is for |
|---|---|
| *AI Coding* | Export the anonymised copies for an outside AI to code, and import the codings. Also *Answers from your AI* |
| *AI Gatehouse* | Start Gatehouse, to work out a prompt with an outside AI in a dialogue |
| *Export the project* | Write a package for a co-researcher: a read-only copy of the site, with its recordings |

The page can also show where things stand as a picture of a factory line, alone or beside the steps. Choose on the Settings page.

## The site

The site is where the interviews are read, played, searched, corrected and coded by hand. Qualcite builds it at the end of every run; it then runs as a program of its own, and Qualcite need not be running.

- It shows the tidied wording **with real names**, and plays the recordings. It is for the research team on the researcher's computer. It is not to be shared or published, and nothing from it is to be pasted into, or shown to, an AI.
- It is kept in the locked store, in the folder `web`.
- Open it with *Open the site* (Workflow page, step 4, the *site* segment) or `Open-site.cmd` in its folder. It opens in a window of its own; close the window to stop it.
- Coding made on the site is kept in the project folder as positions in the anonymised text. A code's name and description and a coding's note go through the Anonymisation Table before they are kept. Only what the table holds is replaced, so do not type a real name into a code or a note.
- A turn can be corrected against its recording. The correction reaches the anonymised project with its names replaced, or is held for your decision in step 3 where it brings in a name the table does not hold.

## Where things are kept

Every project has two places, and neither is inside the other.

| Place | What it holds | Where it is |
|---|---|---|
| **The project folder** | Anonymised material only: the anonymised transcripts and copies, the codebook and codings (`qualcite-project.json`), the `.qdpx` file, the export for an outside AI, numbers-only records, backups, and Gatehouse's own folder | Where you choose. Keep it with the study, not in the Qualcite folder |
| **The locked store** | Everything identifiable: the Zoom transcripts, recordings, audio and chat files; the Anonymisation Table and the review workbook; the audit records; what the local model read and wrote; corrections; the site; the NVivo file with recordings | In your OneDrive folder, at `Qualcite-locked\<project>`. Qualcite makes it |

- Qualcite refuses any arrangement in which one place is inside the other, and stops if a raw transcript, a recording or an anonymisation workbook is found in the project folder.
- Each computer remembers for itself where a project's locked store is, in `config\projects.json` in the Qualcite folder. Nothing in the project folder says where it is. On a second computer the store is confirmed once on the Settings page.
- The programs and the model file that Setup installs are in `%LOCALAPPDATA%\Qualcite`, outside OneDrive.
- Gatehouse's settings and your API key are in neither place. They are kept in `O:\Qualcite-gatehouse`, where `O:` stands for your OneDrive folder, or in another folder you choose on the Settings page.

### What never leaves the computer

Raw transcripts, recordings, the Anonymisation Table, the review workbook, the audit records, the tidied wording and the site are read and written on this computer only. Qualcite sends them nowhere. A check for a newer version sends none of them, and nothing about them. (OneDrive, where the locked store is kept, synchronises them to your OneDrive account as it does any other file.)

What can leave, and only when you do it yourself:

- the anonymised export, which you give to an outside AI yourself, and the anonymised text you add to a dialogue in Gatehouse, which Gatehouse sends to the one address in its settings;
- a package for a co-researcher, which holds real names and recordings.

### What must never be connected to an AI

- **Connect the project folder, and only that.**
- **Never connect** your OneDrive folder, a drive letter that stands for it (such as `O:`), or `Qualcite-locked`.
- **Never paste from the site,** or from step 3 of the Workflow page, into an AI, and never show an AI a picture of them. They show real names.

Qualcite cannot check this. The rule is yours to keep.

## The documents

Help, at the top of every page of Qualcite, is the first place to look. The notes below are in the `docs` folder.

| For | Read |
|---|---|
| Writing an ethics application, a data management plan and words for participants | `docs/ethics/ETHICS-PACK.md` |
| Setting a computer up | `docs/HOWTO-setup.md` |
| Updating to a newer version | `docs/HOWTO-update.md` |
| The Workflow page, card by card | `docs/HOWTO-workflow-page.md` |
| The progress bars of the run | `docs/HOWTO-run-progress.md` |
| The factory picture | `docs/HOWTO-factory-picture.md` |
| An interview with no Zoom transcript | `docs/HOWTO-word-transcript.md` |
| Participant codes, and changing one | `docs/HOWTO-participant-codes.md` |
| Misheard names after the table changes | `docs/HOWTO-mishearings-rerun.md` |
| Real names on the site's Corpus page | `docs/HOWTO-corpus-names.md` |
| Gatehouse | `docs/HOWTO-gatehouse.md` |
| A package for a co-researcher | `docs/HOWTO-bundle.md` |
| Changing the words on the pages, and Help | `docs/HOWTO-wording.md` |
| How Qualcite is designed, and why | `docs/DESIGN.md` |
| What changed in each version | `docs/CHANGELOG.md` |
| What was tested for security and privacy, and what was not | `docs/security/`: `SECURITY-TEST-REPORT-6.4.0.md`, `ASVS-CHECKLIST-6.4.0.md`, `SBOM-6.4.0.md`, `PRIVACY-IMPACT-ASSESSMENT-6.4.0.md` |

## What is in the Qualcite folder

| | |
|---|---|
| `Qualcite.cmd` | Starts Qualcite. The only file you need to double-click once Setup has run |
| `Setup.cmd` | Sets a computer up. Safe to run again |
| `README.md`, `LICENSE`, `CITATION.cff` | This file, the licence's full legal code, and how to cite Qualcite |
| `app` | The program, its pages (`app\ui`), and what every built site carries |
| `gatehouse` | Gatehouse, a program of its own |
| `updater` | The updater, a program of its own: the only part that asks GitHub for a newer version, and only when you press the link |
| `release.json` | The list of this release's files, which the updater reads |
| `updates` | Made on your computer by an update: the program files of the version before it, and how the last update went |
| `docs` | The documents listed above |
| `tools` | `setup.ps1` (run by `Setup.cmd`), `Install-pipeline-requirements.cmd` and `Create-desktop-shortcut.cmd` (each also done by Setup), and three tools you run yourself in PowerShell: `word_to_vtt.py`, `recordings_check.py` and `table_added.py` |
| `config` | Made on your computer: the list of your projects and where each locked store is, and the local model's settings and key. Not shared; leave it where it is |
| `images` | The icon |

The repository on GitHub also holds the checks Qualcite is tested with and the developer's own tools and notes. They are not in a release and are not needed to use Qualcite.

## The command line

Everything a researcher needs is on the pages. The same work can be done from PowerShell in the Qualcite folder:

```
py -3 -B app\qualcite.py --help
```

lists the commands, and `py -3 -B app\qualcite.py run --help` (for example) says what one takes. What a command prints about a project is counts only, never wording. The commands a researcher is most likely to need are each described in Help or a how-to note: `run`, `codes` and `codes-undo`, `carry`, and `bundle` (which writes what the page calls a package).

## Older projects, sites and packages

- A project made by Qualcite 0.6.2 or earlier is not opened, and is left untouched. Start a new project from the study's raw Zoom transcripts.
- A study is built again as a new project, keeping its table and decisions, with the command `carry` (Help, *Building a study again as a new project*).
- A site built before version 6.1.0 opens in your browser beside a green window until it is built again.
- An address or bookmark that opened Qualcite or a site before version 6.4.0 no longer does. Open each as described under *Starting and stopping*.

## Citing Qualcite

Taylor, A. J. (2026). *Qualcite: A research tool for qualitative researchers* [Software]. The University of Melbourne. https://doi.org/10.26188/35471080

Give the version you used as well (it is at the foot of every page), and the language model, which the report of each run names. `docs/ethics/ETHICS-PACK.md` has a paragraph for a methods section.

## Ethics

`docs/ethics/ETHICS-PACK.md` is written for a researcher who has to describe Qualcite to an ethics committee. It has paragraphs to adapt for the application, the data management plan and the participant information statement; answers to NHMRC's questions about research involving AI; the evidence on how well the anonymisation works and what it misses; and a way to check your own study. It describes the program, not your study, and it is not ethics approval.

## Licence

© Adam J. Taylor. Qualcite and Gatehouse are licensed under the [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International licence](https://creativecommons.org/licenses/by-nc-sa/4.0/) (CC BY-NC-SA 4.0). The full legal code is in `LICENSE`. The sites Qualcite builds, and packages made from them, carry no licence.
