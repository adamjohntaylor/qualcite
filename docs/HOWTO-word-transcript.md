# How to bring in an interview that has no Zoom transcript

For `tools\word_to_vtt.py` as it stands at 2.9.33; the part on the numbers of the *Zoom files* step at 2.9.34. Written 2026-12-13, after the first real
study turned up interviews of both kinds below.

## What the tool does, in one paragraph

Qualcite reads Zoom `.vtt` transcripts only. `tools\word_to_vtt.py` is a tool beside
Qualcite that gets an interview with no Zoom transcript to the point where Qualcite can
read it. It does two jobs:

| Job | Command | What it reads | What it writes |
|---|---|---|---|
| **A. Make an audio file** for each video that has no transcript, small enough for Word's Transcribe | `--audio "the project folder"` | videos in the store's `recordings` folder | an `.mp3` in the store's `audio` folder |
| **B. Turn a Word transcript into a `.vtt`** in Zoom's shape | `--all "the project folder"` (every one, speakers already renamed in Word), or `"the Word file" --speaker ...` (one) | `.docx` files in the store's `raw` folder | a `.vtt` beside each |

Between the two, you transcribe the audio in Word yourself. The tool does not transcribe.

The three commands, at a glance (each is explained below; `--help` prints this list too):

    py -3 -B tools\word_to_vtt.py --audio "the project folder"
    py -3 -B tools\word_to_vtt.py --all "the project folder"
    py -3 -B tools\word_to_vtt.py "the Word file" --speaker "Speaker 1=Real Name" --speaker "Speaker 2=Real Name"

The usual order for a video with no transcript: `--audio`, transcribe in Word and rename
the speakers there, `--all`, then steps 2 to 4 in Qualcite.

It is **not part of Qualcite**: no button starts it, and you run it in PowerShell. It runs
on your computer only, shows no file to anyone, never changes a video or a Word file, and
never replaces a file that is already there.

## When you need it

- **A recording has no transcript at all.** Do job A, transcribe in Word, then job B.
- **You already have a Word transcript** (and its audio or video). Do job B only.

The signs: an interview you know you have is missing from the list of interviews; a
recording never plays on the site; or `tools\recordings_check.py` lists recordings that
go with no transcript. Qualcite itself gives no warning: a Word file in `raw`, or a video
with no transcript, is simply not used.

## Before you start (once)

Job A needs the program **ffmpeg**. Job B does not.

1. Open PowerShell: press the Windows key, type `powershell`, press Enter.
2. Run `winget install Gyan.FFmpeg` and answer `Y` if asked.
3. Close PowerShell and open it again. `ffmpeg -version` should now print a version.

(Installed on the university laptop on 2026-12-13.)

## Job A: an audio file for each video that has no transcript

1. Close Qualcite.
2. In PowerShell:

       cd C:\Users\attaylo\Utilities\Qualcite
       py -3 -B tools\word_to_vtt.py --audio "the project folder"

3. For each video it finds, it shows the file name and asks. Type one letter and press
   Enter: `y` (make it), `n` (skip it), `a` (make this and all the rest), `q` (stop).
   Each takes a minute or two, longer if OneDrive has to bring the video down first.
4. It says `made:` or `NOT made:` for each, and ends with a block of counts.

What it does and does not do:

- It offers only a video in `recordings` that goes with no `.vtt` in `raw` (by the start of
  the file name, as the site matches them) and has no audio file yet. Run it as often as
  you like: nothing is made twice.
- The `.mp3` is named as its video is, without Zoom's size label (such as `_1920x1080`).
- Where Zoom kept several videos of one meeting, one audio file is made for the meeting.
- About 43 MB for an hour of interview.
- Add `--yes` after the project folder to make them all without being asked.

## In between: transcribe in Word

1. In Word, *Home > Dictate > Transcribe > Upload audio*, and choose the `.mp3`.
2. **Rename the speakers in Word** (the pencil beside a speaker's label, *Change all*), so
   that each label is the person's real name. Type a participant's name exactly as it
   appears in their other transcripts. This saves naming them again in job B.
3. Save the transcript in the store's `raw` folder as a `.docx`, **under the same name as
   the `.mp3`**. The name is what ties the transcript to its recording.

Two things to know: Word sends the audio to Microsoft and keeps a copy in the
*Transcribed Files* folder of your OneDrive (check that your ethics approval allows it,
and delete that copy once the transcript is saved); and Word limits how much can be
uploaded each month.

## Job B: a Word transcript to a `.vtt`

The layout it understands is the one Word's Transcribe writes: a paragraph holding a time
and a speaker's label and nothing else, then one or more paragraphs of what was said.

    00:00:05 Speaker 1
    What was said.

Anything before the first such line (a title, the name of the audio file) is left out. A
Word transcript in any other layout is not understood, and nothing is written.

**If you renamed the speakers in Word** (each label is already the real name), convert
every Word transcript in `raw` in one go. Close Word and Qualcite, then in PowerShell:

       cd C:\Users\attaylo\Utilities\Qualcite
       py -3 -B tools\word_to_vtt.py --all "the project folder"

It goes through each `.docx` in `raw` that has no `.vtt` of its name yet, says `made:` or
`NOT made:` and why for each, and ends with counts. A file where a label is still one
Word gave by itself (such as `Speaker 2`) is not converted: rename that speaker in Word
and run it again, or convert that file by itself as below. Then go to step 5.

**One file at a time**, naming the speakers on the command line:

1. The Word file (`.docx`) is in the `raw` folder of the locked store, and its audio or
   video has the same name apart from the file type, in `audio` or `recordings`. An ending
   of `.transcript` before the file type is ignored when names are compared.
2. Close the file in Word. Close Qualcite.
3. In PowerShell:

       cd C:\Users\attaylo\Utilities\Qualcite
       py -3 -B tools\word_to_vtt.py "the full path of the Word file" --speaker "Speaker 1=Real Name" --speaker "Speaker 2=Real Name"

   Type a participant's name exactly as it appears in their other transcripts, so that
   Qualcite knows them as the same person and gives the interview their code. Where the
   labels in this file are already the names, put `--keep-names` in place of `--speaker`.
4. It prints four lines of numbers and `files written 1`. The `.vtt` is beside the Word file.
5. Start Qualcite, open the project, and follow the Now line: step 2 (*Find the names*),
   step 3 (*Build the table from my decisions*), step 4 (*Start the run*).

## If something goes wrong

| What you see | What to do |
|---|---|
| "the program ffmpeg was not found" (job A) | Install it (*Before you start*), open a new PowerShell window, and run it again. |
| "NOT made: ffmpeg could not read the sound of that video" (job A) | The video may still be coming down from OneDrive, or has no sound. Wait and run it again. |
| Job A finds nothing, but you expected a video | The video's name begins as some transcript's does, so it counts as having one; or it already has an audio file. `tools\recordings_check.py` shows what goes with what. |
| "These labels need a name", then a list (job B) | Add a `--speaker "label=Real Name"` for each label listed and run it again. Nothing is written until every label has a name. To see a file's labels, run it once with no `--speaker`. |
| "NOT made: these labels are not names" (job B, `--all`) | A speaker in that file still has a label Word gave by itself. Rename the speaker in Word and run `--all` again, or convert that file alone with `--speaker`. |
| "No turn was found" (job B) | The file is not in the layout above. It cannot be converted. |
| "There is already a .vtt of that name" (job B) | Rename or move the older `.vtt` first if this one is to take its place. |
| "could not be read as a Word document" (job B) | Close the file in Word and try again. It must be `.docx`, not `.doc`. |
| After converting, *Zoom files* still shows the old number of interviews with a recording | That number counts interviews already in the project. The new transcripts are counted in `raw` at once, and become interviews when you have done steps 2 to 4; the page says how many are waiting. |
| After the run, fewer interviews have a recording than there are transcripts | A new transcript's name does not begin as its recording's does. Run `tools\recordings_check.py "the project folder"`, read *Transcripts with no recording*, and rename the `.vtt` (and its `.docx`) to begin as the recording does. |
| More recordings than transcripts | Not a fault by itself: Zoom may keep two videos of one meeting. `tools\recordings_check.py` shows which. |
| After step 2 in Qualcite, a speaker label is still to decide | Open the review workbook and set that speaker's row as for the others. |

## Limits

- Word gives each turn a start time to the whole second and no end time. A turn ends
  where the next begins, so a click on a turn starts the recording at that second, not at
  the exact word.
- Only the one Word layout is understood.
- Everything this tool reads and writes is identifiable. It all stays in the locked store
  and is never shown to an AI. Send a session the counts only: the lines above the counts
  show file names.

## For a session working on Qualcite

Code: `tools/word_to_vtt.py`. Job B: `paragraphs`, `heading`, `turns`, `cues`, `convert`
(`keep`: labels stand as names unless `GENERIC`), `all_main` for `--all` (standard
library). Job A: `without_transcript`, `audio_name`, `make_audio`, `audio_main`
(runs the program ffmpeg from the PATH; writes `<locked>/audio/<name>.mp3` by way of a
`.part` file). Checks: `tests/test_word_to_vtt.py` (11; an invented Word file; a stand-in
for ffmpeg). Fixed decisions 1 and 11 in `CLAUDE.md` (Zoom `.vtt` only; nothing imported
from Word) stand for what Qualcite itself reads; this tool sits beside the program.
Design: `docs/DESIGN.md` section 17. Related: `tools/recordings_check.py` (which
recordings go with which transcripts). Used on Governance on 2026-12-13 (Adam: "all done"; his counts were not sent). Offered to Adam on 2026-12-13 and not decided: a
line on the Workflow page saying that a Word file in `raw` or a video with no transcript
is not being used, and buttons for the two jobs in the *Zoom files* step.
