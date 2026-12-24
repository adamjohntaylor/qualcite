# How the Workflow page is laid out, and how to work down it

The Workflow page is the one working page of a project. This note says what is on it, in the order you meet it, and where to find each thing the run makes: the site, the NVivo files and the report. Read it when you first use Qualcite, or when you are looking for something on the page and cannot find it. Help inside Qualcite says what each step does in more detail.

The words used here are the words on the page as Qualcite comes. They can be changed (`docs/HOWTO-wording.md`), so a copy whose words have been changed will read differently.

## Before you start

- Qualcite set up on this computer (`docs/HOWTO-setup.md`) and started from its shortcut.
- A project. On the Projects page, *New project* makes one; *Open* under *Open an existing project* adds one that is already there.
- On a computer that has not used the project before: the locked store confirmed, with *Confirm the locked store* on the Settings page. Until then the buttons of the steps are greyed out.

## The page in one look

| On the page | What it is | Do you have to do it? |
|---|---|---|
| **Now** line | The one thing that most needs doing, with a *Go to* button | Read it first |
| **1 Zoom files** | Add the files from Zoom; sort them into the locked store | When there are new files |
| **2 Draft the table** | Find the names; fill in the review workbook | Yes |
| **3 Check the table** | Build the table; decide suggestions | Yes |
| **4 Build the project** | The run: anonymise, tidy, build the project, the `.qdpx` file and the site | Yes |
| *AI Coding* | Export anonymised copies for an outside AI; import its codings | Optional |
| *AI Gatehouse* | Work out a prompt with an outside AI, in a program of its own | Optional |
| *Export the project* | Write a package for a co-researcher: a read-only copy of the site, with its recordings | Optional |

That is the whole page: four numbered steps and three optional cards. Everything the run makes is reached from the bar in step 4.

How to read a card:

- **Its heading** carries its number or icon, its name, a few words on what it does, and an **i** button that opens a fuller account.
- **At the right of the heading** is how the card stands, such as *not started* or *table built*.
- **The optional cards** have a stripe down the left side: amber for *AI Coding* and *AI Gatehouse*, with *anonymised copies only* at the right of the heading; red-orange for *Export the project*, with *For a co-researcher*, because a package holds real names and recordings.
- **Green, amber and red** always say how a thing stands: finished, being done, stopped.
- **Parts you will seldom need** are closed lines inside a card. Click a line to open it.

## How the page opens

- **One card is open at a time.** Opening a card, by its heading or by a *Go to* button, closes the others.
- **The page opens with only the card of the next step open.** Step 4 is the exception: it is never opened for you. Click its heading, or *Go to step 4* or *Go to the site* on the Now line.
- **Expand all**, above the cards, opens every card and everything inside it. **Collapse all** closes them.
- Nothing is remembered from the last time the page was open.

## Working down the page

### Step 1: Zoom files

1. Click **Add Zoom files from this computer**. The usual box for choosing files opens.
2. Choose the files you downloaded from Zoom: transcripts (`.vtt`), recordings, chat files. Choose as many at once as you like.
3. A bar shows one segment for each file as it is copied into the `inbox` of the locked store.
4. Click **Sort the inbox**. Each file is moved to the folder for its kind.

| | |
|---|---|
| Where the files go | The `inbox` of the locked store only. Nothing goes into the project folder, and nothing leaves this computer |
| The files you chose | Stay where they were, for example in *Downloads*. They are identifiable: delete them there once the page counts them |
| Not copied, and you are told why | A file that is not a Zoom transcript, recording or chat file; one with the name of a file already in the inbox or the store; an empty file |
| Never | A file already stored is never replaced |
| By hand instead | **Open the inbox** opens the folder in File Explorer. Put files there yourself, then click **Count again** |

### Step 2: Draft the table

1. Click **Find the names**. Qualcite writes the review workbook.
2. Click **Open the review workbook**. In Excel, on the sheet *Speakers*, say who is a participant and who is a researcher. On *Candidates*, mark each name replace, keep or ignore. Save and close Excel.
3. Optional: open *Optional: ask the local model for names the scan missed* and click **Add what the local model finds**. What it finds comes to step 3 as suggestions. Nothing goes into the table until you accept it.

### Step 3: Check the table

1. Click **Build the table from my decisions**.
2. Under *Suggestions from the local model*, click **Accept** or **Reject** for each. Each is shown in its sentence. The last three decisions can be undone with **Undo**.
3. Read the table through: **Open the table**, and **Open the table check** for what the check found.

Also in this step, when there is something for them: *Add a row of your own*; *Rows the local model added during the run: check each one* (**Reviewed** or **Remove**); and *Corrections that need a decision*, for a turn corrected on the site that brings in a name the table does not hold (**Replace**, **Keep** or **Ignore the correction**).

Close Excel before you build the table or start the run. Qualcite cannot write to a table that Excel has open.

### Step 4: Build the project

1. Click the heading of step 4 to open it.
2. Click **Start the run**. A box of Qualcite's own asks first: **Start the run** or **Cancel** (Esc cancels).
3. Leave it to run. It needs no attention, and a whole study can take a day. Keep the computer plugged in and awake, and keep Excel closed.

**Stop the run** stops it and loses nothing. **Start the run again** carries on from where it stopped and redoes only what has changed.

## What you should see: the bar of the run

Step 4 has a bar of nine segments. It stays on the page after the run. There is one segment for each part of the run, coloured by how it ended, and each is a button.

`the model · mishearings · apply · tidy · twins · project · qdpx · site · report`

| Colour | Meaning |
|---|---|
| Green | The part finished in the last run |
| Amber | The part being done now. It fills as the part goes on |
| Red | The run stopped there |
| Grey | Not reached, or no run yet |

- **Rest the pointer on a segment** and it says how its part stands and what a click gives.
- **Click a segment** and its part opens under the bar. Click it again, or *close*, to shut it. Nothing opens by itself.
- **While a part is being done,** a second, thinner bar under the first shows how far that part has got (`docs/HOWTO-run-progress.md`).

| Segment | What is under it | Uses the local model |
|---|---|---|
| the model | **Check that the model starts** | yes |
| mishearings | **Look for mishearings** | yes; can take hours |
| apply | **Anonymise the transcripts**; the audit folder, the anonymised transcripts, the list of phrases worth a look | no |
| tidy | **Tidy the wording** | yes; can take hours |
| twins | **Make the anonymised copies** | no |
| project | **Build into the project**; *The interviews in the project* | no |
| qdpx | The NVivo files (below) | no |
| site | The site (below) | no |
| report | The report of the last whole run (below) | no |

Each of the first six shows what it does, how long it took and what it counted in the last run, and a button that does that part again by itself.

### The site: under *site*

Click the green **site** segment. Everything about the site is there, and nowhere else:

- where it is kept, when it was last built, how many pages, interviews, codes and coded passages it holds, and in how many places real wording was put back;
- **Open the site**: opens it in a window of its own. It shows the project as it is now;
- **Build the site again**: rewrites the pages in the site's folder. This is the only button that builds the site by itself;
- *The words on the site, and its folder* (closed): its title, introduction, Ethics page and About page.

The site opens only in the window that **Open the site**, or `Open-site.cmd` in the site's folder, opens for it. Its address typed into a browser or kept as a bookmark shows a page that says how to open it.

You seldom need to build the site again. The line under *site* may say *pages older than the project*: coding, a correction or a run has changed the project since the pages in the site's folder were written. That is not a fault, since **Open the site** always shows the project as it is now. Click **Build the site again** after you change the site's title, introduction, Ethics page or About page, or when you want the pages in the folder to match the project.

### The NVivo files: under *qdpx*

Click the **qdpx** segment:

- the anonymised `.qdpx` file: when it was last written, what it holds, and whether it meets the REFI-QDA standard; **Download .qdpx**; **Open the folder it is kept in**; **Write the .qdpx file again** (seldom needed: Qualcite rewrites the file by itself after any change);
- *The NVivo file with recordings: real names* (closed). A second, different file. The run does **not** write it. It is written into the locked store when you click **Write the NVivo file with recordings**;
- *Bring codes and codings back from a `.qdpx`* (closed).

### The report: under *report*

**report** is the last segment. It is grey, and not a button, until a run has ended. Then it is green: click it to read the totals of the run and, under *Model and settings used (for your methods section)*, what made it. It does not open by itself when a run ends. What each part counted is under that part's own segment.

### What the run writes, and what it does not

- **The run writes:** the anonymised transcripts, the tidied wording, the anonymised copies, the project, the anonymised `.qdpx` file, and the site.
- **The run does not write:** the NVivo file with recordings, a package, or an export for an outside AI. Each is written only when you click its button.

### One part by itself

Rarely needed: the run does all eight parts and redoes only what has changed. To do one part alone, click its segment, then the button under it. One part by itself is not a run: the report stays that of the last whole run, and the part's own counts are shown under its button. The two parts that use the local model for hours ask first. While a part is being done its segment is amber, **Stop the run** stops it, and no other part can be started.

From PowerShell in the Qualcite folder the same is:

```
py -3 -B app\qualcite.py run "the project folder" --only tidy
```

with any of the eight names (`"the model"` in quotes).

## The optional cards

### AI Coding

For a first pass at coding by an outside AI, which is given anonymised text only.

| Part of the card | What it does |
|---|---|
| *A first pass at coding* | **Write the AI export** writes the anonymised copies and the codebook for your AI; **Import codings** brings its codings back. The codings then show on the site |
| *By copy and paste* | The same, one interview at a time, for an AI you use in a chat window |
| *Optional: have the local model check the anonymised copies first* (closed) | **Check the anonymised copies**. Its line says *not taken*, or how many copies have been checked. What it finds comes to step 3 |
| *Answers from your AI* (closed) | Choose a prompt kept in Gatehouse, paste your AI's answer, and click **Read the answer**. Themes go to the site's Themes page; codebook changes are applied after a dated copy is kept; codings are imported. Inside it, *Roll back the codebook* |

**Write the AI export** does not wait for the optional check. It does wait for two things, and says so: a row the local model added during the run that you have not checked, and a suggestion in step 3 that you have not decided. Each export records, in numbers only, how many copies there were and how many had been checked.

### AI Gatehouse

Gatehouse is a separate program for a dialogue with an outside AI that ends in a prompt for your own AI. Click **Start Gatehouse**, then **Open Gatehouse**: it opens in a window of its own, and only that way. **Stop Gatehouse** stops it; it also stops when Qualcite stops. Its settings and your API key are on the Settings page, in the card *Gatehouse: the outside AI*. The whole of it is in `docs/HOWTO-gatehouse.md`.

### Export the project

Writes a package: a read-only copy of the site, with the recording of every interview, that a co-researcher opens on their own Windows computer without Qualcite. Open *Write a package* and click **Write the package**. The ethics approval reference is required; it is entered on the Settings page, in the card *This project*. A package holds real names and recordings and cannot be called back. Read `docs/HOWTO-bundle.md` before you write one.

## Other things on the page

- **Notices** stand above the cards: a locked store not yet confirmed on this computer, an add-on that is missing.
- **What the program printed.** The lines a step printed while it worked are behind *What the program printed*, under the step's numbers. They open by themselves when the step did not finish.
- **The - and + buttons** in the bar at the top of every page make everything on the page smaller or larger, from 50% to 200%. The size is kept on this computer.
- **The factory picture.** The page can show where things stand as a picture of a factory line, alone or beside the cards. On a computer where nothing has been chosen it is shown beside them. Choose on the Settings page, in the card *Workflow Page User Interface* (`docs/HOWTO-factory-picture.md`). With the picture alone, a click on a station shows its card under the picture, and *Expand all* and *Collapse all* are not shown.

## When it goes wrong

| What you see | What to do |
|---|---|
| The buttons of the steps are greyed out | This computer has not been told where the locked store is. Click *Confirm the locked store* on the Settings page |
| A notice that an add-on is not installed | Close Qualcite, double-click `Install-pipeline-requirements.cmd` in the `tools` folder of the Qualcite folder, and start Qualcite again |
| A button does nothing, or a row comes back onto a list | The table, or the record of decisions, is open in Excel. Close Excel and try again |
| A segment of the bar is red | The run stopped there. Read the message in step 4 and, under it, *What the program printed*; put it right, and click **Start the run again** |
| The run stopped with nothing red to explain it | The computer may have gone to sleep. Plug it in, keep it awake, and click **Start the run again** |
| A message about the language model, or the model server not answering | See the card *The local model* on the Settings page. **Test the model now** starts it, checks it and stops it |
| *Not written*, on **Write the AI export** | The message says what is still needed in step 3 |
| You closed Qualcite's window during a run | The run goes on with no window. Start Qualcite again to see it |
| *Qualcite is not open in this window* | The address was typed, bookmarked or copied. Start Qualcite from its shortcut or `Qualcite.cmd` |
| *This page is out of date* | Press F5 |
| You cannot find the report, the site or the NVivo files | They are under the bar in step 4: click **report**, **site** or **qdpx** |

## Where to read more

- Help inside Qualcite: *The main workflow*, *Coding by an outside AI*, *The site*, *If something goes wrong*.
- `docs/HOWTO-run-progress.md`: the two bars of the run.
- `docs/HOWTO-factory-picture.md`: the factory picture.
- `docs/HOWTO-gatehouse.md`, `docs/HOWTO-bundle.md`: the optional cards.
- `docs/HOWTO-participant-codes.md`, `docs/HOWTO-mishearings-rerun.md`, `docs/HOWTO-word-transcript.md`: particular cases in steps 1 to 4.
- `docs/DESIGN.md`: why the page is as it is.
