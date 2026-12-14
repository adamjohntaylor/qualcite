# How the Workflow page is laid out (three steps; the run's bar is the way in to the rest)

For Qualcite 3.0.1. Written 2026-12-14 and rewritten the same day as the page changed. It
began with Adam asking why *The report*, *Site* and *NVivo file* still stood as numbered steps
when the run already does the work of two of them.

## The page in one look

| On the page | What it is | Do you have to do it? |
|---|---|---|
| **Now** line | The one thing that most needs doing | Read it first |
| Zoom files | New downloads sorted into the locked store | When there are new files |
| **1 Draft the table** | Find the names; fill in the review workbook | Yes |
| **2 Check the table** | Build the table; decide suggestions | Yes |
| **3 The run** | Anonymise, tidy, build the project, the `.qdpx` file and the site | Yes |
| Coding by an outside AI | Export anonymised copies, import codings | Optional |

That is the whole page: three numbered steps and one optional card. When the run ends, the
site is built. Everything the run makes is reached from the bar in step 3.

## The bar of the run

Step 3 has a bar of nine segments. It stays on the page after the run. This is the way build
tools show a pipeline: one segment for each stage, coloured by how it ended, and each one a
button.

`the model · mishearings · apply · tidy · twins · project · qdpx · site · report`

| Colour | Meaning |
|---|---|
| Green | The part finished in the last run |
| Amber | The part being done now (it fills as it goes through the interviews) |
| Red | The run stopped there |
| Grey | Not reached, or no run yet |

**Click a segment** and its part opens under the bar. Click it again, or *close*, to shut it.
Nothing opens by itself. Rest the pointer on a segment and it says how its part stands and what
a click gives (since 3.0.1 there is no line of instructions under the bar).

| Segment | What is under it | Needs the local model |
|---|---|---|
| the model | *Check that the model starts* | yes |
| mishearings | *Look for mishearings* | yes (can take hours) |
| apply | *Anonymise the transcripts*; the audit folder, the anonymised transcripts, the list of phrases worth a look | no |
| tidy | *Tidy the wording* | yes (can take hours) |
| twins | *Make the anonymised copies* | no |
| project | *Build into the project*; the list of interviews in the project | no |
| **qdpx** | The NVivo files (see below) | no |
| **site** | The site (see below) | no |
| **report** | The report of the last whole run | no |

Each of the first six shows what it does, how long it took and what it counted in the last
run, and a button that does that part again by itself.

### site

Click the green **site** segment. Everything about the site is there, and nowhere else:

- where it is kept, when it was last built, how many pages, interviews, codes and coded
  passages it holds, and in how many places real wording was put back;
- **Open the site**: opens it as it is. It always shows the project as it is now;
- **Build the site again**: rewrites the pages in the site's folder. This is the only button
  that builds the site by itself;
- *The words on the site, and its folder* (closed): its title, introduction, Ethics page and
  About page.

### qdpx

Click the **qdpx** segment. Everything for NVivo is there:

- the anonymised `.qdpx` file: when it was last written, what it holds, whether it meets the
  REFI-QDA standard; **Download .qdpx**; *Open the folder it is kept in*; *Write the .qdpx
  file again* (seldom needed: Qualcite rewrites it by itself after any change);
- *The NVivo file with recordings: real names* (closed). A second, different file. The run
  does **not** write it: it is written when you click its button, into the locked store;
- *Bring codes and codings back from a .qdpx* (closed).

### report

**report** is the last segment. It is grey, and not a button, until a run has ended. Then it
is green: click it to read the report (the totals, and the model and settings used). It does
not open by itself when a run ends. What each part counted is under that part's own segment.

### One part by itself

Rarely needed: the run does all eight parts and redoes only what has changed. One part by
itself is **not a run**: the report stays that of the last whole run, and the part's own counts
are shown under its button. While a part is being done its segment is amber, the *Stop the
run* button stops it, and no other part can be started.

From PowerShell the same is `py -3 -B app\qualcite.py run "the project folder" --only tidy`
(any of the eight names; `"the model"` in quotes).

## Where older things went

| It was | It is now |
|---|---|
| 4 The report | The last segment of the bar, *report*. |
| *Do one part by itself* | The bar itself: click a segment, then the button under it. |
| 5 Site, and later the site in *Results* | Under the *site* segment. |
| 6 NVivo file, and later *NVivo files* in *Results* | Under the *qdpx* segment. |
| *Results* | Gone. Its contents are under *site* and *qdpx*. |

## What the run writes, and what it does not

- **The run writes:** the anonymised transcripts, the tidied wording, the anonymised copies,
  the project, the anonymised `.qdpx` file, and the site.
- **The run does not write:** the NVivo file with recordings. That file has real names and is
  written only when you click *Write the NVivo file with recordings* (under *qdpx*).

## When to build the site again

Seldom. *Open the site* always shows the project as it is now, with coding and corrections
made since the pages were written.

Under the *site* segment the line may say **pages older than the project**: coding, a
correction or a run has changed the project since the pages in the site's folder were
written. That is not a fault, and the **Now** line does not ask for anything because of it.

Click *Build the site again*:

- after you change its title, introduction, Ethics page or About page;
- when you want the pages in the site's folder to match the project (for example before
  opening a page straight from the folder).

## Coding by an outside AI: the check is optional (2.9.38)

*Write the AI export* writes the export. It does not take a second look first.

At the foot of the card is a closed part, *Optional: have the local model check the anonymised
copies first*. Its line says *not taken*, or how many copies have been checked. Open it to take
the check or to see what the last one counted.

| | |
|---|---|
| Still holds an export | A row the local model added that you have not checked; a suggestion in step 2 you have not decided |
| No longer holds an export | Whether the anonymised copies have had a second look |
| Recorded with each export | How many copies there were, and how many had been checked (numbers only, in the project's `records` folder) |

## The question before the run (2.9.39)

*Start the run* asks first, in a box of Qualcite's own that shows its whole message. *Start
the run* or *Cancel*; Esc cancels.

## What a step printed

The lines a step printed while it worked (file names, counts for each transcript) are behind
*What the program printed*, under the step's numbers. They open by themselves when the step
did not finish.

## How the page opens

Every card is closed except one: the step the **Now** line names. When nothing needs doing,
step 3 is open with the *site* segment open. *Fold all* and *Unfold all* are at the top.

## Settings

On the local model's card, the places of the server program and the model file, and the
command the server is started with, are closed under *Where the model's files are, and how
the server is started* once Qualcite can start the server itself.
