# How to change participants' codes: the `codes` command

For Qualcite 2.9.35. Written 2026-12-13, after the first real study needed it twice.

## What a code is, and where it comes from

Each participant is known by a code: the code of their group and a number, such as `P5` or
`SL3`. It is kept in the Participants sheet of the Anonymisation Table, in the column headed
*Pseudonym (first name)*. Whatever stands in that column is what Qualcite writes into the
anonymised text in place of the person's real name, and it names the interview's files.

Qualcite gives a code when you build the table (step 3), but **only to a participant for whom
nothing was typed** in *Pseudonym or code* on the Speakers sheet of the review workbook.
Anything typed there, a name for instance, is used exactly as it stands. A code, once given,
is never changed by a build.

## What the `codes` command does

It brings the Participants sheet into line with that rule, in one go:

- A participant with a **name or pseudonym** in the column, and not a code, is given the next
  code of their group.
- A participant whose **code does not belong to their group** (the row's Group says `O` but
  the code is `P14`) is given the next code of the group the row names.
- The new code is written on **every row** of that participant, and replaces the old name or
  code **wherever it stood as a substitution** on the other sheets.
- A participant whose code already fits their group is left alone.
- The table is backed up first. Nothing else in it is changed, but for each sheet being put in
  alphabetical order, as at every build.

"The next code" is the highest number already used in that group plus one. A number is never
given twice, so a participant moved into group `O` becomes, say, `O6`, not `O1`.

## When you need it

| What you see | Why |
|---|---|
| An interview named with two parts, such as `O_P14` | The row's Group and its code disagree. |
| A name among the codes in the Participants sheet, or an interview named `SL_` and a name | Something was typed in *Pseudonym or code* on the Speakers sheet, so no code was given. |
| You have moved a participant to another group and want the code to follow | A build never changes a code. |

## Steps

1. If you are moving a participant to another group: open the table (step 3, **Open the
   table**), go to the Participants sheet, and set the **Group** cell on **every row** of that
   participant. Leave the code as it is. Save.
2. Close Excel. Close Qualcite.
3. Open PowerShell: press the Windows key, type `powershell`, press Enter.
4. Go to the Qualcite folder:

       cd C:\Users\attaylo\Utilities\Qualcite

5. Run the command, with your project folder:

       py -3 -B app\qualcite.py codes "the project folder"

6. It prints a few lines of counts, numbers only. **participants given a code** is how many
   changed. Check it is the number you expected.
7. Start Qualcite, open the project, open **step 4** and click **Start the run**. The run
   rewrites the anonymised copies and the site with the new codes, and renames the files.

## To undo it

    py -3 -B app\qualcite.py codes-undo "the project folder"

puts back the newest backup of the table made before any participant had a code, and keeps a
copy of the table as it was (`.before-undo-...` in the locked store's `backups` folder). It is
for going back from the change-over from pseudonyms to codes, straight away, before a build or a
run: anything put into the table after that backup is not in it. **It does not undo a later
`codes`** run on a table that already had codes (moving a participant to another group, say).
To go back from that, close Excel and copy the backup `codes` made, the newest in `backups`,
over the table yourself.

## What to know

- **It changes every participant who does not fit the rule, not only the one you have in
  mind.** If the count is higher than you expected, put the backup back (above) and look at the sheet.
- Where rows that share a name or code give different groups, the group of the earliest
  interview is used. Set the Group on every row first.
- A project with no groups uses `P` and a number.
- In a project with groups, a participant with no Group on any row is left as they are, and counted.
- Pseudonyms for a paper: keep your own list of codes and pseudonyms outside Qualcite.
- Coding already done on an interview is kept when its name changes.

## For a session working on Qualcite

Code: `cmd_codes` (with `--undo` for `codes-undo`) in `app/pipeline/anon_table.py` (`CODE_OF`,
`next_participant_code`, `participant_codes_used`); `Prepare.codes` in `app/model.py`; the
commands `codes` and `codes-undo` in `app/qualcite.py`. Checks: `tests/test_codes.py`
(4, including a participant moved to another group). Design: `docs/DESIGN.md` section 16,
"Participant codes". On a real project it prints counts only. There is no button for it.
