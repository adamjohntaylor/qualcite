# How the Workflow page is laid out (four steps; the run's bar is the way in to the rest)

For Qualcite 3.1.0 onwards, brought up to the page as it reads at 4.1.1. Written 2026-12-14 and rewritten the same day as the page changed. It
began with Adam asking why *The report*, *Site* and *NVivo file* still stood as numbered steps
when the run already does the work of two of them. Since 3.1.0 *Zoom files* is step 1 and the
other three have each moved up one.

**Since 3.6.0 the headings, sub-headings, buttons and pop-ups of this page are in `app\ui\wording.txt`, which you can change** (`docs/HOWTO-wording.md`). This note uses the page's words as they stand at 4.1.1: step 4 is headed *Build the project* (what it does is still called the run), and the first two optional cards *AI Coding* and *AI Gatehouse*.

## The page in one look

| On the page | What it is | Do you have to do it? |
|---|---|---|
| **Now** line | The one thing that most needs doing | Read it first |
| **1 Zoom files** | Add the files from Zoom; sort them into the locked store | When there are new files |
| **2 Draft the table** | Find the names; fill in the review workbook | Yes |
| **3 Check the table** | Build the table; decide suggestions | Yes |
| **4 Build the project** | Anonymise, tidy, build the project, the `.qdpx` file and the site | Yes |
| AI Coding | Export anonymised copies, import codings | Optional |
| AI Gatehouse | Work out a prompt for your own AI, in a program of its own | Optional |
| Export project as single package | Write a package: a read-only copy of the site, with its recordings, for a co-researcher | Optional |

That is the whole page: four numbered steps and three optional cards. When the run ends, the
site is built. Everything the run makes is reached from the bar in step 4.

**In a card's heading the name and the smaller words after it stand on one line of writing** (3.5.5).

**The four numbered steps are white cards** since 5.0.0, as every card is, on a light grey page (they were shaded light green from 3.5.4): green, amber and red now say only how a thing stands. The card that is open stands a little off the page. Each optional card has
an icon the size of a step's numbered circle (3.6.2):

| Card | Its icon |
|---|---|
| *AI Coding* | Two sparks, white on the blue circle |
| *AI Gatehouse* | Gatehouse's castle |
| *Export project as single package* | An arrow rising out of an open box, white on the blue circle |

Before 3.6.2 the first and the last had a + in their circle. The icons are drawn in
`app\ui\app.js` (`AI_ICON`, `EXPORT_ICON`). They are not in `app\ui\wording.txt`, which holds
words only. To change one, ask a session: it is a drawing in code, not a picture file.

**The optional cards say what they are on their own heading** (3.5.3). There is no banner above
them. Since 5.0.0 each is a white card with a stripe down its left side, amber for the first two and
red-orange for the last (the whole card was yellow, or pink, before). At the right of each of the first
two headings is a padlock and *anonymised copies only*, on amber; at the right of the last is *real
names and recordings, for a co-researcher*. Where a card has a state (*not started*, *1 package written*), it stands just
before those words. The last card was headed *A bundle for a co-researcher* before 3.5.3; the page
calls what it writes a package, and the command and the files still say bundle (`docs/HOWTO-bundle.md`).

## Step 1: Zoom files (3.1.0)

1. Click **Add Zoom files from this computer**. The usual box for choosing files opens.
2. Choose the files you downloaded from Zoom: transcripts (`.vtt`), recordings, chat files.
   Choose as many at once as you like.
3. A bar shows one segment for each file as it is copied into the `inbox` of the locked store.
4. Click **Sort the inbox**. Each file goes to the folder for its kind.

| | |
|---|---|
| Where the files go | The `inbox` of the locked store only. Nothing goes into the project folder; nothing leaves this computer |
| The files you chose | Stay where they were (for example in *Downloads*). They are identifiable: delete them there once the page counts them |
| Not copied, and you are told why | A file that is not a Zoom transcript, recording or chat file; one with the name of a file already in the inbox or the store; an empty file |
| Never | A file already stored is never replaced |
| By hand instead | *Open the inbox* opens the folder in File Explorer; put files there yourself, then *Count again* |

## The bar of the run

Step 4 has a bar of nine segments. It stays on the page after the run. This is the way build
tools show a pipeline: one segment for each stage, coloured by how it ended, and each one a
button.

`the model · mishearings · apply · tidy · twins · project · qdpx · site · report`

| Colour | Meaning |
|---|---|
| Green | The part finished in the last run |
| Amber | The part being done now (it fills as the part goes on) |
| Red | The run stopped there |
| Grey | Not reached, or no run yet |

**Click a segment** and its part opens under the bar. Click it again, or *close*, to shut it.
Nothing opens by itself. Rest the pointer on a segment and it says how its part stands and what
a click gives (since 3.0.1 there is no line of instructions under the bar).

While a part is being done, a second, thinner bar under the first shows how far that part has
got: interview by interview, transcript by transcript, or step by step. Every part has one
since 3.1.0. It goes when the part ends (`docs/HOWTO-run-progress.md`).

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
| *Zoom files*, with no number | Step 1. |
| 1 Draft the table, 2 Check the table, 3 The run | 2, 3 and 4. |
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

## AI Coding (coding by an outside AI): the check is optional (2.9.38)

*Write the AI export* writes the export. It does not take a second look first.

At the foot of the card is a closed part, *Optional: have the local model check the anonymised
copies first*. Its line says *not taken*, or how many copies have been checked. Open it to take
the check or to see what the last one counted.

| | |
|---|---|
| Still holds an export | A row the local model added that you have not checked; a suggestion in step 3 you have not decided |
| No longer holds an export | Whether the anonymised copies have had a second look |
| Recorded with each export | How many copies there were, and how many had been checked (numbers only, in the project's `records` folder) |

## AI Gatehouse, and Answers from your AI (3.2.5 to 3.3.7)

*AI Gatehouse* is a card of its own under *AI Coding* (since 3.3.7). *Answers from your AI* is a closed
part of the *AI Coding* card:

| | |
|---|---|
| *AI Gatehouse* (its card) | *Start Gatehouse*, then *Open Gatehouse*: a separate program, on its own page, for a dialogue with an outside AI that ends in a prompt for your own AI. *Stop Gatehouse* stops it; it also stops when Qualcite is closed. |
| *Answers from your AI* | Choose the prompt, paste your AI's answer, *Read the answer*. Themes go to the site's Themes page; codebook changes are applied after a dated copy; codings are imported. Inside it, *Roll back the codebook*. |

The line of *Answers from your AI* says how many prompts are kept. The list is read again each time the part is opened, so a
prompt written in Gatehouse since the page loaded is there. The whole of it is in
`docs/HOWTO-gatehouse.md`.

## The question before the run (2.9.39)

*Start the run* asks first, in a box of Qualcite's own that shows its whole message. *Start
the run* or *Cancel*; Esc cancels.

## What a step printed

The lines a step printed while it worked (file names, counts for each transcript) are behind
*What the program printed*, under the step's numbers. They open by themselves when the step
did not finish.

## How the page opens

The step the **Now** line names is opened for you, unless it is step 4. **Step 4, the run, starts
folded each time the page is opened** (3.5.1, Adam: "Step 4 is opening unfolded by default. have it
folded by default"), also when the run or the site is next or nothing needs doing. Nothing is
remembered from last time (3.6.11). Click its heading, or *Go to step 4* or *Go to the site* on the
Now line, to open it. *Collapse all* and *Expand all* are under the line at the top of the page.

## Settings

On the local model's card, the places of the server program and the model file, and the
command the server is started with, are closed under *Where the model's files are, and how
the server is started* once Qualcite can start the server itself.

## The factory picture instead of the bars (3.6.3 to 3.6.5)

On the Settings page, the card *Workflow Page User Interface* offers *Factory picture*
instead of *Words and bars*. With it, the top of the page is a picture of the whole workflow: a
belt through a station for each step and each part of the run, with the **Now** line as its
heading, sized to fit the window. Since 3.6.7 it takes the place of the cards: a click on a station
shows its card alone under the picture (a machine of the run shows step 4's card with its part
open), and a second click closes it. What is in the cards is the same. Since 3.6.8 a third choice,
*Both, side by side*, shows this page on the left of the window and the picture on the right,
the page as wide as the window (since 5.0.0 the picture's column is as wide as the picture and no wider; `docs/HOWTO-factory-picture.md`). It is a setting of this computer,
for every project. `docs/HOWTO-factory-picture.md` says what each colour means.

## One card open at a time (3.6.11)

Opening a card, by its heading, a station of the factory picture or a *Go to* button, closes every
other card. The page opens with only the card for the next step open. **Expand all** (above the
cards) opens every card and everything inside them; **Collapse all** closes them all. Adam,
2026-12-19: "the only time all bars and their contents are open is when 'Expand all' is pressed."
With *Factory picture* chosen alone the two buttons are not shown: the picture shows one card at a
time.
