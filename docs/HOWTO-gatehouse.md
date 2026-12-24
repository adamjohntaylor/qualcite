# How to use Gatehouse

Gatehouse is a separate program that comes with Qualcite. In it you hold a short dialogue with an
outside AI, by its API, that ends in a **prompt**. You copy the prompt into your own AI subscription,
which does the work on the anonymised interviews, and paste its answer back into Qualcite. The API is
charged by use, so it is used only to write the prompt; your subscription does the heavy reading.

The design is `docs/DESIGN.md` section 18. Built in five steps: the wall (3.2.2), the dialogue and *Write the
prompt* (3.2.5), what comes back (3.2.6), the Themes page (3.2.7) and the words (3.2.8); together 3.3.0. Since 3.3.2 its settings and the API
key are on Qualcite's Settings page, and are kept in `O:\Qualcite-gatehouse`, or since 4.2.0 in a folder
you choose there for the computer you are at (see *Where the settings and the key are kept*, below).

## Before the first dialogue

1. **Claim your plan's API credits, or buy some.** API use is billed apart from a Claude plan. Gatehouse
   makes no call until you ask it to.
2. **Write the AI export.** On Qualcite's Workflow page, in the card *AI Coding*, click *Write the
   AI export*. Gatehouse reads only the export. Write it again after coding changes.
3. **Your API key.** On Qualcite's **Settings** page, card *Gatehouse: the outside AI*, paste the key and
   click *Save the key*, then *Check the key*. That call sends the key and nothing from the project. The
   provider, address and model are on the same card. One set serves every project, on both computers.
   Each button runs Gatehouse for a moment; it need not be started. A change is used from its next call.
   **Since 6.4.0, if you change the provider or the address and save, the key is forgotten and must be
   typed again:** a key is sent only to the address it was typed for. A change of model keeps it.
   Gatehouse's own page opens only from *Open Gatehouse* on the Workflow page (6.4.0): its address typed
   in or kept as a bookmark shows a page that says so.
4. **Start Gatehouse.** On the Workflow page, open the card *AI Gatehouse*, under *AI Coding*, click
   *Start Gatehouse*, then *Open Gatehouse*. Its page opens in a new tab. It shows *The outside AI* that is
   set and *What Gatehouse can see*, each as a closed section (click its heading to open it).

## A dialogue

1. **The study, in a few sentences.** Its aim, its questions, who was interviewed and how. It goes with
   every turn of every dialogue. What you type is sent as typed: write it as for a stranger. *Save the
   description*.
2. Under **New dialogue**, choose a kind of prompt and click *Start a dialogue*:
   - *Theme development*: themes, memos and notes, each grounded in quoted passages.
   - *A question of the data*: memos or notes answering one question.
   - *Reorganising the codebook*: a list of changes to the codebook.
   - *Improving the coding prompt*: better instructions for coding, whose answer is codings.
3. **Say what you want** in *Your turn*, and click *Send*. The answer appears with the numbers the
   provider charged by and the cost in US dollars.
4. **Add interview text only if it helps**: a whole interview, or the passages already coded to one code.
   The words are counted before you send. Once sent it goes again with each later turn, at about a
   twentieth of the price if the next turn comes within five minutes.
5. When the outside AI says the prompt is ready, click **Write the prompt**. Edit it if you wish and click
   *Save my edits*. Qualcite's return form stays at the end, unchanged.
6. Click **Copy**, and paste into your own AI, with the files of the AI export attached or its folder
   connected (for a coding prompt, the project folder connected, as now).

A kept dialogue is listed under *Kept dialogues*. **Open** opens it beneath its own row, and the row's button
becomes **Close**, which folds it back into the row. The **Close** at its bottom right does the same (3.3.5).

## When the answer comes back

1. On Qualcite's Workflow page, in the card *AI Coding*, open **Answers from your AI**.
2. Choose **the prompt it answers**: newest first, by date and kind.
3. Paste the whole answer into **The answer** and click **Read the answer**. Qualcite takes the one block
   of JSON in it.
   - *Themes, memos and notes* are kept beside the prompt, for the Themes page of the site. The words
     quoted are not checked: check them yourself against the interview.
   - *Codebook changes* are applied at once, all or none. First Qualcite keeps a dated copy of the
     codebook and its codings. No change removes a coding: where two codes made one were on the same
     passage, it keeps one coding, with both notes.
   - *Codings* are imported as *Import codings* imports them.
4. If the answer does not fit its form, the reason is shown and nothing is changed or kept. Correct it,
   or ask your AI to give it again in the form, and read it again.

**To see that a copy was made** before codebook changes: the line under the box names it, and *Roll back
the codebook* lists it at the top, with how many codes and codings it holds. The file is in the project's
`backups/codebook` folder.

**Roll back the codebook**: click *Restore* beside a copy. Qualcite first keeps a copy of the present, so
you can undo the roll back. Coding you did since the copy is carried over where its code is in the copy;
the page says how many could not be (their code was made by the change).

## The Themes page

Themes, memos and notes you paste back appear on the project's site, under **Themes** in its menu, the
next time a page is asked for (with the site open from Open-site) or the site is built.

- The landing page lists each entry with its summary. *Archive* takes one off the list and keeps it under
  *Archive* at the foot of the page, with *Restore*. Nothing is deleted, and the mark stays when the site
  is built again.
- An entry's page has its body, its cited passages and the prompt it answers. Each passage links to its
  turn by participant code and time; with the site opened from Open-site, the recording plays from there.
  A passage named by its interview (such as SL10_2) links too. Where the time is not in the interview,
  the link opens the interview; only a name that is neither an interview nor a participant has no link.
- Everything in a theme is shown as pasted, with participants by code. **The words quoted are not
  checked**: check each against its turn before you use it.
- Archive and Restore need the site opened with Open-site. From `index.html` on disk the buttons are not
  shown.

## When interview text is held

While step 3 of the Workflow page has a row the local model added that is not checked, or a suggestion
not decided, Gatehouse will not send interview text. It says so on its page. Settle them in step 3;
then open the Workflow page again (or start Gatehouse again) so that Qualcite tells it. A dialogue
that sends no interview text can go on.

## What is kept

In the project folder, `gatehouse/`:

- `study.md`: the study's description.
- `dialogues/<date>-<kind>/dialogue.json`: what was sent, what came back, and what each turn cost.
- `dialogues/<date>-<kind>/prompt-<date>.md`: each prompt as it is copied, with its return form.
- `dialogues/<date>-<kind>/prompt-<date>.json`: the same prompt in its parts; Qualcite reads this one
  when an answer comes back.
- `dialogues/<date>-<kind>/returned-<date>-<date>.json`: each answer read back for that prompt.

And in `backups/codebook/`: the copies of the codebook and its codings, never deleted.

Your API key is not there: it is kept in `O:\Qualcite-gatehouse`, at the root of OneDrive beside
`Qualcite-locked` (Adam, 2026-12-17), so both computers use the same key. OneDrive synchronises it like any
other file. A key kept in `%LOCALAPPDATA%\Qualcite-gatehouse` before 3.3.2 is moved there the first time
Gatehouse is run on that computer. Never connect `O:\Qualcite-gatehouse`, or a folder chosen in its place, to an AI session.

## Where the settings and the key are kept (4.2.0)

The usual folder is `O:\Qualcite-gatehouse`. On a computer where O: is not your OneDrive folder, Gatehouse
cannot use it, and the card on the Settings page says so. Choose another folder there:

1. On Qualcite's Settings page, in the card *Gatehouse: the outside AI*, open *Keep them in another folder
   on this computer*, at the foot of the card.
2. Type the folder's whole path, or click *Browse*, then *Use this folder*. The folder is made if it is not
   there, in a place that is.
3. Save your API key again on the card, unless a key is already kept in that folder.

What to know:

- It is a setting of the computer you are at (`config\projects.json`, `gatehouse_settings`), not of a project
  and not shared: each computer has its own choice.
- The folder may be anywhere but inside Qualcite's own folder, a project folder, a locked store or
  `Qualcite-locked`, nor may it hold one of those. Qualcite checks, and Gatehouse checks again.
- **Nothing is moved or copied.** The settings and key in the earlier folder stay there, for another
  computer that uses them. Delete them yourself if nothing does.
- A Gatehouse that is running is stopped, because it was started with the earlier folder. Start it again
  from the Workflow page.
- *Go back to the usual folder* undoes the choice.
