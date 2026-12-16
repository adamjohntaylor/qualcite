#!/usr/bin/env python3
"""dialogue.py - Gatehouse's dialogue and *Write the prompt* (docs/DESIGN.md section 18,
step 2; Adam's decisions 1 to 8).

The dialogue's only product is a prompt. The researcher and the outside AI work one out
together; the researcher copies it into a subscription AI, which does the work on the
anonymised collection; every prompt ends with a return form fixed here, so the answer
pastes back into Qualcite.

WHAT IS SENT, EVERY TIME: Gatehouse's instructions for the kind of prompt, the study's
description as the researcher typed it, the codebook and numbers about the collection
(all read from the AI export or Gatehouse's own folder), and the dialogue so far.
TRANSCRIPT TEXT is sent only where the researcher adds it (a named interview, or the
passages already coded to a code), with its words counted before the send, and never while
the AI export is held (holds.json, written by the main program).

WHAT IS KEPT: each dialogue in a folder of its own under <project>/gatehouse/dialogues,
dated: dialogue.json (what was sent and said, and the numbers the provider charged by),
and each prompt written from it (prompt-<when>.md, the prompt as it is to be copied, and
prompt-<when>.json, its parts). What the main program's paste box keeps of an answer goes
beside them. Nothing is checked against the transcripts (decision 7).

This file reads only the AI export and Gatehouse's own folder; it connects to nothing
(outside.py does, for it). Standard library only.
"""
import json
import os
import re
import sys
import threading
import time

sys.dont_write_bytecode = True

KINDS = {
    "themes": "Theme development",
    "question": "A question of the data",
    "codebook": "Reorganising the codebook",
    "coding": "Improving the coding prompt",
}
FORM_OF = {"themes": "themes", "question": "themes", "codebook": "codebook", "coding": "coding"}
DIALOGUES = "dialogues"
STUDY_FILE = "study.md"
STUDY_LIMIT = 6000                  # characters of the study's description
SAY_LIMIT = 20000                   # characters the researcher may type in one turn
PROMPT_LIMIT = 200000               # characters of a prompt as edited
MAX_DIALOGUE = 8000                 # tokens the AI may write in a turn of the dialogue
MAX_PROMPT = 16000                  # tokens it may write for the prompt itself
TIMEOUT = 300                       # seconds: a long answer takes a while
NAME_RE = re.compile(r"^[0-9]{8}-[0-9]{6}-[a-z]+$")
STAMP_RE = re.compile(r"^[0-9]{8}-[0-9]{6}$")
TURN_RE = re.compile(r"^#(\d+) (\S+) ([PR]) (.*?): ", re.M)


class Refused(Exception):
    """Plain language for the page."""


def words(text):
    return len(str(text or "").split())


def stamp(t=None):
    return time.strftime("%Y%m%d-%H%M%S", time.localtime(t))


# --------------------------------------------------------------------------
# the AI export, read only
# --------------------------------------------------------------------------
class Export:
    """What the main program wrote for an outside AI: turns/<interview>.txt, codebook.md,
    HOW-TO-CODE.md, and for Gatehouse about.json (groups, coded passages) and
    holds.json (whether transcript text may be sent)."""

    def __init__(self, folder):
        self.folder = folder

    def _read(self, *parts):
        try:
            with open(os.path.join(self.folder, *parts), encoding="utf-8") as f:
                return f.read()
        except (OSError, UnicodeDecodeError):
            return None

    def _json(self, name):
        text = self._read(name)
        try:
            d = json.loads(text) if text else None
        except ValueError:
            return None
        return d if isinstance(d, dict) else None

    def files(self):
        try:
            names = os.listdir(os.path.join(self.folder, "turns"))
        except OSError:
            return {}
        out = {}
        for n in names:
            if n.lower().endswith(".txt"):
                out[n[:-4]] = n
        return out

    def interview(self, name):
        """(the interview's name as its file says, its text without the header lines), or None."""
        file = self.files().get(name)
        text = self._read("turns", file) if file else None
        if text is None:
            return None
        first, _, rest = text.partition("\n")
        said = first[len("SOURCE "):].strip() if first.startswith("SOURCE ") else name
        m = TURN_RE.search(rest)
        return said, (rest[m.start():] if m else rest).strip() + "\n"

    def numbers(self):
        """The collection in numbers: per interview, its group, turns and words."""
        about = self._json("about.json") or {}
        group_of = {}
        for x in about.get("interviews") or []:
            if isinstance(x, dict) and x.get("name"):
                group_of[str(x["name"])] = str(x.get("group") or "")
        out = []
        for key in sorted(self.files()):
            got = self.interview(key)
            if got is None:
                continue
            said, text = got
            turns = TURN_RE.findall(text)
            parts = TURN_RE.split(text)
            p_words = 0
            for i in range(1, len(parts) - 4, 5):         # n, time, P/R, speaker, body
                if parts[i + 2] == "P":
                    p_words += words(parts[i + 4])
            out.append({"name": said, "key": key, "group": group_of.get(said, ""), "turns": len(turns),
                        "participant_turns": len([t for t in turns if t[2] == "P"]),
                        "words": words(text), "participant_words": p_words})
        return out

    def groups(self):
        about = self._json("about.json") or {}
        return [{"code": str(g.get("code") or ""), "label": str(g.get("label") or "")}
                for g in about.get("groups") or [] if isinstance(g, dict)]

    def codebook(self):
        return (self._read("codebook.md") or "").strip()

    def coding_brief(self):
        return (self._read("HOW-TO-CODE.md") or "").strip()

    def codes(self):
        """Each code with its coded passages, as the main program wrote them."""
        about = self._json("about.json") or {}
        out = []
        for c in about.get("codes") or []:
            if not isinstance(c, dict) or not c.get("code"):
                continue
            ps = [p for p in c.get("passages") or [] if isinstance(p, dict) and p.get("text")]
            out.append({"code": str(c["code"]), "description": str(c.get("description") or ""), "passages": ps,
                        "words": sum(words(p["text"]) for p in ps)})
        return out

    def code(self, path):
        for c in self.codes():
            if c["code"] == path:
                return c
        return None

    def written(self):
        try:
            return int(os.path.getmtime(os.path.join(self.folder, "codebook.md")))
        except OSError:
            return 0

    def held(self):
        """Why transcript text may not be sent now, or "" if it may (decision 5). What
        holds an export holds it; with no word from the main program it is held."""
        h = self._json("holds.json")
        if h is None:
            return ("Qualcite has not said whether the AI export may be sent. In Qualcite, under Coding by an "
                    "outside AI, click Write the AI export, then try again.")
        try:
            rows, sugg = int(h.get("rows not reviewed", 1)), int(h.get("suggestions not decided", 1))
        except (TypeError, ValueError):
            rows, sugg = 1, 1
        why = []
        if rows:
            why.append("%d row%s the local model added to the table still need%s checking"
                       % (rows, "" if rows == 1 else "s", "s" if rows == 1 else ""))
        if sugg:
            why.append("%d suggestion%s from the local model need%s a decision"
                       % (sugg, "" if sugg == 1 else "s", "s" if sugg == 1 else ""))
        if why:
            return ("Transcript text cannot be sent now: %s. Settle %s in step 3 of Qualcite's Workflow page. "
                    "A dialogue that sends no transcript text can go on." % (" and ".join(why),
                                                                            "it" if len(why) == 1 and (rows + sugg) == 1 else "them"))
        return ""


# --------------------------------------------------------------------------
# what the outside AI is told, and the return forms Qualcite adds
# --------------------------------------------------------------------------
RULES = """You are helping a qualitative researcher write a prompt. The researcher will copy the prompt into
another AI, which has the whole anonymised interview collection and will do the work the prompt asks for.
Your part is the dialogue that shapes that prompt, and then the prompt itself.

- You do not do the analysis yourself and you do not answer questions of the data. Where you have been
  shown transcript text, it is so that you can see what the data is like and write a better prompt.
- Ask what you need to know: the purpose, the lens or theory, which interviews or groups, what counts as
  evidence, what the researcher already thinks, and what the result is for.
- Be brief. One or two questions at a time. Say plainly when you think the prompt is ready to be written.
- The transcripts are anonymised. Participants are known by codes (such as P3 or SL2). Never ask for, guess
  or use a real name.
- Qualcite adds a fixed return form to the end of every prompt so that the answer can be pasted back into
  Qualcite. Do not write a return form of your own and do not describe one.
"""

KIND_RULES = {
    "themes": """The prompt to be written: THEME DEVELOPMENT. The other AI is to read the anonymised interviews and
develop themes (patterns of shared meaning, not topic summaries), with memos and notes where useful, each
theme grounded in cited passages. Help the researcher settle the research question, the analytic approach,
how far existing codes should shape the themes, and what to do with contrasting cases.""",
    "question": """The prompt to be written: A QUESTION OF THE DATA. The other AI is to answer one question the
researcher has of the anonymised interviews, as memos or notes grounded in cited passages. Help the researcher
make the question answerable from interview data: what would count as evidence, which interviews or groups,
and how to treat absence and disagreement.""",
    "codebook": """The prompt to be written: REORGANISING THE CODEBOOK. The other AI is to propose changes to the
codebook (new codes, renamed codes, new descriptions, codes moved under others, two codes made one), reading
the anonymised interviews and the codings as they stand. No change may remove a coding. Help the researcher say
what is wrong with the codebook now and what a better one would let them do.""",
    "coding": """The prompt to be written: AN IMPROVED CODING PROMPT. The other AI is to code the anonymised
interviews into the project's codebook. Qualcite's present instructions for that job are below under "The
present coding instructions". Help the researcher improve them: what is coded too much or too little, how codes
are to be told apart, the unit of coding, and what to flag. The coding itself must still come back in the form
Qualcite's import reads.""",
}

WRITE_NOW = """Write the prompt now, from the dialogue above.

- Write only the prompt, ready to be pasted into another AI. No preface, no comment after it.
- Address the other AI directly. Make it complete in itself: it will not see this dialogue.
- Say what material it has: the anonymised collection, one file per interview, and the codebook.
- Do not write a return form or say how to lay out the answer: Qualcite adds that to the end of the prompt."""

FORMS = {
    "themes": """## How to give your answer (fixed by Qualcite; do not change it)

The material: the anonymised interviews are the files turns/<interview>.txt of the folder ai_export (each turn
is numbered, with its time, P for a participant or R for a researcher, and the speaker's code), and the
codebook is ai_export/codebook.md. The researcher has attached them or connected the folder.

When you have finished, give your answer as ONE block of JSON, exactly in this form, and nothing after it:

```json
{
 "qualcite": "themes-1",
 "entries": [
  {"kind": "theme",
   "heading": "A short heading",
   "summary": "A brief summary in a sentence or two.",
   "body": "The full account, in as many paragraphs as it needs. Separate paragraphs with a blank line.",
   "passages": [
    {"participant": "P3", "time": "00:12:41", "quote": "the words quoted, copied exactly from the turn"}
   ]}
 ]
}
```

- "kind" is "theme", "memo" or "note".
- Each cited passage names the participant by the code the transcript gives (such as P3), the time of the
  turn as the transcript gives it (hh:mm:ss), and the words quoted, copied exactly. Never a real name.
- The researcher pastes this block into Qualcite, which keeps it and shows it on the project's site.""",

    "codebook": """## How to give your answer (fixed by Qualcite; do not change it)

The material: the anonymised interviews are the files turns/<interview>.txt of the folder ai_export, and the
codebook, with how often each code is used, is ai_export/codebook.md. The researcher has attached them or
connected the folder.

When you have finished, give the changes as ONE block of JSON, exactly in this form, and nothing after it:

```json
{
 "qualcite": "codebook-1",
 "changes": [
  {"change": "new", "code": "Parent > New code", "description": "what belongs here"},
  {"change": "rename", "code": "Parent > Old name", "to": "New name"},
  {"change": "describe", "code": "Parent > Code", "description": "the new description"},
  {"change": "move", "code": "Parent > Code", "under": "Other parent"},
  {"change": "merge", "code": "Parent > Code", "into": "Parent > Other code"}
 ]
}
```

- "code" is a code's full path as the codebook gives it, levels joined by " > ".
- "rename" gives the new last part of the name only. "move" names the parent to go under ("" for the top).
  "merge" makes two codes one: the codings of "code" go to "into", and "code" is then empty.
- No change removes a coding. Qualcite applies the changes at once, after keeping a copy of the codebook and
  its codings that the researcher can go back to.""",

    "coding": """## How to give your answer (fixed by Qualcite; do not change it)

The material: connect the project folder. The anonymised interviews are ai_export/turns/<interview>.txt and
the codebook is ai_export/codebook.md; ai_export/codings.template.json shows the form of the answer.

Write one file, ai_export/codings.json, and nothing else, in exactly this form:

```json
{
 "codebook": [
  {"code": "Parent > Child", "description": "what belongs here"}
 ],
 "codings": [
  {"source": "<interview name>", "t": "00:08:28", "from": "first words of the passage",
   "to": "its last words", "codes": ["Parent > Child"], "note": "optional reason, or a flag"}
 ]
}
```

- "code" is the full path, levels joined by " > ". Every code used must be in the project's codebook already
  or be listed in "codebook" here: any other is refused.
- A passage is found by its turn ("t", the turn's time, or "n", its number) and its words: "from" and "to"
  are its first and last few words, copied exactly from that turn; or "quote" is the whole passage when it is
  short; or "whole": true takes the whole turn. Code participants' turns only.
- The researcher then imports the file in Qualcite (Workflow page, Coding by an outside AI).""",
}


def form_for(kind):
    return FORMS[FORM_OF[kind]]


# --------------------------------------------------------------------------
# a dialogue
# --------------------------------------------------------------------------
def _cost(prices, usage):
    """US dollars for one answer, from the provider's usage numbers and the prices of
    section 6 of the start prompt. None where the model's prices are not known."""
    if not prices:
        return None
    inp = int(usage.get("input_tokens") or 0)
    write = int(usage.get("cache_creation_input_tokens") or 0)
    read = int(usage.get("cache_read_input_tokens") or 0)
    out = int(usage.get("output_tokens") or 0)
    p = prices
    if "over" in p and inp + write + read > p["over"]["above"]:
        p = p["over"]
    return round((inp * p["in"] + write * p["write"] + read * p["read"] + out * p["out"]) / 1e6, 6)


class Dialogues:
    """The dialogues kept in Gatehouse's own folder."""

    def __init__(self, own, export):
        self.own, self.export = own, Export(export)
        self.root = os.path.join(own, DIALOGUES)
        self.lock = threading.Lock()

    # -- files -----------------------------------------------------------
    def _write(self, path, text):
        tmp = path + ".part"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)

    def _folder(self, did):
        if not NAME_RE.match(str(did or "")):
            raise Refused("No such dialogue.")
        path = os.path.join(self.root, did)
        if not os.path.isfile(os.path.join(path, "dialogue.json")):
            raise Refused("No such dialogue.")
        return path

    def load(self, did):
        with open(os.path.join(self._folder(did), "dialogue.json"), encoding="utf-8") as f:
            return json.load(f)

    def save(self, d):
        self._write(os.path.join(self.root, d["id"], "dialogue.json"), json.dumps(d, ensure_ascii=False, indent=1))

    # -- the study's description ----------------------------------------
    def study(self):
        try:
            with open(os.path.join(self.own, STUDY_FILE), encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            return ""

    def set_study(self, text):
        text = str(text or "").replace("\r\n", "\n").strip()
        if len(text) > STUDY_LIMIT:
            raise Refused("The description is longer than %d characters. Shorten it." % STUDY_LIMIT)
        self._write(os.path.join(self.own, STUDY_FILE), text + "\n" if text else "")
        return text

    # -- what the page lists --------------------------------------------
    def listing(self):
        out = []
        try:
            names = sorted(os.listdir(self.root), reverse=True)
        except OSError:
            names = []
        for n in names:
            if not NAME_RE.match(n):
                continue
            try:
                d = self.load(n)
            except (Refused, OSError, ValueError):
                continue
            out.append({"id": n, "kind": d.get("kind"), "started": d.get("started"),
                        "turns": len([m for m in d.get("messages", []) if m.get("role") == "user"]),
                        "prompts": len(d.get("prompts") or []), "cost": d.get("cost")})
        return out

    def material(self):
        """What may be added to a dialogue: interviews and codes, in words; and whether held."""
        return {"interviews": [{"name": x["name"], "group": x["group"], "words": x["words"]}
                               for x in self.export.numbers()],
                "codes": [{"code": c["code"], "passages": len(c["passages"]), "words": c["words"]}
                          for c in self.export.codes() if c["passages"]],
                "held": self.export.held(), "study": self.study()}

    # -- starting, adding, removing --------------------------------------
    def new(self, kind, provider, model):
        if kind not in KINDS:
            raise Refused("Choose a kind of prompt.")
        os.makedirs(self.root, exist_ok=True)
        with self.lock:
            did = "%s-%s" % (stamp(), kind)
            while os.path.exists(os.path.join(self.root, did)):
                time.sleep(1)
                did = "%s-%s" % (stamp(), kind)
            os.makedirs(os.path.join(self.root, did))
            d = {"id": did, "kind": kind, "started": int(time.time()), "provider": provider, "model": model,
                 "messages": [], "pending": [], "prompts": [], "cost": 0.0,
                 "usage": {"input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
                           "output_tokens": 0}}
            self.save(d)
        return d

    def add(self, did, what, name):
        d = self.load(did)
        if what == "interview":
            got = self.export.interview(name)
            if got is None:
                raise Refused("That interview is not in the AI export.")
            item = {"what": "interview", "name": got[0], "key": name, "words": words(got[1])}
        elif what == "code":
            c = self.export.code(name)
            if c is None or not c["passages"]:
                raise Refused("No passages are coded to that code in the AI export.")
            item = {"what": "code", "name": c["code"], "words": c["words"], "passages": len(c["passages"])}
        else:
            raise Refused("Add an interview or the passages of a code.")
        if any(p["what"] == item["what"] and p["name"] == item["name"] for p in d["pending"]):
            raise Refused("That is added already.")
        d["pending"].append(item)
        self.save(d)
        return d

    def drop(self, did, index):
        d = self.load(did)
        try:
            d["pending"].pop(int(index))
        except (ValueError, IndexError, TypeError):
            raise Refused("Nothing to remove there.")
        self.save(d)
        return d

    # -- what is sent -----------------------------------------------------
    def _added_text(self, item):
        if item["what"] == "interview":
            got = self.export.interview(item.get("key") or item["name"])
            if got is None:
                raise Refused("The interview %s is no longer in the AI export. Remove it and add it again."
                              % item["name"])
            return "=== Interview %s (anonymised) ===\n%s" % (got[0], got[1])
        c = self.export.code(item["name"])
        if c is None:
            raise Refused("The code %s is no longer in the AI export. Remove it and add it again." % item["name"])
        lines = ["=== Passages coded to %s (anonymised) ===" % c["code"]]
        if c["description"]:
            lines.append("Description: %s" % c["description"])
        for p in c["passages"]:
            lines.append("[%s, turn %s, %s] %s" % (p.get("source", ""), p.get("n", ""), p.get("t", ""), p["text"]))
        return "\n\n".join(lines) + "\n"

    def system(self, kind):
        """What does not change within a dialogue: sent first, so that it can be read back."""
        ex = self.export
        nums = ex.numbers()
        lines = ["Interviews in the collection: %d. Words in all: %d, of which participants': %d."
                 % (len(nums), sum(x["words"] for x in nums), sum(x["participant_words"] for x in nums))]
        groups = ex.groups()
        if groups:
            lines.append("Participant groups: " + "; ".join(
                ("%s (%s)" % (g["code"], g["label"]) if g["label"] else g["code"]) for g in groups))
        lines.append("Each interview: name, group, turns (participants'), words (participants'):")
        for x in nums:
            lines.append("- %s, %s, %d (%d), %d (%d)" % (x["name"], x["group"] or "no group", x["turns"],
                                                         x["participant_turns"], x["words"], x["participant_words"]))
        context = ["# The study, as the researcher describes it", self.study() or "(The researcher has not described it.)",
                   "# The codebook", ex.codebook() or "(No codebook has been written yet.)",
                   "# The collection, in numbers", "\n".join(lines)]
        if kind == "coding":
            context += ["# The present coding instructions", ex.coding_brief() or "(None written yet.)"]
        return [{"type": "text", "text": RULES + "\n" + KIND_RULES[kind]},
                {"type": "text", "text": "\n\n".join(context)}]

    def preview(self, did, say=""):
        """The words a send would carry, before it is sent (decision 4)."""
        d = self.load(did)
        new = sum(p["words"] for p in d["pending"])
        before = sum(m.get("transcript_words", 0) for m in d["messages"])
        return {"typed": words(say), "transcript_new": new, "transcript_before": before,
                "held": self.export.held() if d["pending"] else ""}

    def _messages(self, d):
        return [{"role": m["role"], "content": m["content"]} for m in d["messages"]]

    def _answer(self, outside, body):
        r = outside.call("POST", "/v1/messages", body)
        text = "\n\n".join(str(b.get("text") or "") for b in (r.get("content") or [])
                           if isinstance(b, dict) and b.get("type") == "text").strip()
        if not text:
            raise Refused("The outside AI sent back no text. Nothing was kept of this send.")
        u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
        usage = {k: int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens",
                                                 "cache_read_input_tokens", "output_tokens")}
        return text, usage, str(r.get("stop_reason") or ""), str(r.get("model") or "")

    def _count(self, d, usage, prices):
        for k in usage:
            d["usage"][k] = int(d["usage"].get(k, 0)) + usage[k]
        c = _cost(prices, usage)
        if c is not None:
            d["cost"] = round(float(d.get("cost") or 0) + c, 6)
        return c

    def send(self, did, say, outside, model, prices):
        """One turn: what the researcher typed, with any transcript text added, sent as typed."""
        say = str(say or "").replace("\r\n", "\n").strip()
        if len(say) > SAY_LIMIT:
            raise Refused("That is longer than %d characters. Shorten it." % SAY_LIMIT)
        with self.lock:
            d = self.load(did)
            if d["messages"] and d["messages"][-1]["role"] == "user":
                d["messages"].pop()                        # a send that got no answer is not kept
            if not say and not d["pending"]:
                raise Refused("Type something to send, or add transcript text.")
            if d["pending"]:
                why = self.export.held()
                if why:
                    raise Refused(why)
            parts, n = [], 0
            for item in d["pending"]:
                parts.append(self._added_text(item))
                n += item["words"]
            content = ""
            if parts:
                content = "Transcript text the researcher has added (anonymised):\n\n" + "\n".join(parts) + "\n"
            content += ("The researcher writes:\n" + say) if say else "The researcher has added this without comment."
            msg = {"role": "user", "content": content, "said": say, "added": d["pending"],
                   "transcript_words": n, "sent": int(time.time())}
            body = {"model": model, "max_tokens": MAX_DIALOGUE, "system": self.system(d["kind"]),
                    "messages": self._messages(d) + [{"role": "user", "content": content}],
                    "cache_control": {"type": "ephemeral"}}
            text, usage, stop, said_model = self._answer(outside, body)
            cost = self._count(d, usage, prices)
            d["messages"].append(msg)
            d["messages"].append({"role": "assistant", "content": text, "usage": usage, "cost": cost,
                                  "model": said_model or model, "stop": stop, "when": int(time.time())})
            d["pending"] = []
            d["model"] = model
            self.save(d)
        return d

    def write_prompt(self, did, outside, model, prices):
        """*Write the prompt*: the AI writes it from the dialogue; Qualcite adds the return form."""
        with self.lock:
            d = self.load(did)
            if not [m for m in d["messages"] if m["role"] == "assistant"]:
                raise Refused("Send at least one turn of the dialogue first.")
            if d["messages"][-1]["role"] == "user":
                d["messages"].pop()
            body = {"model": model, "max_tokens": MAX_PROMPT, "system": self.system(d["kind"]),
                    "messages": self._messages(d) + [{"role": "user", "content": WRITE_NOW}],
                    "cache_control": {"type": "ephemeral"}}
            text, usage, stop, said_model = self._answer(outside, body)
            cost = self._count(d, usage, prices)
            when = stamp()
            while any(p["stamp"] == when for p in d["prompts"]):
                time.sleep(1)
                when = stamp()
            p = {"stamp": when, "written": int(time.time()), "usage": usage, "cost": cost,
                 "model": said_model or model, "stop": stop, "form": FORM_OF[d["kind"]], "edited": False}
            d["prompts"].append(p)
            self._keep_prompt(d, p, text)
            self.save(d)
        return d, self.prompt(did, when)

    def _keep_prompt(self, d, p, body):
        folder = os.path.join(self.root, d["id"])
        whole = body.rstrip() + "\n\n" + form_for(d["kind"]) + "\n"
        self._write(os.path.join(folder, "prompt-%s.json" % p["stamp"]), json.dumps(
            {"dialogue": d["id"], "stamp": p["stamp"], "kind": d["kind"], "written": p["written"],
             "form": FORM_OF[d["kind"]], "body": body.rstrip() + "\n", "edited": p["edited"]},
            ensure_ascii=False, indent=1))
        self._write(os.path.join(folder, "prompt-%s.md" % p["stamp"]), whole)

    def prompt(self, did, when):
        if not STAMP_RE.match(str(when or "")):
            raise Refused("No such prompt.")
        folder = self._folder(did)
        try:
            with open(os.path.join(folder, "prompt-%s.json" % when), encoding="utf-8") as f:
                p = json.load(f)
        except (OSError, ValueError):
            raise Refused("No such prompt.")
        return {"dialogue": did, "stamp": when, "body": p.get("body", ""), "form": FORMS[p.get("form", "themes")],
                "edited": bool(p.get("edited")), "written": p.get("written")}

    def edit_prompt(self, did, when, body):
        """The researcher's edits to a prompt. The return form is not part of what is edited
        and is added again, unchanged (decision 8)."""
        body = str(body or "").replace("\r\n", "\n").strip()
        if not body:
            raise Refused("The prompt is empty. Nothing was saved.")
        if len(body) > PROMPT_LIMIT:
            raise Refused("The prompt is longer than %d characters." % PROMPT_LIMIT)
        with self.lock:
            d = self.load(did)
            p = [x for x in d["prompts"] if x["stamp"] == when]
            if not p:
                raise Refused("No such prompt.")
            p[0]["edited"] = True
            self._keep_prompt(d, p[0], body)
            self.save(d)
        return self.prompt(did, when)

    def kept(self):
        """How many prompts are kept: for the page."""
        return sum(x["prompts"] for x in self.listing())
