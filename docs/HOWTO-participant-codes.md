# How to change participants' codes: the `codes` command

Qualcite knows each participant by a code, such as `P5` or `SL3`: the code of the participant's
group and a number. The code replaces the person's real name in the anonymised text, and it names
the interview's files. Qualcite gives the codes itself, and a code once given is never changed by
building the table. The `codes` command is for the few cases where the codes in the table need to be
brought into line: a name stands where a code should, a code does not match its participant's
group, or a table was made by a version before 2.9.11, when participants had pseudonyms. There is no
button for it. You run it in PowerShell.

## What a code is, and where it comes from

The code is kept in the **Participants** sheet of the Anonymisation Table, in the column headed
*Pseudonym (first name)*. (The column keeps its older heading.) Whatever stands in that column is
what Qualcite writes in place of the person's real name.

Qualcite gives a code when you build the table (step 3, **Build the table from my decisions**), but
only to a participant for whom nothing was typed in *Pseudonym or code* on the Speakers sheet of the
review workbook. Anything typed there, a name for instance, is used exactly as it stands.

The number is the highest already used in that group plus one, in the order of the interviews. In a
project with no groups the code is `P` and a number.

## When you need the command

| What you see | Why |
|---|---|
| An interview named in two parts, such as `O_P14` | The row's Group and its code disagree. |
| A name among the codes in the Participants sheet, or an interview named with a group and a name, such as `SL_Dana` | Something was typed in *Pseudonym or code* on the Speakers sheet, so no code was given. |
| You have moved a participant to another group and want the code to follow | Building the table never changes a code. |
| A table made before version 2.9.11, with a pseudonym for every participant | Codes replaced pseudonyms at that version. |

## What the command does

- A participant with a **name or pseudonym** in the column, and not a code, is given the next code
  of their group.
- A participant whose **code does not belong to their group** (the row's Group says `O` but the
  code is `P14`) is given the next code of the group the row names.
- Rows of the Participants sheet that share a name or code are one participant. The new code is
  written on **every row** of that participant, and it replaces the old name or code **wherever it
  stood as a substitution** on the other sheets.
- A participant whose code already fits their group is left alone.
- The table is backed up first, into the `backups` folder of the locked store. Nothing else in the
  table is changed, except that each sheet is put in alphabetical order, as at every build.

"The next code" is the highest number in use in that group plus one. A participant moved into group
`O` becomes, say, `O6`, not `O1`.

**It changes every participant who does not fit the rule, not only the one you have in mind.**

## What you need before you start

- The project's locked store on this computer, with its Anonymisation Table.
- The participant groups of the project set on the Settings page (card *Participant groups*), if the
  project has groups.
- Excel closed, and Qualcite closed.
- To know how many participants you expect to change.

## Steps

1. If you are moving a participant to another group: in Qualcite, open step 3 and click **Open the
   table**. On the Participants sheet, set the **Group** cell on **every row** of that participant.
   Leave the code as it is. Save.
2. Close Excel. Close Qualcite.
3. Open PowerShell: press the Windows key, type `powershell`, press Enter.
4. Go to the Qualcite folder, the one that holds `Qualcite.cmd`:

       cd "the Qualcite folder"

5. Run the command, with your project folder:

       py -3 -B app\qualcite.py codes "the project folder"

6. Read the line of counts it prints (below) and check that the number of participants given a code
   is the number you expected.
7. Start Qualcite, open the project, open step 4, **Build the project**, and click **Start the
   run**. The run rewrites the anonymised copies and the site with the new codes, and renames the
   files. Coding already done on an interview is kept when its name changes.

## What you should see

One line that begins `[ok] codes:` and holds counts only, no names:

| Count | Meaning |
|---|---|
| participants given a code | How many participants changed. |
| rows of the Participants sheet given a code | How many rows that was. |
| participants with more than one row | Participants with several interviews. |
| participants whose rows have different groups | For these, the group of the earliest interview was used. |
| participants who had a code already | Left alone. |
| participants with no group, left as they are | In a project with groups, a participant with no Group on any row is not given a code. |
| substitutions on other sheets changed to the code | Rows elsewhere that held the old name or code. |

## To undo it

    py -3 -B app\qualcite.py codes-undo "the project folder"

This puts back the newest backup of the table in which no participant has a code yet. It first keeps
a copy of the table as it was, named `.before-undo-<date>`, in the locked store's `backups` folder.

It is for going back from the change-over from pseudonyms to codes, straight away, before a build or
a run. Anything put into the table after that backup was made is not in it.

**It does not undo a later `codes`** run on a table that already had codes (moving a participant to
another group, say). To go back from that, close Excel and Qualcite, and copy the backup that
`codes` made, the newest in the locked store's `backups` folder, over the table yourself.

## If something goes wrong

| What you see | What to do |
|---|---|
| The count of participants given a code is higher than you expected | Other participants did not fit the rule either. Put the backup back (above), open the Participants sheet and look at the Group and the code on each row. |
| *participants whose rows have different groups* is not 0 | Set the same Group on every row of each participant, and run the command again. |
| *participants with no group, left as they are* is not 0 | Give those participants a Group on the Participants sheet, and run the command again. |
| *There is no Anonymisation Table yet.* | Build the table first (steps 2 and 3). |
| *There is no backup of the table from before the participants were given codes.* (`codes-undo`) | Every backup already has codes. Copy the backup you want over the table by hand. |
| An error that the table cannot be saved or opened | The table is open in Excel. Close Excel and run the command again. |
| The site still shows the old code | Start the run (step 4). The command changes the table only. |

## What to know

- Pseudonyms for a paper: keep your own list of codes and pseudonyms outside Qualcite. The codes are
  what Qualcite writes.
- A code is not a name, but a code with what a participant says may still identify them to someone
  who knows the setting.
- The Anonymisation Table holds real names. It stays in the locked store and is never shown to an
  AI. The command prints counts only.

## Where to read more

- `docs/HOWTO-corpus-names.md`: the real name shown beside each code on the site's Corpus page.
- `docs/HOWTO-workflow-page.md`: steps 2, 3 and 4.
- `docs/DESIGN.md`: participant codes, groups and the Anonymisation Table.
- `app/pipeline/README.md`: for a technical reader, the script that keeps the table.
- Help inside Qualcite, under *Changing a participant's code*.
