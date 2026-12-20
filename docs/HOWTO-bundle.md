# How to give a co-researcher a package

For Qualcite 3.5.3. Written 2026-12-17; the card's name brought up to 3.5.3 on 2026-12-18. The words brought up to the page as it reads at 4.1.1 on 2026-12-19: the page calls the copy a *package*; the command (`bundle`), the files (`bundle.json`, `assets\bundle.js`) and the program's own names keep the older word, *bundle*. The design is `docs/DESIGN.md` section 19.

A package is a read-only copy of the site, with its recordings, that a co-researcher unzips and opens on
their own Windows computer. It needs no Qualcite, no Python and no program of any kind, and installs
nothing.

## Writing one

1. Open the project in Qualcite, on the Workflow page.
2. Scroll to the last card, **Export project as single package** (called *A bundle for a co-researcher*
   before 3.5.3), and open **Write a package**.
3. Type **who may hold this copy**. The **ethics approval reference** is shown above it and is not typed
   here (since 4.2.9): it is entered once on the Settings page, under *This project*, and kept with the
   project; while it is empty the box says to enter it there, and no package is written. Both are
   written on every page of the package, in its `README.txt` and its `bundle.json`, and in the record of
   packages in the locked store.
4. Choose **the folder to write it into**. Qualcite refuses the project folder, the site's own folder
   (`web` in the locked store) and Qualcite's own folder.
5. Leave **Also make a zip of it, to send** ticked, unless you will hand over the folder another way.
6. Click **Write the package**. A bar under the button shows how far it has got, in three parts: *pages*,
   *recordings* and *zip* (two, if no zip was asked for). A part done is green; the part in hand is
   amber and fills as it goes. The recordings and the zip fill by the amount copied, so even one long
   video moves; the line under the bar says which recording, and how much of how much. For a study of
   many video interviews this takes several minutes; you can go on working. The bar shows with *Write a
   package* closed too.
7. When it is done, the line says how many interviews and recordings it holds and how large it is, and
   the package is listed under **packages written**, with **Open the folder**.

A package is written into a new folder, `Qualcite-<project>-<date>`, with `-2`, `-3` for a second or
third the same day. Nothing is ever written over. The zip is beside the folder, with the same name.

The same from the command line:

    py -3 -B app\qualcite.py bundle "the project folder" --to "the folder" --holders "names"

`--no-zip` writes the folder only. The approval reference is the one on the Settings page; `--approval "HREC ..."` gives another for this one package.

## What is in it

```
Qualcite-<project>-<date>\
  LAUNCH.cmd      makes the shortcut below, at every run, and opens the site by it
  README.txt      what this is, who may hold it, how to open it
  bundle.json     the date, the version, the approval, the holders, counts, a checksum of every file
  qualcite.ico    the icon the shortcut uses
  site\          the pages, with assets\bundle.js, and media\ with every recording
```

- Every interview with its real wording, the codebook, every coded passage, Groups, Themes and Search.
- The recording of each interview, the one the site plays: the video where there is one, otherwise the
  audio, at full size. An interview with audio only is included. A recording is named in the package by
  the interview's neutral id, not by Zoom's file name.
- Zoom's separate audio copies of meetings that also have video, and the chat files, are not in it: the
  site does not play them.

## What is not in it

- **Nothing that would change something.** No coding, no *Correct* on a turn, no codebook editing, no
  Archive or Restore on the Themes pages, no line about pages being behind, no mention of Open-site or
  the locked store. The pages are built without them (`sitebuild.Site` with `bundle`), and `code.js` is
  not in the package at all.
- **Nothing else of the study.** Not the project folder, the raw transcripts, the Anonymisation Table,
  the review workbook, the locked store's working folders, the local model or Gatehouse.
- **No path of your computer** and no key.

## How the co-researcher opens it

1. Right-click the zip, choose *Properties*, tick *Unblock* at the bottom if it is there, and click OK.
   Otherwise Windows may stop `LAUNCH` from running.
2. Right-click the zip and choose *Extract All*, into a folder of their own.
3. Double-click **LAUNCH** in the extracted folder. Since 6.0.0 the site opens in a window of its own, maximised, with no tabs and no address bar (Microsoft Edge); in their browser where Edge is not found. Since 6.1.0 that window is an Edge of its own, apart from their everyday Edge and signed in to nothing (its small profile folder is `%LOCALAPPDATA%\Qualcite\window-package` on their computer), which is what makes it open maximised.
4. The first time, LAUNCH also makes a shortcut, *Qualcite - <study>*, with Qualcite's icon, beside
   itself. They can use that from then on, or copy it to their Desktop.
5. In an interview, click the time beside a turn to play the recording from there.

Nothing runs in the background and the pages ask for nothing outside the package's folder. Chrome and
Edge play the recordings.

## Before you give one

A package puts real wording and recordings on another person's computer, and it cannot be called back.
This sets aside, for a package, fixed decision 8 ("local storage is not acceptable"). Give one only to
people your ethics approval allows, for storage it allows. It is the study as it stood on its date:
after new coding or new interviews, write a new one.
