# Qualcite: privacy impact assessment

**Status:** written by an AI session (Claude Code) on 24 December 2026 from the program's code and its checks; corrected and signed off by Dr Adam Taylor the same day. Written at version 6.4.0 and brought up to date at 6.4.3, at his word, for what changed in 6.4.1 (sections 3, 4, 5.4 and 8). It describes what the program does with personal information. It does not describe any one study.

It covers the program. A study that uses Qualcite still needs its own assessment under its own ethics approval: who the participants are, what they were told, and what the University requires.

## 1. What this is about

Qualcite is a program that runs on a researcher's own Windows computer. It takes recorded interviews (Zoom's transcript and recording), replaces names and other identifying wording, and produces: an anonymised project that can be coded by hand or by an AI; a research site, on the same computer, where the interviews are read with real names beside their recordings; and files for NVivo.

- Ethics approval reference: The ethics approval for a project should be written in the settings for project sites constructed with Qualcite. A site will build without it, but data without it should not be trusted at face value. A package for a co-researcher is not written without it.
- The legal basis for holding the information (for example, the consent given, and the Acts and University policies that apply): Consent for holding information is based on the HREC ethics approval held.
- How long the information is kept, and how it is destroyed: Information is generally to be kept for seven years.
- Who, by name or role, the approval lets see identifiable material: Only researchers named in HREC ethics approvals should see data in Qualcite constructed research sites.

## 2. What is held

| Kind | What it is | Identifies people? |
|---|---|---|
| Raw transcripts | Zoom's `.vtt` files: everything said, with speakers' names as Zoom had them | Yes |
| Recordings | Video or audio of each interview: faces and voices | Yes, and cannot be anonymised |
| Zoom chat files | Kept, never read by Qualcite | May |
| The Anonymisation Table | A workbook: each real name or identifying wording, and what replaces it | Yes: it is the key that links the two |
| Review workbook, audit records, the model's working files | What was replaced where; what the local model suggested | Yes |
| Normalised and tidied transcripts, "twins" maps | The real wording, tidied, and the exact list of replacements | Yes |
| The built site, and the NVivo file with recordings | The interviews as spoken, with real names | Yes |
| Corrections typed on the site | A turn as the researcher corrected it | Yes |
| Anonymised transcripts and texts | Names replaced by codes (`P3`, `SL2`) and bracketed labels | Not by name. See section 6 |
| The project file, the `.qdpx`, the AI export | The codebook, codings, notes and anonymised text | Not by name. See section 6 |
| Dialogues with an outside AI | What the researcher typed and what the AI answered | Should not; see 5.4 |
| Settings | The outside AI's address and API key; the local model server's key | The researcher's own account, not participants |

## 3. Where it is held

Qualcite keeps two places apart, and refuses to set a project up with one inside the other.

**The locked store** holds everything in the "Yes" rows above. It is a folder `Qualcite-locked\<project>` in the researcher's University OneDrive. A local disk is refused. It is therefore held, and backed up, by Microsoft under the University's agreement. Tenancy will differ institution by institution.

**The project folder** holds the anonymised rows only. It is wherever the researcher puts it. It is the one folder that may be handed to an AI tool.

**On the computer itself**, outside both: the language model and its server (`%LOCALAPPDATA%\Qualcite`), the browser profiles of Qualcite's windows, and Qualcite's settings (`config` in its own folder). The profiles hold, while a window is open, the key that window was given (cleared when it closes), the size chosen for the page, in the browser's own history the address the window was let in by (a landing, which gives nothing after 20 seconds, or a site's place, which ends when the site is closed), and, for a site, **the last searches made on its Search page, which may be names**.

## 4. Who can reach it

| Who | What they can reach | What stands in the way |
|---|---|---|
| The researcher, signed in to Windows | Everything | Windows sign-in; the University's management of the computer |
| Another person at the same Windows account | Everything | Nothing in Qualcite. Qualcite has no password of its own |
| Another program running under the researcher's account (including malware) | Everything: it can read the files directly | **Nothing in Qualcite, and Qualcite does not claim to stop it** |
| Another program that only asks Qualcite's or a site's address for a page | Since 6.4.0, nothing of the interviews: no page, search file, recording or key except to the window Qualcite itself opened. Since 6.4.1 the address a window is sent on to (a landing) gives the key for 20 seconds to anything that asks by that address; the address is told only to the window | Fixes 1 and 2 of 6.4.0. Before 6.4.0 it could read every interview from an open site |
| A page of another website, open in a browser on the computer | Since 6.4.0, nothing | The same, and headers that forbid another site loading the files. Before 6.4.0 only the browser's own rules stood in the way |
| Another program that reads what programs were started with, and is quick | It can use a window's one-time ticket before the window does, and is then let in until the window arrives | The second use is noticed: the key or the site's place is changed at once, which shuts it out, and the researcher is told. In the moments between, it could read |
| An AI tool given the project folder | Anonymised material. Since 6.4.0 it cannot make Qualcite fetch anything from the locked store by changing the project file or planting a link | Fix 4 of 6.4.0. Before 6.4.0 one changed line made *Write the AI export* copy a raw transcript into the export |
| The outside AI's provider (through Gatehouse) | Only what the researcher adds to a dialogue: anonymised text, the codebook, counts, and what the researcher types | Gatehouse's wall; it is refused while an unreviewed replacement waits. See 5.4 |
| A co-researcher given a package | A read-only copy of the site with every recording | Only the researcher's choice of whom to give it to. **The package is not encrypted** |
| Microsoft, as the provider of OneDrive and Windows | The locked store, as stored files | The University's agreement |
| Other computers on the network | Nothing | Every program listens on `127.0.0.1` only |

## 5. Each way information leaves the locked store

### 5.1 Into the project folder, anonymised

The run (step 4, *Build the project*) replaces every wording the Anonymisation Table holds and writes the result in the project folder. **What reduces the risk:** the table is drafted by a language model on the researcher's own computer and every row is the researcher's to accept; rows the model added are marked and must be reviewed before anything goes to an outside AI; an optional second reading of the anonymised copies by the same local model. **What remains:** a name the table does not hold is not replaced. A name misheard by Zoom in a way nobody listed is not replaced. Nothing detects identification by circumstance (section 6).

### 5.2 Words typed on the site

A code's name, its description and a note on a coding are typed while reading real names, and are kept in the project folder. **Since 6.4.0** each goes through the table before it is kept, and *Write the AI export* does the same for what was typed earlier. **What remains:** only what the table holds is replaced; a new name typed there passes. Earlier copies of the project file in the project folder's `backups` still hold whatever was typed before 6.4.0. For a real project, these copies may need to be looked through or removed before the folder is given to an AI.

### 5.3 To the language model on the same computer

The local model reads raw wording. It is a program on the same computer, reached at `127.0.0.1` with a key, and Qualcite has checks that fail if any part of it could connect anywhere else. Nothing leaves the computer. **Not yet confirmed from outside the program** (by watching the network): see the test report.

### 5.4 To an outside AI, through Gatehouse

Gatehouse is a separate program and the only part that can reach the internet, at one address. It is given the AI export (anonymised) and its own folder, and refuses the rest. Each turn of a dialogue sends: fixed rules, the researcher's description of the study, the codebook, counts, and interview text only where the researcher adds it. **The description of the study and what the researcher types are sent as typed** (a decision of 16 December 2026): a name typed there goes to the provider. What the provider keeps, and for how long, is the provider's: Help gives the provider's own statements and this Help text can be easily adjusted by the researcher in `app/ui/help.txt`. **Since 6.4.0** the API key is forgotten if the provider or the address is changed, and a key is saved only for the provider and address the Settings card showed, so it cannot be sent to an address it was not typed for.

### 5.5 To a co-researcher, as a package

A dated folder and zip: the site, read-only, with every recording, opened on another computer with no program. It carries the approval reference and the names of its holders on every page. **It is not encrypted, and nothing stops it being copied.** How it is carried (a University share, an encrypted drive) is outside Qualcite.

### 5.6 To NVivo

An identifiable NVivo file with recordings is written in the locked store. Where it goes from there is the researcher's act.

### 5.7 Into the conversation with an AI assistant, by the researcher's own hand

Qualcite cannot prevent a screenshot or a paste. The project's standing rule is that no page of a site, and no part of step 3 of a real project, is ever shown to an AI.

## 6. Re-identification without names

Replacing names does not make people unidentifiable. This matters most in a small or prominent group, such as system leaders, principals of named kinds of school, or anyone whose role is held by few people.

**How someone could be picked out from anonymised text:**

- **Role and sector together.** "The only regional director who came from the Catholic sector" identifies one person to anyone who knows the field, with no name in it.
- **Events.** A school closure, a merger, a public inquiry, an award, a dated policy change that the person led.
- **Places and sizes.** A town, a region, "our 2,300 students", a campus count.
- **Dates and sequences.** "When I started in 2019, straight after the review."
- **Manner of speaking.** Distinctive phrases, known to colleagues.
- **The group's code.** A participant's code carries their group (`SL2` is the second system leader). In a group of three, the group alone narrows it to three.
- **Linking interviews.** One participant naming another's project, or two describing the same meeting.
- **The codebook.** A code named for an event or a role carries the same risk as the passage.

**What Qualcite does about it:** the table can hold any wording, not only names, so a role, a place or an event can be replaced where the researcher lists it; the local model's draft suggests organisations and places as well as people. **What it does not do:** it does not measure how identifiable a passage is, does not warn about a small group, and does not generalise roles, dates or numbers by itself.

**What reduces the risk, and is the researcher's to do:**

- Read each anonymised interview of a small group once with this list in hand, before any outside AI sees it.
- Replace or generalise role, sector, place, dates and numbers where together they point to one person; consider whether group codes should be used at all for a group of fewer than about five.
- Decide what quotations may be published, and whether composite or paraphrased quotations are needed for the smallest groups.
- Treat the anonymised project as **confidential, not public**, whatever has been replaced.

## 7. Risks, and what reduces them

| Risk | How likely, in the writer's view | What reduces it | What remains |
|---|---|---|---|
| Malware or another person on the researcher's account reads the locked store | Depends on the computer's own protection | University management of the computer; Windows sign-in and disk encryption | Not reduced by Qualcite |
| A participant is recognised from anonymised text by role, event or place | Real for a small group | Section 6 | Cannot be removed by a program |
| A name the table does not hold reaches an outside AI | Possible | Review of the table; the optional second look; the researcher reading the export | A missed name goes out |
| The researcher types a name into a dialogue with the outside AI or the study's description | Possible | Help says so | Sent as typed |
| A package is lost or copied | Depends on how it is carried | Approval reference and holders on every page; read-only | Not encrypted |
| An AI tool with access to the project folder reaches identifiable material | Was possible in 6.3.1; the ways found are closed in 6.4.0 | Fix 4; `tests/test_security.py` | A way not yet found. The tests were by an AI of the same family that wrote the program |
| Another program or website reads an open site | Was possible in 6.3.1; closed in 6.4.0 for the ways tested | Fixes 1 and 2 | Readable by the first row's attacker |
| Recent searches (possibly names) stay in the site window's browser profile | Certain, on the researcher's own computer only | They are outside OneDrive and outside the project folder | Readable by the first row's attacker |
| A part Qualcite depends on has a known fault | See `SBOM-6.4.0.md` | The model server listens on this computer only, with a key; the model file is checked by its hash | Python 3.13 no longer has Windows installers for its fixes |

## 8. What has and has not been tested

The test of 24 December 2026 and its retest are in `SECURITY-TEST-REPORT-6.4.0.md`. That report also records that 6.4.0, as released, shut Qualcite's own window out at every start but a computer's first, although every check had passed, and that 6.4.1 repaired it: use 6.4.1 or later. The tests were run on an invented study only. Nothing in this document, or that one, says Qualcite is secure or validated; they say what was tried, on what, and what happened.

