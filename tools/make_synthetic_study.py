#!/usr/bin/env python3
"""make_synthetic_study.py - build the synthetic study that Qualcite is tested on.

    make_synthetic_study.py [--out FOLDER] [--stage raw|table|anonymised] [--harder] [--long]

Everything in the study is INVENTED: four short Zoom interviews about two
community gardens, with invented people, organisations and places. No real
study is read, copied or resembled. It exists so that Qualcite can be
developed and tested without touching research data.

What is written, under --out (default: scratch/synthetic in the Qualcite
folder, which git ignores), laid out as docs/DESIGN-history.md sections 1 to 5:

    <out>/SYNTHETIC.txt                      marker: this folder may be rebuilt
    <out>/SYNTHETIC_KEY.json                 the answer key (invented names)
    <out>/projects.json                      stands in for config/projects.json
    <out>/research/Shared-Ground/            PROJECT ROOT - anonymised only
        qualcite-project.json                two groups: COORD and VOL
        anonymised/<Group>_<Pseudonym>_anon.vtt   (stage: anonymised)
        work/, records/, ...                 as docs/DESIGN-history.md section 5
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

--harder (build(..., hard=True)) adds two more interviews, kept beside the four so that
the checks written on the four are undisturbed. They hold what a scan cannot see and what
a language model on this computer is there to find (docs/DESIGN-history.md section 16, build
step 2): names Zoom wrote without a capital, a nickname, a phone number spoken as words, a
role that fits one person (the harder interview of Phase 0, moved here from
tools/phase0_model_test.py); and mishearings: an organisation named rightly and then
misheard two ways, a mishearing that is also an ordinary first name and is borne by a real
neighbour in the same interview, an acronym wrong only in its capitals, and a term that is
not a name. The key gains "hard", "mishearings" and "terms".

--long (build(..., long=True)) adds one more, with turns of a hundred to three hundred
words, for tidying in pieces shorter than a turn (build step 4).
"""
import argparse
import atexit
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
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

# Participant groups are the project's own (docs/DESIGN-history.md section 8).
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

# ---- the harder study: two more interviews, beside the four (--harder) -----
HARD_INTERVIEWS = [
    {
        "stem": "GMT20260316-020000_Recording",
        "group": "VOL",
        "participant": "Leopold Marchetti",
        "cues": [
            (R1, "Thanks for joining, Leopold. Where do you volunteer?"),
            ("Leopold Marchetti", "At Wattlebrook Community Garden, mostly. And I sit on the QGA, the Quillfeather Gardens Alliance."),
            (R1, "How did you come to Wattlebrook?"),
            ("Leopold Marchetti", "My neighbour Heather waters my plot when I'm away, and she told me about it."),
            ("Leopold Marchetti", "When I started at Walter Brook nobody explained the roster."),
            ("Leopold Marchetti", "The people at Wattle Brooke are kind, though."),
            (R1, "And the council?"),
            ("Leopold Marchetti", "The letter from Heather said the lease was safe, so the Qga wrote back to thank them."),
            ("Leopold Marchetti", "We built a hugelkultur bed last spring."),
            ("Leopold Marchetti", "The hoogle culture bed is the best thing we ever did."),
            (R1, "Thank you, Leopold."),
        ],
    },
    {
        "stem": "GMT20260401-000000_Recording",
        "group": "VOL",
        "participant": "",                           # generic labels: nobody is named by them
        "cues": [
            ("Speaker 1", "Thanks for this. Who else is on the committee?"),
            ("Speaker 2", "Well, i asked ottoline about that, she keeps the list."),
            ("Speaker 2", "Ottie has been there longest. And then grace from the council rang me."),
            ("Speaker 1", "How do people reach you?"),
            ("Speaker 2", "They ring oh four nine one, five seven oh, one five six, or they come by Tarragon Lane."),
            ("Speaker 2", "I'm the only beekeeper on the committee, so everybody knows who to ask."),
            ("Speaker 1", "And the other group?"),
            ("Speaker 2", "That's the saltbush collective. We don't have much to do with them, not since the fence."),
            ("Speaker 1", "Thank you."),
        ],
    },
]
HARD_SPEAKERS = {"Leopold Marchetti": ("participant", "", "", "Edwin")}
# what a scan cannot see: (the words, which person or thing)
HARD_KEY = [("ottoline", "p1"), ("Ottie", "p1"), ("grace", "p2"), ("Tarragon Lane", "pl1"),
            ("oh four nine one, five seven oh, one five six", "c1"), ("the only beekeeper on the committee", "r1"),
            ("saltbush collective", "o1")]
# (raw file, cue, the words Zoom wrote, the name or term that was meant, also an ordinary word or name)
MISHEARINGS = [
    ("GMT20260302-010512_Recording.transcript.vtt", 22, "Alistair Fennick", "Alasdair Fenwick", False),
    ("GMT20260316-020000_Recording.transcript.vtt", 5, "Walter Brook", "Wattlebrook", False),
    ("GMT20260316-020000_Recording.transcript.vtt", 6, "Wattle Brooke", "Wattlebrook", False),
    ("GMT20260316-020000_Recording.transcript.vtt", 8, "Heather", "Quillfeather", True),
    ("GMT20260316-020000_Recording.transcript.vtt", 8, "Qga", "QGA", False),
    ("GMT20260316-020000_Recording.transcript.vtt", 10, "hoogle culture", "hugelkultur", False),
]
HARD_REPLACE = [("Third parties", "Heather", "[neighbour]"), ("Organisations", "QGA", "[gardens alliance A]"),
                ("Organisations", "Quillfeather Gardens Alliance", "[gardens alliance A]")]
TERMS = ["hugelkultur"]                               # kept as they are: a normal form and nothing to replace them
HARD_LEAKS = ["Leopold", "Marchetti", "Heather", "Tarragon", "ottoline", "Ottie", "saltbush", "beekeeper"]

# ---- an interview with long turns, beside the others (--long) ---------------
# The four interviews average fourteen words a turn; a real one averages over a hundred
# (docs/PHASE-0.md section 7). This one has turns of a hundred to three hundred words, in
# cues as Zoom breaks them, so that tidying in pieces shorter than a turn can be tested and
# measured (docs/DESIGN-history.md section 16, build step 4). Everything in it is invented.
LP = "Cornelius Thistlewood"
LONG_INTERVIEWS = [
    {
        "stem": "GMT20260420-030000_Recording",
        "group": "COORD",
        "participant": LP,
        "cues": [
            (R1, "Thanks for making the time, Cornelius. Could you start by telling me how the garden at Wattlebrook"),
            (R1, "came to be, um, and what your part in it was?"),
            (LP, "Sure. So, um, it it goes back a fair way. The land was a tip, basically, a council tip,"),
            (LP, "and when Quillfeather Shire Council closed it in in nineteen ninety eight nobody knew what to do with it."),
            (LP, "There were, you know, three or four of us who lived along the creek and we we used to walk past it"),
            (LP, "every morning and it was just weeds and broken glass and and a couple of old fridges."),
            (LP, "And Alasdair Fenwick, who you'll have heard about, he said one day why don't we just ask."),
            (LP, "So we asked. We wrote a letter. I think it took, um, eleven months to get an answer"),
            (LP, "and the answer was no, not without insurance, and we didn't have insurance, we didn't have anything."),
            (LP, "We weren't even a a committee at that point, we were just neighbours with with a wheelbarrow."),
            (LP, "so that was the first year gone and I I remember thinking it would never happen"),
            (LP, "but Alasdair is not a man who gives up, he went to every single council meeting for a year,"),
            (LP, "every one, and he sat at the back and he never said a word until question time."),
            (LP, "And then he'd stand up and ask the same question. When can we have the land."),
            (LP, "In the end I think they gave it to us to to make him stop. That's that's what I tell people anyway."),
            (LP, "My part was the the boring part. I did the forms. I'm an accountant, or I was,"),
            (LP, "so I knew how to set up an association and and how to keep the books so nobody could say"),
            (LP, "we'd lost track of the money. We had forty dollars in the first account. Forty."),
            (R1, "And how did it grow from there? What what changed?"),
            (LP, "Slowly. I mean it was like watching paint dry for the first three years."),
            (LP, "We had twelve plots and nine of them were were ours, the same four families, so it wasn't"),
            (LP, "really a community garden, it was our garden with a sign on it."),
            (LP, "what changed was the school. The primary school at Lower Marrowby lost its its oval"),
            (LP, "when they built the new classrooms and the principal rang me, I don't know how she got my number,"),
            (LP, "and she said could the grade fours come down on a Thursday. And I said yes before I'd asked anyone"),
            (LP, "which you should never do. Never. The committee was furious, well, two of them were."),
            (LP, "But the kids came, thirty of them, and then the parents came to see what the kids were doing"),
            (LP, "and half of those parents had never grown anything in their lives. They didn't know a a carrot"),
            (LP, "came out of the ground. I'm not exaggerating. One father asked me which tree the potatoes were on."),
            (LP, "And by the end of that summer we had a waiting list. We'd never had a waiting list."),
            (LP, "We went from twelve plots to to forty in about eighteen months, and then the trouble started"),
            (LP, "because forty plots need water and we had one tap."),
            (R1, "Tell me about the trouble."),
            (LP, "Well, um, the water was the the first thing. One tap, forty plots, and a hot summer."),
            (LP, "People were getting up at five in the morning to to be first at the tap, and then somebody,"),
            (LP, "and I won't say who, somebody put a padlock on it. A padlock. On a community tap."),
            (LP, "So I had to call a meeting and it was the worst meeting I have ever chaired in my life."),
            (LP, "There was shouting. Somebody's sign said do not touch these tomatoes or else, and and somebody else"),
            (LP, "had moved it, and that came up, and then the compost came up, and then it was nine o'clock at night"),
            (LP, "and nothing had been decided about the tap at all. Nothing."),
            (LP, "I went home and I said to Marguerite I'm resigning, I can't do this, I'm seventy one."),
            (LP, "And she said you're not resigning, you're sulking, which was was true."),
            (LP, "What fixed it in the end was not a meeting. It was Ingrid Vasquez-Moreau from Kestrel Ridge,"),
            (LP, "she came down with a plumber she knew and he put in four more taps in a single Saturday"),
            (LP, "and didn't charge us for the labour, only the pipe. Two hundred and sixty dollars."),
            (LP, "and after that, you know, people stopped fighting about water and started fighting about paths,"),
            (LP, "but paths I can live with."),
            (R1, "What would you say to someone starting a garden now?"),
            (LP, "Don't. No, I'm joking. I'd say, um, get the lease in writing before you plant a single thing."),
            (LP, "We didn't, not for six years, and every time the council changed we had to start again"),
            (LP, "with with people who had never heard of us. And don't let one person hold all the keys."),
            (LP, "I held all the keys, literally, I had eleven keys on a ring, and when I was in hospital"),
            (LP, "for a fortnight nobody could get into the shed. Not the tools, not the hose, nothing."),
            (LP, "That's not a garden, that's that's one man's hobby with other people standing outside it."),
            (LP, "So share it out. And write things down. Nobody writes anything down anymore."),
            (R1, "Thank you, Cornelius. That's been wonderful."),
            (LP, "Yeah. No, thank you."),
        ],
    },
]
LONG_SPEAKERS = {LP: ("participant", "", "", "Ambrose")}
LONG_LEAKS = ["Cornelius", "Thistlewood"]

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
# The phone number is looked for as its two halves, each with its space ("0491 570", "570 156"), and not
# as "0491" (3.2.1): four digits turn up by chance in the ids, times and fingerprints Qualcite writes, and
# were read as a leak three times (2026-12-05, 2.9.38, 2026-12-15). Either half is in any copy of the number.
LEAKS = ["Halloran", "Tobias", "Dorothea", "Pemberton", "Rafael", "Okonkwo", "Lindqvist", "Miriam",
         "Castellanos", "Bronwyn", "Achterberg", "Alasdair", "Fenwick", "Alistair", "Fennick", "Ingrid",
         "Vasquez", "Moreau", "Marguerite", "Wattlebrook", "Kestrel", "Quillfeather", "Marrowby",
         "Pennywhistle", "0491 570", "570 156", "14th of March", "2nd of February", "rafael.okl", "iPad",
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


def fill_review(review, hard=False, candidates=True, long=False):
    """Enter the answer key in the review workbook, as the researcher would
    in Excel. Anything the scan lists that the key does not name is ignored.
    With candidates=False only the Speakers sheet is filled in: the table then
    holds the speakers and nothing else, which is where drafting by the model starts."""
    import openpyxl
    wb = openpyxl.load_workbook(review)
    ws = wb["Speakers"]
    col = {c.value: c.column for c in ws[1]}
    speakers = dict(SPEAKERS, **(HARD_SPEAKERS if hard else {}))
    speakers.update(LONG_SPEAKERS if long else {})
    for r in range(2, ws.max_row + 1):
        label = ws.cell(r, col["Speaker label"]).value
        if label in ("Speaker 1", "Speaker 2"):
            ws.cell(r, col["Role"]).value = "generic"
        if label in speakers:
            role, same, code, pseud = speakers[label]
            ws.cell(r, col["Role"]).value = role
            ws.cell(r, col["Same person as"]).value = same
            ws.cell(r, col["Participant code"]).value = code
            ws.cell(r, col["Pseudonym or code"]).value = pseud
            if "Group" in col:
                ws.cell(r, col["Group"]).value = group_of(label)
    if not candidates:
        wb.save(review)
        return
    ws = wb["Candidates"]
    col = {c.value: c.column for c in ws[1]}
    rep = {t.lower(): (s, sub) for s, t, sub in REPLACE + (HARD_REPLACE if hard else [])}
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
    sp = dict(SPEAKERS, **HARD_SPEAKERS)
    sp.update(LONG_SPEAKERS)
    role, same = sp[label][0], sp[label][1] or label
    return next((iv["group"] for iv in INTERVIEWS + HARD_INTERVIEWS + LONG_INTERVIEWS if iv["participant"] == same), "") \
        if role == "participant" else ""


def build(out, stage="anonymised", quiet=False, groups=True, hard=False, speakers_only=False, long=False):
    """Build the study under `out` up to `stage`. Returns the paths used. `hard` adds the two
    harder interviews; `long` adds the interview with long turns; `speakers_only` (with stage
    "table") builds a table that holds the
    speakers and nothing else."""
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
    speakers = dict(SPEAKERS, **(HARD_SPEAKERS if hard else {}))
    speakers.update(LONG_SPEAKERS if long else {})
    replace = REPLACE + (HARD_REPLACE if hard else [])
    key = {"project": PROJECT, "groups": GROUPS if groups else [], "interviews": [], "speakers": speakers,
           "replace": replace, "keep": KEEP, "leaks": LEAKS + (HARD_LEAKS if hard else []) + (LONG_LEAKS if long else [])}
    if hard:
        key.update(hard=HARD_KEY, mishearings=MISHEARINGS, terms=TERMS)
    for iv in INTERVIEWS + (HARD_INTERVIEWS if hard else []) + (LONG_INTERVIEWS if long else []):
        cues = timed(iv["cues"])
        write_vtt(os.path.join(p["raw"], iv["stem"] + ".transcript.vtt"), cues)
        rec = write_recording(os.path.join(p["recordings"], iv["stem"]), cues)
        key["interviews"].append({"raw": iv["stem"] + ".transcript.vtt", "recording": os.path.basename(rec),
                                  "group": iv["group"] if groups else None, "participant": iv["participant"],
                                  "pseudonym": ([v[3] for k, v in speakers.items()
                                                 if (v[1] or k) == iv["participant"]] or [None])[0],
                                  "cues": len(cues), "seconds": round(cues[-1][1], 3)})
    with open(p["key"], "w", encoding="utf-8") as f:
        json.dump(key, f, indent=1)
    n_iv = len(key["interviews"])
    say("raw: %d transcripts and %d recordings in the locked store" % (n_iv, n_iv))
    if stage == "raw":
        return p
    prep = model.Prepare(project, machine)

    def step(r):
        if not r["ok"]:
            sys.exit("%s failed:\n%s" % (r["step"], r["out"]))
        return r
    step(prep.scan())
    fill_review(p["review"], hard, candidates=not speakers_only, long=long)
    step(prep.build())
    if speakers_only:
        for term in TERMS if hard else []:               # a term the researcher wants kept right
            step(prep.add("Normal forms", term, "", "a term to keep right", normal=term))
        say("table: the speakers only")
        return p
    # what the scan did not list is added as the researcher would after review
    added = 0
    for sheet, term, sub in replace:
        added += step(prep.add(sheet, term, sub))["counts"]["rows added"]
    for term in KEEP:
        added += step(prep.add("Retained verbatim", term, term))["counts"]["rows added"]
    say("table: built from the answer key (%d rows added after the scan)" % added)
    if stage == "table":
        return p
    r = step(prep.apply())
    n = len([f for f in os.listdir(p["anonymised"]) if f.endswith("_anon.vtt")])
    say("anonymised: %d transcripts in the project root" % n)
    if n != n_iv:
        sys.exit("Expected %d anonymised transcripts.\n%s" % (n_iv, r["out"]))
    return p


_built = {}          # one study of each kind, built once in this run of Python
_kept = []
# files that name the study's own folder, as the build leaves them (projects.json, the audit's
# manifest and its notes); recordings, workbooks and transcripts never do
TEXT_KINDS = (".json", ".md", ".txt", ".csv", ".log")


def copy_of(out, stage="anonymised", quiet=False, groups=True, hard=False, speakers_only=False, long=False):
    """What build() would give under `out`, copied from a study of the same kind built once in
    this run of Python, so that the checks build each kind once and not once a test (one build
    of the anonymised study takes most of a minute). The copy's files that name the study's
    folder are made to name `out`. Returns the paths, as build() does."""
    kind = (stage, groups, hard, speakers_only, long)
    if kind not in _built:
        if not _kept:
            _kept.append(tempfile.mkdtemp(prefix="qualcite-synthetic-once-"))
            atexit.register(shutil.rmtree, _kept[0], True)
        once = os.path.join(_kept[0], "s%d" % len(_built))
        build(once, stage, quiet=True, groups=groups, hard=hard, speakers_only=speakers_only, long=long)
        _built[kind] = once
    src, out = _built[kind], os.path.abspath(out)
    if os.path.exists(out) and os.listdir(out):
        if not os.path.exists(os.path.join(out, MARKER)):
            sys.exit("%s is not empty and was not made by this script; choose another --out." % out)
        shutil.rmtree(out)
    elif os.path.exists(out):
        os.rmdir(out)
    shutil.copytree(src, out)
    pairs = []
    for old, new in ((src, out), (src.lower(), out.lower())):
        pairs += [(old.encode("utf-8"), new.encode("utf-8")),
                  (json.dumps(old)[1:-1].encode("utf-8"), json.dumps(new)[1:-1].encode("utf-8"))]
    for folder, _, files in os.walk(out):
        for name in files:
            if not name.lower().endswith(TEXT_KINDS):
                continue
            path = os.path.join(folder, name)
            with open(path, "rb") as f:
                data = was = f.read()
            for old, new in pairs:
                data = data.replace(old, new)
            if data != was:
                st = os.stat(path)
                with open(path, "wb") as f:
                    f.write(data)
                os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))      # as it was, but for the path
    if not quiet:
        print("a copy of the synthetic study (%s) in %s" % (stage, out))
    return paths(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the synthetic study Qualcite is tested on.")
    ap.add_argument("--out", default=os.path.join(ROOT, "scratch", "synthetic"))
    ap.add_argument("--stage", choices=STAGES, default="anonymised")
    ap.add_argument("--harder", action="store_true", help="add the two harder interviews (what a scan cannot "
                    "see, and mishearings)")
    ap.add_argument("--long", action="store_true", help="add the interview with long turns (for tidying in "
                    "pieces shorter than a turn)")
    a = ap.parse_args(argv)
    p = build(a.out, a.stage, hard=a.harder, long=a.long)
    print("Project root:  %s" % p["root"])
    print("Locked store:  %s" % p["locked"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
