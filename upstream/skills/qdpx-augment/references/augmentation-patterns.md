# Augmentation Patterns

This skill supports four augmentation patterns. Each is a section in the augmentation spec JSON. A spec may include any combination; a single `augment_qdpx.py` invocation runs them all in dependency order (variables → codes → case attribute values → pre-coded selections → memo).

## Spec envelope

Every spec begins with the input/output envelope:

```json
{
  "input_qdpx":  "/absolute/path/to/source.qdpx",
  "output_qdpx": "/absolute/path/to/source_augmented.qdpx",
  "user_guid":   "auto",   // "auto" picks the most-recently-active user from the input
  "memo":        "Optional methodology memo appended to the project Description"
}
```

The four pattern sections (`code_groups_to_add`, `case_classification`, `precoding`, `description_append`) sit at the top level alongside the envelope.

## Pattern 1 — Add code groups and child codes

```json
"code_groups_to_add": [
  {
    "name": "Leadership types",
    "is_codable": false,
    "children": [
      {"name": "Servant leadership",          "is_codable": true},
      {"name": "Catholic leadership",         "is_codable": true},
      {"name": "Transformational leadership", "is_codable": true}
    ]
  }
]
```

Rules:

- A group is added only if no top-level code with the same `name` already exists. This keeps the operation idempotent across re-runs.
- Children may themselves have `children`; nesting is permitted to arbitrary depth.
- `is_codable: true` makes a code receivable of selections; `false` makes it a folder-only group. NVivo permits both, but a group code with children is conventionally non-codable.
- To add codes *under an existing parent*, use `code_subtree_to_add` instead:

  ```json
  "code_subtree_to_add": [
    {
      "parent_path": ["Faith-based leadership def"],
      "children": [
        {"name": "Conceptualist definitions", "is_codable": true},
        {"name": "Operational definitions",   "is_codable": true}
      ]
    }
  ]
  ```

  `parent_path` is the chain of names from a top-level code down to the parent. The script resolves it case-sensitively. If any path element is missing, the script logs an error and skips that subtree.

## Pattern 2 — Case classification populated from a spreadsheet

```json
"case_classification": {
  "name_prefix":   "Study",
  "spreadsheet":   "/path/to/spreadsheet.xlsx",
  "sheet":         "list of studies",
  "case_id_column": "Filename",
  "case_id_format": "03d",
  "case_name_pattern": "^(\\d{3})",
  "variables": [
    { "name": "Title",       "ss_column": "Title",       "type": "Text" },
    { "name": "Year",        "ss_column": "Year",        "type": "Integer" },
    { "name": "Country",     "ss_column": "Country",     "type": "Text" },
    { "name": "Religion",    "ss_column": "Religion",    "type": "Text" },
    { "name": "Methodology", "ss_column": "Methodology", "type": "Text" },

    { "name": "Country_Clean", "type": "Text",
      "derive": "replace_map", "from": "Country",
      "map":   { "Malasia": "Malaysia", "Australia & NZ": "Australia & New Zealand" } },

    { "name": "Religion_Primary", "type": "Text",
      "derive": "primary_category", "from": "Religion",
      "values": ["Christianity", "Islam", "Judaism"],
      "fallback_single": null,        // if exactly one value matches: use it
      "fallback_multi":  "Multiple",  // if multiple match: use this label
      "fallback_none":   null         // if none match: leave blank
    },

    { "name": "Has_Christianity", "type": "Boolean",
      "derive": "has_token", "from": "Religion", "token": "Christianity" },
    { "name": "Has_Islam",        "type": "Boolean",
      "derive": "has_token", "from": "Religion", "token": "Islam" },
    { "name": "Has_Judaism",      "type": "Boolean",
      "derive": "has_token", "from": "Religion", "token": "Judaism" }
  ]
}
```

Behaviour:

1. Variables are added to the project's `<Variables>` element with names prefixed `<name_prefix>:<name>` (e.g., `Study:Religion`). Existing variables with the same prefixed name are reused, not duplicated.
2. The spreadsheet is read; rows are indexed by `case_id_column` (formatted per `case_id_format` — `03d` zero-pads to 3 digits).
3. Each existing Case in the project is matched to a spreadsheet row by extracting an ID from the case name using `case_name_pattern` (a regex with a single capture group).
4. For each matched case, VariableValue elements are added under the Case for every spec variable that has a non-empty value.
5. Derived variables are computed from the source `from` column:
   - `replace_map`: applies a literal `original → replacement` mapping; values not in the map pass through verbatim.
   - `primary_category`: tests how many of `values` appear in the source string. If one matches, use that one (or `fallback_single` if specified); if many match, use `fallback_multi`; if none match, use `fallback_none`.
   - `has_token`: emits Boolean true if the `token` appears as a word-boundary match in the source string, else false.

Idempotency: cases that already have any Study-namespace variable values are skipped. To force a refresh, delete those values from the input first (or use a different `name_prefix`).

## Pattern 3 — Pre-code by phrase

```json
"precoding": [
  {
    "code_path": ["Leadership types", "Servant leadership"],
    "method":    "phrase",
    "patterns":  [ "\\b(?:servant|service)\\s+leadership\\b" ],
    "case_sensitive": false,
    "context_padding_tokens": 10,
    "merge_overlapping": true,
    "selection_name": "Phrase_match:Servant leadership"
  }
]
```

Behaviour:

1. For each PDFSource, opens the embedded plain-text payload (`Representation.plainTextPath`).
2. Tokenises with the regex `[A-Za-z][A-Za-z'\-]*` (matches alphabetic words including hyphenated and apostrophised forms; ignores punctuation and numbers).
3. Runs each `pattern` against the full text. For each match, identifies the token range covering the match.
4. Pads the range by `context_padding_tokens` on each side (default 10) so the coded passage gives readable context, not just the bare phrase.
5. Merges overlapping spans (default true). Two matches whose padded windows overlap collapse into a single Selection.
6. Emits a PlainTextSelection inside the source's Representation, with a Coding child referencing the target code's GUID.

The `code_path` is resolved by walking from the project root through the named ancestors (case-sensitive). For codes at the top level, `code_path` is a single-element list; e.g., `["Faith-based leadership def"]`. Use `code_name` instead of `code_path` if the code name is globally unique:

```json
{ "code_name": "Faith-based leadership def", "method": "...", ... }
```

The `selection_name` attribute is stamped onto every emitted PlainTextSelection's `name` attribute. NVivo displays it in the selection list. Use distinctive prefixes (`TPQ:…`, `Phrase_match:…`) so script-injected selections can be identified later if you need to remove or replace them.

## Pattern 4 — Pre-code by proximity (TPQ)

```json
"precoding": [
  {
    "code_name": "Faith-based leadership def",
    "method":    "proximity",
    "left_stems":  [ "leader","leaders","leadership","leading","led","lead" ],
    "right_stems": [ "define","defined","defining","definition","definitions","defines","definitional" ],
    "max_token_distance": 50,
    "context_padding_tokens": 10,
    "merge_overlapping": true,
    "selection_name": "TPQ:leader~50~defin"
  }
]
```

Behaviour:

1. Tokenises each source text identically to the phrase method.
2. Identifies token positions matching any item in `left_stems` and any item in `right_stems` (case-insensitive, exact-token match — *not* substring; a stem like `leader` matches the token `leader` but not `leaderless`).
3. For each pair of (left position, right position) within `max_token_distance` of each other, emits a candidate span covering both positions (with padding).
4. Merges overlapping spans.
5. Emits PlainTextSelections coded to the target code.

For *substring* stem matching (the classic Acrobat `leader*` wildcard semantics), expand `left_stems` to include explicit forms: `["lead","leads","leader","leaders","leadership","leaderless","leading","led",...]`. The script does not implement live wildcard matching — explicit stem lists are more auditable for a published methodology section.

For *broadened* TPQ (the version that includes conceptual analogues), expand `right_stems`:

```json
"right_stems": [
  "define","defined","defining","definition","definitions","defines","definitional",
  "concept","concepts","conceptual","conceptualised","conceptualized","conceptualise","conceptualize",
  "meaning","meanings","meant",
  "understanding","understandings","understood",
  "characterise","characterize","characterised","characterized","characterisation","characterization"
]
```

This is materially more permissive than strict TPQ. Document the choice in the manuscript's methodology section.

## Pattern 5 — Sets (categorised source groups)

```json
"sets_to_add": [
  {
    "name": "Christianity",
    "member_sources": ["008 Stanley2022", "012 VanBavel2024", "014 Bernardo2024"]
  },
  {
    "name": "Islam",
    "member_sources": ["004 Waghid2014", "005 Ivermee2014"]
  }
]
```

Behaviour:

1. Each Set creates a `<Set>` element under the project's `<Sets>` (creating the container if absent, in the canonical position between `<Sources>` and `<Description>`).
2. `member_sources` is a list of Source `name` attributes; the script resolves each to a Source GUID and emits a `MemberSource` reference. Names that don't resolve are silently skipped (use `inspect_qdpx.py` to confirm names match).
3. NVivo displays Sets in a navigator pane separate from the codebook hierarchy — useful for category-based filtering and queries that cut across sources.
4. Sets are additive and idempotent: a Set with a name that already exists in the project is skipped (re-runs are safe).

Sets can also hold `MemberCode` and `MemberNote` references in the REFI-QDA spec; the script currently emits only `MemberSource`. Extend the script if you need the others.

## Description append

```json
"description_append": "On 2026-05-01, the project was augmented with: (a) a Study case classification, (b) sixteen leadership-type codes pre-coded from phrase matches, (c) a broadened TPQ pre-coding of Faith-based leadership def. See companion methodology document for full provenance."
```

Free-text memo appended (not replacing) the project's existing Description. Use this to record the methodological provenance of every augmentation pass; it travels with the file and surfaces in NVivo's project properties panel.


## Note: build_qdpx.py uses the same patterns

The fresh-build pipeline `scripts/build_qdpx.py` accepts the same `phrase` and `proximity` matching at the leaf-code level — see `method`, `patterns`, `left_stems`, `right_stems`, `max_token_distance`, `context_padding_tokens`. The build script's spec is documented in the script's own docstring; the matching semantics are identical to the augmentation pipeline's `precoding` patterns.

`build_qdpx.py` also supports a re-iterate mode: supplying `input_qdpx` instead of (or alongside) `source_root` reads each TextSource and its bundled .txt payload from a previous build, preserves source GUIDs across the iteration, and recovers category-membership from existing Sets. This is the recommended way to iterate on a codebook without re-staging the corpus.

## Combining patterns

A single spec may use any subset of the five patterns. Execution order inside `augment_qdpx.py`:

1. Bundled .txt payloads sanitised (XML-1.0-illegal characters stripped).
2. Variables added (case classification only).
3. Code groups / subtrees added.
4. Case attribute values populated.
5. Pre-coded selections emitted.
6. Sets added (categorised source groupings).
7. Description memo appended.
8. XSD validation gate (entire project tree validated against `Project.xsd`).
9. Output `.qdpx` written.

Any failure at the validation gate aborts the write — the input file is preserved and the user is shown the schema errors.


## v1.3 — Optional spaCy lemma matching (proximity and phrase)

Set `"tokeniser": "spacy"` at the top level of any spec (build, augment, or the unified `qdpx.py` dispatcher) and use lemma fields in leaf code specs. Lemmas are matched against spaCy's `token.lemma_` (case-insensitive). Surface-form fields (`left_stems`, `right_stems`, `patterns`) continue to work in spaCy mode and are matched against the surface text — a leaf may mix lemma and surface-form matching.

```json
{
  "tokeniser": "spacy",
  "spacy_model": "en_core_web_sm",
  "precoding": [
    {
      "code_name": "Definitional contexts (lemma)",
      "method": "proximity",
      "left_lemmas":  ["leader", "lead"],
      "right_lemmas": ["define", "definition"],
      "max_token_distance": 50,
      "context_padding_tokens": 10
    },
    {
      "code_name": "Servant leadership (lemma phrase)",
      "method": "phrase",
      "lemma_phrases": ["serve leadership", "service leadership"],
      "context_padding_tokens": 10
    }
  ]
}
```

`lemma_phrases` matches multi-token *lemma sequences*; e.g. `serve leadership` matches `serves leadership` and `serving leadership` because both `serves` and `serving` lemmatise to `serve`. Useful for collating morphological variants of multi-word constructions without enumerating every surface form.

Methodological note: this matcher uses spaCy's vanilla `token.lemma_`. The corpus-linguistic LancsBox X pipeline uses spaCy with custom POS-aware lemma collation rules, so lemma counts here will be close to but not identical to LancsBox's. For measurement-grade frequency comparisons, LancsBox remains authoritative; this matcher is for navigable evidence in NVivo.

## v1.3 — `preserve_user_codings` (re-iterate mode)

In `build_qdpx.py` re-iterate mode (`input_qdpx` set), set `"preserve_user_codings": true` to carry every PlainTextSelection forward from the input `.qdpx`. Mapping from old to new code GUIDs is governed by `user_coding_strategy`:

```json
{
  "input_qdpx":  "/path/to/v4_with_my_codings.qdpx",
  "output_qdpx": "/path/to/v5.qdpx",
  "preserve_source_guids": true,
  "preserve_user_codings": true,
  "user_coding_strategy":  "merge_by_code_name",
  "codes": [ ... new codebook ... ]
}
```

Strategies:

- `merge_by_code_name` (default) — match preserved codings to the new codebook by code-name. Pragmatic when leaf names are unique, which they are in the FBLIE codebook.
- `merge_by_code_path` — stricter; match by the full path from the codebook root, so renamed parents do not coalesce siblings.
- `copy_all_to_orphan_node` — most conservative; route every preserved coding under a "Carried-forward (orphaned)" code group, with one child per original code-name, for manual re-distribution in NVivo.

Codings whose original code-name does not exist in the new codebook are routed to the orphan node, never lost silently. Script-emitted codings (those whose `selection_name` begins with `__qdpx_v1.3__`) are dropped — they will be regenerated from the new spec. Pre-v1.3 selections lacking the marker are conservatively classified as user-emitted.

The carry-forward summary is reported on stdout and written into the project's `Description` memo:

```
Carried-forward user codings: 412 total (by_name=387, by_path=21, orphaned=4)
   180 carried × Servant leadership
    87 carried × Catholic leadership
    ...
```

## v1.3 — Build-then-augment in one pass (`qdpx.py` dispatcher)

The unified entrypoint `scripts/qdpx.py` accepts a single spec with `mode: "build+augment"` and `build` + `augment` blocks. The build runs first to a tempfile; the augment runs second with that tempfile as input; the final output is written to the spec's top-level `output_qdpx`. This replaces the bespoke scripting that the v4 corpus-linguistic translation needed.

```json
{
  "mode": "build+augment",
  "output_qdpx": "/path/to/FBLIE_textsource_v5.qdpx",
  "user_name": "adam",
  "user_guid": "auto",
  "build": {
    "input_qdpx": "/path/to/FBLIE_textsource_v4.qdpx",
    "preserve_source_guids": true,
    "preserve_user_codings": true,
    "use_sets": true,
    "codes": [ /* base codebook from v4 */ ]
  },
  "augment": {
    "code_groups_to_add": [ /* new code groups for v5 */ ],
    "precoding": [ /* per-leaf phrase / proximity / lemma specs */ ]
  }
}
```

`qdpx.py` infers the mode from spec content if `mode` is omitted (see the script's docstring for the inference rules).
