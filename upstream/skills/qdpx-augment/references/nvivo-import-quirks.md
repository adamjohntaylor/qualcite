# NVivo 15 Import Quirks

These are empirically-discovered NVivo for Windows 15.x import behaviours that don't appear in the REFI-QDA specification. They were determined by importing handcrafted `.qdpx` files into NVivo 15.3 and observing what happened. Most of them are forward-compatible — i.e., the spec doesn't forbid the alternative behaviour, but NVivo does the more conservative thing.

## CRITICAL: bundled .txt payloads are XML-1.0 character-validated on import

The single most consequential gotcha discovered to date. When NVivo's REFI-QDA importer reads a bundled plain-text file referenced via `plainTextPath="internal://<guid>.txt"`, it runs the bytes through XML 1.0 character validation — even though the file is technically a separate text payload, not part of the XML stream.

XML 1.0 permits only a restricted character set:

- `#x9` (TAB), `#xA` (LF), `#xD` (CR)
- `#x20–#xD7FF`
- `#xE000–#xFFFD`
- `#x10000–#x10FFFF`

Everything else — most C0 control characters (0x00–0x1F), surrogate halves, and the two non-character codepoints U+FFFE/U+FFFF — is forbidden. PDF→text extraction commonly leaves form-feed (`0x0C`) characters at page boundaries, plus occasional vertical tabs, NULs, or other control chars. NVivo's importer rejects these with an error like:

> Conversion Failed
> XML Validation failed with error: '', hexadecimal value 0x0C, is an invalid character. Line 29, position 4.

The error is fatal — the import is aborted.

**Both `augment_qdpx.py` and `build_qdpx.py` sanitise text payloads before bundling**: they strip every codepoint outside XML 1.0's permitted set. If you build any tool that emits a `.qdpx` whose text payloads have any non-NVivo origin (PDF text extraction, OCR output, transcripts from third-party services, etc.), apply the same sanitisation or NVivo will reject the file at import.

## CRITICAL: NVivo 15.3 PDFSource round-trip can fail silently

Empirically observed (May 2026, NVivo 15.3.1+) on a project with 86 PDFs, 95 cases, and a substantial autocoded-themes codebook: NVivo cannot re-import its own freshly-exported `.qdpx` into a new blank project. The codebook structure imports correctly (codes appear in the navigator), but every code shows zero files / zero references — none of the codings survive the round-trip. The same project re-exported and re-imported reproduces the failure consistently.

This was definitively confirmed by exporting from NVivo and re-importing without any third-party modification: same failure. The augment script is exonerated as the cause. The defect is in NVivo's REFI-QDA importer for PDFSource-laden projects.

The TextSource path does not exhibit this defect. A `.qdpx` built with TextSource-only sources, with `plainTextPath` pointing into the bundled `Sources/` directory, round-trips cleanly into NVivo 15.3 — codings appear, code stripes render in the text view, and Sets translate to NVivo's Sets navigator.

**Recommendation for fresh builds**: prefer TextSource over PDFSource when constructing a new `.qdpx` for NVivo 15.3. Use `build_qdpx.py` rather than augmenting an existing PDFSource-based export. If you need PDF rendering inside NVivo for a particular file, you can attach the PDF separately within NVivo after import; the analytical structure (codes, codings, classifications) is what the round-trip cannot reliably preserve, and TextSource preserves it.

If you need to augment an existing PDFSource-based project on top of this NVivo defect, expect the augmentation to be visible only on the script-emitted PlainTextSelections in the Representation, and only intermittently — full reliability requires the TextSource pipeline.

## Classification namespacing

NVivo distinguishes File Classifications from Case Classifications even though REFI-QDA Variables are project-wide. The distinction is inferred at import time from:

1. Where the `<VariableValue>` elements sit (Source vs Case).
2. The `name` attribute prefix on the `<Variable>` element (`<Classification>:<Attribute>` form).

If a variable has VariableValue children on both Sources and Cases, NVivo treats the *prefix* as authoritative for which classification UI it appears under, but the values are parsed for both. This produces double-classified attributes that are confusing to manage in the UI.

**Practical consequence**: do not reuse a variable that is currently bound to a File Classification (e.g., `PDFs metadata:Religion`) by adding VariableValue children on Cases. Instead, declare a new variable with a different prefix (e.g., `Study:Religion`) and populate Cases against it.

## Boolean serialisation

`BooleanValue` element text content must be the lowercase strings `true` or `false`. NVivo silently drops the value if it sees `True`, `1`, `0`, `yes`, `no`, or capitalised forms. The XSD doesn't enforce this; NVivo does.

## Integer parsing

`IntegerValue` text content must be parseable by `Integer.Parse(invariant)`. Trailing decimals (`2011.0`), thousand separators (`2,011`), and surrounding whitespace cause silent drops. The augment script's `add_var_value()` coerces via `int(value)` and skips on failure.

## Empty Description elements

REFI-QDA permits `<Description/>` (self-closing, empty). NVivo accepts both empty and populated. When generating new selections, emitting `<Description/>` (no text content) is correct and conventional.

## Element ordering on Source / Case / Representation

The XSD defines child element order via `<xs:sequence>`. NVivo enforces this strictly: out-of-order children produce import failures with the message "Invalid file" and no line number.

Required orders:

- **TextSource children**: `Description`, `PlainTextContent?`, `PlainTextSelection*`, `Coding*`, `NoteRef*`, `VariableValue*`.
- **PDFSource children**: `Description`, `PDFSelection*`, `Representation?`, `Coding*`, `NoteRef*`, `VariableValue*`.
- **Case children**: `Description`, `CodeRef*`, `VariableValue*`, `SourceRef*`, `SelectionRef*`.
- **Representation children**: `Description?`, `PlainTextSelection*`, `Coding*`, `NoteRef*`, `VariableValue*` (Representation uses TextSourceType).
- **PlainTextSelection / PDFSelection children**: `Description`, `Coding*`, `NoteRef*`.
- **Coding children**: `CodeRef` (exactly one), `NoteRef*`.

The augment script appends new children at the end of the relevant container, which preserves order if the existing container already has its children in the canonical sequence (which NVivo's exports always do).

## Code GUID resolution

CodeRef elements bind to codes by `targetGUID`, not by name. If you delete a Code element from the project and a Coding still references its GUID, NVivo's import drops the orphaned Coding silently. The augment script does not delete codes, so this is only a concern if you manually edit the codebook outside the script.

## File names inside the ZIP

`internal://` paths in `project.qde` are case-sensitive and must match the file names inside `Sources/` exactly. NVivo on Windows stores them mixed-case (`Sources/<lowercase-uuid>.pdf`). When constructing a new `.qdpx`, preserve the original case.

## ZIP compression method

NVivo accepts both `STORED` (no compression) and `DEFLATE`. The augment and build scripts use `DEFLATE` to keep the file size comparable to NVivo's exports. Some other CAQDAS tools (notably older ATLAS.ti versions) require `STORED`; if a file needs cross-tool portability, check the recipient.

## Re-import into the SAME project

NVivo 15's "Import Project" feature imports the contents of a `.qdpx` into a target project. There are two modes:

1. **New blank project**: import becomes the entire project. Behaviour is well-tested on TextSource projects; *unreliable on PDFSource-laden projects* per the warning above.
2. **Existing project (merge)**: import is merged with existing content. Code GUIDs are matched: if a code in the import has the same GUID as a code in the target, they're treated as the same code and the import's Codings get attached to the target's instance. Same-name-but-different-GUID codes get duplicated. The matching is by GUID, not name.

**Practical consequence**: build the `.qdpx` from `.txt` files, import into a fresh blank project, then continue work natively in NVivo. Do not merge multiple builds into the same project — each build generates fresh GUIDs for the same logical content, and the merge would produce duplicates.

## PlainTextSelection on PDFSources

The `Representation` child of a PDFSource exists specifically to hold PlainTextSelections that point into the extracted plain-text version of the PDF. NVivo's UI displays these as text-search-style highlights (yellow background, codable like any other). PlainTextSelections placed at the PDFSource root (not inside `Representation`) are accepted by the XSD but silently ignored by NVivo on import.

The augment script always places PlainTextSelections inside `Representation`. If you ever extend the script, preserve this rule.

## Long Description text

The `<Description>` element at the project root is displayed in NVivo's project properties panel. It accepts arbitrarily long text but the UI truncates display at roughly 4000 characters (the full text remains intact in the file). For methodology memos longer than that, paginate or split into multiple paragraphs and accept that the UI will show only the first ~4000 chars.

## Validation as a necessary-but-not-sufficient gate

XSD validation against `Project.xsd` catches structural errors but not the NVivo-specific behaviours above. A file that passes XSD may still:

- Have its case attributes silently dropped (Boolean format wrong).
- Have its pre-coded selections silently dropped (PlainTextSelection at PDFSource root instead of inside Representation, OR the entire codebase silently lost on PDFSource round-trip in NVivo 15.3).
- Be rejected at import with an opaque "Invalid file" error (out-of-order children, or XML-1.0-illegal characters in bundled text payloads).

The script's structural rules are designed to avoid all of these. If you extend the script, always test by importing into a fresh NVivo blank project before relying on the augmentation as production work — and run the test on TextSource output rather than PDFSource for NVivo 15.3.


## v1.3 — spaCy lemma matcher: calibration vs LancsBox

The v1.3 spaCy lemma matcher (`tokeniser: "spacy"`) uses spaCy's vanilla `token.lemma_` output. The corpus-linguistic LancsBox X 5.5.1 pipeline used in the FBLIE manuscripts uses spaCy with custom POS-aware lemma collation rules (e.g., disambiguating `lead_VERB` from `lead_NOUN`). The two pipelines therefore yield *similar but not identical* lemma counts.

For the FBLIE corpus the practical implications are:

- Verb/noun homographs (`lead`, `service`, `leader`/`leadership`) may be aggregated differently. `lead` as a noun (e.g., in *the lead role*) collapses to lemma `lead`; LancsBox's POS-aware version keeps it separate from `lead` the verb.
- Religious/educational vocabulary occasionally lemmatises idiosyncratically. *Catholicism* lemmatises to *Catholicism* (different headword from *Catholic*); *evangelisation* may collapse or not depending on the spaCy model version. Document the concrete model version (`spacy_model` field) in your manuscript's methodology section.
- For measurement-grade frequency comparison across corpora, the LancsBox pipeline remains authoritative. The v1.3 spaCy mode is for *navigable evidence* in NVivo — it lets you click into the actual passages that the lemma rule selected, but its precise frequency totals should not be cross-cited against LancsBox's without explicit calibration.

## v1.3 — preserve_user_codings: classification heuristic

When carrying user codings forward across re-iterations, v1.3 distinguishes script-emitted from user-emitted PlainTextSelections by the v1.3-introduced selection-name marker prefix `__qdpx_v1.3__`. Build / augment runs from v1.3 onward stamp this marker on every script-emitted PlainTextSelection.

Pre-v1.3 selections lack the marker. The `_read_sources_from_qdpx` helper conservatively classifies any unmarked selection as user-emitted, which means a re-iterate run on a v1.2-output `.qdpx` will carry forward *every* PlainTextSelection — including the script-emitted ones. The pragmatic mitigation is to either (a) regenerate the script-emitted codings from the new spec and let the carry-forward duplicate them, then de-duplicate inside NVivo; or (b) for clean reproducibility, regenerate the input-side `.qdpx` once with v1.3 (no codebook change) so all script-emitted selections gain the marker, then proceed with the real re-iteration.
