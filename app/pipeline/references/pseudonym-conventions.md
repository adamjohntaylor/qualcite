# How replacements are written

This note says what stands in an anonymised transcript in place of each kind of identifier: the
forms Qualcite writes itself, and the forms to follow when you type a substitution of your own in
the review workbook or the Anonymisation Table. Consistency across transcripts depends on the same
forms being used every time. It is reading matter: no part of the program reads this file.

The file keeps its older name. Qualcite does not give participants pseudonyms: a participant is
known by a code (section 1.2).

The examples are invented.

## 1. People

### 1.1 Researchers

`[Researcher N]`. The number is given at the build, in order, and is recorded on the Researchers
sheet of the table. A researcher who appears in many transcripts keeps the same number. A code you
type on the Speakers sheet of the review workbook is used in its place.

### 1.2 Participants

A code: the code of the participant's group and a number, written bare, with no brackets: `P3`,
`SL2`. In a project with no groups it is `P` and a number.

- Qualcite gives the code when the table is built, to each participant whose *Pseudonym or code*
  cell on the Speakers sheet is blank. Leave it blank.
- Numbers run in the order of the interviews within each group. A number once given is never given
  again and never changed by a build.
- The code is recorded on the Participants sheet, in the column that keeps its older heading,
  *Pseudonym (first name)*.
- The code names the interview: `SL2`, then `SL2_2` for a second interview with the same person.
- A value typed in *Pseudonym or code* is used exactly as it stands. To bring such a value, or a
  code that no longer matches its group, into line, see `docs/HOWTO-participant-codes.md`.

A code is used, and not a realistic pseudonym, because a code cannot be mistaken for a real name,
cannot collide with a name in the data, and says which group is speaking.

### 1.3 Third parties

`[third party N]`: one number for one person across every interview, and a number in use is never
given again. The local model writes these in its suggestions. Only the name is replaced; a title or
role beside it stays ("Dr [third party 7]", "my manager [third party 2]").

If you type a substitution of your own for a third party, use a bracketed marker of the same kind.
A realistic name may be typed, and the table check reports one name that stands for two people, but
a marker cannot be taken for a real person.

### 1.4 Two people with the same name

Two different people who share a first name ("Mark from the regional office" and "Mark my deputy")
have two different markers. Tell them apart in their rows (the Form column), and do not make them
one. Where a wording is one person in some places and another elsewhere, a row can be limited to the
cues where it applies (the *Only at* column).

### 1.5 Short forms, nicknames and other spellings

Treat them as the same person where the context confirms it ("Liz" for "Elizabeth"). Each form is a
row of the table with the same substitution and the same *Normal form*. A mishearing by Zoom is
recorded the same way.

## 2. Organisations and programmes

`[descriptor L]`: a plain descriptor and a capital letter. One letter stands for one organisation
across every interview: `[school A]`, `[school B]`, `[council A]`, `[programme A]`. After `Z` come
`AA`, `AB`.

In the local model's suggestions the descriptor is one plain word: a word from the name itself where
it has one (*school*, *college*, *university*, *council*, *department*, *service*, *centre*,
*association* and the like), otherwise *organisation*, or *programme* for a programme.

Where you type your own, build the descriptor from what the analysis needs and leave out the rest:

| Element | Examples |
|---|---|
| Governance | independent, government, community-based |
| Sector or type | secondary school, university, community education provider, government agency |
| Scale or region, where needed | regional, metropolitan, national |

Order: governance, then sector, then scale or region: `[independent secondary school A]`,
`[national research body B]`. Keep the letter, so that two organisations of one type stay apart.
Once a descriptor is in the table, do not vary its wording.

## 3. Places

`[descriptor L]`, as for organisations: `[place A]`, `[street B]`, `[park A]`. In the local model's
suggestions the descriptor is a word from the name where it has one, otherwise *place*.

Where you type your own, choose the level that fits:

| Level | Use when | Example |
|---|---|---|
| A suburb of a large city | Nothing distinctive ties the participant to it | `[inner-city suburb A]` |
| A part of a city | A suburb would still be a risk | `[outer suburbs A]` |
| A large city | Nothing depends on it | the city's name, kept |
| A regional town | The town is small and the role would identify | `[regional town A]` |
| A region | Several linked towns | `[region A]` |

The principle: generalise to the smallest unit in which the participant is no longer the only X
in Y.

## 4. Dates

| Form | Use when |
|---|---|
| `[date redacted]` | A date of birth or another date particular to a person. This is what the local model suggests. |
| The month and year | The month matters to the analysis. |
| The year | Only the year matters. |
| Kept as said | A public event, or a year that gives only the general order of a career. |

## 5. Contact details

| Kind | Replacement |
|---|---|
| E-mail address | `[email address redacted]` |
| Web address | `[web address redacted]` |
| Phone number | `[phone number redacted]` |
| Anything else (a postal address, a handle, an account name) | `[contact detail redacted]` |

The scan finds e-mail addresses, web addresses and phone numbers by rule and suggests these. Its
rule for phone numbers knows Australian forms; a number in another form is for the local model or
the researcher to find. A web address of a public body can be kept where it does not identify the
participant.

## 6. A role or description that identifies

There is no fixed form, and Qualcite suggests none. Reword the passage to drop the singular part:

- "the only X in Y" becomes "an X in [place A]"
- "the longest-serving Z" becomes "a long-serving Z"
- "the first director" becomes "an early director"

Enter the whole wording as a row of the table, with the rewording as its substitution.

## 7. Speaker labels

A speaker's label is anonymised as the text is. A participant's turns are labelled with their code,
a researcher's with `[Researcher N]`. Where a label holds a name and something more (a name and an
organisation, a name and pronouns), each part the table holds is replaced.

A label the table does not cover stops that transcript being written, because it is probably a real
name: set the speaker's row in the review workbook. A label that identifies nobody, such as
`Speaker 1`, passes through as it is.

## 8. Capitals

- A wording in the table that starts with a capital matches only where the text has that capital:
  `Cross` does not catch `cross`. The rest of the wording is matched in any case.
- A wording entered in lower case, and a first name Qualcite derives from a full name, match in any
  case.
- A leading *The* in a wording is optional in the text.
- A wording with no capital at all (a name Zoom wrote in lower case) needs a row of its own.

The replacement is written as the table has it.

## 9. Whole words and possessives

Only whole words are matched. A possessive is matched and kept: "Dana's classroom" becomes "P3's
classroom", or "[third party 4]'s classroom".

## 10. A name that is to be kept

To keep a name as it is, set its Decision to *keep* in the review workbook. It goes on the *Retained
verbatim* sheet of the table with a short reason ("public figure cited as a theorist", "organisation
named in the consent form as public"). A name on that sheet is protected across the whole project:
no other row replaces it.
