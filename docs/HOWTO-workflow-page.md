# How the Workflow page is laid out (three steps, then Results)

For Qualcite 2.9.40. Written 2026-12-14, after Adam asked why *The report*, *Site* and
*NVivo file* still stood as numbered steps when the run already does the work of two of them,
and proposed that each element of the run's progress bar have its own button.

## The page in one look

| On the page | What it is | Do you have to do it? |
|---|---|---|
| **Now** line | The one thing that most needs doing | Read it first |
| Zoom files | New downloads sorted into the locked store | When there are new files |
| **1 Draft the table** | Find the names; fill in the review workbook | Yes |
| **2 Check the table** | Build the table; decide suggestions | Yes |
| **3 The run** | Anonymise, tidy, build the project, the `.qdpx` file and the site | Yes |
| **Results** | Open the site; the NVivo files | Use as needed |
| Coding by an outside AI | Export anonymised copies, import codings | Optional |

There are three numbered steps. When the run ends, the site is built. Nothing after step 3
has to be done.

## Where the old steps 4, 5 and 6 went

| It was | It is now |
|---|---|
| 4 The report | In step 3, under the bar: click *The whole run: the report*. It opens by itself when a run ends while the page is open. What each part counted is under that part's segment. |
| *Do one part by itself* (in step 3) | The bar itself: click a segment, then the button under it. |
| 5 Site: *Open the site* | In *Results*, the first thing in the card. |
| 5 Site: *Build the site* | In step 3: click **site** in the bar, then *Build the site*. This is the only button that builds the site (2.9.40). |
| 5 Site: *Open its folder*, the words of the site | In *Results*, closed, under *The words on the site, and its folder*. |
| 6 NVivo file: the `.qdpx` file | In *Results*, closed, under *NVivo files*. |
| 6 NVivo file: the file with recordings | The same place. |
| 6 NVivo file: bringing codes back from a `.qdpx` | The same place. |

## The bar of the run is the control

The bar of eight segments in step 3 stays on the page after the run. This is the way build
tools show a pipeline: one segment for each stage, coloured by how it ended, and each one a
button.

| Colour | Meaning |
|---|---|
| Green | The part finished in the last run |
| Amber | The part being done now (it fills as it goes through the interviews) |
| Red | The run stopped there |
| Grey | Not reached, or no run yet |

**Click a segment** and its part opens under the bar:

- what the part does, in a sentence;
- how long it took, and what it counted, in the last run;
- a button that does that part again by itself.

Click the segment again, or *close*, to shut it. *The whole run: the report*, beside the hint
under the bar, opens the totals of the last run and the model and settings used.

| Segment | Its button | Needs the local model |
|---|---|---|
| the model | Check that the model starts | yes |
| mishearings | Look for mishearings | yes (can take hours) |
| apply | Anonymise the transcripts | no |
| tidy | Tidy the wording | yes (can take hours) |
| twins | Make the anonymised copies | no |
| project | Build into the project | no |
| qdpx | Write the .qdpx file | no |
| site | Build the site | no |

Doing one part by itself is rarely needed: the run does all eight and redoes only what has
changed. One part by itself is **not a run**: the report stays that of the last whole run, and
the part's own counts are shown under its button. While a part is being done its segment is
amber, the *Stop the run* button stops it, and no other part can be started.

From PowerShell the same is `py -3 -B app\qualcite.py run "the project folder" --only tidy`
(any of the eight names; `"the model"` in quotes).

## What the run writes, and what it does not

- **The run writes:** the anonymised transcripts, the tidied wording, the anonymised copies,
  the project, the anonymised `.qdpx` file, and the site.
- **The run does not write:** the NVivo file with recordings. That file has real names and is
  written only when you click *Write the NVivo file with recordings* (*Results*, *NVivo files*).

## When to build the site again

Seldom. *Open the site* always shows the project as it is now, with coding and corrections
made since the pages were written.

*Results* says **pages older than the project** when coding, a correction or a run has
changed the project since the pages in the site's folder were written. That is not a fault, and
the **Now** line no longer asks for anything because of it.

Build the site by itself (step 3: click **site** in the bar, then *Build the site*):

- after you change its title, introduction, Ethics page or About page;
- when you want the pages in the site's folder to match the project (for example before
  opening a page straight from the folder).

There is one button for this and it is the one under the **site** segment. *Results* and the
*Coding by an outside AI* card point to it; neither has a build button of its own.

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

## What a step printed

The lines a step printed while it worked (file names, counts for each transcript) are behind
*What the program printed*, under the step's numbers. They open by themselves when the step
did not finish.

## How the page opens

Every card is closed except one: the step the **Now** line names. When nothing needs doing,
*Results* is the one that is open. *Fold all* and *Unfold all* are at the top.

## Settings

On the local model's card, the places of the server program and the model file, and the
command the server is started with, are closed under *Where the model's files are, and how
the server is started* once Qualcite can start the server itself.
