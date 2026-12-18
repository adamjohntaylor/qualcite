#!/usr/bin/env python3
"""wording.py - the fixed words of Qualcite's pages, and its Help, read from files the researcher
can edit (Adam, 2026-12-18; 3.6.0; Help since 3.6.1).

The headings, the sub-headings, the words on the buttons and the text of the pop-ups of
Qualcite's own pages (Projects, Workflow, Settings) are not written in app/ui/app.js. They are
in one plain text file, `app/ui/wording.txt`, which the researcher may edit in Notepad. This
module reads that file and gives the page each entry as HTML (`GET /ui/wording.json`), and it
is the one place that knows the file's rules: the page and the checks both ask it, so a change
to the file cannot put them out of step.

THE FILE
    # a line that begins with one # is a note, and is not shown anywhere
    [step1.heading]                 a name in square brackets, on a line of its own
    Zoom files                      then the words, up to the next name

A name is lower-case words joined by full stops and hyphens, with at least one full stop.
Its ending says what the words are:

    .heading        the bold heading of a card or a part of one
    .sub-heading    the lighter words beside or under a heading
    .button         the words on a button
    .pop-up-hint    what an i button says when the pointer rests on it
    .pop-up-title   the title of the pop-up that the i button opens
    .pop-up         the text of that pop-up
    .question-title, .question      a box that asks before something long is started
    .text           a long text laid out in blocks, as a pop-up is: a section of Help (3.6.1)

HELP (3.6.1) is `app/ui/help.txt`, in the same form and read by this module: `[help.heading]`
and `[help.sub-heading]` for the top of the page, then for each section `[help.<id>.heading]`
and `[help.<id>.text]`, in the order the page shows them; <id> is the section's address
(#/help/<id>). Its text may also have, each at the start of a block:
    - item          lines of a list (a line with no "- " carries the item on)
    1. item         lines of a numbered list
    > words         a note, set apart
    ~ words         small print
    ## Words {#id}  a small heading, with its own address (#/help/id); ### for a smaller one
    <...>           a block that begins with < is HTML, passed through as written
and a backslash before a star for a star that is not italic. In Help a table's rows are drawn as Help's tables are.

IN THE WORDS
    `code`    **bold**    *italic*
    {name}    a place where Qualcite puts a name or a number: leave it as it is
    HTML is passed through as written (a link, <br>).

IN A POP-UP (.pop-up and .question), also:
    a blank line starts a new paragraph (the first paragraph of a .pop-up is its lead);
    a line  `Term | what it means`  is a row of a two-column table;
    a line that begins  `## `  is a small heading.

WHAT STAYS IN THE PROGRAM: every sentence put together from counts or from the state of the
project (the Now line, the lines under the buttons, messages), the names of boxes to type in,
and the names of the eight parts of the run, which are the run's own names.

An entry the page asks for that is not in the file is shown as its name in square brackets,
so a slip is seen at once and nothing else on the page is lost. The file is read again
whenever it has changed: reload the page (F5); Qualcite need not be started again.

Standard library only. No connection of any kind.
"""
import html
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "ui", "wording.txt")
ENV = "QUALCITE_WORDING"           # for the checks: another file to read in its place
HELP = os.path.join(HERE, "ui", "help.txt")
HELP_ENV = "QUALCITE_HELP"         # for the checks: another Help file

NAME = re.compile(r"^\[([a-z0-9]+(?:-[a-z0-9]+)*(?:\.[a-z0-9]+(?:-[a-z0-9]+)*)+)\]\s*$")
BLOCKS = (".pop-up", ".question", ".text")    # the endings whose words are laid out in blocks
ROW = " | "


def path(which="words"):
    if which == "help":
        return os.environ.get(HELP_ENV) or HELP
    return os.environ.get(ENV) or FILE


def parse(text):
    """The entries of the file as written: ({name: words}, [names in order], [problems])."""
    entries, order, problems, where = {}, [], [], {}
    open_ = {"name": None, "lines": [], "again": False}

    def close():
        name = open_["name"]
        if name is None or open_["again"]:
            return
        words = re.sub(r"\n{3,}", "\n\n", "\n".join(open_["lines"]).strip("\n"))
        if not words.strip():
            problems.append("%s has no words under it (line %d)." % (name, where[name]))
        entries[name] = words
        order.append(name)

    for at, line_ in enumerate(text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        m = NAME.match(line_)
        if m:
            close()
            name = m.group(1)
            again = name in where
            if again:
                problems.append("%s is in the file twice (lines %d and %d). The first is used."
                                % (name, where[name], at))
            else:
                where[name] = at
            open_.update(name=name, lines=[], again=again)
            continue
        if line_.startswith("#") and not line_.startswith("##"):
            continue                               # a note
        if open_["name"] is None:
            if line_.strip():
                problems.append("Line %d comes before the first name in square brackets, and is not used." % at)
            continue
        open_["lines"].append(line_.rstrip())
    close()
    return entries, order, problems


def inline(words):
    """`code`, **bold** and *italic* as HTML. Everything else is left as written."""
    kept = []

    def keep(m):
        kept.append("<code>" + m.group(1) + "</code>")
        return "\x00%d\x00" % (len(kept) - 1)

    s = re.sub(r"`([^`\n]+)`", keep, words)
    s = s.replace("\\*", "\x01")                 # \* is a star that is not italic
    s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", s)
    return re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m.group(1))], s).replace("\x01", "*")


def line(words):
    """A heading, a sub-heading or the words of a button: one run of words."""
    return inline(" ".join(x.strip() for x in words.split("\n") if x.strip()))


def block(words, lead=True, table_class=""):
    """Blocks: paragraphs, rows of a two-column table, small headings; and, for Help, lists,
    notes, small print and HTML as written. Where a pop-up opens with a paragraph, that
    paragraph is its lead."""
    out, rows = [], []
    tag = '<table class="%s">' % table_class if table_class else "<table>"

    def table():
        if rows:
            out.append(tag + "".join("<tr><td>%s</td><td>%s</td></tr>" % (inline(a), inline(b))
                                     for a, b in rows) + "</table>")
            del rows[:]

    def items(lines, mark):
        got = []
        for x in lines:
            m = mark.match(x)
            if m:
                got.append(x[m.end():])
            elif got:
                got[-1] += " " + x                 # an item carried on to the next line
            else:
                got.append(x)
        return "".join("<li>%s</li>" % inline(x) for x in got)

    for part in re.split(r"\n\s*\n", words.strip("\n")):
        raw = part.strip("\n")
        lines = [x.strip() for x in part.split("\n") if x.strip()]
        if not lines:
            continue
        if ROW in lines[0]:
            for x in lines:
                if ROW in x:
                    a, b = x.split(ROW, 1)
                    rows.append([a.strip(), b.strip()])
                else:                              # a long row carried on to the next line
                    rows[-1][1] += " " + x
            continue
        table()
        if lines[0].startswith("<"):               # HTML, as written
            out.append("\n".join(x.strip() for x in raw.split("\n")))
            continue
        if lines[0].startswith("- "):
            out.append("<ul>" + items(lines, re.compile(r"- ")) + "</ul>")
            continue
        if re.match(r"\d+\. ", lines[0]):
            out.append("<ol>" + items(lines, re.compile(r"\d+\. ")) + "</ol>")
            continue
        m = re.match(r"(#{2,3}) (.*?)(?:\s*\{#([a-z0-9-]+)\})?$", lines[0])
        if m:
            h = "h3" if len(m.group(1)) == 2 else "h4"
            out.append("<%s%s>%s</%s>" % (h, ' id="%s"' % m.group(3) if m.group(3) else "", inline(m.group(2).strip()), h))
            lines = lines[1:]
            if not lines:
                continue
        cls = ""
        if lines[0].startswith("> "):
            cls, lines[0] = ' class="note"', lines[0][2:]
        elif lines[0].startswith("~ "):
            cls, lines[0] = ' class="small muted"', lines[0][2:]
        elif lead and not out:
            cls = ' class="lead"'
        out.append("<p%s>%s</p>" % (cls, inline(" ".join(lines))))
    table()
    return "".join(out)


def render(name, words):
    if name.endswith(BLOCKS):
        return block(words, lead=name.endswith(".pop-up"), table_class="plain" if name.startswith("help.") else "")
    return line(words)


_seen = {}


def page(which="words"):
    """What the page is given: {"words": {name: HTML}, "problems": [...], "file": path}, from
    wording.txt, or with which="help" from help.txt. Read again only when the file has changed."""
    p = path(which)
    try:
        st = os.stat(p)
        key = (p, st.st_mtime_ns, st.st_size)
    except OSError:
        key = (p, None, None)
    if which in _seen and _seen[which][0] == key:
        return _seen[which][1]
    try:
        with open(p, encoding="utf-8") as f:
            entries, order, problems = parse(f.read())
    except (OSError, UnicodeDecodeError) as err:
        entries, order = {}, []
        problems = ["%s could not be read (%s): %s" % (os.path.basename(p), p, err.__class__.__name__)]
    got = {"words": {k: render(k, entries[k]) for k in order}, "problems": problems, "file": p}
    _seen[which] = (key, got)
    return got


def words(name, **fill):
    """One entry as the page shows it (HTML), with any {name} filled in. For the checks."""
    s = page()["words"].get(name, "[" + name + "]")
    for k, v in fill.items():
        s = s.replace("{" + k + "}", str(v))
    return s


def text(name, **fill):
    """One entry as it reads on the page: no markup. For the checks."""
    s = re.sub(r"<br\s*/?>", "\n", words(name, **fill))
    return html.unescape(re.sub(r"<[^>]+>", "", s))
