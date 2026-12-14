# How to read the progress bars of the run (step 3)

For Qualcite 2.9.36; the first section brought up to 2.9.37. Written 2026-12-13, because the run on the first real study takes many
hours and the page said only which part it was in.

## Where they are

On the Workflow page, in step 3 (*The run*), under the *Stop the run* button. Since 2.9.37
the top bar is always there, coloured from the last run, and each segment is a button
(`docs/HOWTO-workflow-page.md`); the second bar is there only while a run is going. The page asks Qualcite how far the run is every two and a half
seconds and draws the bars again.

## The top bar: the eight parts of the run

One segment for each part, in the order the run does them: the model, mishearings, apply,
tidy, twins, project, qdpx, site.

- **Green and full:** that part is finished.
- **Amber:** the part being done now. Where the part goes through the interviews one by one
  (mishearings and tidy), its segment fills as the interviews are finished. In the other
  parts the amber segment stays empty until the part ends, because Qualcite has nothing to
  count inside them.
- **Grey:** not started.

The segments are the same width, but the parts do not take the same time. Mishearings and
tidy take nearly all of it; the others take seconds or minutes. So the bar says where the
run is, not how much time is left.

## The second bar: the interviews

Shown only during mishearings and tidy. One segment for each transcript in the `raw` folder.

- **Green:** that interview is finished in this part.
- **Amber:** the interview in hand. During tidy its segment fills as the interview is tidied,
  a short passage at a time, and the line above the bar gives the percentage. During
  mishearings it stays empty until the interview has been read.

The line above the bar says, for example, *Interviews in this part: 12 of 36 finished. The
one in hand: 30% tidied.*

## After a stop

A run that was stopped and started again begins the bars from the left again. Interviews
already done are not done again, so their segments fill in seconds.

## What Qualcite sends the page for this

Four numbers: the interview in hand, how many interviews, the passage in hand, how many
passages. No wording and no file name.
