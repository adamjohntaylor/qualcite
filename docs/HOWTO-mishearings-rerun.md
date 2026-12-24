# How a re-run looks for mishearings after you change names in the table

Zoom often mishears a name. Qualcite asks the local model which words in each transcript are
mishearings of the names in your Anonymisation Table. It does this in two places: the *mishearings*
part of the run (step 4), and the second reading of **Add what the local model finds** (step 2).
This page says what happens the next time, after you have added, removed or changed names in the
table: what is kept, what is asked again, and how to read the counts. You need it when a re-run is
quicker or slower than you expected, or when you want to know whether a new name was looked for.

There is nothing to switch on. It applies from version 3.5.6.

## What you need before you start

- A project whose transcripts the local model has read for mishearings at least once.
- The local model set up on this computer (the Settings page, card *The local model*).
- A change to the names in the table: a row added in step 3, a suggestion accepted, a name corrected
  or removed.

## Steps

1. Change the table as you need: in step 3, **Check the table**, by its lists, or with **Open the
   table**. If you used Excel, save and close it.
2. Look for mishearings again, in one of three ways:
   - step 4, **Start the run again**: the whole run, of which *mishearings* is one part;
   - step 4, the *mishearings* part by itself: click the part in the run's bar, then **Look for mishearings**, and **Start** if Qualcite asks;
   - step 2, under *Optional: ask the local model for names the scan missed*, **Add what the local
     model finds**.
3. Check what was found, in step 3. The run writes its finds into the table as rows marked as the
   local model's, listed under *Rows the local model added during the run: check each one*. Step 2
   sends its finds to *Suggestions from the local model*, to accept or reject.

## What you should see

For each transcript, Qualcite keeps what the model answered last time and compares the names it
asked about then with the names in the table now.

| | |
|---|---|
| Kept | What was found before, for every name still in the table. |
| Dropped | What was found for a name no longer in the table. |
| Asked of the model | The new or changed names only, never the whole list again. |
| Sent to the model | Only passages in which some run of words sounds enough like a new name to be kept as a mishearing of it. No passage that could yield a find is passed over. |
| Nothing asked | When names were only removed, or only put in a different order. |

A participant whose name you corrected counts as one name gone and one name new.

The report of the run gives these counts. They are numbers only:

| Count | Meaning |
|---|---|
| transcripts read before (not read again) | Nothing was asked. |
| transcripts asked about names new to the list only | The quick case above. |
| transcripts read in full | The whole list was asked about. |
| names new to the list | How many names were asked about. |
| passages asked about for names new to the list | Passages sent to the model. |
| passages passed over: nothing in them like a name new to the list | Passages not sent. |
| mishearings dropped: of names no longer on the list | Finds removed with their name. |

## What to expect

- **It is faster, by an amount that has not been measured.** The saving is mainly that the model is
  asked about one or a few names where it was asked about as many as 400. Few passages are passed
  over, because a wording need only be 45% alike to a name, letter for letter, to count as a
  possible mishearing of it.
- **It is not exactly the same as reading everything again.** The model sees the new names alone. A
  word that it might, with the whole list before it, have tied to the new name in place of an old
  one can now be tied to both. Both reach step 3, and you choose. A word once tied to a name you
  removed is not asked about again unless it sounds like a new name.
- **The model can still miss a mishearing.** One known limit: an ordinary first name that is a
  mishearing, in a study that also has a person of that name. Read the anonymised transcripts
  yourself as well.

## If something goes wrong

| What you see | Why, and what to do |
|---|---|
| Every transcript is *read in full* after a small change | The model file, its instructions (the prompt) or the size of piece it is given has changed, for instance after an update of Qualcite or a change of model. This happens once; the next change of names is quick. |
| One transcript is read in full | That transcript's file has changed. |
| Transcripts are read in full the first time after updating from a version before 3.5.6 | An answer kept by an older version does not say which names it was asked about. If the table has changed since, the transcript is read once in full. If it has not, nothing is read and the names are recorded, so the next change is quick. |
| A new name was added and *names new to the list* is 0 | The name was already in the table in the same form, or the table was not saved. Open the table and check the row. |
| A find you expected for a new name is missing | Add the wording yourself in step 3, under **Add a row of your own**. |
| The part stops because the model did not start | Settings page, card *The local model*, **Test the model now**. |

## Where to read more

- `docs/HOWTO-run-progress.md`: the bars of the run and its parts.
- `docs/HOWTO-workflow-page.md`: steps 2, 3 and 4.
- `docs/DESIGN.md`: how the table is drafted and how the local model is used.
- `app/prompts/README.md`: the prompt the local model is given for this job.
- Help inside Qualcite, under the Workflow page.
