#!/usr/bin/env python3
"""Tests on the site (roadmap Phase 6): static pages built from the project,
replaced whole, holding anonymised text and no path, with recordings played by
Qualcite by source id.

    python -B -m unittest discover -s tests -v

Everything here is invented text in temporary folders, or the synthetic study.
The check that a recording plays from a clicked timestamp is in
tests/browser_check.py, which needs a browser.
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app", "qualcite.py")
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_synthetic_study as syn      # noqa: E402
import model                            # noqa: E402
import qdpx                             # noqa: E402
import sitebuild                        # noqa: E402
from study import Study                 # noqa: E402
from test_app import Server, Site, leaks_in   # noqa: E402
from test_qdpx import code_passage, make, sid     # noqa: E402

TAG = re.compile(r"<[^>]+>")
MARK = re.compile(r'<mark style="background:([^"]+)" data-ids="([^"]*)" title="([^"]*)">(.*?)</mark>', re.S)


def locked_of(st):
    """A hand-made project's locked store: beside the project folder, never inside it.
    (A project made by the app has its own, known to the machine file.)"""
    path = os.path.join(os.path.dirname(os.path.abspath(st.root)), "Locked")
    os.makedirs(path, exist_ok=True)
    return path


def site_of(st):
    """The site's own folder: 'web' in the locked store, and nowhere else (2.0.0)."""
    return os.path.join(locked_of(st), "web")


def read(st, *parts):
    with open(os.path.join(site_of(st), *parts), encoding="utf-8") as f:
        return f.read()


def pages(site):
    """{name in the site: text} for every file of a built site."""
    out = {}
    for d, _dirs, files in os.walk(site):
        for name in files:
            path = os.path.join(d, name)
            with open(path, encoding="utf-8") as f:
                out[os.path.relpath(path, site).replace(os.sep, "/")] = f.read()
    return out


def highlighted(page):
    """{coding id: the words marked for it on a source page, turn by turn}"""
    got = {}
    for _colour, ids, _title, inner in MARK.findall(page):
        words = html.unescape(TAG.sub("", inner.replace("<br>\n", "\n")))
        for i in ids.split():
            got.setdefault(i, []).append(words)
    return got


def coded(st):
    """The small project of test_qdpx, with a codebook of three and four codings."""
    top = st.add_code("Consultation", description="Being asked, or not, before a decision")
    kid = st.add_code("Council", parent=top)
    alone = st.add_code("Weather & <soil>")
    code_passage(st, "COORD_Zoe", "Nobody asked us first.", top, note="said twice")
    code_passage(st, "COORD_Zoe", "every week. Nobody", kid)
    code_passage(st, "COORD_Zoe", "They never replied.", kid, user="Claude (auto)")
    code_passage(st, "VOL_Omar", "Not once. The roster just appears.", top)
    return top, kid, alone


class Built(unittest.TestCase):
    """What a build writes, on a small hand-made project."""
    longMessage = False

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-site-")
        self.st = make(self.tmp)
        self.top, self.kid, self.alone = coded(self.st)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_every_page_that_should_exist_does(self):
        r = sitebuild.build(self.st, site_of(self.st), "9.9.9", locked=locked_of(self.st))
        self.assertEqual(r["counts"], {"pages": 13, "interviews": 3, "codes": 3, "coded passages": 4, "groups": 2})
        have = set(pages(site_of(self.st)))
        self.assertEqual(have, {
            "index.html", "corpus.html", "codebook.html", "groups.html", "search.html", "ethics.html", "about.html",
            "sources/COORD-Zoe.html", "sources/VOL-Omar.html", "sources/Petra.html",
            "codes/Consultation.html", "codes/Council.html", "codes/Weather-soil.html",
            "assets/style.css", "assets/site.js", "assets/code.js", "assets/group.js", sitebuild.LAUNCHER,
            "search/corpus.js", "search/engine.js", "search/ui.js", "search/search.css", sitebuild.MARKER})
        nav = read(self.st, "index.html")
        for href in ("corpus.html", "codebook.html", "groups.html", "search.html", "ethics.html", "about.html"):
            self.assertIn('href="%s"' % href, nav)
        self.assertIn('<p class="credit"><a href="https://creativecommons.org/licenses/by-nc-sa/4.0/deed.en" rel="license noopener" target="_blank">&copy; Adam J. Taylor, Version 9.9.9</a></p>', nav)

    def test_every_link_between_pages_leads_to_a_page(self):
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        all_pages = pages(site_of(self.st))
        for name, text in all_pages.items():
            if not name.endswith(".html"):
                continue
            here = os.path.dirname(name)
            for target in re.findall(r'(?:href|src)="([^"#?]+)', text):
                if target == sitebuild.LICENCE:
                    continue                               # the footer's licence, a link the reader may follow
                if target.startswith(("http:", "https:")):
                    self.fail("%s points outside the site: %s" % (name, target))
                self.assertIn(os.path.normpath(os.path.join(here, target)).replace(os.sep, "/"), all_pages,
                              "%s links to %s" % (name, target))

    def test_highlighted_passages_are_the_passages_in_the_project(self):
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        for name, slug in (("COORD_Zoe", "COORD-Zoe"), ("VOL_Omar", "VOL-Omar")):
            src = self.st.source(sid(self.st, name))
            text = self.st.text(src)
            marked = highlighted(read(self.st, "sources", slug + ".html"))
            mine = [c for c in self.st.codings if c["source"] == src["id"]]
            self.assertEqual(sorted(marked), sorted(c["id"] for c in mine))
            for c in mine:
                self.assertEqual("".join(marked[c["id"]]), text[c["start"]:c["end"]])
        zoe = read(self.st, "sources", "COORD-Zoe.html")
        both = [m for m in MARK.findall(zoe) if len(m[1].split()) == 2]       # where two passages overlap
        self.assertEqual([m[3] for m in both], ["Nobody"])
        self.assertEqual(both[0][2], "Consultation &gt; Council | Consultation")
        self.assertNotIn("<mark", read(self.st, "sources", "Petra.html"))

    def test_a_passage_across_two_turns_is_marked_in_each_and_never_on_a_speakers_name(self):
        src = self.st.source(sid(self.st, "VOL_Omar"))
        text = self.st.text(src)
        a, b = text.index("I stayed"), text.index("Do you feel") + len("Do you feel")
        self.st.add_codings(src["id"], a, b, [self.alone])
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        new = next(c for c in self.st.codings if c["code"] == self.alone)
        self.assertEqual(highlighted(read(self.st, "sources", "VOL-Omar.html"))[new["id"]],
                         ["I stayed for the tomatoes.", "Do you feel"])

    def test_a_working_folder_an_earlier_build_left_never_stops_a_build(self):
        """On OneDrive a folder an earlier build left can be held for hours. Until 2.9.27 the
        next build stopped at it ("An earlier build's working folder could not be cleared")."""
        site = site_of(self.st)
        held = [site + sitebuild.BUILDING, site + sitebuild.PREVIOUS + "-20261213-040800-1"]
        for h in held:
            os.makedirs(h)
            with open(os.path.join(h, "index.html"), "w") as f:
                f.write("held")
        real = sitebuild._gone
        sitebuild._gone = lambda path, patience=None: False if path in held else real(path, patience)
        try:
            r = sitebuild.build(self.st, site, locked=locked_of(self.st))
        finally:
            sitebuild._gone = real
        self.assertTrue(r["exists"])
        self.assertIn("Overview", read(self.st, "index.html"))
        self.assertEqual(r["counts"]["working folders of earlier builds not yet cleared"], 2)
        self.assertTrue(all(os.path.isdir(h) for h in held))                 # left, for a later build
        r = sitebuild.build(self.st, site, locked=locked_of(self.st))        # and when they will go, they go
        self.assertNotIn("working folders of earlier builds not yet cleared", r["counts"])
        beside = [n for n in os.listdir(os.path.dirname(site)) if n.startswith(os.path.basename(site) + ".")]
        self.assertEqual(beside, [])

    def test_a_code_page_lists_its_passages_with_a_way_back(self):
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        page = read(self.st, "codes", "Council.html")
        hits = [html.unescape(h) for h in re.findall(r'<span class="hit"[^>]*>(.*?)</span>', page, re.S)]
        self.assertEqual(sorted(hits), ["They never replied.", "every week. Nobody"])
        zoe = read(self.st, "sources", "COORD-Zoe.html")
        for ident in re.findall(r'href="\.\./sources/COORD-Zoe\.html#(sel-[\w-]+)"', page):
            self.assertIn('id="%s"' % ident, zoe)
        self.assertIn("Claude (auto)", page)
        top = read(self.st, "codes", "Consultation.html")
        self.assertIn("said twice", top)                                   # a note is shown with its passage
        self.assertIn("Being asked, or not, before a decision", top)
        self.assertIn('href="Council.html"', top)                          # and the way down to a sub-code
        self.assertIn("Weather &amp; &lt;soil&gt;", read(self.st, "codebook.html"))

    def test_group_filters_match_the_groups(self):
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        listing = read(self.st, "corpus.html")
        self.assertEqual(re.findall(r'data-group="([^"]*)"', listing), ["", "COORD", "VOL"])
        self.assertEqual(re.findall(r'data-group-of="([^"]*)"', listing), ["COORD", "VOL", "-"])
        parts = re.split(r'<section class="set-section" data-group-of="', listing)
        self.assertIn("COORD-Zoe.html", parts[1])
        self.assertNotIn("VOL-Omar.html", parts[1])
        self.assertIn("VOL-Omar.html", parts[2])
        self.assertIn("Petra.html", parts[3])                              # an interview with no group, under No group
        code = read(self.st, "codes", "Consultation.html")
        self.assertEqual(re.findall(r'data-group-of="([^"]*)"', code), ["COORD", "VOL"])
        matrix = read(self.st, "groups.html")
        self.assertIn("Coordinators", matrix)
        self.assertIn("Volunteers", matrix)
        self.assertIn('href="codes/Council.html?group=COORD"', matrix)
        self.assertIn("1 interview has no group and is not counted here", matrix)
        search = read(self.st, "search.html")
        self.assertEqual(re.findall(r'<option value="(COORD|VOL)"', search), ["COORD", "VOL"])
        data = json.loads(read(self.st, "search", "corpus.js")[len("window.SEARCH_DATA = "):].rstrip().rstrip(";"))
        self.assertEqual([d.get("g") for d in data["manifest"]["docs"]], ["COORD", None, "VOL"])

    def test_a_project_without_groups_has_no_filter_and_no_groups_page(self):
        other = tempfile.mkdtemp(prefix="qualcite-site-nogroups-")
        try:
            st = make(other, groups=[])
            coded(st)
            r = sitebuild.build(st, site_of(st), locked=locked_of(st))
            self.assertEqual(r["counts"]["groups"], 0)
            have = pages(site_of(st))
            self.assertNotIn("groups.html", have)
            self.assertNotIn("assets/group.js", have)
            for name, text in have.items():
                if name.endswith(".html"):
                    self.assertNotIn("group-filter", text, name)
                    self.assertNotIn("data-group", text, name)
                    self.assertNotIn("groups.html", text, name)
                    self.assertNotIn("group.js", text, name)
                    self.assertNotIn("No group", text, name)
            self.assertNotIn('id="gr"', have["search.html"])
        finally:
            shutil.rmtree(other, ignore_errors=True)

    def test_search_data_is_cut_where_a_browser_counts(self):
        """Positions in the search data are the browser's (UTF-16): an emoji in one
        interview must not shift where the next begins."""
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        data = json.loads(read(self.st, "search", "corpus.js")[len("window.SEARCH_DATA = "):].rstrip().rstrip(";"))
        blob = data["text"].encode("utf-16-le")
        for d in data["manifest"]["docs"]:
            piece = blob[2 * d["o"]:2 * (d["o"] + d["l"])].decode("utf-16-le")
            name = d["n"]
            self.assertEqual(piece, self.st.text(self.st.source(sid(self.st, name))))

    def test_the_words_are_the_researchers_and_only_words(self):
        self.assertEqual(sitebuild.status(self.st, site_of(self.st), locked_of(self.st))["placeholders"], 2)
        sitebuild.set_text(self.st, {"title": "The   Plot  Study site", "lede": "A short introduction.",
                                     "ethics": "## Approval\nApproved by the committee, number 123.\n\n"
                                               "- one\n- two\n\n<script>alert(1)</script> & more",
                                     "about": ""})
        d = sitebuild.status(self.st, site_of(self.st), locked_of(self.st))
        self.assertEqual((d["edited"], d["placeholders"]), (["ethics", "lede", "title"], 0))
        self.assertEqual(d["text"]["about"], sitebuild.DEFAULT_TEXT["about"])   # an empty box is the template
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        ethics = read(self.st, "ethics.html")
        self.assertIn("<h2>Approval</h2>", ethics)
        self.assertIn("<li>one</li>", ethics)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; more", ethics)
        self.assertNotIn("<script>alert", ethics)
        self.assertIn("The Plot Study site", read(self.st, "index.html"))
        self.assertIn("A short introduction.", read(self.st, "index.html"))
        self.assertEqual(model.Project(self.st.root).d["site"]["title"], "The Plot Study site")
        self.assertEqual(sitebuild.set_text(self.st, {"reset": True})["edited"], [])

    def test_every_page_says_it_holds_real_names_and_the_template_says_how_they_came_back(self):
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        ethics = TAG.sub("", read(self.st, "ethics.html"))
        for words in ("This site holds real names", "It is not to be published or shared",
                      "is to be pasted into or shown to an AI", "on that anonymised text only",
                      "No AI took part in that step", "check a passage against it before quoting",
                      "The recordings are not part of this site&#x27;s pages"):
            self.assertIn(words, ethics)
        for name, text in pages(site_of(self.st)).items():
            if name.endswith(".html"):
                self.assertIn('<div class="qc-real">Real names.', text, name)
                self.assertIn("never paste or show any of it to an AI", text, name)

    def test_built_only_when_asked_and_said_to_be_out_of_date(self):
        self.assertFalse(sitebuild.status(self.st, site_of(self.st), locked_of(self.st))["exists"])
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        d = sitebuild.status(self.st, site_of(self.st), locked_of(self.st))
        self.assertEqual((d["exists"], d["stale"]), (True, False))
        before = read(self.st, "codes", "Consultation.html")
        code_passage(self.st, "Petra", "the shed leaks", self.top)
        self.assertEqual(read(self.st, "codes", "Consultation.html"), before)      # nothing rebuilt by itself
        self.assertTrue(sitebuild.status(self.st, site_of(self.st), locked_of(self.st))["stale"])
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        self.assertFalse(sitebuild.status(self.st, site_of(self.st), locked_of(self.st))["stale"])
        self.assertIn("the shed leaks", read(self.st, "codes", "Consultation.html"))
        sitebuild.set_text(self.st, {"lede": "New words."})
        self.assertTrue(sitebuild.status(self.st, site_of(self.st), locked_of(self.st))["stale"])                        # the words are part of the site

    def test_a_rebuilt_site_replaces_the_old_one_whole(self):
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        site = site_of(self.st)
        with open(os.path.join(site, "left-behind.html"), "w") as f:
            f.write("old")
        os.makedirs(os.path.join(site, "old-folder"))
        self.st.delete_code(self.alone)
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        have = pages(site)
        self.assertNotIn("left-behind.html", have)
        self.assertNotIn("codes/Weather-soil.html", have)
        self.assertFalse(os.path.exists(os.path.join(site, "old-folder")))
        self.assertEqual(sorted(os.listdir(self.st.p.path("work"))), ["text"])     # nothing of the build is left over
        self.assertEqual(sorted(os.listdir(os.path.dirname(site))), ["web"])

    def test_a_folder_of_someone_elses_files_is_never_replaced(self):
        site = site_of(self.st)
        os.makedirs(site, exist_ok=True)
        with open(os.path.join(site, "notes.txt"), "w") as f:
            f.write("mine")
        with self.assertRaises(model.ModelError) as e:
            sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        self.assertIn("did not put there", str(e.exception))
        self.assertEqual(os.listdir(site), ["notes.txt"])

    def test_two_names_that_would_be_one_file_get_two(self):
        self.st.add_code("council")                                        # Council.html, on Windows the same file
        self.st.add_code("Council?")
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        names = sorted(n for n in pages(site_of(self.st)) if n.startswith("codes/"))
        self.assertEqual(len(names), 5)
        self.assertEqual(len({n.lower() for n in names}), 5)

    def test_the_record_holds_counts_only(self):
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        for path in (self.st.p.path("records", sitebuild.RECORD), os.path.join(site_of(self.st), sitebuild.MARKER)):
            with open(path, encoding="utf-8") as f:
                text = f.read()
            for word in ("Zoe", "Omar", "Petra", "Consultation", self.tmp):
                self.assertNotIn(word, text)

    def test_the_pages_ask_for_nothing_outside_this_computer(self):
        sitebuild.build(self.st, site_of(self.st), locked=locked_of(self.st))
        for name, text in pages(site_of(self.st)).items():
            if name == "search/corpus.js":
                continue                                   # the interviews' own words, as data
            for found in re.findall(r"(?:https?:)?//[A-Za-z0-9.-]+", text):
                # one address is named, never asked for by the page: where Qualcite itself is, as a link
                # and the footer's licence, a link the reader may follow, never fetched
                self.assertIn(found, ("http://localhost", "//", "https://creativecommons.org"), "%s names %s" % (name, found))
            for ask in ("@import", "url(", "<iframe", "<link rel=\"preconnect\"", "XMLHttpRequest", "WebSocket",
                        "sendBeacon", "<img"):
                self.assertNotIn(ask, text, name)
        site_js = read(self.st, "assets", "site.js")
        self.assertEqual(re.findall(r"fetch\(([^,)]+)", site_js), ["root + '_qualcite/state'"])
        code_js = read(self.st, "assets", "code.js")                # coding asks only the page's own address
        self.assertEqual(set(re.findall(r"fetch\(([^,)]+)", code_js)), {"root + '_qualcite/' + what", "location.pathname"})
        self.assertNotIn("fetch(", read(self.st, "search", "ui.js"))


class NoPathInTheSite(unittest.TestCase):
    """The site of the synthetic study, built by Qualcite into a folder of its own and
    shown by the site's own program."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-site-syn-")
        cls.p = syn.copy_of(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
        with open(cls.p["key"], encoding="utf-8") as f:
            cls.key = json.load(f)
        cls.s = Server(cls.p["machine"])
        cls.pid = model.Project(cls.p["root"]).id
        cls.P = "/api/p/%s/" % cls.pid
        cls.s.post(cls.P + "prep/finish", {})
        srcs = {x["name"]: x["id"] for x in cls.s.get(cls.P + "summary")["sources"]}
        cls.helena = srcs["COORD_Helena"]
        code = cls.s.post(cls.P + "code", {"name": "Not consulted"})["id"]
        view = cls.s.get(cls.P + "source/" + srcs["VOL_Julian"])
        block = next(b for b in view["blocks"] if "nobody asked us" in b["text"])
        at = block["o"] + block["text"].index("The roster")
        cls.s.post(cls.P + "coding", {"source": srcs["VOL_Julian"], "start": at, "end": at + 41, "codes": [code]})
        cls.built = cls.s.post(cls.P + "site/build", {})
        cls.site = cls.built["folder"]
        cls.w = cls.s.site(cls.pid)                          # the site's own program

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_site_is_built_from_the_synthetic_study(self):
        self.assertEqual(self.built["counts"], {"pages": 12, "interviews": 4, "codes": 1, "coded passages": 1,
                                                "groups": 2})
        have = pages(self.site)
        for name in ("COORD-Helena", "COORD-Sylvia", "VOL-Agnes", "VOL-Julian"):
            self.assertIn("sources/%s.html" % name, have)
        self.assertEqual(highlighted(have["sources/VOL-Julian.html"]).popitem()[1],
                         ["The roster comes out and nobody asked us."])
        self.assertEqual(self.built["restoring"], {"restored": 52, "not restored": 0, "interviews without a record": 0,
                                                   "turns edited": 0, "corrections held": 0, "corrections set aside": 0})

    def test_the_site_shows_the_words_as_they_were_spoken(self):
        """Version 2: the real wording is put back at the site step, from step 3's record."""
        page = pages(self.site)["sources/COORD-Helena.html"]
        words = html.unescape(TAG.sub("", page))
        for marker in ("[Researcher 1]", "[Researcher 2]", "[community garden A]"):
            self.assertNotIn(marker, words)
        for real in ("Miriam Halloran", "Tobias Ng", "Dorothea Pemberton", "Wattlebrook Community Garden",
                     "Thanks for joining us, Dorothea."):
            self.assertIn(real, words)
        self.assertIn('class="turn r"', page)                                # a researcher is still known as one
        # and it is exactly the raw transcript's wording wherever the turns are Zoom's own
        raw = next(i for i in self.key["interviews"] if i["pseudonym"] == "Helena")["raw"]
        with open(os.path.join(self.p["locked"], "raw", raw), encoding="utf-8") as f:
            spoken = f.read()
        self.assertIn("Hi Tobias. Hi Miriam. Happy to be here.", spoken)
        self.assertIn("Hi Tobias. Hi Miriam. Happy to be here.", words)

    def test_no_page_holds_a_path_a_file_name_or_a_key(self):
        self.assertTrue(leaks_in(self.site, self.key["leaks"]))               # real names: that is the site now
        recordings = [i["recording"] for i in self.key["interviews"]]
        raws = [i["raw"] for i in self.key["interviews"]]
        never = recordings + raws + [os.path.splitext(r)[0] for r in recordings] + [
            self.p["locked"], self.p["onedrive"], self.p["root"], self.tmp, model.LOCKED_PARENT, "_Recording", "GMT2026",
            ".m4a", ".wav", ".mp4", ".vtt", ".xlsx", self.s.key, self.s.key[:12], "?k=", "&k=", "X-Qualcite", "file://"]
        never += [self.w.cookie.split("=")[1], self.w.desk.key, "qualcite_site_"]
        for name, text in pages(self.site).items():
            for word in never:
                if name == sitebuild.LAUNCHER and word == self.tmp:
                    continue          # here Qualcite was started with --machine, so the launcher names that file
                self.assertNotIn(word, text, "%s holds %r" % (name, word))
        page = pages(self.site)["sources/COORD-Helena.html"]
        self.assertIn('data-source="%s"' % self.helena, page)                 # the interview's id, and nothing more
        self.assertNotIn("/media/", page)
        self.assertNotIn(self.pid, page)

    def test_the_project_root_still_holds_nothing_identifiable(self):
        self.assertEqual(leaks_in(self.p["root"], self.key["leaks"]), [])
        self.assertFalse(model.find_identifiable(self.p["root"]))

    def test_the_site_is_in_the_locked_store_and_nowhere_else(self):
        self.assertEqual(self.site, os.path.join(self.p["locked"], "web"))
        self.assertFalse(os.path.exists(os.path.join(self.p["root"], "site")))
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.p["root"]), "web")))
        with open(os.path.join(self.site, sitebuild.MARKER), encoding="utf-8") as f:
            mark = json.load(f)
        self.assertEqual(mark["project"], self.pid)
        self.assertTrue(mark["_about"].startswith("IDENTIFIABLE"))
        st = Study(self.p["root"])
        for elsewhere in (self.p["root"], os.path.join(self.p["root"], "site"), self.p["locked"],
                          os.path.join(os.path.dirname(self.p["root"]), "web"), self.p["onedrive"],
                          os.path.join(self.p["locked"], "raw"), os.path.join(self.tmp, "anywhere")):
            with self.assertRaises(model.ModelError):
                sitebuild.build(st, elsewhere, locked=self.p["locked"])
        with self.assertRaises(model.ModelError):                             # and not without the locked store
            sitebuild.build(st, self.site, locked="")
        self.assertEqual(self.s.raw("POST", self.P + "site/folder", {"folder": self.tmp},
                                    {"X-Qualcite": "1", "X-Qualcite-Key": self.s.key})[0], 404)   # no longer a choice
        self.assertEqual(self.s.get(self.P + "site/status")["folder"], self.site)

    def test_qualcite_itself_does_not_show_the_site(self):
        for url in ("/site/%s/index.html" % self.pid, "/site/%s/index.html?k=%s" % (self.pid, self.s.key),
                    "/media/%s/%s?k=%s" % (self.pid, self.helena, self.s.key)):
            self.assertEqual(self.s.raw("GET", url)[0], 404 if "k=" in url else 403, url)
        self.assertEqual(self.s.raw("POST", self.P + "site/enter", {},
                                    {"X-Qualcite": "1", "X-Qualcite-Key": self.s.key})[0], 404)

    def test_the_launcher_names_the_program_and_nothing_of_the_project(self):
        with open(os.path.join(self.site, sitebuild.LAUNCHER), "rb") as f:
            raw = f.read()
        text = raw.decode("ascii")                                            # pure ASCII
        self.assertEqual(raw.count(b"\r\n"), raw.count(b"\n"))                # CRLF throughout
        self.assertIn(os.path.join(ROOT, "app", "siteserve.py"), text)
        for word in (self.p["root"], self.p["locked"], self.p["onedrive"], self.pid, model.LOCKED_PARENT):
            self.assertNotIn(word, text)

    def test_the_sites_program_lets_in_only_its_own_browser(self):
        w = self.w
        self.assertEqual(w.raw("GET", "/_qualcite/state")[0], 403)
        self.assertEqual(w.raw("GET", "/_qualcite/state", headers={"Cookie": "qualcite_site_%d=wrong" % w.port})[0], 403)
        self.assertEqual(w.raw("GET", "/index.html", host="example.com:%d" % w.port)[0], 403)
        status, head, _b = w.raw("GET", "/_qualcite/enter?k=wrong")
        self.assertEqual(status, 302)
        self.assertNotIn("Set-Cookie", head)
        status, head, _b = w.raw("GET", "/_qualcite/enter?k=" + w.desk.key + "&to=corpus.html")
        self.assertEqual((status, head["Location"]), (302, "/corpus.html"))
        self.assertIn("HttpOnly", head["Set-Cookie"])
        self.assertIn("SameSite=Strict", head["Set-Cookie"])
        self.assertNotIn(w.desk.key, head["Set-Cookie"])                      # the pass is not the key
        # a page is readable without the pass (anonymised text); a reader's own visit is given it, another site's is not
        status, head, _b = w.raw("GET", "/index.html", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(status, 200)
        self.assertNotIn("Set-Cookie", head)
        self.assertIn("Set-Cookie", w.raw("GET", "/index.html", headers={"Sec-Fetch-Site": "none"})[1])
        for rel, kind in (("index.html", "text/html"), ("", "text/html"), ("sources/COORD-Helena.html", "text/html"),
                          ("assets/site.js", "text/javascript"), ("assets/code.js", "text/javascript"),
                          ("search/corpus.js", "text/javascript")):
            status, head, body = w.raw("GET", "/" + rel)
            self.assertEqual(status, 200, rel)
            self.assertTrue(head["Content-Type"].startswith(kind), rel)

    def test_only_the_site_is_served(self):
        jar = {"Cookie": self.w.cookie}
        for rel in ("../qualcite-project.json", "%2e%2e/qualcite-project.json", "sources/../../records/site.json",
                    "..%5Cqualcite-project.json", sitebuild.MARKER, "nothing.html", "assets/", ".hidden.html",
                    "sources/COORD-Helena.html/", "C:/Windows/win.ini", sitebuild.LAUNCHER):
            self.assertEqual(self.w.raw("GET", "/" + rel, headers=jar)[0], 404, rel)

    def test_a_change_needs_the_pass_and_the_header_and_comes_from_the_sites_own_pages(self):
        w, body = self.w, {"name": "Never made"}
        ok = {"Cookie": w.cookie, "X-From-Site": "1"}
        self.assertEqual(w.raw("POST", "/_qualcite/code", body, {"X-From-Site": "1"})[0], 403)
        self.assertEqual(w.raw("POST", "/_qualcite/code", body, {"Cookie": w.cookie})[0], 403)
        self.assertEqual(w.raw("POST", "/_qualcite/code", body, dict(ok, Origin="http://example.com"))[0], 403)
        self.assertEqual(w.raw("POST", "/_qualcite/code", body, ok, host="example.com:%d" % w.port)[0], 403)
        self.assertEqual(w.raw("POST", "/_qualcite/nothing", {}, ok)[0], 400)
        self.assertNotIn("Never made", [c["name"] for c in self.s.get(self.P + "summary")["codes"]])
        # the site's pass opens nothing of Qualcite's own
        self.assertEqual(self.s.raw("GET", self.P + "summary", headers={"Cookie": w.cookie})[0], 403)

    def test_a_page_is_told_where_each_recording_stands_and_plays_it_by_id(self):
        jar = {"Cookie": self.w.cookie}
        status, _h, body = self.w.raw("GET", "/_qualcite/state", headers=jar)
        state = json.loads(body.decode("utf-8"))
        self.assertEqual((state["app"], state["media"]), ("Qualcite", "_qualcite/media/"))
        self.assertEqual(sorted(state["sources"][self.helena]), ["kind", "slug", "state", "why"])
        slug = state["sources"][self.helena]["slug"]           # 3.2.0: the name of the interview's page, for the search page
        self.assertEqual(self.w.raw("GET", "/sources/%s.html" % slug, headers=jar)[0], 200)
        self.assertEqual(state["sources"][self.helena]["state"], "ok")
        for word in [i["recording"] for i in self.key["interviews"]] + [self.p["locked"], "recordings", self.w.desk.key,
                                                                         self.p["root"]]:
            self.assertNotIn(word, body.decode("utf-8"))
        media = "/" + state["media"] + self.helena
        self.assertEqual(self.w.raw("GET", media)[0], 403)                    # not without the pass
        status, head, part = self.w.raw("GET", media, headers=dict(jar, Range="bytes=100-299"))
        self.assertEqual((status, len(part)), (206, 200))
        rec = next(i["recording"] for i in self.key["interviews"] if i["pseudonym"] == "Helena")
        with open(os.path.join(self.p["recordings"], rec), "rb") as f:
            f.seek(100)
            self.assertEqual(part, f.read(200))                               # the recording in the locked store

    def test_the_site_shows_the_project_as_it_is_now_and_takes_coding(self):
        w = self.w
        julian = next(x["id"] for x in self.s.get(self.P + "summary")["sources"] if x["name"] == "VOL_Julian")
        on_disk = pages(self.site)["sources/VOL-Julian.html"]
        self.assertEqual(w.raw("GET", "/sources/VOL-Julian.html")[2].decode("utf-8").count("<mark"), on_disk.count("<mark"))
        made = w.post("code", {"name": "Passing", "description": "made on the site"})["id"]
        try:
            # The page counts in the real wording. A passage chosen there, with a real name in
            # it, is kept in the project in the positions of the anonymised text.
            st = Study(self.p["root"])
            anon = st.text(st.source(julian))
            pic, maps, _counts, _mark = sitebuild.restored(st, self.p["locked"])
            real = next(x["text"] for x in pic["sources"] if x["id"] == julian)
            from text import parse_turns
            leak, at = next((l, t["body"] + real[t["body"]:t["end"]].index(l))      # a real name inside a turn's words
                            for t in parse_turns(real) for l in self.key["leaks"]
                            if l not in anon and l in real[t["body"] + 12:t["end"] - 12])
            a, b = real.rindex(" ", 0, at - 1) + 1, real.index(" ", at + len(leak) + 1)   # a word either side
            self.assertEqual(w.post("coding", {"source": julian, "start": a, "end": b, "codes": [made],
                                               "note": "from the site"})["added"], 1)
            live = w.raw("GET", "/sources/VOL-Julian.html")[2].decode("utf-8")
            new = next(c for c in w.get("source/" + julian)["codings"] if c["code"] == made)
            self.assertEqual((new["note"], new["path"], new["user"]), ("from the site", "Passing", "Researcher"))
            self.assertEqual((new["start"], new["end"]), (a, b))                   # the page is told its own positions
            self.assertEqual("".join(highlighted(live)[new["id"]]), real[a:b])
            kept = next(c for c in Study(self.p["root"]).codings if c["id"] == new["id"])
            passage = anon[kept["start"]:kept["end"]]
            self.assertNotIn(leak, passage)                                       # what the project holds is anonymised
            for l in self.key["leaks"]:                                           # with no real name in it at all
                self.assertNotIn(l, passage)
            self.assertEqual(maps[julian].span_to_rest(kept["start"], kept["end"]), (a, b))
            # an end that falls inside a name moves out to the whole name
            self.assertEqual(w.post("coding", {"source": julian, "start": at + 2,
                                               "end": at + len(leak) - 1, "codes": [made]})["added"], 1)
            part = [c for c in w.get("source/" + julian)["codings"] if c["code"] == made and c["id"] != new["id"]][0]
            self.assertIn(leak, real[part["start"]:part["end"]])
            w.post("coding/delete", {"ids": [part["id"]]})
            self.assertEqual(leaks_in(self.p["root"], self.key["leaks"]), [])     # nothing real reached the project
            block_o = re.search(r'data-o="(\d+)"', live).group(1)
            self.assertTrue(real[int(block_o):])                                  # how a selection is placed in the text
            self.assertEqual(pages(self.site)["sources/VOL-Julian.html"], on_disk)       # the folder's pages wait
            state = w.get("state")
            self.assertTrue(state["stale"])
            self.assertIn("Passing", [c["name"] for c in state["codes"]])
            self.assertTrue(self.s.get(self.P + "site/status")["stale"])                 # Qualcite says so in step 5
            # the project file has it, and the .qdpx follows
            self.assertIn("Passing", [c["name"] for c in self.s.get(self.P + "summary")["codes"]])
            w.post("coding/update", {"id": new["id"], "note": "changed"})
            self.assertEqual(next(c for c in w.get("source/" + julian)["codings"] if c["id"] == new["id"])["note"], "changed")
            self.assertEqual(w.post("write")["counts"]["codes"], 2)                      # the pages are written to the folder
            self.assertEqual("".join(highlighted(pages(self.site)["sources/VOL-Julian.html"])[new["id"]]), real[a:b])
            self.assertFalse(w.get("state")["stale"])
        finally:
            w.post("code/delete", {"id": made})
            w.post("write")
        self.assertFalse(self.s.get(self.P + "site/status")["stale"])
        self.assertNotIn("Passing", w.raw("GET", "/codebook.html")[2].decode("utf-8"))

    def test_the_words_are_saved_through_the_app(self):
        d = self.s.post(self.P + "site/text", {"lede": "Four interviews about two gardens."})
        self.assertEqual((d["edited"], d["text"]["lede"]), (["lede"], "Four interviews about two gardens."))
        self.assertEqual(d["text"]["title"], "Shared-Ground")
        self.assertEqual(self.s.post(self.P + "site/text", {"reset": True})["edited"], [])

    def test_the_command_line_builds_it_and_prints_counts_only(self):
        r = subprocess.run([sys.executable, "-B", APP, "--machine", self.p["machine"], "build-site", self.p["root"]],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout.strip(), r'^\[ok\] site built in its own folder: \{"coded passages": 1, "codes": 1, "groups": 2, '
                                           r'"interviews": 4, "pages": 12\}$')
        for word in ("Helena", "Julian", self.p["root"], "Not consulted"):
            self.assertNotIn(word, r.stdout)


class WithoutTheLockedStore(unittest.TestCase):
    """Since 2.0.0 the site holds real names and is written in the locked store. On a
    computer that does not know the store there is nowhere to write it and nothing to
    restore from, so it is not built there, and step 5 says why."""

    def test_the_site_is_not_built_and_step_5_says_why(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-site-nostore-")
        try:
            p = syn.copy_of(os.path.join(tmp, "study"), "anonymised", quiet=True)
            first = Server(p["machine"])
            try:
                first.post("/api/p/%s/prep/finish" % model.Project(p["root"]).id, {})
            finally:
                first.stop()
            other = Server(os.path.join(tmp, "elsewhere", "projects.json"))
            try:
                os.makedirs(os.path.join(tmp, "elsewhere", "OneDrive"))
                other.post("/api/onedrive", {"folder": os.path.join(tmp, "elsewhere", "OneDrive")})   # its own
                pid = other.post("/api/projects/open", {"folder": p["root"]})["id"]
                P = "/api/p/%s/" % pid
                status = other.get(P + "site/status")
                self.assertEqual((status["store"], status["exists"], status["folder"]), (False, False, ""))
                r = other.post(P + "site/build", {}, ok=400)
                self.assertIn("locked store", r["error"])
                self.assertFalse(os.path.exists(os.path.join(os.path.dirname(p["root"]), "web")))
                self.assertFalse(os.path.exists(os.path.join(p["root"], "site")))
            finally:
                other.stop()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class OneBuilderAndNoBorrowedWords(unittest.TestCase):
    longMessage = False

    def texts(self):
        out = {os.path.join("app", "sitebuild.py"): None}
        for d, _dirs, files in os.walk(os.path.join(ROOT, "app", "sitekit")):
            for name in files:
                out[os.path.relpath(os.path.join(d, name), ROOT)] = None
        for rel in out:
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                out[rel] = f.read()
        return out

    def test_no_cohorts_and_nothing_of_another_study(self):
        for rel, text in self.texts().items():
            for word in ("cohort", "genifer", "schedule_specific", "start-local-site"):
                self.assertNotIn(word, text.lower(), "%s in %s" % (word, rel))
            self.assertIsNone(re.search(r"\b(PST|BT|MT|ITE)s?\b", text), rel)

    def test_what_was_left_behind_stays_behind(self):
        for rel, text in self.texts().items():
            for word in ("gate.php", ".htaccess", "bcrypt", "password", "rewrite_base", "public_url"):
                self.assertNotIn(word, text, "%s in %s" % (word, rel))
        self.assertEqual(sorted(os.listdir(os.path.join(ROOT, "app", "sitekit"))),
                         ["code.js", "group.js", "search", "site.js", "style.css"])

    def test_the_site_is_built_from_the_picture_the_qdpx_is_written_from(self):
        with open(os.path.join(ROOT, "app", "sitebuild.py"), encoding="utf-8") as f:
            code = f.read()
        self.assertIn("pic = qdpx.picture(study)", code)
        for word in ("zipfile", "ElementTree", "lxml", "project.qde", "read_json(project.file", "open(study.p.file"):
            self.assertNotIn(word, code)                   # no second reader of the project, and no .qdpx read
        self.assertTrue(callable(qdpx.picture))

    def test_two_programs_and_no_third(self):
        """The workflow (qualcite.py) and a site's own program (siteserve.py) are the only
        servers, and the workflow serves no page of a site and no recording."""
        for d, _dirs, files in os.walk(os.path.join(ROOT, "app")):
            for name in files:
                if name.endswith((".py", ".js", ".cmd")):
                    with open(os.path.join(d, name), encoding="utf-8") as f:
                        text = f.read()
                    if name not in ("qualcite.py", "siteserve.py"):
                        self.assertNotIn("HTTPServer", text, name)
                    self.assertNotIn("SimpleHTTPRequestHandler", text, name)
        with open(APP, encoding="utf-8") as f:
            app = f.read()
        for word in ('"/site/', "/media/", "site_pass", "sitebuild.resolve", "media.find", "import siteserve"):
            self.assertNotIn(word, app, word)


class Patience(unittest.TestCase):
    """A working folder another program holds for a while (OneDrive, uploading a site) is waited for."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qualcite-patience-")
        self.folder = os.path.join(self.tmp, "web" + sitebuild.BUILDING)
        os.makedirs(self.folder)
        self.real, self.calls = sitebuild.shutil.rmtree, 0
        self.patience = sitebuild.PATIENCE

    def tearDown(self):
        sitebuild.shutil.rmtree = self.real
        sitebuild.PATIENCE = self.patience
        self.real(self.tmp, ignore_errors=True)

    def held_for(self, times):
        def rmtree(path, ignore_errors=False):
            self.calls += 1
            if self.calls > times:
                self.real(path, ignore_errors=ignore_errors)
        sitebuild.shutil.rmtree = rmtree

    def test_1_a_folder_held_for_a_while_goes_in_the_end(self):
        self.held_for(5)                       # more tries than 1.9.1 made (4)
        self.assertTrue(sitebuild._gone(self.folder))
        self.assertEqual(self.calls, 6)
        self.assertFalse(os.path.exists(self.folder))

    def test_2_a_folder_held_for_good_is_given_up_on(self):
        self.held_for(10 ** 6)
        sitebuild.PATIENCE = 0.5
        self.assertFalse(sitebuild._gone(self.folder))
        self.assertTrue(os.path.exists(self.folder))

    def test_3_a_made_id_is_not_a_leak(self):
        from test_app import no_made_ids
        self.assertNotIn("0491", no_made_ids('{"id": "4c88c40491cd", "f": "qualcite-app-study-g20491mg"}'))
        self.assertIn("0491 570 156", no_made_ids("ring 0491 570 156 or 4c88c40491cd"))


if __name__ == "__main__":
    unittest.main()
