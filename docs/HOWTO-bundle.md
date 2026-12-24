# How to give a co-researcher a package

A package is a read-only copy of a project's site, with the recording of every interview, that a
co-researcher unzips and opens on their own Windows computer. It needs no Qualcite, no Python and no
other program, and it installs nothing. Write one when a person named in your ethics approval needs
to read the interviews, see the coding and play the recordings, and does not work on your computer.

A package holds real names and recordings. Once given, it cannot be called back. Read *Before you
give one* at the end of this page first.

On the page the copy is called a *package*. The command that writes one is `bundle`, and one file
inside a package is named `bundle.json`. They are the same thing.

## What you need before you start

- A project that has been through step 4, *Build the project*, so that it has interviews and a site.
- The project's locked store on this computer, confirmed on the Settings page. The package is made
  from the recordings there.
- The **ethics approval reference**, entered once on the Settings page, in the card *This project*.
  No package is written without it.
- The names of the people who may hold the copy.
- A folder to write it into, with room for every recording twice over if you also make the zip. It
  may not be the project folder, the site's own folder or Qualcite's own folder.

## Write the package

1. Open the project in Qualcite, on the **Workflow** page.
2. Go to the last card, **Export the project** (*Read-only copy of the site*), and open **Write a
   package**.
3. Check the **Ethics approval reference**. It is shown and cannot be changed here. While it is
   empty the box reads *Not entered yet. Enter it on the Settings page, under This project.*
4. In **Who may hold this copy**, type the co-researchers' names.
5. In **The folder to write it into**, type a folder or click **Browse**.
6. Leave **Also make a zip of it, to send** ticked, unless you will hand over the folder another way.
7. Click **Write the package**.

The same from PowerShell, in the Qualcite folder:

    py -3 -B app\qualcite.py bundle "the project folder" --to "the folder" --holders "names"

Add `--no-zip` to write the folder only. The approval reference is the one on the Settings page;
`--approval "the reference"` gives another for this one package.

## What you should see

- A bar under the button, in three parts: *pages*, *recordings* and *zip* (two parts if no zip was
  asked for). A part that is done is green. The part in hand is amber and fills as it goes. The
  recordings and the zip fill by the amount copied, so even one long video moves, and the line under
  the bar says which recording and how much of how much.
- For a study of many video interviews this takes several minutes. You can go on working. The bar
  shows with *Write a package* closed too.
- When it is done, a line says how many interviews and recordings the package holds and how large it
  is. The package is listed under **packages written**, with **Open the folder**.

The package is a new folder, `Qualcite-<project>-<date>`, with `-2`, `-3` for a second or third on
the same day. Nothing is ever written over. The zip is beside the folder, under the same name. The
zip is as large as the recordings: send it through a shared institutional folder that your approval
allows, not by email.

## What is in a package

```
Qualcite-<project>-<date>\
  LAUNCH.cmd      opens the site; at each run it also makes the shortcut described below
  README.txt      what this is, who may hold it, how to open it
  bundle.json     the date, the version, the approval, the holders, counts, a checksum of every file
  qualcite.ico    the icon the shortcut uses
  site\           the pages, and media\ with every recording
```

- Every interview in its real wording, the codebook, every coded passage, and the Groups, Themes and
  Search pages.
- The recording of each interview, the one the site plays: the video where there is one, otherwise
  the audio, at full size. A recording is named in the package by the interview's neutral id, not by
  Zoom's file name. An interview with no recording is included without one, and the line that
  reports the package says how many.
- The ethics approval reference and the holders: on every page, in `README.txt` and in
  `bundle.json`. Qualcite also keeps a record of each package written, in the locked store.

## What is not in a package

- **Nothing that would change something.** No coding, no *Correct* on a turn, no editing of the
  codebook, no Archive or Restore on the Themes pages. The pages are made without them.
- **Nothing else of the study.** Not the project folder, the raw transcripts, the Anonymisation
  Table, the review workbook, the locked store's working folders, the local model or Gatehouse.
- **Zoom's extra files.** The separate audio copy of a meeting that also has video, and the chat
  files, are left out: the site does not play them.
- **No path of your computer** and no key.

## How the co-researcher opens it

`README.txt` in the package says the same.

1. Right-click the zip, choose *Properties*, tick *Unblock* at the bottom if it is there, and click
   OK. Otherwise Windows may stop `LAUNCH` from running.
2. Right-click the zip and choose *Extract All*, into a folder of their own.
3. Double-click **LAUNCH** in the extracted folder. The site opens in a window of its own, maximised,
   with no tabs and no address bar. The window is Microsoft Edge, started apart from their everyday
   Edge and signed in to nothing. Where Edge is not found, the site opens in their browser.
4. LAUNCH also makes a shortcut beside itself, *Qualcite - <study>*, with Qualcite's icon. They can
   use that from then on, or copy it to their Desktop. LAUNCH makes it again at each run, so it is
   right after the folder has been moved.
5. In an interview, click the time beside a turn to play the recording from there.

Nothing is installed and nothing runs in the background. The pages ask for nothing outside the
package's folder. The only thing written on the co-researcher's computer outside that folder is a
small settings folder for the window, `%LOCALAPPDATA%\Qualcite\window-package`. Chrome and Edge play
the recordings.

## If something goes wrong

| What you see | What to do |
|---|---|
| *Not entered yet. Enter it on the Settings page, under This project.* | Enter the ethics approval reference there, click **Save**, and come back. |
| *Say who may hold this copy. A package is not written without it.* | Type the names. |
| *That folder is not there. Choose a folder that exists.* | Make the folder first, or choose another. |
| *A package holds real names and recordings, so it cannot be written into ...* | The folder is, is inside, or holds the project folder, the site's folder or Qualcite's folder. Choose another. |
| *Qualcite does not know where this project's locked store is on this computer.* | Confirm the locked store on the Settings page. |
| *The project has no interviews in it yet* | Start the run (step 4) first. |
| The line says some interviews *had no recording to copy* | Those interviews have no recording in the locked store. `tools\recordings_check.py` shows which transcripts have none (see `docs/HOWTO-word-transcript.md`). |
| A name is wrong on the package's Corpus page | Correct it in the table and write a new package (`docs/HOWTO-corpus-names.md`). |
| The co-researcher: Windows will not run LAUNCH | They unblock the zip (step 1 above) and extract it again. |
| The co-researcher: *The site's pages are not here.* | LAUNCH was run from inside the zip, or only part was extracted. They extract the whole package, then double-click LAUNCH again. |
| The co-researcher: a recording does not play | They try Edge or Chrome. If `site\media` is empty or a file is missing, the copy is incomplete: send the package again. `bundle.json` lists a SHA-256 checksum for every file. |

A package written by a version before 6.0.0 opens in the browser, and one written before 6.1.0
shares the co-researcher's everyday Edge. Write a new package to change that.

## Before you give one

- A package puts real wording and recordings on another person's computer, and it cannot be called
  back. Qualcite otherwise keeps identifiable material in the locked store only; a package is the
  one exception.
- Give one only to people your ethics approval allows, for storage it allows.
- Qualcite does not encrypt a package and puts no password on it. Whoever has the folder or the zip
  can open it.
- The co-researcher must never paste or show any of it to an AI. `README.txt` says so.
- It is the study as it stood on its date. After new coding or new interviews, write a new one.
- When a package is no longer needed, the folder and the zip are deleted by hand, on each computer
  that holds them.

## Where to read more

- **Help inside Qualcite**, under *Export the project*, and the **i** buttons on the
  card.
- `docs/HOWTO-corpus-names.md`: the real names shown on the Corpus page, which a package carries.
- `docs/HOWTO-workflow-page.md`: the Workflow page as a whole.
- `docs/DESIGN.md`: where identifiable material is kept, and why a package is the exception.
- `docs/security/`: what was tested, and what was not.
