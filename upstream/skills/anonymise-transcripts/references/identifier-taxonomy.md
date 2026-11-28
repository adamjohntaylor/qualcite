# Identifier Taxonomy

This document defines the entity categories the skill detects, classifies, and treats. Use it as the working checklist when scanning a transcript. The categories are designed to be exhaustive for typical research-interview content; novel categories should be added through the skill-creator workflow rather than improvised.

## How to use this document

For every span of text the skill considers, ask in order:

1. **Is this an identifier at all?** Common nouns, generic descriptions, and theoretical concepts are not identifiers and require no action.
2. **Which category does it belong to?** Use the definitions below. When two categories apply, choose the more specific.
3. **What treatment does that category receive?** Each category specifies a default treatment and the conditions under which a different treatment applies.

## Category 1 — PERSON

A named human being. Subdivided by role in the discourse:

### 1a. Researcher / Interviewer
The person conducting the interview. Identifiable from the speaker column (often appears across multiple transcripts in the project), the consent and recruitment context, and conversational markers ("so the purpose of this study is…").

**Treatment:** Replace with `[Researcher 1]`, `[Researcher 2]`, etc., assigned in order of appearance across the project. Bracketed labels are used (rather than realistic pseudonyms) because the researcher's role is functional, not narrative — the reader needs to know *who is asking*, not *who they are*.

### 1b. Participant
The interviewee. Identifiable from the speaker column (typically the non-researcher speaker), the filename code, and self-introduction in the opening exchange.

**Treatment:** Replace with a realistic single-name pseudonym matched to the apparent demographic register where determinable (gender, broad cultural background as inferable from given name). The pseudonym is recorded on the Participants sheet of the anonymisation table against the participant code from the filename. Realistic pseudonyms are preferred over bracketed labels because the participant is the narrative subject of the data; constant bracketing impedes interpretive reading.

### 1c. Third party (named in content)
A person mentioned by the participant or researcher who is neither the researcher nor the participant. Examples: colleagues, family members, students, supervisors, community members, predecessors in a role.

**Treatment:** Replace with a realistic single-name pseudonym, demographic register matched where determinable. If the third party's institutional role is part of the meaning (e.g., "my deputy principal Sue"), retain the role in generalised form ("my deputy principal [Sue]") so the reader can still parse the relational structure.

### 1d. Public figure / scholar / theorist
A person named as a published author, theorist, public intellectual, historical figure, or politician — referenced not as a participant in the studied social world but as an intellectual or public reference point. Detection cue: cited verbs ("as X writes", "X argues that", "drawing on X's work", "X's theory of"), or canonical proper nouns in the field of inquiry.

**Treatment:** **Retain verbatim.** Consult `public-figures-allowlist.md` and apply the cited-vs-encountered heuristic to anything not listed. When in doubt, flag for researcher review rather than anonymising.

### 1e. Ambiguous person reference
A name where the role is unclear from context — e.g., "I was talking with Mark about it" with no prior introduction.

**Treatment:** Default to 1c (third party); flag in the audit log for the researcher to confirm.

## Category 2 — ORGANISATION

A named entity: school, university, company, government agency, NGO, religious organisation, club, network, association.

**Treatment:** Replace with a bracketed descriptor that preserves analytically relevant attributes: sector, scale, geography (at the appropriate level of generality), governance type. Examples:

- "Juniper College" → `[independent secondary school]` or, where regional context matters, `[independent secondary school in metropolitan Victoria]`
- "Cire" → `[community-based education provider]`
- "University of Melbourne" → `[Australian Group of Eight university]` (when the speaker's institutional position matters) or `[Australian university]` (when it does not)
- "ACER" → `[national educational research organisation]`

The descriptor's specificity is calibrated to the motivated-intruder risk: more generic when the organisation is small or distinctive, slightly more specific when the organisation is one of many similar bodies.

When the same organisation recurs and disambiguation is needed, suffix with a letter: `[independent secondary school A]`, `[independent secondary school B]`.

## Category 3 — PLACE

A named geographic entity: suburb, town, city, region, state, country, named landmark, named campus.

**Treatment:** Generalise to the lowest level that preserves analytic meaning without enabling identification. Examples:

- A small town with one school → `[regional town in Victoria]`
- A specific Melbourne suburb → `[inner-Melbourne suburb]` or `[outer-suburban Melbourne]`
- "Melbourne" in a context where city-level identification is unproblematic → retain as `Melbourne`
- "Hobart" where the participant runs the only programme of its type in the city → `[regional capital]`

The generalisation level is not formulaic; it is calibrated to the participant's distinctiveness within the place.

## Category 4 — DATE

A specific date that, in combination with role and place, could narrow identification.

**Treatment:**

- Calendar dates of events specific to the participant (e.g., "I started at the school on 14 March 2019") → generalise to month and year, or year alone
- Years that establish only general career chronology → retain
- Dates of public events (e.g., Victorian school holidays, federal elections) → retain
- Birth dates → redact entirely; replace with `[date redacted]`

## Category 5 — CONTACT

Email addresses, phone numbers, postal addresses, URLs of personal sites, social-media handles, account identifiers.

**Treatment:** Redact entirely. Replace with `[email redacted]`, `[phone redacted]`, etc. There is no analytic value in retaining contact information in qualitative data.

## Category 6 — ROLE_DESCRIPTOR (distinctive)

A non-name descriptor that, by virtue of singularity, identifies the participant. Example: "the only Steiner school principal in southern Tasmania", "the longest-serving counsellor in our network", "the inaugural director of the [Programme] initiative".

**Treatment:** Rephrase to remove the singular qualifier while preserving the substantive role. "the only Steiner school principal in southern Tasmania" → "a Steiner school principal in [region]". Flag for researcher confirmation; this category is the most context-sensitive and warrants human judgement.

## Category 7 — DEMOGRAPHIC

References to age, gender, ethnicity, religion, sexuality, disability status, family composition, immigration history.

**Treatment:** Default to **retain**; demographic context is often analytically central in qualitative research and HREC consent typically anticipates discussion of these dimensions. Generalise (e.g., specific age → age band) only when combined with other identifiers in a way that enables re-identification, or when the participant's consent specifically restricts this category. Flag for researcher confirmation.

## Category 8 — DISTINCTIVE QUOTE / EVENT

Verbatim language, anecdotes, or events that have been published or publicly recounted by the participant elsewhere (op-ed, conference talk, podcast, social-media post). These are re-identifiable through search even after all named entities are replaced.

**Treatment:** **Cannot be detected from text alone.** Flag any passage that reads like a polished public statement (rather than the disfluencies of natural speech) for researcher review. The researcher determines whether to paraphrase or retain.

## Treatment summary table

| Category | Default treatment | Format |
|---|---|---|
| Researcher | Bracketed role label | `[Researcher 1]` |
| Participant | Realistic pseudonym | `Sarah` (on the Participants sheet, against the participant code) |
| Third party | Realistic pseudonym | `Mark` |
| Public figure | Retain | `Paolo Freire` |
| Organisation | Bracketed descriptor | `[independent secondary school A]` |
| Place | Bracketed generalisation | `[regional town in Victoria]` |
| Date (specific personal) | Generalise to month/year | `March 2019` |
| Contact | Redact | `[email redacted]` |
| Role descriptor (distinctive) | Rephrase + flag | `a Steiner school principal in [region]` |
| Demographic | Retain (default); generalise when combined-risk | `mid-career female teacher` |
| Distinctive quote/event | Flag for human review | (no automated treatment) |
