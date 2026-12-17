# How the Corpus page shows each participant's real name

For Qualcite 3.5.2. Written 2026-12-18.

## What you see

On the **Corpus** page of a site, each interview has a card. The card shows the interview's
name, which is the participant's code (`P5`, or `SL10_2` for a second interview with `SL10`),
and, **beside the code, the participant's real name**. Under them, as before, are the number of
coded passages and of turns. Rest the pointer on the name and it says where it comes from.

The name is shown on the Corpus page only. The other pages are as they were: an interview's own
page shows each speaker's label as the transcript has it, and the Themes page keeps participants
by code.

## Where the name comes from

From the **Participants** sheet of your Anonymisation Table, in the locked store: the cell
**Canonical real name** on the row whose **Pseudonym (first name)** cell holds the interview's
code. It is read on your computer when the pages are made. It is not the speaker's label in the
transcript, so a label Zoom gave (a device's name, say) never appears here.

- A participant with **several rows** that give different real names: each name is shown, with a
  comma between.
- An interview Qualcite could not tie to a participant (it is named `Interview`), or a row with
  an **empty** *Canonical real name* cell: the card shows no name.
- No table in the locked store, or a table that cannot be read: the pages are made as before,
  without names. Nothing stops.

## To put a name right

1. In Qualcite, on the Workflow page, open **step 3** and click **Open the table**.
2. On the **Participants** sheet, correct the **Canonical real name** cell. Save and close Excel.
3. The site opened with **Open the site** shows the new name the next time a page is opened.
   The pages kept in the site's folder show it once the site is built again (step 4, the
   **site** segment, **Build the site again**).

## After updating Qualcite to 3.5.2

- **Open the site** shows the names at once.
- The pages in the site's folder were written by the earlier version. Build the site again to
  put the names in them: step 4, the **site** segment, **Build the site again**.
- A bundle for a co-researcher written from now on has the names. A bundle already written does
  not change.

## What this does not change

- The names are real names. They are on pages in the locked store and in a bundle, which
  already hold real names and say so on every page. Nothing is added to the project folder:
  it still holds codes only, and that is all an AI is given.
- Never paste or show the Corpus page to an AI.

## For a session working on Qualcite

Code: `sitebuild.real_names(study, locked)` reads the table by `app/pipeline/anon_table.Table`
(once for each time the table changes) and pairs each source's `pseudonym` with the rows of that
code, preferring a row of the source's own group; `sitebuild.restored` puts the list on each
source as `real`; `Site.source_item` writes `span.source-real` (`app/sitekit/style.css`). The
site's own program (`siteserve.Desk.site`) makes its pages again when a name has changed. The
mark that says a site is out of date does not include the names, which spares the Workflow page
a further reading of the table each time it asks. Check: `tests/test_twin.py`, `test_04a`.
