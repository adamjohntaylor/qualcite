#!/usr/bin/env python3
"""recordings_check.py - which recordings go with which transcripts, and which with none.

    py -3 -B tools\\recordings_check.py "the project folder"

A recording belongs to a transcript when its file name begins as the transcript's does
(app/media.py: the same rule the site uses). This lists, from the project's locked store:

  - the counts (numbers only: these may be sent to a session);
  - each recording that goes with NO transcript;
  - each transcript that has more than one recording (the one the site plays is marked);
  - each transcript with no recording.

THE LISTS SHOW FILE NAMES. A file name can identify a person: read them on your own
screen, and send a session the counts only.

It reads only, and changes nothing. Standard library.
"""
import argparse
import os
import sys

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(ROOT, "app"), os.path.join(ROOT, "app", "pipeline")):
    if d not in sys.path:
        sys.path.insert(0, d)
import media                            # noqa: E402
import model                            # noqa: E402


def goes_with(key, k):
    return bool(key and k and (k == key or k.startswith(key) or key.startswith(k)))


def check(locked):
    """({counts}, [recordings with no transcript], [(transcript, [recordings, the played one first])
    for transcripts with more than one], [transcripts with no recording])"""
    raw = os.path.join(locked, "raw")
    vtts = sorted(f for f in (os.listdir(raw) if os.path.isdir(raw) else []) if f.lower().endswith(".vtt"))
    recs = media.recordings_in(locked)
    keys = [(media.name_key(f.split("/", 1)[1]), f) for f in recs]
    taken, many, none = set(), [], []
    for v in vtts:
        key = media.name_key(v)
        hits = [f for k, f in keys if goes_with(key, k)]
        hits.sort(key=lambda f: (media.kind_of(f) != "video", -len(f)))        # as media.build_record chooses
        taken.update(hits)
        if len(hits) > 1:
            many.append((v, hits))
        if not hits:
            none.append(v)
    loose = [f for f in recs if f not in taken]
    video = [f for f in recs if media.kind_of(f) == "video"]
    counts = {
        "transcripts (.vtt in raw)": len(vtts),
        "recordings: video": len(video),
        "recordings: audio": len(recs) - len(video),
        "recordings that go with no transcript": len(loose),
        "transcripts with more than one recording": len(many),
        "recordings beyond the first, for those transcripts": sum(len(h) - 1 for _v, h in many),
        "transcripts with no recording": len(none),
    }
    return counts, loose, many, none


def main(argv=None):
    ap = argparse.ArgumentParser(description="Which recordings go with which transcripts, and which with none.")
    ap.add_argument("project")
    ap.add_argument("--machine", default=None, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    try:
        project = model.Project(os.path.abspath(a.project.strip().strip('"')))
        prep = model.Prepare(project, model.Machine(a.machine) if a.machine else None)
    except (model.ModelError, OSError, ValueError) as e:
        print("Stopped: %s" % e)
        return 1
    counts, loose, many, none = check(prep.locked)
    print("COUNTS (numbers only)")
    for k, v in counts.items():
        print("  %-52s %d" % (k, v))
    print("")
    print("BELOW: FILE NAMES. For your own screen. Do not send them to a session.")
    print("")
    print("Recordings that go with no transcript: %d" % len(loose))
    for f in loose:
        print("    %s" % f)
    print("")
    print("Transcripts with more than one recording: %d   (* = the one the site plays)" % len(many))
    for v, hits in many:
        print("    %s" % v)
        for i, f in enumerate(hits):
            print("      %s %s" % ("*" if i == 0 else " ", f))
    print("")
    print("Transcripts with no recording: %d" % len(none))
    for v in none:
        print("    %s" % v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
