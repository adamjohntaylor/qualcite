#!/usr/bin/env python3
"""word_to_vtt.py - for an interview with no Zoom transcript: makes an audio file for Word to transcribe, and turns the Word transcript into a .vtt file that Qualcite can read.

A tool beside Qualcite: nothing in the program calls it, and no page starts it. You run
it in PowerShell, in the Qualcite folder. How to use it, step by step:
docs/HOWTO-word-transcript.md (and Help, "An interview with no Zoom transcript").

THE THREE COMMANDS (as of 2.9.33)

  A. An audio file for each video that has no transcript (since 2.9.31):

    py -3 -B tools\\word_to_vtt.py --audio "the project folder"

  B. Every Word transcript in the store's 'raw' folder to a .vtt, where the speakers
     were renamed in Word (since 2.9.32):

    py -3 -B tools\\word_to_vtt.py --all "the project folder"

  B, one file, naming the speakers here (since 2.9.29):

    py -3 -B tools\\word_to_vtt.py "the Word file" --speaker "Speaker 1=Real Name" --speaker "Speaker 2=Real Name"

Between A and B you transcribe the audio in Word yourself. The tool does not transcribe.

JOB A: --audio

Finds each video in the locked store's 'recordings' folder that goes with no transcript
(by the start of its file name, as the site matches them) and has no audio file yet, and
offers, one at a time (y = yes, n = no, a = yes to all, q = stop), to make an .mp3 of its
sound in the store's 'audio' folder: small enough for Word's Transcribe, which refuses a
large video. The video is read only. The .mp3 has the video's name without Zoom's size
label, so the Word transcript made from it, saved under the same name in 'raw', is
matched to the recording. Several videos of one meeting get one audio file. Add --yes to
make them all without being asked. Needs the program ffmpeg (once, in PowerShell:
winget install Gyan.FFmpeg, then a new PowerShell window).

JOB B: a Word transcript to a .vtt in the shape of a Zoom transcript

The Word file is read as a list of paragraphs. A paragraph that is a time and a speaker's
label and nothing else (00:00:05 Speaker 1, or 1:02:03 Speaker 2) starts a turn; the
paragraphs after it, up to the next such line, are what was said. Whatever stands before
the first such line (a title, the name of the audio file) is left out. This is the layout
Word's own Transcribe writes; no other layout is understood.

Qualcite knows a participant by the name in the transcript, so each speaker's label must
end as a real name, written as it is in that person's other transcripts:

  --all "project"   every .docx in 'raw' that has no .vtt of its name; each label stands
                    as the speaker's name. A label Word gives by itself (Speaker 1,
                    Unknown) is not a name: that file is left, and the tool says so.
  --speaker "label=Real Name"   for one file: the real name of one label; once for each.
                    Run it with none to be shown the labels.
  --keep-names      for one file: each label that is already a name stands as it is;
                    may be used with --speaker for a label that is not.

The .vtt is written beside the Word file, with the same name and '.vtt' in place of
'.docx'. A turn ends where the next begins (Word gives a start only, to the second);
turns that begin in the same second share it out in order.

WHAT IT NEVER DOES

It never changes or removes a video or a Word file, never replaces a file that is there,
and writes nothing until every speaker of a file has a name. A conversion that fails
leaves nothing behind.

RUN IT ON YOUR OWN COMPUTER. Everything it reads and writes is identifiable and stays in
the locked store. It shows file names and speakers' labels on your screen, and ends with
counts that hold neither: send a session the counts only.

Standard library only (ffmpeg is a program, run for job A, not a package).
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
HEAD = re.compile(r"^\s*(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\s+(\S.*?)\s*$")


def paragraphs(path):
    """The text of each paragraph of a .docx, in order."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    out = []
    for p in root.iter(W + "p"):
        parts = []
        for e in p.iter():
            if e.tag == W + "t":
                parts.append(e.text or "")
            elif e.tag in (W + "tab", W + "br", W + "cr"):
                parts.append(" ")
        out.append(re.sub(r"\s+", " ", "".join(parts)).strip())
    return out


def heading(text):
    """(seconds, label) where a paragraph is a time and a speaker's label alone, else None.
    A label is short and does not end as a sentence does, so that speech which happens to
    begin with a time is not taken for one."""
    m = HEAD.match(text)
    if not m:
        return None
    label = m.group(4)
    if len(label.split()) > 6 or len(label) > 60 or label[-1] in ".?!,;":
        return None
    return int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3)), label


def turns(paras):
    """[(seconds, label, text)] and the number of paragraphs left out before the first turn."""
    out, before, cur = [], 0, None
    for t in paras:
        h = heading(t)
        if h:
            if cur:
                out.append(cur)
            cur = [h[0], h[1], []]
        elif cur is None:
            before += 1 if t else 0
        elif t:
            cur[2].append(t)
    if cur:
        out.append(cur)
    return [(s, l, " ".join(x)) for s, l, x in out], before


def stamp(t):
    ms = int(round(t * 1000))
    return "%02d:%02d:%02d.%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def cues(rows):
    """Start and end for each turn: turns that begin in the same second share it out in
    order, and each ends where the next begins (the last, five seconds on)."""
    starts, i = [], 0
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j][0] == rows[i][0]:
            j += 1
        starts += [rows[i][0] + k / float(j - i) for k in range(j - i)]
        i = j
    for k in range(1, len(starts)):                       # a time that goes backwards: keep the order
        if starts[k] <= starts[k - 1]:
            starts[k] = starts[k - 1] + 0.001
    return [(starts[k], starts[k + 1] if k + 1 < len(starts) else starts[k] + 5.0, rows[k][1], rows[k][2])
            for k in range(len(rows))]


def write(path, made):
    out = ["WEBVTT", ""]
    for n, (a, b, who, text) in enumerate(made, 1):
        out += [str(n), "%s --> %s" % (stamp(a), stamp(b)), "%s: %s" % (who, text), ""]
    with open(path, "x", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))


GENERIC = re.compile(r"^(speaker|unknown|guest|participant|interviewer|interviewee)?\s*\d*$", re.I)


def convert(docx, names, out=None, keep=False):
    """Returns (counts, labels still without a name, the path written or None). With keep,
    a label that is not in names stands as the speaker's name (the speakers were renamed
    in Word), unless it is a label Word gives by itself (Speaker 1) or holds a colon."""
    rows, before = turns(paragraphs(docx))
    rows = [r for r in rows if r[2]]
    labels = []
    for _s, l, _t in rows:
        if l not in labels:
            labels.append(l)
    if keep:
        names = dict({l: l for l in labels if not GENERIC.match(l) and ":" not in l}, **names)
    counts = {"turns": len(rows), "speakers": len(labels), "paragraphs before the first turn (left out)": before,
              "seconds from the first turn to the last": (rows[-1][0] - rows[0][0]) if rows else 0}
    missing = [l for l in labels if l not in names]
    if not rows or missing:
        return counts, missing, None
    out = out or os.path.splitext(docx)[0] + ".vtt"
    write(out, cues([(s, names[l], t) for s, l, t in rows]))
    return counts, [], out


# ---- the second use: an audio file for each video that has no transcript ----------------

SIZE = re.compile(r"[_-]\d{3,4}x\d{3,4}$")       # Zoom's size label, as media.name_key drops it
BITRATE = "96k"                                 # ample for speech: about 43 MB an hour


def _app():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for d in (os.path.join(root, "app"), os.path.join(root, "app", "pipeline")):
        if d not in sys.path:
            sys.path.insert(0, d)
    import media
    import model
    return media, model


def without_transcript(locked):
    """([video names, one for each recording with no transcript and no audio yet], counts).
    Where Zoom kept several videos of one meeting, the first by name stands for them."""
    media, _model = _app()
    goes = lambda a, b: bool(a and b and (a == b or a.startswith(b) or b.startswith(a)))
    raw = os.path.join(locked, "raw")
    keys = [media.name_key(f) for f in (os.listdir(raw) if os.path.isdir(raw) else []) if f.lower().endswith(".vtt")]
    recs = media.recordings_in(locked)
    audio = [media.name_key(f.split("/", 1)[1]) for f in recs if media.kind_of(f) == "audio"]
    todo, seen = [], []
    counts = {"videos": 0, "videos with no transcript": 0, "of those, with an audio file already": 0,
              "of those, further videos of a meeting already listed": 0}
    for f in recs:
        if media.kind_of(f) != "video":
            continue
        counts["videos"] += 1
        name = f.split("/", 1)[1]
        k = media.name_key(name)
        if any(goes(k, v) for v in keys):
            continue
        counts["videos with no transcript"] += 1
        if any(goes(k, a) for a in audio):
            counts["of those, with an audio file already"] += 1
        elif any(goes(k, s) for s in seen):
            counts["of those, further videos of a meeting already listed"] += 1
        else:
            todo.append(name)
            seen.append(k)
    return todo, counts


def audio_name(video):
    return SIZE.sub("", os.path.splitext(video)[0]) + ".mp3"


def make_audio(src, dst, ffmpeg):
    """The sound of one video as an .mp3. Written under another name first, so that a
    conversion that fails or is stopped leaves no half-made file where a whole one belongs.
    Never replaces a file. Returns '' or why not."""
    if os.path.exists(dst):
        return "there is already a file of that name"
    part = dst + ".part"
    try:
        r = subprocess.run(list(ffmpeg) + ["-y", "-loglevel", "error", "-i", src, "-vn", "-b:a", BITRATE, "-f", "mp3", part],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except OSError as err:
        return "ffmpeg could not be started (%s)" % err.__class__.__name__
    if r.returncode != 0 or not os.path.isfile(part) or not os.path.getsize(part):
        if os.path.exists(part):
            os.remove(part)
        return "ffmpeg could not read the sound of that video"
    os.rename(part, dst)
    return ""


def audio_main(project, yes=False, ffmpeg=None, ask=input, machine=None):
    _media, model = _app()
    try:
        pr = model.Project(os.path.abspath(project.strip().strip('"')))
        prep = model.Prepare(pr, model.Machine(machine) if machine else None)
    except (model.ModelError, OSError, ValueError) as e:
        print("Stopped: %s" % e)
        return 1
    todo, counts = without_transcript(prep.locked)
    made = failed = skipped = 0
    if todo and ffmpeg is None:
        found = shutil.which("ffmpeg")
        if not found:
            print("%d video(s) have no transcript and no audio file, but the program ffmpeg was not found." % len(todo))
            print("Install it once, in PowerShell:   winget install Gyan.FFmpeg")
            print("Then close PowerShell, open it again, and run this again. Nothing was written.")
            return 2
        ffmpeg = [found]
    if todo:
        print("FILE NAMES BELOW: for your own screen. Send a session the counts at the end only.")
        print("")
    everything = yes
    for n, name in enumerate(todo, 1):
        out = audio_name(name)
        print("%d of %d: %s" % (n, len(todo), name))
        if not everything:
            a = (ask("    Make an audio file of it in the 'audio' folder? [y = yes, n = no, a = yes to all, q = stop] ")
                 or "").strip().lower()[:1]
            if a == "q":
                skipped += len(todo) - n + 1
                break
            if a == "a":
                everything = True
            elif a != "y":
                skipped += 1
                continue
        print("    working... (a minute or two; longer if OneDrive has to bring the video down)")
        why = make_audio(os.path.join(prep.locked, "recordings", name), os.path.join(prep.locked, "audio", out), ffmpeg)
        if why:
            failed += 1
            print("    NOT made: %s." % why)
        else:
            made += 1
            print("    made: audio\\%s" % out)
    print("")
    print("COUNTS (numbers only)")
    for k, v in counts.items():
        print("  %-52s %d" % (k, v))
    for k, v in (("audio files made", made), ("not made (ffmpeg could not)", failed), ("left for another time", skipped)):
        print("  %-52s %d" % (k, v))
    if made:
        print("")
        print("Next, for each audio file made: transcribe it in Word, save the transcript in the store's 'raw'")
        print("folder under the audio file's name (.docx), and convert that with this tool (see the top of this file).")
    return 0 if not failed else 3


def all_main(project, machine=None):
    """Job B for every Word transcript in the store's 'raw' folder that has no .vtt of its
    name yet, the speakers' labels standing as their names."""
    _media, model = _app()
    try:
        pr = model.Project(os.path.abspath(project.strip().strip('"')))
        prep = model.Prepare(pr, model.Machine(machine) if machine else None)
    except (model.ModelError, OSError, ValueError) as e:
        print("Stopped: %s" % e)
        return 1
    raw = os.path.join(prep.locked, "raw")
    names = sorted(os.listdir(raw)) if os.path.isdir(raw) else []
    docx = [f for f in names if f.lower().endswith(".docx") and not f.startswith("~$")]
    todo = [f for f in docx if not os.path.exists(os.path.join(raw, os.path.splitext(f)[0] + ".vtt"))]
    made = unnamed = unread = 0
    if todo:
        print("FILE NAMES AND LABELS BELOW: for your own screen. Send a session the counts at the end only.")
        print("")
    for n, f in enumerate(todo, 1):
        print("%d of %d: %s" % (n, len(todo), f))
        try:
            counts, missing, written = convert(os.path.join(raw, f), {}, None, keep=True)
        except (zipfile.BadZipFile, KeyError, ET.ParseError, OSError):
            unread += 1
            print("    NOT made: it could not be read as a Word document (is it open in Word?).")
            continue
        if not counts["turns"]:
            unread += 1
            print("    NOT made: no paragraph is a time and a speaker's label alone.")
        elif missing:
            unnamed += 1
            print("    NOT made: these labels are not names. Rename the speakers in Word, or convert this file")
            print("    by itself with --speaker \"label=Real Name\":  %s" % ";  ".join(missing))
        else:
            made += 1
            print("    made: %d turns, %d speakers" % (counts["turns"], counts["speakers"]))
    print("")
    print("COUNTS (numbers only)")
    for k, v in (("Word transcripts in raw", len(docx)), ("of those, with a .vtt already", len(docx) - len(todo)),
                 (".vtt files written", made), ("not written: a speaker's label is not a name", unnamed),
                 ("not written: not in the layout, or not readable", unread)):
        print("  %-52s %d" % (k, v))
    return 0 if not (unnamed or unread) else 3


EPILOG = """the three commands:
  --audio "the project folder"     an audio file (.mp3) for each video that has no transcript
  --all "the project folder"       every Word transcript in 'raw' to a .vtt (speakers renamed in Word)
  "the Word file" --speaker ...    one Word transcript to a .vtt, naming its speakers here

how to use it: docs/HOWTO-word-transcript.md"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], epilog=EPILOG,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    if argv is None:
        argv = sys.argv[1:]
    if "--all" in argv:
        ap.add_argument("--all", metavar="PROJECT", required=True,
                        help="the project folder: convert every Word transcript in 'raw' that has no .vtt yet, "
                             "the speakers' labels standing as their names")
        ap.add_argument("--machine", default=None, help=argparse.SUPPRESS)
        a = ap.parse_args(argv)
        return all_main(a.all, a.machine)
    if "--audio" in argv:
        ap.add_argument("--audio", metavar="PROJECT", required=True,
                        help="the project folder: offer an .mp3 for each video that has no transcript")
        ap.add_argument("--yes", action="store_true", help="make them all without asking")
        ap.add_argument("--machine", default=None, help=argparse.SUPPRESS)
        a = ap.parse_args(argv)
        return audio_main(a.audio, a.yes, machine=a.machine)
    ap.add_argument("docx", help="the Word transcript (.docx)")
    ap.add_argument("--speaker", action="append", default=[], metavar="LABEL=NAME",
                    help='the real name of one speaker, e.g. "Speaker 1=Real Name"; once for each speaker')
    ap.add_argument("--keep-names", action="store_true",
                    help="the speakers were renamed in Word: a label that is a name stands as it is")
    a = ap.parse_args(argv)
    if not a.docx.lower().endswith(".docx") or not os.path.isfile(a.docx):
        sys.exit("Not a Word file (.docx) that can be found: %s" % a.docx)
    names = {}
    for s in a.speaker:
        label, eq, name = s.partition("=")
        if not eq or not label.strip() or not name.strip() or ":" in name:
            sys.exit('Each --speaker is a label, an equals sign and a name with no colon in it: "Speaker 1=Real Name".')
        names[label.strip()] = name.strip()
    out = os.path.splitext(a.docx)[0] + ".vtt"
    if os.path.exists(out):
        sys.exit("There is already a .vtt of that name beside the Word file. Nothing was written. "
                 "Rename or move the older one first if this one is to take its place.")
    try:
        counts, missing, written = convert(a.docx, names, out, keep=a.keep_names)
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        sys.exit("That file could not be read as a Word document. If it is open in Word, close it and try again.")
    for k in sorted(counts):
        print("%-48s %d" % (k, counts[k]))
    if not counts["turns"]:
        sys.exit("No turn was found: no paragraph is a time and a speaker's label alone (such as '00:00:05 Speaker 1'). "
                 "Nothing was written.")
    if missing:
        print("Nothing was written. These labels need a name (--speaker \"label=Real Name\"):")
        for l in missing:
            print("    %s" % l)
        return 2
    print("%-48s %d" % ("files written", 1))
    print("Written beside the Word file, with the same name and .vtt at the end.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
