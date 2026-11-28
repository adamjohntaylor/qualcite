# Format reference: page-by-page anatomy

This document is the canonical specification of the output site's HTML format. Every page is plain HTML with a single shared stylesheet (`assets/style.css`); there is no JavaScript, no client-side state, no build step beyond running `build_site.py`. The format below was refined by hand for the FBLIE (Faith-Based Leadership in Education) review and is replicated here.

The sections that follow correspond to the six page types: `index.html`, `about.html`, `corpus.html`, `codebook.html`, `sources/<slug>.html`, `codes/<slug>.html`.

---

## 1. Common scaffolding

Every page opens with this scaffold:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{page_title} — {site_short_title}</title>
  <link rel="stylesheet" href="{css_href}">
</head>
<body>
<header class="site-header">
  <a href="{root}index.html" class="site-title">{site_title_html}</a>
  <nav class="site-nav">
    <a href="{root}index.html">Overview</a>
    <a href="{root}corpus.html">Corpus ({n_sources})</a>
    <a href="{root}codebook.html">Codebook</a>
    <a href="{root}search.html">Search</a>       <!-- only with search.enabled -->
    <a href="{root}about.html">About</a>
    <a href="{root}settings.html">Settings</a>   <!-- only with auth.password_change_user -->
  </nav>
</header>
<main>
  …
</main>
<footer class="site-footer">
  <p>{site_title_html} · static HTML</p>
</footer>
</body>
</html>
```

`{root}` is empty for root-level pages and `../` for `sources/*.html` and `codes/*.html`. `{css_href}` is `assets/style.css` or `../assets/style.css` accordingly.

`site_title_html` is the configured `site_title` with HTML escaping applied; numeric character references (`&mdash;`, `&amp;` etc.) survive untouched because Adam writes them literally in the configured title and the renderer un-escapes the bare `&amp;` after passing through `html.escape`.

---

## 2. `index.html` (Overview)

Top-down structure:

1. `<h1>` — the full site title.
2. Optional `<div class="workaround-note">` — the "Why this site exists" panel. Rendered when the configured `intro_blocks` includes a `workaround-note` entry.
3. `<p class="lede">` — short summary sentence.
4. Optional `<h2>Where to start</h2>` block — rendered verbatim from `where_to_start_html`.
5. Optional `<div class="callout-stack">` of `<aside class="callout">` panels — one per `callout` entry in `intro_blocks`. Each callout has an `<h3>` title and an arbitrary number of `<p>` paragraphs.
6. `<h2>Top-level codes at a glance</h2>` followed by a tree of one-row entries linking to the codebook anchor for that top-level code.

The top-level-codes-at-a-glance tree is a single-level `<ul class="tree">` (no nesting). Each `<li>` follows the `code-row` pattern shared with the codebook:

```html
<li><div class="code-row">
  <span class="code-name"><a href="codebook.html#code-{guid}">{name}</a></span>
  <span class="code-count">{n} extracts</span>
</div></li>
```

Counts use a comma thousand-separator (`3,657 extracts`).

---

## 3. `about.html`

Top-down structure:

1. `<h1>About this site</h1>`
2. Optional `<p class="lede">` from `about_lede`.
3. Body HTML, either the configured `about_html` or the default template (which mentions the corpus size, how highlights work, and what is *not* included).

There is no nav crumbs row on the about page (it's a top-level entry in the header nav, not a child of any section).

---

## 4. `corpus.html`

Top-down structure:

1. `<h1>Corpus</h1>`
2. `<p class="lede">{n_sources} sources, grouped by Set. …</p>`
3. One `<section class="set-section">` per Set (in the configured `set_order`), each with:
   - `<h2>{Set name} <span class="badge">{n} sources</span></h2>`
   - `<ul class="source-list">` — a CSS-grid list of source cards.
4. An `Unsorted` section at the end if any source belongs to no Set.

Each source card links to the source page and shows two pieces of metadata:

```html
<li>
  <a href="sources/{slug}.html">{name}</a>
  <span class="source-meta">{n_codings} coded extracts · {n_chars} chars</span>
</li>
```

Sources are sorted alphanumerically by name within each section.

---

## 5. `codebook.html`

Top-down structure:

1. `<h1>Codebook</h1>`
2. `<p class="lede">…</p>`
3. `<ul class='tree'>` — the full code hierarchy.

Each `<li>` is `<li id='code-{guid}'>` so that `index.html` and source-page legends can deep-link with `#code-{guid}`.

Inside, the same `code-row` div pattern as on `index.html`. The `code-name` span is wrapped in `<a href="codes/{slug}.html">…</a>` only for codes that get their own page (codable + leaf, or codable + has direct codings). Pure parent codes are emitted as plain text — they are not page-bearing.

The right-margin `code-count` shows the total of direct codings + descendant codings, so a parent's count is the rolled-up sum.

Children (when present) live in a nested `<ul>` inside the same `<li>`.

---

## 6. `sources/<slug>.html`

This is the most complex page. Top-down structure:

1. `<div class="crumbs">Overview › Corpus › {Set} › {source name}</div>`
2. `<h1>{source name}</h1>`
3. `<p class="lede">{Set} · {n_codings} coded extracts · {n_chars} characters</p>`
4. `<div class="legend">` — coloured swatches for every top-level code with at least one coding on this source.
5. `<div class="layout">` — a CSS-grid two-column layout containing:
   - `<div class="source-text">` — the segmented body of the source.
   - `<aside class="sidebar">` — the sticky right-rail listing every code that touches this source, sorted by descending coding count.

### 6.1 Segmenting the body

Algorithm:

- Build a sorted list of unique boundary positions: `{0, text_len} ∪ {start_i, end_i for each coding}`.
- For each segment `(a, b)` between consecutive boundaries:
  - `active = [c for c in codings if c.start ≤ a and c.end ≥ b]`
  - Sort `active` by `(start, -end, guid)` — start ascending, ties broken by longer-extent first, then guid for determinism.
  - If `active` is empty: emit the raw text (with newlines converted to `<br>`).
  - Else: emit `<mark style="background:{color}" title="{tooltip}">{text}</mark>`, where `{color}` is the palette colour of the *first* coding's top-level ancestor and `{tooltip}` is the ` · `-joined list of full code paths for every active coding.

### 6.2 Anchors

At the start position of each unique coding `c`, emit `<a id="sel-{c.guid}"></a>` immediately before the segment. This lets `codes/{slug}.html` deep-link with `#sel-{c.guid}` and have the browser scroll to the exact extract.

### 6.3 Sidebar

Each `<li>` in the sidebar:

```html
<li>
  <span class="swatch" style="background:{color}"></span>
  <a href="../codes/{slug}.html" title="{full path}">{name}</a>
  <span class="badge">{n}</span>
</li>
```

`{color}` is the top-level palette colour. The badge shows the count of codings of that specific code on this source. Pure-parent codes (no own page) are rendered with `href="#"` rather than a broken link.

---

## 7. `codes/<slug>.html`

Top-down structure:

1. `<div class="crumbs">Overview › Codebook › {parent path} › {code name}</div>`
2. `<div class="codepath">{full code path}</div>`
3. `<h1>{name} <span class="badge" style="background:{color};color:#1f2328">{n} extracts</span></h1>`
4. `<p class="lede">Every passage in the corpus coded directly to <em>{name}</em>. …</p>`
5. A series of `<div class="extract">` cards — one per coding of this code.

Each extract card:

```html
<div class="extract">
  <div class="src">
    <a href="../sources/{src_slug}.html#sel-{coding_guid}">{src_name}</a> · {Set} · chars {start}–{end}
  </div>
  <div class="ctx">
    …{200 chars of pre-context}
    <span class="hit" style="background:{color}">{the extract}</span>
    {200 chars of post-context}…
  </div>
</div>
```

Leading/trailing `…` are emitted only when the context window does not reach the start/end of the source text. Cards are sorted by source name then start position.

---

## 8. Palette assignment

The skill bundles an eight-colour default palette modelled on the FBLIE site:

```
#FFE9B3  warm yellow
#D6F0CE  mint
#C9F0EB  cyan
#F0E2A6  gold
#E8D7F5  lavender
#FFD6BA  apricot
#D9E8FF  sky
#FFCFCC  peach
```

Top-level codes (immediate children of `<CodeBook><Codes>`) are assigned palette colours in document order. If the project has more top-level codes than palette entries, the palette wraps. A leaf code's colour is its top-level ancestor's colour — there is no per-leaf colour assignment, by design: the colour signals the broad category, not the specific code.

To override, set `palette` in `site.json` to an array of hex colour strings.

---

## 9. Slugification

File slugs use Adam's pattern: keep alphanumerics, collapse every other run of characters to `-`, strip leading/trailing `-`, preserve case. Examples:

- `"Anglican ~ leadership"` → `"Anglican-leadership"`
- `"definition of leadership"` → `"definition-of-leadership"`
- `"Catholic leadership"` → `"Catholic-leadership"` (Latin-letter case preserved)
- `"leadership is / leadership means"` → `"leadership-is-leadership-means"`
- `"Definitional contexts (TPQ leader~50~defin)"` → `"Definitional-contexts-TPQ-leader-50-defin"`

Collisions are handled by suffixing `-2`, `-3`, etc, in the order encountered. So if a project has both a `Catholic leadership` (Leadership types branch) and a `Catholic ~ leadership` (Faith-tradition adjective contexts branch), the second one becomes `Catholic-leadership-2.html`.

---

## 10. Edge cases

- **Source with zero codings**: rendered as a normal source page; the body is a single segment with no `<mark>` wrapper, the legend is empty, the sidebar shows "Codes in this source" with no `<li>` rows.
- **Source with no plain-text representation**: the body is `<p class="empty">No plain-text representation of this source is available.</p>`. Sidebar and legend are empty.
- **Code with zero codings**: the codebook tree shows it with `0` count and no link; no `codes/<slug>.html` is generated for it.
- **Coding endPosition exceeds text length**: clamped to `text_len` and a warning is logged. NVivo has been observed to emit such selections after certain edit sequences; clamping preserves analytic intent without crashing.
- **Empty Sets**: omitted from `corpus.html` (no empty `<section>` wrappers).
