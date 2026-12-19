# How to change the words on Qualcite's pages (`wording.txt`) and its Help (`help.txt`)

For Qualcite 3.6.1 onwards. Written 2026-12-18. It began with Adam asking where the words of the
banners on the Workflow page live, and whether they were in the code or in a separate file.
They were in the code (`app/ui/app.js`). He agreed that the fixed labels and the pop-up text
should be in one file he can edit, and chose its form: plain text, with a heading, a
sub-heading and a pop-up for each card, and the words on the buttons as well.

## In one look

| | |
|---|---|
| The file | `app\ui\wording.txt` in the Qualcite folder (on the university laptop: `C:\Users\attaylo\Utilities\Qualcite\app\ui\wording.txt`) |
| What is in it | The headings, the sub-headings, the words on the buttons and the text of the pop-ups of the Projects, Workflow and Settings pages: about 300 entries (308 at 4.1.1) |
| To change some words | Change them in the file, save, and reload the page (F5) |
| Does Qualcite have to be started again | No |
| What you must not change | The names in square brackets |

## To change some words, step by step

1. In File Explorer, open the Qualcite folder, then `app`, then `ui`.
2. Right-click `wording.txt`, choose *Open with*, then *Notepad*.
3. Press Ctrl+F. Type the words as they are on the page, for example `Zoom files`, and press
   Enter. Press F3 for the next place, until the name in square brackets above the words is the
   one you want: `[step1.heading]` is the heading of step 1, and `[step1.pop-up-title]` is the
   title of its pop-up.
4. Change the words under the name. Leave the name as it is.
5. Press Ctrl+S to save.
6. In the browser, on Qualcite's page, press F5. The new words are there.
7. When you have finished for the day: in the Qualcite folder, double-click
   `Qualcite-PUSH.cmd`. A window opens, lists `app/ui/wording.txt` as changed, and asks for a
   commit message. Type a few words, such as `wording`, and press Enter. It ends with
   *Pushed.* Press Enter to close it.

Step 7 is what you do after any change in the Qualcite folder. If you leave it out, the next
`Qualcite-UPDATE.cmd` stops and says *You have uncommitted local changes*; run
`Qualcite-PUSH.cmd` then, and `Qualcite-UPDATE.cmd` again.

## How the file is laid out

A name in square brackets on a line of its own, then the words that belong to it:

```
[step1.heading]
Zoom files

[step1.sub-heading]
Bring in the transcripts and recordings
```

The entries are in the order of the pages: what is on every page, the Projects page, the
Workflow page card by card, the Settings page. A line that begins with one `#` is a note and
is shown nowhere.

The end of a name says what the words are:

| The name ends in | The words are |
|---|---|
| `.heading` | a bold heading |
| `.sub-heading` | the lighter words beside or under a heading |
| `.button` | the words on a button |
| `.label` | any other short label, such as *anonymised copies only*, at the right of an optional card's heading |
| `.pop-up-hint` | what an i button says when the pointer rests on it |
| `.pop-up-title` | the title of the pop-up that the i button opens |
| `.pop-up` | the text of that pop-up |
| `.question-title`, `.question` | the title and the text of a box that asks before something long is started |

So the card of step 1 is five entries (`step1.heading`, `step1.sub-heading`,
`step1.pop-up-hint`, `step1.pop-up-title`, `step1.pop-up`) and then its buttons
(`step1.add-files.button`, `step1.sort.button` and so on).

## In the words

| You type | The page shows |
|---|---|
| `` `.vtt` `` (between backticks) | the name of a file, a folder or a command, in its own type |
| `*site*` | *site* (italic) |
| `**Now**` | **Now** (bold) |
| `{n}` | a number or a name that Qualcite puts there. Keep it, spelled as it is |

The words in curly brackets that Qualcite fills in are `{n}` (a number), `{where}` (in *Go to
{where}*), `{ai}` and `{ai_user}` (the names set on the Settings page) and `{if_groups}` (in
the pop-up of step 2: the words of `step2.pop-up-groups.label`, when the project has groups).

## In a pop-up

| You type | The page shows |
|---|---|
| a blank line | a new paragraph. The first paragraph of a pop-up is set slightly apart, as its lead |
| `Sort the inbox \| Moves each file to the folder for its kind.` | one row of the pop-up's table: the term, then what it means |
| a line that begins `## ` | a small heading |
| `<br>` | a new line inside a row |
| `<a href="#/help/word">Help</a>` | a link. Change the words between; leave the rest |

## If something goes wrong

| What you see | What it means, and what to do |
|---|---|
| A name in square brackets on the page, such as `[step1.heading]` | That name is not in the file: it was deleted or changed. Put it back as the page shows it, on a line of its own, with its words under it. Nothing else on the page is affected |
| A red line at the foot of the window that begins `wording.txt:` | It says what is wrong: a name that is in the file twice (the first is used), a name with no words under it, or words before the first name |
| You want the file as it was before your changes | Before you have run `Qualcite-PUSH.cmd`: open PowerShell, paste `cd C:\Users\attaylo\Utilities\Qualcite` and press Enter, then paste `git checkout -- app/ui/wording.txt` and press Enter. It prints *Updated 1 path from the index*, or nothing. Reload the page (F5). Every change to the file since the last push is gone |

## Help (`help.txt`, since 3.6.1)

Help is kept the same way, in its own file beside `wording.txt`: `app\ui\help.txt`. Open it in
Notepad, change the words, save, and reload Help (F5).

Each section of Help is two entries, in the order the page shows them:

```
[help.places.heading]
Where things are kept

[help.places.text]
Every project has two places. Neither is inside the other.
...
```

The middle part of the name (`places`) is the section's address: links such as
*See The site* go to `#/help/site`. Do not change it. To move a section, move both of its
entries together. `[help.heading]` and `[help.sub-heading]` are the top of the page.

In a section's text, everything in *In the words* and *In a pop-up* above applies, and also:

| You type, at the start of a block | The page shows |
|---|---|
| `- ` on each line | a list |
| `1. ` on each line | a numbered list (the numbers count themselves) |
| `> ` | a note, set apart |
| `~ ` | small print |
| `## Words {#word}` | a small heading with its own address, `#/help/word`. Keep the part in curly brackets |
| `### Words {#word}` | a smaller heading, the same way |
| a block that begins with `<` | HTML, shown as written. One table in *Zoom files* is kept so |
| `\*` | a star that is not italic, as in `\*.qdpx` |

A blank line starts a new block. A line in a list or table that begins with none of these
carries the line above it on.

## Three things to know

- **A renamed heading or button is still named elsewhere.** Other pop-ups say things like
  *click Sort the inbox*; so do some sentences Qualcite puts together, Help, and these how-to
  notes. Search `wording.txt` and `help.txt` for the old words and change them there. The
  sentences in the program are not changed by either file: ask a session to bring them into line.
  (Help was brought up to the page's words at 4.1.1; a heading changed after that is yours to change in Help too.)
- **Run `Qualcite-UPDATE.cmd` before you start editing, if a session has changed Qualcite since
  your last update.** A session may have added entries to the same file. Updating first, then
  editing, then pushing, keeps the two sets of changes apart.
- **The checks do not depend on the words.** `tools\Check-on-Windows.cmd` checks that every
  name the page asks for is in the file and that the file reads without a fault. It does not
  check what the words say, so changing them cannot fail it.

## What is not in the file

| Not in the file | Why |
|---|---|
| The **Now** line, the small print under the buttons, the lines that give counts, messages and warnings | They are put together from numbers and from how the project stands |
| The names of the boxes you type in, and the headings of the columns of tables | Not asked for; they can be moved in later |
| The names of the eight parts of the run (*the model*, *mishearings*, ... *site*) | They are the run's own names, used in its record and its report as well as on the bar. What each part does, and its button, are in the file (`step4.part...`) |
| The browser's own boxes that ask *OK* or *Cancel* | Most are put together from counts |
| Gatehouse's own page | Gatehouse is a separate program and shares no file with Qualcite |
| The site Qualcite builds | Its words are in step 4, under the *site* segment: *The words on the site, and its folder* |

## For a session: how it is built

- `app/wording.py` reads the file (`parse`), turns each entry into HTML (`line` for one run of
  words; `block` for `.pop-up` and `.question`) and gives the page all of them at
  `GET /ui/wording.json`. The file is read again when its time or size has changed.
  `wording.words(name)` and `wording.text(name)` are for the checks.
- `app/ui/app.js` fetches the words before it draws the first page. `W(name, fill)` is an entry
  as HTML; `Wt(name, fill)` is the same as plain text, for a tooltip or for words put on a
  button later. `info(id, name)` and `infoDialog(id, name, fill)` take the name of a pop-up's
  entries without its ending; `card(n, name, id, body)` and `job(k, name, id, box)` likewise.
- Help: `wording.page("help")` reads `app/ui/help.txt`, given at `GET /ui/help.json`; `helpPage` in
  `app.js` draws `[help.<id>.heading]` as `<h2 id="<id>">` and `[help.<id>.text]` after it, in the
  file's order. `.text` entries are blocks with Help's extra marks (`block` in `wording.py`), their
  tables `table.plain`. `QUALCITE_HELP` names another Help file, for the checks only. The old
  `help.html` is in `app/ui/archive`.
- **New fixed words go in `wording.txt`, not in `app.js`.** `tests/test_wording.py` fails if the
  page asks for a name that is not in the file, if the file has an entry the page never asks
  for, or if a pop-up's title or an i button's hint is written in `app.js` again.
- The checks take the words they expect from the file (`W = wording.text` in
  `tests/browser_check.py`). For the checks only, the environment variable `QUALCITE_WORDING`
  names another file to read in its place.
