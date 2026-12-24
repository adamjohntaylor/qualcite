#!/usr/bin/env python3
"""Tests on the wording file (3.6.0): app/ui/wording.txt, which holds the headings, the
sub-headings, the words on the buttons and the pop-ups of Qualcite's pages; on Help's file
(3.6.1), app/ui/help.txt; and on app/wording.py, which reads them.

    python -B -m unittest discover -s tests -v

What is held here: the file as it is now reads with nothing wrong; the page asks for every
entry in it and for no entry that is not in it; the rules of the file; a change to the file
is given to the page at its next request. None of these checks spells out the words
themselves, so the researcher can change any of them without failing a check.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
import make_synthetic_study as syn      # noqa: E402
import wording                          # noqa: E402
from test_app import Server             # noqa: E402

ENDINGS = (".heading", ".sub-heading", ".button", ".label", ".pop-up-hint", ".pop-up-title", ".pop-up",
           ".question-title", ".question")
LINKS = r'href="#/help/([a-z0-9-]+)"' 
FILLED = {"n", "where", "ai", "ai_user", "if_groups",     # the {names} the page fills in
          "have", "latest", "from", "when"}                # 6.5.0: the versions and the date of an update


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def asked_for():
    """Every name app.js asks the file for, read from its code."""
    js = read("app", "ui", "app.js")
    names = set(re.findall(r"'([a-z0-9-]+(?:\.[a-z0-9-]+)*(?:%s))'" % "|".join(re.escape(e) for e in ENDINGS), js))
    names = {n for n in names if not n.startswith("help.")}          # Help's own file (3.6.1)
    for stem in re.findall(r"\binfo\('[a-z0-9-]+', '([a-z0-9.-]+)'\)", js):
        names.add(stem + ".pop-up-hint")
    for stem in re.findall(r"\binfoDialog\('[a-z0-9-]+', '([a-z0-9.-]+)'", js):
        names.update((stem + ".pop-up-title", stem + ".pop-up"))
    for stem in re.findall(r"\bcard\(\d, '([a-z0-9.-]+)', '", js):
        names.update((stem + ".heading", stem + ".sub-heading", stem + ".pop-up-hint"))
    for stem in re.findall(r"\bjob\('\w', '([a-z0-9.-]+)', '", js):
        names.update((stem + ".heading", stem + ".pop-up-hint"))
    parts = re.search(r"var PARTS = \[(.*?)\];", js, re.S).group(1)
    for _run_name, second in re.findall(r"\['([^']+)', '([a-z]+)'\]", parts):
        names.add("step4.part.%s.sub-heading" % second)
        if second != "site":                       # the site's own buttons are step4.site.*
            names.add("step4.part.%s.button" % second)
    return names


class TheFile(unittest.TestCase):
    """app/ui/wording.txt as it is now, whatever its words."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.entries, cls.order, cls.problems = wording.parse(read("app", "ui", "wording.txt"))

    def test_1_it_reads_with_nothing_wrong(self):
        self.assertEqual(self.problems, [])
        self.assertGreater(len(self.order), 250)
        self.assertEqual(len(self.order), len(set(self.order)))

    def test_2_the_page_asks_for_every_entry_and_for_none_that_is_not_there(self):
        asked, there = asked_for(), set(self.order)
        self.assertEqual(sorted(asked - there), [], "asked for by app.js, not in wording.txt: %s" % sorted(asked - there))
        self.assertEqual(sorted(there - asked), [], "in wording.txt, never asked for by app.js: %s" % sorted(there - asked))

    def test_3_every_name_ends_in_one_of_the_endings_the_file_explains(self):
        lines = read("app", "ui", "wording.txt").split("\n")
        head = "\n".join(lines[:[bool(wording.NAME.match(x)) for x in lines].index(True)])      # the notes above the first entry
        for name in self.order:
            self.assertTrue(name.endswith(ENDINGS), name)
        for ending in ENDINGS:
            self.assertIn("#       " + ending + " ", head, "the notes at the top of the file do not explain " + ending)

    def test_4_a_pop_up_is_paragraphs_rows_and_small_headings(self):
        for name in self.order:
            shown = wording.render(name, self.entries[name])
            self.assertTrue(shown.strip(), name)
            if name.endswith(wording.BLOCKS):
                outer = re.sub(r"<table>.*?</table>", "<table></table>", shown)
                self.assertEqual(re.sub(r"<p( class=\"lead\")?>.*?</p>|<table></table>|<h3>.*?</h3>", "", outer), "", name)
                self.assertEqual(shown.count('class="lead"'), 1 if name.endswith(".pop-up") and shown.startswith("<p") else 0, name)
            else:
                self.assertNotIn("\n", shown, name)
            self.assertEqual(shown.count("<b>"), shown.count("</b>"), name)
            self.assertEqual(shown.count("<em>"), shown.count("</em>"), name)
            self.assertEqual(shown.count("<code>"), shown.count("</code>"), name)

    def test_5_what_is_in_curly_brackets_is_something_the_page_fills_in(self):
        for name in self.order:
            for word in re.findall(r"\{([^{}\s]*)\}", self.entries[name]):
                self.assertIn(word, FILLED, "%s has {%s}" % (name, word))

    def test_6_it_names_no_address_outside_this_computer_and_carries_no_script(self):
        text = read("app", "ui", "wording.txt")
        self.assertEqual(re.findall(r"https?://(?!localhost)[^\s'\"<`]+", text), [])
        self.assertNotIn("<script", text.lower())
        self.assertNotIn("javascript:", text.lower())
        for name in self.order:                    # a link in a pop-up goes to a place in Qualcite's own pages
            for href in re.findall(r'href="([^"]*)"', self.entries[name]):
                self.assertTrue(href.startswith("#/"), "%s links to %s" % (name, href))

    def test_7_nothing_of_another_study_was_carried_in(self):
        text = read("app", "ui", "wording.txt")
        for word in ("cohort", "GenIFER", "Strong Beginnings", "pre-service teacher", "beginning teacher", "mentor teacher",
                     "ITE educator", "Adam Taylor"):
            self.assertNotIn(word.lower(), text.lower())
        for code in ("PST", "BT", "MT", "ITE"):
            self.assertIsNone(re.search(r"(?<![A-Za-z])%s(?![A-Za-z])" % code, text), code)

    def test_8_the_fixed_words_are_no_longer_written_in_the_page_s_code(self):
        js = read("app", "ui", "app.js")
        self.assertEqual(re.findall(r"\binfoDialog\('[a-z0-9-]+', '[^']* [^']*'", js), [])       # a pop-up's title
        self.assertEqual(re.findall(r"\binfo\('[a-z0-9-]+', '[^']* [^']*'\)", js), [])           # an i button's hint
        for name in self.order:
            words = wording.line(self.entries[name]).replace("'", "\\'")
            if name.endswith(".button"):
                self.assertNotIn(">" + words + "</button>", js, name)
            elif name.endswith(".heading"):
                for written in ("<summary>" + words + "<", ">" + words + "</h", words + "' + info("):
                    self.assertNotIn(written, js, name)


class HelpFile(unittest.TestCase):
    """app/ui/help.txt (3.6.1), whatever its words."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.entries, cls.order, cls.problems = wording.parse(read("app", "ui", "help.txt"))
        cls.sections = [n[len("help."):-len(".heading")] for n in cls.order if n.endswith(".heading") and n != "help.heading"]

    def test_1_it_reads_with_nothing_wrong_and_each_section_has_a_heading_and_a_text(self):
        self.assertEqual(self.problems, [])
        self.assertEqual(self.order[:2], ["help.heading", "help.sub-heading"])
        self.assertGreaterEqual(len(self.sections), 15)
        self.assertEqual(len(self.sections), len(set(self.sections)))
        self.assertEqual(self.order[2:], [n for s in self.sections for n in ("help.%s.heading" % s, "help.%s.text" % s)])

    def test_2_every_link_to_help_goes_to_a_place_that_is_in_it(self):
        shown = "".join(wording.render(n, self.entries[n]) for n in self.order)
        places = set(self.sections) | set(re.findall(r'<h[34] id="([a-z0-9-]+)"', shown))
        linked = set(re.findall(LINKS, shown)) | set(re.findall(LINKS, read("app", "ui", "app.js")))
        words, _order, _p = wording.parse(read("app", "ui", "wording.txt"))
        for n, w in words.items():
            linked |= set(re.findall(LINKS, wording.render(n, w)))
        linked |= set(re.findall(r"#/help/([a-z0-9-]+)", read("app", "ui", "app.js")))
        self.assertGreater(len(linked), 5)
        self.assertEqual(sorted(linked - places), [])
        self.assertEqual(len(places), len(self.sections) + len(re.findall(r'<h[34] id=', shown)))      # no address twice

    def test_3_a_section_is_blocks_the_page_can_show(self):
        for name in self.order:
            shown = wording.render(name, self.entries[name])
            self.assertTrue(shown.strip(), name)
            bare = re.sub(r"<code>.*?</code>", "", shown)                       # an example in code is words
            self.assertNotIn("[help.", bare, name)
            for t in ("b", "em", "code", "ul", "ol", "li", "table", "p"):
                self.assertEqual(shown.count("<%s>" % t) + shown.count("<%s " % t), shown.count("</%s>" % t), "%s: <%s>" % (name, t))
            self.assertEqual(re.findall(r"\{[^}]*\}", bare), [], name)            # every {#id} became an address

    # 6.5.1 (Adam, 2026-12-25): Help links to the ethics pack and gives Qualcite's citation with its DOI.
    # These two addresses and no other; the researcher's own browser opens them, Qualcite connects to neither.
    OUTSIDE = ("https://github.com/adamjohntaylor/qualcite/blob/main/docs/ethics/ETHICS-PACK.md",
               "https://doi.org/10.26188/35471080")

    def test_4_no_address_outside_this_computer_but_the_two_named_no_script_and_nothing_of_another_study(self):
        text = read("app", "ui", "help.txt")
        out = [h for h in re.findall(r'href="([^"]*)"', text) if not h.startswith("#/")]
        self.assertEqual(sorted(set(out)), sorted(self.OUTSIDE))
        self.assertNotIn("<script", text.lower())
        self.assertNotIn("javascript:", text.lower())

    def test_5_the_old_help_page_is_kept_in_the_archive_and_no_longer_read(self):
        self.assertFalse(os.path.exists(os.path.join(ROOT, "app", "ui", "help.html")))
        self.assertTrue(os.path.exists(os.path.join(ROOT, "app", "ui", "archive", "2026-12-18_help.html")))
        self.assertNotIn("help.html", read("app", "ui", "app.js"))


class TheRules(unittest.TestCase):
    """What app/wording.py makes of a file."""

    def test_1_names_notes_and_words(self):
        e, order, problems = wording.parse("# a note\n\n[a.heading]\nZoom files\n# another note\n\n[a.b-c.button]\n  Sort the inbox  \n")
        self.assertEqual((order, problems), (["a.heading", "a.b-c.button"], []))
        self.assertEqual(wording.render("a.heading", e["a.heading"]), "Zoom files")
        self.assertEqual(wording.render("a.b-c.button", e["a.b-c.button"]), "Sort the inbox")

    def test_2_what_is_not_a_name_is_words(self):
        e, order, _ = wording.parse("[a.pop-up]\nIt writes [a name] or\n[council A]\n[name]\n[A.Heading]\nas a marker.\n")
        self.assertEqual(order, ["a.pop-up"])
        self.assertIn("[council A] [name] [A.Heading] as a marker.", wording.render("a.pop-up", e["a.pop-up"]))

    def test_3_a_file_saved_by_notepad_reads_the_same(self):
        plain = "[a.heading]\nOne\n\n[a.pop-up]\nLead.\n\nTerm | meaning\n"
        self.assertEqual(wording.parse("\ufeff" + plain.replace("\n", "\r\n")), wording.parse(plain))

    def test_4_what_is_wrong_is_said_and_the_rest_is_kept(self):
        e, order, problems = wording.parse("loose\n[a.heading]\nOne\n[b.heading]\n\n[a.heading]\nTwo\n[c.heading]\nThree\n")
        self.assertEqual(order, ["a.heading", "b.heading", "c.heading"])
        self.assertEqual((e["a.heading"], e["c.heading"]), ("One", "Three"))
        self.assertEqual(len(problems), 3)
        self.assertTrue(any("Line 1 " in p for p in problems) and any("twice" in p and "lines 2 and 6" in p for p in problems)
                        and any(p.startswith("b.heading has no words") for p in problems), problems)

    def test_5_code_bold_and_italic(self):
        self.assertEqual(wording.line("the `.vtt` file, *site* and **Now**"), "the <code>.vtt</code> file, <em>site</em> and <b>Now</b>")
        self.assertEqual(wording.line("`a*b*c` and 2 * 3 * 4 and *two words*"), "<code>a*b*c</code> and 2 * 3 * 4 and <em>two words</em>")
        self.assertEqual(wording.line("Accept all ({n})"), "Accept all ({n})")
        self.assertEqual(wording.line('see <a href="#/help/word">Help</a>'), 'see <a href="#/help/word">Help</a>')

    def test_6_a_pop_up_s_paragraphs_rows_and_headings(self):
        shown = wording.block("The lead.\n\nSecond paragraph,\nstill the second.\n\nTerm one | what **it** means\nTerm two | first line<br>\n    second line\n\n"
                              "Term three | after a blank line\n\n## A small heading\n\nLast.")
        self.assertEqual(shown, '<p class="lead">The lead.</p><p>Second paragraph, still the second.</p>'
                         "<table><tr><td>Term one</td><td>what <b>it</b> means</td></tr><tr><td>Term two</td><td>first line<br> second line</td></tr>"
                         "<tr><td>Term three</td><td>after a blank line</td></tr></table><h3>A small heading</h3><p>Last.</p>")
        self.assertEqual(wording.render("x.question", "One.\n\nTwo."), "<p>One.</p><p>Two.</p>")              # a question has no lead
        self.assertEqual(wording.render("x.pop-up", "Term | meaning\n\nAfter."), "<table><tr><td>Term</td><td>meaning</td></tr></table><p>After.</p>")

    def test_6b_help_s_lists_notes_small_print_and_addresses(self):
        shown = wording.render("help.x.text", "- one\ncarried on\n- two\n\n1. a\n7. b\n\n> A note.\n\n~ Small print.\n\n"
                               "## A heading {#here}\n\n### Smaller {#there}\nWords \\*.qdpx\n\nTerm | meaning\n\n<table>\n<tr><td>as written</td></tr>\n</table>")
        self.assertEqual(shown, '<ul><li>one carried on</li><li>two</li></ul><ol><li>a</li><li>b</li></ol><p class="note">A note.</p>'
                         '<p class="small muted">Small print.</p><h3 id="here">A heading</h3><h4 id="there">Smaller</h4><p>Words *.qdpx</p>'
                         '<table class="plain"><tr><td>Term</td><td>meaning</td></tr></table><table>\n<tr><td>as written</td></tr>\n</table>')
        self.assertEqual(wording.render("x.pop-up", "Term | meaning"), "<table><tr><td>Term</td><td>meaning</td></tr></table>")   # a pop-up's table as before

    def test_7_the_file_is_read_again_when_it_has_changed_and_a_missing_name_shows_in_brackets(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-wording-")
        was = os.environ.get(wording.ENV)
        try:
            path = os.path.join(tmp, "wording.txt")
            os.environ[wording.ENV] = path
            self.assertEqual(wording.page()["words"], {})                # no file: nothing, and it says so
            self.assertEqual(len(wording.page()["problems"]), 1)
            self.assertEqual(wording.words("a.heading"), "[a.heading]")
            with open(path, "w", encoding="utf-8") as f:
                f.write("[a.heading]\nOne & *two*\n[a.button]\nReject the {n} already there\n")
            self.assertEqual((wording.words("a.heading"), wording.text("a.heading")), ("One & <em>two</em>", "One & two"))
            self.assertEqual(wording.text("a.button", n=3), "Reject the 3 already there")
            self.assertEqual(wording.words("b.heading"), "[b.heading]")
            with open(path, "w", encoding="utf-8") as f:
                f.write("[a.heading]\nAnother\n")
            self.assertEqual((wording.words("a.heading"), wording.words("a.button")), ("Another", "[a.button]"))
        finally:
            if was is None:
                os.environ.pop(wording.ENV, None)
            else:
                os.environ[wording.ENV] = was
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertGreater(len(wording.page()["words"]), 250)            # and back to Qualcite's own file


class ToThePage(unittest.TestCase):
    """The words as the running program gives them to its page."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-wording-app-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        cls.file = os.path.join(cls.tmp, "wording.txt")
        shutil.copyfile(wording.FILE, cls.file)
        cls.was = os.environ.get(wording.ENV)
        os.environ[wording.ENV] = cls.file
        cls.s = Server(cls.p["machine"])

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        if cls.was is None:
            os.environ.pop(wording.ENV, None)
        else:
            os.environ[wording.ENV] = cls.was
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def got(self):
        status, _headers, body = self.s.raw("GET", "/ui/wording.json")
        self.assertEqual(status, 200)
        return json.loads(body.decode("utf-8"))

    def test_1_the_page_is_given_every_entry_as_the_file_has_it(self):
        got = self.got()
        self.assertEqual(sorted(got), ["problems", "words"])             # and not where the file is on this computer
        self.assertEqual(got["problems"], [])
        self.assertEqual(got["words"], wording.page()["words"])
        self.assertEqual(set(got["words"]), asked_for())
        self.assertEqual(self.s.raw("GET", "/ui/wording.txt")[0], 200)

    def test_1b_help_is_given_as_help_txt_has_it(self):
        status, _headers, body = self.s.raw("GET", "/ui/help.json")
        self.assertEqual(status, 200)
        got = json.loads(body.decode("utf-8"))
        self.assertEqual(sorted(got), ["problems", "words"])
        self.assertEqual((got["problems"], got["words"]), ([], wording.page("help")["words"]))
        self.assertEqual(self.s.raw("GET", "/ui/help.html")[0], 404)

    def test_2_a_change_to_the_file_is_given_at_the_next_request_with_nothing_started_again(self):
        with open(self.file, encoding="utf-8") as f:
            kept = f.read()
        try:
            lines = kept.split("\n")
            lines[lines.index("[step1.heading]") + 1] = "Zoom downloads"
            time.sleep(0.05)
            with open(self.file, "w", encoding="utf-8", newline="\r\n") as f:
                f.write("\n".join(lines))
            got = self.got()
            self.assertEqual(got["words"]["step1.heading"], "Zoom downloads")
            self.assertEqual(got["problems"], [])
            self.assertEqual(len(got["words"]), len(asked_for()))
        finally:
            with open(self.file, "w", encoding="utf-8", newline="\n") as f:
                f.write(kept)
        self.assertNotEqual(self.got()["words"]["step1.heading"], "Zoom downloads")


if __name__ == "__main__":
    unittest.main()
