---
name: qdpx-augment
description: "Builds and augments REFI-QDA project files (.qdpx) for round-tripping with NVivo 15 (and ATLAS.ti, MAXQDA, Quirkos). Three pipelines orchestrated by qdpx.py: fresh build from a folder of .txt files, additive augmentation of an existing .qdpx (code groups, case classifications from spreadsheets, phrase/proximity/TPQ pre-coding, Sets), or build+augment in one pass. v1.3 adds preserve_user_codings (carry NVivo-edited codings across rebuilds) and an optional spaCy lemma matcher. Validates against canonical Project.xsd and strips XML-1.0-illegal control chars from bundled .txt (NVivo otherwise rejects). Use when the user says 'add codes to my .qdpx', 'augment my NVivo project', 'pre-code my corpus by phrase / stem / proximity / lemma', 'build a .qdpx from a folder of texts', 'preserve my NVivo codings across a rebuild', or any mention of .qdpx, REFI-QDA, NVivo round-trip, or pre-coded segment injection."
metadata:
  version: '1.4.0'
---

# QDPX Augment

A skill for building and augmenting REFI-QDA project files (`.qdpx`) for use with NVivo 15 and other REFI-QDA-compliant CAQDAS tools, validating each output against the official REFI-QDA `Project.xsd` schema and sanitising text payloads against the XML-1.0 character constraints that NVivo's importer enforces.

## When to use this skill

Trigger phrases include: "add codes to .qdpx", "augment my NVivo project", "add a code group", "pre-code my corpus", "phrase-search and code", "TPQ pre-coding", "add a case classification populated from my spreadsheet", "build an NVivo file with these new codes", "round-trip my NVivo project through REFI-QDA", "extend my codebook with new categories", "build a .qdpx from a folder of .txt files", "TextSource project for NVivo", "make me a fresh REFI-QDA project from a corpus", "preserve my NVivo codings when I rebuild", "match by lemma instead of stem".

Do not trigger on: requests to read or summarise a `.qdpx` file in plain text (use `inspect_qdpx.py` directly without invoking the full skill); requests to convert from non-REFI-QDA formats (.nvp directly, .atlproj, etc.) — those need a different tool.

## Why this skill exists

NVivo's native `.nvp` file format is a proprietary, undocumented database with no public read/write API. The supported route for programmatic project enrichment is REFI-QDA: export to `.qdpx`, modify or build, re-import. This skill encapsulates both directions and now (v1.3) bridges them in a single dispatcher.

The work is non-trivial because the REFI-QDA schema has structural rules that are easy to break, and NVivo applies several implicit constraints on top of the schema:

- The XSD permits but doesn't enforce project-wide GUID uniqueness; NVivo tolerates Code+Case GUID sharing for case-classification auto-coding.
- Element ordering is strict: out-of-order children produce import failures with no diagnostic detail.
- VariableValue elements use typed value children; Booleans must be lowercase `true`/`false` strings.
- PDFSources hold their plain-text-search selections inside a `<Representation plainTextPath=…>` child, not at the source root.
- **Bundled `.txt` payloads are XML-1.0 character-validated on import. Form-feed (0x0C) and other C0 control characters left over from PDF text extraction cause fatal "Invalid XML character" errors.**
- **NVivo 15.3's REFI-QDA importer can silently fail on PDFSource-laden round-trips — empirically confirmed on a project where NVivo cannot re-import its own export. The TextSource path does not exhibit this defect.**

Get any of these wrong and the file either (a) fails to import in NVivo with an opaque error, (b) imports but silently drops your additions, or (c) imports but corrupts the underlying analytic structure. The bundled scripts encode the rules so you don't reproduce these mistakes.

## Skill directory and references

When this skill is loaded, locate the skill base directory (the folder containing this SKILL.md). The following resources sit alongside it. Read them in this order at session start, before touching a `.qdpx`:

- `references/refi-qda-structure.md` — the structural facts about REFI-QDA Project files: namespace, top-level elements, source types, selection types, variable types, element ordering. Non-negotiable.
- `references/augmentation-patterns.md` — the canonical augmentation patterns this skill supports: add code group, add case classification, pre-code by phrase, pre-code by proximity (regex tokens or spaCy lemmas), add Sets, build+augment combined pipeline. Each with worked examples of the spec JSON.
- `references/nvivo-import-quirks.md` — the empirically-discovered NVivo 15 import behaviours that don't appear in the REFI-QDA spec. Read this before designing any spec — many otherwise-reasonable choices fail here, and this is where the form-feed-sanitisation rule, the PDFSource round-trip warning, and the spaCy-vs-LancsBox calibration caveat are documented.

The skill provides six helper scripts in `scripts/`:

- `scripts/qdpx.py <spec.json>` — **(v1.3)** unified dispatcher. Routes the spec to build, augment, reiterate, or build+augment. Use this as the default entrypoint; the other scripts remain available for advanced use.
- `scripts/inspect_qdpx.py <input.qdpx>` — parses a `.qdpx` and prints a detailed structural summary. Run this first to understand what you're augmenting.
- `scripts/augment_qdpx.py <spec.json>` — augmentation pipeline. Reads a spec, applies additive changes, validates, writes output. Sanitises bundled `.txt` payloads.
- `scripts/build_qdpx.py <build-spec.json>` — fresh-build pipeline. Folder of .txt files OR re-iterate from an existing .qdpx; codebook with phrase/proximity/lemma matchers; optional Sets; optional case classification. **(v1.3)** supports `preserve_user_codings` to carry NVivo-edited PlainTextSelections forward across rebuilds.
- `scripts/precoder.py <input.qdpx> <patterns.json>` — utility for previewing what augment_qdpx.py would produce.
- `scripts/lemma_matcher.py` — **(v1.3)** spaCy-backed proximity/phrase matcher. Imported lazily by the other scripts when `tokeniser: "spacy"` is requested.
- `scripts/validate_qdpx.py <input.qdpx>` — independent post-write XSD validation against `Project.xsd`.
- `scripts/output_guard.py` — **(v1.4)** imported by build/augment; warns when `output_qdpx` would land in a web-served directory.

Bundled assets in `assets/`:

- `assets/Project.xsd` — the canonical REFI-QDA Project schema.

## Bash and Python prerequisites

This skill requires Bash access to run the helper scripts:

```bash
python3 -c "import lxml, openpyxl; print('ok')"
```

If either is missing:

```bash
pip install lxml openpyxl --break-system-packages
```

For the optional spaCy lemma matcher (only needed when `tokeniser: "spacy"` is requested):

```bash
pip install spacy --break-system-packages
python -m spacy download en_core_web_sm
```

Inform the user at session start: "This skill needs Python access (`lxml` and `openpyxl`). The build/augmentation workflow runs scripts that produce a new `.qdpx` file. spaCy is optional and only required if you ask for lemma-based matching."

## Choosing among the four pipelines

| Mode | When to use |
|------|-------------|
| `build` | Fresh `.qdpx` from a folder-of-folders of `.txt` files (no prior NVivo project to start from). |
| `augment` | You have an existing `.qdpx` (typically from NVivo) and want to add codes / classifications / pre-coded segments / Sets *on top* of its existing structure. |
| `reiterate` | You have an existing TextSource `.qdpx` from a previous run of this skill, want to rebuild with a revised codebook, but keep source GUIDs (and optionally user codings — see `preserve_user_codings`) intact. |
| `build+augment` | You want one command to (a) build (or re-iterate) a base project and (b) layer additional codings on top. Replaces the bespoke scripting that the v4 corpus-linguistic translation needed. |

`scripts/qdpx.py` infers the mode from spec content if `mode` is omitted.

## The lock for interview projects (takes precedence over the paths in the next section)

From 18 November 2026 the anonymised material of an interview project has a folder of its own, written `<anonymised>` here: a separate folder beside the transcripts folder (GenIFER: `Interview_Data\Data_anonymised` beside `Interview_Data\Data_locked`; `README_AI.md` in the folder describes it). The child folder `<transcripts>/anonymised/` is no longer used. The researcher connects **only `<anonymised>`** to an AI session, so the AI cannot reach the raw transcripts, the identifiable project or the site.

- **Never ask for access to the transcripts folder, the site folder or a parent of either**, and never suggest connecting them or ask the researcher to paste or screenshot from them.
- **Build only the anonymised project.** Its source texts are in `<anonymised>/qdpx_source/<Set name>/`, made from the tidied turns in `<anonymised>/nvivo/*_anon_NVivo.docx` with the conversion in the next section. Write the project into `<anonymised>` (GenIFER: `GenIFER_PSTs.qdpx`), and carry existing coding onto it with `qdpx-auto-code`'s `transfer` between the two anonymised projects.
- **Do not build the identifiable project.** The researcher's `5_UpdateWeb.bat` (called `4_UpdateWeb.bat` until 19 November 2026) (in his AnonTranscripts folder) builds it, transfers the coding to it, rebuilds the site and links the recordings. When the anonymised project is ready, tell him to run it.

## Interview projects from the anonymise-first pipeline

When the corpus is interview transcripts prepared by `anonymise-transcripts` and `nvivo-transcript`, two projects are built, and they take their text from different places. `<transcripts>` is the folder holding the original Zoom `.vtt` files and recordings.

| Project | Its text comes from | May an AI read it? |
|---|---|---|
| anonymised | `<transcripts>/anonymised/` only (the `*_anon.vtt` files and what is built from them) | yes |
| identifiable | `<transcripts>/identifiable/` (the `*_NVivo.docx` twins) | never |

**The anonymised transcripts are in `<anonymised>`, the separate folder beside the one holding the originals (see The lock above).** That is the only place to look for them. Everything directly in `<transcripts>` is identifiable (raw `.vtt`, recordings, `Anonymisation_Table.xlsx`, `Anonymisation_Review.xlsx`, `audit/`, `backups/`, `identifiable/`), whatever a file is called. Older projects left look-alike files such as `*_NVivo_anon.docx` there: do not take anonymised text from the parent folder.

Building or rebuilding the **anonymised** project:

1. Count the `*_anon.vtt` files in `<transcripts>/anonymised/`. If an interview that should be in the project has none there, stop and say so; the `anonymise-transcripts` skill makes it. Do not fall back to a file in `<transcripts>`.
2. The table form of each is made by `nvivo-transcript` (`nvivo_build.py build <transcripts>/anonymised ...`), which writes `*_anon_NVivo.docx`.
3. Turn those into source texts, one paragraph per turn in the form `hh:mm:ss Speaker: words`, in a folder of their own (`<source_root>/<Set name>/`):

   ```python
   import docx, glob, os, re
   SRC = '<folder of *_anon_NVivo.docx built from <transcripts>/anonymised/>'
   OUT = '<source_root>/<Set name>'
   os.makedirs(OUT, exist_ok=True)
   for f in sorted(glob.glob(os.path.join(SRC, '*_anon_NVivo.docx'))):
       turns, words = [], {}
       for row in docx.Document(f).tables[0].rows[1:]:
           ts, speaker, said = [' '.join(c.text.split()) for c in row.cells[:3]]
           if re.match(r'\d\d:\d\d:\d\d', ts):
               turns.append('%s %s: %s' % (ts[:8], speaker, said))
               words[speaker] = words.get(speaker, 0) + len(said)
       pseudonym = max((s for s in words if not s.startswith('[')), key=lambda s: words[s])
       open(os.path.join(OUT, 'PST_%s.txt' % pseudonym), 'w', encoding='utf-8').write('\n\n'.join(turns) + '\n')
   ```

   Sources are named by pseudonym (change the `PST_` prefix to suit the participant group).
4. Set `source_root` to that folder. Never point `source_root`, `category_subpath` or `input_qdpx` of the anonymised build at `<transcripts>` itself or at `identifiable/`.

The **identifiable** project is built the same way from `<transcripts>/identifiable/` using the conversion in the `qdpx-media-sync` skill. Run that by script on the user's computer, print only file names and turn counts, and never open its text or its `.qdpx`.

Adding interviews to projects that already exist:

- `build_qdpx.py` cannot add a source to an existing project. Rebuild each project from its folder of source texts, then carry the coding across with `qdpx-auto-code`'s `transfer`: first from the old coded anonymised project onto the new uncoded anonymised one, and, after any new coding, from the coded anonymised project onto the new uncoded identifiable one.
- A build with an empty `codes` list fails XSD validation (an empty `<Codes>` element is not allowed). For a project that is to start uncoded, give one placeholder code, then remove the whole `<CodeBook>` element from `project.qde` in the output and validate again.

## v1.3 features in detail

### preserve_user_codings (re-iterate mode)

When you've imported a build into NVivo and done manual coding, you can carry that work forward into a successor build by setting `"preserve_user_codings": true` in the re-iterate spec. The script reads every `PlainTextSelection` in the input, distinguishes script-emitted from user-emitted by the v1.3 marker prefix `__qdpx_v1.3__`, and re-emits user codings against the new codebook by one of three strategies:

- `merge_by_code_name` (default) — match preserved codings to new codes by code-name.
- `merge_by_code_path` — stricter; match by full path so renamed parents do not coalesce.
- `copy_all_to_orphan_node` — most conservative; route everything under a "Carried-forward (orphaned)" code group for manual re-distribution.

User codings whose original code-name does not exist in the new codebook are routed to the orphan node, never lost silently. Pre-v1.3 PlainTextSelections (which lack the marker) are conservatively classified as user-emitted.

### Optional spaCy lemma matching

Set `"tokeniser": "spacy"` at the top of any spec, and use `left_lemmas` / `right_lemmas` (proximity codes) or `lemma_phrases` (phrase codes) in leaf code specs. spaCy is loaded lazily — the regex-default workflow has no new dependency. Surface-form `left_stems` / `right_stems` and regex `patterns` continue to work in spaCy mode (matched against the surface text), so a leaf may mix lemma and surface-form matching.

The methodology caveat: this matcher uses spaCy's vanilla `token.lemma_`. The corpus-linguistic LancsBox X pipeline uses spaCy with custom POS-aware lemma collation rules. v1.3's spaCy mode reduces but does not eliminate the calibration gap with LancsBox; for measurement-grade frequency comparisons, the LancsBox pipeline remains authoritative.

## The augmentation workflow

(unchanged from v1.2; see Steps 0–5 below.)

### Step 0 — Confirm scope, read the references, inspect the input

1. Confirm the input `.qdpx`. Default to a file named in the user's request; otherwise ask which `.qdpx` to use.
2. Read all three reference files in `references/`.
3. Run `inspect_qdpx.py` on the input file. Capture: source counts by type, existing top-level code groups, existing variables and namespace prefix, user GUIDs.
4. Present a brief summary to the user. Do not propose specific additions yet.

### Step 1 — Elicit the augmentation intent

Ask the user what to add. Cover the augmentation patterns explicitly (see `references/augmentation-patterns.md`). The user may want one, several, or all combined in a single pass.

### Step 2 — Draft the spec and present for sign-off (mandatory gate)

Construct a JSON spec following the templates in `references/augmentation-patterns.md`. Present it to the user with three questions:

1. Are the proposed additions complete and correctly named?
2. For pre-coding: how restrictive should matching be (token padding, stem set, proximity window)? **In v1.3, also: regex tokeniser or spaCy lemmas?**
3. For case classification: should derived attributes be added, and how should multi-value source fields be collapsed?

Do not run the build before sign-off.

### Step 3 — Run the pipeline

```bash
python3 <skill-base>/scripts/qdpx.py <spec.json>
```

(Or call `augment_qdpx.py` / `build_qdpx.py` directly for advanced cases.)

### Step 4 — Independent validation pass (mandatory before reporting completion)

```bash
python3 <skill-base>/scripts/validate_qdpx.py <output.qdpx>
```

### Step 5 — Report to the user

Brief summary: path to the new `.qdpx` (if the script warned that it is inside a web-served directory, say so and recommend moving it); counts of additions; confirmation the original file is untouched; methodological flags worth recording in the user's manuscript; reminder to import into a *fresh* NVivo project for testing first. **For NVivo 15.3, if the input was PDFSource-based, warn about the known PDFSource round-trip defect.**

### Step 6 — Hand-off for sharing (when the user wants others to read the result)

The usual next step is `qdpx-to-website`, which renders the `.qdpx` as a browsable site. Carry these defaults across:

- Keep the `.qdpx` outside the web root. `build_site.py` reads it from any path; it does not need to sit in the site's `sources/` folder.
- For confidential corpora (e.g. HREC-restricted transcripts), enable the site's password gate *before* the first publish. Give named researchers their own logins where the ethics approval limits access to them.
- Passwords go into `site.json` only as bcrypt hashes (`qdpx-to-website/scripts/hash_password.py`), never as plaintext.

## Examples

### Example 1 — Add a code group with children
User: "Add a code group called 'Leadership types' with children Servant, Transformational, Catholic, Spiritual."

### Example 2 — Pre-code by phrase
User: "For each leadership-type code, find every passage where the literal phrase appears and code it."

### Example 3 — Targeted Proximity Querying
User: "Code passages where 'leader*' and 'defin*' appear within 50 words of each other."

### Example 4 — Case classification from spreadsheet
User: "Add a Study case classification populated from my SS spreadsheet…"

### Example 5 — Fresh build from .txt corpus
User: "I have a folder of .txt files organised by Christianity / Islam / Other; build me a REFI-QDA project."

### Example 6 — Add a Set
User: "Group my corpus into Catholic / Anglican / Pentecostal sets…"

### Example 7 — Build-then-augment in one pass (v1.3)
User: "Build me a TextSource project from the corpus AND immediately layer the v4-style corpus-linguistic codings on top." → `mode: "build+augment"` with `build` and `augment` blocks.

### Example 8 — Preserve manual codings across rebuilds (v1.3)
User: "I've been coding in NVivo on top of v4. Rebuild as v5 with my new codebook but keep my manual codings." → `mode: "reiterate"`, `preserve_user_codings: true`.

### Example 9 — Lemma-based proximity (v1.3)
User: "Match `leader ~ define` by lemma rather than stem." → `tokeniser: "spacy"`, `left_lemmas: ["leader","lead"]`, `right_lemmas: ["define","definition"]`.

## Common pitfalls to avoid

- **Do not add PlainTextSelection elements at the root of a PDFSource.** They must go inside the `<Representation plainTextPath="…">` child. The script handles this.
- **Do not skip text-payload sanitisation.** Form-feed (0x0C) and other XML-1.0-illegal control chars left from PDF extraction will cause NVivo to reject the file with a fatal "Invalid XML character" error.
- **For NVivo 15.3, prefer TextSource over PDFSource** for any new build.
- **Do not use the existing `PDFs metadata:` variable namespace for case-level attributes.** That prefix marks NVivo's File Classification.
- **Do not assume Python's `str(True)` produces a valid Boolean.** REFI-QDA requires literal `true` / `false` (lowercase).
- **Do not skip the XSD validation step.**
- **Do not modify existing PlainTextSelections, Codings, or Variables in augment mode.** All operations are additive. (Re-iterate mode is different — it rebuilds, but `preserve_user_codings` keeps user work intact.)
- **Do not pre-compute coded segments for a code group without first checking the leaf code names match what the user expects.**
- **(v1.4) Do not write the output `.qdpx` into a website directory** (e.g. a `qdpx-to-website` site's `sources/`). It contains the full corpus; the scripts warn when the path looks web-served.
- **(v1.3) Do not assume spaCy lemmas equal LancsBox lemmas.** Document the calibration gap in the methodology section of any paper that uses both.

## Token management

For large `.qdpx` files (>50 MB, >10K coded segments), strategies:

- Pipe `inspect_qdpx.py` output through `--summary` to suppress per-code listings.
- Use `precoder.py --counts-only` to see hit counts per pattern without listing spans.
- Delegate per-corpus augmentation to subagents.

## Cleanup

- Delete temporary spec JSON files after successful builds.
- Use `rm` (cross-platform) rather than `del`.
- **(v1.4)** The scripts' temporary working folders hold a full copy of the corpus text; they are now removed on every exit, including failures. Also delete any scratch copies *you* make of a confidential corpus (test builds, extracted `.txt` payloads) once they are no longer needed.

## Validation checklist

Before reporting an augmentation or build as complete, verify:

- [ ] The three reference files were read at session start.
- [ ] `inspect_qdpx.py` was run on the input (augmentation only) and the result reviewed.
- [ ] The spec was presented to the user for sign-off before any build was run.
- [ ] `qdpx.py` (or augment/build) exited zero (XSD validation passed before write).
- [ ] `validate_qdpx.py` was run on the output file and exited zero.
- [ ] The original `.qdpx` (if any) is unmodified (file size and modification time match the pre-augmentation state).
- [ ] The output `.qdpx` is at the path specified in the spec, and not inside a web-served directory (or the user has been told to move it).
- [ ] Bundled `.txt` payloads in the output ZIP have zero XML-1.0-illegal control characters.
- [ ] The user has been advised to test-import into a *fresh* NVivo project before relying on the output.
- [ ] For NVivo 15.3 specifically, the user has been informed about the PDFSource round-trip defect if relevant.
- [ ] **(v1.3)** When `preserve_user_codings` was used, the carry-forward summary (preserved/by_name/by_path/orphaned) was reported.
- [ ] **(v1.3)** When `tokeniser: "spacy"` was used, the spaCy + model version was recorded in the project's Description memo.

## Changelog

### v1.4.1 (November 2026)

- **Docs** New section on interview projects from the anonymise-first pipeline: anonymised transcripts are read only from the child folder `anonymised` of the folder holding the originals; how to make the anonymised project's source texts from them; how to add interviews to existing projects; and the empty-`codes` validation failure with its workaround.

### v1.4.0 (September 2026)

- **Fixed (data exposure)** `precoder.compute_matches()` never deleted its temporary folder, and `augment_qdpx.py` deleted its folder only when a run succeeded. Each run therefore left a full copy of the corpus text in the system temp directory: one per successful augment with pre-coding, two per failed one (measured). On Windows, `%TEMP%` is never cleared automatically, so confidential transcripts accumulated there. Both folders are now removed on every exit, including errors.
- **Added** `scripts/output_guard.py`: `build_qdpx.py` and `augment_qdpx.py` warn when `output_qdpx` is under a web root (`/var/www`, `public_html`, …) or next to site files (`.htaccess`, `gate.php`, `index.html`). This comes from a project saved into its website's `sources/` folder.
- **Docs** New Step 6: the hand-off to `qdpx-to-website` with its security defaults. Added a web-root pitfall, a confidential-scratch cleanup note, and a checklist item.

### v1.3.2 (August 2026)

- **Fixed (fatal)** `build_qdpx.py` emitted `<Variables>` and `<Cases>` *after* `<Sources>` whenever a `case_classification` was supplied, violating the fixed `ProjectType` sequence (`Users, CodeBook, Variables, Cases, Sources, Notes, Links, Sets, Graphs, Description, NoteRef`). XSD validation failed and the build aborted with an "element is not expected" error, so **the fresh-build pipeline could not produce a classified project at all**. The root element's children are now stable-sorted into canonical order immediately before serialisation, which also future-proofs the writer against any later reordering of the emit calls.

### v1.3.1 (May 2026)

- **Fixed** all four JSON spec readers (`precoder.py`, `build_qdpx.py`, `augment_qdpx.py`, `qdpx.py`) now open with `encoding='utf-8-sig'`. Windows PowerShell 5.x's `Out-File -Encoding utf8` writes a UTF-8 byte-order mark that previously caused `json.load` to fail with "Expecting value: line 1 column 1". Spec files authored in any environment (PowerShell with or without BOM, Unix shells, hand-edited UTF-8) now load identically.

### v1.3.0 (May 2026)

- **Added** `scripts/qdpx.py` — unified dispatcher script for build / augment / reiterate / build+augment pipelines. Replaces the bespoke scripting that v4-style corpus-linguistic translations required, by composing build+augment in one pass.
- **Added** `preserve_user_codings` mode in `build_qdpx.py` re-iterate — carries every PlainTextSelection forward from a user-edited input `.qdpx`, mapped to the new codebook by code-name (default), code-path, or via an orphan node. Distinguishes script-emitted from user-emitted codings via the new `__qdpx_v1.3__` selection-name marker; pre-v1.3 selections are conservatively classified as user-emitted.
- **Added** `scripts/lemma_matcher.py` and optional `tokeniser: "spacy"` mode in build/augment/precoder. Adds `left_lemmas` / `right_lemmas` / `lemma_phrases` fields to leaf code specs. Lazy-loaded; spaCy is not a hard dependency for the regex-default workflow. Methodology caveat (vanilla spaCy lemmas vs LancsBox POS-aware collation) documented in `nvivo-import-quirks.md`.

### v1.2.0 (May 2026)

- **Added** TextSource pre-coding support to `augment_qdpx.py` — the augmentation pipeline now detects source type and emits PlainTextSelections directly under TextSource (or inside Representation for PDFSource), so additive runs work on TextSource-only projects produced by `build_qdpx.py`.
- **Added** TextSource awareness to `precoder.py` — `compute_matches()` now reads plainTextPath from the TextSource itself (when applicable) and from the Representation child (for PDFSource), so the same precoding spec works against either source type.
- **Added** proximity-method codes to `build_qdpx.py` — leaf code specs may now use `method: "proximity"` with `left_stems`, `right_stems`, and `max_token_distance`, in addition to the existing `method: "phrase"` with `patterns`.
- **Added** re-iterate mode to `build_qdpx.py` — supplying `input_qdpx` reads each TextSource and its bundled .txt payload from a previous build, preserves source GUIDs across the iteration, and recovers category-membership from the existing Sets.

### v1.1.0 (May 2026)

- **Added** `scripts/build_qdpx.py` for fresh TextSource-only `.qdpx` builds from a folder-of-folders of `.txt` files.
- **Added** Pattern 5: Sets (categorised source groupings via `<Set><MemberSource/></Set>`).
- **Added** XML-1.0 character sanitisation in both `augment_qdpx.py` and `build_qdpx.py`.
- **Documented** in `references/nvivo-import-quirks.md`: the NVivo 15.3 PDFSource round-trip defect.
- **Fixed** doc errors in `references/refi-qda-structure.md` re. canonical Case child order, PDFSource child sequence, top-level Project sequence.
- **Fixed** `inspect_qdpx.py` crash on projects without `<Variables>` / `<Cases>` / `<CodeBook>`.

### v1.0.0 (April 2026)

- Initial release: augmentation patterns 1-4 (code groups, case classification, phrase pre-coding, proximity pre-coding).