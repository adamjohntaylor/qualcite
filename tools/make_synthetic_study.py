#!/usr/bin/env python3
"""make_synthetic_study.py - build the synthetic study that Qualcite is tested on.

    make_synthetic_study.py [--out FOLDER] [--stage raw|table|anonymised]

Everything in the study is INVENTED: four short Zoom interviews about two
community gardens, with invented people, organisations and places. No real
study is read, copied or resembled. It exists so that Qualcite can be
developed and tested without touching research data.

What is written, under --out (default: scratch/synthetic in the Qualcite
folder, which git ignores), laid out as docs/DESIGN.md sections 1 to 5:

    <out>/SYNTHETIC.txt                      marker: this folder may be rebuilt
    <out>/SYNTHETIC_KEY.json                 the answer key (invented names)
    <out>/projects.json                      stands in for config/projects.json
    <out>/research/Shared-Ground/            PROJECT ROOT - anonymised only
        qualcite-project.json                two groups: COORD and VOL
        anonymised/<Group>_<Pseudonym>_anon.vtt   (stage: anonymised)
        work/, records/, ...                 as docs/DESIGN.md section 5
    <out>/OneDrive/Qualcite-locked/Shared-Ground/     LOCKED STORE
        raw/*.vtt                            Zoom transcripts as downloaded
        audio/*.m4a or *.wav                 one per interview (a tone, with a
                                             click at the start of every cue)
        Anonymisation_Review.xlsx            (stage: table) filled from the key
        Anonymisation_Table.xlsx             (stage: table)
        audit/                               (stage: anonymised)

Stages build on each other: raw, then table (scan, the review workbook
filled in from the answer key, build), then anonymised (apply). The project
is set up, and every step run, through app/model.py, which runs the scripts
in app/pipeline, so the fixture exercises both. <out>/OneDrive stands in for
the OneDrive folder. Stage 'table' needs openpyxl.

The transcripts carry the traps the pipeline has to survive: a first name
shared by a researcher and a participant, a name split across two cues, a
misheard name, a user name and a device name as speaker labels, possessives,
an e-mail address, a telephone number, dates, short forms of organisation
names, a file name that starts with a participant code, and two public
names that are to be kept.

Recordings are .m4a when ffmpeg is on the PATH and .wav otherwise.
"""
import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import wave

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PIPE = os.path.join(ROOT, "app", "pipeline")
sys.path.insert(0, os.path.join(ROOT, "app"))
import model      # noqa: E402
PROJECT = "Shared-Ground"
MARKER = "SYNTHETIC.txt"
STAGES = ("raw", "table", "anonymised")

R1, R2 = "Miriam Halloran", "Tobias Ng"

# Participant groups are the project's own (docs/DESIGN.md section 8).
GROUPS = [
    {"code": "COORD", "label": "Garden coordinators", "set": "Coordinators"},
    {"code": "VOL", "label": "Garden volunteers", "set": "Volunteers"},
]

# Each cue: (speaker label as Zoom shows it, words). "" continues the speaker.
INTERVIEWS = [
    {
        "stem": "GMT20260302-010512_Recording",
        "group": "COORD",
        "participant": "Dorothea Pemberton",
        "cues": [
            (R1, "Okay, the recording has started. Thanks for joining us, Dorothea."),
            (R1, "I'm Miriam Halloran, and this is my colleague Tobias Ng."),
            (R2, "Hi Dorothea, nice to meet you."),
            ("Dorothea Pemberton", "Hi Tobias. Hi Miriam. Happy to be here."),
            (R1, "So, um, can you tell us how you came to be the coordinator at"),
            (R1, "Wattlebrook Community Garden?"),
            ("Dorothea Pemberton", "Sure. So I I started as a volunteer in, um, twenty nineteen."),
            ("Dorothea Pemberton", "My neighbour, Alasdair Fenwick, he basically dragged me along one Saturday."),
            ("Dorothea Pemberton", "And Alasdair was the coordinator then, so"),
            ("Dorothea Pemberton", "when he stepped back on the 14th of March 2025, the committee asked me."),
            (R2, "And what does the role involve, day to day?"),
            ("Dorothea Pemberton", "Mostly rosters. And, you know, dealing with Quillfeather Shire Council about the lease."),
            ("Dorothea Pemberton", "The council owns the land at Lower Marrowby, down by Pennywhistle Creek."),
            ("Dorothea Pemberton", "So every year we we have to reapply, and that's that's the stressful part."),
            (R1, "What makes it stressful?"),
            ("Dorothea Pemberton", "Well, nobody tells you the criteria. You're sort of guessing what they want."),
            ("Dorothea Pemberton", "Dorothea's guessing game, my husband calls it."),
            ("Dorothea Pemberton", "I watched a David Attenborough thing once about bowerbirds, and it's like that."),
            ("Dorothea Pemberton", "You arrange everything nicely and hope."),
            (R2, "Who do you go to for help?"),
            ("Dorothea Pemberton", "There's a woman at Kestrel Ridge Neighbourhood House, Ingrid Vasquez-Moreau,"),
            ("Dorothea Pemberton", "she's been wonderful. And Alistair Fennick still answers his phone, bless him."),
            ("Dorothea Pemberton", "If people want the roster they email me, it's dorothea.p@wattlebrook.example, or ring 0491 570 156."),
            (R1, "And how do the volunteers experience that uncertainty, do you think?"),
            ("Dorothea Pemberton", "They mostly don't know about it. I I keep it away from them, which is probably a mistake."),
            ("Dorothea Pemberton", "Because then when I'm tired, nobody understands why."),
            (R1, "Thank you, Dorothea. That's really helpful."),
        ],
    },
    {
        "stem": "GMT20260305-230140_Recording",
        "group": "VOL",
        "participant": "Rafael Okonkwo-Lindqvist",
        "cues": [
            (R1, "Thanks for making time. For the recording, could you say your name?"),
            ("rafael.okl", "Yeah, it's Rafael. Rafael Okonkwo-Lindqvist."),
            (R1, "Thanks, Rafael. How long have you volunteered at Wattlebrook?"),
            ("rafael.okl", "About three years. I came after I retired from the, um, the post office in Lower Marrowby."),
            ("rafael.okl", "Honestly I I just wanted something to do with my hands."),
            (R1, "What keeps you coming back?"),
            ("rafael.okl", "The people. Dorothea runs it well, even if she won't say so."),
            ("rafael.okl", "And before her it was Alasdair"),
            ("rafael.okl", "Fenwick, who taught me everything about compost."),
            (R1, "Have you noticed any tension around how decisions get made?"),
            ("rafael.okl", "A bit. The roster comes out and nobody asked us. That's that's the main thing."),
            ("rafael.okl", "And when the council letter came, from Quillfeather, we heard about it weeks later."),
            (R1, "How did that feel?"),
            ("rafael.okl", "Like we were, you know, the hired help. Except nobody's hiring us."),
            ("rafael.okl", "I said to my wife, Marguerite, I said, they treat volunteers like furniture."),
            (R1, "What would you change?"),
            ("rafael.okl", "One meeting a season where the coordinator just tells us what's going on. That's all."),
            ("rafael.okl", "It doesn't need to be the United Nations."),
            (R1, "That's very clear. Thank you, Rafael."),
        ],
    },
    {
        "stem": "MC20260309_Recording",
        "group": "COORD",
        "participant": "Miriam Castellanos",
        "cues": [
            (R2, "We're recording. Thanks for joining, Miriam."),
            (R1, "Yes, welcome. It's funny, we share a name."),
            ("Miriam Castellanos", "We do. Thanks for having me, Miriam."),
            (R2, "Miriam, can you describe your role at Kestrel Ridge Neighbourhood House?"),
            ("Miriam Castellanos", "I coordinate the garden program, so about forty volunteers across the week."),
            ("Miriam Castellanos", "I report to the manager, Ingrid Vasquez-Moreau."),
            ("Miriam Castellanos", "We learnt a lot from Wattlebrook, actually."),
            ("Miriam Castellanos", "Their old coordinator, Alasdair, ran a workshop for us."),
            (R1, "How do you involve volunteers in decisions?"),
            ("Miriam Castellanos", "We have what we call the shed meeting. First Sunday of the month, everyone's welcome."),
            ("Miriam Castellanos", "And I I write up what was decided and pin it on the shed door."),
            (R2, "Does that work?"),
            ("Miriam Castellanos", "Mostly. Some people never come and then complain. But at least they could have."),
            ("Miriam Castellanos", "The hard part is the council. Quillfeather Shire Council changed the grant rules on the 2nd of February 2026,"),
            ("Miriam Castellanos", "and I had to explain to forty people why the tool budget halved."),
            (R1, "How did you handle that?"),
            ("Miriam Castellanos", "Badly at first. I I sent an email. Never send an email."),
            ("Miriam Castellanos", "Then, Tobias here will laugh, but I baked scones and called a meeting."),
            (R2, "Scones are a legitimate method."),
            ("Miriam Castellanos", "They are. And people were fine once they understood."),
            (R1, "Thank you, Miriam. Is there anything we haven't asked?"),
            ("Miriam Castellanos", "Only that coordinators need each other. I ring Dorothea Pemberton most weeks."),
            (R1, "Thank you."),
        ],
    },
    {
        "stem": "GMT20260312-031455_Recording",
        "group": "VOL",
        "participant": "Bronwyn Achterberg",
        "cues": [
            (R2, "Okay, we're recording. Thanks, Bronwyn. Can you hear me alright on the tablet?"),
            ("Bronwyn's iPad", "Yes, sorry, it's my daughter's. I'm Bronwyn Achterberg."),
            (R2, "No problem. How did you start volunteering at Kestrel Ridge?"),
            ("Bronwyn's iPad", "After my husband died, the the doctor said get outside. So I did."),
            ("Bronwyn's iPad", "Miriam Castellanos met me at the gate and gave me a trowel. That was it."),
            (R2, "What is it like being a volunteer there?"),
            ("Bronwyn's iPad", "You feel like it's yours. The shed meeting, you know, you can say your piece."),
            ("Bronwyn's iPad", "I complained about the tool budget and she didn't get defensive, she showed us the letter."),
            (R2, "The letter from the council?"),
            ("Bronwyn's iPad", "From Quillfeather, yes. Once you see it in black and white you stop blaming the coordinator."),
            (R2, "Have you volunteered anywhere it was different?"),
            ("Bronwyn's iPad", "I did a season at Wattlebrook. Lovely garden. But you never knew what was happening."),
            ("Bronwyn's iPad", "A man called Alasdair ran it then, and later a lady, Dorothea."),
            ("Bronwyn's iPad", "Nice people. But the roster just appeared, like, um, like weather."),
            (R2, "That's a vivid way to put it."),
            ("Bronwyn's iPad", "Well. I'm seventy-three, I've earned a metaphor."),
            (R2, "You have. Thank you, Bronwyn."),
        ],
    },
]

# ---- the answer key: the decisions a researcher would make in Excel -------
SPEAKERS = {
    # label: (role, same person as, participant code, pseudonym or code)
    "Miriam Halloran": ("researcher", "", "", "[Researcher 1]"),
    "Tobias Ng": ("researcher", "", "", "[Researcher 2]"),
    "Dorothea Pemberton": ("participant", "", "", "Helena"),
    "rafael.okl": ("participant", "Rafael Okonkwo-Lindqvist", "", "Julian"),
    "Miriam Castellanos": ("participant", "", "MC", "Sylvia"),
    "Bronwyn's iPad": ("participant", "Bronwyn Achterberg", "", "Agnes"),
}
REPLACE = [
    # (sheet, term as spoken, substitution)
    ("Third parties", "Alasdair Fenwick", "[former coordinator]"),
    ("Third parties", "Alasdair", "[former coordinator]"),
    ("Third parties", "Fenwick", "[former coordinator]"),
    ("Third parties", "Alistair Fennick", "[former coordinator]"),
    ("Third parties", "Ingrid Vasquez-Moreau", "[neighbourhood house manager]"),
    ("Third parties", "Marguerite", "[spouse]"),
    ("Organisations", "Wattlebrook Community Garden", "[community garden A]"),
    ("Organisations", "Wattlebrook", "[community garden A]"),
    ("Organisations", "Kestrel Ridge Neighbourhood House", "[neighbourhood house A]"),
    ("Organisations", "Kestrel Ridge", "[neighbourhood house A]"),
    ("Organisations", "Quillfeather Shire Council", "[local council A]"),
    ("Organisations", "Quillfeather", "[local council A]"),
    ("Places", "Lower Marrowby", "[suburb A]"),
    ("Places", "Pennywhistle Creek", "[creek A]"),
    ("Dates", "14th of March 2025", "[date]"),
    ("Dates", "2nd of February 2026", "[date]"),
    ("Contacts", "dorothea.p@wattlebrook.example", "[email address]"),
    ("Contacts", "0491 570 156", "[phone number]"),
]
KEEP = ["David Attenborough", "United Nations"]

# Nothing in this list may appear anywhere in the project root.
LEAKS = ["Halloran", "Tobias", "Dorothea", "Pemberton", "Rafael", "Okonkwo", "Lindqvist", "Miriam",
         "Castellanos", "Bronwyn", "Achterberg", "Alasdair", "Fenwick", "Alistair", "Fennick", "Ingrid",
         "Vasquez", "Moreau", "Marguerite", "Wattlebrook", "Kestrel", "Quillfeather", "Marrowby",
         "Pennywhistle", "0491", "14th of March", "2nd of February", "rafael.okl", "iPad",
         "GMT2026", "MC2026", "_Recording", "Qualcite-locked"]


# --------------------------------------------------------------------------
def stamp(sec):
    ms = int(round(sec * 1000))
    return "%02d:%02d:%02d.%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def timed(cues):
    """Give each cue a start and an end, at a steady speaking rate."""
    t, out = 2.0, []
    for speaker, text in cues:
        dur = max(1.2, 0.38 * len(text.split()))
        out.append((t, t + dur, speaker, text))
        t += dur + 0.25
    return out


def write_vtt(path, cues):
    lines = ["WEBVTT", ""]
    for n, (a, b, speaker, text) in enumerate(cues, 1):
        lines += [str(n), "%s --> %s" % (stamp(a), stamp(b)), "%s: %s" % (speaker, text), ""]
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:      # Zoom writes CRLF
        f.write("\n".join(lines))


def write_recording(stem_path, cues):
    """A quiet tone for the length of the interview with a click at each cue
    start, so synced playback can be checked by ear. Returns the file made."""
    rate = 8000
    total = int((cues[-1][1] + 2.0) * rate)
    data = bytearray(128 + int(6 * math.sin(2 * math.pi * 220 * i / rate)) for i in range(total))
    for a, _b, _s, _t in cues:
        i0 = int(a * rate)
        for i in range(i0, min(total, i0 + rate // 10)):
            data[i] = 128 + int(90 * math.sin(2 * math.pi * 880 * i / rate))
    wav = stem_path + ".wav"
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(rate)
        w.writeframes(bytes(data))
    ff = shutil.which("ffmpeg")
    if ff:
        m4a = stem_path + ".m4a"
        r = subprocess.run([ff, "-y", "-loglevel", "error", "-i", wav, "-c:a", "aac", "-b:a", "32k", m4a],
                           capture_output=True)
        if r.returncode == 0 and os.path.getsize(m4a) > 0:
            os.remove(wav)
            return m4a
        if os.path.exists(m4a):
            os.remove(m4a)
    return wav


def paths(out):
    root = os.path.join(out, "research", PROJECT)
    locked = os.path.join(out, "OneDrive", "Qualcite-locked", PROJECT)
    return {"out": out, "root": root, "locked": locked, "onedrive": os.path.join(out, "OneDrive"),
            "machine": os.path.join(out, "projects.json"), "sources": os.path.join(root, "records", "sources.json"),
            "candidates": os.path.join(root, "work", "review", "candidates.md"),
            "raw": os.path.join(locked, "raw"),
            "recordings": os.path.join(locked, "audio"),      # the invented recordings are audio only
            "inbox": os.path.join(locked, "inbox"), "chat": os.path.join(locked, "chat"),
            "video": os.path.join(locked, "recordings"),
            "table": os.path.join(locked, "Anonymisation_Table.xlsx"),
            "review": os.path.join(locked, "Anonymisation_Review.xlsx"),
            "audit": os.path.join(locked, "audit"), "anonymised": os.path.join(root, "anonymised"),
            "key": os.path.join(out, "SYNTHETIC_KEY.json")}


def fill_review(review):
    """Enter the answer key in the review workbook, as the researcher would
    in Excel. Anything the scan lists that the key does not name is ignored."""
    import openpyxl
    wb = openpyxl.load_workbook(review)
    ws = wb["Speakers"]
    col = {c.value: c.column for c in ws[1]}
    for r in range(2, ws.max_row + 1):
        label = ws.cell(r, col["Speaker label"]).value
        if label in SPEAKERS:
            role, same, code, pseud = SPEAKERS[label]
            ws.cell(r, col["Role"]).value = role
            ws.cell(r, col["Same person as"]).value = same
            ws.cell(r, col["Participant code"]).value = code
            ws.cell(r, col["Pseudonym or code"]).value = pseud
            if "Group" in col:
                ws.cell(r, col["Group"]).value = group_of(label)
    ws = wb["Candidates"]
    col = {c.value: c.column for c in ws[1]}
    rep = {t.lower(): (s, sub) for s, t, sub in REPLACE}
    keep = {k.lower() for k in KEEP}
    for r in range(2, ws.max_row + 1):
        term = str(ws.cell(r, col["Term"]).value or "")
        if term.lower() in rep:
            ws.cell(r, col["Decision"]).value = "replace"
            ws.cell(r, col["Sheet"]).value = rep[term.lower()][0]
            ws.cell(r, col["Substitution"]).value = rep[term.lower()][1]
        elif term.lower() in keep:
            ws.cell(r, col["Decision"]).value = "keep"
        else:
            ws.cell(r, col["Decision"]).value = "ignore"
    wb.save(review)


def group_of(label):
    """The group of the participant behind a speaker label, or '' for a researcher."""
    role, same = SPEAKERS[label][0], SPEAKERS[label][1] or label
    return next((iv["group"] for iv in INTERVIEWS if iv["participant"] == same), "") if role == "participant" else ""


def build(out, stage="anonymised", quiet=False, groups=True):
    """Build the study under `out` up to `stage`. Returns the paths used."""
    def say(msg):
        if not quiet:
            print(msg)
    out = os.path.abspath(out)
    p = paths(out)
    if os.path.exists(out) and os.listdir(out):
        if not os.path.exists(os.path.join(out, MARKER)):
            sys.exit("%s is not empty and was not made by this script; choose another --out." % out)
        shutil.rmtree(out)
    os.makedirs(p["onedrive"])
    with open(os.path.join(out, MARKER), "w", encoding="utf-8") as f:
        f.write("Synthetic study for testing Qualcite. Every name here is invented.\n"
                "Made by tools/make_synthetic_study.py; safe to delete; rebuilt on each run.\n")
    machine = model.Machine(p["machine"])
    project, locked = model.create_project(p["root"], PROJECT, GROUPS if groups else [], machine, p["onedrive"])
    assert os.path.normcase(locked) == os.path.normcase(p["locked"])
    key = {"project": PROJECT, "groups": GROUPS if groups else [], "interviews": [], "speakers": SPEAKERS,
           "replace": REPLACE, "keep": KEEP, "leaks": LEAKS}
    for iv in INTERVIEWS:
        cues = timed(iv["cues"])
        write_vtt(os.path.join(p["raw"], iv["stem"] + ".transcript.vtt"), cues)
        rec = write_recording(os.path.join(p["recordings"], iv["stem"]), cues)
        key["interviews"].append({"raw": iv["stem"] + ".transcript.vtt", "recording": os.path.basename(rec),
                                  "group": iv["group"] if groups else None, "participant": iv["participant"],
                                  "pseudonym": [v[3] for k, v in SPEAKERS.items()
                                                if (v[1] or k) == iv["participant"]][0],
                                  "cues": len(cues), "seconds": round(cues[-1][1], 3)})
    with open(p["key"], "w", encoding="utf-8") as f:
        json.dump(key, f, indent=1)
    say("raw: %d transcripts and %d recordings in the locked store" % (len(INTERVIEWS), len(INTERVIEWS)))
    if stage == "raw":
        return p
    prep = model.Prepare(project, machine)

    def step(r):
        if not r["ok"]:
            sys.exit("%s failed:\n%s" % (r["step"], r["out"]))
        return r
    step(prep.scan())
    fill_review(p["review"])
    step(prep.build())
    # what the scan did not list is added as the researcher would after review
    added = 0
    for sheet, term, sub in REPLACE:
        added += step(prep.add(sheet, term, sub))["counts"]["rows added"]
    for term in KEEP:
        added += step(prep.add("Retained verbatim", term, term))["counts"]["rows added"]
    say("table: built from the answer key (%d rows added after the scan)" % added)
    if stage == "table":
        return p
    r = step(prep.apply())
    n = len([f for f in os.listdir(p["anonymised"]) if f.endswith("_anon.vtt")])
    say("anonymised: %d transcripts in the project root" % n)
    if n != len(INTERVIEWS):
        sys.exit("Expected %d anonymised transcripts.\n%s" % (len(INTERVIEWS), r["out"]))
    return p


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the synthetic study Qualcite is tested on.")
    ap.add_argument("--out", default=os.path.join(ROOT, "scratch", "synthetic"))
    ap.add_argument("--stage", choices=STAGES, default="anonymised")
    a = ap.parse_args(argv)
    p = build(a.out, a.stage)
    print("Project root:  %s" % p["root"])
    print("Locked store:  %s" % p["locked"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
