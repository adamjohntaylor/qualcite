#!/usr/bin/env python3
"""sitebuild.py - the site: pages of the coded project, with the words as they
were spoken (docs/DESIGN.md section 15; the pages themselves are section 11).

"Build the site" writes static pages into the folder 'web' in the project's
LOCKED STORE: Overview, Corpus, Codebook, one page for each interview with its
coded passages highlighted, one page for each code with every passage coded
there, Search, Ethics and About, and, where the project has participant
groups, group filters and a Groups page that sets each code against each group.

IDENTIFIABLE SINCE 2.0.0. The project folder still holds anonymised text only.
The pages are made from the same picture of the project that qdpx.py writes
the .qdpx file from, and then restore.py puts back, in every interview, the
wording that step 3 replaced, from the record step 3 keeps in the locked
store. No AI takes part, nothing restored is written to the project folder,
and what is recorded there about a build is numbers.

NO PATH IN THE SITE. An interview's page holds the interview's id. It holds no
recording, no file name, no folder and no key. Recordings are played by the
site's own program (siteserve.py, started by Open-site.cmd in the site's
folder) from the locked store, by that id. Opened straight from index.html
the site can be read and searched, and is silent.

REPLACED WHOLE. A build is written to a folder of its own beside the site's
folder and moved into place, so a half-built site is never seen.

The pages, their names, their styles and the search are those of
qdpx-to-website's build_site.py in the AnonTranscripts kit (its group-aware
fork), and the player is media_sync.py's floating panel;
app/pipeline/README.md lists what was taken and what was left. Standard
library only.
"""
import datetime
import hashlib
import html as _html
import json
import os
import re
import shutil
import sys
import threading
import time
from collections import Counter, defaultdict
from urllib.parse import quote_plus

sys.dont_write_bytecode = True

import answers                                      # noqa: E402
import model                                        # noqa: E402
import qdpx                                         # noqa: E402
import restore                                      # noqa: E402
from text import PARA_RX, natural, parse_turns      # noqa: E402

FORMAT = 5                                          # raised when the pages themselves change, so a site built
                                                    # by an earlier Qualcite is shown as out of date
KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sitekit")
RECORD = "site.json"                                # in records/: when the site was last built, in numbers
MARKER = model.SITE_MARKER                       # in site/: says the folder is Qualcite's to replace
BUILDING, PREVIOUS = ".qualcite-building", ".qualcite-previous"   # added to the site folder's name: where a build is written, and the site it replaces
LICENCE = "https://creativecommons.org/licenses/by-nc-sa/4.0/deed.en"   # the footer's licence: a link the reader may follow, never fetched
LAUNCHER = "Open-site.cmd"                          # in the site: starts the site's own program (siteserve.py)
SERVED = (".html", ".css", ".js", ".json", ".svg")  # the kinds of file a site holds; nothing else is ever served
# What a turn's page says of a correction made to it (edits.py)
EDIT_TAG = {"crossed": ("corrected", "You corrected this turn against the recording."),
            "held": ("corrected: held", "Your correction is shown here and kept in the locked store. It has not "
                     "reached the anonymised project: it brings in a word your table does not know. Decide it in "
                     "step 3 of Qualcite."),
            "ignored": ("corrected: on this site only", "Your correction is shown here and kept in the locked "
                        "store. You chose not to take it to the anonymised project."),
            "aside": ("a correction was set aside", "You corrected this turn, and it is no longer the turn it was: "
                      "it has been cut differently since, or the run has not yet made this interview's twin "
                      "again. The turn is shown as the project has it now; click Correct to see your earlier "
                      "wording and use it again.")}
SEP = " > "
RSEP = " &rsaquo; "
RGB_RX = re.compile(r"^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$")
SLUG_RX = re.compile(r"[^A-Za-z0-9]+")
AI_RX = re.compile(r"auto|\bAI\b", re.I)
_LOCKS, _LOCKS_GUARD = {}, threading.Lock()

# --------------------------------------------------------------------------
# The words of the Ethics and About pages: a neutral template, the researcher's
# to edit for each project (Adam, 2026-11-28). Kept in the project file once
# edited; until then the template is what the site shows.
# --------------------------------------------------------------------------
PLACEHOLDER = "Replace this paragraph."
DEFAULT_TEXT = {
    "title": "",
    "lede": "The interviews of this project as they were spoken, the codebook, and every coded passage, linked "
            "to one another.",
    "ethics": (
        "## This site holds real names\n"
        "The transcripts on this site show the words as they were spoken: the names of people, organisations and "
        "places are the real ones, and the recordings are the real recordings. The site is kept in the project's "
        "locked store with the raw transcripts, for the research team's own use on the researcher's computer. It "
        "is not to be published or shared. Nothing from it, text or picture of the screen, is to be pasted "
        "into or shown to an AI.\n\n"
        "## How the text was made\n"
        "Before any analysis, the researcher replaced the names of people, organisations and places, and other "
        "details that could point to a person, using an Anonymisation Table. Tidying of the wording and any "
        "coding by an AI were done on that anonymised text only. The real wording was put back for these pages "
        "afterwards, on the researcher's computer, by a program that keeps a record of each replacement. No AI "
        "took part in that step, and none has read these pages.\n\n"
        "Where a replacement could not be traced back with certainty, its marker is left in square brackets. "
        "The recording beside the text is the authority: check a passage against it before quoting, and "
        "correct the text on the page where it is wrong.\n\n"
        "## Recordings\n"
        "The recordings are not part of this site's pages. They stay in their own folder of the locked store "
        "and are played from there when the site is started with Open-site. The pages hold no recording and "
        "nothing that says where one is kept.\n\n"
        "## Ethics approval\n"
        "[Name the committee that approved the study, the approval number, and what participants consented to. "
        + PLACEHOLDER + "]\n\n"
        "## Use of AI\n"
        "[Say whether an AI was used, and for what. In Qualcite an AI reads anonymised text only: it never sees a "
        "raw transcript, a recording, the Anonymisation Table or this site. " + PLACEHOLDER + "]\n"),
    "about": (
        "## What this site is\n"
        "The project as a site: every interview with its real wording, the codebook, and every coded passage, "
        "linked to one another. It was built by Qualcite, and is kept in the project's locked store. Started on "
        "the researcher's computer it shows the project as it is now, plays the recordings, passages can be "
        "coded on it, and a turn can be corrected against its recording. Opened straight from its folder it "
        "shows the project as it stood on the date at the foot of each page.\n\n"
        "## Finding your way\n"
        "- Corpus lists the interviews. Open one to read it with its coded passages highlighted. Hold the pointer "
        "over a highlight to see its codes.\n"
        "- Codebook shows the codes as a tree. Open a code to read every passage coded with it, each with a link "
        "back to its place in the interview.\n"
        "- Groups, where the project has participant groups, sets each code against each group.\n"
        "- Search finds words, phrases, and words near one another, across all the interviews.\n\n"
        "## Recordings\n"
        "Started with Open-site in its folder, each interview plays against its recording: click a timestamp to "
        "play from there. Opened straight from index.html, the site can be read and searched but is silent. The Ethics page "
        "says why.\n"),
}
# The words a read-only copy (a bundle, bundle.py, 3.4.0) uses in place of the template's, where the
# researcher has not written their own: the template's say "Open-site" and "the locked store", which
# are untrue of a copy on another computer.
BUNDLE_TEXT = {
    "ethics": (
        "## This site holds real names\n"
        "The transcripts on this site show the words as they were spoken: the names of people, organisations and "
        "places are the real ones, and the recordings are the real recordings. This is a read-only copy, made for "
        "the people named at the top of each page, under the ethics approval named there. It is not to be copied, "
        "passed on or published. Nothing from it, text or picture of the screen, is to be pasted into or shown to "
        "an AI.\n\n"
        + DEFAULT_TEXT["ethics"].split("## Recordings\n")[0].split("## How the text was made\n")[1].join(
            ["## How the text was made\n", ""]).replace(", and correct the text on the page where it is wrong.", ".") + 
        "## Recordings\n"
        "The recordings are in this copy's own folder, beside its pages. Click a time beside a turn to play the "
        "recording from there.\n\n"
        "## Ethics approval\n"
        "[Name the committee that approved the study, the approval number, and what participants consented to. "
        + PLACEHOLDER + "]\n\n"
        "## Use of AI\n"
        "[Say whether an AI was used, and for what. In Qualcite an AI reads anonymised text only: it never sees a "
        "raw transcript, a recording, the Anonymisation Table or this site. " + PLACEHOLDER + "]\n"),
    "about": (
        "## What this site is\n"
        "A read-only copy of the project's site: every interview with its real wording, the codebook, and every "
        "coded passage, linked to one another, with the recordings. It was made by Qualcite on the date at the "
        "foot of each page, and shows the project as it stood then.\n\n"
        "## Finding your way\n"
        "- Corpus lists the interviews. Open one to read it with its coded passages highlighted. Hold the pointer "
        "over a highlight to see its codes.\n"
        "- Codebook shows the codes as a tree. Open a code to read every passage coded with it, each with a link "
        "back to its place in the interview.\n"
        "- Groups, where the project has participant groups, sets each code against each group.\n"
        "- Search finds words, phrases, and words near one another, across all the interviews.\n\n"
        "## Recordings\n"
        "Each interview plays against its recording: click a time beside a turn to play from there.\n"),
}
TEXT_LIMIT = 40000                                  # characters, for any one of the four


def site_text(project):
    """The site's words for this project: what the researcher has saved, and the
    template for anything not saved. `title` empty means the project's name."""
    kept = project.d.get("site") or {}
    out = {}
    for key, default in DEFAULT_TEXT.items():
        value = kept.get(key)
        out[key] = value if isinstance(value, str) and value.strip() else default
    out["edited"] = sorted(k for k in DEFAULT_TEXT if isinstance(kept.get(k), str) and kept[k].strip())
    out["placeholders"] = len([p for p in re.split(r"\n\s*\n", out["ethics"] + "\n\n" + out["about"])
                               if PLACEHOLDER in p])
    return out


def set_text(study, d):
    """Save the site's words in the project file. An empty box goes back to the
    template; `reset` puts the template back everywhere."""
    kept = {} if d.get("reset") else dict(study.d.get("site") or {})
    if not d.get("reset"):
        for key in DEFAULT_TEXT:
            if key not in d:
                continue
            value = qdpx.clean(str(d[key] or "").replace("\r\n", "\n").replace("\r", "\n"))[0].strip()
            if len(value) > TEXT_LIMIT:
                raise ValueError("That text is too long for a page of the site (the limit is %d characters)."
                                 % TEXT_LIMIT)
            if key == "title":
                value = " ".join(value.split())[:200]
            if value and value != DEFAULT_TEXT[key].strip():
                kept[key] = value
            else:
                kept.pop(key, None)
    study.d["site"] = kept
    study.save()
    return site_text(study.p)


# --------------------------------------------------------------------------
# The picture the site is built from
# --------------------------------------------------------------------------
def picture(study):
    """Everything the site is made from: qdpx.py's picture of the project, with the
    two things a page shows that the .qdpx does not carry (which speakers are
    researchers, and the site's own words). Take it with the study's lock held."""
    pic = qdpx.picture(study)
    pic["researchers"] = list(study.researchers())
    pic["site"] = {k: v for k, v in site_text(study.p).items() if k in DEFAULT_TEXT}
    pic["themes"] = themes_of(study, pic)
    return pic


TIME_RX = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2})")


def themes_of(study, pic):
    """The themes, memos and notes pasted back (answers.themes; Gatehouse, step 4), each
    cited passage linked to its turn by participant code and time alone (decision 12).
    The link is found here, in the anonymised picture, where a participant's turns carry
    their code as the speaker (find_turn). Nothing of the restored wording is used, and the
    restoring of names (restore.picture) never touches these entries."""
    out = []
    archived = set(answers.archived(study))
    turns_of = {s["id"]: parse_turns(s["text"], pic.get("researchers") or []) for s in pic["sources"]}
    prompts = {}
    for e in answers.themes(study):
        e = dict(e, archived=e["key"] in archived, passages=[dict(p) for p in e.get("passages") or []])
        pk = (e["dialogue"], e.get("prompt") or "")
        if pk not in prompts:
            prompts[pk] = answers.prompt_text(study, *pk)
        e["prompt_text"] = prompts[pk]
        for p in e["passages"]:
            p["source"], p["tsf"] = find_turn(pic["sources"], turns_of, p.get("participant"), p.get("time"))
        out.append(e)
    return out


def find_turn(sources, turns_of, who, when):
    """(source id, the turn's full time) for a cited passage, or (source id, None) where the
    interview is known and the time is not in it, or (None, None).

    Where to look (3.3.1: an AI often names a passage by its interview, as SL10_2, where the
    transcript names the speaker SL10): first an interview whose name is `who`, any speaker;
    then every interview in which `who` is a participant speaking. In each, the turn that
    starts at exactly that time; failing that, the turn under way at that time."""
    who = str(who or "").strip()
    m = TIME_RX.match(str(when or ""))
    want = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) if m else None
    exact_ts = "%02d:%02d:%02d" % (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else ""
    low = who.casefold()
    looks = [(s, None) for s in sources if s["name"].casefold() == low]
    looks += [(s, low) for s in sources
              if any(not t["researcher"] and t["speaker"].casefold() == low for t in turns_of[s["id"]])]
    if not looks:
        return None, None
    for s, speaker in looks:                          # a turn that starts then
        turns = turns_of[s["id"]]
        mine = [t for t in turns if speaker is None or t["speaker"].casefold() == speaker]
        hit = next((t for t in mine if t["ts"] == exact_ts and not t["researcher"]), None) or \
            next((t for t in mine if t["ts"] == exact_ts), None)
        if hit:
            return s["id"], hit["tsf"]
    if want is not None:
        for s, speaker in looks:                      # the turn under way then
            turns = turns_of[s["id"]]
            for i, t in enumerate(turns):
                nxt = turns[i + 1]["t"] if i + 1 < len(turns) else None
                if t["t"] <= want and (want < nxt if nxt is not None else want - t["t"] <= 300):
                    return s["id"], t["tsf"]          # the last turn runs on at most five minutes
    return looks[0][0]["id"], None


def fingerprint(pic):
    """What a site is built from, as one number: the same project gives the same
    one, and nothing of the time of day is in it."""
    what = {"format": FORMAT, "name": pic["name"], "groups": pic["groups"], "researchers": pic["researchers"],
            "site": pic["site"],
            "sources": [[s["id"], s["name"], s.get("group"), s["text"]] for s in pic["sources"]],
            "codes": [[c["id"], c["name"], c.get("parent"), c.get("description") or "", c.get("color")]
                      for c in pic["codes"]],
            "codings": sorted([c["id"], c["source"], c["code"], int(c["start"]), int(c["end"]), c.get("user") or "",
                               c.get("note") or ""] for c in pic["codings"]),
            "themes": [[e["key"], e["archived"], e["heading"], e["summary"], e["body"], e["kind"],
                        [[p["participant"], p["time"], p["quote"], p["source"], p["tsf"]] for p in e["passages"]]]
                       for e in pic.get("themes") or []]}
    return hashlib.sha1(json.dumps(what, sort_keys=True, ensure_ascii=True).encode("ascii")).hexdigest()


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def esc(s):
    return _html.escape(str(s), quote=True)


def fmt(n):
    return "{:,}".format(n)


def plural(n, one, many=None):
    return "%s %s" % (fmt(n), one if n == 1 else (many or one + "s"))


def slugify(name):
    return SLUG_RX.sub("-", name).strip("-")


def unique_slugs(items, name_of):
    """Give each item a `slug` for its page's file name: letters and digits, with
    -2, -3 where two would otherwise be the same file (case ignored, as Windows
    and OneDrive ignore it)."""
    taken = set()
    for it in items:
        base = slugify(name_of(it))[:80] or "item"
        slug, n = base, 1
        while slug.casefold() in taken:
            n += 1
            slug = "%s-%d" % (base, n)
        taken.add(slug.casefold())
        it["slug"] = slug


def rich(text):
    """The researcher's plain text as HTML. A blank line starts a new paragraph, a
    line beginning with ## is a heading, lines beginning with - are a list.
    Everything is escaped: no markup of the researcher's reaches the page."""
    out, para, items = [], [], []

    def flush():
        if para:
            out.append("<p>%s</p>" % "<br>\n".join(esc(x) for x in para))
            del para[:]
        if items:
            out.append("<ul>\n%s\n</ul>" % "\n".join("  <li>%s</li>" % esc(x) for x in items))
            del items[:]
    for line in text.replace("\r\n", "\n").split("\n"):
        s = line.strip()
        if not s:
            flush()
        elif s.startswith("##"):
            flush()
            out.append("<h2>%s</h2>" % esc(s.lstrip("#").strip()))
        elif s.startswith("- "):
            if para:
                flush()
            items.append(s[2:].strip())
        else:
            if items:
                flush()
            para.append(s)
    flush()
    return "\n".join(out)


def u16(text):
    """The length of a text as a browser counts it (UTF-16), which is how the search
    script cuts the texts apart again."""
    return len(text.encode("utf-16-le")) // 2


# --------------------------------------------------------------------------
# The project, arranged for the pages
# --------------------------------------------------------------------------
class Site:
    def __init__(self, pic, version="", when=None, bundle=None):
        """`bundle` (3.4.0): a read-only copy for another computer, {'approval', 'holders'}.
        Its pages leave out everything that cannot work there (Adam, 2026-12-17): coding,
        correcting, Archive and Restore, the banner about pages being behind, and every
        mention of Open-site or the locked store. They play from the copy's own folder."""
        self.pic, self.version, self.bundle = pic, version, bundle
        when = when or datetime.datetime.now()
        self.when = "%d %s %d" % (when.day, when.strftime("%B"), when.year)
        self.text = dict(pic["site"])
        if bundle:                                   # the template's words are untrue of a copy; the researcher's own stand
            for k, v in BUNDLE_TEXT.items():
                if self.text.get(k, "").strip() == DEFAULT_TEXT[k].strip():
                    self.text[k] = v
            self.text["about"] = ("## This copy\n"
                                  "A read-only copy, made on %s for %s, under ethics approval %s. It is the project "
                                  "as it stood that day. Nothing on it can be changed. Do not copy it, pass it on or "
                                  "publish it, and never paste or show any of it to an AI.\n\n"
                                  % (self.when, bundle["holders"], bundle["approval"])) + self.text["about"]
        self.title = self.text.get("title") or pic["name"]
        self.researchers = [r.strip() for r in pic.get("researchers") or [] if r.strip()]

        self.groups = [dict(g, sources=[]) for g in pic["groups"]]
        self.group = {g["code"]: g for g in self.groups}

        self.sources = [dict(s) for s in pic["sources"]]
        self.sources.sort(key=lambda s: natural(s["name"]))
        unique_slugs(self.sources, lambda s: s["name"])
        self.source = {s["id"]: s for s in self.sources}
        for s in self.sources:
            s["group"] = s.get("group") if s.get("group") in self.group else None
            if s["group"]:
                self.group[s["group"]]["sources"].append(s)
            turns = parse_turns(s["text"], self.researchers)
            edited, aside = s.get("edited") or {}, s.get("aside") or ()
            if len(turns) >= 3:                      # three turns or more make a transcript
                s["transcript"] = True
                s["blocks"] = [{"o": t["body"], "text": s["text"][t["body"]:t["end"]], "ts": t["ts"], "tsf": t["tsf"],
                                "t": t["t"], "speaker": t["speaker"], "researcher": t["researcher"],
                                "edit": (edited.get(t["tsf"]) if edited.get(t["tsf"]) in EDIT_TAG else
                                         "aside" if t["tsf"] in aside else "")} for t in turns]
            else:
                s["transcript"] = False
                s["blocks"] = [{"o": m.start(), "text": m.group(0).rstrip(), "ts": "", "tsf": "", "t": None,
                                "speaker": "", "researcher": False} for m in PARA_RX.finditer(s["text"])]

        # ---- the codebook as a tree, in name order as the app shows it
        self.code = {c["id"]: dict(c, kids=[], up=None, direct=0, below=0) for c in pic["codes"]}
        for c in self.code.values():
            parent, seen = self.code.get(c.get("parent")), {c["id"]}
            walk = parent
            while walk is not None and walk["id"] not in seen:      # a loop in the tree is cut, never followed
                seen.add(walk["id"])
                walk = self.code.get(walk.get("parent"))
            c["up"] = parent if walk is None else None
        self.tops = []
        for c in sorted(self.code.values(), key=lambda c: (c["name"].lower(), c["id"])):
            (c["up"]["kids"] if c["up"] else self.tops).append(c)
            c["color"] = c["color"] if RGB_RX.match(c.get("color") or "") else "#e5e7eb"
        self.codes = []                              # in tree order

        def order(c, path):
            c["path"] = path + [c["name"]]
            self.codes.append(c)
            for k in c["kids"]:
                order(k, c["path"])
        for top in self.tops:
            order(top, [])
        unique_slugs(self.codes, lambda c: c["name"])

        # ---- codings: only a passage of a text that is in the site, with a code that is in the codebook
        self.codings = []
        for c in pic["codings"]:
            s, code = self.source.get(c["source"]), self.code.get(c["code"])
            try:
                a, b = int(c["start"]), int(c["end"])
            except (TypeError, ValueError):
                continue
            if s is None or code is None or not 0 <= a < b <= len(s["text"]):
                continue
            self.codings.append({"id": str(c["id"]), "source": s, "code": code, "start": a, "end": b,
                                 "user": c.get("user") or "", "note": c.get("note") or ""})
        self.codings.sort(key=lambda c: (natural(c["source"]["name"]), c["start"], -c["end"], SEP.join(c["code"]["path"]),
                                         c["id"]))
        self.by_source, self.by_code = defaultdict(list), defaultdict(list)
        for c in self.codings:
            self.by_source[c["source"]["id"]].append(c)
            self.by_code[c["code"]["id"]].append(c)
            c["code"]["direct"] += 1

        def below(c):
            c["below"] = sum(k["direct"] + below(k) for k in c["kids"])
            return c["below"]
        for top in self.tops:
            below(top)

        # ---- themes, memos and notes pasted back through Gatehouse (step 4): newest first
        self.themes = [dict(e) for e in pic.get("themes") or []]
        unique_slugs(self.themes, lambda e: e["heading"])

    # ---- what a source is filed under ---------------------------------
    def group_label(self, s):
        if s.get("group"):
            return self.group[s["group"]].get("label") or s["group"]
        return "No group" if self.groups else ""

    def path_html(self, code):
        return RSEP.join(esc(p) for p in code["path"])

    # ---- the frame of every page --------------------------------------
    def open(self, title, depth=0, head="", body_class="", main_class=""):
        root = "../" * depth
        nav = [("index.html", "Overview"), ("corpus.html", "Corpus (%d)" % len(self.sources)),
               ("codebook.html", "Codebook")]
        if self.groups:
            nav.append(("groups.html", "Groups"))
        if self.themes:
            nav.append(("themes.html", "Themes"))
        nav += [("search.html", "Search"), ("ethics.html", "Ethics"), ("about.html", "About")]
        links = "\n".join('    <a href="%s%s">%s</a>' % (root, href, label) for href, label in nav)
        return ('<!doctype html>\n<html lang="en" data-root="%s">\n<head>\n<meta charset="utf-8">\n'
                '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
                '<meta name="generator" content="Qualcite">\n<title>%s - %s</title>\n'
                '<link rel="stylesheet" href="%sassets/style.css">%s\n</head>\n<body%s>\n'
                '<header class="site-header">\n  <a href="%sindex.html" class="site-title">%s</a>\n'
                '  <nav class="site-nav">\n%s\n  </nav>\n</header>\n%s<main%s>\n'
                % (root, esc(title), esc(self.title), root,
                   (head + '\n<script src="%sassets/bundle.js"></script>' % root) if self.bundle else head,
                   ' class="%s"' % body_class if body_class else "",
                   root, esc(self.title), links, self.real_line(),
                   ' class="%s"' % main_class if main_class else ""))

    def real_line(self):
        if self.bundle:                              # a copy: who may hold it, and no banner about pages behind
            return ('<div class="qc-real">Real names. A read-only copy for %s, under ethics approval %s, made on %s. '
                    'Do not copy, pass on or publish it, and never paste or show any of it to an AI.</div>\n'
                    % (esc(self.bundle["holders"]), esc(self.bundle["approval"]), esc(self.when)))
        return ('<div class="qc-real">Real names. This site is kept in the locked store: do not share '
                'or publish it, and never paste or show any of it to an AI.</div>\n<div id="qc-note" hidden></div>\n')

    def close(self, depth=0, scripts=""):
        root = "../" * depth
        if self.bundle:
            said = ("A read-only copy made by Qualcite on %s, for %s. Recordings play from this copy's own folder."
                    % (esc(self.when), esc(self.bundle["holders"])))
            kit = '<script src="%sassets/site.js"></script>\n' % root          # no code.js: nothing can be changed
        else:
            said = ("Built by Qualcite on %s. Recordings play only when the site is started from its folder on the "
                    "researcher's computer." % esc(self.when))
            kit = '<script src="%sassets/site.js"></script>\n<script src="%sassets/code.js"></script>\n' % (root, root)
        return ('</main>\n<footer class="site-footer">\n  <p>Real names used. Not to be shared. %s</p>\n  <p class="no-ai">No personal names or personal information were sent to or shared with any generative AI outside the researcher&#39;s own computer in the making of this resource.</p>\n  <p class="credit">A %s project qualitative research site generated by Qualcite, <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/deed.en" rel="license noopener" target="_blank">&copy; Adam J. Taylor%s</a></p>\n'
                '</footer>\n%s%s</body>\n</html>\n'
                % (said, esc(self.title), (", Version " + esc(self.version)) if self.version else "", scripts, kit))

    def group_script(self, depth=0):
        return '<script src="%sassets/group.js"></script>\n' % ("../" * depth)

    def filter_bar(self, counts, noun, total):
        """The row of buttons that shows one group at a time. `counts` is per group code."""
        out = ['<div class="group-filter" role="group" aria-label="Show one group">',
               '<span class="cf-label">Group</span>',
               '<button type="button" class="on" data-group="">All <span class="n">%s</span></button>' % fmt(total)]
        for g in self.groups:
            n = counts.get(g["code"], 0)
            out.append('<button type="button" data-group="%s"%s%s>%s <span class="n">%s</span></button>'
                       % (esc(g["code"]), "" if n else " disabled",
                          "" if g["sources"] else ' title="No interviews in this group yet"',
                          esc(g.get("label") or g["code"]), fmt(n)))
        out.append('<span class="cf-unit">%s</span></div>\n' % esc(noun))
        return "".join(out)

    # ---- Overview ------------------------------------------------------
    def page_index(self):
        p = [self.open("Overview"), "<h1>%s</h1>\n" % esc(self.title),
             '<p class="lede">%s</p>\n' % esc(self.text["lede"])]
        metrics = [(len(self.sources), "interviews", "corpus.html"), (len(self.codes), "codes", "codebook.html"),
                   (len(self.codings), "coded passages", "codebook.html")]
        if self.groups:
            metrics.append((len(self.groups), "participant groups", "groups.html"))
        p.append('<div class="metric-grid">%s</div>\n' % "".join(
            '<a class="metric" href="%s"><span class="num">%s</span><span class="lbl">%s</span></a>'
            % (href, fmt(n), label) for n, label, href in metrics))
        if self.bundle:
            p.append('<p class="note"><strong>This site shows the words as they were spoken, with real names.</strong> '
                     'It is a read-only copy for %s, under ethics approval %s, and shows the project as it stood on '
                     '%s. Each interview plays against its recording. See <a href="ethics.html">Ethics</a>.</p>\n'
                     % (esc(self.bundle["holders"]), esc(self.bundle["approval"]), esc(self.when)))
        else:
            p.append('<p class="note"><strong>This site shows the words as they were spoken, with real names.</strong> '
                     'It is kept in the locked store, for the research team only. Started with Open-site on the '
                     'researcher\'s computer, each interview plays against its recording; opened straight from its '
                     'folder, the site can be read and searched but is silent. See <a href="ethics.html">Ethics</a>.</p>\n')
        p.append("<h2>Top-level codes at a glance</h2>\n")
        if self.tops:
            p.append('<ul class="tree">\n')
            for top in self.tops:
                n = top["direct"] + top["below"]
                p.append('  <li><div class="code-row"><span class="code-name"><span class="swatch" style="background:%s">'
                         '</span> <a href="codebook.html#code-%s">%s</a></span><span class="code-count">%s</span>'
                         '</div></li>\n' % (top["color"], esc(top["slug"]), esc(top["name"]), plural(n, "passage")))
            p.append("</ul>\n")
        else:
            p.append('<p class="empty">No codes yet.</p>\n')
        p.append(self.close())
        return "".join(p)

    # ---- Sources -------------------------------------------------------
    def source_item(self, s):
        """One interview's card on the Corpus page. Beside the interview's name, the
        participant's real name from the table (3.5.2, Adam: "the real name labels ...
        alongside each code in each card on the corpus page"), where there is one."""
        n = len(self.by_source.get(s["id"], []))
        real = ", ".join(s.get("real") or [])
        return ('  <li><a href="sources/%s.html">%s</a>%s<span class="source-meta">%s &middot; %s</span></li>\n'
                % (s["slug"], esc(s["name"]),
                   '<span class="source-real" title="Real name, from the Participants sheet of the table">%s</span>'
                   % esc(real) if real else "",
                   plural(n, "coded passage"), plural(len(s["blocks"]), "turn" if s["transcript"] else "paragraph")))

    def page_sources(self):
        n = len(self.sources)
        p = [self.open("Corpus"), "<h1>Corpus</h1>\n"]
        if not self.groups:
            p.append('<p class="lede">%s. Click a name to read the interview with its coded passages highlighted.</p>\n'
                     % plural(n, "interview"))
            if self.sources:
                p.append('<ul class="source-list">\n%s</ul>\n' % "".join(self.source_item(s) for s in self.sources))
            else:
                p.append('<p class="empty">No interviews have been built into the project yet.</p>\n')
            p.append(self.close())
            return "".join(p)
        p.append('<p class="lede">%s, by participant group. Click a name to read the interview with its coded '
                 'passages highlighted.</p>\n' % plural(n, "interview"))
        p.append(self.filter_bar({g["code"]: len(g["sources"]) for g in self.groups}, "interviews", n))
        for g in self.groups:
            label = esc(g.get("label") or g["code"])
            p.append('<section class="set-section" data-group-of="%s"><h2>%s <span class="badge">%s</span></h2>\n'
                     % (esc(g["code"]), label, plural(len(g["sources"]), "interview")))
            if g["sources"]:
                p.append('<ul class="source-list">\n%s</ul>' % "".join(self.source_item(s) for s in g["sources"]))
            else:
                p.append('<p class="empty">No interviews in this group yet.</p>')
            p.append("</section>\n")
        rest = [s for s in self.sources if not s["group"]]
        if rest:
            p.append('<section class="set-section" data-group-of="-"><h2>No group <span class="badge">%s</span></h2>\n'
                     '<ul class="source-list">\n%s</ul></section>\n'
                     % (plural(len(rest), "interview"), "".join(self.source_item(s) for s in rest)))
        p.append(self.close(scripts=self.group_script()))
        return "".join(p)

    # ---- Codebook ------------------------------------------------------
    def tree_node(self, code):
        out = ('<li id="code-%s" data-code="%s"><div class="code-row"><span class="code-name"><span class="swatch" '
               'style="background:%s"></span> <a href="codes/%s.html">%s</a></span><span class="code-count">%s</span>'
               '</div>' % (esc(code["slug"]), esc(code["id"]), code["color"], code["slug"], esc(code["name"]),
                           fmt(code["direct"] + code["below"])))
        if (code.get("description") or "").strip():
            out += '<div class="code-desc">%s</div>' % esc(code["description"].strip())
        if code["kids"]:
            out += "<ul>\n%s</ul>\n" % "".join(self.tree_node(k) for k in code["kids"])
        return out + "</li>\n"

    def page_codebook(self):
        p = [self.open("Codebook"), "<h1>Codebook</h1>\n",
             '<p class="lede">The codes as a tree. The number beside each is how many passages are coded there; '
             "a code with sub-codes counts theirs as well. Click a code to read its passages.</p>\n"]
        if self.tops:
            p.append('<ul class="tree">\n%s</ul>\n' % "".join(self.tree_node(t) for t in self.tops))
        else:
            p.append('<p class="empty">No codes yet.</p>\n')
        # The codebook is edited here only when the site's own program is showing the page (assets/code.js).
        if not self.bundle:
            p.append('<div class="coding" id="codebook-edit" hidden></div>\n')
        p.append(self.close())
        return "".join(p)

    # ---- one interview -------------------------------------------------
    def body_html(self, block, codings, anchored):
        """One turn's words, with each coded passage marked. Positions are counted in
        code points, as the project file counts them."""
        a, z = block["o"], block["o"] + len(block["text"])
        here = [c for c in codings if c["start"] < z and c["end"] > a]
        if not here:
            return esc(block["text"]).replace("\n", "<br>\n")
        cuts = sorted({a, z} | {max(a, c["start"]) for c in here} | {min(z, c["end"]) for c in here})
        out = []
        for s, e in zip(cuts, cuts[1:]):
            active = [c for c in here if c["start"] <= s and c["end"] >= e]
            for c in active:                         # where a passage begins, for the link from its code's page
                if c["id"] not in anchored:
                    anchored.add(c["id"])
                    out.append('<a id="sel-%s"></a>' % esc(c["id"]))
            chunk = esc(block["text"][s - a:e - a]).replace("\n", "<br>\n")
            if not active:
                out.append(chunk)
                continue
            paths = []
            for c in active:
                path = SEP.join(c["code"]["path"])
                if path not in paths:
                    paths.append(path)
            out.append('<mark style="background:%s" data-ids="%s" title="%s">%s</mark>'
                       % (active[0]["code"]["color"], esc(" ".join(c["id"] for c in active)),
                          esc(" | ".join(paths)), chunk))
        return "".join(out)

    def page_source(self, s):
        codings = self.by_source.get(s["id"], [])
        label = self.group_label(s)
        unit = "turn" if s["transcript"] else "paragraph"
        p = [self.open(s["name"], depth=1),
             '<div class="crumbs"><a href="../index.html">Overview</a>%s<a href="../corpus.html">Corpus</a>%s%s%s</div>\n'
             % (RSEP, RSEP, (esc(label) + RSEP) if label else "", esc(s["name"])),
             "<h1>%s</h1>\n" % esc(s["name"]),
             '<p class="lede">%sReal wording restored &middot; %s &middot; %s</p>\n'
             % ((esc(label) + " &middot; ") if label else "", plural(len(s["blocks"]), unit),
                plural(len(codings), "coded passage"))]
        tops = Counter()
        for c in codings:
            top = c["code"]
            while top["up"]:
                top = top["up"]
            tops[top["id"]] += 1
        legend = "".join('<span class="lg"><span class="swatch" style="background:%s"></span>'
                         '<a href="../codebook.html#code-%s">%s</a> (%d)</span>'
                         % (t["color"], esc(t["slug"]), esc(t["name"]), tops[t["id"]])
                         for t in self.tops if tops[t["id"]])
        if legend:
            p.append('<div class="legend">%s</div>\n' % legend)
        p.append('<div class="layout">\n  <div><div class="transcript" id="tx">\n')
        anchored, ids = set(), set()
        for i, b in enumerate(s["blocks"]):
            cls = "turn" + (" r" if b["researcher"] else "") + ("" if s["transcript"] else " para")
            if s["transcript"] and i and s["blocks"][i - 1]["speaker"] == b["speaker"]:
                cls += " cont"
            ident = ("ts-" + re.sub(r"[^0-9]", "-", b["tsf"])) if b["tsf"] else "u-%d" % (i + 1)
            if ident in ids:                         # two turns with one time: the first keeps the id
                ident = "u-%d" % (i + 1)
            ids.add(ident)
            head, tag = "", (None if self.bundle else EDIT_TAG.get(b.get("edit") or ""))   # a copy: no word of correcting
            if s["transcript"]:
                head = ('<div class="head"><a class="ts" href="#t=%s" data-t="%s">%s</a><span class="spk">%s</span>%s</div>'
                        % (b["t"], b["t"], esc(b["ts"]), esc(b["speaker"]),
                           "" if self.bundle else        # a copy: no place for a correction's tag
                           '<span class="edtag%s" title="%s">%s</span>'
                           % ((" " + esc(b["edit"])) if tag else "", esc(tag[1]) if tag else "", esc(tag[0]) if tag else "")))
            p.append('<div class="%s" id="%s"%s%s>%s<div class="body" data-o="%d">%s</div></div>\n'
                     % (cls, ident, ' data-t="%s"' % b["t"] if s["transcript"] else "",
                        ' data-tsf="%s"' % esc(b["tsf"]) if b["tsf"] and ident.startswith("ts-") else "", head, b["o"],
                        self.body_html(b, codings, anchored)))
        if not s["blocks"]:
            p.append('<p class="empty">This interview has no text.</p>\n')
        p.append('  </div></div>\n  <aside class="side">\n')
        if s["transcript"]:
            # The interview's id and nothing else: Qualcite finds the recording by it. No file name, no folder.
            p.append('    <div class="player" id="player" data-source="%s"><div class="silent"><b>Recording</b>%s</div></div>\n'
                     % (esc(s["id"]), "The recording plays here." if self.bundle else
                        "The recording is not part of this site. It plays here when the site is started with Open-site "
                        "in its folder."))
        if not self.bundle:
            # Coding is offered here only when the site's own program is showing the page (assets/code.js).
            p.append('    <div class="coding" id="coding" data-source="%s" hidden></div>\n' % esc(s["id"]))
        p.append('    <div class="sidebar"><h3>Codes in this interview</h3><ul>')
        used = Counter(c["code"]["id"] for c in codings)
        for cid, n in sorted(used.items(), key=lambda kv: (-kv[1], self.code[kv[0]]["name"].lower())):
            code = self.code[cid]
            p.append('<li><span class="swatch" style="background:%s"></span><a href="../codes/%s.html" title="%s">%s</a> '
                     '<span class="badge">%d</span></li>' % (code["color"], code["slug"], esc(SEP.join(code["path"])),
                                                             esc(code["name"]), n))
        if not used:
            p.append('<li class="empty">Nothing is coded in this interview yet.</li>')
        p.append("</ul></div>\n  </aside>\n</div>\n")
        p.append(self.close(depth=1))
        return "".join(p)

    # ---- one code ------------------------------------------------------
    def extract(self, c, color, window=200):
        """A coded passage with a little of what surrounds it, never past the ends of
        the turns it lies in."""
        s = c["source"]
        text, blocks = s["text"], s["blocks"]
        first = next((b for b in blocks if b["o"] + len(b["text"]) > c["start"]), None)
        last = next((b for b in reversed(blocks) if b["o"] < c["end"]), None)
        lo = min(c["start"], first["o"]) if first else c["start"]
        hi = max(c["end"], last["o"] + len(last["text"])) if last else c["end"]
        a, b = max(lo, c["start"] - window), min(hi, c["end"] + window)
        where = ""
        if first and first["ts"]:
            where = '<div class="who">%s %s</div>' % (esc(first["ts"]), esc(first["speaker"]))
        label = self.group_label(s)
        pill = ""
        if c["user"]:
            pill = '<span class="pill%s">%s</span>' % (" ai" if AI_RX.search(c["user"]) else "", esc(c["user"]))
        return ('<div class="extract" style="border-left-color:%s"><div class="src"><a href="../sources/%s.html#sel-%s">%s</a>%s%s</div>'
                '%s<div class="ctx">%s%s<span class="hit" style="background:%s">%s</span>%s%s</div>%s</div>\n'
                % (color, s["slug"], esc(c["id"]), esc(s["name"]), (" &middot; " + esc(label)) if label else "", pill,
                   where, "&hellip;" if a > lo else "", esc(text[a:c["start"]]), color, esc(text[c["start"]:c["end"]]),
                   esc(text[c["end"]:b]), "&hellip;" if b < hi else "",
                   '<div class="cnote">%s</div>' % esc(c["note"]) if c["note"].strip() else ""))

    def page_code(self, code):
        items = self.by_code.get(code["id"], [])
        color = code["color"]
        p = [self.open(code["name"], depth=1),
             '<div class="crumbs"><a href="../index.html">Overview</a>%s<a href="../codebook.html#code-%s">Codebook</a>%s%s</div>\n'
             % (RSEP, esc(code["slug"]), RSEP, self.path_html(code)),
             '<h1>%s <span class="badge" style="background:%s;color:#1f2328">%s</span></h1>\n'
             % (esc(code["name"]), color, plural(len(items), "passage"))]
        if (code.get("description") or "").strip():
            p.append('<p class="lede">%s</p>\n' % esc(code["description"].strip()))
        if code["kids"]:
            p.append('<p class="sub-codes">Sub-codes: %s</p>\n' % "".join(
                '<a href="%s.html">%s</a> <span class="badge">%s</span> ' % (k["slug"], esc(k["name"]),
                                                                            fmt(k["direct"] + k["below"]))
                for k in code["kids"]))
        p.append('<p class="note">Every passage coded directly to <em>%s</em>%s. Click an interview\'s name to see '
                 "the passage in its place.</p>\n"
                 % (esc(code["name"]), " (passages coded to its sub-codes are on their own pages)" if code["kids"] else ""))
        if not items:
            p.append('<p class="empty">No passages are coded here.</p>\n')
            p.append(self.close(depth=1))
            return "".join(p)
        if not self.groups:
            p.extend(self.extract(c, color) for c in items)
            p.append(self.close(depth=1))
            return "".join(p)
        by_group = defaultdict(list)
        for c in items:
            by_group[c["source"]["group"] or ""].append(c)
        p.append(self.filter_bar({k: len(v) for k, v in by_group.items()}, "passages", len(items)))
        for g in self.groups:
            mine = by_group.get(g["code"], [])
            if g["sources"]:
                badge = "%d of %s &middot; %s" % (len({c["source"]["id"] for c in mine}),
                                                  plural(len(g["sources"]), "interview"), plural(len(mine), "passage"))
            else:
                badge = "no interviews yet"
            p.append('<section class="group-section" data-group-of="%s"><h2>%s <span class="badge">%s</span></h2>\n'
                     % (esc(g["code"]), esc(g.get("label") or g["code"]), badge))
            if not mine:
                p.append('<p class="empty">%s</p>\n' % ("No passages from this group." if g["sources"]
                                                        else "No interviews in this group yet."))
            p.extend(self.extract(c, color) for c in mine)
            p.append("</section>\n")
        rest = by_group.get("", [])
        if rest:
            p.append('<section class="group-section" data-group-of="-"><h2>No group <span class="badge">%s</span></h2>\n'
                     % plural(len(rest), "passage"))
            p.extend(self.extract(c, color) for c in rest)
            p.append("</section>\n")
        p.append(self.close(depth=1, scripts=self.group_script(1)))
        return "".join(p)

    # ---- Groups: each code against each group ---------------------------
    def page_groups(self):
        groups = self.groups
        active = [g for g in groups if g["sources"]]
        p = [self.open("Groups"), "<h1>Groups</h1>\n",
             '<p class="lede">Each code against each participant group. A cell shows how many of the group\'s '
             "interviews have at least one passage coded there, and that number as a share of the group. Click a "
             "cell to read those passages.</p>\n"]

        def own(code):
            d = {g["code"]: [set(), 0] for g in groups}
            for c in self.by_code.get(code["id"], []):
                key = c["source"]["group"]
                if key in d:
                    d[key][0].add(c["source"]["id"])
                    d[key][1] += 1
            return d

        def subtree(code):
            d = own(code)
            for k in code["kids"]:
                sub = subtree(k)
                d = {key: [d[key][0] | sub[key][0], d[key][1] + sub[key][1]] for key in d}
            return d
        rows = []                                    # (depth, code, is a parent row, numbers)

        def walk(code, depth):
            if code["kids"]:
                rows.append((depth, code, True, subtree(code)))
                if code["direct"]:                   # a parent that is also coded to directly
                    rows.append((depth + 1, code, False, own(code)))
                for k in code["kids"]:
                    walk(k, depth + 1)
            else:
                rows.append((depth, code, False, own(code)))
        for top in self.tops:
            walk(top, 0)
        rate_max = max([nums[g["code"]][1] / len(g["sources"]) for _d, _c, par, nums in rows if not par
                        for g in active] or [0]) or 1.0

        p.append('<div class="matrix-controls" role="group" aria-label="What the cells count">'
                 '<span class="cf-label">Cells show</span>'
                 '<button type="button" class="on" data-measure="p" title="Interviews with at least one passage coded '
                 'here. A long interview counts once.">Interviews</button>'
                 '<button type="button" data-measure="c" title="Coded passages. Longer interviews contribute more.">'
                 'Codings</button><span class="matrix-legend"><span class="lg-txt mp">share of the group</span>'
                 '<span class="lg-txt mc">codings per interview</span><span>low</span><span class="lg-bar"></span>'
                 "<span>high</span></span></div>\n")
        head = ['<div class="matrix-wrap"><table class="matrix" id="matrix">\n<thead><tr><th scope="col" class="code-col">Code</th>']
        for g in groups:
            n = len(g["sources"])
            head.append('<th scope="col" class="group-col%s">%s<span class="sub">%s</span></th>'
                        % ("" if n else " empty", esc(g.get("label") or g["code"]),
                           plural(n, "interview") if n else "no interviews yet"))
        p.append("".join(head) + "</tr></thead>\n<tbody>\n")
        for depth, code, is_parent, nums in rows:
            name = esc(code["name"])
            link = '<a href="codes/%s.html">%s</a>' % (code["slug"], name)
            if is_parent:
                label = "<strong>%s</strong>" % name
            elif code["kids"]:
                label = link + ' <span class="direct">(coded directly)</span>'
            else:
                label = link
            cells = ['<tr class="%s d%d"><th scope="row" class="code-col">%s</th>'
                     % ("parent" if is_parent else "leaf", min(depth, 3), label)]
            for g in groups:
                n = len(g["sources"])
                if not n:
                    cells.append('<td class="cell none" title="No interviews in this group yet">&middot;</td>')
                    continue
                people, n_cod = len(nums[g["code"]][0]), nums[g["code"]][1]
                share, rate = people / n, n_cod / n
                inner = ('<span class="mp"><span class="v">%d</span><span class="s">%d%%</span></span>'
                         '<span class="mc"><span class="v">%d</span><span class="s">%.1f/int</span></span>'
                         % (people, round(100 * share), n_cod, rate))
                if not is_parent and n_cod:
                    inner = '<a href="codes/%s.html?group=%s">%s</a>' % (code["slug"], esc(g["code"]), inner)
                cells.append('<td class="cell%s" style="--hp:%s;--hc:%s" title="%s: %d of %s (%d%%), %s">%s</td>'
                             % ("" if n_cod else " zero", round(share, 3), round(rate / rate_max, 3),
                                esc(g.get("label") or g["code"]), people, plural(n, "interview"), round(100 * share),
                                plural(n_cod, "coding"), inner))
            p.append("".join(cells) + "</tr>\n")
        if not rows:
            p.append('<tr><td class="empty" colspan="%d">No codes yet.</td></tr>\n' % (len(groups) + 1))
        p.append("</tbody></table></div>\n")
        notes = ["<strong>Interviews</strong> is the measure shown first, so that one long interview does not stand "
                 "for its group. Rows in bold are codes with sub-codes, and take in everything coded beneath them."]
        if len(active) < len(groups):
            notes.append("Columns marked <em>no interviews yet</em> fill in as those interviews are added.")
        ungrouped = len([s for s in self.sources if not s["group"]])
        if ungrouped:
            notes.append("%s no group and %s not counted here."
                         % (plural(ungrouped, "interview has", "interviews have"), "is" if ungrouped == 1 else "are"))
        p.append('<p class="note">%s</p>\n' % " ".join(notes))

        leaves = [(code, nums) for _d, code, par, nums in rows if not par]
        p.append("<h2>Across the groups</h2>\n")
        if len(active) < 2:
            p.append('<p class="empty">A comparison needs interviews in at least two groups. So far there %s %d.</p>\n'
                     % ("is" if len(active) == 1 else "are", len(active)))
        else:
            everywhere, confined = [], []
            for code, nums in leaves:
                present = [g for g in active if nums[g["code"]][1]]
                if len(present) == len(active):
                    everywhere.append(code)
                elif len(present) == 1:
                    confined.append((code, present[0], nums))

            def link(code):
                up = '<span class="codepath-inline">%s%s</span>' % (esc(code["up"]["name"]), RSEP) if code["up"] else ""
                return '%s<a href="codes/%s.html">%s</a>' % (up, code["slug"], esc(code["name"]))
            among = ("all %d groups with interviews" if len(active) < len(groups) else "all %d groups") % len(active)
            p.append('<div class="across"><section><h3>In %s <span class="badge">%d</span></h3>\n' % (among, len(everywhere)))
            p.append("<ul>%s</ul>\n" % "".join("<li>%s</li>" % link(c) for c in everywhere) if everywhere
                     else '<p class="empty">None.</p>\n')
            p.append('</section><section><h3>Confined to one group <span class="badge">%d</span></h3>\n' % len(confined))
            if confined:
                p.append("<ul>%s</ul>\n" % "".join(
                    '<li>%s <span class="where">%s: %d of %d</span></li>'
                    % (link(code), esc(g.get("label") or g["code"]), len(nums[g["code"]][0]), len(g["sources"]))
                    for code, g, nums in confined))
            else:
                p.append('<p class="empty">None.</p>\n')
            p.append("</section></div>\n")
        p.append(self.close(scripts=self.group_script()))
        return "".join(p)

    # ---- Ethics and About ----------------------------------------------
    def page_words(self, title, heading, key):
        return "".join([self.open(title), "<h1>%s</h1>\n" % esc(heading),
                        '<div class="prose">\n%s\n</div>\n' % rich(self.text[key]), self.close()])

    # ---- Search --------------------------------------------------------
    def search_data(self):
        """search/corpus.js: every interview's text in one piece, and where each begins.
        One script, not files to fetch, so the search works from disk as well."""
        docs, parts, offset = [], [], 0
        low = [r.lower() for r in self.researchers]
        for s in self.sources:
            d = {"n": s["name"], "s": s["slug"], "o": offset, "l": u16(s["text"])}
            if low:
                d["r"] = low
            if s["group"]:
                d["g"] = s["group"]
            docs.append(d)
            parts.append(s["text"])
            offset += u16(s["text"]) + 1             # the line feed that joins them
        data = json.dumps({"manifest": {"docs": docs}, "text": "\n".join(parts)}, ensure_ascii=False,
                          separators=(",", ":"))
        # two characters JSON allows and older JavaScript does not
        return "window.SEARCH_DATA = %s;\n" % data.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")

    def example_terms(self):
        """Words from these interviews for the example queries: frequent content words
        found in many interviews, a frequent pair, and a stem with several forms."""
        freq, docfreq, pairs = Counter(), Counter(), Counter()
        for s in self.sources:
            seen, prev = set(), None
            for b in s["blocks"]:
                prev = None
                for m in WORD_RX.finditer(b["text"]):
                    w = m.group(0).lower()
                    if len(w) < 4 or w in STOP or "'" in w:
                        prev = None
                        continue
                    freq[w] += 1
                    seen.add(w)
                    if prev and b["text"][prev[1]:m.start()].strip() == "":
                        pairs[(prev[0], w)] += 1
                    prev = (w, m.end())
            docfreq.update(seen)
        n_docs = max(1, len(self.sources))
        least = 2 if n_docs >= 3 else 1
        ranked = [w for w, _n in sorted(freq.items(), key=lambda kv: (-min(docfreq[kv[0]], n_docs), -kv[1], kv[0]))
                  if docfreq[w] >= least]
        words = []
        for w in ranked + ["research", "practice", "school", "community"]:
            if not any(w[:5] == v[:5] for v in words):
                words.append(w)
            if len(words) == 4:
                break
        phrase = next((" ".join(b) for b, c in pairs.most_common(50) if c >= 2 and b[0] != b[1]), " ".join(words[:2]))
        prefix, forms = words[0][:4], [words[0]]
        for cut in (lambda w: w, lambda w: w[:5] if len(w) >= 7 else w[:4]):
            hit = None
            for w in ranked[:60]:
                fs = sorted((v for v in freq if v.startswith(cut(w)) and freq[v] >= 2), key=lambda v: (len(v), -freq[v]))
                if len(fs) >= 3:
                    hit = (cut(w), fs[:3])
                    break
            if hit:
                prefix, forms = hit
                break
        return {"a": words[0], "b": words[1], "c": words[2], "d": words[3], "phrase": phrase, "prefix": prefix,
                "forms": forms}

    def page_search(self):
        t = self.example_terms()
        a, b, c, d, phrase, prefix = (esc(t[k]) for k in ("a", "b", "c", "d", "phrase", "prefix"))
        has_res = any(bl["researcher"] for s in self.sources for bl in s["blocks"])
        page = self.open("Search", head='\n<link rel="stylesheet" href="search/search.css">', body_class="sx-page",
                         main_class="sx")
        out = [page, '<h1>Search</h1>\n<p class="lede">Words, &ldquo;phrases&rdquo;, AND / OR / NOT, prefix<code>*</code> '
               "and proximity across all %s.\nClick a hit to read it in context; <strong>open in interview</strong> "
               "goes to its place in the interview. Where the recording can be played, the time beside a turn "
               "in that context plays it from there.</p>\n" % plural(len(self.sources), "interview")]
        filters = [
            '    <label title="Stemming matches word forms (lead, leads, leading); Exact matches only the words as typed">matching\n'
            '      <select id="m"><option value="stem">Stemming</option><option value="exact">Exact</option></select>\n'
            '      <button type="button" class="info small" data-dlg="stemming" title="About stemming" aria-label="About stemming">i</button></label>',
            '    <label title="Whether all the terms must fall in the same speaker turn, or anywhere in the same interview">terms in one\n'
            '      <select id="sc"><option value="turn">speaker turn</option><option value="doc">interview</option></select>\n'
            '      <button type="button" class="info small" data-dlg="scopeinfo" title="About turns and interviews" aria-label="About turns and interviews">i</button></label>']
        if has_res:
            filters.append(
                '    <label title="Search what the participants said, what the researchers said, or both">speakers\n'
                '      <select id="sp"><option value="all">everyone</option><option value="p">participants only</option><option value="r">researchers only</option></select>\n'
                '      <button type="button" class="info small" data-dlg="speakerinfo" title="About the speaker filter" aria-label="About the speaker filter">i</button></label>')
        filters.append('    <label title="Search one interview only">interview <select id="doc"><option value="">all</option></select></label>')
        if self.groups:
            opts = "".join('<option value="%s"%s>%s (%d)</option>'
                           % (esc(g["code"]), "" if g["sources"] else " disabled", esc(g.get("label") or g["code"]),
                              len(g["sources"])) for g in self.groups)
            filters.append('    <label title="Search the interviews of one group only">group\n'
                           '      <select id="gr"><option value="">all</option>%s</select></label>' % opts)
        filters.append('    <label title="Order of the interviews in the results">sort by\n      <select id="sort">'
                       '<option value="rel">most hits</option><option value="name">name</option></select></label>')
        out.append('''
<form id="sf" class="sx-form" autocomplete="off">
  <div class="qrow">
    <input class="q" id="q" type="text" spellcheck="false" autofocus aria-label="Query"
      title="Words, &quot;phrases&quot;, AND / OR / NOT, prefix*, and proximity: %(a)s w/5 %(b)s (either order) or %(a)s pre/5 %(b)s (in that order). Press Enter to search; the i button has the full syntax.">
    <button type="button" class="info" data-dlg="syntax" title="Query syntax" aria-label="Query syntax">i</button>
    <button type="submit" class="go" id="go" disabled>Search</button>
  </div>
  <div class="filters">
%(filters)s
    <span class="tools">
      <select id="recent" title="Your last 10 searches (kept in this browser)" aria-label="Recent searches"><option value="">recent searches&hellip;</option></select>
      <a href="search.html" id="clear" title="Clear the query, filters and results">Clear</a>
    </span>
  </div>
</form>

<div id="status" class="sx-status">Loading the interviews&hellip;</div>
<div id="err" class="sx-err" hidden></div>
''' % {"a": a, "b": b, "filters": "\n".join(filters)})
        queries = [("%s w/5 %s" % (t["a"], t["b"]), "within 5 words, either order"),
                   ("%s pre/5 %s" % (t["a"], t["b"]), "in that order"), ('"%s"' % t["phrase"], "exact phrase"),
                   ("(%s OR %s) w/10 %s" % (t["c"], t["d"], t["a"]), "groups as operands"),
                   ("%s*" % t["prefix"], "prefix wildcard"), ("%s NOT %s" % (t["a"], t["b"]), "exclude a term")]
        chips = "\n".join('    <a href="?q=%s"><code>%s</code> %s</a>' % (esc(quote_plus(q, safe="()*")), esc(q), note)
                          for q, note in queries)
        out.append('''
<section class="start" id="start" aria-label="Getting started" hidden>
  <h2>Query examples</h2>
  <div class="chips">
%s
  </div>
  <h2>Recent searches</h2>
  <ul class="recent" id="recent-list"></ul>
  <p class="none" id="recent-none">None yet in this browser.</p>
</section>

<div class="sx-out" id="out">
  <div id="results"></div>
  <aside id="pane" hidden aria-label="Passage in context">
    <div class="pane-bar">
      <span class="pname" id="pane-name"></span>
      <button type="button" class="ctl" id="pane-wider" title="Show more of the conversation around the hit">wider context</button>
      <a id="pane-open" href="#" target="_blank" rel="noopener" title="Open the interview at this turn, in a new tab">open in interview</a>
      <button type="button" class="close" id="pane-close" aria-label="Close the pane" title="Close">&times;</button>
    </div>
    <div class="pane-body" id="pane-body"></div>
  </aside>
</div>
''' % chips)

        def dlg(ident, head, body):
            return ('\n<dialog id="%s" class="syntax"><div class="box">\n  <div class="syntax-head"><strong>%s</strong>'
                    '<button type="button" class="close" aria-label="Close">&times;</button></div>\n%s\n</div></dialog>\n'
                    % (ident, head, body))
        forms = ", ".join(esc(f) for f in t["forms"])
        speakers = (" Timestamps and speaker names are not searched%s"
                    % ("; use the <strong>speakers</strong> filter instead." if has_res else "."))
        out.append(dlg("syntax", "Query syntax at a glance", '''  <table>
    <tr><td><code>%(a)s %(b)s</code></td><td>both words in the same speaker turn (implicit AND)</td></tr>
    <tr><td><code>%(a)s w/5 %(b)s</code></td><td>at most 5 words between them, either order</td></tr>
    <tr><td><code>%(a)s pre/5 %(b)s</code></td><td>&ldquo;%(a)s&rdquo; followed by &ldquo;%(b)s&rdquo;, at most 5 words between</td></tr>
    <tr><td><code>"%(phrase)s"</code></td><td>exact phrase</td></tr>
    <tr><td><code>(%(c)s OR %(d)s) w/10 "%(phrase)s"</code></td><td>groups and phrases as proximity operands</td></tr>
    <tr><td><code>%(prefix)s*</code></td><td>prefix wildcard: %(forms)s</td></tr>
    <tr><td><code>%(a)s NOT %(b)s</code></td><td>exclude speaker turns containing the second term</td></tr>
    <tr><td><code>a OR b AND c</code></td><td>precedence: proximity, then NOT, then AND, then OR; use parentheses</td></tr>
  </table>
  <p>Operators are read in capitals or lower case, so a lower-case <code>and</code>, <code>or</code> or <code>not</code> is an operator; to search for the word itself put it in a phrase: <code>"and"</code>. A hyphenated word such as <code>well-being</code> is searched as the phrase &ldquo;well being&rdquo;. Proximity never reaches across two speaker turns, nor across two interviews.%(speakers)s</p>'''
                       % {"a": a, "b": b, "c": c, "d": d, "phrase": phrase, "prefix": prefix, "forms": forms,
                          "speakers": speakers}))
        out.append(dlg("stemming", "Stemming or Exact", '''  <p><strong>Stemming</strong> (the default) reduces every word to its stem before matching, so a search for one form finds the others:</p>
  <table>
    <tr><td><code>connect</code></td><td>connects, connected, connecting, connection</td></tr>
    <tr><td><code>care</code></td><td>cares, cared, caring</td></tr>
    <tr><td><code>"young person"</code></td><td>also <em>young persons</em>: stemming applies inside phrases and proximity operands too</td></tr>
  </table>
  <p><strong>Exact</strong> matches only the form you type. Use it when the form of the word matters, when stemming casts too wide a net, or for a pseudonym. Both ignore capital letters and accents. A wildcard (<code>lead*</code>) matches the word as written in either.</p>'''))
        out.append(dlg("scopeinfo", "Terms in one speaker turn, or in one interview", '''  <p>All the terms of a query must normally fall in one <strong>speaker turn</strong>: one person speaking, from one timestamp to the next. That keeps <code>%(a)s AND %(b)s</code> to passages in which the two ideas actually meet.</p>
  <p><strong>Interview</strong> lets the terms fall anywhere in the same interview, so <code>%(a)s AND %(b)s</code> lists every interview that mentions both, with every turn that has either. <code>NOT</code> then excludes whole interviews.</p>'''
                       % {"a": a, "b": b}))
        if has_res:
            out.append(dlg("speakerinfo", "Speakers", '''  <p>Each turn carries its speaker's label from the transcript. <strong>Researchers</strong> are the turns labelled <em>[Researcher 1]</em>, Interviewer, Moderator or Facilitator, and any other label the project names as a researcher; <strong>participants</strong> are every other turn.</p>
  <p>The filter is applied before the query, so with <em>participants only</em> a <code>NOT</code> looks only at what participants said, and proximity skips over the researchers' turns.</p>'''))
        out.append(dlg("withininfo", "Search within these results", '''  <p>Runs a new query over <em>only the interviews in the current results</em>. An interview qualifies if it matched the earlier query anywhere, so the two queries need not land in the same turn. That is the difference from adding <code>AND</code> to the query, which demands both in one turn.</p>
  <p>The trail above the summary shows the steps, and <strong>back out</strong> returns to the previous set. <strong>Clear</strong> drops it. Export CSV respects it.</p>'''))
        site_js = json.dumps({"kind": "transcript", "title": "Search - %s" % self.title, "doc": "interview",
                              "docs": "interviews",
                              "groups": [{"k": g["code"], "label": g.get("label") or g["code"], "n": len(g["sources"])}
                                         for g in self.groups],
                              "recentKey": "qualcite.%s.search.recent" % self.pic["id"]},
                             ensure_ascii=True).replace("</", "<\\/")
        scripts = ('<script>\nwindow.SEARCH_SITE = %s;\n</script>\n<script src="search/corpus.js"></script>\n'
                   '<script src="search/engine.js"></script>\n<script src="search/ui.js"></script>\n' % site_js)
        out.append(self.close(scripts=scripts))
        return "".join(out)

    # ---- every file of the site ----------------------------------------
    # ---- themes, memos and notes (Gatehouse, step 4; decisions 12 and 13) --------
    KIND_LABEL = {"theme": "Theme", "memo": "Memo", "note": "Note"}

    def pasted_on(self, e):
        if not e.get("pasted"):
            return ""
        d = datetime.datetime.fromtimestamp(int(e["pasted"]))
        return "%d %s %d" % (d.day, d.strftime("%B"), d.year)

    def page_themes(self):
        shown = [e for e in self.themes if not e["archived"]]
        kept = [e for e in self.themes if e["archived"]]
        p = [self.open("Themes"),
             '<div class="crumbs"><a href="index.html">Overview</a>%sThemes</div>\n' % RSEP,
             '<h1>Themes, memos and notes</h1>\n',
             '<p class="lede">%s, written by an outside AI from the anonymised interviews and pasted back into Qualcite. '
             'Participants are named by their codes, as the AI gave them. The words quoted have not been checked '
             'against the interviews: check each against its turn before you use it.</p>\n'
             % esc(plural(len(shown), "entry", "entries")),
             '' if self.bundle else
             '<p class="th-disk small muted">Archive and Restore work when the site is opened with Open-site in its folder.</p>\n',
             '<div id="themes">\n']
        act = (lambda what, key, label: "") if self.bundle else (
            lambda what, key, label: '<button type="button" class="th-act" data-%s="%s" hidden>%s</button>' % (what, esc(key), label))
        if not shown:
            p.append('<p class="empty">Nothing to show: every entry is archived.</p>\n' if kept else
                     '<p class="empty">Nothing has been pasted back yet.</p>\n')
        for e in shown:
            p.append('<div class="theme-item" id="th-%s"><div class="th-kind">%s &middot; %s</div>'
                     '<h3><a href="themes/%s.html">%s</a></h3><p>%s</p>'
                     '<p class="th-meta">%s%s</p></div>\n'
                     % (esc(e["slug"]), esc(self.KIND_LABEL.get(e["kind"], e["kind"])), esc(self.pasted_on(e)),
                        esc(e["slug"]), esc(e["heading"]), esc(e["summary"]),
                        esc(plural(len(e["passages"]), "cited passage")),
                        "" if self.bundle else " &middot; " + act("archive", e["key"], "Archive")))
        if self.bundle and not kept:                 # a copy: nothing can be archived in it, so no empty Archive
            p.append('</div>\n')
            p.append(self.close())
            return "".join(p)
        p.append('</div>\n<details class="th-archive" id="th-archive"><summary>Archive (%d)</summary>\n' % len(kept))
        if kept:
            p.append("<ul>\n%s\n</ul>\n" % "\n".join(
                '<li><a href="themes/%s.html">%s</a> <span class="muted">(%s)</span>%s</li>'
                % (esc(e["slug"]), esc(e["heading"]), esc(self.KIND_LABEL.get(e["kind"], e["kind"]).lower()),
                   (" " + act("restore", e["key"], "Restore")) if not self.bundle else "")
                for e in kept))
        else:
            p.append('<p class="muted">Nothing is archived.</p>\n' if self.bundle else
                     '<p class="muted">Nothing is archived. An archived entry leaves the list above and is kept here.</p>\n')
        p.append("</details>\n")
        p.append(self.close())
        return "".join(p)

    def page_theme(self, e):
        p = [self.open(e["heading"], depth=1),
             '<div class="crumbs"><a href="../index.html">Overview</a>%s<a href="../themes.html">Themes</a>%s%s</div>\n'
             % (RSEP, RSEP, esc(e["heading"])),
             '<h1>%s</h1>\n' % esc(e["heading"]),
             '<p class="th-kind">%s &middot; pasted %s%s</p>\n'
             % (esc(self.KIND_LABEL.get(e["kind"], e["kind"])), esc(self.pasted_on(e)),
                " &middot; archived" if e["archived"] else ""),
             '<p class="lede">%s</p>\n' % esc(e["summary"])]
        if (e.get("body") or "").strip():
            p.append('<div class="words">%s</div>\n' % rich(e["body"]))
        p.append('<h2>Cited passages</h2>\n')
        if not e["passages"]:
            p.append('<p class="muted">None.</p>\n')
        p.append('<p class="small muted">The words quoted are as the AI gave them, and have not been checked. The link '
                 'opens the turn at that time; %s</p>\n'
                 % ("click its time to play the recording from there." if self.bundle else
                    "the recording plays from there when the site is opened with Open-site."))
        for x in e["passages"]:
            s = self.source.get(x.get("source")) if x.get("source") else None
            where = "%s, %s" % (esc(x["participant"]), esc(x["time"]))
            if s and x.get("tsf"):
                where = '<a href="../sources/%s.html#ts-%s">%s</a>' % (esc(s["slug"]), re.sub(r"[^0-9]", "-", x["tsf"]), where)
            elif s:
                where = ('<a href="../sources/%s.html">%s</a> <span class="muted">(that time is not in the interview: '
                         'the link opens the interview)</span>' % (esc(s["slug"]), where))
            else:
                where += ' <span class="muted">(no interview or participant of that name was found)</span>'
            p.append('<blockquote class="th-quote"><div class="th-where">%s</div>%s</blockquote>\n'
                     % (where, esc(x["quote"]).replace("\n", "<br>\n")))
        if e.get("prompt_text"):
            p.append('<details class="th-prompt"><summary>The prompt it answers</summary><pre>%s</pre></details>\n'
                     % esc(e["prompt_text"]))
        p.append(self.close(depth=1))
        return "".join(p)

    def routes(self):
        """{name in the site: a function that writes that page}. One page can be made
        without making the rest, which is how the site's own program shows the project
        as it is now (siteserve.py)."""
        out = {"index.html": self.page_index, "corpus.html": self.page_sources,
               "codebook.html": self.page_codebook, "search.html": self.page_search,
               "ethics.html": lambda: self.page_words("Ethics", "Ethics", "ethics"),
               "about.html": lambda: self.page_words("About", "About this site", "about"),
               "search/corpus.js": self.search_data}
        if self.groups:
            out["groups.html"] = self.page_groups
        for s in self.sources:
            out["sources/%s.html" % s["slug"]] = (lambda s=s: self.page_source(s))
        for c in self.codes:
            out["codes/%s.html" % c["slug"]] = (lambda c=c: self.page_code(c))
        if self.themes:
            out["themes.html"] = self.page_themes
            for e in self.themes:
                out["themes/%s.html" % e["slug"]] = (lambda e=e: self.page_theme(e))
        return out

    def files(self, each=None):
        """{name in the site: text} for the pages and the search data. The scripts and
        styles are copied from app/sitekit by write(). `each(j, n)` is told before page j of n."""
        routes, out = self.routes(), {}
        for j, (name, make) in enumerate(routes.items()):
            if each:
                each(j, len(routes))
            out[name] = make()
        return out

    def counts(self):
        return {"pages": 6 + (1 if self.groups else 0) + len(self.sources) + len(self.codes)
                + ((1 + len(self.themes)) if self.themes else 0),
                "interviews": len(self.sources), "codes": len(self.codes), "coded passages": len(self.codings),
                "groups": len(self.groups)}


WORD_RX = re.compile(r"[A-Za-z]+(?:['\u2019][A-Za-z]+)?")
# Function words and conversational filler, kept out of the example queries.
STOP = set("""
a about above across actually after again against all almost also although always am among an and
another any anybody anyone anything anyway are aren around as at away back be became because become
been before being below between both but by came can cannot could couldn did didn different do does
doesn doing don done down during each either else enough even ever every everybody everyone everything
few first for from further get gets getting go goes going gone good got gotta great had hadn has hasn
have haven having he her here hers herself him himself his how however i if in into is isn it its
itself just kind kinda know known knows last least less let like likely little lot lots made make makes
making many may maybe me might mine more most much must my myself need needs never new next no nobody
none nor not nothing now of off often oh ok okay on once one ones only onto or other others otherwise
our ours ourselves out over own part per perhaps put quite rather really right said same say saying
says see seem seemed seems seen several shall she should shouldn since so some somebody someone
something sometimes somewhere sort still such sure take taken takes taking tell than that thats the
their theirs them themselves then there these they thing things think thinking this those though
thought through thus to together too took toward towards try trying two um uh under until up upon us
use used using very via want wanted wants was wasn way ways we well went were weren what whatever when
where whether which while who whole whom whose why will with within without won would wouldn yeah yes
yet you your yours yourself yourselves
""".split())


# --------------------------------------------------------------------------
# Writing: the whole site, elsewhere first, then moved into place
# --------------------------------------------------------------------------
def kit_files(groups):
    """The scripts and styles every site carries, from app/sitekit."""
    names = ["style.css", "site.js", "code.js"] + (["group.js"] if groups else [])
    out = {"assets/" + n: os.path.join(KIT, n) for n in names}
    for n in ("engine.js", "ui.js", "search.css"):
        out["search/" + n] = os.path.join(KIT, "search", n)
    return out


def record(project, site_dir):
    """What is known of the last build, from records/site.json. Counts only."""
    try:
        d = model.read_json(project.path("records", RECORD))
    except (OSError, ValueError):
        d = {}
    d["exists"] = (model.site_owner(site_dir) in ("", project.id)
                   and os.path.isfile(os.path.join(site_dir, "index.html")))
    return d


def restored(study, locked):
    """(the picture with every interview's real wording, the maps between the two
    wordings, counts, and the mark of what it was all made from). IDENTIFIABLE:
    for pages in the locked store and this computer's own browser only. Take it
    with the study's lock held."""
    import edits
    pic = picture(study)
    asked = edits.reader(study, locked)
    rpic, maps, counts = restore.picture(study, pic, locked, asked)
    held = 0
    for s in rpic["sources"]:                        # a correction made to a wording the project no longer has
        s["aside"] = sorted(asked.aside.get(s["id"]) or {})
        held += len([1 for v in (s.get("edited") or {}).values() if v == "held"])
    counts["corrections held"] = held
    counts["corrections set aside"] = sum(len(s["aside"]) for s in rpic["sources"])
    names = real_names(study, locked)
    for s in rpic["sources"]:                        # 3.5.2: the participant's real name, for the Corpus page
        s["real"] = names.get(s["id"]) or []
    return rpic, maps, counts, mark_of(study, pic, locked)


_NAMES = {}                                         # the table's names, read once for each time it changes


def real_names(study, locked):
    """{source id: [the participant's real name]}, from the Participants sheet of the
    Anonymisation Table in the locked store: the row, or rows, whose code is the
    interview's. For the Corpus page (3.5.2, Adam). IDENTIFIABLE: for pages in the
    locked store and this computer's own browser only. An interview with no code,
    a row with no real name, no table, or a table that cannot be read: no name, and
    the pages are made without one. Take it with the study's lock held."""
    table = os.path.join(locked or "", model.TABLE_NAME)
    try:
        st = os.stat(table)
    except OSError:
        return {}
    groups = tuple(study.p.group_codes())
    key = (st.st_mtime_ns, st.st_size, groups)
    hit = _NAMES.get(table)
    if not hit or hit[0] != key:
        rows = []
        try:
            if model.PIPE not in sys.path:
                sys.path.insert(0, model.PIPE)
            import anon_table
            for rec in anon_table.Table(table, list(groups)).participants.values():
                code, name = (rec.get("pseudonym") or "").strip(), " ".join((rec.get("canonical") or "").split())
                if code and name:
                    rows.append((code, rec.get("group") or None, name))
        except (Exception, SystemExit):               # the pages do not wait for a table that cannot be read
            rows = []
        hit = _NAMES[table] = (key, rows)
    out = {}
    for s in study.sources:
        mine = [r for r in hit[1] if r[0] == (s.get("pseudonym") or "")]
        if any(r[1] == s.get("group") for r in mine):  # a code two groups share: the row of this interview's group
            mine = [r for r in mine if r[1] == s.get("group")]
        names = []
        for _code, _group, name in mine:
            if name.lower() not in [n.lower() for n in names]:
                names.append(name)
        if names:
            out[s["id"]] = names
    return out


def mark_of(study, pic, locked):
    """One number for everything a site is built from: the project, what step 3
    recorded, and the researcher's corrections. Kept in the project folder to tell
    whether the site is out of date; it is a number and says nothing of the text."""
    import edits
    files = [s.get("file") or "" for s in study.sources if s.get("file")]
    twins = {s["file"] for s in study.sources if s.get("file") and (s.get("built") or {}).get("mode") == "model"}
    what = fingerprint(pic) + restore.stamp(locked, files, twins) + edits.stamp(locked)
    return hashlib.sha1(what.encode("ascii")).hexdigest()


def status(study, site_dir, locked=""):
    """For step 5 of the Workflow page: when the site was built, what is in it, and
    whether the project has changed since. Take it with the study's lock held."""
    d = record(study.p, site_dir) if site_dir else {"exists": False}
    mark = d.pop("fingerprint", None)
    text = site_text(study.p)
    d["stale"] = bool(d["exists"]) and mark != mark_of(study, picture(study), locked)
    d["not_built"] = len([s for s in study.sources if not s.get("missing") and study.text(s) is None])
    d["no_record"] = len([s for s in study.sources if not s.get("missing") and s.get("file")
                          and study.text(s) is not None and (s.get("built") or {}).get("mode") != "model"
                          and restore.load(locked, s["file"]) is None]) if locked else 0
    d["text"] = {k: text[k] for k in DEFAULT_TEXT}
    d["text"]["title"] = text["title"] or study.p.name
    d["edited"], d["placeholders"] = text["edited"], text["placeholders"]
    d["folder"] = site_dir
    d["store"] = bool(locked)
    d["launcher"] = bool(site_dir) and os.path.isfile(os.path.join(site_dir, LAUNCHER))
    return d


def launcher_text(program, machine_file=None):
    """Open-site.cmd: starts the site's own program, which is kept with Qualcite. It
    names the Qualcite folder and nothing of the project: no project folder, no
    locked store, no recording."""
    script = os.path.join(program, "app", "siteserve.py")
    extra = ' --machine "%s"' % machine_file if machine_file else ""
    lines = ["@echo off",
             "rem Opens this Qualcite site in a window of its own, with its recordings and with coding.",
             "rem Double-click to start. Close the site's window to stop. No console window stays open.",
             'rem "Open-site.cmd console" starts it as before 6.1.0: this green window, and the site in the browser.',
             "title Qualcite site",
             "color 2F",
             'set "QC=%s"' % script,
             'set "SITE=%~dp0."',
             'cd /d "%~dp0.."',                      # not inside the site's folder, so that it can be replaced
             'if not exist "%QC%" (',
             "  echo The Qualcite program was not found where this site was built from:",
             '  echo   "%QC%"',
             "  echo Build the site again from Qualcite on this computer.",
             "  pause",
             "  exit /b 1",
             ")",
             'if /i "%~1"=="console" goto console',
             "where pyw >nul 2>nul",
             'if %%errorlevel%%==0 (start "" pyw -3 -B "%%QC%%" "%%SITE%%" --window%s & exit /b 0)' % extra,
             "where pythonw >nul 2>nul",
             'if %%errorlevel%%==0 (start "" pythonw -B "%%QC%%" "%%SITE%%" --window%s & exit /b 0)' % extra,
             ":console",
             "where py >nul 2>nul",
             'if %%errorlevel%%==0 (py -3 -B "%%QC%%" "%%SITE%%" --open%s) else (python -B "%%QC%%" "%%SITE%%" --open%s)'
             % (extra, extra),
             "if errorlevel 1 pause", ""]
    return "\r\n".join(lines)


def _lock_for(path):
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(os.path.normcase(os.path.abspath(path)), threading.Lock())


PATIENCE = 20.0     # seconds to wait for a folder another program is holding (OneDrive, while it uploads a site)


def _gone(path, patience=None):
    """Remove a folder Qualcite made, with patience: on Windows another program may
    hold a file in it. The locked store is in OneDrive, which keeps the files of a site
    just built open while it uploads them: about a second was not enough (seen on the
    university laptop, 2026-12-05), so this waits up to PATIENCE seconds, a little
    longer each time. A folder that goes at once costs no waiting."""
    patience = PATIENCE if patience is None else patience
    waited, pause = 0.0, 0.3
    while True:
        if not os.path.exists(path):
            return True
        shutil.rmtree(path, ignore_errors=True)
        if not os.path.exists(path):
            return True
        if waited >= patience:
            return False
        time.sleep(pause)
        waited += pause
        pause = min(pause * 1.6, 3.0)


def leftovers(site_dir):
    """Clear the working folders earlier builds left beside the site, those that will go.
    Returns how many would not: they are tried again at the next build."""
    parent, base = os.path.dirname(site_dir), os.path.basename(site_dir)
    try:
        names = os.listdir(parent)
    except OSError:
        return 0
    n = 0
    for name in sorted(names):
        if name.startswith((base + BUILDING, base + PREVIOUS)) and os.path.isdir(os.path.join(parent, name)):
            n += 0 if _gone(os.path.join(parent, name), patience=1.0) else 1
    return n


def _move(src, dst):
    """Rename a folder, with the same patience as _gone and for the same reason."""
    waited, pause = 0.0, 0.4
    while True:
        try:
            os.rename(src, dst)
            return
        except OSError:
            if waited >= PATIENCE:
                raise
            time.sleep(pause)
            waited += pause
            pause = min(pause * 1.6, 3.0)


STEPS = 4                # put the real wording back; make the pages; write them; put the site in place


def build(study, site_dir, version="", machine_file=None, locked=None, each=None):
    """Build the site from the project as it is now, with the real wording put back,
    and put it in place of the last one, in the locked store. Returns the record of
    the build: counts, never text."""
    if locked is None:
        locked = model.Machine(machine_file).locked_for(study.p)
    model.check_site_place(study.p, site_dir, locked)
    if each:
        each(0, STEPS)                                 # 3.1.0: how far, for the page's bar; numbers only
    with study.lock:
        rpic, _maps, counts, mark = restored(study, locked)
        project = study.p
    return write(project, rpic, site_dir, version, machine_file, locked=locked, mark=mark, restoring=counts,
                 each=each)


def write(project, pic, site_dir, version="", machine_file=None, locked="", mark=None, restoring=None, each=None):
    each = each or (lambda *a: None)
    site_dir = os.path.abspath(site_dir)
    model.check_site_place(project, site_dir, locked)
    with _lock_for(site_dir):
        site = Site(pic, version)
        each(1, STEPS)
        pages, counts = site.files(lambda j, n: each(1, STEPS, j, n)), site.counts()
        when = model.now()
        # A working folder of its own for every build (2.9.27). Until then the two had fixed names
        # and a build stopped if one left by an earlier build could not be cleared, which on
        # OneDrive it sometimes cannot be, for hours. What an earlier build left is cleared if it
        # will go, and otherwise left for a later build: it never stops this one.
        left = leftovers(site_dir)
        stamp = time.strftime("%Y%m%d-%H%M%S") + "-%d" % (time.time() * 1000 % 1000)
        new, old = site_dir + BUILDING + "-" + stamp, site_dir + PREVIOUS + "-" + stamp
        each(2, STEPS)
        for j, name in enumerate(sorted(pages)):
            each(2, STEPS, j, len(pages))
            path = os.path.join(new, *name.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(pages[name])
        for name, src in sorted(kit_files(pic["groups"]).items()):
            path = os.path.join(new, *name.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            shutil.copyfile(src, path)
        with open(os.path.join(new, LAUNCHER), "w", encoding="utf-8", newline="") as f:
            f.write(launcher_text(model.PROGRAM, machine_file))
        model.write_json(os.path.join(new, MARKER),
                         {"_about": "IDENTIFIABLE: a site built by Qualcite, with real names. It belongs in the "
                                    "locked store; never share it and never show it to an AI. Qualcite replaces this whole "
                                    "folder each time the site is built, so keep nothing of your own in it. "
                                    "To open the site with its recordings, double-click Open-site.cmd.",
                          "project": project.id, "built": when, "version": version, "counts": counts,
                          "restoring": restoring or {}})
        had = os.path.isdir(site_dir)
        each(3, STEPS)
        try:
            if had:
                _move(site_dir, old)
            try:
                _move(new, site_dir)
            except OSError:
                if had:
                    _move(old, site_dir)             # put the earlier site back, whole
                raise
        except OSError:
            _gone(new)
            raise ValueError("The site folder could not be replaced. Another program may have one of its files "
                             "open, or OneDrive may be busy with it. If the site is open in its own window, close "
                             "that window, then build again. The earlier site is left as it was.")
        _gone(old, patience=3.0)                     # a later build clears what is left
        if left or os.path.exists(old):
            counts = dict(counts, **{"working folders of earlier builds not yet cleared": left + int(os.path.exists(old))})
        rec = {"built": when, "version": version, "counts": counts, "restoring": restoring or {},
               "fingerprint": mark or fingerprint(pic)}
        model.write_json(project.path("records", RECORD), rec)
        return dict(rec, exists=True, stale=False, folder=site_dir)


def resolve(site_dir, rel):
    """The file of the built site that an address names, or None. Only a file inside
    the site folder, of a kind a site holds; never anything else."""
    rel = (rel or "index.html").replace("\\", "/")
    parts = [p for p in rel.split("/")]
    if not parts or any(p in ("", ".", "..") or p.startswith(".") or ":" in p for p in parts):
        return None
    if os.path.splitext(parts[-1])[1].lower() not in SERVED or parts[-1] == MARKER:
        return None
    base = os.path.realpath(site_dir)
    path = os.path.realpath(os.path.join(base, *parts))
    if not path.startswith(base + os.sep) or not os.path.isfile(path):
        return None
    return path
