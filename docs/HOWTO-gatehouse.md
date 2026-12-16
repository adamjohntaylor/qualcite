# How to use Gatehouse

Gatehouse is a separate program that comes with Qualcite. In it you hold a short dialogue with an
outside AI, by its API, that ends in a **prompt**. You copy the prompt into your own AI subscription,
which does the work on the anonymised interviews, and paste its answer back into Qualcite. The API is
charged by use, so it is used only to write the prompt; your subscription does the heavy reading.

The design is `docs/DESIGN.md` section 18. Built so far: the wall (3.2.2), the dialogue and *Write the
prompt* (3.2.5). The paste box and the Themes page are to come.

## Before the first dialogue

1. **Claim your plan's API credits, or buy some.** API use is billed apart from a Claude plan. The
   Gatehouse makes no call until you ask it to.
2. **Write the AI export.** On Qualcite's Workflow page, under *Coding by an outside AI*, click *Write the
   AI export*. Gatehouse reads only the export. Write it again after coding changes.
3. **Start Gatehouse.** In the same card, open *Gatehouse*, click *Start Gatehouse*, then
   *Open Gatehouse*. Its page opens in a new tab.
4. **Your API key.** On Gatehouse's Settings card, paste the key and click *Save the key*, then
   *Check the key*. That call sends the key and nothing from the project.

## A dialogue

1. **The study, in a few sentences.** Its aim, its questions, who was interviewed and how. It goes with
   every turn of every dialogue. What you type is sent as typed: write it as for a stranger. *Save the
   description*.
2. **Choose a kind of prompt** and click *Start a dialogue*:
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

Your API key is not there: it is kept on this computer in `%LOCALAPPDATA%\Qualcite-gatehouse`.
