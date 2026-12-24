# How to read the progress bars of the run

The run (step 4 of the Workflow page, *Build the project*) can take many hours on a whole study. Two bars on the page say where it is: which of its eight parts is being done, and how far that part has got. This note says how to read them. You need it while a run is under way, or when a bar does not show what you expected.

## Before you start

- A project whose table has been built (steps 1 to 3 of the Workflow page).
- Step 4 open: click its heading. The bars are under the **Stop the run** button.
- The Workflow page showing *Words and bars* or *Both, side by side*. With *Factory picture* chosen alone on the Settings page, the two bars are not shown: the picture shows the same thing, and the line of the second bar stands under its heading (`docs/HOWTO-factory-picture.md`).

## Reading the bars

1. Click **Start the run**, or click a segment of the top bar and then the button under it to do one part by itself.
2. Read the **top bar** for where the run is. The amber segment is the part being done now.
3. Read the **second bar**, under it, for how far that part has got. The line above it says the same in words.
4. Rest the pointer on any segment for what it stands for.

The page asks Qualcite how far it has got once a second and draws the bars again. You do not need to reload it.

## What you should see

### The top bar: the parts of the run

The top bar is always there. It has nine segments: the eight parts of the run, in the order the run does them, and *report*.

`the model · mishearings · apply · tidy · twins · project · qdpx · site · report`

| Colour | Meaning |
|---|---|
| Green and full | That part is finished |
| Amber | The part being done now. Its segment fills as the part goes on |
| Red | The run stopped there |
| Grey | Not reached, or no run yet |

After the run the bar stays, coloured from the last run, and each segment is a button that opens what its part made (`docs/HOWTO-workflow-page.md`). *report* is grey until a run has ended, then green.

The segments are the same width, but the parts do not take the same time. *mishearings* and *tidy* take nearly all of it; the others take seconds or minutes. So the bar says where the run is, not how much time is left.

### The second bar: inside the part being done

The second bar is thinner, with a line of words above it. It is there only while a part is being done, in a run or by itself, and goes when the part ends. What its segments stand for depends on the part.

| Part | One segment for each | The line above it, for example |
|---|---|---|
| the model | step, of three: looking for a model server that is already going; starting the model server and waiting for it to answer; checking that it is the chosen model | *Steps in this part: 1 of 3 finished. Now: starting the model server and waiting for it to answer.* |
| mishearings | interview | *Interviews in this part: 12 of 36 finished.* |
| apply | transcript | *Transcripts in this part: 20 of 36 finished.* |
| tidy | interview | *Interviews in this part: 12 of 36 finished. The one in hand: 30% tidied.* |
| twins | interview | *Interviews in this part: 30 of 36 finished.* |
| project | interview | *Interviews in this part: 30 of 36 finished.* |
| qdpx | step, of four: reading the project; building the file; checking it against the REFI-QDA standard; writing the file | *Steps in this part: 2 of 4 finished. Now: checking it against the REFI-QDA standard.* |
| site | step, of four: putting the real wording back; making the pages; writing the pages; putting the site in place | *Steps in this part: 1 of 4 finished. Now: making the pages, 40% done.* |

- **Green:** finished in this part.
- **Amber:** the one in hand. In *tidy* it fills as the interview is tidied, a short passage at a time. In the two middle steps of *site* it fills page by page.
- **Rest the pointer on a segment** and it says which interview, transcript or step it is, by number: *Interview 13 of 36*; *Step 2 of 4: making the pages*.

No name is ever shown in the bars: an interview is a number.

## When it does not look right

| What you see | Why, and what to do |
|---|---|
| No second bar, though the run is going | A short part. *the model* (when a server is already going), *twins*, *project* and *qdpx* can each be over in a second or two on a small study, so their second bar is on the page for a moment only, or not at all |
| After a stop, the bars begin from the left again | As it should be. Interviews already done are not done again, so their segments fill in seconds |
| The amber segment of the top bar has not moved for a long time | Usual in *mishearings* and *tidy*, which take hours. Look at the second bar and its line: if the count of interviews or the percentage rises, the run is working |
| Nothing has changed in either bar for a long time | The computer may have gone to sleep, or the page may have lost touch with Qualcite. Press F5. If the run has stopped, click **Start the run again**: it carries on where it stopped |
| A red segment | The run stopped in that part. Read the message in step 4, put it right, and click **Start the run again** |
| No bars at all | *Factory picture* is chosen on the Settings page, in the card *Workflow Page User Interface*. Choose *Words and bars* or *Both, side by side* to have the bars |
| You closed Qualcite's window during a run | The run goes on with no window. Start Qualcite again to see the bars |

## Where to read more

- `docs/HOWTO-workflow-page.md`: what is under each segment of the top bar.
- `docs/HOWTO-factory-picture.md`: the same shown as a picture.
- Help inside Qualcite, *The run (step 4)* and *The bar of the run*.
- `docs/DESIGN.md`: how the run is put together.
