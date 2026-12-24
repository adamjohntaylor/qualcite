#!/usr/bin/env python3
"""tidy.py - the checks on tidied wording (docs/DESIGN-history.md section 16).

A language model on this computer tidies the wording. Nothing it returns is kept
on trust: every answer is put to the checks here, and an answer that fails any of
them is set aside and Zoom's own wording stands. Each check has a name, and the
name is what the report of a run counts by:

    an answer that can be used     there is an answer, and it has a row for the passage
    answer within its length       the model was not cut off by its limit of length
    cues accounted for             no row is empty or runs across a change of speaker
    placeholders intact            every token (@@M3@@) and marker ([...]) is there, the same
                                   number of times, and none has been invented
    shrinkage within bound         at least 60% of the words remain
    nothing left out               no more than a quarter of the spoken words are missing
    nothing added                  no more than a quarter of the answer's words are new
    negations kept                 the same negations, the same number of times
    numbers and quantities kept    the same numbers and quantities, written as they were said
    no new capitalised word        no capitalised word that was not in the passage (a name)
    alignment with the recording   the order of the words is close enough to the passage's
                                   to keep the transcript in step with its recording
    no run of new words            no more than three words in a row that the passage does not
                                   have at that place (a share cannot see one sentence added
                                   to a long passage; this counts)
    a short passage kept as said   in a passage under eight words, where a share means
                                   nothing: no more than one new word, and at least half
                                   of its words still there, in order

Built in step 1 of version 3 from the checks measured in Phase 0
(tools/phase0_model_test.py, which now uses these). The tidying itself, its
prompt and the pieces it works in are step 4 (app/tidying.py). Nothing here speaks
to a model.

Since step 3 (2.9.8) the placeholders are made and taken off here as well:

    hide    every wording of the table in a normalised passage goes behind a token
            (@@M3@@) before the passage is shown to the model, so the model cannot
            respell, drop or "correct" a name the researcher has settled;
    show    the tokens of an answer that passed the checks are put back as the
            wordings they stood for.

Standard library only; app/pipeline/nvivo_build.py, which it uses, needs no package.
"""
import difflib
import hashlib
import importlib.util
import json
import os
import re
import sys
from collections import Counter

sys.dont_write_bytecode = True
APP_DIR = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.join(APP_DIR, "pipeline")

NEGATIONS = {"not", "no", "never", "none", "nobody", "nothing", "nowhere", "neither", "nor", "without", "cannot"}
NUMBER_WORDS = set("""two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen
seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million half
dozen double twice""".split())
CODE_RX = re.compile(r"@@M\d+@@")
SHRINK, ALIGN, LONG_ENOUGH = 0.6, 0.6, 8     # the bounds measured in Phase 0; a passage under 8 words is too short for a share
# Added in step 4 (2.9.13), settled on the answers the real models gave in Phase 0 (docs/DESIGN-history.md section 16,
# "Step 4 as built"): in 269 faithful answers the longest run of new words was 1; the one answered question had 27.
RUN, SHORT_NEW = 3, 1
NEW_RUN, SHORT = "no run of new words", "a short passage kept as said"
UNUSABLE, CUT_OFF = "an answer that can be used", "answer within its length"
CHECKS = (UNUSABLE, CUT_OFF, "cues accounted for", "placeholders intact", "shrinkage within bound", "nothing left out",
          "nothing added", "negations kept", "numbers and quantities kept", "no new capitalised word",
          "alignment with the recording", NEW_RUN, SHORT)
_NB = []


def nb():
    """app/pipeline/nvivo_build.py, loaded as a module."""
    if not _NB:
        spec = importlib.util.spec_from_file_location("qualcite_turns", os.path.join(PIPE, "nvivo_build.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _NB.append(mod)
    return _NB[0]


def words(s):
    """The spoken words of a passage: tokens and markers are not words."""
    return nb().tokens(CODE_RX.sub(" ", nb().BRACKET_RE.sub(" ", s)))


def special(tokens, kind):
    if kind == "neg":
        return Counter(t for t in tokens if t in NEGATIONS or t.endswith("n't"))
    return Counter(t for t in tokens if t in NUMBER_WORDS or t[0].isdigit())


def mark_of(cues):
    """One number over everything in a piece that the model must not be able to change:
    each cue's number, time, speaker and wording as it was sent."""
    return hashlib.sha256(json.dumps([[c["n"], c["start"], c["speaker"], c["text"]] for c in cues]).encode()).hexdigest()


def hide(cues, marks, codes=None):
    """The cues of a normalised passage with every wording of the table behind a token.

    `cues` and `marks` are what anonymise_vtt.normalise_cues returns: for each cue, where
    each wording of the table stands in its text ([position, what was found, what was
    written]). One token stands for one wording: wherever the same wording stands, in
    this passage or a later one of the same transcript, it gets the same token, and two
    wordings never share one. Since the passage is normalised first, the forms of one
    name are one wording by now, and so one token. `codes` ({wording: token}) carries
    the numbering on from an earlier passage of the transcript and is added to.

    Returns (the cues as the model is to see them, {token: wording} for the tokens in
    these cues). A passage that already holds something written like a token cannot be
    hidden safely and raises ValueError."""
    codes = {} if codes is None else codes
    out, used = [], {}
    for c, spans in zip(cues, marks):
        text, shift = c["text"], 0
        if CODE_RX.search(text):
            raise ValueError("The passage holds wording written like a placeholder.")
        for pos, _found, written in sorted(spans, key=lambda x: x[0]):
            if text[pos + shift:pos + shift + len(written)] != written:
                raise ValueError("The marks do not belong to this passage.")
            code = codes.setdefault(written, "@@M%d@@" % (len(codes) + 1))
            used[code] = written
            text = text[:pos + shift] + code + text[pos + shift + len(written):]
            shift += len(code) - len(written)
        out.append(dict(c, text=text))
    return out, used


def show(text, tokens):
    """A wording with its tokens put back as what they stood for ({token: wording}).
    None where it holds a token that was not given: such a wording is never used."""
    found = set(CODE_RX.findall(text))
    if not found <= set(tokens):
        return None
    return CODE_RX.sub(lambda m: tokens[m.group(0)], text)


def check_rows(chunk, rows):
    """The checks on one piece: `chunk` is its cues ({n, start, speaker, text}), `rows`
    what the model returned ([{"cue": k, "content": "..."}], cues counted from 1 within
    the piece). Returns (rows judged, why the whole piece fails or '')."""
    m = nb()
    local = [dict(c, n=k) for k, c in enumerate(chunk, 1)]
    # the wording is judged with words repeated straight away taken out (since 2.9.13): taking a stutter
    # out is what tidying is for, and a passage with many was failing "nothing left out" for doing it
    built, errors, warnings = m.validate([dict(c, text=m.destutter(c["text"])) for c in local],
                                         rows if isinstance(rows, list) else [])
    if not built:
        return [], (errors or ["no rows"])[0]
    out = []
    for r in built:
        at = "row at cue %d " % r["cue"]
        mine = [x for x in errors + warnings if x.startswith(at) or x.startswith(at.rstrip() + ":")]
        src_text = " ".join(c["text"] for c in local[r["cue"] - 1:r["last"]])
        src, got = words(m.destutter(src_text)), words(r["content"])
        fails = []
        if any("change of speaker" in x or "is empty" in x for x in mine):
            fails.append("cues accounted for")
        if Counter(CODE_RX.findall(src_text)) != Counter(CODE_RX.findall(r["content"])) or \
                any("dropped anonymisation" in x for x in mine):
            fails.append("placeholders intact")
        if len(src) >= LONG_ENOUGH and len(got) < SHRINK * len(src):
            fails.append("shrinkage within bound")
        if any("omission" in x for x in mine):
            fails.append("nothing left out")
        if any("addition" in x for x in mine):
            fails.append("nothing added")
        if special(src, "neg") != special(got, "neg"):
            fails.append("negations kept")
        if special(src, "num") != special(got, "num"):
            fails.append("numbers and quantities kept")
        if any("new capitalised" in x for x in mine):
            fails.append("no new capitalised word")
        sm = difflib.SequenceMatcher(None, src, got, autojunk=False)
        same = sum(b.size for b in sm.get_matching_blocks())
        if len(src) >= LONG_ENOUGH and sm.ratio() < ALIGN:
            fails.append("alignment with the recording")
        new = [j2 - j1 for tag, _i1, _i2, j1, j2 in sm.get_opcodes() if tag != "equal"]
        if max(new or [0]) > RUN:
            fails.append(NEW_RUN)
        if len(src) < LONG_ENOUGH and (sum(new) > SHORT_NEW or 2 * same < len(src)):
            fails.append(SHORT)
        out.append({"cue": r["cue"], "last": r["last"], "content": r["content"], "source": src_text,
                    "words": len(src), "same": same, "run": max(new or [0]), "fails": fails})
    return out, ""


def check_turn(cues, reply, finish="stop"):
    """One passage tidied as plain wording: `cues` are the cues it was made from, `reply`
    what the model wrote, `finish` why the model stopped ('length' means it was cut off).

    Returns {"text", "kept", "fails", "source", "words", "same", "run"}. `text` is the wording
    that stands: the model's where every check passed (`kept` True), otherwise the
    passage exactly as it was sent, joined from its cues. The model's wording is never
    partly used."""
    source = " ".join(c["text"] for c in cues)
    reply = " ".join(str(reply or "").split())
    out = {"text": source, "kept": False, "fails": [], "source": source, "words": len(words(source)), "same": 0, "run": 0}
    if not reply:
        out["fails"] = [UNUSABLE]
    else:
        rows, why = check_rows(cues, [{"cue": 1, "content": reply}])
        if why:
            out["fails"] = [UNUSABLE]
        else:
            out["fails"], out["same"], out["run"] = list(rows[0]["fails"]), rows[0]["same"], rows[0]["run"]
    if finish == "length":
        out["fails"].append(CUT_OFF)
    if not out["fails"]:
        out["text"], out["kept"] = reply, True
    return out
