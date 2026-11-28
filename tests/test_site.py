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
from test_app import Server, leaks_in   # noqa: E402
from test_qdpx import code_passage, make, sid     # noqa: E402

TAG = re.compile(r"<[^>]+>")
MARK = re.compile(r'<mark style="background:([^"]+)" data-ids="([^"]*)" title="([^"]*)">(.*?)</mark>', re.S)


def read(st, *parts):
    with open(st.p.path("site", *parts), encoding="utf-8") as f:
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
        r = sitebuild.build(self.st, "9.9.9")
        self.assertEqual(r["counts"], {"pages": 13, "interviews": 3, "codes": 3, "coded passages": 4, "groups": 2})
        have = set(pages(self.st.p.path("site")))
        self.assertEqual(have, {
            "index.html", "sources.html", "codebook.html", "groups.html", "search.html", "ethics.html", "about.html",
            "sources/COORD-Zoe.html", "sources/VOL-Omar.html", "sources/Petra.html",
            "codes/Consultation.html", "codes/Council.html", "codes/Weather-soil.html",
            "assets/style.css", "assets/site.js", "assets/group.js",
            "search/corpus.js", "search/engine.js", "search/ui.js", "search/search.css", sitebuild.MARKER})
        nav = read(self.st, "index.html")
        for href in ("sources.html", "codebook.html", "groups.html", "search.html", "ethics.html", "about.html"):
            self.assertIn('href="%s"' % href, nav)
        self.assertIn("By ajt, developed with Claude Code. Version 9.9.9</p>", nav)

    def test_every_link_between_pages_leads_to_a_page(self):
        sitebuild.build(self.st)
        all_pages = pages(self.st.p.path("site"))
        for name, text in all_pages.items():
            if not name.endswith(".html"):
                continue
            here = os.path.dirname(name)
            for target in re.findall(r'(?:href|src)="([^"#?]+)', text):
                if target.startswith(("http:", "https:")):
                    self.fail("%s points outside the site: %s" % (name, target))
                self.assertIn(os.path.normpath(os.path.join(here, target)).replace(os.sep, "/"), all_pages,
                              "%s links to %s" % (name, target))

    def test_highlighted_passages_are_the_passages_in_the_project(self):
        sitebuild.build(self.st)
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
        sitebuild.build(self.st)
        new = next(c for c in self.st.codings if c["code"] == self.alone)
        self.assertEqual(highlighted(read(self.st, "sources", "VOL-Omar.html"))[new["id"]],
                         ["I stayed for the tomatoes.", "Do you feel"])

    def test_a_code_page_lists_its_passages_with_a_way_back(self):
        sitebuild.build(self.st)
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
        sitebuild.build(self.st)
        listing = read(self.st, "sources.html")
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
            r = sitebuild.build(st)
            self.assertEqual(r["counts"]["groups"], 0)
            have = pages(st.p.path("site"))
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
        sitebuild.build(self.st)
        data = json.loads(read(self.st, "search", "corpus.js")[len("window.SEARCH_DATA = "):].rstrip().rstrip(";"))
        blob = data["text"].encode("utf-16-le")
        for d in data["manifest"]["docs"]:
            piece = blob[2 * d["o"]:2 * (d["o"] + d["l"])].decode("utf-16-le")
            name = d["n"]
            self.assertEqual(piece, self.st.text(self.st.source(sid(self.st, name))))

    def test_the_words_are_the_researchers_and_only_words(self):
        self.assertEqual(sitebuild.status(self.st)["placeholders"], 2)
        sitebuild.set_text(self.st, {"title": "The   Plot  Study site", "lede": "A short introduction.",
                                     "ethics": "## Approval\nApproved by the committee, number 123.\n\n"
                                               "- one\n- two\n\n<script>alert(1)</script> & more",
                                     "about": ""})
        d = sitebuild.status(self.st)
        self.assertEqual((d["edited"], d["placeholders"]), (["ethics", "lede", "title"], 0))
        self.assertEqual(d["text"]["about"], sitebuild.DEFAULT_TEXT["about"])   # an empty box is the template
        sitebuild.build(self.st)
        ethics = read(self.st, "ethics.html")
        self.assertIn("<h2>Approval</h2>", ethics)
        self.assertIn("<li>one</li>", ethics)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; more", ethics)
        self.assertNotIn("<script>alert", ethics)
        self.assertIn("The Plot Study site", read(self.st, "index.html"))
        self.assertIn("A short introduction.", read(self.st, "index.html"))
        self.assertEqual(model.Project(self.st.root).d["site"]["title"], "The Plot Study site")
        self.assertEqual(sitebuild.set_text(self.st, {"reset": True})["edited"], [])

    def test_the_template_says_the_text_is_anonymised_and_the_recordings_are_not(self):
        sitebuild.build(self.st)
        ethics = TAG.sub("", read(self.st, "ethics.html"))
        for words in ("The transcripts on this site are anonymised", "The recordings are not anonymised",
                      "a real name spoken aloud will be heard", "It is not to be published, shared",
                      "The recordings are not part of this site"):
            self.assertIn(words, ethics)
        self.assertIn("recordings are not", TAG.sub("", read(self.st, "index.html")))

    def test_built_only_when_asked_and_said_to_be_out_of_date(self):
        self.assertFalse(sitebuild.status(self.st)["exists"])
        sitebuild.build(self.st)
        d = sitebuild.status(self.st)
        self.assertEqual((d["exists"], d["stale"]), (True, False))
        before = read(self.st, "codes", "Consultation.html")
        code_passage(self.st, "Petra", "the shed leaks", self.top)
        self.assertEqual(read(self.st, "codes", "Consultation.html"), before)      # nothing rebuilt by itself
        self.assertTrue(sitebuild.status(self.st)["stale"])
        sitebuild.build(self.st)
        self.assertFalse(sitebuild.status(self.st)["stale"])
        self.assertIn("the shed leaks", read(self.st, "codes", "Consultation.html"))
        sitebuild.set_text(self.st, {"lede": "New words."})
        self.assertTrue(sitebuild.status(self.st)["stale"])                        # the words are part of the site

    def test_a_rebuilt_site_replaces_the_old_one_whole(self):
        sitebuild.build(self.st)
        site = self.st.p.path("site")
        with open(os.path.join(site, "left-behind.html"), "w") as f:
            f.write("old")
        os.makedirs(os.path.join(site, "old-folder"))
        self.st.delete_code(self.alone)
        sitebuild.build(self.st)
        have = pages(site)
        self.assertNotIn("left-behind.html", have)
        self.assertNotIn("codes/Weather-soil.html", have)
        self.assertFalse(os.path.exists(os.path.join(site, "old-folder")))
        self.assertEqual(sorted(os.listdir(self.st.p.path("work"))), ["text"])     # nothing of the build is left over

    def test_a_folder_of_someone_elses_files_is_never_replaced(self):
        site = self.st.p.path("site")
        os.makedirs(site, exist_ok=True)
        with open(os.path.join(site, "notes.txt"), "w") as f:
            f.write("mine")
        with self.assertRaises(ValueError) as e:
            sitebuild.build(self.st)
        self.assertIn("did not put there", str(e.exception))
        self.assertEqual(os.listdir(site), ["notes.txt"])

    def test_two_names_that_would_be_one_file_get_two(self):
        self.st.add_code("council")                                        # Council.html, on Windows the same file
        self.st.add_code("Council?")
        sitebuild.build(self.st)
        names = sorted(n for n in pages(self.st.p.path("site")) if n.startswith("codes/"))
        self.assertEqual(len(names), 5)
        self.assertEqual(len({n.lower() for n in names}), 5)

    def test_the_record_holds_counts_only(self):
        sitebuild.build(self.st)
        for path in (self.st.p.path("records", sitebuild.RECORD), self.st.p.path("site", sitebuild.MARKER)):
            with open(path, encoding="utf-8") as f:
                text = f.read()
            for word in ("Zoe", "Omar", "Petra", "Consultation", self.tmp):
                self.assertNotIn(word, text)

    def test_the_pages_ask_for_nothing_outside_this_computer(self):
        sitebuild.build(self.st)
        for name, text in pages(self.st.p.path("site")).items():
            if name == "search/corpus.js":
                continue                                   # the interviews' own words, as data
            for found in re.findall(r"(?:https?:)?//[A-Za-z0-9.-]+", text):
                # one address is named, never asked for by the page: where Qualcite itself is, as a link
                self.assertIn(found, ("http://localhost", "//"), "%s names %s" % (name, found))
            for ask in ("@import", "url(", "<iframe", "<link rel=\"preconnect\"", "XMLHttpRequest", "WebSocket",
                        "sendBeacon", "<img"):
                self.assertNotIn(ask, text, name)
        site_js = read(self.st, "assets", "site.js")
        self.assertEqual(re.findall(r"fetch\(([^,)]+)", site_js), ["root + '_qualcite/state'"])
        self.assertNotIn("fetch(", read(self.st, "search", "ui.js"))


class NoPathInTheSite(unittest.TestCase):
    """The site of the synthetic study, built and served by Qualcite itself."""
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qualcite-site-syn-")
        cls.p = syn.build(os.path.join(cls.tmp, "study"), "anonymised", quiet=True)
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
        cls.site = os.path.join(cls.p["root"], "site")

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def enter(self):
        status, head, _body = self.s.raw("POST", self.P + "site/enter", {},
                                         {"X-Qualcite": "1", "X-Qualcite-Key": self.s.key})
        self.assertEqual(status, 200)
        return head["Set-Cookie"]

    def test_the_site_is_built_from_the_synthetic_study(self):
        self.assertEqual(self.built["counts"], {"pages": 12, "interviews": 4, "codes": 1, "coded passages": 1,
                                                "groups": 2})
        have = pages(self.site)
        for name in ("COORD-Helena", "COORD-Sylvia", "VOL-Agnes", "VOL-Julian"):
            self.assertIn("sources/%s.html" % name, have)
        self.assertEqual(highlighted(have["sources/VOL-Julian.html"]).popitem()[1],
                         ["The roster comes out and nobody asked us."])
        self.assertIn("[Researcher 1]", have["sources/COORD-Helena.html"])

    def test_no_page_holds_a_path_a_file_name_a_key_or_a_real_name(self):
        self.assertEqual(leaks_in(self.site, self.key["leaks"]), [])
        recordings = [i["recording"] for i in self.key["interviews"]]
        raws = [i["raw"] for i in self.key["interviews"]]
        never = recordings + raws + [os.path.splitext(r)[0] for r in recordings] + [
            self.p["locked"], self.p["onedrive"], self.p["root"], self.tmp, model.LOCKED_PARENT, "_Recording", "GMT2026",
            ".m4a", ".wav", ".mp4", ".vtt", ".xlsx", self.s.key, self.s.key[:12], "?k=", "&k=", "X-Qualcite", "file://"]
        cookie = self.enter().split(";")[0]
        never += [cookie.split("=")[1], "qualcite_site_"]
        for name, text in pages(self.site).items():
            for word in never:
                self.assertNotIn(word, text, "%s holds %r" % (name, word))
        page = pages(self.site)["sources/COORD-Helena.html"]
        self.assertIn('data-source="%s"' % self.helena, page)                 # the interview's id, and nothing more
        self.assertNotIn("/media/", page)
        self.assertNotIn(self.pid, page)

    def test_the_project_root_still_holds_nothing_identifiable(self):
        self.assertEqual(leaks_in(self.p["root"], self.key["leaks"]), [])
        self.assertFalse(model.find_identifiable(self.p["root"]))

    def test_qualcite_serves_the_site_only_to_a_browser_it_has_let_in(self):
        url = "/site/%s/" % self.pid
        status, head, body = self.s.raw("GET", url + "sources/COORD-Helena.html")
        self.assertEqual((status, head["Location"], body), (302, "/#/p/%s/site?open=sources/COORD-Helena.html" % self.pid, b""))
        self.assertEqual(self.s.raw("GET", url + "_qualcite/state")[0], 403)
        self.assertEqual(self.s.raw("GET", url + "index.html", headers={"Cookie": "qualcite_site_1_x=wrong"})[0], 302)
        self.assertEqual(self.s.raw("GET", url + "index.html", host="example.com:%d" % self.s.port)[0], 403)
        cookie = self.enter()
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertNotIn(self.s.key, cookie)                                  # the pass is not the key
        jar = {"Cookie": cookie.split(";")[0]}
        for rel, kind in (("index.html", "text/html"), ("", "text/html"), ("sources/COORD-Helena.html", "text/html"),
                          ("assets/site.js", "text/javascript"), ("search/corpus.js", "text/javascript")):
            status, head, body = self.s.raw("GET", url + rel, headers=jar)
            self.assertEqual(status, 200, rel)
            self.assertTrue(head["Content-Type"].startswith(kind), rel)
        self.assertEqual(self.s.raw("GET", url + "index.html?k=" + self.s.key)[0], 200)      # the key opens it too
        with open(os.path.join(self.site, "index.html"), "rb") as f:
            self.assertEqual(self.s.raw("GET", url + "index.html", headers=jar)[2], f.read())

    def test_only_the_site_is_served_from_the_site_address(self):
        jar = {"Cookie": self.enter().split(";")[0]}
        url = "/site/%s/" % self.pid
        for rel in ("../qualcite-project.json", "%2e%2e/qualcite-project.json", "sources/../../records/site.json",
                    "..%5Cqualcite-project.json", sitebuild.MARKER, "nothing.html", "assets/", ".hidden.html",
                    "sources/COORD-Helena.html/", "C:/Windows/win.ini"):
            self.assertEqual(self.s.raw("GET", url + rel, headers=jar)[0], 404, rel)
        self.assertEqual(self.s.raw("GET", "/site/nosuchproject/index.html?k=" + self.s.key)[0], 404)

    def test_the_pass_opens_the_site_and_its_recordings_and_nothing_else(self):
        jar = {"Cookie": self.enter().split(";")[0]}
        self.assertEqual(self.s.raw("GET", self.P + "summary", headers=jar)[0], 403)
        self.assertEqual(self.s.raw("GET", "/api/projects", headers=jar)[0], 403)
        self.assertEqual(self.s.raw("POST", self.P + "site/build", {}, dict(jar, **{"X-Qualcite": "1"}))[0], 403)
        self.assertEqual(self.s.raw("POST", self.P + "coding/delete", {"ids": []}, dict(jar, **{"X-Qualcite": "1"}))[0], 403)

    def test_a_page_is_told_where_each_recording_stands_and_plays_it_by_id(self):
        jar = {"Cookie": self.enter().split(";")[0]}
        status, _h, body = self.s.raw("GET", "/site/%s/_qualcite/state" % self.pid, headers=jar)
        state = json.loads(body.decode("utf-8"))
        self.assertEqual(sorted(state), ["app", "built", "media", "sources", "stale", "version"])
        self.assertEqual((state["app"], state["stale"], state["media"]), ("Qualcite", False, "/media/%s/" % self.pid))
        self.assertEqual(sorted(state["sources"][self.helena]), ["kind", "state", "why"])
        self.assertEqual(state["sources"][self.helena]["state"], "ok")
        for word in [i["recording"] for i in self.key["interviews"]] + [self.p["locked"], "recordings", self.s.key]:
            self.assertNotIn(word, body.decode("utf-8"))
        media = state["media"] + self.helena
        self.assertEqual(self.s.raw("GET", media)[0], 403)                    # not without the pass or the key
        status, head, part = self.s.raw("GET", media, headers=dict(jar, Range="bytes=100-299"))
        self.assertEqual((status, len(part)), (206, 200))
        rec = next(i["recording"] for i in self.key["interviews"] if i["pseudonym"] == "Helena")
        with open(os.path.join(self.p["recordings"], rec), "rb") as f:
            f.seek(100)
            self.assertEqual(part, f.read(200))                               # the recording in the locked store

    def test_the_site_tells_its_pages_when_the_project_has_changed(self):
        jar = {"Cookie": self.enter().split(";")[0]}
        made = self.s.post(self.P + "code", {"name": "Passing"})["id"]
        try:
            state = json.loads(self.s.raw("GET", "/site/%s/_qualcite/state" % self.pid, headers=jar)[2].decode("utf-8"))
            self.assertTrue(state["stale"])
            self.assertTrue(self.s.get(self.P + "site/status")["stale"])
        finally:
            self.s.post(self.P + "code/delete", {"id": made})
        self.assertFalse(self.s.get(self.P + "site/status")["stale"])

    def test_the_words_are_saved_through_the_app(self):
        d = self.s.post(self.P + "site/text", {"lede": "Four interviews about two gardens."})
        self.assertEqual((d["edited"], d["text"]["lede"]), (["lede"], "Four interviews about two gardens."))
        self.assertEqual(d["text"]["title"], "Shared-Ground")
        self.assertEqual(self.s.post(self.P + "site/text", {"reset": True})["edited"], [])

    def test_the_command_line_builds_it_and_prints_counts_only(self):
        r = subprocess.run([sys.executable, "-B", APP, "--machine", self.p["machine"], "build-site", self.p["root"]],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout.strip(), r'^\[ok\] site built: \{"coded passages": 1, "codes": 1, "groups": 2, '
                                           r'"interviews": 4, "pages": 12\}$')
        for word in ("Helena", "Julian", self.p["root"], "Not consulted"):
            self.assertNotIn(word, r.stdout)


class WithoutTheLockedStore(unittest.TestCase):
    """On a computer that does not know the locked store the site is built, read and
    searched; its recordings are silent, and each page is told why."""

    def test_the_site_is_built_and_says_why_it_is_silent(self):
        tmp = tempfile.mkdtemp(prefix="qualcite-site-nostore-")
        try:
            p = syn.build(os.path.join(tmp, "study"), "anonymised", quiet=True)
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
                self.assertEqual(other.post(P + "site/build", {})["counts"]["interviews"], 4)
                _s, head, _b = other.raw("POST", P + "site/enter", {}, {"X-Qualcite": "1", "X-Qualcite-Key": other.key})
                jar = {"Cookie": head["Set-Cookie"].split(";")[0]}
                state = json.loads(other.raw("GET", "/site/%s/_qualcite/state" % pid, headers=jar)[2].decode("utf-8"))
                self.assertEqual({v["state"] for v in state["sources"].values()}, {"nostore"})
                self.assertIn("locked store", next(iter(state["sources"].values()))["why"])
                self.assertEqual(other.raw("GET", state["media"] + next(iter(state["sources"])), headers=jar)[0], 404)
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
                         ["group.js", "search", "site.js", "style.css"])

    def test_the_site_is_built_from_the_picture_the_qdpx_is_written_from(self):
        with open(os.path.join(ROOT, "app", "sitebuild.py"), encoding="utf-8") as f:
            code = f.read()
        self.assertIn("pic = qdpx.picture(study)", code)
        for word in ("zipfile", "ElementTree", "lxml", "project.qde", "read_json(project.file", "open(study.p.file"):
            self.assertNotIn(word, code)                   # no second reader of the project, and no .qdpx read
        self.assertTrue(callable(qdpx.picture))

    def test_one_server_and_no_second_way_to_start_a_site(self):
        for d, _dirs, files in os.walk(os.path.join(ROOT, "app")):
            for name in files:
                if name.endswith((".py", ".js", ".cmd")):
                    with open(os.path.join(d, name), encoding="utf-8") as f:
                        text = f.read()
                    if name != "qualcite.py":
                        self.assertNotIn("HTTPServer", text, name)
                    self.assertNotIn("SimpleHTTPRequestHandler", text, name)


if __name__ == "__main__":
    unittest.main()
