# Anonymisation Principles

This document codifies the research-integrity framework that governs every decision the skill makes. Read it in full before acting on any transcript. The framework draws on widely accepted standards in qualitative research data management — the UK Data Service's anonymisation guidance (Corti, Van den Eynden, Bishop & Woollard, 2020), the ESRC Framework for Research Ethics, ICPSR's confidentiality guidelines, the OAIC's de-identification framework (relevant to Australian research subject to the *Privacy Act 1988* (Cth)), and methodological discussions of qualitative anonymisation by Saunders, Kitzinger and Kitzinger (2015), Tilley and Woodthorpe (2011), and Kaiser (2009).

## 1. The two competing obligations

Every anonymisation decision sits between two obligations that pull in opposite directions.

**Protect the participant.** A transcript carries direct identifiers (names, emails) and indirect identifiers (role + location + employer + sector — combinations that, taken together, may uniquely point to one person). The duty of care is to make re-identification implausible under the *motivated intruder test*: a reasonably resourced person who reads the transcript should not be able to identify the participant from what remains.

**Preserve analytic value.** Qualitative data are interpreted, not just counted. Stripping a transcript of all context renders it unusable. The aim is to remove identifying specifics while preserving the *register, relations, and meaning* that make the data analysable — sectoral context, organisational type, role function, demographic register where relevant.

The skill resolves this tension by **generalising rather than deleting**. A specific school name becomes `[independent secondary school in regional Victoria]`, not `[REDACTED]`. The reader retains enough context to interpret the speaker's standpoint; the specific entity remains protected.

## 2. The motivated intruder test (operative standard)

For every entity the skill considers, ask: "If a reasonably resourced reader who knew the general field (e.g., Australian flexi schools) but did not personally know the participant tried to identify them from the transcript, could they?"

Indicators of risk:

- Singular roles ("the only X in Y region")
- Specific institutional combinations (named school + named programme + specific year)
- Distinctive biographical sequences (named former employer + named current employer + a specific career transition)
- Direct quotes that have circulated publicly (e.g., a paraphrase of the participant's published work, an op-ed, a conference talk)

When a passage carries this kind of risk, generalisation must extend beyond the named entity to the surrounding descriptors, even when the descriptors themselves are not proper nouns.

## 3. Identifier categories and treatment

The skill operates on a three-tier categorisation.

**Direct identifiers** — names, emails, phone numbers, postal addresses, URLs that point to the individual, social media handles, government identifiers. Treatment: replaced consistently with a pseudonym (persons) or generalised descriptor (institutions, places).

**Indirect identifiers** — role title, employer, sector, geographic region, age, gender, ethnicity, professional qualifications, career history milestones. Treatment: retained where analytically necessary, generalised where they combine to enable re-identification.

**Contextual identifiers** — distinctive events, public quotes, unusual experiences, identifying narrative arcs. Treatment: rephrased or generalised on a case-by-case basis. The skill flags these for the researcher's review rather than acting unilaterally.

## 4. The principle of consistent referential integrity

Anonymised transcripts must support both within-case and cross-case analysis. This requires:

- The same real-world entity always maps to the same pseudonym, **within a transcript and across all transcripts in the project**.
- Pseudonyms are never reused across distinct entities.
- The mapping is recorded in a single project anonymisation table, stored separately from the anonymised transcripts and clearly marked as restricted-access material.

The pipeline enforces this through the anonymisation table (`_anonymisation/Anonymisation_Table.xlsx`), which persists across runs: a term already in it always gets the same substitution, and `anon_table.py add` refuses a second, different one.

## 5. The public-figure exception

Named persons who are referenced **as published authors, theorists, or historical figures** — not as participants in the social world being studied — are not human research subjects under HREC/IRB frameworks. Anonymising them obscures the theoretical lineage of the data and serves no protective purpose.

The test: is the person being talked *about* as a participant/colleague/community member in the studied setting, or being *cited* as an intellectual reference point? Examples of the latter: "as Freire writes…", "drawing on Bourdieu's notion of habitus…", "Dewey's idea of experience…". These names are retained.

The skill consults `references/public-figures-allowlist.md` for a starter list and applies the cited-vs-encountered heuristic to anything not on the list.

## 6. What anonymisation does not fix

The skill makes the *text* harder to re-identify. It does not anonymise the audio, the video, the speaker-diarisation metadata, the file modification timestamps, or the participant code in the filename (which is presumably linked elsewhere to the participant's real identity through the consent records). These remain the researcher's responsibility under their data management plan. The skill assumes the researcher's project-level controls handle these dimensions.

## 7. The audit trail

Every run produces an audit log noting:

- Which entities were detected
- How each was classified (researcher / participant / third party / public figure / org / place / date / contact)
- What pseudonym or generalisation was applied
- Whether the entity was new or already present in the anonymisation table
- Any items flagged for human review

The audit log is the basis on which a researcher can defend their anonymisation decisions to an HREC, a journal reviewer, a data archive, or an audit. It is not optional.

## 8. The researcher remains the decision-maker

The skill proposes; the researcher disposes. Before any substitution is committed to disk, the proposed mapping is presented for review. The researcher may correct categorisations, override pseudonyms, mark entities as public figures, or instruct the skill to leave specific terms untouched. The default is review-then-apply, not apply-then-report.

## References

- Corti, L., Van den Eynden, V., Bishop, L., & Woollard, M. (2020). *Managing and sharing research data: A guide to good practice* (2nd ed.). SAGE.
- Kaiser, K. (2009). Protecting respondent confidentiality in qualitative research. *Qualitative Health Research*, 19(11), 1632–1641.
- Office of the Australian Information Commissioner. (2018). *De-identification and the Privacy Act*.
- Saunders, B., Kitzinger, J., & Kitzinger, C. (2015). Anonymising interview data: Challenges and compromise in practice. *Qualitative Research*, 15(5), 616–632.
- Tilley, L., & Woodthorpe, K. (2011). Is it the end for anonymity as we know it? A critical examination of the ethical principle of anonymity in the context of 21st century demands on the qualitative researcher. *Qualitative Research*, 11(2), 197–212.
- UK Data Service. (n.d.). *Anonymisation*. https://ukdataservice.ac.uk/learning-hub/research-data-management/anonymisation/
