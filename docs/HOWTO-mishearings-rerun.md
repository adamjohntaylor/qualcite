# How to: a re-run after you change names in the table (3.5.6)

## What happens

The *mishearings* part of the run (step 4), and the second reading in step 2's *Add what
the model on this computer finds*, ask the model which words in each transcript are
mishearings of the names in your table.

After you change names in the table, the next run:

| | |
|---|---|
| Keeps | what was found before for every name still in the table |
| Drops | what was found for a name no longer in the table |
| Asks the model about | the new or changed names only, never the whole list again |
| Sends | only passages with some run of words that sounds enough like a new name to be kept as a mishearing of it; nothing that could be kept is passed over |
| Asks nothing | when names were only removed, or only put in a different order |

A participant whose name you changed counts as one name gone and one name new.

## When a transcript is still read in full

- The transcript itself has changed.
- The model file, its instructions (the prompt) or the size of piece it is given has changed.
- Once, after updating to 3.5.6, for a transcript whose kept answer was made before 3.5.6
  **and** whose names have changed since: that answer does not say which names it was asked
  about. If the table has not changed since the last run, nothing is read and the names are
  recorded, so the next change is quick.

## What to expect

- **Faster, by how much is not yet measured.** The saving is mainly that the model is asked
  about one name instead of up to 400. The screen of passages passes over few of them,
  because a mishearing need only be 45% alike to its name.
- **Not exactly the same as reading everything again.** The model sees the new name alone.
  A word that it might, with the whole list, have tied to the new name instead of an old
  one can now be tied to both: both reach step 3, and you choose. A word once tied to a name
  you removed is not asked about again unless it sounds like a new name.

## The counts in the report (numbers only)

| Count | Meaning |
|---|---|
| transcripts read before (not read again) | nothing asked |
| transcripts asked about names new to the list only | the quick case above |
| transcripts read in full | the whole list asked about |
| names new to the list | how many names were asked about |
| passages asked about / passed over | the screen |
| mishearings dropped: of names no longer on the list | removed with their name |

## For a session working on Qualcite

`app/draft.py`: `read_mishearings` (used by `run` and `mishear_pass`), `sounds_like`,
`Reader.mishear(..., screen=)`. The kept answer `<locked>/draft/read/<file>.mishear.json`
now holds `sig`, `base` (the digest without the list), `names` and `items`. Design:
`docs/DESIGN.md`, "3.5.6". Checks: `tests/test_draft.py`, `ARerunAfterTheListChanges`
and `TheScreenPassesOverNothingThatCouldBeKept`.
