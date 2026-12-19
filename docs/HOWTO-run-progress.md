# How to read the progress bars of the run (step 4)

For Qualcite 3.1.0. First written 2026-12-13 (2.9.36), because the run on the first real study
takes many hours and the page said only which part it was in. Rewritten 2026-12-14, when Adam
asked for every part of the run to have its own second bar while it is done, as misheard names
and tidying had.

## Where they are

On the Workflow page, in step 4 (*Build the project*), under the *Stop the run* button.
With *Factory picture* chosen on the Settings page the two bars are not shown: the line of the second
bar stands under the picture's heading. With *Both, side by side* they are on the left, as here.

- The **top bar** is always there. It has nine segments: the eight parts of the run and
  *report*. It is coloured from the last run, and each segment is a button
  (`docs/HOWTO-workflow-page.md`).
- The **second bar** is there only while a part is being done, in a run or by itself. It
  goes when the part ends.

The page asks Qualcite how far it has got once a second and draws the bars again.

## The top bar: the eight parts of the run

One segment for each part, in the order the run does them: the model, mishearings, apply,
tidy, twins, project, qdpx, site. Then *report*.

- **Green and full:** that part is finished.
- **Amber:** the part being done now. Its segment fills as the part goes on.
- **Red:** the run stopped there.
- **Grey:** not started.

The segments are the same width, but the parts do not take the same time. Mishearings and
tidy take nearly all of it; the others take seconds or minutes. So the bar says where the
run is, not how much time is left.

## The second bar: inside the part being done

A thinner bar under the first, with a line above it. What its segments stand for depends on
the part.

| Part | One segment for each | The line above it, for example |
|---|---|---|
| the model | step, of three: looking for a model server that is already going; starting one and waiting for it to answer; checking that it is the chosen model | *Steps in this part: 1 of 3 finished. Now: starting the model server and waiting for it to answer.* |
| mishearings | interview | *Interviews in this part: 12 of 36 finished.* |
| apply | transcript | *Transcripts in this part: 20 of 36 finished.* |
| tidy | interview | *Interviews in this part: 12 of 36 finished. The one in hand: 30% tidied.* |
| twins | interview | *Interviews in this part: 30 of 36 finished.* |
| project | interview | *Interviews in this part: 30 of 36 finished.* |
| qdpx | step, of four: reading the project; building the file; checking it against the REFI-QDA standard; writing the file | *Steps in this part: 2 of 4 finished. Now: checking it against the REFI-QDA standard.* |
| site | step, of four: putting the real wording back; making the pages; writing the pages; putting the site in place | *Steps in this part: 1 of 4 finished. Now: making the pages, 40% done.* |

- **Green:** finished in this part.
- **Amber:** the one in hand. In tidying it fills as the interview is tidied, a short passage
  at a time. In the site's two middle steps it fills page by page.
- Rest the pointer on a segment and it says which interview, transcript or step it is, by
  number (*Interview 13 of 36*; *Step 2 of 4: making the pages*). No name is shown.

## Short parts

The model (when a server is already going), the anonymised copies, the project and the `.qdpx`
file can each be over in a second or two on a small study. Their second bar is then on the
page for a moment only, or not at all between two looks. On a study of 36 interviews they
last long enough to be seen.

## After a stop

A run that was stopped and started again begins the bars from the left again. Interviews
already done are not done again, so their segments fill in seconds.

## What Qualcite sends the page for this

Four numbers: the one in hand, how many there are, how far through the one in hand, out of
how many. No wording and no file name. The names of the steps are the page's own words.

## For whoever changes the program

Each part is told how far it has got through one function, `tick(i, of, j=0, n=0)` in
`app/unattended.py`, given as `each=` to `modelserver.Running.start`, `Prepare.apply`
(which reads the `[i/n]` lines `anonymise_vtt.py` prints as it finishes each transcript),
`twin.make`, `sources.bring_in`, `qdpx.write` and `sitebuild.build`. The names of the steps
shown on the page are in `drawRun()` in `app/ui/app.js` and must stay in step with `STEPS`
in `modelserver.py`, `qdpx.py` and `sitebuild.py`.
