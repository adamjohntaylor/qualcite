#!/usr/bin/env python3
"""build_site.py — render a REFI-QDA project (.qdpx) as a static HTML site.

Output layout matches the FBLIE format Adam Taylor refined by hand
(see references/format-reference.md in the parent skill folder for the page anatomy).

Usage:
    python3 build_site.py <input.qdpx> <output_dir> [--config site.json] [--cohorts cohorts.json]
    python3 build_site.py --set-admin-password

The skill is read-only against the input .qdpx. The output directory is
created if missing; existing index/about/corpus/codebook/sources/codes
files are overwritten. Unrelated files in the output dir are left alone.
"""
from __future__ import annotations

import argparse
import html as _html
import ipaddress
import json
import os
import re
import shutil
import sys
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

# ---------- XML parsing: prefer lxml, fall back to ElementTree -------------
try:
    from lxml import etree as ET  # type: ignore
    _USE_LXML = True
except ImportError:  # pragma: no cover
    from xml.etree import ElementTree as ET  # type: ignore
    _USE_LXML = False
    print("[warn] lxml not available; falling back to xml.etree.ElementTree.",
          file=sys.stderr)

NS = "urn:QDA-XML:project:1.0"
NSMAP = {"q": NS}


def q(tag: str) -> str:
    """Return a Clark-notation qualified tag for the REFI-QDA namespace."""
    return f"{{{NS}}}{tag}"


# =========================================================================
# Defaults
# =========================================================================

DEFAULT_PALETTE: List[str] = [
    "#FFE9B3",  # warm yellow
    "#D6F0CE",  # mint
    "#C9F0EB",  # cyan
    "#F0E2A6",  # gold
    "#E8D7F5",  # lavender
    "#FFD6BA",  # apricot
    "#D9E8FF",  # sky
    "#FFCFCC",  # peach
]

DEFAULT_ABOUT_HTML = """\
<h2>What you are looking at</h2>
<p>The site renders three parallel views into the same project:</p>
<ul>
  <li><strong>Corpus</strong> — the {n_sources} sources that comprise the project, grouped by Set (REFI-QDA terminology).</li>
  <li><strong>Codebook</strong> — the analytic categories applied to the corpus. Codes form a hierarchy; codable leaf codes carry coded extracts directly, while parent codes aggregate their descendants.</li>
  <li><strong>Source pages</strong> — for each source, the full text with every coded passage highlighted in colour. Hover over a highlight to see which code(s) applied. Stacked codings (one passage in multiple codes) appear in the tooltip.</li>
  <li><strong>Code pages</strong> — for each leaf code, every extract attributed to it, with surrounding context and a link back to the source page.</li>
</ul>

<h2>How highlights work</h2>
<p>Each top-level code has a distinct background colour. A passage's colour reflects the <em>first</em> code applied at that position; the tooltip shows the complete list of codes for that passage (with full path, e.g. <em>Leadership types › Catholic leadership</em>).</p>

<h2>What is <em>not</em> here</h2>
<p>This is a read-only view of analytic outputs. It does not include researcher memos beyond the project-level description, NVivo's annotation layer, or query results. The underlying <code>.qdpx</code> file remains the canonical source for any further analysis or export.</p>
"""


# =========================================================================
# Data model
# =========================================================================

@dataclass
class Code:
    guid: str
    name: str
    is_codable: bool
    parent: Optional["Code"] = None
    children: List["Code"] = field(default_factory=list)
    # Filled later:
    slug: str = ""
    # Walked counts (just this code's direct codings, then with descendants):
    direct_count: int = 0
    descendant_count: int = 0  # not including direct
    palette_color: Optional[str] = None  # only top-level codes get one explicitly

    @property
    def total_count(self) -> int:
        return self.direct_count + self.descendant_count

    @property
    def is_top_level(self) -> bool:
        return self.parent is None

    @property
    def path_names(self) -> List[str]:
        names: List[str] = []
        node: Optional[Code] = self
        while node is not None:
            names.append(node.name)
            node = node.parent
        return list(reversed(names))

    @property
    def path_str(self) -> str:
        return " › ".join(self.path_names)

    def top_level_ancestor(self) -> "Code":
        node: Code = self
        while node.parent is not None:
            node = node.parent
        return node


@dataclass
class Coding:
    """A PlainTextSelection — coding tying a character range in a source to a code."""
    guid: str
    source_guid: str
    code_guid: str
    start: int
    end: int  # exclusive (REFI-QDA endPosition is the position *after* the last char)


@dataclass
class Source:
    guid: str
    name: str
    plain_text_path: Optional[str]
    raw_text: str = ""
    slug: str = ""
    set_names: List[str] = field(default_factory=list)
    label: str = ""  # display name; defaults to `name` (cfg["source_labels"] overrides)
    cohort: str = ""  # key of the source's cohort when cohorts are configured, else ""


@dataclass
class SetGrp:
    guid: str
    name: str
    member_source_guids: List[str] = field(default_factory=list)


@dataclass
class Project:
    name: str
    description: str
    sources: List[Source]
    codes_root_children: List[Code]   # the immediate children of CodeBook/Codes
    codes_by_guid: Dict[str, Code]
    sets: List[SetGrp]
    codings: List[Coding]


# =========================================================================
# Slug helpers
# =========================================================================

_SLUG_RX = re.compile(r"[^A-Za-z0-9]+")


def slugify(name: str) -> str:
    """Adam's slug: keep alphanumerics; collapse everything else to '-'.

    Case is preserved (so "Catholic leadership" → "Catholic-leadership"
    while "definition of leadership" → "definition-of-leadership").
    """
    return _SLUG_RX.sub("-", name).strip("-")


def assign_unique_slugs(items: Sequence[object], get_name) -> None:
    """Assign a `.slug` attribute, suffixing -2, -3, etc on collision.

    Mutates each item in `items` to have a `.slug` attribute. `get_name`
    pulls the source string for slugification.
    """
    seen: Dict[str, int] = {}
    for it in items:
        base = slugify(get_name(it))
        if not base:
            base = "item"
        key = base.casefold()  # case-insensitive dedupe: Windows/OneDrive and
        # case-insensitive web hosts collapse Religious- vs religious- names
        if key not in seen:
            seen[key] = 1
            it.slug = base  # type: ignore[attr-defined]
        else:
            seen[key] += 1
            it.slug = f"{base}-{seen[key]}"  # type: ignore[attr-defined]


# =========================================================================
# QDPX parsing
# =========================================================================

def _parse_xml(payload: bytes):
    if _USE_LXML:
        return ET.fromstring(payload)  # type: ignore
    return ET.fromstring(payload)


def parse_project_qde(qde_xml: bytes) -> Project:
    root = _parse_xml(qde_xml)

    project_name = root.get("name") or "Untitled project"
    desc_el = root.find(q("Description"))
    description = (desc_el.text or "").strip() if desc_el is not None else ""

    # ---- Codes ------------------------------------------------------
    codes_by_guid: Dict[str, Code] = {}
    codes_root_children: List[Code] = []

    codebook = root.find(q("CodeBook"))
    if codebook is not None:
        codes_el = codebook.find(q("Codes"))
        if codes_el is not None:
            for code_el in codes_el.findall(q("Code")):
                code = _walk_code(code_el, parent=None, registry=codes_by_guid)
                codes_root_children.append(code)

    # ---- Sources ----------------------------------------------------
    sources: List[Source] = []
    sources_el = root.find(q("Sources"))
    if sources_el is not None:
        for src_el in list(sources_el):
            tag = ET.QName(src_el).localname if _USE_LXML else src_el.tag.split("}")[-1]
            if tag == "TextSource":
                ptp = src_el.get("plainTextPath")
            elif tag == "PDFSource":
                rep = src_el.find(q("Representation"))
                ptp = rep.get("plainTextPath") if rep is not None else None
            else:
                # AudioSource, VideoSource, etc — no plain-text path
                ptp = None
            sources.append(Source(
                guid=src_el.get("guid", ""),
                name=src_el.get("name", "(unnamed)"),
                plain_text_path=ptp,
            ))

    # ---- Sets -------------------------------------------------------
    sets: List[SetGrp] = []
    sets_el = root.find(q("Sets"))
    if sets_el is not None:
        for set_el in sets_el.findall(q("Set")):
            members = []
            for mem in set_el.findall(q("MemberSource")):
                tg = mem.get("targetGUID")
                if tg:
                    members.append(tg)
            sets.append(SetGrp(
                guid=set_el.get("guid", ""),
                name=set_el.get("name", "(unnamed set)"),
                member_source_guids=members,
            ))

    # ---- Codings (PlainTextSelection) -------------------------------
    codings: List[Coding] = []
    if sources_el is not None:
        for src_el in list(sources_el):
            sguid = src_el.get("guid", "")
            for sel in src_el.iter(q("PlainTextSelection")):
                # A PlainTextSelection has child <Coding> elements; each
                # Coding has a <CodeRef targetGUID="..."/>.
                try:
                    start = int(sel.get("startPosition", "0"))
                    end = int(sel.get("endPosition", "0"))
                except ValueError:
                    continue
                if end <= start:
                    continue
                sel_guid = sel.get("guid", "")
                for coding_el in sel.findall(q("Coding")):
                    cref = coding_el.find(q("CodeRef"))
                    if cref is None:
                        continue
                    cguid = cref.get("targetGUID")
                    if not cguid:
                        continue
                    codings.append(Coding(
                        guid=sel_guid or coding_el.get("guid", ""),
                        source_guid=sguid,
                        code_guid=cguid,
                        start=start,
                        end=end,
                    ))

    # ---- Decorate sources with set names ----------------------------
    set_membership: Dict[str, List[str]] = defaultdict(list)
    for s in sets:
        for sg in s.member_source_guids:
            set_membership[sg].append(s.name)
    for src in sources:
        src.set_names = set_membership.get(src.guid, [])

    return Project(
        name=project_name,
        description=description,
        sources=sources,
        codes_root_children=codes_root_children,
        codes_by_guid=codes_by_guid,
        sets=sets,
        codings=codings,
    )


def _walk_code(code_el, *, parent: Optional[Code], registry: Dict[str, Code]) -> Code:
    code = Code(
        guid=code_el.get("guid", ""),
        name=code_el.get("name", "(unnamed)"),
        is_codable=(code_el.get("isCodable", "true").lower() == "true"),
        parent=parent,
    )
    if code.guid:
        registry[code.guid] = code
    for child_el in code_el.findall(q("Code")):
        child = _walk_code(child_el, parent=code, registry=registry)
        code.children.append(child)
    return code


def load_qdpx(path: str) -> Tuple[Project, Dict[str, str]]:
    """Open a .qdpx and return (project, plaintext_by_path).

    The second return is a dict mapping the bundled file path
    (e.g. "Sources/internal-1234.txt") to its decoded text contents.
    """
    plaintext: Dict[str, str] = {}
    with zipfile.ZipFile(path) as zf:
        with zf.open("project.qde") as f:
            qde_xml = f.read()
        proj = parse_project_qde(qde_xml)
        for src in proj.sources:
            if not src.plain_text_path:
                continue
            # plainTextPath is typically "internal://<guid>.txt" or "Sources/...txt"
            zip_name = _resolve_zip_path(src.plain_text_path)
            try:
                with zf.open(zip_name) as f:
                    raw = f.read()
            except KeyError:
                print(f"[warn] source {src.name!r}: bundled text {zip_name!r} not found in zip",
                      file=sys.stderr)
                continue
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                text = raw.decode("utf-8", errors="replace")
            # Strip BOM if present
            if text.startswith("﻿"):
                text = text[1:]
            src.raw_text = text
            plaintext[zip_name] = text
    return proj, plaintext


def _resolve_zip_path(plain_text_path: str) -> str:
    """REFI-QDA bundles internal sources at Sources/<filename>.

    `plainTextPath` may be:
      - "internal://7f3c-…-abcd.txt"  → Sources/7f3c-…-abcd.txt
      - "Sources/7f3c-…-abcd.txt"     → unchanged
      - just a filename               → Sources/<filename>
    """
    if plain_text_path.startswith("internal://"):
        return "Sources/" + plain_text_path[len("internal://"):]
    if plain_text_path.startswith("Sources/"):
        return plain_text_path
    return "Sources/" + plain_text_path


# =========================================================================
# Counts and palette assignment
# =========================================================================

def compute_counts(project: Project) -> None:
    direct: Counter = Counter()
    for c in project.codings:
        direct[c.code_guid] += 1
    for guid, code in project.codes_by_guid.items():
        code.direct_count = direct.get(guid, 0)

    def walk(code: Code) -> int:
        s = 0
        for ch in code.children:
            s += ch.direct_count + walk(ch)
        code.descendant_count = s
        return s

    for top in project.codes_root_children:
        walk(top)


def assign_palette(project: Project, palette: Sequence[str]) -> None:
    if not palette:
        return
    for i, top in enumerate(project.codes_root_children):
        top.palette_color = palette[i % len(palette)]


def color_for_code(code: Code) -> Optional[str]:
    return code.top_level_ancestor().palette_color


# =========================================================================
# Source-page segmentation
# =========================================================================

@dataclass
class Segment:
    a: int
    b: int  # exclusive
    active: List[Coding]  # sorted by start, ties broken by end desc, then guid


def segment_codings(text_len: int, codings: List[Coding],
                    code_sort_key=None) -> List[Segment]:
    """Compute non-overlapping segments and the codings active in each.

    Codings are sorted so that "first started" comes first; ties broken by
    later end (longer extents first), then by `code_sort_key` if supplied.

    `code_sort_key` maps a Coding to a stable string (normally the code's
    path). Without it, ties fall back to the coding guid, which is minted
    afresh on every build of the .qdpx — so two builds of the same project
    would order tooltip code lists differently and, where extents tie
    exactly, pick different highlight colours. Pass the path-based key to
    keep output byte-reproducible.
    """
    if not codings:
        return [Segment(0, text_len, [])] if text_len > 0 else []

    boundaries = {0, text_len}
    for c in codings:
        boundaries.add(max(0, min(c.start, text_len)))
        boundaries.add(max(0, min(c.end, text_len)))
    bs = sorted(b for b in boundaries if 0 <= b <= text_len)

    out: List[Segment] = []
    for i in range(len(bs) - 1):
        a, b = bs[i], bs[i + 1]
        if a == b:
            continue
        active = [c for c in codings
                  if max(0, c.start) <= a and min(c.end, text_len) >= b]
        active.sort(key=lambda c: (c.start, -c.end,
                                   code_sort_key(c) if code_sort_key else '',
                                   c.guid))
        out.append(Segment(a, b, active))
    return out


# =========================================================================
# HTML emission helpers
# =========================================================================

def esc(s: str) -> str:
    """Escape for HTML attribute values (escapes quotes and apostrophes)."""
    return _html.escape(s, quote=True)


def esc_text(s: str) -> str:
    """Escape for HTML element text content (does NOT escape ' or "; matches
    Adam's hand-written HTML which uses plain apostrophes in headings)."""
    return _html.escape(s, quote=False)


def text_to_html(text: str) -> str:
    """Render plain text as HTML, reflowing hard-wrapped source text.

    Source texts extracted from PDFs are hard-wrapped at the extraction
    width: empirically ~88% of their lines end mid-sentence. Emitting a
    <br> per newline therefore froze every one of those wraps into the
    page, so paragraphs broke at ~85 characters regardless of the
    viewport and never reflowed. The blank lines are the real paragraph
    boundaries, so a run of two or more newlines becomes a paragraph
    break and a lone newline becomes a space, letting the browser wrap.

    A <br><br> pair is used rather than <p> because this runs per coding
    segment: a segment boundary can fall mid-paragraph and inside a
    <mark>, where opening and closing a block element would nest
    incorrectly. Character offsets are unaffected - segmentation happens
    on the raw text before this is called.
    """
    out = esc(text)
    out = out.replace("\r\n", "\n").replace("\r", "\n")
    # Park paragraph breaks (blank lines) out of harm's way, collapse the
    # remaining soft wraps to spaces, then restore them.
    out = re.sub(r"[ \t]*\n(?:[ \t]*\n)+[ \t]*", "\uE000", out)
    out = out.replace("\n", " ")
    out = out.replace("\uE000", "<br><br>\n")
    return out


PAGE_OPEN = """\
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — {site_short}</title>
<link rel="stylesheet" href="{css_href}">
</head>
<body>
<header class="site-header">
  <a href="{root}index.html" class="site-title">{site_title}</a>
  <nav class="site-nav">
    <a href="{root}index.html">Overview</a>
    <a href="{root}corpus.html">Corpus ({n_sources})</a>
    <a href="{root}codebook.html">Codebook</a>{cohorts_nav}{search_nav}
    <a href="{root}about.html">About</a>{settings_nav}
  </nav>
</header>
<main>
"""

PAGE_CLOSE = """\
</main>
<footer class="site-footer">
  <p>{site_title} · static HTML</p>
</footer>
</body>
</html>
"""


# A local build (--target local) refuses to write under these.
WEB_ROOTS = ("/var/www", "/srv/www", "/usr/share/nginx", "/srv/http")

# Set from cfg["search"]["enabled"] in build_site(); adds the Search nav link.
SEARCH_ENABLED = False
# Set when auth is on and auth.password_change_user is given; adds Settings (rightmost).
SETTINGS_ENABLED = False


def page_open(*, title: str, site_title: str, site_short: str,
              n_sources: int, depth: int) -> str:
    """`depth` 0 = root pages, 1 = sources/ or codes/."""
    root = "" if depth == 0 else "../"
    css_href = "assets/style.css" if depth == 0 else "../assets/style.css"
    search_nav = ('\n    <a href="%ssearch.html">Search</a>' % root) if SEARCH_ENABLED else ""
    cohorts_nav = ('\n    <a href="%scohorts.html">Cohorts</a>' % root) if COHORTS else ""
    settings_nav = ('\n    <a href="%ssettings.html">Settings</a>' % root) if SETTINGS_ENABLED else ""
    return PAGE_OPEN.format(
        title=esc(title),
        site_short=esc(site_short),
        site_title=site_title_html(site_title),
        n_sources=n_sources,
        root=root,
        css_href=css_href,
        search_nav=search_nav,
        cohorts_nav=cohorts_nav,
        settings_nav=settings_nav,
    )


def page_close(site_title: str) -> str:
    return PAGE_CLOSE.format(site_title=site_title_html(site_title))


def site_title_html(site_title: str) -> str:
    """Site titles often contain & and — that should render as entities, but
    Adam writes them as `&mdash; ... &amp; ...` in the source. We escape,
    then unescape that one ampersand-escape so & survives untouched in entities."""
    return esc(site_title).replace("&amp;", "&")


# =========================================================================
# Page renderers
# =========================================================================

def render_index(project: Project, cfg: dict) -> str:
    site_title = cfg.get("site_title", project.name)
    site_short = cfg.get("site_short_title", project.name)
    n_sources = len(project.sources)

    parts = [page_open(
        title="Overview",
        site_title=site_title,
        site_short=site_short,
        n_sources=n_sources,
        depth=0,
    )]
    parts.append(f"<h1>{site_title_html(site_title)}</h1>\n")

    # Optional intro blocks
    intro_blocks = cfg.get("intro_blocks", [])
    workaround_html: List[str] = []
    callout_htmls: List[str] = []
    for block in intro_blocks:
        btype = block.get("type")
        if btype == "workaround-note":
            workaround_html.append(
                f'<div class="workaround-note">{block.get("html", "")}</div>'
            )
        elif btype == "callout":
            title_h = esc_text(block.get("title", ""))
            paras = block.get("html_paragraphs") or [block.get("html", "")]
            paras_html = "\n  ".join(paras)
            callout_htmls.append(
                f'<aside class="callout">\n  <h3>{title_h}</h3>\n  {paras_html}\n</aside>'
            )

    parts.extend(workaround_html)

    lede = cfg.get("lede",
                   f"A static, browseable view of the analytic state of this "
                   f"project — all {n_sources} sources, the full codebook, "
                   f"and every coded extract cross-linked.")
    parts.append(f'<p class="lede">{lede}</p>\n')

    if cfg.get("where_to_start_html"):
        parts.append(cfg["where_to_start_html"])

    if callout_htmls:
        parts.append('<div class="callout-stack">\n')
        parts.append("\n".join(callout_htmls))
        parts.append("\n</div>\n")

    # Top-level codes at a glance
    parts.append("<h2>Top-level codes at a glance</h2>\n")
    parts.append("<h4>(Clicking on these will take you to the appropriate section of the Codebook)</h4>\n")
    parts.append('<ul class="tree">\n')
    for top in project.codes_root_children:
        n = top.total_count
        plural = "extracts" if n != 1 else "extract"
        parts.append(
            f'  <li><div class="code-row">'
            f'<span class="code-name"><a href="codebook.html#code-{esc(top.guid)}">{esc(top.name)}</a></span>'
            f'<span class="code-count">{_fmt_int(n)} {plural}</span></div></li>\n'
        )
    parts.append("</ul>\n")

    parts.append(page_close(site_title))
    return "".join(parts)


def render_about(project: Project, cfg: dict) -> str:
    site_title = cfg.get("site_title", project.name)
    site_short = cfg.get("site_short_title", project.name)
    n_sources = len(project.sources)

    parts = [page_open(
        title="About",
        site_title=site_title,
        site_short=site_short,
        n_sources=n_sources,
        depth=0,
    )]
    parts.append("<h1>About this site</h1>\n")
    if cfg.get("about_lede"):
        parts.append(f'<p class="lede">{cfg["about_lede"]}</p>\n')

    body = cfg.get("about_html") or DEFAULT_ABOUT_HTML.format(n_sources=n_sources)
    parts.append(body)
    parts.append("\n")

    parts.append(page_close(site_title))
    return "".join(parts)


def render_corpus(project: Project, cfg: dict,
                  codings_by_source: Dict[str, List[Coding]]) -> str:
    site_title = cfg.get("site_title", project.name)
    site_short = cfg.get("site_short_title", project.name)
    n_sources = len(project.sources)

    parts = [page_open(
        title="Corpus",
        site_title=site_title,
        site_short=site_short,
        n_sources=n_sources,
        depth=0,
    )]
    parts.append("<h1>Corpus</h1>\n")
    sets_in_order = _ordered_set_names(project, cfg.get("set_order"))
    _n_listings = sum(
        max(1, len([n for n in sets_in_order if n in s.set_names]))
        for s in project.sources
    )
    _multi = (
        " Studies belonging to more than one Set are listed under each, so the"
        " section counts sum to more than the total."
        if _n_listings > n_sources else ""
    )
    parts.append(
        f'<p class="lede">{n_sources} sources, grouped by {"cohort" if COHORTS else "Set"}.{_multi} '
        f"Click a title to read the source with its codings highlighted.</p>\n"
    )
    if COHORTS:
        # cohort Sets first, in the configured order, whether or not they have sources yet
        co_sets = [c.set_name for c in COHORTS]
        sets_in_order = co_sets + [n for n in sets_in_order if n not in co_sets]
        parts.append(cohort_filter_bar({c.key: c.n for c in COHORTS}, ("source", "sources"), n_sources))
    cohort_of_set = {c.set_name: c for c in COHORTS}
    sources_by_set: Dict[str, List[Source]] = {n: [] for n in sets_in_order}
    unsorted: List[Source] = []
    for src in sorted(project.sources, key=lambda s: s.name):
        if not src.set_names:
            unsorted.append(src)
            continue
        # List the source under EVERY set it belongs to, so a source coded to
        # more than one Set (e.g. a study spanning two faith traditions) appears
        # in each of their sections, matching how the sub-corpora are reported.
        targets = [n for n in sets_in_order if n in src.set_names]
        if not targets:                      # Set(s) not named in set_order
            targets = src.set_names[:1]
        for n in targets:
            sources_by_set.setdefault(n, []).append(src)

    for set_name in sets_in_order:
        srcs = sources_by_set.get(set_name) or []
        co = cohort_of_set.get(set_name)
        if co is not None and not srcs:
            parts.append(
                f'<section class="set-section" data-cohort-group="{esc(co.key)}"><h2>{esc(co.label)} '
                '<span class="badge">0 sources</span></h2>\n'
                '<p class="empty">No interviews in this cohort yet.</p></section>\n'
            )
            continue
        if not srcs:
            continue
        group = f' data-cohort-group="{esc(co.key)}"' if co is not None else (' data-cohort-group="-"' if COHORTS else "")
        parts.append(
            f'<section class="set-section"{group}><h2>{esc(co.label if co is not None else set_name)} '
            f'<span class="badge">{len(srcs)} {"source" if len(srcs) == 1 else "sources"}</span></h2>\n'
            '<ul class="source-list">\n'
        )
        for src in srcs:
            n_cod = len(codings_by_source.get(src.guid, []))
            n_chars = len(src.raw_text)
            label = "extract" if n_cod == 1 else "extracts"
            parts.append(
                f'  <li><a href="sources/{src.slug}.html">{esc(src.label)}</a>'
                f'<span class="source-meta">{_fmt_int(n_cod)} coded {label} · '
                f"{_fmt_int(n_chars)} chars</span></li>\n"
            )
        parts.append("</ul></section>\n")

    if unsorted:
        _grp = ' data-cohort-group="-"' if COHORTS else ""
        parts.append(
            f'<section class="set-section"{_grp}><h2>Unsorted '
            f'<span class="badge">{len(unsorted)} {"source" if len(unsorted) == 1 else "sources"}</span></h2>\n'
            '<ul class="source-list">\n'
        )
        for src in unsorted:
            n_cod = len(codings_by_source.get(src.guid, []))
            n_chars = len(src.raw_text)
            label = "extract" if n_cod == 1 else "extracts"
            parts.append(
                f'  <li><a href="sources/{src.slug}.html">{esc(src.label)}</a>'
                f'<span class="source-meta">{_fmt_int(n_cod)} coded {label} · '
                f"{_fmt_int(n_chars)} chars</span></li>\n"
            )
        parts.append("</ul></section>\n")

    closing = page_close(site_title)
    if COHORTS:
        closing = closing.replace("</body>", cohort_script(0) + "</body>", 1)
    parts.append(closing)
    return "".join(parts)


def render_codebook(project: Project, cfg: dict) -> str:
    site_title = cfg.get("site_title", project.name)
    site_short = cfg.get("site_short_title", project.name)
    n_sources = len(project.sources)

    parts = [page_open(
        title="Codebook",
        site_title=site_title,
        site_short=site_short,
        n_sources=n_sources,
        depth=0,
    )]
    parts.append("<h1>Codebook</h1>\n")
    parts.append(
        '<p class="lede">The full code tree as applied across the corpus. '
        "Numbers in the right margin show the count of coded extracts for that "
        "code (parent counts include descendants).</p>\n"
    )
    parts.append("<ul class='tree'>\n")
    for top in project.codes_root_children:
        parts.append(_render_code_tree_node(top))
    parts.append("</ul>\n")

    parts.append(page_close(site_title))
    return "".join(parts)


def _render_code_tree_node(code: Code) -> str:
    """Recursive emission of a <li> for the codebook tree.

    A leaf (or any code with direct_count > 0) gets a hyperlink to its code page.
    A pure parent (direct_count == 0 and has children) is rendered as plain text.
    """
    has_own_page = code.is_codable and (code.direct_count > 0 or not code.children)
    name_html = esc(code.name)
    if has_own_page:
        name_html = (
            f'<a href="codes/{code.slug}.html">{name_html}</a>'
        )
    out = (
        f"<li id='code-{code.guid}'>"
        f"<div class='code-row'>"
        f"<span class='code-name'>{name_html}</span>"
        f"<span class='code-count'>{_fmt_int(code.total_count)}</span>"
        f"</div>"
    )
    if code.children:
        out += "<ul>\n"
        for ch in code.children:
            out += _render_code_tree_node(ch)
        out += "</ul>\n"
    out += "</li>\n"
    return out


def render_source_page(project: Project, src: Source, cfg: dict,
                       codings_by_source: Dict[str, List[Coding]]) -> str:
    site_title = cfg.get("site_title", project.name)
    site_short = cfg.get("site_short_title", project.name)
    n_sources = len(project.sources)
    text = src.raw_text or ""

    parts = [page_open(
        title=src.label,
        site_title=site_title,
        site_short=site_short,
        n_sources=n_sources,
        depth=1,
    )]
    set_label = source_group_label(src)
    crumbs = (
        f'<div class="crumbs">'
        f'<a href="../index.html">Overview</a> › '
        f'<a href="../corpus.html">Corpus</a> › '
        f"{esc(set_label)} › {esc(src.label)}"
        f"</div>\n"
    )
    parts.append(crumbs)
    parts.append(f"<h1>{esc(src.label)}</h1>\n")
    n_cod = len(codings_by_source.get(src.guid, []))
    n_chars = len(text)
    label = "extract" if n_cod == 1 else "extracts"
    parts.append(
        f'<p class="lede">{esc(set_label)} · {_fmt_int(n_cod)} coded {label} · '
        f"{_fmt_int(n_chars)} characters</p>\n"
    )

    # Legend: count codings per top-level code
    codings = codings_by_source.get(src.guid, [])
    top_level_counts: Counter = Counter()
    for c in codings:
        code = project.codes_by_guid.get(c.code_guid)
        if code is None:
            continue
        top_level_counts[code.top_level_ancestor().guid] += 1
    legend_items: List[str] = []
    for top in project.codes_root_children:
        n = top_level_counts.get(top.guid, 0)
        if n == 0:
            continue
        color = top.palette_color or "#eeeeee"
        legend_items.append(
            f'<span class="lg"><span class="swatch" style="background:{color}"></span>'
            f'<a href="../codebook.html#code-{esc(top.guid)}">{esc(top.name)}</a> ({n})</span>'
        )
    parts.append(f'<div class="legend">{"".join(legend_items)}</div>\n')

    # Body: the segmented text + sticky sidebar
    parts.append('<div class="layout">\n  <div><div class="source-text">')
    parts.append(_render_source_segments(project, src, codings))
    parts.append("</div></div>\n")

    # Sidebar: codes used in this source
    parts.append('  <aside class="sidebar"><h3>Codes in this source</h3><ul>')
    used_codes: Counter = Counter()
    for c in codings:
        used_codes[c.code_guid] += 1
    # Sort by descending count, then name
    sidebar_rows = sorted(
        used_codes.items(),
        key=lambda kv: (-kv[1], project.codes_by_guid.get(kv[0]).name
                        if project.codes_by_guid.get(kv[0]) else ""),
    )
    for cguid, n in sidebar_rows:
        code = project.codes_by_guid.get(cguid)
        if code is None:
            continue
        color = color_for_code(code) or "#eeeeee"
        href = f"../codes/{code.slug}.html" if code.is_codable else "#"
        parts.append(
            f'<li><span class="swatch" style="background:{color}"></span>'
            f'<a href="{href}" title="{esc(code.path_str)}">{esc(code.name)}</a> '
            f'<span class="badge">{n}</span></li>'
        )
    parts.append("</ul></aside>\n</div>\n")

    parts.append(page_close(site_title))
    return "".join(parts)


def _render_source_segments(project: Project, src: Source,
                            codings: List[Coding]) -> str:
    """Build the body of a source page: anchor stubs at coding starts plus
    nested-mark spans showing the code stack with tooltip and colour."""
    text = src.raw_text or ""
    text_len = len(text)
    if text_len == 0:
        return '<p class="empty">No plain-text representation of this source is available.</p>'

    # Validate / clamp coding offsets
    cleaned: List[Coding] = []
    for c in codings:
        s = max(0, c.start)
        e = min(c.end, text_len)
        if e > s:
            cleaned.append(Coding(
                guid=c.guid, source_guid=c.source_guid, code_guid=c.code_guid,
                start=s, end=e,
            ))
        else:
            print(f"[warn] source {src.name!r}: out-of-range coding "
                  f"start={c.start} end={c.end} (text_len={text_len}); skipping",
                  file=sys.stderr)

    # Compute anchor positions: at each coding's start, emit
    # <a id="sel-{guid}"></a> so the code page can deep-link.
    anchors_at: Dict[int, List[str]] = defaultdict(list)
    seen_anchor: set = set()
    for c in sorted(cleaned, key=lambda c: c.start):
        if c.guid and c.guid not in seen_anchor:
            anchors_at[c.start].append(c.guid)
            seen_anchor.add(c.guid)

    def _code_key(c: Coding) -> str:
        code = project.codes_by_guid.get(c.code_guid)
        return code.path_str if code else ""

    segments = segment_codings(text_len, cleaned, code_sort_key=_code_key)
    out: List[str] = []
    for seg in segments:
        # Inject anchors at the segment start
        for g in anchors_at.get(seg.a, []):
            out.append(f'<a id="sel-{esc(g)}"></a>')
        chunk = text[seg.a:seg.b]
        if not seg.active:
            out.append(text_to_html(chunk))
        else:
            first_code = project.codes_by_guid.get(seg.active[0].code_guid)
            color = (color_for_code(first_code) if first_code else None) or "#eeeeee"
            paths: List[str] = []
            for c in seg.active:
                code = project.codes_by_guid.get(c.code_guid)
                if code is not None:
                    paths.append(code.path_str)
            title = " · ".join(paths)
            out.append(
                f'<mark style="background:{color}" title="{esc(title)}">'
                f"{text_to_html(chunk)}</mark>"
            )
    # Emit any anchor that landed exactly at text_len
    for g in anchors_at.get(text_len, []):
        out.append(f'<a id="sel-{esc(g)}"></a>')
    return "".join(out)


def render_code_page(project: Project, code: Code, cfg: dict,
                     codings_by_code: Dict[str, List[Coding]],
                     sources_by_guid: Dict[str, Source]) -> str:
    site_title = cfg.get("site_title", project.name)
    site_short = cfg.get("site_short_title", project.name)
    n_sources = len(project.sources)
    color = color_for_code(code) or "#eeeeee"

    parts = [page_open(
        title=code.name,
        site_title=site_title,
        site_short=site_short,
        n_sources=n_sources,
        depth=1,
    )]
    crumbs_path = " › ".join(esc(p) for p in code.path_names[:-1] + [code.name])
    parts.append(
        f'<div class="crumbs">'
        f'<a href="../index.html">Overview</a> › '
        f'<a href="../codebook.html">Codebook</a> › '
        f"{crumbs_path}</div>\n"
    )
    parts.append(f'<div class="codepath">{esc(code.path_str)}</div>\n')
    n = code.direct_count
    label = "extract" if n == 1 else "extracts"
    parts.append(
        f'<h1>{esc(code.name)} '
        f'<span class="badge" style="background:{color};color:#1f2328">'
        f"{_fmt_int(n)} {label}</span></h1>\n"
    )
    parts.append(
        f'<p class="lede">Every passage in the corpus coded directly to '
        f"<em>{esc(code.name)}</em>. Click any source name to open the source "
        f"page with this passage highlighted in context.</p>\n"
    )

    if COHORTS:
        parts.append(schedule_note(code))
    extracts = codings_by_code.get(code.guid, [])
    if not extracts:
        parts.append('<p class="empty">No extracts.</p>\n')
        parts.append(page_close(site_title))
        return "".join(parts)

    # Sort by source name, then start position
    def sort_key(c: Coding):
        s = sources_by_guid.get(c.source_guid)
        return (s.name if s else "", c.start)

    def extract_html(c: Coding, src: Source) -> str:
        set_label = source_group_label(src)
        ctx_html = _render_extract_context(src, c, color)
        return (
            '<div class="extract">'
            f'<div class="src">'
            f'<a href="../sources/{src.slug}.html#sel-{esc(c.guid)}">{esc(src.label)}</a> · '
            f"{esc(set_label)} · chars {_fmt_int(c.start)}–{_fmt_int(c.end)}"
            f"</div>"
            f'<div class="ctx">{ctx_html}</div></div>'
        )

    ordered = [(c, sources_by_guid.get(c.source_guid)) for c in sorted(extracts, key=sort_key)]
    ordered = [(c, s) for c, s in ordered if s is not None]
    if not COHORTS:
        for c, src in ordered:
            parts.append(extract_html(c, src))
        parts.append(page_close(site_title))
        return "".join(parts)

    # With cohorts: a filter, then the extracts grouped by cohort, each with its counts.
    by_cohort: Dict[str, List[Tuple[Coding, Source]]] = defaultdict(list)
    for c, src in ordered:
        by_cohort[src.cohort].append((c, src))
    parts.append(cohort_filter_bar({k: len(v) for k, v in by_cohort.items()}, ("extract", "extracts"), len(ordered)))
    asked = SCHEDULE.get(code_path(code))
    for co in COHORTS:
        items = by_cohort.get(co.key, [])
        people = len({s.guid for _, s in items})
        if co.n:
            badge = (f"{people} of {_people(co.n)} · "
                     f"{_fmt_int(len(items))} {'extract' if len(items) == 1 else 'extracts'}")
        else:
            badge = "no interviews yet"
        parts.append(f'<section class="cohort-group" data-cohort-group="{esc(co.key)}">'
                     f'<h2>{esc(co.label)} <span class="badge">{badge}</span></h2>\n')
        if not items:
            if not co.n:
                why = "No interviews in this cohort yet."
            elif asked and co.key not in asked:
                why = "This cohort's interview schedule does not ask about this."
            else:
                why = "No extracts from this cohort."
            parts.append(f'<p class="empty">{why}</p>\n')
        for c, src in items:
            parts.append(extract_html(c, src))
        parts.append("</section>\n")
    rest = by_cohort.get("", [])
    if rest:
        parts.append('<section class="cohort-group" data-cohort-group="-"><h2>No cohort '
                     f'<span class="badge">{_fmt_int(len(rest))} {"extract" if len(rest) == 1 else "extracts"}</span></h2>\n')
        for c, src in rest:
            parts.append(extract_html(c, src))
        parts.append("</section>\n")
    parts.append(page_close(site_title).replace("</body>", cohort_script(1) + "</body>", 1))
    return "".join(parts)


def _render_extract_context(src: Source, c: Coding, color: str,
                            window: int = 200) -> str:
    """Render the extract: ±200 chars surrounding the hit; the hit wrapped
    in <span class="hit" style="background:..."> with leading/trailing ellipses."""
    text = src.raw_text or ""
    n = len(text)
    s = max(0, c.start)
    e = min(c.end, n)
    a = max(0, s - window)
    b = min(n, e + window)
    pre = text[a:s]
    hit = text[s:e]
    post = text[b:b]  # default empty
    post = text[e:b]
    leading_ellipsis = "…" if a > 0 else ""
    trailing_ellipsis = "…" if b < n else ""
    return (
        f"{leading_ellipsis}{esc(pre)}"
        f'<span class="hit" style="background:{color}">{esc(hit)}</span>'
        f"{esc(post)}{trailing_ellipsis}"
    )


# =========================================================================
# Helpers
# =========================================================================

def _fmt_int(n: int) -> str:
    return f"{n:,}"


def _ordered_set_names(project: Project, configured: Optional[List[str]]) -> List[str]:
    in_doc = [s.name for s in project.sets]
    if not configured:
        # Sort by descending member count, then name
        counts = {s.name: len(s.member_source_guids) for s in project.sets}
        return sorted(in_doc, key=lambda n: (-counts.get(n, 0), n))
    cfg_known = [n for n in configured if n in in_doc]
    extra = [n for n in in_doc if n not in cfg_known]
    return cfg_known + extra


# =========================================================================
# Cohorts (optional; --cohorts cohorts.json, or "cohorts" in site.json)
#
# A cohort is a group of interviewees, recorded in the project as a REFI-QDA
# Set. cohorts.json names them:
#   {"cohorts": [{"key": "PST", "set": "PSTs", "label": "Pre-service teachers",
#                 "short": "PSTs"}, ...],
#    "schedule_specific": {"Parent > Code": ["PST"], ...}}
# With it the site gains a cohort filter on the Corpus, Search and code pages,
# extracts grouped by cohort on every code page, and a Cohorts page with a
# code-by-cohort matrix. A cohort with no sources is shown as an empty column.
# "schedule_specific" marks codes that only the named cohorts' interview
# schedules could elicit, so the matrix does not present them as findings.
# =========================================================================

@dataclass
class Cohort:
    key: str
    label: str
    short: str
    set_name: str
    sources: List[Source] = field(default_factory=list)

    @property
    def n(self) -> int:
        return len(self.sources)


COHORTS: List[Cohort] = []           # empty: the site is built without cohort features
SCHEDULE: Dict[str, List[str]] = {}  # code path ("A > B") -> keys of the cohorts whose schedule asks about it
PATH_SEP = " > "


def code_path(code: Code) -> str:
    return PATH_SEP.join(code.path_names)


def load_cohorts(project: Project, cfg: dict, cohorts_path: Optional[str]) -> None:
    """Fill COHORTS and SCHEDULE and give every source its cohort key (or "")."""
    global COHORTS, SCHEDULE
    COHORTS, SCHEDULE = [], {}
    spec = cfg.get("cohorts")
    if cohorts_path:
        with open(cohorts_path, "r", encoding="utf-8-sig") as f:
            spec = json.load(f)
        print(f"[info] loaded cohorts from {cohorts_path}", file=sys.stderr)
    for s in project.sources:
        s.cohort = ""
    if not spec:
        return
    entries = spec.get("cohorts") if isinstance(spec, dict) else spec
    seen = set()
    for e in entries or []:
        key = str(e.get("key") or "").strip()
        if not key or key in seen or not re.match(r"^[A-Za-z0-9_-]+$", key):
            print(f"[warn] cohorts: entry skipped (missing, repeated or unusable key): {key!r}", file=sys.stderr)
            continue
        seen.add(key)
        label = str(e.get("label") or key)
        COHORTS.append(Cohort(key=key, label=label, short=str(e.get("short") or label),
                              set_name=str(e.get("set") or key)))
    by_set = {c.set_name: c for c in COHORTS}
    in_project = {s.name for s in project.sets}
    for c in COHORTS:
        if c.set_name not in in_project:
            print(f"[info] cohorts: the project has no Set named {c.set_name!r}; "
                  f"{c.label} is shown with no sources", file=sys.stderr)
    for s in project.sources:
        hits = [by_set[n] for n in s.set_names if n in by_set]
        if len(hits) > 1:
            print(f"[warn] cohorts: source {s.slug or '?'} is in {len(hits)} cohort Sets; "
                  f"the first ({hits[0].key}) is used", file=sys.stderr)
        if hits:
            s.cohort = hits[0].key
            hits[0].sources.append(s)
    none = sum(1 for s in project.sources if not s.cohort)
    if none:
        print(f"[warn] cohorts: {none} source(s) belong to no cohort Set", file=sys.stderr)
    sched = (spec.get("schedule_specific") if isinstance(spec, dict) else None) or {}
    paths = {code_path(c) for c in project.codes_by_guid.values()}
    keys = {c.key for c in COHORTS}
    for path, who in sched.items():
        if path.startswith("_"):
            continue
        who = [w for w in (who if isinstance(who, list) else [who]) if w in keys]
        if path not in paths:
            print(f"[warn] cohorts: schedule_specific names no such code: {path!r}", file=sys.stderr)
            continue
        if who:
            SCHEDULE[path] = who


def cohort_by_key(key: str) -> Optional[Cohort]:
    for c in COHORTS:
        if c.key == key:
            return c
    return None


def source_group_label(src: Source) -> str:
    """What a source is filed under: its cohort's label, else its first Set."""
    c = cohort_by_key(getattr(src, "cohort", "")) if COHORTS else None
    if c:
        return c.label
    return src.set_names[0] if src.set_names else "Unsorted"


def _people(n: int) -> str:
    return f"{n} participant" + ("" if n == 1 else "s")


def cohort_filter_bar(counts: Dict[str, int], noun: Tuple[str, str], total: int) -> str:
    """The row of buttons that shows one cohort at a time. `counts` is per cohort key."""
    def word(n):
        return noun[0] if n == 1 else noun[1]
    out = ['<div class="cohort-filter" role="group" aria-label="Show one cohort">',
           '<span class="cf-label">Cohort</span>',
           f'<button type="button" class="on" data-cohort="">All <span class="n">{_fmt_int(total)}</span></button>']
    for c in COHORTS:
        n = counts.get(c.key, 0)
        dis = "" if n else " disabled"
        title = "" if c.n else ' title="No interviews in this cohort yet"'
        out.append(f'<button type="button" data-cohort="{esc(c.key)}"{dis}{title}>{esc(c.label)} '
                   f'<span class="n">{_fmt_int(n)}</span></button>')
    out.append(f'<span class="cf-unit">{esc(word(2))}</span></div>\n')
    return "".join(out)


def schedule_note(code: Code) -> str:
    who = SCHEDULE.get(code_path(code))
    if not who:
        return ""
    labels = [cohort_by_key(k).label for k in who]
    names = labels[0] if len(labels) == 1 else ", ".join(labels[:-1]) + " and " + labels[-1]
    return (f'<p class="note schedule-note"><strong>Schedule-specific.</strong> Only the interview '
            f'schedule for {esc(names)} asks about this, so its absence from the other cohorts '
            f"reflects the questions asked, not a difference between the cohorts.</p>\n")


def cohort_script(depth: int) -> str:
    root = "" if depth == 0 else "../"
    return f'<script src="{root}assets/cohort.js"></script>\n'


def render_cohorts_page(project: Project, cfg: dict,
                        codings_by_code: Dict[str, List[Coding]],
                        sources_by_guid: Dict[str, Source]) -> str:
    site_title = cfg.get("site_title", project.name)
    site_short = cfg.get("site_short_title", project.name)
    parts = [page_open(title="Cohorts", site_title=site_title, site_short=site_short,
                       n_sources=len(project.sources), depth=0)]
    parts.append("<h1>Cohorts</h1>\n")
    active = [c for c in COHORTS if c.n]
    parts.append(
        '<p class="lede">Each code against each cohort of interviewees. A cell shows how many of the '
        "cohort's participants have at least one passage coded there, and that number as a share of "
        "the cohort. Click a cell to read those extracts.</p>\n")

    # ---- the numbers: per code, per cohort -> (participants, codings); a parent row takes in its descendants
    def own(code: Code) -> Dict[str, Tuple[set, int]]:
        d: Dict[str, List] = {c.key: [set(), 0] for c in COHORTS}
        for cod in codings_by_code.get(code.guid, []):
            s = sources_by_guid.get(cod.source_guid)
            if s is not None and s.cohort in d:
                d[s.cohort][0].add(s.guid)
                d[s.cohort][1] += 1
        return {k: (v[0], v[1]) for k, v in d.items()}

    def subtree(code: Code) -> Dict[str, Tuple[set, int]]:
        d = own(code)
        for ch in code.children:
            sub = subtree(ch)
            d = {k: (d[k][0] | sub[k][0], d[k][1] + sub[k][1]) for k in d}
        return d

    rows = []       # (depth, code, is_parent, numbers)

    def walk(code: Code, depth: int) -> None:
        if code.children:
            rows.append((depth, code, True, subtree(code)))
            if code.direct_count:                       # a parent that is also coded to directly
                rows.append((depth + 1, code, False, own(code)))
            for ch in code.children:
                walk(ch, depth + 1)
        else:
            rows.append((depth, code, False, own(code)))

    for top in project.codes_root_children:
        walk(top, 0)

    rate_max = max([nums[c.key][1] / c.n for _, _, par, nums in rows if not par for c in active] or [0]) or 1.0

    # ---- controls and legend
    parts.append(
        '<div class="matrix-controls" role="group" aria-label="What the cells count">'
        '<span class="cf-label">Cells show</span>'
        '<button type="button" class="on" data-measure="p" title="Participants with at least one passage '
        'coded here. A long interview counts once.">Participants</button>'
        '<button type="button" data-measure="c" title="Coded passages. Longer interviews contribute more.">'
        "Codings</button>"
        '<span class="matrix-legend"><span class="lg-txt mp">share of cohort</span>'
        '<span class="lg-txt mc">codings per interview</span>'
        '<span>low</span><span class="lg-bar"></span><span>high</span></span>'
        "</div>\n")

    # ---- the matrix
    head = ['<div class="matrix-wrap"><table class="matrix" id="matrix">\n<thead><tr><th scope="col" class="code-col">Code</th>']
    for c in COHORTS:
        sub = (f"{c.n} interview" + ("" if c.n == 1 else "s")) if c.n else "no interviews yet"
        head.append(f'<th scope="col" class="cohort-col{"" if c.n else " empty"}">{esc(c.label)}'
                    f'<span class="sub">{sub}</span></th>')
    head.append("</tr></thead>\n<tbody>\n")
    parts.append("".join(head))

    any_marked = False
    for depth, code, is_parent, nums in rows:
        marked = SCHEDULE.get(code_path(code)) if not is_parent else None
        has_page = (not is_parent) and bool(code.slug)
        name = esc(code.name)
        if is_parent:
            label = f"<strong>{name}</strong>"
        elif code.children:                             # the parent's own, direct codings
            label = (f'<a href="codes/{code.slug}.html">{name}</a> <span class="direct">(coded directly)</span>'
                     if has_page else name)
        else:
            label = f'<a href="codes/{code.slug}.html">{name}</a>' if has_page else name
        if marked:
            any_marked = True
            who = ", ".join(cohort_by_key(k).label for k in marked)
            label += (f' <span class="sched" title="Schedule-specific: only the interview schedule for '
                      f'{esc(who)} asks about this">&#9670;</span>')
        cls = "parent" if is_parent else "leaf"
        cells = [f'<tr class="{cls} d{min(depth, 3)}"><th scope="row" class="code-col">{label}</th>']
        for c in COHORTS:
            if not c.n:
                cells.append('<td class="cell none" title="No interviews in this cohort yet">&middot;</td>')
                continue
            people, n_cod = len(nums[c.key][0]), nums[c.key][1]
            if marked and c.key not in marked:
                extra = (f" ({_people(people)}, {n_cod} codings all the same)" if n_cod else "")
                cells.append(f'<td class="cell na" title="Not asked in this cohort&#39;s interview schedule{extra}">'
                             f'<span class="mp">{people if people else "n/a"}</span>'
                             f'<span class="mc">{n_cod if n_cod else "n/a"}</span></td>')
                continue
            share = people / c.n
            rate = n_cod / c.n
            hp, hc = round(share, 3), round(rate / rate_max, 3)
            title = (f"{esc(c.label)}: {people} of {_people(c.n)} ({round(100 * share)}%), "
                     f"{n_cod} coding{'' if n_cod == 1 else 's'}")
            inner = (f'<span class="mp"><span class="v">{people}</span><span class="s">{round(100 * share)}%</span></span>'
                     f'<span class="mc"><span class="v">{n_cod}</span><span class="s">{rate:.1f}/int</span></span>')
            zero = " zero" if not n_cod else ""
            if has_page and n_cod:
                inner = f'<a href="codes/{code.slug}.html?cohort={esc(c.key)}">{inner}</a>'
            cells.append(f'<td class="cell{zero}" style="--hp:{hp};--hc:{hc}" title="{title}">{inner}</td>')
        cells.append("</tr>\n")
        parts.append("".join(cells))
    parts.append("</tbody></table></div>\n")

    notes = ["<strong>Participants</strong> is the default measure so that one long interview does not stand "
             "for its cohort; each interview is counted as one participant. Rows in bold are parent codes "
             "and take in everything coded beneath them."]
    if any_marked:
        notes.append("&#9670; marks a code that only some cohorts' interview schedules ask about. "
                     "Hatched cells are the cohorts that were not asked.")
    if len(active) < len(COHORTS):
        notes.append("Columns marked <em>no interviews yet</em> fill in as those interviews are added.")
    parts.append('<p class="note">' + " ".join(notes) + "</p>\n")

    # ---- codes in every cohort, and codes confined to one
    leaves = [(code, nums) for _, code, par, nums in rows if not par]
    parts.append("<h2>Across the cohorts</h2>\n")
    if len(active) < 2:
        parts.append('<p class="empty">A comparison needs interviews in at least two cohorts. '
                     f'So far there {"is" if len(active) == 1 else "are"} {len(active)}.</p>\n')
    else:
        everywhere, confined = [], []
        for code, nums in leaves:
            present = [c for c in active if nums[c.key][1]]
            if len(present) == len(active):
                everywhere.append(code)
            elif len(present) == 1:
                confined.append((code, present[0], nums))

        def link(code):
            mark = ' <span class="sched" title="Schedule-specific">&#9670;</span>' if SCHEDULE.get(code_path(code)) else ""
            parent = f'<span class="codepath-inline">{esc(code.parent.name)} &rsaquo; </span>' if code.parent else ""
            a = f'<a href="codes/{code.slug}.html">{esc(code.name)}</a>' if code.slug else esc(code.name)
            return parent + a + mark

        among = "all %d cohorts with interviews" % len(active) if len(active) < len(COHORTS) else "all %d cohorts" % len(active)
        parts.append(f'<div class="across"><section><h3>In {among} <span class="badge">{len(everywhere)}</span></h3>\n')
        parts.append("<ul>" + "".join(f"<li>{link(c)}</li>" for c in everywhere) + "</ul>\n"
                     if everywhere else '<p class="empty">None.</p>\n')
        parts.append(f'</section><section><h3>Confined to one cohort <span class="badge">{len(confined)}</span></h3>\n')
        if confined:
            parts.append("<ul>")
            for code, c, nums in confined:
                parts.append(f'<li>{link(code)} <span class="where">{esc(c.label)}: '
                             f'{len(nums[c.key][0])} of {c.n}</span></li>')
            parts.append("</ul>\n")
        else:
            parts.append('<p class="empty">None.</p>\n')
        parts.append("</section></div>\n")
        if any(SCHEDULE.get(code_path(code)) for code, _, _ in confined):
            parts.append('<p class="note">A code marked &#9670; is confined to its cohort by the interview '
                         "schedule, not by what participants chose to say.</p>\n")

    closing = page_close(site_title)
    parts.append(closing.replace("</body>", cohort_script(0) + "</body>", 1))
    return "".join(parts)


# =========================================================================
# Top-level orchestration
# =========================================================================

def _preflight_warnings(qdpx_path: str, output_dir: str, cfg: dict) -> None:
    """Flag layouts that have exposed or confused real sites. Never deletes anything."""
    auth_on = bool((cfg.get("auth") or {}).get("enabled"))
    out = os.path.abspath(output_dir)
    src = os.path.abspath(qdpx_path)
    if os.path.commonpath([out, src]) == out:
        if auth_on:
            print(f"[warn] the input .qdpx is inside the site directory ({src}). The gate and "
                  f".htaccess refuse to serve *.qdpx, but it is safer kept outside the web root.",
                  file=sys.stderr)
        else:
            print(f"[warn] SECURITY: the input .qdpx is inside the site directory ({src}) and auth "
                  f"is disabled, so anyone who can reach the site can download the whole project. "
                  f"Move it outside the web root.", file=sys.stderr)
    if not auth_on:
        stale = [f for f in ("gate.php", ".htaccess") if os.path.exists(os.path.join(out, f))]
        if stale:
            print(f"[warn] auth is disabled in the config, but {' and '.join(stale)} left by an "
                  f"earlier build may still be protecting {out}. They are left in "
                  f"place (removing them could expose the site): set auth.enabled to rebuild them, or "
                  f"remove them by hand if the site is meant to be public.", file=sys.stderr)
    if not (cfg.get("search") or {}).get("enabled") and os.path.exists(os.path.join(out, "search.html")):
        print("[warn] search is disabled but an old search.html (and search/) remains; its header "
              "will be out of date. Delete them or enable search.", file=sys.stderr)
    auth = cfg.get("auth") or {}
    if not (auth_on and auth.get("password_change_user")) and os.path.exists(os.path.join(out, "settings.html")):
        print("[warn] the Settings page is disabled but an old settings.html remains; delete it.",
              file=sys.stderr)


def _check_local_target(output_dir: str) -> None:
    """A local build has no password gate, so it must never land on a web server."""
    out = os.path.realpath(output_dir)
    for root in WEB_ROOTS:
        if out == root or out.startswith(root.rstrip("/") + "/"):
            raise SystemExit(f"Refusing a local build into {out}: it is under the web root {root}, "
                             f"and a local build has no password gate. Choose a folder outside it, "
                             f"or build with --target server.")
    for marker in ("gate.php", ".htaccess", "auth"):
        if os.path.exists(os.path.join(out, marker)):
            raise SystemExit(f"Refusing a local build into {out}: it holds {marker} from a "
                             f"server build. Use a new, empty folder for the local copy.")


def build_site(qdpx_path: str, output_dir: str, config_path: Optional[str],
               target: str = "server", cohorts_path: Optional[str] = None) -> None:
    if not os.path.isfile(qdpx_path):
        raise SystemExit(f"Input not found: {qdpx_path}")

    cfg: dict = {}
    if config_path:
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        print(f"[info] loaded config from {config_path}", file=sys.stderr)

    local = target == "local"
    if local:
        _check_local_target(output_dir)
        if (cfg.get("auth") or {}).get("enabled"):
            print("[info] local build: the password gate, .htaccess and Settings page are left out; "
                  "anyone with the folder can read every page.", file=sys.stderr)
        cfg = dict(cfg, auth={"enabled": False})

    _preflight_warnings(qdpx_path, output_dir, cfg)

    proj, _ = load_qdpx(qdpx_path)
    print(f"[info] parsed project {proj.name!r}: "
          f"{len(proj.sources)} sources, {len(proj.codings)} codings, "
          f"{len(proj.codes_by_guid)} codes total, {len(proj.sets)} sets",
          file=sys.stderr)

    # Slugs (from the source name, so labels never change page URLs)
    assign_unique_slugs(proj.sources, lambda s: s.name)
    labels = cfg.get("source_labels") or {}
    unknown = set(labels) - {s.name for s in proj.sources}
    if unknown:
        print(f"[warn] source_labels names no such source: {sorted(unknown)}", file=sys.stderr)
    for src in proj.sources:
        src.label = labels.get(src.name, src.name)

    # Optional cohorts (a cohort filter on the pages and the Cohorts page)
    load_cohorts(proj, cfg, cohorts_path)
    if COHORTS:
        print("[info] cohorts: " + ", ".join(f"{c.key} {c.n}" for c in COHORTS), file=sys.stderr)

    # Counts first; then pick which codes get their own page.
    # A code gets a page if it's codable AND (it's a leaf OR it has direct codings).
    compute_counts(proj)
    page_codes: List[Code] = [
        c for c in proj.codes_by_guid.values()
        if c.is_codable and (not c.children or c.direct_count > 0)
    ]
    assign_unique_slugs(page_codes, lambda c: c.name)

    # Optional search page; the nav link is emitted only when on.
    global SEARCH_ENABLED
    search_cfg = cfg.get("search") or {}
    SEARCH_ENABLED = bool(search_cfg.get("enabled"))

    global SETTINGS_ENABLED
    auth_cfg = cfg.get("auth") or {}
    SETTINGS_ENABLED = bool(auth_cfg.get("enabled") and auth_cfg.get("password_change_user"))

    # Palette
    palette = cfg.get("palette") or DEFAULT_PALETTE
    assign_palette(proj, palette)

    # Indices
    codings_by_source: Dict[str, List[Coding]] = defaultdict(list)
    codings_by_code: Dict[str, List[Coding]] = defaultdict(list)
    for c in proj.codings:
        codings_by_source[c.source_guid].append(c)
        codings_by_code[c.code_guid].append(c)
    sources_by_guid = {s.guid: s for s in proj.sources}

    # Output layout
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(os.path.join(output_dir, "sources"), exist_ok=True)
    os.makedirs(os.path.join(output_dir, "codes"), exist_ok=True)
    os.makedirs(os.path.join(output_dir, "assets"), exist_ok=True)

    skill_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    css_src = os.path.join(skill_dir, "assets", "style.css")
    css_dst = os.path.join(output_dir, "assets", "style.css")
    if os.path.isfile(css_src):
        shutil.copyfile(css_src, css_dst)
        if cfg.get("custom_css"):  # site-specific overrides, re-applied on every build
            with open(css_dst, "a", encoding="utf-8") as f:
                f.write("\n/* custom_css from site.json */\n" + cfg["custom_css"].rstrip() + "\n")
    else:
        print(f"[warn] bundled style.css not found at {css_src}; skipping CSS copy",
              file=sys.stderr)
    cohort_js = os.path.join(output_dir, "assets", "cohort.js")
    if COHORTS:
        shutil.copyfile(os.path.join(skill_dir, "assets", "cohort.js"), cohort_js)

    # Optional auth bundle
    auth = cfg.get("auth") or {}
    if auth.get("enabled"):
        emit_auth_bundle(skill_dir, output_dir, auth)

    # Render all pages
    with open(os.path.join(output_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(render_index(proj, cfg))
    with open(os.path.join(output_dir, "about.html"), "w", encoding="utf-8") as f:
        f.write(render_about(proj, cfg))
    with open(os.path.join(output_dir, "corpus.html"), "w", encoding="utf-8") as f:
        f.write(render_corpus(proj, cfg, codings_by_source))
    with open(os.path.join(output_dir, "codebook.html"), "w", encoding="utf-8") as f:
        f.write(render_codebook(proj, cfg))

    for src in proj.sources:
        path = os.path.join(output_dir, "sources", f"{src.slug}.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(render_source_page(proj, src, cfg, codings_by_source))

    for code in page_codes:
        path = os.path.join(output_dir, "codes", f"{code.slug}.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(render_code_page(proj, code, cfg, codings_by_code, sources_by_guid))

    cohorts_html = os.path.join(output_dir, "cohorts.html")
    if COHORTS:
        with open(cohorts_html, "w", encoding="utf-8") as f:
            f.write(render_cohorts_page(proj, cfg, codings_by_code, sources_by_guid))
    else:                                # left by an earlier build that had cohorts
        for stale_path in (cohorts_html, cohort_js):
            if os.path.exists(stale_path):
                os.remove(stale_path)

    if SETTINGS_ENABLED:
        with open(os.path.join(output_dir, "settings.html"), "w", encoding="utf-8") as f:
            f.write(render_settings_shell(proj, cfg))

    if search_cfg.get("enabled"):
        prof = search_profile(proj, cfg, local=local)
        emit_search_payload(proj, output_dir, skill_dir, prof)
        with open(os.path.join(output_dir, "search.html"), "w", encoding="utf-8") as f:
            f.write(render_search_page(proj, cfg, prof))

    if local:
        print(f"[ok] wrote local site to {output_dir}: open index.html in a browser "
              f"(no web server needed)", file=sys.stderr)
    else:
        print(f"[ok] wrote site to {output_dir}", file=sys.stderr)


# =========================================================================
# Search page (optional; cfg["search"]["enabled"]): PDFSearch-style queries
# run in the browser by assets/search/engine.js and ui.js
# =========================================================================

def emit_search_payload(project: "Project", output_dir: str, skill_dir: str,
                        prof: dict) -> dict:
    """Write the search data and the shared search scripts into <site>/search/.

    corpus.txt holds every source's text, joined by newlines; manifest.json
    gives each source's name (n), slug (s), offset (o) and length (l), plus an
    optional display label and the researchers named in full in it (r).
    text/plain is deliberate: mod_deflate compresses text/plain but not
    application/json, so the blob ships gzipped without extra work.
    """
    search_dir = os.path.join(output_dir, "search")
    os.makedirs(search_dir, exist_ok=True)

    docs = []
    parts = []
    offset = 0
    for src in project.sources:
        text = src.raw_text or ""
        d = {"n": src.name, "s": src.slug, "o": offset, "l": len(text)}
        label = prof["labels"].get(src.name, "")
        if label:
            d["label"] = label
        researchers = prof["researchers"](src.name)
        if researchers:
            d["r"] = researchers
        if COHORTS and src.cohort:
            d["c"] = src.cohort
        docs.append(d)
        parts.append(text)
        offset += len(text) + 1          # +1 for the \n join below
    blob = "\n".join(parts)

    if prof.get("local"):
        # One script instead of two fetched files: a page opened from disk may not fetch().
        with open(os.path.join(search_dir, "corpus.js"), "w", encoding="utf-8") as f:
            f.write("window.SEARCH_DATA = ")
            json.dump({"manifest": {"docs": docs}, "text": blob}, f, ensure_ascii=False,
                      separators=(",", ":"))
            f.write(";\n")
        stale = ("corpus.txt", "manifest.json")
    else:
        with open(os.path.join(search_dir, "corpus.txt"), "w", encoding="utf-8") as f:
            f.write(blob)
        with open(os.path.join(search_dir, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump({"docs": docs}, f, ensure_ascii=False, separators=(",", ":"))
        stale = ("corpus.js",)
    for name in stale:   # left by a build for the other target
        if os.path.exists(os.path.join(search_dir, name)):
            os.remove(os.path.join(search_dir, name))
    for name in SEARCH_ASSETS:
        shutil.copyfile(os.path.join(skill_dir, "assets", "search", name),
                        os.path.join(search_dir, name))

    print("[info] search payload: %d docs, %s chars (%s mode)"
          % (len(docs), f"{len(blob):,}", prof["kind"]), file=sys.stderr)
    return {"docs": len(docs), "chars": len(blob)}


# Shared by every site; copied from assets/search/ on each build.
SEARCH_ASSETS = ("engine.js", "ui.js", "search.css")

# Must agree with TURN_RE in assets/search/engine.js.
_TURN_RX = re.compile(r"^\[(\d\d:\d\d:\d\d(?:\.\d+)?)\]\s*([^\n]{1,160}?):\s", re.M)
_RESEARCHER_RX = re.compile(r"^\[?researcher\b", re.I)
_NAME_YEAR_RX = re.compile(r"(?:^|\D)((?:19|20)\d\d)(?!\d)")
_NAME_DATE_RX = re.compile(r"\d{4}\d{2}\d{2}")
_WORD_RX = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")

# Function words and conversational filler, kept out of the example queries.
_EXAMPLE_STOP = set("""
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
yet you your yours yourself yourselves also et al eg ie pp vol doi http https www org com
""".split())


def _plural(word: str) -> str:
    if word.endswith("y") and word[-2:-1] not in "aeiou":
        return word[:-1] + "ies"
    return word + ("es" if word.endswith(("s", "x", "ch", "sh")) else "s")


def _example_terms(project: "Project", kind: str, override: dict) -> dict:
    """Pick corpus words for the example queries: frequent content words found
    in many sources, a frequent two-word phrase, and a stem with several forms."""
    freq: Counter = Counter()
    docfreq: Counter = Counter()
    bigrams: Counter = Counter()
    for src in project.sources:
        text = src.raw_text or ""
        if kind == "transcript":
            text = _TURN_RX.sub("", text)
        seen = set()
        prev = None
        for m in _WORD_RX.finditer(text):
            w = m.group(0).lower().replace("’", "'")
            if len(w) < 4 or w in _EXAMPLE_STOP or "'" in w:
                prev = None
                continue
            freq[w] += 1
            seen.add(w)
            if prev and text[prev[1]:m.start()].strip() == "":
                bigrams[(prev[0], w)] += 1
            prev = (w, m.end())
        docfreq.update(seen)
    n_docs = max(1, len(project.sources))
    min_docs = 2 if n_docs >= 3 else 1
    ranked = [w for w, _ in sorted(freq.items(), key=lambda kv: (-min(docfreq[kv[0]], n_docs), -kv[1], kv[0]))
              if docfreq[w] >= min_docs]
    words: List[str] = []
    for w in ranked + ["research", "practice", "school", "community"]:
        if not any(w[:5] == v[:5] for v in words):   # skip near-duplicates: school/schools
            words.append(w)
        if len(words) == 4:
            break
    phrase = next((" ".join(b) for b, c in bigrams.most_common(50)
                   if c >= 2 and b[0] != b[1]), " ".join(words[:2]))
    # Prefix: best a whole word with longer forms (leader* -> leaders, leadership),
    # else a word's first letters.
    prefix, forms = words[0][:4], [words[0]]
    found = False
    for cut in (lambda w: w, lambda w: w[:5] if len(w) >= 7 else w[:4]):
        for w in ranked[:60]:
            p = cut(w)
            fs = sorted((v for v in freq if v.startswith(p) and freq[v] >= 2), key=lambda v: (len(v), -freq[v]))
            if len(fs) >= 3:
                prefix, forms, found = p, fs[:3], True
                break
        if found:
            break
    terms = {"a": words[0], "b": words[1], "c": words[2], "d": words[3],
             "phrase": phrase, "prefix": prefix, "forms": forms}
    terms.update({k: v for k, v in (override or {}).items() if v})
    if isinstance(terms["forms"], str):
        terms["forms"] = [s.strip() for s in terms["forms"].split(",") if s.strip()]
    return terms


def search_profile(project: "Project", cfg: dict, local: bool = False) -> dict:
    """Everything about the corpus that shapes the search page and manifest."""
    scfg = cfg.get("search") or {}
    names = {s.name for s in project.sources}

    kind = scfg.get("kind", "auto")
    if kind not in ("transcript", "paper"):
        with_text = [s for s in project.sources if (s.raw_text or "").strip()]
        turned = sum(1 for s in with_text if len(_TURN_RX.findall(s.raw_text)) >= 3)
        kind = "transcript" if with_text and turned * 2 >= len(with_text) else "paper"

    labels = dict(scfg.get("labels") or {})
    if kind == "paper":   # papers fall back on source_labels; transcripts on their speakers
        for s in project.sources:
            if s.label and s.label != s.name:
                labels.setdefault(s.name, s.label)
    for n in labels:
        if n not in names:
            print(f"[warn] search.labels names an unknown source: {n!r}", file=sys.stderr)

    rcfg = scfg.get("researchers") or []
    if isinstance(rcfg, dict):
        for n in rcfg:
            if n not in names:
                print(f"[warn] search.researchers names an unknown source: {n!r}", file=sys.stderr)
        researchers = lambda n: list(rcfg.get(n) or [])
    else:
        researchers = lambda n: list(rcfg)

    has_researchers = kind == "transcript" and any(
        _RESEARCHER_RX.match(label.strip()) or label.strip() in researchers(s.name)
        for s in project.sources for _, label in _TURN_RX.findall(s.raw_text or ""))
    years = [int(m[-1]) for m in (_NAME_YEAR_RX.findall(s.name) for s in project.sources) if m]
    noun = scfg.get("doc_noun") or ["source", "sources"]
    if isinstance(noun, str):
        noun = [noun, _plural(noun)]

    return {
        "kind": kind,
        "doc": noun[0], "docs": noun[1],
        "labels": labels,
        "researchers": researchers,
        "has_researchers": has_researchers,
        "has_dates": any(_NAME_DATE_RX.search(s.name) for s in project.sources),
        "years": (min(years), max(years)) if len(years) * 2 >= len(project.sources) else None,
        "terms": _example_terms(project, kind, scfg.get("example_terms")),
        "mb": sum(len((s.raw_text or "").encode("utf-8")) for s in project.sources) / 1e6,
        "local": local,
    }


def _qhref(q: str) -> str:
    from urllib.parse import quote_plus
    return "?q=" + quote_plus(q, safe="()*")


def render_search_page(project: "Project", cfg: dict, prof: dict) -> str:
    scfg = cfg.get("search") or {}
    site_title = cfg.get("site_title", project.name)
    site_short = cfg.get("site_short_title", project.name)
    paper = prof["kind"] == "paper"
    doc, docs = esc(prof["doc"]), esc(prof["docs"])
    unit, units = ("paragraph", "paragraphs") if paper else ("speaker turn", "speaker turns")
    t = {k: (esc(v) if isinstance(v, str) else v) for k, v in prof["terms"].items()}
    a, b, c, d, phrase, prefix = t["a"], t["b"], t["c"], t["d"], t["phrase"], t["prefix"]
    raw = prof["terms"]

    page = page_open(title="Search", site_title=site_title, site_short=site_short,
                     n_sources=len(project.sources), depth=0)
    page = page.replace('<link rel="stylesheet" href="assets/style.css">',
                        '<link rel="stylesheet" href="assets/style.css">\n'
                        '<link rel="stylesheet" href="search/search.css">', 1)
    page = page.replace("<body>", '<body class="sx-page%s">' % (" paper" if paper else ""), 1)
    page = page.replace("<main>\n", '<main class="sx">\n', 1)
    out = [page]

    lede = scfg.get("lede") or (
        "Words, &ldquo;phrases&rdquo;, AND / OR / NOT, prefix<code>*</code> and proximity across all "
        f"{len(project.sources)} {docs}.\nClick a hit to read it in context; <strong>open in {doc}</strong> "
        "jumps to the place in the full source page.")
    out.append(f'<h1>Search</h1>\n<p class="lede">{lede}</p>\n')

    # ---- form
    filters = [
        '    <label title="Stemming matches word forms (lead, leads, leading); Exact matches only the words as typed">matching\n'
        '      <select id="m"><option value="stem">Stemming</option><option value="exact">Exact</option></select>\n'
        '      <button type="button" class="info small" data-dlg="stemming" title="About stemming" aria-label="About stemming">i</button></label>',
        f'    <label title="Whether all the terms must fall in the same {unit}, or anywhere in the same {doc}">terms in one\n'
        f'      <select id="sc"><option value="turn">{unit}</option><option value="doc">{doc}</option></select>\n'
        f'      <button type="button" class="info small" data-dlg="scopeinfo" title="About {units} and {docs}" aria-label="About {units} and {docs}">i</button></label>',
    ]
    if prof["has_researchers"]:
        filters.append(
            '    <label title="Search what the participants said, what the researchers said, or both">speakers\n'
            '      <select id="sp"><option value="all">everyone</option><option value="p">participants only</option><option value="r">researchers only</option></select>\n'
            '      <button type="button" class="info small" data-dlg="speakerinfo" title="About the speaker filter" aria-label="About the speaker filter">i</button></label>')
    if paper:
        filters.append(
            f'    <label title="Only {docs} whose file name contains this text (case does not matter)">filename contains\n'
            '      <input type="text" id="fn" size="12" spellcheck="false">\n'
            '      <button type="button" class="info small" data-dlg="filenameinfo" title="About the filename filter" aria-label="About the filename filter">i</button></label>')
        if prof["years"]:
            filters.append(
                '    <label title="Year from the four digits in the file name; either end may be left empty">year\n'
                '      <input class="narrow" type="text" id="yf" inputmode="numeric" maxlength="4" size="4" placeholder="from" aria-label="Year from"> –\n'
                '      <input class="narrow" type="text" id="yt" inputmode="numeric" maxlength="4" size="4" placeholder="to" aria-label="Year to">\n'
                '      <button type="button" class="info small" data-dlg="yearinfo" title="About the year filter" aria-label="About the year filter">i</button></label>')
    else:
        filters.append(f'    <label title="Search one {doc} only">{doc} <select id="doc"><option value="">all</option></select></label>')
    if COHORTS:
        opts = "".join(
            f'<option value="{esc(c.key)}"{"" if c.n else " disabled"}>{esc(c.label)} ({c.n})</option>' for c in COHORTS)
        filters.append(f'    <label title="Search the {docs} of one cohort only">cohort\n'
                       f'      <select id="co"><option value="">all</option>{opts}</select></label>')
    sorts = ['<option value="rel">most hits</option>']
    if paper and prof["years"]:
        sorts += ['<option value="year">year (newest first)</option>', '<option value="year_asc">year (oldest first)</option>']
    elif not paper and prof["has_dates"]:
        sorts += ['<option value="date">date (newest first)</option>', '<option value="date_asc">date (oldest first)</option>']
    sorts.append('<option value="name">file name</option>')
    filters.append(f'    <label title="Order of the {docs} in the results">sort by\n      <select id="sort">{"".join(sorts)}</select></label>')

    status = ("Loading the corpus (about %d MB; a few seconds on a slow connection)…" % round(prof["mb"])
              if prof["mb"] >= 3 and not prof["local"] else "Loading the corpus…")
    out.append(f'''
<form id="sf" class="sx-form" autocomplete="off">
  <div class="qrow">
    <input class="q" id="q" type="text" spellcheck="false" autofocus aria-label="Query"
      title="Words, &quot;phrases&quot;, AND / OR / NOT, prefix*, and proximity: {a} w/5 {b} (either order) or {a} pre/5 {b} (in that order). Press Enter to search; the i button has the full syntax.">
    <button type="button" class="info" data-dlg="syntax" title="Query syntax" aria-label="Query syntax">i</button>
    <button type="submit" class="go" id="go" disabled>Search</button>
  </div>
  <div class="filters">
{chr(10).join(filters)}
    <span class="tools">
      <select id="recent" title="Your last 10 searches (kept in this browser)" aria-label="Recent searches"><option value="">recent searches…</option></select>
      <a href="search.html" id="clear" title="Clear the query, filters and results">Clear</a>
    </span>
  </div>
</form>

<div id="status" class="sx-status">{status}</div>
<div id="err" class="sx-err" hidden></div>
''')

    # ---- examples
    q = {
        "w": f"{raw['a']} w/5 {raw['b']}",
        "pre": f"{raw['a']} pre/5 {raw['b']}",
        "phrase": f'"{raw["phrase"]}"',
        "group": f"({raw['c']} OR {raw['d']}) w/10 {raw['a']}",
        "prefix": f"{raw['prefix']}*",
        "not": f"{raw['a']} NOT {raw['b']}",
    }
    chips = [("w", "within 5 words, either order"), ("pre", "in that order"), ("phrase", "exact phrase"),
             ("group", "groups as operands"), ("prefix", "prefix wildcard"), ("not", "exclude a term")]
    pairs = [(q[k], note) for k, note in chips]
    if scfg.get("examples"):   # [[query, note], ...] replaces the generated list
        pairs = [(e[0], e[1] if len(e) > 1 else "") for e in scfg["examples"]]
    chip_html = "\n".join(f'    <a href="{esc(_qhref(qq))}"><code>{esc(qq)}</code> {note}</a>' for qq, note in pairs)
    forms = ", ".join(esc(f) for f in raw["forms"])
    out.append(f'''
<section class="start" id="start" aria-label="Getting started" hidden>
  <h2>Query examples</h2>
  <div class="chips">
{chip_html}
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
      <button type="button" class="ctl" id="pane-wider" title="Show more of the {"text" if paper else "conversation"} around the hit">wider context</button>
      <a id="pane-open" href="#" target="_blank" rel="noopener" title="Open the full {doc} at this {unit}, in a new tab">open in {doc} ↗</a>
      <button type="button" class="close" id="pane-close" aria-label="Close the pane" title="Close">×</button>
    </div>
    <div class="pane-body" id="pane-body"></div>
  </aside>
</div>
''')

    # ---- help dialogs
    def dlg(id_, head, body):
        return (f'\n<dialog id="{id_}" class="syntax"><div class="box">\n'
                f'  <div class="syntax-head"><strong>{head}</strong><button type="button" class="close" aria-label="Close">×</button></div>\n'
                f'{body}\n</div></dialog>\n')

    speakers_note = "" if paper else (
        " Timestamps and speaker names are not searched" + ("; use the <strong>speakers</strong> filter instead." if prof["has_researchers"] else "."))
    out.append(dlg("syntax", "Query syntax at a glance", f'''  <table>
    <tr><td><code>{a} {b}</code></td><td>both words in the same {unit} (implicit AND)</td></tr>
    <tr><td><code>{a} w/5 {b}</code></td><td>at most 5 words between them, either order</td></tr>
    <tr><td><code>{a} pre/5 {b}</code></td><td>&ldquo;{a}&rdquo; followed by &ldquo;{b}&rdquo;, at most 5 words between</td></tr>
    <tr><td><code>"{phrase}"</code></td><td>exact phrase</td></tr>
    <tr><td><code>({c} OR {d}) w/10 "{phrase}"</code></td><td>groups and phrases as proximity operands</td></tr>
    <tr><td><code>{prefix}*</code></td><td>prefix wildcard: {forms}</td></tr>
    <tr><td><code>{a} NOT {b}</code></td><td>exclude {units} containing the second term</td></tr>
    <tr><td><code>a OR b AND c</code></td><td>precedence: proximity, then NOT, then AND, then OR; use parentheses</td></tr>
  </table>
  <p>Operators are case-insensitive, so a lower-case <code>and</code>, <code>or</code> or <code>not</code> is read as an operator; to search for the word itself put it in a phrase: <code>"and"</code>. With stemming on, <code>{a}</code> also finds {esc(_plural(raw["a"]))}; a hyphenated word such as <code>well-being</code> is searched as the phrase &ldquo;well being&rdquo;. Proximity never reaches across two {units}, nor across two {docs}.{speakers_note}</p>'''))

    out.append(dlg("stemming", "Stemming or Exact", '''  <p><strong>Stemming</strong> (the default) reduces every word to its stem (Porter's algorithm) before matching, so a search for one form finds the others:</p>
  <table>
    <tr><td><code>connect</code></td><td>connects, connected, connecting, connection</td></tr>
    <tr><td><code>care</code></td><td>cares, cared, caring</td></tr>
    <tr><td><code>relationship</code></td><td>relationships</td></tr>
    <tr><td><code>"young person"</code></td><td>also <em>young persons</em>: stemming applies inside phrases and proximity operands too</td></tr>
  </table>
  <p><strong>Exact</strong> matches only the form you type: <code>leader</code> finds <em>leader</em> and nothing else. Use it when the inflection matters, when stemming casts too wide a net (<em>general</em> and <em>generally</em> share a stem), or for names. Both modes ignore case and accents. A wildcard (<code>lead*</code>) matches the word as written in either mode, so it is the way to catch <em>leadership</em> as well as <em>leader</em>.</p>'''))

    if paper:
        unit_def = ("a block of text between blank lines in the source. Paragraphs follow the text as extracted, "
                    "so a heading, a caption or a reference-list entry is a paragraph of its own")
    else:
        unit_def = "one person speaking, from one timestamp to the next"
    out.append(dlg("scopeinfo", f"Terms in one {unit}, or in one {doc}", f'''  <p>By default all the terms of a query must fall in one <strong>{unit}</strong>: {unit_def}. That keeps <code>{a} AND {b}</code> to passages in which the two ideas actually meet.</p>
  <p><strong>{doc.capitalize()}</strong> lets the terms fall anywhere in the same {doc}, so <code>{a} AND {b}</code> lists every {doc} that mentions both, with every {unit} that has either. <code>NOT</code> then excludes whole {docs}. Proximity and phrases still work word by word, and may now run on from one {unit} into the next.</p>'''))

    if prof["has_researchers"]:
        named = sorted({n for s in project.sources for n in prof["researchers"](s.name)})
        named_txt = (", and the turns of " + ", ".join(esc(n) for n in named[:-1])
                     + (" and " if len(named) > 1 else "") + esc(named[-1])) if named else ""
        extra = scfg.get("speaker_note") or ""
        out.append(dlg("speakerinfo", "Speakers", f'''  <p>Each turn carries its speaker's label from the transcript. <strong>Researchers</strong> are the turns labelled <em>[Researcher 1]</em>, <em>[Researcher 2]</em> and so on{named_txt}; <strong>participants</strong> are every other turn, including text with no speaker labels.{(" " + extra) if extra else ""}</p>
  <p>The filter is applied before the query, so with <em>participants only</em> a <code>NOT</code> looks only at what participants said, and proximity skips over the researchers' turns rather than matching into them.</p>'''))

    if paper:
        out.append(dlg("filenameinfo", "Filename contains", f'''  <p>Restricts the search to {docs} whose file name contains the text, case-insensitively. With files named after their author and year, this is the author filter. It matches anywhere in the name, so <code>Smith</code> also finds <em>Goldsmith</em>.</p>'''))
        if prof["years"]:
            y0, y1 = prof["years"]
            out.append(dlg("yearinfo", "Year from – to", f'''  <p>Restricts the search to {docs} within the range, inclusive. The year is the four-digit year in the file name ({y0} to {y1} in this corpus).</p>
  <table>
    <tr><td><code>2015</code> – <code>2020</code></td><td>2015 to 2020</td></tr>
    <tr><td><code>2020</code> – <em>(empty)</em></td><td>2020 onwards</td></tr>
    <tr><td><em>(empty)</em> – <code>1999</code></td><td>up to 1999</td></tr>
  </table>'''))

    out.append(dlg("withininfo", "Search within these results", f'''  <p>Runs a new query over <em>only the {docs} in the current results</em>. A {doc} qualifies if it matched the earlier query anywhere, so the two queries need not land in the same {unit}. That is the difference from adding <code>AND</code> to the query, which demands both in one {unit}.</p>
  <p>Refinements chain; the trail above the summary shows the steps and <strong>× back out</strong> returns to the previous set. Editing the main query and searching again keeps the restriction; <strong>Clear</strong> drops it. Export CSV respects it.</p>'''))

    site_js = json.dumps({"kind": prof["kind"], "title": f"Search — {site_short}",
                          "doc": prof["doc"], "docs": prof["docs"],
                          "cohorts": [{"k": c.key, "label": c.label, "short": c.short, "n": c.n} for c in COHORTS],
                          "recentKey": (slugify(site_short).lower() or "site") + ".search.recent"},
                         ensure_ascii=False).replace("</", "<\\/")
    closing = page_close(site_title)
    scripts = (f'\n<script>\nwindow.SEARCH_SITE = {site_js};\n</script>\n'
               + ('<script src="search/corpus.js"></script>\n' if prof["local"] else '')
               + '<script src="search/engine.js"></script>\n<script src="search/ui.js"></script>\n')
    out.append(closing.replace("</body>", scripts + "</body>", 1))
    return "".join(out)


# The gate fills <!--SETTINGS--> at request time with the account details and
# the password form; the built file holds no user data.
SETTINGS_STYLE = r"""
<style>
.st-card{background:var(--panel);border:1px solid var(--border);border-radius:8px;padding:4px 20px 18px;margin:20px 0;max-width:640px}
.st-card h2{margin-top:18px}
.st-dl{display:grid;grid-template-columns:max-content 1fr;gap:6px 18px;margin:12px 0;font-size:15px}
.st-dl dt{color:var(--muted)}
.st-dl dd{margin:0}
.st-form{display:grid;gap:6px;max-width:380px;margin:14px 0 6px}
.st-form label{font-size:13px;color:var(--muted);margin-top:6px}
.st-form input[type=password],.st-form input[type=text]{padding:8px 10px;border:1.5px solid var(--border);border-radius:6px;font-size:15px}
.st-form input:focus{outline:none;border-color:var(--link)}
.st-form .st-check{display:flex;gap:6px;align-items:center;font-size:14px;color:var(--fg)}
.st-btn{margin-top:10px;padding:9px 16px;background:#4a80d9;color:#fff;border:none;border-radius:6px;font-size:15px;cursor:pointer;justify-self:start}
.st-btn:hover{background:#3568c0}
.st-btn-quiet{background:#fff;color:var(--fg);border:1px solid var(--border)}
.st-btn-quiet:hover{background:var(--panel)}
.st-inline{margin:6px 0 4px}
.st-tips{font-size:14px;color:var(--muted);padding-left:20px}
.st-tips li{margin:4px 0}
.st-flash{max-width:640px;padding:10px 14px;border-radius:6px;margin:16px 0;font-size:15px}
.st-ok{background:#eaf7ee;border:1px solid #b7e1c1;color:#1d5e2f}
.st-err{background:#fef0f0;border:1px solid #f5c6c6;color:#c0392b}
@media (max-width:640px){.st-dl{grid-template-columns:1fr}.st-dl dd{margin-bottom:6px}}
</style>
"""

SETTINGS_SCRIPT = r"""
<script>
(function () {
  var box = document.getElementById("st-show");
  if (!box) return;
  box.addEventListener("change", function () {
    ["st-cur", "st-new", "st-conf"].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) el.type = box.checked ? "text" : "password";
    });
  });
})();
</script>
"""


def render_settings_shell(project: "Project", cfg: dict) -> str:
    site_title = cfg.get("site_title", project.name)
    site_short = cfg.get("site_short_title", project.name)
    parts = [page_open(
        title="Settings",
        site_title=site_title,
        site_short=site_short,
        n_sources=len(project.sources),
        depth=0,
    )]
    parts.append(SETTINGS_STYLE)
    parts.append("<h1>Settings</h1>\n")
    parts.append("<!--SETTINGS-->\n")
    parts.append(SETTINGS_SCRIPT)
    parts.append(page_close(site_title))
    return "".join(parts)


ADMIN_USERNAME = "adam.taylor@unimelb.edu.au"
BCRYPT_COST = 12
_BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")


def admin_file_path() -> str:
    """Where the reserve administrator's hash lives: outside the skill and every site."""
    return os.environ.get("QDPX_ADMIN_FILE") or os.path.expanduser(
        "~/.config/qdpx-to-website/admin.json")


def bcrypt_hash(password: str) -> str:
    """bcrypt (cost 12) of the exact password, case preserved, with PHP's $2y$ prefix."""
    try:
        import bcrypt  # type: ignore
    except ImportError:
        raise SystemExit("The Python 'bcrypt' package is required: "
                         "pip install bcrypt --break-system-packages")
    raw = password.encode("utf-8")
    if len(raw) > 72:
        print("[warn] password is longer than 72 bytes; bcrypt ignores the excess",
              file=sys.stderr)
    h = bcrypt.hashpw(raw, bcrypt.gensalt(BCRYPT_COST)).decode("ascii")
    return "$2y$" + h[4:]


def _write_private(path: str, data: str, mode: int, group: Optional[str] = None) -> None:
    """Write `data` atomically so the file never exists with looser permissions."""
    tmp = f"{path}.tmp{os.getpid()}"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        if group:
            import grp
            os.chown(tmp, -1, grp.getgrnam(group).gr_gid)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def set_admin_password() -> None:
    """Prompt (hidden, twice) for the reserve administrator password and store its hash."""
    import getpass
    pw = getpass.getpass(f"Password for reserve administrator {ADMIN_USERNAME}: ")
    if not pw:
        raise SystemExit("Empty password; nothing written.")
    if getpass.getpass("Repeat password: ") != pw:
        raise SystemExit("Passwords did not match; nothing written.")
    path = admin_file_path()
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, mode=0o700, exist_ok=True)
    _write_private(path, json.dumps({"username": ADMIN_USERNAME, "hash": bcrypt_hash(pw)},
                                    indent=2) + "\n", 0o600)
    print(f"[ok] reserve administrator hash written to {path} (mode 0600)", file=sys.stderr)


def load_admin() -> Optional[Tuple[str, str]]:
    path = admin_file_path()
    if not os.path.isfile(path):
        print(f"[warn] no reserve administrator added: {path} does not exist. "
              f"Run build_site.py --set-admin-password to create it.", file=sys.stderr)
        return None
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    user = str(data.get("username") or ADMIN_USERNAME).strip().lower()
    h = str(data.get("hash") or "")
    if not h.startswith(_BCRYPT_PREFIXES):
        print(f"[warn] no reserve administrator added: {path} has no valid bcrypt hash",
              file=sys.stderr)
        return None
    return user, h


def _php_str(s: str) -> str:
    """Escape for the inside of a PHP single-quoted string."""
    return s.replace("\\", "\\\\").replace("'", "\\'")


def _resolve_users(auth: dict) -> Dict[str, str]:
    """site.json users (plaintext hashed here, hashes passed through) plus the admin."""
    users: Dict[str, str] = {}
    for u in auth.get("users") or []:
        if not (isinstance(u, (list, tuple)) and len(u) == 2):
            print(f"[warn] auth.users: ignoring malformed entry (expected [username, password])",
                  file=sys.stderr)
            continue
        name = str(u[0]).strip().lower()
        secret = str(u[1])
        if any(ord(ch) < 32 for ch in name) or not name:
            print(f"[warn] auth.users: ignoring invalid username {name!r}", file=sys.stderr)
            continue
        if secret.startswith(_BCRYPT_PREFIXES):
            users[name] = secret
        else:
            print(f"[warn] auth.users: plaintext password for {name!r} hashed at build time. "
                  f"Store a pre-computed hash in site.json instead "
                  f"(scripts/hash_password.py).", file=sys.stderr)
            users[name] = bcrypt_hash(secret)
    admin = load_admin()
    if admin:
        users[admin[0]] = admin[1]  # the admin.json hash wins over a same-named site user
    return users


def emit_auth_bundle(skill_dir: str, output_dir: str, auth: dict) -> None:
    """Emit gate.php, .htaccess, auth/users.php and auth/ratelimit/."""
    rewrite_base = auth.get("rewrite_base") or "/"
    if not rewrite_base.endswith("/"):
        rewrite_base += "/"
    session_hours = auth.get("session_hours", 8)
    if not isinstance(session_hours, (int, float)) or session_hours <= 0:
        raise SystemExit("auth.session_hours must be a positive number")
    trust_proxy = bool(auth.get("trust_proxy", False))
    users_file = auth.get("users_file") or ""
    state_dir = auth.get("state_dir") or ""
    for key, val in (("users_file", users_file), ("state_dir", state_dir)):
        if val and not os.path.isabs(val):
            raise SystemExit(f"auth.{key} must be an absolute path")
    # TLS-terminating gateways that send no X-Forwarded-* headers: requests from
    # these addresses are HTTPS on the outside, and their IP is shared by all visitors.
    https_proxies = [str(x).strip() for x in auth.get("https_proxies") or []]
    for cidr in https_proxies:
        try:
            ipaddress.ip_network(cidr, strict=False)
        except ValueError:
            raise SystemExit(f"auth.https_proxies: invalid address or CIDR {cidr!r}")
    public_url = (auth.get("public_url") or "").rstrip("/")
    if public_url and not public_url.startswith("https://"):
        raise SystemExit("auth.public_url must start with https://")
    if public_url:
        # REQUEST_URI already carries the path, so only the origin is used.
        public_origin = "https://" + public_url[len("https://"):].split("/", 1)[0]
    else:
        public_origin = "https://%{HTTP_HOST}"
    https_expr = " || ".join(
        ["%{HTTPS} == 'on'", "%{HTTP:X-Forwarded-Proto} == 'https'"]
        + [f"-R '{c}'" for c in https_proxies])

    password_change_user = str(auth.get("password_change_user") or "").strip().lower()
    if password_change_user == ADMIN_USERNAME:
        raise SystemExit("auth.password_change_user cannot be the reserve administrator")
    site_users = {str(u[0]).strip().lower() for u in auth.get("users") or []
                  if isinstance(u, (list, tuple)) and len(u) == 2}
    if password_change_user and "users" in auth and password_change_user not in site_users:
        print(f"[warn] auth.password_change_user {password_change_user!r} is not in auth.users; "
              f"the Settings page will refuse password changes", file=sys.stderr)
    admin_contact = ADMIN_USERNAME if os.path.isfile(admin_file_path()) else ""

    # When PHP runs as another user (e.g. www-data), give it group access.
    web_group = auth.get("web_group") or None
    file_mode, dir_mode = (0o640, 0o2770) if web_group else (0o600, 0o700)

    assets = os.path.join(skill_dir, "assets")
    with open(os.path.join(assets, "gate.php"), "r", encoding="utf-8") as f:
        php = f.read()
    php = (php.replace("__REWRITE_BASE__", _php_str(rewrite_base))
              .replace("__SESSION_HOURS__", repr(session_hours))
              .replace("__TRUST_PROXY__", "true" if trust_proxy else "false")
              .replace("__USERS_FILE__", _php_str(users_file))
              .replace("__STATE_DIR__", _php_str(state_dir))
              .replace("__PASSWORD_CHANGE_USER__", _php_str(password_change_user))
              .replace("__ADMIN_CONTACT__", _php_str(admin_contact))
              .replace("__HTTPS_PROXIES__",
                       "[" + ", ".join(f"'{_php_str(c)}'" for c in https_proxies) + "]"))
    with open(os.path.join(output_dir, "gate.php"), "w", encoding="utf-8") as f:
        f.write(php)

    with open(os.path.join(assets, "htaccess.template"), "r", encoding="utf-8") as f:
        ht = f.read()
    with open(os.path.join(output_dir, ".htaccess"), "w", encoding="utf-8") as f:
        f.write(ht.replace("__REWRITE_BASE__", rewrite_base)
                  .replace("__HTTPS_EXPR__", https_expr)
                  .replace("__PUBLIC_ORIGIN__", public_origin))

    out_auth = os.path.join(output_dir, "auth")
    os.makedirs(out_auth, exist_ok=True)
    shutil.copyfile(os.path.join(assets, "htaccess-auth.template"),
                    os.path.join(out_auth, ".htaccess"))

    users_path = users_file or os.path.join(out_auth, "users.php")
    state_path = state_dir or os.path.join(out_auth, "ratelimit")

    # Never touch existing rate-limit state.
    if not os.path.isdir(state_path):
        os.makedirs(state_path, exist_ok=True)
        if web_group:
            import grp
            os.chown(state_path, -1, grp.getgrnam(web_group).gr_gid)
        os.chmod(state_path, dir_mode)

    if "users" in auth or os.path.isfile(admin_file_path()):
        users = _resolve_users(auth)
        if not users:
            print("[warn] auth enabled but no users resolved: nobody can log in",
                  file=sys.stderr)
        body = "".join(f"    '{_php_str(u)}' => '{_php_str(h)}',\n"
                       for u, h in sorted(users.items()))
        os.makedirs(os.path.dirname(os.path.abspath(users_path)), exist_ok=True)
        _write_private(users_path,
                       "<?php\n// Generated by qdpx-to-website build_site.py: "
                       "bcrypt hashes only.\nreturn [\n" + body + "];\n",
                       file_mode, web_group)
        print(f"[info] wrote {len(users)} login(s) to {users_path}", file=sys.stderr)
    elif os.path.isfile(users_path):
        print(f"[info] no auth.users and no reserve administrator: kept existing {users_path}",
              file=sys.stderr)
        load_admin()  # prints the missing-admin warning
    else:
        load_admin()
        print(f"[warn] auth enabled but {users_path} does not exist: nobody can log in",
              file=sys.stderr)

    readme = os.path.join(out_auth, "README.txt")
    if users_file or state_dir:
        with open(readme, "w", encoding="utf-8") as f:
            f.write("The live authentication files for this site are kept outside the web root:\n\n"
                    f"  users (bcrypt hashes): {users_path}\n"
                    f"  rate-limit state:      {state_path}\n\n"
                    "gate.php reads them from there; nothing in this directory is used for login.\n")
    elif os.path.isfile(readme):
        os.unlink(readme)


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("qdpx", nargs="?", help="Path to input .qdpx file")
    p.add_argument("output_dir", nargs="?",
                   help="Path to output site directory (created if missing)")
    p.add_argument("--config", help="Path to site.json config (optional)")
    p.add_argument("--cohorts", help="Path to cohorts.json (optional): adds the cohort filters and the "
                                     "Cohorts page. Takes precedence over a \"cohorts\" entry in site.json")
    p.add_argument("--target", choices=("server", "local"), default="server",
                   help="server (default): for the web server, with the password gate if auth is "
                        "enabled. local: a copy to open from disk or localhost, with no password "
                        "gate; refuses to write under a web root.")
    p.add_argument("--set-admin-password", action="store_true",
                   help="Prompt for the reserve administrator password and store its "
                        "bcrypt hash in ~/.config/qdpx-to-website/admin.json "
                        "(or $QDPX_ADMIN_FILE), then exit")
    args = p.parse_args(argv)
    if args.set_admin_password:
        set_admin_password()
        return 0
    if not args.qdpx or not args.output_dir:
        p.error("qdpx and output_dir are required")
    build_site(args.qdpx, args.output_dir, args.config, args.target, args.cohorts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
