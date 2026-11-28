---
name: qdpx-to-website
description: Builds a static, browseable HTML mirror of a REFI-QDA project (.qdpx) so collaborators can read the corpus, the codebook, and every coded extract without NVivo / ATLAS.ti / MAXQDA / Quirkos. Highlights every PlainTextSelection on the source page, cross-links sources↔codes, adds a PDFSearch-style search page, supports REFI-QDA Sets as groupings (e.g. faith traditions), and optionally bundles a hardened PHP password gate (bcrypt, lockout, Settings page, reserve admin) with a deployment runbook and verifier. Trigger on "build a website from my .qdpx", "static site from my NVivo project", "share my coded corpus with collaborators who don't have NVivo", "publish my qualitative analysis as HTML", "render coded extracts as a browsable site", or any request to turn an NVivo / ATLAS.ti / MAXQDA project into a read-only website. Use aggressively — researchers often describe the intent without saying "website" (e.g. "I just need Rania to read my codings on her laptop"); recognise that and offer this skill.
metadata:
  version: '1.8.0'
---

# QDPX → Website

A skill for turning a REFI-QDA project file (`.qdpx`) into a static, browseable HTML site that mirrors the analytic state of the project: the corpus, the codebook, every source rendered with its codings highlighted, and a per-code page listing every extract.

The output format is the one Adam Taylor refined by hand for the FBLIE (Faith-Based Leadership in Education) review, so the bundled CSS and HTML scaffolding are battle-tested. The skill preserves that format byte-for-byte where it can, and exposes the project-specific copy (site title, intro callouts, About text, Set ordering, password-gate users) through a single `site.json` configuration file.

## When to use this skill

Trigger when the user says any of:

- "build a website from my .qdpx" / "build a static site from my NVivo project"
- "share my coded corpus with [collaborator] who doesn't have NVivo"
- "static HTML mirror of REFI-QDA project"
- "render coded extracts as a browsable site"
- "let Rania / Fadie read the codings without NVivo"
- "publish my qualitative analysis as HTML"
- "FBL website" / "FBLIE site" (Adam's project-specific shorthand)

Also trigger when the user describes the *intent* without those words: needing collaborators to read codings without proprietary CAQDAS, wanting a shareable read-only view of an analytic state, or asking how to "show" the codebook to someone outside the team.

Do **not** trigger for: requests to *modify* a `.qdpx` (use `qdpx-augment`), inspect a `.qdpx` in plain text only (use `inspect_qdpx.py` from `qdpx-augment`), or generate a presentation/report (use `pptx`/`docx` skills).

## Why this skill exists

NVivo's `.nvp` is proprietary and not a workable share-and-review format: collaborators either need a paid licence and a copy of the file, or the analytic state has to be flattened into a Word export that loses the cross-linking. REFI-QDA (`.qdpx`) is portable but not human-readable on its own — it remains a zipped XML payload requiring CAQDAS to view.

A static site closes that gap. Once built, anyone with a browser can read the full corpus, see every code in the hierarchy, see every extract under each code, and read each source with its codings stacked in tooltips. No installs, no licences, no shared NVivo project needed. For a research team distributed across institutions or working with non-CAQDAS-using readers (supervisors, reviewers, ethics committees), this is the only practical format.

## Skill directory and references

When this skill loads, the skill base directory is the folder containing this `SKILL.md`. Read these files at session start, before running the script:

- `references/format-reference.md` — page-by-page anatomy of the output site: header, nav, crumbs, source-page two-column layout, code-page extract cards, codebook tree, the `<mark>` overlap algorithm, and the colour-palette assignment rule. Read this first if the user wants to customise something.
- `assets/site.example.json` — fully worked example of a `site.json` configuration, including Adam's FBLIE intro callouts, Set ordering, and password-gate setup. Copy and edit rather than writing one from scratch.
- `references/deployment.md` — the runbook for publishing, rebuilding in place and verifying a gated site: host questions to answer first (PHP user, `.htaccess`, where TLS ends, what a gateway forwards), the dry-run/diff/backup routine, and the settings for Adam's research-cloud server. **Read it before any deployment or auth change.**
- `assets/style.css` — the canonical stylesheet. The script copies this into the output `assets/` folder unmodified. If a user wants to restyle, they should edit their generated `assets/style.css`, not this one.
- `assets/search/engine.js`, `ui.js`, `search.css` — the search page's query engine, behaviour and styles, shared by every site and copied into `<site>/search/` when `search.enabled`. See **Search page** below.
- `assets/gate.php`, `assets/htaccess.template` and `assets/htaccess-auth.template` — optional auth bundle for shared PHP hosting. Only emitted when `auth.enabled: true` in the config. See **Password gate** below.

The skill provides one main script:

- `scripts/build_site.py <input.qdpx> <output_dir> [--config site.json]` — reads the `.qdpx`, parses `project.qde` and the bundled source texts, computes the segmentation/overlap colouring, and writes the full site (index, about, corpus, codebook, sources/*.html, codes/*.html, assets/style.css, optional gate.php + .htaccess + auth/) into the output directory.
- `scripts/build_site.py --set-admin-password` — one-off setup of the reserve administrator login (see **Password gate**).
- `scripts/hash_password.py` — prompts for a password (hidden) and prints its `$2y$` bcrypt hash for pasting into `site.json`.
- `scripts/verify_site.py <https-url> [--site-dir DIR] [--login USER]` — checks a deployed gated site from outside: sign-in page, security headers, cookie flags, HTTP→HTTPS, and that credentials/state/config/`.qdpx` are refused. Makes no sign-in attempts unless `--login` is given.

## Bash and Python prerequisites

```bash
python3 -c "import lxml, bcrypt; print('ok')"
```

If missing:

```bash
pip install lxml bcrypt --break-system-packages
```

`bcrypt` is required only when the password gate is enabled (and for `hash_password.py` / `--set-admin-password`).

`lxml` is preferred over the stdlib `xml.etree.ElementTree` because the `.qdpx` XML payloads sometimes carry a BOM-prefixed encoding declaration that older `ElementTree.parse` builds mishandle. The script falls back to `xml.etree` if `lxml` is not available, and emits a warning.

Inform the user at session start: "This skill needs Python access (`lxml` recommended). It is read-only against the `.qdpx` — it does not modify the input file."

## Pipeline

The script is a single linear pass — there is no augmentation, no rewriting, no preserve-codings logic. Read in, render out:

1. **Open the `.qdpx`**. It is a zip containing `project.qde` (the XML manifest) and a `Sources/` folder with the bundled source text/PDFs.
2. **Parse `project.qde`**. Build dictionaries: `codes_by_guid`, `sources_by_guid`, `sets_by_guid`, `codings_by_source` (a `PlainTextSelection` is a coding tying a source character range to a code).
3. **Resolve source text**. For each `TextSource` with a `plainTextPath`, read the corresponding file from the zip's `Sources/` folder. For each `PDFSource`, read the bundled `.txt` representation (PDFSources hold their plain-text-search selections inside a `<Representation plainTextPath=…>` child, *not* at the source root — see the `qdpx-augment` skill notes).
4. **Compute top-level codes and assign palette colours**. Walk the code tree; the immediate children of `<CodeBook><Codes>` are the top-level codes. Assign palette colours in document order. The colour of a leaf code is its top-level ancestor's colour.
5. **For each source, build the segmentation**. Take all codings on the source, compute the unique boundary positions (every `startPos` and `endPos`), and for each segment between consecutive boundaries find the active codings (those whose extent covers the segment). Emit a `<mark>` only when the active set is non-empty; the `style="background:..."` is the colour of the *first-started* code in the active set; the `title="..."` lists the full path of every active code, joined by ` · `.
6. **Inject anchors**. At each coding's `startPos`, emit `<a id="sel-{guid}"></a>` so the code page can deep-link to the extract.
7. **Render pages**. index.html, about.html, corpus.html, codebook.html, sources/*.html, codes/*.html, plus the CSS and (optionally) the auth bundle.

## Configuration: `site.json`

If `--config` is omitted the script uses sensible defaults (project name from `project.qde`, automatic Set ordering by source count, no auth, no custom intro). For a published, polished site, point `--config` at a `site.json` that mirrors the structure in `assets/site.example.json`. Key fields:

- `site_title` — appears in the header and `<title>`. Long, descriptive titles work; the CSS truncates gracefully on mobile.
- `set_order` — array of REFI-QDA Set names in the order they should appear on the corpus page. Sets not listed go after, in document order. Sources not in any Set are rendered under an "Unsorted" section.
- `palette` — array of hex colours assigned to top-level codes. If the project has more top-level codes than palette entries, the palette wraps. Defaults to the FBLIE eight-colour scheme.
- `intro_blocks` — array of HTML snippets rendered between the lede and the "Top-level codes at a glance" tree on `index.html`. Each block has `type: "workaround-note" | "callout"` and corresponding fields (see example).
- `about_html` — replaces the default About-page body with custom HTML.
- `custom_css` — optional CSS appended to the site's `assets/style.css` on every build, so site-specific styling survives rebuilds; the bundled stylesheet itself stays untouched. Example (used by the jaf site): `"custom_css": "p.lede{font-size:16px}"` sets the lede, the grey introductory paragraph under each page's heading, to body-text size on every page instead of the default 18px.
- `source_labels` — optional map from a source's name in the `.qdpx` to the label shown for it, e.g. `"BE20260422_Recording.transcript_NVivo_anon": "BE20260422_Recording.transcript_NVivo_anon [Pseudonym: Declan]"`. The label is used on the corpus list, the source page's title, breadcrumb and heading, the code-page extracts and the search results. Page URLs and sort order still come from the source name, so adding labels never breaks links. Unknown names produce a warning. Derive pseudonym labels from the project's case classification (e.g. `Participant:Pseudonym(s)` via each Case's `SourceRef`), not by hand.
- `auth` — optional password gate; see **Password gate** below for every key.
- `search` — optional search page; see **Search page** below.

## Search page

`"search": {"enabled": true}` adds `search.html` and a **Search** header link. The page answers PDFSearch-style queries entirely in the browser: words, `"phrases"`, `AND` / `OR` / `NOT` (and implicit AND), `prefix*`, unordered proximity `a w/5 b`, ordered proximity `a pre/5 b`, and parentheses, with Porter stemming or exact matching. Results group by source; clicking a hit shows it in context in a side pane, and **open in …** jumps to the passage on the source page (a `#:~:text=` link). It also has search-within-results, recent searches (kept in the browser), keyboard navigation and CSV export. Every setting lives in the URL, so a search can be bookmarked or sent to a colleague.

The build writes `search/corpus.txt` (all source texts) and `search/manifest.json` (each source's name, slug, offset, length, and optional `label` and `r`), and copies the shared `assets/search/engine.js`, `ui.js` and `search.css`. Fix bugs in those three files in the skill, not in a site, so every site gets the fix on its next rebuild.

The page adapts to the corpus (`kind`, detected automatically):

- **transcript** (at least half the sources have `[hh:mm:ss] Speaker:` turns): the unit is a speaker turn. Sources are named by their non-researcher speakers (pseudonyms), most frequent first. A **speakers** filter (participants / researchers) appears when any turn is labelled `[Researcher …]` or by a name in `researchers`. There is a one-source picker, and date sorting when file names contain `YYYYMMDD`.
- **paper** (anything else, e.g. extracted articles): the unit is a paragraph (text between blank lines). There is a **filename contains** filter (an author filter, for files named *Author Year*), plus a **year** range and year sorting when most file names contain a year. Sources show their `source_labels` label, otherwise their name.

Keys (all optional except `enabled`):

- `kind` — `"auto"` (default), `"transcript"` or `"paper"`.
- `doc_noun` — what a source is called on the page, `["study", "studies"]` or just `"interview"`; default `["source", "sources"]`.
- `researchers` — names whose turns count as researchers' besides `[Researcher N]` labels, either a list for every source or a map from source name to list, e.g. `{"Post_Interviews_Authors_Discussion…": ["Adam Taylor", "Amanda Samson"]}` for an unanonymised authors' discussion. Each name must equal the speaker label exactly.
- `labels` — map from source name to the name shown in search results, overriding the speaker-derived name (needed for a transcript with no speaker labels, such as a written post-interview comment).
- `speaker_note` — extra HTML for the Speakers help dialog, e.g. who the practitioner partners are.
- `lede` — HTML replacing the page's introductory paragraph.
- `example_terms` — words for the example queries and the syntax help: any of `a`, `b`, `c`, `d`, `phrase`, `prefix`, `forms` (the words `prefix*` matches, e.g. `"leader, leaders, leadership"`). Missing ones are picked from the corpus: frequent content words found in many sources, its most frequent two-word phrase, and a word with several longer forms. Check the picks after a build; they are usable but rarely the most telling queries for a project.
- `examples` — `[[query, note], …]` replacing the example list on the empty page entirely, e.g. `[["middle w/3 leader*", "within 3 words, either order"]]`.

Unknown source names in `researchers` or `labels` produce a warning. A corpus over about 3 MB gets a loading note giving its size; indexing a 17 MB corpus takes about a second in the browser.

## Password gate

When `auth.enabled: true`, the build writes `gate.php`, `.htaccess`, `auth/.htaccess`, `auth/users.php` and `auth/ratelimit/`. Every request is rewritten through `gate.php`, which requires a login and then serves the file.

**Passwords are case-sensitive.** Versions before 1.2.0 lowercased the submitted password, so `Secret` and `secret` both worked. They no longer do: the password must match exactly as stored. Usernames stay case-insensitive and may contain `@` and `.`.

`auth` keys:

- `users` — array of `[username, secret]` pairs. `secret` should be a bcrypt hash (`$2a$`/`$2b$`/`$2y$…`) from `python3 scripts/hash_password.py`; hashes are passed through untouched. A plaintext secret is still accepted but is hashed at build time (cost 12, case preserved) with a warning; the plaintext is never written to the output. Keep the hashes in `site.json` so rebuilds reproduce `auth/users.php`. If `users` is absent *and* no reserve administrator exists, an existing `auth/users.php` is left alone.
- `rewrite_base` — the URL prefix the host serves the site under (also the session-cookie path).
- `session_hours` — idle timeout, default `8`.
- `trust_proxy` — default `false`. Set `true` only behind a reverse proxy: the client IP for rate limiting is then taken from the rightmost `X-Forwarded-For` entry instead of `REMOTE_ADDR`.
- `https_proxies` — optional list of IPs/CIDRs of a TLS-terminating gateway that forwards plain HTTP *without* `X-Forwarded-*` headers (e.g. the university cloud gateway, `172.16.232.0/24`). Requests from these addresses count as HTTPS (so no redirect loop, and HSTS is sent), and the per-IP lockout is skipped for them because every visitor shares their address; per-username lockout still applies. Leave `trust_proxy` false for such a gateway: it passes client-supplied `X-Forwarded-For` through unchanged.
- `public_url` — optional public HTTPS address (e.g. `https://ataylor.apps.cloud.unimelb.edu.au`); plain-HTTP requests that did not come through the gateway are redirected there. Defaults to `https://` + the request's host.
- `password_change_user` — optional username (e.g. `teammember`) whose password signed-in users may change on a **Settings** page. See **Settings page** below.
- `users_file` — optional absolute path, outside the web root, for the users file. The build writes it there and leaves `auth/README.txt` saying where it is.
- `state_dir` — optional absolute path, outside the web root, for rate-limit state (same README).
- `web_group` — optional. When PHP runs as a different user from the file owner (e.g. Apache mod_php as `www-data`), set this to PHP's group: `users.php` becomes `0640` and `ratelimit/` `2770` in that group. Without it they are `0600` / `0700`, which only works if PHP runs as the owner.

What the gate does:

- bcrypt verification with `password_verify()`. Unknown usernames are checked against a dummy hash so timing does not reveal which users exist.
- Lockout: 5 failures within 15 minutes lock that client IP and that username for 15 minutes. Each later lockout doubles, up to 24 hours, and the doubling resets after 24 quiet hours. A successful login clears the username's counters. Every failure waits ~500 ms. Wrong user, wrong password and locked out all return the same message. Lockouts are logged to `auth/ratelimit/lockouts.log`. State files are named by SHA-256 of the key and accessed under `flock`. If the state directory is not writable, all logins are refused (fail closed).
- Sessions: `Secure`, `HttpOnly`, `SameSite=Strict` cookies scoped to `rewrite_base`, strict mode, ID regenerated at login, idle timeout. Logout is a CSRF-protected POST: visit `<site>/?logout` for a **Sign out** button. The login form carries a CSRF token too.
- `.htaccess` redirects HTTP to HTTPS (direct TLS or `X-Forwarded-Proto`), sends HSTS and security headers (including a CSP allowing the site's own CSS, inline styles and the search page's inline script), and denies `auth/`, `users.php`, `site.json`, `*.qdpx` and `*.log`. `gate.php` independently refuses to serve those files, as well as dotfiles and `*.php`.
- Rebuilding never touches existing `auth/ratelimit/` state.

Host requirements: Apache 2.4 with `AllowOverride` permitting `.htaccess` (FileInfo, AuthConfig, Limit), `mod_rewrite` and `mod_headers`, HTTPS (on the host, or on a gateway declared in `https_proxies`), and an `auth/` directory writable by the PHP process.

### Settings page

When `auth.password_change_user` is set, every page gets a **Settings** link as the rightmost header item. `settings.html` is built as an empty shell, and `gate.php` fills in the content at request time. It has three sections:

- **Account:** who is signed in, when they signed in, the idle-timeout length, the connection type, and a Sign-out button.
- **Change password:** changes the password of `password_change_user` only. Any signed-in user may use it, confirming with *their own* current password: `teammember` confirms with the shared password, the administrator with theirs. The administrator's own password is never changed here (use `--set-admin-password`). The new password needs at least 12 characters (72 bytes at most), must differ from the current one, and must not be the username. The form carries a CSRF token. Wrong current passwords count towards the same lockout as sign-in. After a change, every other session of that account is signed out; the session that made the change stays signed in. The page also shows when the password was last changed, plus tips on choosing and sharing a password.
- **Security notes:** the lockout policy, how passwords are stored, a reminder not to share the password, and the administrator's address, when a reserve administrator exists.

Where the new password is stored: as a bcrypt hash in `passwords.json` inside the rate-limit state directory, which rebuilds never touch. Each change is logged to `password-changes.log` there, and `.htaccess` and the gate both refuse to serve either file. An entry applies only while `users.php` still holds the hash it replaced. So if you later deploy a different hash for that user through `site.json`, the deployed hash takes over; that is the administrator's reset route when the Settings-page password is forgotten.

Sessions created by gates older than 1.3.0 have no username recorded, so users sign in once more after the upgrade.

### Reserve administrator

Every site built with auth enabled also gets the login `adam.taylor@unimelb.edu.au`. It is an ordinary user with the same access as the others. Its password is set once per machine:

```bash
python3 scripts/build_site.py --set-admin-password
```

This prompts twice (hidden), hashes with bcrypt cost 12, and writes `{"username": ..., "hash": ...}` to `~/.config/qdpx-to-website/admin.json` (mode 0600). Rerun it to change the password, then rebuild each site. The hash lives outside the skill and outside every site. Never copy it into `site.json`, the skill's assets, or git. Set `QDPX_ADMIN_FILE=/path/admin.json` to use a different location. On each build the administrator is merged into `auth/users.php`, and its hash wins over a same-named `site.json` user. If the file is missing, the build prints a warning and continues without the administrator.

## Running

**Before every build, ask the user where the site is for**, with AskUserQuestion, unless they have already said in this conversation:

- **Linux server** (`--target server`, the default): published on the web server (e.g. under `/var/www/qgis/projects/`), with the password gate if `site.json` has `auth.enabled`. Follow `references/deployment.md`.
- **Local copy** (`--target local`): a folder for one computer, opened by double-clicking `index.html` (or served on `http://localhost`, e.g. `python -m http.server 8000` in the folder). It has **no username or password**: the gate, `.htaccess`, `auth/` and the Settings page are left out whatever `site.json` says. Search works identically from disk, because the corpus ships as `search/corpus.js` instead of being fetched.

```bash
# server
python3 scripts/build_site.py path/to/project.qdpx /var/www/qgis/projects/NAME \
    --config path/to/site.json
# local: same site.json, a new folder outside any web root
python3 scripts/build_site.py path/to/project.qdpx ~/local-sites/NAME \
    --config path/to/site.json --target local
```

For a local build:

- **Pick a new folder outside the web root.** The script refuses to write a local build under `/var/www` (or another web root) or into a folder holding `gate.php`, `.htaccess` or `auth/` from a server build.
- **Raise the data's access conditions first.** Without a password, anyone with the folder can read every source. If the corpus is restricted (an HREC approval, named researchers only, identifiable participants), say so and ask the user to confirm the copy will only be kept where those conditions allow (e.g. an encrypted university device), before building. Published literature (e.g. the servant corpus) needs no such check.
- **Never read an identifiable project or the site built from it.** When the `.qdpx` holds non-anonymised interview transcripts (the identifiable project of the anonymise-first pipeline, built from `<transcripts>/identifiable/`), run `build_site.py` where the project lives (on the user's computer, through the device shell), send its output to a log file, and report only the exit status, warnings, and counts of pages. Do not open, print, `cat`, `grep`, summarise or stage the identifiable `.qdpx`, its source texts, `sources/*.html`, `codes/*.html` or `search/corpus.js`, and do not copy any of them into the cloud workspace. Checks on such a site are counts, file names and byte comparisons only. `index.html`, `about.html` and `site.json` hold no transcript text and may be read, except the `researchers`, `labels` and `source_labels` values in `site.json`, which can hold real names.
- **State the AI's access on the home page of an identifiable site.** Its `site.json` must carry, as the first `intro_blocks` entry (a `workaround-note`), the lead statement that the AI does not read these transcripts or see these recordings and reads only the anonymised copies, followed by a `callout` explaining in plain language how that is arranged and its two limits (it is a rule the AI follows, not a lock; anonymised does not mean unidentifiable). Keep the wording the researcher approved; do not drop or soften it on a rebuild.
- **Getting it to the user's computer.** Build it in their home directory (on Adam's server that is the mapped `Q:` drive), or zip it (`zip -r NAME-local.zip NAME`) for download. Tell them to open `index.html`.

The script is idempotent: rerunning it overwrites the output dir's HTML and CSS but leaves any unrelated files untouched. It never deletes files, so before rebuilding a *live* site follow `references/deployment.md`: do a dry run into a temporary directory, diff it against the live site for hand-edits, back up the auth files, rebuild, then run `scripts/verify_site.py` against the public HTTPS address. Inform the user where the output went, and remind them that the auth bundle (if generated) only works on a PHP-capable host; static hosts (GitHub Pages, S3) need a different approach.

## What is *not* in scope

- **Modifying the `.qdpx`**. This skill is read-only against the input. To add codes, code groups, or pre-coded segments, use `qdpx-augment`.
- **Renderer for memos, annotations, or query results**. The REFI-QDA spec covers these, but Adam's hand-tuned format does not surface them, and no consumer of the site has asked for them. If a future user requests memos/annotations, that is a new render path — extend the script, do not fold them into existing pages.
- **Server-side search**. The search page is entirely client-side: the whole corpus text is downloaded to the browser. For corpora far beyond ~20 MB, a server-side index would be needed; that is outside this skill.

## Worked example: regenerate Adam's FBLIE site

```bash
python3 scripts/build_site.py \
    /path/to/FBLIE_v4.qdpx \
    /path/to/web/fbl \
    --config /path/to/web/fbl/site.json
```

`assets/site.example.json` in this skill is a copy of Adam's FBLIE config with the intro callouts and the rania/fadie/adam password gate. Its `users` entries are placeholder hashes of a throwaway string, not working logins.

## Failure modes to flag to the user

- **Build warnings to act on** (the build prints them and never deletes anything):
  - **The input `.qdpx` is inside the site directory.** With auth disabled, the whole project is downloadable. Move it outside the web root.
  - **Auth is disabled but an old `gate.php`/`.htaccess` remains.** It may be what still protects the site; this happened on jaf. Re-enable auth rather than deleting the gate.
  - **A stale `search.html` or `settings.html` remains** from an earlier build with those features on.
- **The gate refuses every sign-in after deployment.** Usually PHP cannot read `users.php` or write `auth/ratelimit/`: set `auth.web_group`.
- **The site redirects in a loop.** HTTPS is terminated by a gateway that sends no `X-Forwarded-Proto`: set `auth.https_proxies` and `auth.public_url` (see `references/deployment.md`).

- **Source has codings but no plain-text representation**. PDFSources without an extracted `.txt` (rare in NVivo exports — it always emits one — but possible from other CAQDAS). The script logs a warning and emits a placeholder source page noting the absent text.
- **Coding offsets out of range**. If a `PlainTextSelection`'s `endPosition` exceeds the source text length, the script clamps to the text length and logs a warning. NVivo has been observed to emit such selections after certain edit sequences; clamping is the least-surprising response.
- **Empty Sets**. A Set with zero member sources is omitted from the corpus page (no empty `<section>` wrappers).
- **Overlapping Sets**. A source belonging to several Sets is listed under each of them, so the section counts on the corpus page sum to more than the total number of sources. This is intended — it matches how overlapping sub-corpora are normally reported — and the corpus lede says so when it happens.
- **Top-level codes with no codings anywhere in the corpus**. They still appear in the codebook tree (with count 0) but receive no palette colour and contribute no swatches to source-page legends.

## Changelog

### v1.8.0 (November 2026) — Local builds

- **New** `--target local`: a copy to open from disk or `http://localhost`, with no password gate, `.htaccess` or Settings page whatever `site.json` says. The search corpus ships as `search/corpus.js` so search works without a web server, with the same results. The script refuses a local build under a web root or over a server build.
- The skill now asks whether a build is for the Linux server or local before building.

### v1.7.0 (November 2026) — Full search page

- **New** search page, taken from the hand-built pages on the jaf and servant sites (November 2026) and made general: PDFSearch query language (Boolean, phrases, wildcards, `w/N` and `pre/N` proximity, stemming), results grouped by source with an in-context pane, links to the passage in the source page, search within results, recent searches, CSV export and keyboard navigation. It replaces the earlier proximity-only search page.
- The page adapts to transcripts (speaker turns, speakers filter, date sort) or papers (paragraphs, filename and year filters, year sort), detected from the corpus.
- **New** `search` keys: `kind`, `doc_noun`, `researchers`, `labels`, `speaker_note`, `lede`, `example_terms`, `examples`.
- The shared scripts live in `assets/search/` and are copied on every build. `manifest.json` now records the source's name in `n` (the display label goes in `label`), as the engine reads dates and years from file names.

### v1.6.0 (September 2026)

- **New** `custom_css` in `site.json`: site-specific CSS appended to `assets/style.css` on each build (e.g. `p.lede{font-size:16px}` for body-size ledes on every page).

### v1.5.0 (September 2026)

- **New** `source_labels` in `site.json`: a display label per source (e.g. appending `[Pseudonym: …]`). URLs and sorting are unchanged.

### v1.4.0 (September 2026) — Safer rebuilds and deployment checks

- **New** `references/deployment.md`: the deployment and in-place rebuild runbook. It covers host questions, gateway probing, dry-run diff, redacted backups, and moving plaintext users to hashes with case confirmation. It also records the settings for Adam's research-cloud server and its HTTPS gateway.
- **New** `scripts/verify_site.py`: outside-in checks of a deployed gated site, with no sign-in attempts unless `--login` is given.
- **New** build warnings: the input `.qdpx` inside the site directory (flagged as a SECURITY warning when auth is off); a leftover gate with auth disabled; a stale `search.html` or `settings.html`.
- **Docs** The header anatomy in `format-reference.md` includes the optional Search and Settings links. `site.example.json` carries the gateway settings for the FBLIE site's host.

### v1.3.0 (September 2026) — Settings page with password change

- **New** Optional **Settings** page (rightmost header link), enabled by `auth.password_change_user`. It shows account and session details, has a Sign-out button, lets signed-in users change the shared account's password (they confirm with their own password; CSRF-protected; counts towards lockout), and lists security notes. A change signs out that account's other sessions, is logged, and persists across rebuilds until a new hash is deployed via `site.json`.
- **Changed** Sessions now record the username and sign-in time.

### v1.2.0 (September 2026) — Hardened password gate and reserve administrator

- **Security** Credentials are bcrypt hashes in `auth/users.php` (or `auth.users_file`), checked with `password_verify()` against a dummy hash for unknown users. Previously they were plaintext constants in `gate.php`, compared with `===`.
- **Breaking** Passwords are now case-sensitive. The old gate `strtolower()`ed and `trim()`med the submitted password.
- **Security** File-based lockout per IP and per username (5 failures in 15 min → 15 min, doubling to 24 h), a 500 ms delay on each failure, a generic error for every failure, lockout log, and fail-closed state handling. `auth.trust_proxy` and header-less TLS gateways (`auth.https_proxies`, `auth.public_url`) are supported.
- **Security** Secure/HttpOnly/SameSite=Strict session cookies, strict session mode, an idle timeout (`auth.session_hours`), and CSRF tokens on login. Logout is now a CSRF-protected POST; `GET ?logout` shows a Sign-out button instead of logging out.
- **Security** `.htaccess` forces HTTPS, sends HSTS, CSP and related headers, and denies `auth/`, `users.php`, `site.json`, `*.qdpx`, `*.log`. `gate.php` also refuses to serve them, where it previously served any file in the site directory, including `site.json` and the `.qdpx`.
- **Build** `site.json` users may be plaintext (hashed with a warning) or pre-computed hashes. Added `scripts/hash_password.py` and new `auth` keys: `session_hours`, `trust_proxy`, `users_file`, `state_dir`, `web_group`, `https_proxies`, `public_url`. Rebuilds preserve rate-limit state.
- **New** Reserve administrator `adam.taylor@unimelb.edu.au`, added to every auth-enabled site from `~/.config/qdpx-to-website/admin.json` (`--set-admin-password`; `QDPX_ADMIN_FILE` override).
- **Scrubbed** Plaintext passwords removed from `assets/site.example.json`.

### v1.1.0 (August 2026)

Three fixes, all found while regenerating a 173-source site from a corpus whose Sets overlap. The first two produce output that looks plausible but is wrong, so they are worth knowing about even if you never hit them.

- **Fixed (silent data loss on case-insensitive filesystems)** `assign_unique_slugs()` deduplicated page names case-*sensitively*, so a codebook containing both `Religious leadership` and `religious ~ leadership` emitted `Religious-leadership.html` and `religious-leadership.html` as distinct pages. Windows, macOS, OneDrive and most web hosts treat those as one file, so the second silently overwrote the first: 4 of 67 code pages vanished on copy, and the links to them 404'd. Deduplication is now case-folded — the emitted filename keeps its original case, but a collision takes the familiar `-2` suffix.
- **Fixed (under-reporting)** `render_corpus()` assigned each source to a single Set, so a source belonging to more than one Set appeared under only the first. A corpus whose sub-corpora legitimately overlap therefore rendered section counts *below* the figures reported in the accompanying analysis. Each source is now listed under every Set it belongs to; where a source belongs to no Set named in `set_order`, it falls back to its own first Set rather than disappearing. When listings exceed unique sources the corpus lede says so explicitly, so the section counts summing to more than the total reads as intended rather than as an error.
- **Fixed (reproducibility)** where two codings covered a segment with identical start and end, `segment_codings()` broke the tie on the coding *guid*. Guids are minted afresh every time the `.qdpx` is built, so two builds of the same project emitted the tooltip code lists in different orders and, on exactly-tied extents, chose different highlight colours — a rebuilt site produced hundreds of spurious file differences and deployment diffs were unreadable. Ties now break on the code path, with the guid retained only as a last resort. Two independently built `.qdpx` files from one corpus now render byte-identical sites (modulo the guids themselves).
- **Fixed** `SKILL.md` shipped with 162 trailing NUL bytes, which made `grep`, `file` and most editors treat it as a binary. No content was lost; the padding is removed.

### v1.0.0 (May 2026)

- Initial release: index / about / corpus / codebook / per-source / per-code rendering, `<mark>` overlap segmentation with tooltip code paths, palette assignment by top-level code, REFI-QDA Sets as corpus groupings, and the optional `gate.php` + `.htaccess` auth bundle.