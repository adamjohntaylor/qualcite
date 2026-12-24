# Anonymisation principles

This note sets out the reasoning behind the decisions a researcher makes when anonymising interview
transcripts with Qualcite: in the review workbook (step 2), in the Anonymisation Table (step 3), and
when reading the anonymised transcripts afterwards. It is reading matter. No part of the program
reads this file, and nothing in it changes what Qualcite does.

It draws on widely used guidance for qualitative research data: the UK Data Service's guidance on
anonymisation (Corti, Van den Eynden, Bishop & Woollard, 2020), the ESRC Framework for Research
Ethics, ICPSR's confidentiality guidelines, the OAIC's de-identification framework (for Australian
research under the *Privacy Act 1988* (Cth)), and the discussions of anonymising qualitative data by
Saunders, Kitzinger and Kitzinger (2015), Tilley and Woodthorpe (2011) and Kaiser (2009). The
references are at the end.

Three companion notes are beside this one: `identifier-taxonomy.md` (what counts as an identifier),
`pseudonym-conventions.md` (how a replacement is written) and `public-figures-allowlist.md` (names
usually kept).

## 1. Two obligations that pull apart

**Protect the participant.** A transcript carries direct identifiers (names, e-mail addresses) and
indirect identifiers (a role, a place, an employer and a sector which, taken together, may point to
one person). The duty is to make re-identification implausible.

**Keep the data worth analysing.** Qualitative data are interpreted, not only counted. A transcript
stripped of all context cannot be used. The aim is to remove the identifying specifics and keep the
register, the relations and the meaning: the sector, the kind of organisation, what a role does.

The way through is to **generalise, not delete**. A named school becomes `[school A]` or, where the
researcher judges it safe and useful, `[independent secondary school A]`. The reader keeps enough to
understand where the speaker stands; the school itself is not named.

## 2. The motivated intruder test

For each thing you consider, ask: *if a reasonably resourced reader who knew the field, but did not
know the participant, tried to identify them from this transcript, could they?*

Signs of risk:

- A singular role ("the only X in Y").
- A specific combination (a named school, a named programme and a year).
- A distinctive life history (a named former employer, a named present employer and a particular
  move between them).
- Words that have circulated in public (a paraphrase of the participant's own published work, an
  opinion piece, a conference talk).

Where a passage carries this kind of risk, replacing the name is not enough. The description round
it must be generalised too, even where no word in it is a proper noun. Qualcite cannot do this for
you: see section 6.

## 3. Three kinds of identifier

**Direct identifiers:** names, e-mail addresses, phone numbers, postal addresses, web addresses that
point to a person, social-media handles, government identifiers. They are replaced consistently: a
person by a code or a marker, an organisation or place by a descriptor.

**Indirect identifiers:** a role title, an employer, a sector, a region, age, gender, ethnicity,
qualifications, the steps of a career. They are kept where the analysis needs them and generalised
where they combine to identify.

**Contextual identifiers:** a distinctive event, a public quotation, an unusual experience, a story
that could only be one person's. They are judged case by case, by the researcher.

## 4. One person or thing, one replacement

Anonymised transcripts must support analysis within one interview and across all of them. So:

- The same person or thing always has the same replacement, within a transcript and across every
  transcript of the project.
- A replacement is never used for two different people or things.
- The mapping is recorded in one place, kept apart from the anonymised transcripts and restricted.

In Qualcite that place is the Anonymisation Table (`Anonymisation_Table.xlsx`), in the project's
locked store, outside the project folder. A wording already in the table always gets the same
substitution, and the program refuses a second, different one. The table check (step 3, **Open the
table check**) reports a wording with two substitutions and a replacement that stands for two
people.

## 5. Public figures are kept

A person named **as a published author, a theorist or a historical figure**, and not as someone in
the social world being studied, is not a research participant. Replacing the name hides where an
idea comes from and protects nobody.

The test: is the person being talked *about* as a participant, colleague or member of the community
in the setting studied, or being *cited* as a point of reference? "As Freire writes", "drawing on
Bourdieu's notion of habitus" and "Dewey's idea of experience" are citations, and the names stay.

In Qualcite a name that is kept goes on the *Retained verbatim* sheet of the table, which protects
it from every other row. The local model marks a name it judges to be public and only mentioned, and
suggests keeping it; the researcher accepts or rejects that. `public-figures-allowlist.md` is a
starting list for the researcher's own judgement.

## 6. What anonymising the text does not do

- **Anonymised does not mean unidentifiable.** Qualcite replaces what the table holds. A name the
  table does not hold stays in the text, and an indirect or contextual identifier is not found by
  any rule. Read the anonymised transcripts yourself.
- **It does not anonymise the recording.** Audio and video are identifiable. Qualcite keeps them in
  the locked store, with the raw transcripts and the table.
- **It does not cover Qualcite's own site or a package for a co-researcher.** Both show the
  interviews in their real wording, with the recordings, and are to be treated as identifiable.
- **It does not settle what your ethics approval allows.** Whether anonymised text may be given to
  an outside AI, and to which, is for the approval to say.

## 7. The audit trail

Each time the transcripts are anonymised, Qualcite writes for each one an audit of every
substitution with its time, the speaker map, each decision that was ambiguous, and words that may be
leftovers. It keeps a dated backup of the table before each change, and a record of each suggestion
of the local model and what the researcher decided. These are identifiable and stay in the locked
store.

The audit is what lets a researcher account for their decisions to an ethics committee, a journal
reviewer or a data archive.

## 8. The researcher decides

Qualcite proposes and the researcher decides. The scan and the local model list candidates; nothing
they list replaces anything until the researcher has built it into the table. The one exception is
stated on the page: during the run, a mishearing of a name already in the table is added to the
table at once, marked as the local model's, and listed in step 3 for the researcher to check or
remove; no export for an outside AI is written while one is unchecked.

## References

- Corti, L., Van den Eynden, V., Bishop, L., & Woollard, M. (2020). *Managing and sharing research
  data: A guide to good practice* (2nd ed.). SAGE.
- Kaiser, K. (2009). Protecting respondent confidentiality in qualitative research. *Qualitative
  Health Research*, 19(11), 1632-1641.
- Office of the Australian Information Commissioner. (2018). *De-identification and the Privacy
  Act*.
- Saunders, B., Kitzinger, J., & Kitzinger, C. (2015). Anonymising interview data: Challenges and
  compromise in practice. *Qualitative Research*, 15(5), 616-632.
- Tilley, L., & Woodthorpe, K. (2011). Is it the end for anonymity as we know it? A critical
  examination of the ethical principle of anonymity in the context of 21st century demands on the
  qualitative researcher. *Qualitative Research*, 11(2), 197-212.
- UK Data Service. (n.d.). *Anonymisation*.
  https://ukdataservice.ac.uk/learning-hub/research-data-management/anonymisation/
