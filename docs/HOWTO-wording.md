# How to change the words on Qualcite's pages, and its Help

The headings, the sub-headings, the words on the buttons and the text of the pop-ups of Qualcite's own pages (Projects, Workflow and Settings) are not fixed in the program. They are in one plain text file, `wording.txt`, which you can change in Notepad. Help is kept the same way, in `help.txt` beside it. Use this note when a heading, a button or an explanation would read better for your team in other words, or in the terms your study uses.

Changing the words changes nothing that Qualcite does.

## In one look

| | |
|---|---|
| The files | `app\ui\wording.txt` and `app\ui\help.txt`, in the Qualcite folder |
| What is in `wording.txt` | About 330 entries: the headings, sub-headings, buttons, short labels and pop-ups of the Projects, Workflow and Settings pages |
| What is in `help.txt` | Help: two entries for each section |
| To change some words | Change them in the file, save, and press F5 in Qualcite's window |
| Does Qualcite have to be started again | No |
| What you must not change | The names in square brackets |

## Before you start

- Qualcite on this computer. It may be running or not.
- Notepad, or any editor of plain text. Not Word.
- A copy of the file as it came. The release zip you installed from holds one; keep the zip, or copy `wording.txt` and `help.txt` somewhere outside the Qualcite folder first.

## Steps: to change some words on a page

1. In File Explorer, open the Qualcite folder, then `app`, then `ui`.
2. Right-click `wording.txt`, choose *Open with*, then *Notepad*.
3. Press Ctrl+F. Type the words as they are on the page, for example `Zoom files`, and press Enter. Press F3 for the next place, until the name in square brackets above the words is the one you want: `[step1.heading]` is the heading of step 1, and `[step1.pop-up-title]` is the title of its pop-up.
4. Change the words under the name. Leave the name as it is.
5. Press Ctrl+S to save.
6. In Qualcite's window, press F5.

## What you should see

The new words, at once, in every place that entry is used. Nothing else on the page changes. If a name in square brackets shows where words should be, or a red line shows at the foot of the window, see *When it goes wrong* below.

## How `wording.txt` is laid out

A name in square brackets on a line of its own, then the words that belong to it:

```
[step1.heading]
Zoom files

[step1.sub-heading]
Bring in the transcripts and recordings
```

The entries are in the order of the pages: what is on every page, the Projects page, the Workflow page card by card, the Settings page. A line that begins with one `#` is a note and is shown nowhere. The notes at the top of the file say all of this again.

The end of a name says what the words are:

| The name ends in | The words are |
|---|---|
| `.heading` | a bold heading |
| `.sub-heading` | the lighter words beside or under a heading |
| `.button` | the words on a button |
| `.label` | any other short label, such as *anonymised copies only* at the right of an optional card's heading |
| `.pop-up-hint` | what an **i** button says when the pointer rests on it |
| `.pop-up-title` | the title of the pop-up that the **i** button opens |
| `.pop-up` | the text of that pop-up |
| `.question-title`, `.question` | the title and the text of a box that asks before something long is started |

So the card of step 1 is five entries (`step1.heading`, `step1.sub-heading`, `step1.pop-up-hint`, `step1.pop-up-title`, `step1.pop-up`) and then its buttons (`step1.add-files.button`, `step1.sort.button` and so on).

### In the words

| You type | The page shows |
|---|---|
| `` `.vtt` `` (between backticks) | the name of a file, a folder or a command, in its own type |
| `*site*` | *site* (italic) |
| `**Now**` | **Now** (bold) |
| `{n}` | a number or a name that Qualcite puts there. Keep it, spelled as it is. You may move it within its sentence |

The words in curly brackets that Qualcite fills in are `{n}` (a number), `{where}` (in *Go to {where}*), `{ai}` and `{ai_user}` (the names set on the Settings page) and `{if_groups}` (in the pop-up of step 2: the words of `step2.pop-up-groups.label`, when the project has groups).

### In a pop-up

| You type | The page shows |
|---|---|
| a blank line | a new paragraph. The first paragraph of a pop-up is set slightly apart, as its lead |
| `Sort the inbox \| Moves each file to the folder for its kind.` | one row of the pop-up's table: the term, then what it means |
| a line that begins `## ` | a small heading |
| `<br>` | a new line inside a row |
| `<a href="#/help/word">Help</a>` | a link. Change the words between; leave the rest |

## Steps: to change Help

1. Open `app\ui\help.txt` in Notepad, as above.
2. Find the words with Ctrl+F and change them.
3. Save, and press F5 on the Help page.

Each section of Help is two entries, in the order the page shows them:

```
[help.places.heading]
Where things are kept

[help.places.text]
Every project has two places. Neither is inside the other.
...
```

The middle part of the name (`places`) is the section's address: links such as *See The site* go to `#/help/site`. Do not change it. To move a section, move both of its entries together. `[help.heading]` and `[help.sub-heading]` are the top of the page.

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

A blank line starts a new block. A line in a list or table that begins with none of these carries the line above it on.

## What is in neither file

| Not in the files | Why |
|---|---|
| The **Now** line, the small print under the buttons, the lines that give counts, messages and warnings | Qualcite puts them together from numbers and from how the project stands |
| The names of the boxes you type in, and the headings of the columns of tables | They are in the program |
| The names of the eight parts of the run (*the model*, *mishearings*, ... *site*) | They are the run's own names, used in its record and its report as well as on the bar. What each part does, and its button, are in the file (`step4.part...`) |
| Some boxes that ask *OK* or *Cancel* | Most are put together from counts |
| Gatehouse's own page | Gatehouse is a separate program and shares no file with Qualcite |
| The site Qualcite builds | Its title, introduction, Ethics page and About page are yours to write on the Workflow page: step 4, the *site* segment, *The words on the site, and its folder* |
| The pages that say *Qualcite is not open in this window* and *This site is not open in this window* | They are in the program |

## Three things to know

- **A renamed heading or button is still named elsewhere.** Other pop-ups say things like *click Sort the inbox*; so do Help, some sentences Qualcite puts together, and the how-to notes in `docs`. Search `wording.txt` and `help.txt` for the old words and change them there too. The sentences in the program, and the notes, will still use the old name.
- **Your changes are in this Qualcite folder only.** A newer version comes with its own `wording.txt` and `help.txt`. An update made from the Projects page (`docs/HOWTO-update.md`) puts the new files in, keeps yours as you left them in a dated folder in `updates`, and tells you where. A release unzipped by hand goes to a new folder (`docs/HOWTO-setup.md`). Either way, make your changes again in the new files. Do not copy an old file over a new one: the new one may hold names the old one lacks, and each would show on the page as a name in square brackets.
- **If your Qualcite folder is a copy of the GitHub repository kept with git,** and not a release, git counts each edit as a change of yours: commit it before you next update the folder. Until you do, *Check latest version* changes nothing and says so.

## When it goes wrong

| What you see | What it means, and what to do |
|---|---|
| A name in square brackets on the page, such as `[step1.heading]` | That name is not in the file: it was deleted or changed. Put it back as the page shows it, on a line of its own, with its words under it. Nothing else on the page is affected |
| A red line at the foot of the window that begins `wording.txt:` or `help.txt:` | It says what is wrong, with the line number: a name that is in the file twice (the first is used), a name with no words under it, or words before the first name |
| The page has not changed after F5 | The file was not saved, or it is the copy in another Qualcite folder. Check which folder the Desktop shortcut starts: right-click it and choose *Properties* |
| Part of a pop-up has become a table, or lost one | A line with ` \| ` in it is a row of a table. Take the bar out of a sentence, or put it back in a row |
| A number or a name is missing from a sentence | A word in curly brackets, such as `{n}`, was deleted or misspelled. Put it back as it was |
| A link in Help goes nowhere | The middle part of a section's name, or the part in curly brackets after a small heading, was changed. Put it back |
| You want the file as it came | Take `app\ui\wording.txt` (or `help.txt`) from the release zip and put it in place of yours. Every change you made to it is then gone |

## Where to read more

- The notes at the top of `wording.txt` and of `help.txt`.
- Help inside Qualcite, *Changing the words on the pages*.
- `docs/HOWTO-workflow-page.md`: the Workflow page in the words it comes with.
