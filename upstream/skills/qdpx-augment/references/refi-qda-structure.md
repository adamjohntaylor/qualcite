# REFI-QDA Project File Structure

This is the structural reference for REFI-QDA Project files (`.qdpx`) as exported by NVivo for Windows 15.x. It captures only what's needed for safely augmenting an existing project or building a new one. The authoritative source is the official 1.5 specification at https://openqda.github.io/refi-tools/docs/standard/REFI-QDA-1-5.pdf and the bundled `assets/Project.xsd`.

## Container

A `.qdpx` is a ZIP archive with this layout:

```
project.qdpx
├── project.qde                  ← XML manifest (the entire analytical structure)
└── Sources/
    ├── <guid>.pdf               ← embedded PDF source
    ├── <guid>.txt               ← extracted plain-text representation of that PDF
    ├── <guid>.docx              ← (etc. for other source types)
    └── ...
```

Source files are referenced from `project.qde` by their `internal://<guid>.<ext>` paths. Maintain referential integrity: every `internal://` reference in the XML must resolve to a real file in the ZIP.

## Top-level XML

```xml
<?xml version="1.0" encoding="utf-8"?>
<Project xmlns:xsd="http://www.w3.org/2001/XMLSchema"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xmlns="urn:QDA-XML:project:1.0"
         name="…" origin="NVivo for Windows 15.3"
         creatingUserGUID="…" creationDateTime="…"
         modifyingUserGUID="…" modifiedDateTime="…">
  <Users>      … </Users>
  <CodeBook>   <Codes>…</Codes> </CodeBook>
  <Variables>  … </Variables>
  <Cases>      … </Cases>
  <Sources>    … </Sources>
  <Notes>      … </Notes>
  <Links>      … </Links>
  <Sets>       … </Sets>
  <Graphs>     … </Graphs>
  <Description>(free text)</Description>
  <NoteRef … />        (zero or more, project-level note references)
</Project>
```

The XML uses a single namespace `urn:QDA-XML:project:1.0`. NVivo's exports also declare the W3C XML Schema namespaces (`xsd`, `xsi`) on the Project root, even though no `xsi:type` attributes appear elsewhere — the declarations are decorative leftover from NVivo's .NET XML serialiser. Mimicking this is harmless and makes byte-level diffs against NVivo exports cleaner.

The top-level `ProjectType` sequence is fixed by the schema: `Users, CodeBook, Variables, Cases, Sources, Notes, Links, Sets, Graphs, Description, NoteRef*`. All children are optional. Do not reorder.

## Users

```xml
<User guid="…" name="adam"/>
```

Every selection (PDFSelection, PlainTextSelection) carries a `creatingUser` attribute referencing a User GUID. When adding new selections, prefer reusing the user GUID of the most-recently-active researcher rather than minting a new one — NVivo displays selections grouped by user, and a bot-created user is conspicuous.

## Codes

Codes live under `<CodeBook><Codes>`. They can nest arbitrarily:

```xml
<Code guid="…" name="Faith-based leadership def" isCodable="true"/>
<Code guid="…" name="Leadership types" isCodable="false">
  <Code guid="…" name="Servant leadership" isCodable="true"/>
  <Code guid="…" name="Catholic leadership" isCodable="true"/>
</Code>
```

Key rules:

- Every code has a unique `guid`.
- `isCodable="false"` marks a *group* code (a parent that holds children but cannot itself receive coded segments). NVivo displays these as folders in the codebook.
- `isCodable="true"` marks a *leaf* code that can receive coded segments. Even codes with children may be codable if the user wishes — NVivo permits both.
- Code nesting depth is unconstrained by the spec but NVivo's UI starts to get awkward beyond depth 5.
- Code names must be unique among siblings under the same parent. They need not be globally unique; two siblings of different parents may share a name. The `Code.guid` is what binds CodeRef references to a specific code.

The `CodeBook` element may also contain a `<Sets>` child for code sets. NVivo doesn't generally export with this populated; the augment script doesn't need to touch it.

## Variables

```xml
<Variables>
  <Variable guid="…" name="PDFs metadata:Religion"      typeOfVariable="Text"/>
  <Variable guid="…" name="PDFs metadata:Year"          typeOfVariable="Integer"/>
  <Variable guid="…" name="Study:Has_Christianity"      typeOfVariable="Boolean"/>
</Variables>
```

The `name` attribute uses an NVivo convention: `Classification:Attribute`. The string before the colon is the classification name; after the colon is the attribute name.

`typeOfVariable` may be `Text`, `Integer`, `Float`, `Boolean`, `Date`, or `DateTime`. Choose the type carefully: NVivo's import is type-strict for non-Text variables (it will silently drop a value that doesn't parse as the declared type).

## VariableValue

VariableValue elements assign values to either a Source or a Case for a given Variable. Structure:

```xml
<VariableValue>
  <VariableRef targetGUID="…"/>
  <TextValue>Christianity</TextValue>
</VariableValue>
```

The value child is one of `<TextValue>`, `<IntegerValue>`, `<FloatValue>`, `<BooleanValue>`, `<DateValue>`, `<DateTimeValue>` matching the variable's declared type.

For Booleans, the literal text content must be `true` or `false` (lowercase). Python's `str(True)` → `"True"` will be silently rejected.

For Integers, the text content must parse as a decimal integer. `1.0` is rejected; `1` is accepted.

VariableValue elements may be attached to Sources or Cases. NVivo distinguishes file classifications (variables on Sources) from case classifications (variables on Cases) by which element they appear under, even when the underlying Variable element is the same.

## Cases

```xml
<Case guid="…" name="003 Edwin2011">
  <Description/>
  <CodeRef targetGUID="…"/>          ← (optional, zero or more — case-membership coding to a code)
  <VariableValue>…</VariableValue>
  <VariableValue>…</VariableValue>
  <SourceRef targetGUID="…"/>        ← (optional, zero or more — links a whole source to this case)
  <SelectionRef targetGUID="…"/>     ← (optional, zero or more — links a specific selection)
</Case>
```

Cases are NVivo's case-classification anchor. Each represents a unit-of-analysis (a study, an interviewee, a site, etc.).

The canonical `CaseType` sequence is `Description, CodeRef*, VariableValue*, SourceRef*, SelectionRef*`. Out-of-order children are sometimes accepted by NVivo and sometimes silently dropped — keep the order canonical.

A case need not link to any source; a source need not have a corresponding case. The augment script reports any case-source mismatch in the inspection summary.

## Sources

REFI-QDA defines five concrete source types:

- `<TextSource>` — plain-text source. Selections live directly under the source. **Recommended for new builds targeting NVivo 15** — see `nvivo-import-quirks.md` for why.
- `<PictureSource>` — image source (JPG/PNG). Selections are picture rectangles.
- `<PDFSource>` — PDF source. Selections live inside a `<Representation>` child.
- `<AudioSource>`, `<VideoSource>` — audio/video. Selections use time offsets.

NVivo for Windows 15 typically exports research papers as PDFSource. The augment script's PDFSource pre-coding logic targets PDFSource specifically. The build script (build_qdpx.py) emits TextSource only.

### TextSource structure

```xml
<TextSource guid="…" name="003 Edwin2011" plainTextPath="internal://<guid>.txt"
            creatingUser="…" creationDateTime="…">
  <Description/>
  <PlainTextSelection guid="…" name="" startPosition="0" endPosition="123"
                      creatingUser="…" creationDateTime="…">
    <Description/>
    <Coding guid="…" creatingUser="…" creationDateTime="…">
      <CodeRef targetGUID="…"/>
    </Coding>
  </PlainTextSelection>
  …
  <Coding guid="…">…</Coding>           ← (optional whole-document codings, zero or more)
  <NoteRef …/>                          ← (optional)
  <VariableValue>…</VariableValue>      ← (optional source-level classifications)
</TextSource>
```

Canonical `TextSourceType` sequence: `Description, PlainTextContent, PlainTextSelection*, Coding*, NoteRef*, VariableValue*`. The spec requires that exactly one of `PlainTextContent` (inline) or the `plainTextPath` attribute (external file in `Sources/`) is filled, not both.

### PDFSource structure

```xml
<PDFSource guid="…" name="003 Edwin2011" path="internal://<guid>.pdf"
           creatingUser="…" creationDateTime="…">
  <Description/>
  <PDFSelection guid="…" page="0" firstX="…" firstY="…" secondX="…" secondY="…"
                creatingUser="…" creationDateTime="…">
    <Description/>
    <Coding guid="…" creatingUser="…" creationDateTime="…">
      <CodeRef targetGUID="…"/>
    </Coding>
  </PDFSelection>
  …
  <Representation guid="…" plainTextPath="internal://<guid>.txt">
    <PlainTextSelection guid="…" name="" startPosition="0" endPosition="123"
                        creatingUser="…" creationDateTime="…">
      <Description/>
      <Coding guid="…" creatingUser="…" creationDateTime="…">
        <CodeRef targetGUID="…"/>
      </Coding>
    </PlainTextSelection>
    …
  </Representation>
  <Coding guid="…">…</Coding>             ← (optional whole-document codings)
  <NoteRef …/>                            ← (optional)
  <VariableValue>…</VariableValue>
  …
</PDFSource>
```

Canonical `PDFSourceType` sequence: `Description, PDFSelection*, Representation?, Coding*, NoteRef*, VariableValue*`. Order matters for NVivo's import.

### PDFSelection vs PlainTextSelection

Two coexisting coordinate systems on a PDF:

- **PDFSelection**: visual rectangle on a page. Attributes: `page` (0-indexed), `firstX`, `firstY`, `secondX`, `secondY` (in PDF coordinate units; NVivo uses points). Used for region-based coding (highlight a paragraph by drawing a box).
- **PlainTextSelection**: character offsets in the extracted plain-text representation. Attributes: `startPosition`, `endPosition` (zero-based character indices into the file at `Representation.plainTextPath` for PDFSources, or at the TextSource's own `plainTextPath` for TextSources). Used for text-search-based coding (find phrase, code passage).

This skill's pre-coding always uses PlainTextSelection — it's the only one that can be derived from the embedded `.txt` payload without rendering the PDF.

### Coding child

A Coding element binds a Selection to a Code via CodeRef:

```xml
<Coding guid="…" creatingUser="…" creationDateTime="…">
  <CodeRef targetGUID="…"/>
</Coding>
```

A single Selection may have multiple Coding children (the same passage coded to multiple codes). The augment and build scripts emit one Coding per Selection.

## Sets

```xml
<Sets>
  <Set guid="…" name="Christianity">
    <Description/>
    <MemberSource targetGUID="…"/>
    <MemberSource targetGUID="…"/>
    …
  </Set>
</Sets>
```

A Set is a named grouping that can hold any combination of `MemberCode`, `MemberSource`, and `MemberNote` references. Sets give NVivo's UI a categorised navigation view that's distinct from the codebook hierarchy. The build script uses a Set per source-folder so corpora pre-organised by category translate into NVivo Sets automatically.

Canonical `SetType` sequence: `Description, MemberCode*, MemberSource*, MemberNote*`.

## Description

Free text at the project root. NVivo displays it in the project's properties panel. The augment and build scripts append a methodology memo here, recording exactly what was injected — so the augmentation is auditable from inside the project, not just from the on-disk spec JSON.

## GUIDs

All `guid` attributes are UUIDs (RFC 4122 compliant). The augment and build scripts generate new GUIDs with Python's `uuid.uuid4()`. Never reuse a GUID; never modify an existing element's GUID (CodeRef and other Ref attributes use GUIDs as the binding mechanism).

The XSD does *not* enforce project-wide GUID uniqueness — `xs:unique`/`xs:key` are absent. NVivo's own exports of case-classified projects can produce Code+Case GUID collisions (a case-named code shares its GUID with the matching Case). This pattern is spec-compliant; treat it as an NVivo convention rather than a defect, and do not regenerate GUIDs to "fix" it.

## Datetimes

`creationDateTime` and `modifiedDateTime` use ISO 8601 in UTC: `YYYY-MM-DDThh:mm:ssZ`. NVivo accepts millisecond precision (`.fff`) but doesn't require it.

## Schema validation

Use the bundled `assets/Project.xsd` with `lxml`:

```python
from lxml import etree
xsd = etree.XMLSchema(etree.parse('assets/Project.xsd'))
qde = etree.parse('project.qde')
ok = xsd.validate(qde)
errors = xsd.error_log
```

A passing XSD validation is necessary but not sufficient. NVivo applies additional implicit constraints (see `nvivo-import-quirks.md`).
