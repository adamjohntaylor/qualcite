# How the Corpus page shows each participant's real name

On the **Corpus** page of a project's site, each interview has a card. The card shows the
interview's name, which is the participant's code (`P5`, or `SL10_2` for a second interview with
`SL10`), and, beside the code, the participant's real name. This page says where that name comes
from, how to put it right, and why a card may show no name. You need it when a name on the Corpus
page is wrong or missing.

## What you need before you start

- A project that has been through step 4, *Build the project*, with its site built.
- The project's locked store on this computer. The name is read from the Anonymisation Table there.
- Microsoft Excel, to correct the table.

## Where the name comes from

From the **Participants** sheet of the Anonymisation Table: the cell **Canonical real name** on the
row whose **Pseudonym (first name)** cell holds the interview's code. (That column keeps its older
heading. It is where Qualcite keeps each participant's code.) The name is read on your computer when
the pages are made.

It is not the speaker's label in the transcript, so a label Zoom gave (a device's name, say) never
appears here.

The name is shown on the Corpus page only. An interview's own page shows each speaker's label as the
transcript has it, and the Themes page keeps participants by code. Rest the pointer on the name and
it says where it comes from.

## Put a name right

1. In Qualcite, on the Workflow page, open step 3, **Check the table**, and click **Open the
   table**.
2. On the **Participants** sheet, correct the **Canonical real name** cell on the participant's row.
   If the participant has several rows, correct each.
3. Save, and close Excel.
4. Open the site with **Open the site** (step 4, the *site* part), or reload its Corpus page.

## What you should see

- The site opened with **Open the site** shows the new name the next time a page is opened.
- The pages kept in the site's folder show it once the site is built again: step 4, the *site*
  part, **Build the site again**.
- A package for a co-researcher written from now on has the new name. A package already written
  does not change.

## If something goes wrong

| What you see | Why, and what to do |
|---|---|
| A card shows no name | The row's *Canonical real name* cell is empty, or no row of the Participants sheet holds this interview's code. Fill in the cell. |
| An interview is named `Interview` and shows no name | Qualcite could not tie the interview to a participant. Set the speaker's row in the review workbook (step 2, **Open the review workbook**), build the table (step 3) and start the run again (step 4). |
| A card shows two names with a comma between | The participant has several rows that give different real names. Make them the same if they are one person. |
| No card shows a name | There is no table in the locked store, or the table cannot be read (it may be open in Excel, or the locked store may not be on this computer). The pages are made without names and nothing stops. Close Excel, check the locked store on the Settings page, and open the site again. |
| The name is right on the open site but wrong in `index.html` opened from the site's folder | The pages in the folder are older. Build the site again. |
| A site built by a version before 3.5.2 shows no names in its folder's pages | Build the site again. |

## What this does not change

- The names are real names. They appear on pages in the locked store and in a package, which already
  hold real names and say so on every page.
- Nothing is added to the project folder. It still holds codes only, and that is all an AI is given.
- Never paste or show the Corpus page to an AI.

## Where to read more

- `docs/HOWTO-participant-codes.md`: what a participant's code is, and how to change one.
- `docs/HOWTO-bundle.md`: a package for a co-researcher.
- `docs/HOWTO-workflow-page.md`: the steps of the Workflow page.
- `docs/DESIGN.md`: what is kept in the locked store and what in the project folder.
- Help inside Qualcite, under the site.
