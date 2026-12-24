# How to bring in an interview that has no Zoom transcript

Qualcite reads Zoom `.vtt` transcripts only. An interview recorded with no transcript, or one you
hold only as a Word transcript, is not used, and Qualcite gives no warning. `tools\word_to_vtt.py`
is a tool beside Qualcite that gets such an interview to the point where Qualcite can read it. You
need it when an interview you know you have is missing from the project, when a recording never
plays on the site, or when `tools\recordings_check.py` lists recordings that go with no transcript.

The tool does two jobs. Between them you transcribe the audio in Word yourself: the tool does not
transcribe.

| Job | Command | What it reads | What it writes |
|---|---|---|---|
| **A. Make an audio file** for each video that has no transcript, small enough for Word's Transcribe | `--audio "the project folder"` | videos in the locked store's `recordings` folder | an `.mp3` in the store's `audio` folder |
| **B. Turn a Word transcript into a `.vtt`** in the shape of a Zoom transcript | `--all "the project folder"` (every one, speakers already renamed in Word), or `"the Word file" --speaker ...` (one file) | `.docx` files in the store's `raw` folder | a `.vtt` beside each |

- **A recording has no transcript at all:** do job A, transcribe in Word, then job B.
- **You already have a Word transcript** and its audio or video: do job B only.

The three commands, at a glance (`--help` prints them too):

    py -3 -B tools\word_to_vtt.py --audio "the project folder"
    py -3 -B tools\word_to_vtt.py --all "the project folder"
    py -3 -B tools\word_to_vtt.py "the Word file" --speaker "Speaker 1=Real Name" --speaker "Speaker 2=Real Name"

The tool is not part of Qualcite: no button starts it, and you run it in PowerShell. It runs on your
computer only and connects to nothing. It never changes or removes a video or a Word file, and
never replaces a file that is already there.

## What you need before you start

- The project set up in Qualcite, with its locked store on this computer.
- The video or audio in the locked store's `recordings` or `audio` folder.
- For job A: the program **ffmpeg**. `Setup.cmd` installs it. To check, open PowerShell and run
  `ffmpeg -version`. If no version is printed:
  1. Run `winget install Gyan.FFmpeg` and answer `Y` if asked.
  2. Close PowerShell and open it again. `ffmpeg -version` should now print a version.
- For the transcribing: Microsoft Word with *Transcribe*. Word sends the audio to Microsoft to be
  transcribed, and keeps a copy in the *Transcribed Files* folder of your OneDrive. **Check that
  your ethics approval allows this before you upload a recording.** Word also limits how much can be
  uploaded each month.
- Qualcite closed while the tool runs.

To open PowerShell in the right place: press the Windows key, type `powershell`, press Enter, then
go to the Qualcite folder, the one that holds `Qualcite.cmd`:

    cd "the Qualcite folder"

## Job A: an audio file for each video that has no transcript

1. Close Qualcite.
2. In PowerShell, in the Qualcite folder:

       py -3 -B tools\word_to_vtt.py --audio "the project folder"

3. For each video it finds, it shows the file name and asks. Type one letter and press Enter:
   `y` (make it), `n` (skip it), `a` (make this one and all the rest), `q` (stop). Each takes a
   minute or two, longer if OneDrive has to bring the video down first.

**What you should see:** `made:` or `NOT made:` for each video, then a block headed `COUNTS (numbers
only)`.

What it does and does not do:

- It offers only a video in `recordings` that goes with no `.vtt` in `raw` and has no audio file
  yet. A video goes with a transcript when their file names begin the same way, which is how the
  site matches them. Run it as often as you like: nothing is made twice.
- The `.mp3` is named as its video is, without Zoom's size label (such as `_1920x1080`).
- Where Zoom kept several videos of one meeting, one audio file is made for the meeting.
- The file is about 43 MB for an hour of interview.
- Add `--yes` after the project folder to make them all without being asked.

## In between: transcribe in Word

1. In Word, choose *Home > Dictate > Transcribe > Upload audio*, and choose the `.mp3`.
2. **Rename the speakers in Word** (the pencil beside a speaker's label, *Change all*), so that each
   label is the person's real name. Type a participant's name exactly as it appears in their other
   transcripts, so that Qualcite knows them as the same person. This saves naming them again in
   job B.
3. Save the transcript in the locked store's `raw` folder as a `.docx`, **under the same name as the
   `.mp3`**. The name is what ties the transcript to its recording.
4. Delete Word's copy of the audio from the *Transcribed Files* folder of your OneDrive once the
   transcript is saved.

## Job B: a Word transcript to a `.vtt`

The layout the tool understands is the one Word's Transcribe writes: a paragraph that holds a time
and a speaker's label and nothing else, then one or more paragraphs of what was said.

    00:00:05 Speaker 1
    What was said.

Anything before the first such line (a title, the name of the audio file) is left out. A Word
transcript in any other layout is not understood, and nothing is written.

### Every Word transcript in one go

Use this if you renamed the speakers in Word, so that each label is already a real name.

1. Close Word and Qualcite.
2. In PowerShell, in the Qualcite folder:

       py -3 -B tools\word_to_vtt.py --all "the project folder"

**What you should see:** for each `.docx` in `raw` that has no `.vtt` of its name yet, `made:` with
the number of turns and speakers, or `NOT made:` and why; then the counts. A file in which a label is
still one Word gave by itself (such as `Speaker 2`) is not converted. Rename that speaker in Word and
run it again, or convert that file by itself, as below.

### One file at a time

1. Check that the Word file (`.docx`) is in the `raw` folder of the locked store, and that its audio
   or video has the same name apart from the file type, in `audio` or `recordings`. An ending of
   `.transcript` before the file type is ignored when names are compared.
2. Close the file in Word. Close Qualcite.
3. In PowerShell, in the Qualcite folder:

       py -3 -B tools\word_to_vtt.py "the full path of the Word file" --speaker "Speaker 1=Real Name" --speaker "Speaker 2=Real Name"

   Give one `--speaker` for each label in the file. Type a participant's name exactly as it appears
   in their other transcripts. Where the labels in the file are already the names, put `--keep-names`
   in place of `--speaker`. To see a file's labels, run the command once with no `--speaker`.

**What you should see:** a few lines of numbers ending in `files written 1`. The `.vtt` is beside the
Word file, under the same name.

### Then, in Qualcite

Start Qualcite, open the project and follow the **Now** line: step 2 (**Find the names**), step 3
(**Build the table from my decisions**), step 4 (**Start the run**). The new transcripts are counted
in step 1 at once. They become interviews in the project when steps 2 to 4 are done.

## Checking which recordings go with which transcripts

    py -3 -B tools\recordings_check.py "the project folder"

This reads the locked store and changes nothing. It prints counts, then three lists of file names:
recordings that go with no transcript, transcripts with more than one recording (the one the site
plays is marked `*`), and transcripts with no recording.

## If something goes wrong

| What you see | What to do |
|---|---|
| *the program ffmpeg was not found* (job A) | Install it (*What you need before you start*), open a new PowerShell window, and run the command again. |
| *NOT made: ffmpeg could not read the sound of that video* (job A) | The video may still be coming down from OneDrive, or it has no sound. Wait and run it again. |
| Job A finds nothing, but you expected a video | The video's name begins as some transcript's does, so it counts as having one; or it already has an audio file. `tools\recordings_check.py` shows what goes with what. |
| *These labels need a name*, then a list (job B, one file) | Add a `--speaker "label=Real Name"` for each label listed and run it again. Nothing is written until every label has a name. |
| *NOT made: these labels are not names* (job B, `--all`) | A speaker in that file still has a label Word gave by itself. Rename the speaker in Word and run `--all` again, or convert that file alone with `--speaker`. |
| *No turn was found*, or *NOT made: no paragraph is a time and a speaker's label alone* (job B) | The file is not in the layout above. It cannot be converted. |
| *There is already a .vtt of that name* (job B) | Rename or move the older `.vtt` first if this one is to take its place. |
| *could not be read as a Word document* (job B) | Close the file in Word and try again. It must be `.docx`, not `.doc`. |
| After converting, step 1, *Zoom files*, still shows the old number of interviews with a recording | That number counts interviews already in the project. The new transcripts become interviews when you have done steps 2 to 4; the page says how many are waiting. |
| After the run, fewer interviews have a recording than there are transcripts | A new transcript's name does not begin as its recording's does. Run `tools\recordings_check.py`, read *Transcripts with no recording*, and rename the `.vtt` (and its `.docx`) to begin as the recording does. |
| More recordings than transcripts | Not a fault by itself: Zoom may keep two videos of one meeting. `tools\recordings_check.py` shows which. |
| After step 2 in Qualcite, a speaker label is still to decide | Click **Open the review workbook** and set that speaker's row as for the others. |

## Limits

- Word gives each turn a start time to the whole second and no end time. A turn ends where the next
  begins, so a click on a turn starts the recording at that second, not at the exact word.
- Only the one Word layout is understood.
- Word's transcription is done by Microsoft, outside your computer. That step is yours to clear with
  your ethics approval. Nothing in Qualcite or in this tool sends a recording anywhere.
- Everything this tool reads and writes is identifiable. It all stays in the locked store and is
  never shown to an AI. The tool prints file names and speakers' labels on your screen, above the
  counts. If you ask anyone for help, send the counts only.

## Where to read more

- Help inside Qualcite, under *An interview with no Zoom transcript*.
- `py -3 -B tools\word_to_vtt.py --help`: the three commands.
- `docs/HOWTO-setup.md`: setting a computer up, including ffmpeg.
- `docs/HOWTO-workflow-page.md`: steps 1 to 4.
- `docs/DESIGN.md`: what Qualcite reads, and the locked store.
