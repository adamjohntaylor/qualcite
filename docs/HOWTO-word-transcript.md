# How to bring in an interview that has a Word transcript and no Zoom file

Since 2.9.29. Written 2026-12-13, after the first real study turned up one such interview.

## When you need this

Qualcite reads Zoom `.vtt` transcripts only. A Word transcript in the `raw` folder of the
locked store is read by nothing: the interview does not appear in the project, and its
audio or video is attached to nothing. Qualcite does not warn you (as of 2.9.29).

The sign that this has happened: an interview you know you have is missing from the list
of interviews, or a recording in `audio` or `recordings` never plays on the site.

## What the converter does

`tools\word_to_vtt.py` reads one Word file and writes a `.vtt` in Zoom's shape beside it.
After that, Qualcite treats the interview like any other.

- It is **not part of Qualcite**. No button starts it. You run it yourself in PowerShell.
- It runs on your computer only and shows the file to no one.
- It never changes or removes the Word file, and never replaces a `.vtt` that is there.

## The layout it understands

The layout Word's own *Transcribe* writes: a paragraph holding a time and a speaker's
label and nothing else, then one or more paragraphs of what was said.

    00:00:05 Speaker 1
    What was said.

Anything before the first such line (a title, the name of the audio file) is left out.
A Word transcript in any other layout is not understood, and nothing is written.

## Steps

1. Put the Word file (`.docx`) in the `raw` folder of the project's locked store.
2. Give the audio or video the same name as the Word file, apart from the file type, and
   put it in `audio` (sound only) or `recordings` (video). An ending of `.transcript`
   before the file type is ignored when the names are compared.
3. Close the Word file in Word. Close Qualcite.
4. Open PowerShell and go to the Qualcite folder:

       cd C:\Users\attaylo\Utilities\Qualcite

5. Run the converter, with the real name of each speaker:

       py -3 -B tools\word_to_vtt.py "the full path of the Word file" --speaker "Speaker 1=Real Name" --speaker "Speaker 2=Real Name"

   Type a participant's name exactly as it appears in their other transcripts, so that
   Qualcite knows them as the same person and gives the interview their code.
6. It prints four lines of numbers and `files written 1`. The `.vtt` is now beside the
   Word file.
7. Start Qualcite, open the project, and follow the Now line: step 1 (*Find the names*),
   step 2 (*Build the table from my decisions*), step 3 (*Start the run*).

## If something goes wrong

| What you see | What to do |
|---|---|
| "These labels need a name", then a list | Add a `--speaker "label=Real Name"` for each label listed and run it again. Nothing is written until every label has a name. To see the labels of a file, run it once with no `--speaker` at all. |
| "No turn was found" | The file is not in the layout above. It cannot be converted. |
| "There is already a .vtt of that name" | Rename or move the older `.vtt` first if this one is to take its place. |
| "could not be read as a Word document" | Close the file in Word and try again. It must be `.docx`, not `.doc`. |
| After step 1, a speaker label is still to decide | Open the review workbook and set that speaker's row as for the others. |

## Limits

- Word gives each turn a start time to the whole second and no end time. A turn ends
  where the next begins, so a click on a turn starts the recording at that second, not at
  the exact word.
- The `.vtt` holds real names. It stays in `raw` in the locked store and is never shown
  to an AI.

## For a session working on Qualcite

Code: `tools/word_to_vtt.py` (standard library; `paragraphs`, `heading`, `turns`, `cues`,
`convert`). Checks: `tests/test_word_to_vtt.py`, on an invented Word file. Fixed decisions
1 and 11 in `CLAUDE.md` (Zoom `.vtt` only; nothing imported from Word) stand for what
Qualcite itself reads; this tool sits beside the program. Offered to Adam on 2026-12-13
and not yet decided: a line on the Workflow page saying that a Word file in `raw` is being
ignored, and a Convert button in the *Zoom files* step.
