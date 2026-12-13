#!/usr/bin/env python3
"""word_to_vtt.py - a Word transcript, as Word's own Transcribe writes it, to a .vtt file
in the shape of a Zoom transcript, so that Qualcite can read the interview.

    py -3 -B tools\\word_to_vtt.py "the Word file" --speaker "Speaker 1=Real Name" --speaker "Speaker 2=Real Name"

The Word file is read as a list of paragraphs. A paragraph that is a time and a speaker's
label and nothing else (00:00:05 Speaker 1, or 1:02:03 Speaker 2) starts a turn; the
paragraphs after it, up to the next such line, are what was said. Whatever stands before
the first such line (a title, the name of the audio file) is left out.

Each --speaker gives the real name of one label, as Zoom would have written it: Qualcite
knows a participant by the name in the transcript. Every label must be given a name;
run it once with none to be told how many labels there are.

The .vtt is written beside the Word file, with the same name and '.vtt' in place of
'.docx', and an existing file is never replaced. A turn ends where the next begins (Word
gives a start only, to the second); turns that begin in the same second share it out in
order. The Word file is read only and stays where it is.

RUN IT ON YOUR OWN COMPUTER. It prints numbers, and the labels that still need a name.
The .vtt it writes is identifiable: keep it in the 'raw' folder of the locked store.

Standard library only.
"""
import argparse
import os
import re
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


def convert(docx, names, out=None):
    """Returns (counts, labels still without a name, the path written or None)."""
    rows, before = turns(paragraphs(docx))
    rows = [r for r in rows if r[2]]
    labels = []
    for _s, l, _t in rows:
        if l not in labels:
            labels.append(l)
    counts = {"turns": len(rows), "speakers": len(labels), "paragraphs before the first turn (left out)": before,
              "seconds from the first turn to the last": (rows[-1][0] - rows[0][0]) if rows else 0}
    missing = [l for l in labels if l not in names]
    if not rows or missing:
        return counts, missing, None
    out = out or os.path.splitext(docx)[0] + ".vtt"
    write(out, cues([(s, names[l], t) for s, l, t in rows]))
    return counts, [], out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("docx", help="the Word transcript (.docx)")
    ap.add_argument("--speaker", action="append", default=[], metavar="LABEL=NAME",
                    help='the real name of one speaker, e.g. "Speaker 1=Real Name"; once for each speaker')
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
        counts, missing, written = convert(a.docx, names, out)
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
