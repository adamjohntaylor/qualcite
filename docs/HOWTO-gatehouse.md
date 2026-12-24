# How to use Gatehouse

Gatehouse is a separate program that comes with Qualcite. It is the only part of Qualcite that can
reach an outside AI. In it you hold a short dialogue with an outside AI, through the provider's API,
and the dialogue ends in a **prompt**. You copy the prompt into your own AI subscription, which does
the work on the anonymised copies of the interviews, and you paste its answer back into Qualcite.
The API is charged by use, so Gatehouse is used only to write the prompt; your subscription does the
long reading.

You need Gatehouse only if you want an outside AI's help with themes, with a question of the data,
with the codebook or with the instructions for coding. Qualcite's four steps, and coding by hand on
the site, need no outside AI at all.

## What Gatehouse does, and what it does not

- Gatehouse is given two folders of the project and no other: the AI export (`ai_export`), which it
  reads and never changes, and a folder of its own (`gatehouse`), the only place in the project it
  writes. The program refuses the locked store, the Anonymisation Table and the site.
- It reaches one address: the one on Qualcite's Settings page. The program refuses every other.
- Qualcite itself still contacts no AI. It starts Gatehouse, stops it, and runs it for a moment for
  each button of its card on the Settings page.
- The two programs run under the same Windows account. The separation is made by how Gatehouse is
  written and checked, not by Windows.
- The AI export holds anonymised text. Anonymised does not mean unidentifiable. Check that your
  ethics approval allows anonymised text to go to the AI you use.
- What you type yourself (the study's description, your turns in a dialogue) is sent as typed. It is
  not checked for real names.
- Your API key is kept as plain text in one file, `key.txt`, in a folder outside Qualcite's folder and
  outside every project (see *Where the settings and the key are kept*, below). It is sent only to
  the address on the Settings page. Qualcite never shows it again.

## Before you start

1. **An account with the provider, and API credit.** Anthropic (Claude) is the only provider built
   in. API use is billed apart from a Claude plan, from credits in the provider's console. Gatehouse
   makes no call until you ask it to.
2. **An API key**, made in the provider's console.
3. **Your own AI subscription**, to which you can give the files of the AI export.
4. **A project that has been through step 4**, *Build the project*, so that it holds anonymised
   copies of the interviews.
5. **Nothing waiting in step 3.** While a row the local model added is not checked, or a suggestion
   is not decided, the AI export is not written and Gatehouse sends no interview text.

## Set it up, once for each computer

1. In Qualcite, open the **Settings** page and find the card **Gatehouse: the outside AI**.
2. Leave **Provider** and **Address** as they are unless the provider gives you another address.
   Choose or type the **Model**. Click **Save the settings**.
3. Under **Your API key**, paste the key and click **Save the key**.
4. Click **Check the key**. This asks the provider for its list of models. The key is sent; nothing
   from any project is. The card says whether the provider accepted the key and whether the model
   you named is on its list.

What to know:

- One set of settings serves every project.
- **The key is kept for the provider and the address shown on the card.** If you change either and
  save, the saved key is forgotten and must be typed again, so that it is never sent to an address
  it was not typed for. The card says so. A change of model keeps the key.
- **Forget the key** deletes the key from its folder. The key still works at the provider: to end
  it, delete it in the provider's console as well.
- Each button runs Gatehouse for a moment. Gatehouse need not be started for this.
- A change is used from Gatehouse's next call, even if it is running. Reload Gatehouse's page (F5)
  to see it there.

## Start a dialogue

1. On the **Workflow** page, in the card **AI Coding**, click **Write the AI export**. Gatehouse
   reads only the export: the anonymised interviews, the codebook, each interview's group and the
   passages coded to each code. Before it is written, the name and description of every code and the
   note on every coding are put through the Anonymisation Table, and what the table holds is
   replaced. Write the export again after coding changes.
2. Open the card **AI Gatehouse** and click **Start Gatehouse**.
3. Click **Open Gatehouse**. Its page opens in a window of its own, or in a new tab if you use
   Qualcite in a browser. **The page opens only from this button.** Its address typed in, kept as a
   bookmark or copied from another window shows a page that says how to open it.
4. The page shows **The outside AI** that is set and **What Gatehouse can see**, each as a closed
   section. Click a heading to open it.
5. In **The study, in a few sentences**, type the study's aim, its questions, who was interviewed and
   how. It goes with every turn of every dialogue. Write it as you would for a stranger. Click
   **Save the description**.
6. Under **New dialogue**, choose a kind of prompt and click **Start a dialogue**:
   - *Theme development*: themes, memos and notes, each grounded in quoted passages.
   - *A question of the data*: memos or notes that answer one question.
   - *Reorganising the codebook*: a list of changes to the codebook.
   - *Improving the coding prompt*: better instructions for coding, whose answer is codings.
7. In **Your turn**, say what you want the prompt to do, and click **Send**. The answer appears with
   the numbers the provider charged by and the cost in US dollars.
8. Add interview text only if it helps. Under **Add interview text**, choose an interview and click
   **Add the interview**, or choose a code and click **Add the coded passages**. The number of words
   is shown before you send. Once sent, the text is part of the dialogue and goes again with each
   later turn; the provider charges less for text it has just been sent.
9. When the outside AI says the prompt is ready, click **Write the prompt**. Edit it if you wish and
   click **Save my edits**. Qualcite's return form stays at the end of the prompt, unchanged.
10. Click **Copy**, and paste the prompt into your own AI, with the files of the AI export attached
    or its folder connected. For a coding prompt, connect the project folder, as for *A first pass at
    coding*. **Never connect** your OneDrive folder, a drive letter that stands for it, or
    `Qualcite-locked`.

Every turn sends Gatehouse's instructions for the kind of prompt, the study's description, the
codebook, numbers about the interviews (how many, their groups, their turns and words) and the
dialogue so far. Interview text is sent only where you add it.

A dialogue is kept and listed under **Kept dialogues**. **Open** opens it beneath its own row, and
the row's button becomes **Close**. The **Close** at the foot of the dialogue does the same. You can
write the prompt more than once; each is kept.

When you have finished, click **Stop Gatehouse** on the Workflow page. It also stops when Qualcite
is closed.

## When the answer comes back

1. On the Workflow page, in the card **AI Coding**, open **Answers from your AI**.
2. Choose the prompt the answer is for. The newest is first, by date and kind.
3. Paste the whole answer and click **Read the answer**. Qualcite takes the one block of JSON in it.

What happens depends on the kind of answer:

| The answer holds | What Qualcite does |
|---|---|
| Themes, memos and notes | Keeps them beside the prompt and shows them on the Themes page of the site. **The words quoted are not checked:** check each against the interview yourself. |
| Codebook changes (new codes, new names, new descriptions, codes moved, two codes made one) | Applies them at once, all or none. First it keeps a dated copy of the codebook and its codings. No change removes a coding: where two codes made one were on the same passage, one coding is kept, with both notes. |
| Codings | Imports them as *Import codings* does, recorded under the name set for an AI's codings. |

**To see that a copy was made** before codebook changes: the line under the box names it, and
**Roll back the codebook** lists it at the top, with how many codes and codings it holds.

**To roll back the codebook:** click **Restore** beside a copy. Qualcite first keeps a copy of the
present, so a roll back can itself be undone. Coding you did after the copy was made is carried
over where its code is in the copy; the page says how many could not be.

## The Themes page of the site

Themes, memos and notes you paste back appear on the project's site, under **Themes** in its menu:
at once on a site opened with **Open the site**, and in the pages kept in the site's folder when the
site is built again.

- The landing page lists each entry with its summary. **Archive** takes one off the list and keeps
  it under *Archive* at the foot of the page, with **Restore**. Nothing is deleted, and the mark
  stays when the site is built again.
- An entry's page has its body, its cited passages and the prompt it answers. Each passage links to
  its turn by participant code and time, and the recording plays from there. A passage named by its
  interview (such as `SL10_2`) links too. Where the time is not in the interview, the link opens the
  interview. A name that is neither an interview nor a participant has no link.
- Everything in a theme is shown as pasted, with participants by code. The words quoted are not
  checked.
- Archive and Restore need the site opened by Qualcite or by `Open-site.cmd`. In a page opened from
  `index.html` on disk, and in a package for a co-researcher, the buttons are not shown.

## What is kept, and where

In the project folder, under `gatehouse`:

| File | What it holds |
|---|---|
| `study.md` | The study's description. |
| `dialogues/<date>-<kind>/dialogue.json` | What was sent, what came back, and what each turn cost. |
| `dialogues/<date>-<kind>/prompt-<date>.md` | Each prompt as it is copied, with its return form. |
| `dialogues/<date>-<kind>/prompt-<date>.json` | The same prompt in its parts. Qualcite reads this one when an answer comes back. |
| `dialogues/<date>-<kind>/returned-<date>-<date>.json` | Each answer read back for that prompt. |

In the project folder, under `backups/codebook`: the copies of the codebook and its codings. They
are never deleted.

Nothing in a dialogue is checked against the transcripts.

## Where the settings and the key are kept

The usual folder is `O:\Qualcite-gatehouse`, where drive O: stands for your OneDrive folder
(`Setup.cmd` makes O: stand for it where O: is free: see `docs/HOWTO-setup.md`). OneDrive synchronises the folder
like any other, so every computer that shares that OneDrive uses the same settings and key, and
**Forget the key** on one computer removes the key from the others once OneDrive has synchronised.
The folder holds two files: `settings.json` (the provider, the address and the model) and
`key.txt` (the key).

On a computer where O: is not your OneDrive folder, Gatehouse cannot use the usual folder, and the
card on the Settings page says so. Choose another folder:

1. On the Settings page, in the card **Gatehouse: the outside AI**, open **Keep them in another
   folder on this computer**, at the foot of the card.
2. Type the folder's whole path, or click **Browse**, then click **Use this folder**. The folder is
   made if it is not there, provided the folder that would hold it exists.
3. Save your API key again on the card, unless a key is already kept in that folder.

What to know:

- The choice belongs to the computer you are at. It is not part of a project and is not shared.
- The folder may be anywhere except inside Qualcite's own folder, a project folder, a locked store
  or `Qualcite-locked`, and it may not hold one of those. Qualcite checks, and Gatehouse checks
  again.
- **Nothing is moved or copied.** The settings and key in the earlier folder stay there. Delete them
  yourself if no computer uses them.
- A Gatehouse that is running is stopped, because it was started with the earlier folder. Start it
  again from the Workflow page.
- **Go back to the usual folder** undoes the choice.
- Never connect this folder to an AI, and never paste the key into a chat.

A key saved by a version of Qualcite before 3.3.2 was kept in `%LOCALAPPDATA%\Qualcite-gatehouse`.
It is moved to the present folder the first time Gatehouse runs on that computer.

## If something goes wrong

| What you see | What to do |
|---|---|
| *Gatehouse is not open in this window* | The page was reached by a typed address, a bookmark or a copied link. Open it from the Workflow page: card *AI Gatehouse*, **Open Gatehouse**. |
| *Gatehouse is not running. Start it again.* | Click **Start Gatehouse**, then **Open Gatehouse**. Gatehouse stops when Qualcite is closed and when its settings folder is changed. |
| Gatehouse did not start, and the message names a drive that is not on this computer | Drive O: is not mapped. Map it to your OneDrive folder, or choose another folder (*Where the settings and the key are kept*, above). |
| The page shows *No key is kept yet* | Save the key on Qualcite's Settings page. If you changed the provider or the address, the key was forgotten: type it again. |
| The Settings card says the address was changed and the key forgotten, and you did not change it | Do not type the key. Put the address right and click **Save the settings** first, then save the key. |
| *What Gatehouse can see* says *None yet* for the AI export | In Qualcite, in the card *AI Coding*, click **Write the AI export**. |
| *Transcript text cannot be sent now* | Step 3 has rows the local model added that are not checked, or suggestions not decided. Settle them in step 3, then open the Workflow page again so that Qualcite tells Gatehouse. A dialogue that sends no interview text can go on meanwhile. |
| A send is refused by the provider | Gatehouse gives the reason in plain words, followed by the provider's own: for example the key, no credit left, a spending limit, the model's name, too much text, or a rate limit. Nothing is kept of a refused send. Help in Qualcite lists what each means. |
| *Read the answer* says the answer does not fit | The reason is shown and nothing is changed or kept. Check that you chose the prompt the answer belongs to. Correct the answer, or ask your AI to give it again in the return form, and read it again. |
| A change made on the Settings page does not show on Gatehouse's page | Reload Gatehouse's page (F5). The change is already in use. |

## Where to read more

- **Help inside Qualcite**, under *Gatehouse*: the same ground, and a section headed *What Anthropic
  says, read on 16 December 2026*. It gives, with the address of each page, what Anthropic's own
  pages said on that date about training, how long what is sent is kept, a plan's API credits,
  prices, and what each refusal means. Those pages change. Read them yourself before you rely on
  them: this how-to makes no statement about a provider's terms.
- The **i** buttons on Gatehouse's page and on the cards *AI Coding*, *AI Gatehouse* and
  *Gatehouse: the outside AI*.
- `docs/HOWTO-workflow-page.md`: the Workflow page as a whole.
- `docs/HOWTO-setup.md`: setting a computer up, including drive O:.
- `docs/DESIGN.md`: how Gatehouse is kept apart from the rest of Qualcite.
- `docs/security/`: what was tested, and what was not.
