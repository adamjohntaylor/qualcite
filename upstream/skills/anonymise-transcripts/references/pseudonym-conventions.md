# Pseudonym Conventions

This document specifies how new pseudonyms and generalised descriptors are constructed. Consistency across transcripts depends on these rules being applied identically every run; deviations should be made deliberately and recorded in the audit log.

## 1. Persons

### 1.1 Researchers
Format: `[Researcher N]`, where N is assigned in the order researchers appear across the project, lowest first. The mapping is recorded on the Researchers sheet of the anonymisation table. A researcher who appears in multiple transcripts retains their number.

### 1.2 Participants
Format: a realistic single given name. The pseudonym is recorded on the Participants sheet of the anonymisation table, keyed by the participant code derived from the filename (e.g., `AR`, `JY`, `KS`, `BE`, `LH`, `TW`, `WM`).

The given name is selected to:

- Match the apparent demographic register (gender, broad cultural background) of the participant's real given name where determinable;
- Avoid alliteration or near-collision with the real name (do not pseudonymise "Julie" as "Judy");
- Avoid names already used elsewhere in the anonymisation table;
- Use names that are common enough not to be themselves identifying, but not so generic that the transcript reads as institutional prose.

The researcher chooses the pseudonym in step 1 (the Speakers sheet of the review workbook); once in the table it is locked.

### 1.3 Third parties
Same convention as participants (single given name, demographic-register matched, recorded on the Third parties sheet of the anonymisation table). When a third party's surname appears (e.g., "Dr. Smith"), retain the title and use a single-name pseudonym for the surname: "Dr. Hayes". When only a first name appears, use a single-name pseudonym.

### 1.4 Multiple persons sharing a name
If two real-world third parties share a first name in the transcript ("Mark from Geelong" vs "Mark my deputy"), assign two distinct pseudonyms and disambiguate them in the table rows (Form column). Do not collapse them.

### 1.5 Diminutives, nicknames, alternative spellings
Treat as the same entity if context confirms ("Jack" used as diminutive of "Jonathan", "Liz" for "Elizabeth"). Apply the same pseudonym; record both source forms as table rows.

## 2. Organisations

Format: `[descriptor]` or, when disambiguation is required, `[descriptor A]`, `[descriptor B]`.

The descriptor is constructed from these elements (use what is analytically relevant; omit what is not):

| Element | Examples |
|---|---|
| Sector / type | secondary school, primary school, flexi school, university, community education provider, government agency, religious organisation |
| Governance | independent, government, Catholic, sector-affiliated, community-based |
| Scale / role | regional, metropolitan, national, peak body |
| Geographic context (when needed) | in regional Victoria, in metropolitan Sydney, in northern Tasmania |

Construction order: `governance` + `sector` + `scale/geography`. Examples:

- `[independent secondary school]`
- `[Catholic flexi school in regional Victoria]`
- `[national educational research peak body]`
- `[metropolitan community-based education provider]`

When the same organisation appears repeatedly, the descriptor is preserved (do not vary the wording mid-document). When two organisations of the same type appear in the project, suffix with a single capital letter assigned in order of first appearance:

- First independent school encountered → `[independent secondary school A]`
- Second → `[independent secondary school B]`

## 3. Places

Format: `[generalisation]`.

Generalisation levels, from most to least specific:

| Level | Use when | Example |
|---|---|---|
| Suburb of major city | Participant has no distinctive suburban marker | `[inner-Melbourne suburb]` |
| Sector within metro | Suburb-level generalisation still risky | `[outer-suburban Melbourne]` |
| Capital city | Standard urban context, no distinctive identifier | `Melbourne` (retained) |
| Regional town | Town is small and identifiable from role | `[regional town in Victoria]` |
| Region within state | Multiple linked towns | `[regional Victoria]` |
| State or larger | Cross-state risk | `[Australia]` or `[south-eastern Australia]` |

The principle is: generalise to the smallest unit at which the participant is no longer the only X in Y.

## 4. Dates

Format options:

- `Month YYYY` — when month-level granularity is analytically useful
- `YYYY` — when only year matters
- `[Year redacted]` — when even the year combined with role would identify
- `[date redacted]` — for birth dates and similarly sensitive specifics

## 5. Contacts

| Type | Replacement |
|---|---|
| Email address | `[email redacted]` |
| Phone number | `[phone redacted]` |
| Postal address | `[address redacted]` |
| URL (personal) | `[URL redacted]` |
| Social media handle | `[handle redacted]` |
| Account identifier | `[account ID redacted]` |

URLs to public organisations or scholarly resources may be retained; the test is whether the URL identifies the participant.

## 6. Role descriptors (distinctive)

No formulaic substitution. Rephrase the passage to remove the singular qualifier:

- "the only X in Y" → "a X in [region]"
- "the longest-serving Z" → "a long-serving Z"
- "the inaugural director" → "an early director"

These are flagged in the audit log for the researcher's review before being committed.

## 7. Speaker column substitutions

The speaker column of the NVivo table is treated identically to in-content references. The speaker label is replaced with the same pseudonym used in content. Where the original speaker label combines a name and an organisation (e.g., `Warren McLeod - Cire`), both elements are substituted: `Warren McLeod - Cire` → `Mark - [community-based education provider]`.

## 8. Case preservation

When substituting in content, preserve the case of the original where it carries grammatical meaning (start of sentence, mid-sentence). Substitution is performed on whole-word matches, case-insensitive in matching, case-aware in output.

## 9. Punctuation and possessives

Replacements must handle the possessive form correctly:

- "Sarah's classroom" → "Mark's classroom" (possessive preserved)
- "the Smiths' approach" → "the [Hayes]' approach"

## 10. The "do not anonymise" override

The researcher may instruct the skill, at any point, to retain a specific entity verbatim. This override is recorded on the Retained verbatim sheet of the anonymisation table with a brief reason ("public figure cited as theorist", "organisation already in public record per consent form", etc.). The override applies project-wide.
