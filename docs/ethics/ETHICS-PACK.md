# Qualcite: an ethics pack for researchers

**For:** a researcher who will use Qualcite in a study and has to describe it to a Human Research Ethics Committee (HREC), in a data management plan, and to participants. **Also for:** a committee member or research-data officer who wants to know what the program does with interview data.

**Status.** Written at version 6.5.1 (24 December 2026) by an AI session (Claude Code) from the program's code, its checks and measurements made that day, with the national documents listed in section 13 read for the purpose. **It has not yet been reviewed by Qualcite's author or by an ethics officer.** It describes the program. It does not describe your study, and it is not ethics approval or legal advice. Where it says *confirm locally*, the answer depends on your institution and could not be checked from here.

**How to cite Qualcite:**

> Taylor, A. J. (2026). *Qualcite: A research tool for qualitative researchers* [Software]. The University of Melbourne. https://doi.org/10.26188/35471080

---

## Contents

1. How to use this pack
2. Qualcite in one paragraph, for a committee
3. The data at each stage, and how identifiable it is
4. Where artificial intelligence is used, and where it is not
5. Answers to NHMRC's questions about research involving AI
6. Answers to the questions an ethics form asks about data
7. A data management plan, heading by heading
8. Words for participants
9. How well the anonymisation works: the evidence
10. Checking your own study, and reporting the result
11. What Qualcite does not do, and what you must declare
12. Words for a methods section
13. Sources
14. A checklist before you submit

---

## 1. How to use this pack

1. **Decide which of three ways you will use Qualcite.** Everything else follows from it.

   | | What you do | AI that reads participants' words |
   |---|---|---|
   | **A. Local only** | Anonymise, tidy, read and code by hand | A language model on your own computer. Nothing is sent to anyone |
   | **B. Local, with an outside AI coding anonymised text** | As A, then give the anonymised export to an AI service of your choice, yourself | As A, and an outside AI service reads **anonymised** text |
   | **C. As B, through Gatehouse** | As A, then work out prompts in a dialogue with an outside AI from inside Qualcite | As A, and one outside AI provider is sent the **anonymised** text you add |

2. **Copy the paragraphs you need.** Text in a box like the one below is written to be pasted into a form and then changed to fit your study. Text in square brackets is yours to fill in.

   > A paragraph to adapt looks like this. [Your detail goes here.]

3. **Do not claim more than the pack does.** In particular, do not write that the data are "de-identified" or "non-identifiable". Section 3 says why and what to write.
4. **Read section 11 before you submit.** A committee is better served by the limits than by the features.

---

## 2. Qualcite in one paragraph, for a committee

> Qualcite (Taylor, 2026) is a program that runs on the researcher's own Windows computer. It takes the recording and transcript that Zoom makes of an interview and produces (a) an anonymised copy of each transcript, in which names and other listed identifiers are replaced by codes and labels, and (b) a private research site on the same computer, where the research team reads each interview with real names beside its recording and codes it. Identifiable material (recordings, raw transcripts, and the table that links each real name to its replacement) is kept in a separate folder in the researcher's institutional OneDrive, apart from the anonymised project. Names are found, and the wording is tidied, by a language model that runs on the researcher's computer; no transcript text is sent anywhere for this. The researcher reviews and accepts every replacement. Optionally, the researcher may give the anonymised copies, and only those, to an outside AI service to assist with coding. Qualcite has no accounts, sends no usage data, and contacts the internet for one thing of its own: to ask, when the researcher presses a link, whether a newer version has been published.

---

## 3. The data at each stage, and how identifiable it is

### Two vocabularies

Ethics forms commonly ask you to choose between *individually identifiable*, *re-identifiable (coded)* and *non-identifiable* data. The *National Statement on Ethical Conduct in Human Research 2025*, in effect from 23 June 2026, deliberately does not use those terms as categories, "due to ambiguities in their meanings" (Chapter 3.1, footnote 6). It asks instead that identifiability be treated as "a characteristic that exists on a continuum", that may "change during the life of a research project", and that reviewers look at the risk of harm if identity is ascertained and the effort that would take at each stage. The table below gives both.

| Stage | What it is | Where it is kept | On a form's three categories | In the National Statement's terms |
|---|---|---|---|---|
| Recordings | Video or audio: faces and voices | The locked store (institutional OneDrive) | Individually identifiable | Identifiable, and cannot be made otherwise |
| Raw transcripts | Zoom's text of everything said, with speakers' names | The locked store | Individually identifiable | Identifiable |
| The Anonymisation Table | A workbook: each real name or identifying wording, and its replacement | The locked store | Individually identifiable | **The code key.** Whoever holds it can reverse the anonymised copies |
| Working files of the local model, tidied wording, the built site, the NVivo file with recordings | Real wording, real names | The locked store | Individually identifiable | Identifiable |
| **Anonymised transcripts, the project file, the `.qdpx` file, the AI export** | Names replaced by codes (`P3`) and labels (`[organisation A]`) | The project folder | **Re-identifiable (coded)** | Identifiers "replaced by a code", where "it remains possible to re-identify a specific individual (e.g. by unlocking the code or linking to other data sets)" |
| A package for a co-researcher | A read-only copy of the site with every recording | Where you put it | Individually identifiable | Identifiable |

### What to call the anonymised copies

**Call them *coded* or *re-identifiable*. Do not call them de-identified or non-identifiable.** Three reasons:

- **You hold the key.** The Anonymisation Table exists so that the anonymised data can be audited back to the raw data.
- **Replacing names is not de-identification.** Occupations, places, events, dates and a person's way of speaking remain. In a small or prominent group a participant may be recognised with no name present. Victoria's privacy regulator puts it directly: "Just because personal information has been pseudonymised, does not mean it is de-identified", and organisations "should assume de-identified unit-record level data can be re-identified" (OVIC, *Guidelines to the Information Privacy Principles: Key Concepts*, paras 1.47 and 1.48).
- **A name the table does not hold is not replaced.** Section 9 gives the measurements.

The practical consequence: **treat the anonymised project as confidential research data,** not as something that may be published or deposited as it stands, and assume that privacy law may still regard it as personal information.

> The study will hold data in two forms. Recordings, raw transcripts and the table linking real names to their replacements are individually identifiable and are kept in [the University's OneDrive], in a folder separate from all other project material. Working transcripts are coded (re-identifiable): names and other identifiers listed by the researcher are replaced by participant codes and bracketed labels. The researcher retains the key. Because indirect identifiers such as role, place and circumstance remain in coded transcripts, they are treated as confidential and are not regarded as non-identifiable.

---

## 4. Where artificial intelligence is used, and where it is not

| | What it does | Whose computer | What it reads | Is it your choice? |
|---|---|---|---|---|
| **Zoom's transcription** | Turns the recording into the transcript Qualcite starts from | Zoom's | The recording | It happens before Qualcite, under your institution's agreement with Zoom. **Your application must cover it; Qualcite does not** |
| **The local model: finding names** | Reads each raw transcript and suggests names, places, organisations and misheard names for the Anonymisation Table | Yours | Raw transcripts, real names | Optional for the first draft; used in every run to look for misheard forms of names already in the table |
| **The local model: tidying** | Removes fillers and false starts from the wording, a short piece at a time | Yours | Transcripts with every listed name hidden behind a placeholder | Part of every run |
| **The local model: a second look** | Reads each anonymised copy and lists anything that could still identify someone | Yours | Anonymised copies | Optional |
| **An outside AI: coding** (use B) | Suggests codings of anonymised passages | The provider's | The anonymised export only | Optional. You give it the export yourself; Qualcite does not contact it |
| **An outside AI: Gatehouse** (use C) | A dialogue to work out a prompt for themes or codebook changes | The provider's | The codebook, counts, what you type, and anonymised text only where you add it | Optional. A separate program, started only if you start it |

**What no AI does in Qualcite.** No AI decides what is replaced: every row of the table is the researcher's to accept or reject. No AI codes without the researcher importing its codings, which are recorded under the AI's name and kept apart from the researcher's own. No AI interacts with participants. Nothing a participant said is used to train any model by Qualcite.

**The local model, exactly.** The model is `Qwen3.5-9B-Q4_K_M.gguf`, an openly published language model, run by llama.cpp's server (build b13024). `Setup.cmd` installs both and checks each file against a fixed SHA-256. The server listens only on the same computer, with a key that Qualcite makes. Qualcite's own checks fail if any part of the main program could connect to another computer. The model file does not change with use: it does not learn from the transcripts.

---

## 5. Answers to NHMRC's questions about research involving AI

NHMRC's *Guide for assessing research involving Artificial Intelligence, Machine Learning and Large Language Model Technology* (Australian Health Ethics Committee, 2 December 2025) sets out a questionnaire of eight questions for research in which AI is used in a way that is not routine. Some committees require it with every application. Qualcite's use of a language model to prepare transcripts is "automation", and AI-assisted coding is "generation", in the guide's terms; both call for the questionnaire. The answers below are for the program. **Add your own study's detail to each.**

**1. At which stages is AI used?**

> Data management: a language model running on the researcher's own computer is used to find names and identifying wording in interview transcripts, and to tidy the wording of transcripts. [If use B or C:] Data analysis: an outside AI service is used to suggest codings of anonymised transcripts, which the researcher reviews. AI is not used in recruitment, data collection or any contact with participants. [Zoom's automated transcription, if used, is at data collection and is described at [where].]

**2. How is the AI tool used at each stage?**

> Finding identifiers: the local model reads each transcript and lists people, places, organisations and other identifying wording, including names the transcription misheard. Its list is a set of suggestions. The researcher accepts, changes or rejects each one before it enters the Anonymisation Table, and only what the table holds is replaced. Tidying: the local model rewrites each transcript a short piece at a time to remove fillers and false starts, with every listed name hidden behind a placeholder. Each answer is put to automatic checks (nothing added, nothing left out, placeholders intact, numbers kept, alignment with the original); an answer that fails any check is discarded and the original wording stands. [If B or C: describe what the outside AI is asked to do, and that its codings are imported under its own name and reviewed.]

**3. Will participant data be entered into an AI system operated by a third party?**

Use A:

> No. The language model runs on the researcher's own computer. No transcript text, recording or name is sent to any other computer. (NHMRC's guide notes that "use of local AI running on researchers' hardware" may mitigate the concerns this question raises.)

Use B or C. The honest answer is yes, in coded form:

> Yes, in coded form only. Transcripts in which names and listed identifiers have been replaced are given to [provider and product]. Recordings, raw transcripts and the key are never given. (a) Retention: [what the provider states, with the date you read it and a link]. (b) Licence conditions: [the terms you are using it under: an institutional licence, or an API agreement]. (c) Training: [whether the provider states that inputs are used to train models, and the setting you have chosen]. (d) Disclosure by the provider: [what the terms say]. The service [is / is not] hosted in Australia; [if not: this may be a disclosure outside Australia, which participants are told about and consent to].

Qualcite cannot answer (a) to (d) for you: they depend on the provider and the terms you hold. What Qualcite does is hold the export back until every row the local model added to the table has been reviewed and every waiting suggestion has been decided.

**4. Where did the tool's training data come from, and does it represent the population?**

> The local model is a general-purpose language model published by a third party; its training data are as its publisher describes and are not documented by Qualcite. It is not used to make any judgement about participants. It is used to recognise names and identifying wording and to remove fillers from speech. Its known weaknesses for this purpose are stated in the evidence for Qualcite (ethics pack, section 9): [add any that matter for your participants, for example names or place names in languages the model handles less well, or strongly accented or dialect speech as transcribed]. These are addressed by the researcher's review of every replacement and by reading the anonymised copies.

Be candid here if your participants' names, languages or ways of speaking are ones a general model is likely to handle badly. The measurements in section 9 are on invented English-language interviews with Anglo-Australian names.

**5. The tool's characteristics**

> (a) Validation: Qualcite's anonymisation has been measured by its author on an invented study with an answer key (ethics pack, section 9). It has not been independently validated, and not on real interviews. For this study the researcher will check a sample of the anonymised transcripts against the recordings and report the result (section 10). (b) The model is non-adaptive: it is a fixed file, verified by its SHA-256, and does not learn from the study's data. (c) Not applicable. (d) Reproducibility: the model is asked at temperature 0 with a fixed seed, and each run records the model file and its SHA-256, the server build, the version of each instruction given to the model, and the bounds of each check. A repeat of the author's measurement at a later version gave identical counts. (e) The tool does not interact with participants. It is operated by the researcher.

**6. Human oversight**

> (a) Every replacement is the researcher's decision. The model's suggestions are shown with the sentence each stands in and are accepted or rejected one by one. Replacements the model adds during an unattended run are marked as unreviewed, and anonymised text cannot be exported for an outside AI until each has been reviewed. (b) Tidied wording is checked automatically against the original, and any turn can be corrected by the researcher against its recording. (c) [Name who on the team reviews the model's output, and their familiarity with the interviews.] (d) Each run produces a report of what the model changed and what was reverted, which the researcher reads. (e) [Training: for example, the team has read Qualcite's Help and this pack.]

**7. Risks**

> The main risk is that an identifier is not found and remains in a coded transcript. It is most likely for a name without a capital letter, a role or circumstance that fits one person, and a number spoken as words. Mitigation: the researcher's review of the table, an optional second reading of each coded transcript by the local model, and the researcher's own reading of coded transcripts before any leave the research team; success is evaluated by the sample check in section 10. A second risk is recognition of a participant from indirect details in a small group; this is managed by [generalising role, place and dates for the groups concerned; not using group codes for groups under five; paraphrasing quotations]. A third is that tidying alters meaning; automatic checks discard any answer that adds or drops content, and analysis is done on the site against the recording. [If B or C: the risks of the outside service, as answered at question 3.] Risks are reassessed [when the table is changed, and before any export].

**8. What are participants and the public told about the use of AI?**

> Participants are told in the information statement that their interview will be transcribed automatically, that software on the researcher's own computer will be used to replace names and tidy the transcript, and [that no AI service outside the University will receive their words / that transcripts with names removed may be analysed with the help of an AI service operated by [provider], which will not receive recordings or names]. Publications will state the software, its version and the model used.

---

## 6. Answers to the questions an ethics form asks about data

**How will the data be stored, and who can access it?**

> Recordings, raw transcripts and the table linking names to their replacements are stored only in [the University's OneDrive], in a folder that Qualcite keeps separate from the working project and refuses to place inside it. They are accessible to [named researchers] through their University sign-in. Coded transcripts and the analysis are stored in [location]. The software runs only on the researcher's University-managed computer, answers only to that computer, and has no network service. Access to the computer is by [Windows sign-in, disk encryption, as managed by the University].

Two things to know before you write this. Qualcite has no password of its own: anyone at your Windows account can open it, so the protection is your computer's. And *confirm locally* that your institution approves OneDrive for identifiable human research data at the classification your data has.

**Will data be shared, and with whom?**

> Identifiable data are shared only with [co-researchers named in this application]. Where a co-researcher needs to read the interviews, the researcher writes a read-only package containing the site and its recordings, labelled on every page with the ethics approval reference and the names of those permitted to hold it. The package is transferred by [an encrypted University file share] and deleted by the recipient at [when].

A package is **not encrypted** and nothing in it prevents copying. How it travels is yours to make safe. Qualcite will not write one until the approval reference is entered.

**Will data be sent outside the institution, the State or Australia?**

- Use A: no, with two exceptions that are not Qualcite's: Zoom's processing of the recording, and Microsoft's storage of OneDrive, each under your institution's agreement.
- Use B or C: the coded transcripts go to the AI provider. State where it is hosted. If it is outside Australia, say so, and obtain consent that covers it. For a Victorian public university the relevant law is ordinarily the *Privacy and Data Protection Act 2014* (Vic) and its principle on transborder data flows; NHMRC's guide makes the same point about the Commonwealth *Privacy Act 1988*. *Confirm locally* which applies to you.

**How long will data be kept, and how will they be destroyed?**

> Data will be retained for [period required by the institution; the national guide gives a general minimum of five years from publication]. At the end of that period the researcher will delete the locked store (recordings, raw transcripts, the table, the site and the working files), the project folder, any exports and packages, and the copies listed in section 11 of Qualcite's ethics pack, and will confirm with [the University's IT service] that OneDrive's own retained versions are removed.

**Can a participant withdraw their data?**

Qualcite has **no single command that removes a participant**. Withdrawal is done by hand, and you should say honestly what is possible:

> A participant may withdraw their interview until [date or stage, for example the start of analysis]. On withdrawal the researcher will delete the participant's recording and raw transcript, remove their rows from the Anonymisation Table, delete their coded transcript and codings, and rebuild the project and site. After [stage] it will not be possible to remove their contribution from analysis already completed, from backups kept by the storage service, or from coded transcripts already given to [an outside AI service / co-researchers].

The places a participant's material is held are listed in section 11. Removal by hand has not been tested by Qualcite's author: try it on a copy of your project before you promise it.

**Future use of the data**

> [Specific / extended / unspecified] consent is sought. Coded transcripts [will / will not] be retained for future research. Because indirect identifiers remain in coded transcripts, they will not be placed in an open repository; any future sharing will be mediated and subject to [conditions].

The National Statement expects data to be kept in a form that allows future research unless there are justifiable ethical reasons, such as "unmanageable risks to the privacy of research participants" (3.1.49). If you will not deposit the coded transcripts, that is the reason to give.

---

## 7. A data management plan, heading by heading

The National Statement asks every project for a data management plan (3.1.44) and lists what it should cover. The same eight headings are in *Management of Data and Information in Research*, the guide that supports the Australian Code. What Qualcite contributes under each:

| The plan should cover | What Qualcite does | What is yours to add |
|---|---|---|
| (a) Physical, network and system security | Identifiable material in institutional OneDrive only; a local disk is refused. All programs answer to the same computer only. Pages open only in the window Qualcite opens. No cookies. The local model's server takes a key | The computer's own protection: sign-in, encryption, management by the institution |
| (b) Policies and procedures | A fixed workflow: nothing reaches an outside AI until the table is reviewed | Your institution's policies; who does what |
| (c) Contracts, licences and confidentiality agreements | None of its own. No account, no telemetry | Zoom; Microsoft; any AI provider; agreements with co-researchers |
| (d) Training | Help in the program; this pack | What your team has read and been shown |
| (e) The form in which data are stored | Identifiable and coded data in two separate places, neither inside the other; the key kept with the identifiable data | Where the project folder is kept |
| (f) Purposes of use or disclosure | A record of every package written, and of every export | Your purposes |
| (g) Conditions of access by others | Packages carry the approval reference and the names of their holders on every page | Who, and how they receive it |
| (h) What is communicated to participants | Section 8 of this pack | Your information statement |

The National Statement also asks researchers to reduce the risk of identification by "separation and separate storage of identifiers and content information" and by "separating the roles of those responsible for management of identifiers and those responsible for analysing content" (3.1.40). Qualcite does the first by construction. The second is only partly met: the research site shows real names to whoever codes on it. If your design needs coders who never see names, they must work from the coded project (the `.qdpx` file in NVivo), not from the site.

---

## 8. Words for participants

The National Statement lists what participants should be told, including "how privacy and confidentiality will be protected" and "the participant's right to withdraw ... and whether it will be possible to withdraw data" (2.2.6). Three versions follow, one for each way of using Qualcite. Use plain words; these are a starting point.

**Use A: local only**

> Your interview will be recorded on Zoom, and Zoom will produce a written transcript automatically. The recording and transcript will be kept in the University's secure storage and seen only by the research team. We will use software on the researcher's own computer to replace your name, and the names of people, places and organisations you mention, with codes, and to tidy the transcript. This software includes an artificial intelligence language model that runs on the researcher's computer. Your words are not sent to any AI service or company for this. A member of the research team checks every change.

**Use B or C: an outside AI reads coded transcripts**

> [The paragraph above, then:] To help us analyse the interviews, we may use an artificial intelligence service operated by [company]. It will be given only transcripts from which names have been removed. It will not be given your recording, your name, or the list that links names to codes. [Company] states that [it does not use this material to train its systems and deletes it within [period]]. Its computers are in [country]. Removing names does not make it impossible to recognise someone from what they say about their work or circumstances, so we will [also remove or generalise details such as your role and workplace] before any transcript is given to the service.

**For a small or prominent group, add**

> Because few people hold roles like yours, someone who knows the field might recognise you from details of your work even without your name. We will [describe what you will do: generalise roles and places, check quotations with you before publication, not quote directly].

**On withdrawal**

> You can withdraw your interview at any time until [date or stage] by contacting [name]. If you do, we will delete your recording and transcript. After [stage] we will not be able to remove your contribution from analysis that has already been done.

**A consent item, where an outside AI is used**

> ☐ I agree that a transcript of my interview, with names removed, may be analysed with the help of an AI service operated by [company], whose computers are in [country].

---

## 9. How well the anonymisation works: the evidence

### What is being measured

Anonymising a transcript has two parts, and they fail in different ways.

- **Finding** what identifies someone. This is a matter of judgement and is never complete. In the terms used for evaluating text anonymisation, it is measured by *recall* (the share of true identifiers that were found) and *precision* (the share of what was flagged that needed flagging), against a reference set marked up by a person. Recall is the measure of privacy.
- **Replacing** what has been found, everywhere it occurs. This is mechanical and can be exact.

Qualcite separates them on purpose. Finding is done in layers, with a person deciding: a scan for capitalised names; a reading by the local model; the researcher's review of every suggestion; a second search by the model for misheard forms of names already listed; and, optionally, the model's second look at the coded copies. Replacing is done by one routine from one table.

### What the evidence is, and its limits

**All of the measurements below are on an invented study.** It is called Shared-Ground: seven short interviews about a community garden, about 2,000 words in all, written for the purpose, with an answer key of 44 identifying strings and seven things planted to be hard to find. Every name in it is made up. It is small, it is in English, its names are Anglo-Australian, and it was written by the same hands that built the program. **There is no measurement here on real interviews, and none by anyone independent of the author.** A committee should read these figures as showing that the mechanism works and where it is weak, not as an error rate for your study. Section 10 is how you get a figure for your study.

The model was `Qwen3.5-9B-Q4_K_M.gguf` throughout, on one laptop.

### Replacing: what the table holds is replaced everywhere

Measured on 24 December 2026 at version 6.5.0 (`tools/measure_run.py`; the whole run, with the real model).

| | |
|---|---|
| Identifying strings in the answer key | 44 |
| Of those, held by the Anonymisation Table for this run | 39 |
| Occurrences of those 39 in the seven raw transcripts | 380 |
| Occurrences left anywhere in the project folder after the run (52 files) | **0** |
| The other 5 strings, deliberately left out of the table | each occurred once in the raw transcripts, and **each was still there** in the coded transcript |

The last row is the important one. **A name the table does not hold is not replaced.** The program's guarantee is about replacing, not about finding.

### Finding: the first draft

Measured on 7 December 2026 at version 2.9.2 (`tools/measure_draft.py`). The table held the speakers and nothing else; the scan and the local model then drafted it, before any review by a person.

| | Found | Missed |
|---|---|---|
| The key's identifying terms | 20 of 21 | A surname by itself, where Zoom had split the full name across two captions |
| Things planted to be invisible to a scan for capitals | 6 of 7 | A role that fits one person ("the only ... on the committee") |
| Misheard names, tied to the right name | 5 of 6 | An ordinary first name that was really a mishearing of an organisation, in an interview where someone bears that name |
| Different people or things wrongly given one replacement | 0 of 113 pairs | |
| Forms of one person or thing given one replacement | 6 of 7 pairs | |
| False alarms | 3 | Two ordinary phrases and one general word; each is the researcher's to reject |

As recall, that is 20 of 21 (95%) of the listed terms, before the researcher's review. The sample is far too small for that percentage to be relied on.

### Finding: the second look at the coded copies

Measured on 24 December 2026 at version 6.5.0. The seven things planted in the harder interview were all left out of the table, so all seven were still in the coded copy when the model read it.

| | |
|---|---|
| Found and suggested | **5 of 7**: a first name written without its capital, its short form (tied to it), another first name, a street, and a rival organisation |
| Missed | **2 of 7**: a telephone number spoken as words, and the role that fits one person |
| Also suggested | Two years spoken as words, and one false alarm (a general two-word phrase) |

### Tidying: does it change what was said?

Measured on 24 December 2026 at version 6.5.0, the whole run.

| | |
|---|---|
| Pieces of transcript (about 40 words each) | 91 |
| Sent to the model (the rest are under four words) | 86 |
| Kept as the model tidied them, having passed every check | 86 |
| Put back to the original wording because a check failed | 0 |
| Share of words changed in the tidied pieces | 8.5% |

In earlier measurements the checks did reject answers: a year spoken as words that the model wrote in figures, and a name written as a malformed placeholder. In each case the original wording stood.

### It gives the same answer twice

The run of 24 December 2026 at version 6.5.0 gave the same counts, in every row, as the author's run of 9 December 2026 at version 2.9.17. The model is asked at temperature 0 with a fixed seed. This is evidence of repeatability on one computer; it is not a promise of identical output on different hardware.

### What the wider literature says

- For interview transcripts in particular, most identifiers are not the kinds that standard tools are built to find. Gupta and colleagues (2021), building a reference set of 280,000 words of qualitative interviews, found that "the majority of identifiers in qualitative data" fall outside the standard categories "and [are] not captured by existing systems".
- Reviews of the field find that methods are weakest on indirect identifiers and that evaluation practice is inconsistent (Litvak & Jorge, 2026; Lison et al., 2021).
- Language models can infer personal attributes from text that names no one (Staab et al., 2024). This is a reason for care about which outside AI service is given coded transcripts and with what tools, and it is a risk that replacing names does not address.

Qualcite's own weak points are the same ones: the role, the circumstance, the number spoken aloud.

---

## 10. Checking your own study, and reporting the result

The figures in section 9 are not about your interviews. This check gives you one that is. It takes an hour or two and is the strongest thing you can tell a committee.

**When:** after the table is settled and the run is complete; before any coded transcript leaves the research team.

**What you need:** the research site (which shows real names beside the recording) and the coded transcripts (the `.vtt` files in the project folder's `anonymised` folder, or the `turns` files of the AI export).

1. **Choose the sample before you look.** Decide a number of turns, at least 150 where the study allows, more for a large study. Take them evenly from every interview: every *k*-th participant turn, where *k* is the number of participant turns divided by your sample size. Do not pick turns that look interesting.
2. **Read each sampled turn twice.** First on the site, with real names, noting everything in it that could identify a person: names, places, organisations, roles that fit one person, dates, numbers, events. Then read the same turn in the coded transcript.
3. **Record three counts.**
   - *Identifiers present:* how many you noted on the site.
   - *Replaced:* how many of them are replaced in the coded turn.
   - *Left:* how many are not. Note the kind of each: a name; a place or organisation; a role or circumstance; a date or number.
4. **Put right what you found.** Add each to the table and build the project again. A missed name is very likely to occur elsewhere, and the table replaces it everywhere.
5. **For each small group, read every coded interview whole** with the list in section 6 of the privacy impact assessment (`docs/security/`) in hand. A sample is not enough where a group has few members.

**How to report it:**

> After the Anonymisation Table was settled, [n] participant turns were sampled systematically across all [m] interviews and each was compared with the recording. They contained [a] identifiers; [b] were replaced ([b/a]%) and [c] were not ([kinds]). Each identifier that was left was added to the table and the project was rebuilt. [All interviews in groups of fewer than [x] participants were then read in full for indirect identifiers.]

**If you find none left,** do not write that none remain. With no misses in *n* sampled turns, the most that can be said at the usual 95% level is that fewer than about 3 in *n* turns hold one (for 150 turns, fewer than 2%). Write that.

**If you will not do this,** say in your application that the anonymisation has not been checked on your data, and treat the coded transcripts accordingly.

---

## 11. What Qualcite does not do, and what you must declare

**It does not make interviews non-identifiable.** Section 3.

**It does not find every identifier.** Section 9. It is weakest on a role or circumstance that fits one person, a number or date spoken as words, a name typed or transcribed without a capital, and a mishearing that happens to be an ordinary name.

**It does not judge how identifiable a passage is,** warn you that a group is small, or generalise roles, dates or numbers by itself.

**It does not anonymise recordings.** A name spoken aloud is heard. The site and a package play the recordings.

**It does not protect against someone, or some program, at your own Windows account.** It has no password of its own. What it does stop, and how that was tested, is in `docs/security/`. That testing was done by the author with an AI assistant on an invented study; it is not an independent audit, and those documents say so.

**It does not encrypt a package,** or control what a co-researcher does with one.

**It does not control what an outside AI provider keeps.** That is between you and the provider.

**It does not check what you type.** A name typed into Gatehouse's description of the study, or into a dialogue, is sent as typed.

**It does not check what you connect to an AI assistant.** The project folder holds coded material and may be given to one. The OneDrive folder, a drive letter that stands for it, and anything shown on the site must never be.

**It has no command to remove a participant.** A participant's material is in these places, all of which must be dealt with by hand:

| Place | What is there |
|---|---|
| The locked store: `recordings`, `audio`, `raw`, `chat` | The recording, the raw transcript, the chat file |
| The locked store: the Anonymisation Table and the review workbook | Their rows |
| The locked store: `draft`, `normalised`, `tidied`, `twin`, `edits`, `restore`, `audit` | Working copies with real wording |
| The locked store: `web`, `nvivo` | The site's pages and the NVivo file, rebuilt by the next run |
| The locked store and the project folder: `backups` | Earlier copies of the table, the project file and texts |
| The project folder: `anonymised`, `work`, `qualcite-project.json`, `qdpx`, `ai_export`, `gatehouse` | The coded transcript, its text, its codings, exports, and any dialogue that quoted it |
| OneDrive's own version history and recycle bin | Earlier versions of everything above |
| Outside Qualcite | Zoom's cloud; any package; any export already given to an AI service |

**It was built by one researcher** with an AI coding assistant, and is tested on Windows 11 only. Its licence is CC BY-NC-SA 4.0.

---

## 12. Words for a methods section

Step 4's report, reached from the last segment of the bar on the Workflow page, gives the figures in square brackets for your own run.

> Interviews were recorded and transcribed automatically using Zoom. Transcripts were anonymised and prepared with Qualcite version [6.5.1] (Taylor, 2026). Names of people, places and organisations, and other identifying wording, were listed in an anonymisation table by the researcher, assisted by suggestions from a language model run locally on the researcher's computer ([Qwen3.5-9B, 4-bit quantised], served by llama.cpp); every replacement was reviewed by the researcher. Listed identifiers were replaced by participant codes and bracketed labels throughout. The same local model was used to remove fillers and false starts; each tidied passage was accepted only if it passed automatic checks against the original wording, and [n] of [N] passages were retained as tidied. No transcript text was sent to any service outside the researcher's computer for these steps. [A systematic sample of [n] turns was compared with the recordings; [result, as in section 10].] Coding was carried out [by hand in Qualcite's research site / in NVivo from the exported project]. [Anonymised transcripts were additionally coded with the assistance of [model and version] ([provider]); AI-suggested codings were recorded separately and reviewed by the researcher before inclusion.]

Reference:

> Taylor, A. J. (2026). *Qualcite: A research tool for qualitative researchers* [Software]. The University of Melbourne. https://doi.org/10.26188/35471080

---

## 13. Sources

**Read in full for this pack, 24 December 2026**

- National Health and Medical Research Council, Australian Research Council and Universities Australia (2025). *National Statement on Ethical Conduct in Human Research*. Canberra: NHMRC. In effect from 23 June 2026. https://www.nhmrc.gov.au/research-policy/ethics/national-statement-ethical-conduct-human-research
- Australian Health Ethics Committee, NHMRC (2 December 2025). *Guide for assessing research involving Artificial Intelligence, Machine Learning and Large Language Model Technology*. https://nhmrc.gov.au/node/9555
- NHMRC, ARC and Universities Australia (2018). *Australian Code for the Responsible Conduct of Research*; and (2019) *Management of Data and Information in Research: A guide supporting the Australian Code*. https://www.nhmrc.gov.au/about-us/publications/australian-code-responsible-conduct-research-2018
- Australian Research Data Commons. *Sensitive data*. https://ardc.edu.au/resource/sensitive-data/

**Read as web pages, not as full documents; check the wording before you quote it**

- Office of the Victorian Information Commissioner (2019). *Guidelines to the Information Privacy Principles: Key Concepts* (version 2019.B). https://ovic.vic.gov.au/book/key-concepts/
- Office of the Australian Information Commissioner. *De-identification and the Privacy Act*; and OAIC and CSIRO Data61 (2017), *The De-Identification Decision-Making Framework*. https://www.oaic.gov.au/privacy/privacy-guidance-for-organisations-and-government-agencies/handling-personal-information/de-identification-and-the-privacy-act
- The University of Melbourne. *Human Research Ethics and Safeguards Policy* (MPF1385); *Research Data Management Policy* (MPF1242); *Privacy Policy* (MPF1104). https://policy.unimelb.edu.au/

**Research cited in section 9** (from their published abstracts)

- Gupta, A., Lai, A., Mozersky, J., Ma, X., Walsh, H., & DuBois, J. M. (2021). Enabling qualitative research data sharing using a natural language processing pipeline for deidentification: moving beyond HIPAA Safe Harbor identifiers. *JAMIA Open, 4*(3). https://doi.org/10.1093/jamiaopen/ooab069
- Lison, P., Pilán, I., Sánchez, D., Batet, M., & Øvrelid, L. (2021). Anonymisation models for text data: State of the art, challenges and future directions. *Proceedings of ACL-IJCNLP 2021*. https://doi.org/10.18653/v1/2021.acl-long.323
- Litvak, M., & Jorge, A. (2026). Recent advances in text anonymization: A systematic review. *WIREs Data Mining and Knowledge Discovery*. https://doi.org/10.1002/widm.70127
- Pilán, I., Lison, P., Øvrelid, L., Papadopoulou, A., Sánchez, D., & Batet, M. (2022). The Text Anonymization Benchmark (TAB): A dedicated corpus and evaluation framework for text anonymization. *Computational Linguistics, 48*(4). https://doi.org/10.1162/coli_a_00458
- Staab, R., Vero, M., Balunović, M., & Vechev, M. (2024). Beyond memorization: Violating privacy via inference with large language models. *ICLR 2024*. https://doi.org/10.3929/ethz-b-000720050

**In this release**

- `docs/security/PRIVACY-IMPACT-ASSESSMENT-6.4.0.md`: what the program does with personal information, each way it can leave, and re-identification without names.
- `docs/security/SECURITY-TEST-REPORT-6.4.0.md`, `ASVS-CHECKLIST-6.4.0.md`, `SBOM-6.4.0.md`: what was tested, and the parts the program is made of.
- `docs/DESIGN.md`: how the program is built. Sections 2, 10, 11, 18 and 20 bear most on ethics.
- `docs/HOWTO-bundle.md`, `docs/HOWTO-gatehouse.md`, `docs/HOWTO-update.md`.

**To confirm locally.** These could not be checked for this pack and differ by institution: the wording of your ethics form, and whether it asks about AI or requires NHMRC's questionnaire; whether OneDrive is approved for identifiable human data at your data's classification; your institution's rules on generative AI in research and on which AI services may receive which classes of data; your retention period; and which privacy Act applies to you.

---

## 14. A checklist before you submit

- [ ] I have said which of uses A, B or C applies, and my information statement matches it.
- [ ] I have called the working transcripts *coded* or *re-identifiable*, not de-identified.
- [ ] My application covers Zoom's recording and automatic transcription.
- [ ] I have confirmed that my institution approves the storage I name for identifiable data.
- [ ] If an outside AI will be used: I have named the provider and product, read its terms on retention and training on the day I wrote the application, said where it is hosted, and asked for consent that covers it.
- [ ] I have said who will hold a package, how it will travel, and when it will be deleted.
- [ ] I have said until when a participant can withdraw, and what cannot be undone afterwards.
- [ ] For each small or prominent group, I have said what I will do about indirect identifiers.
- [ ] I have committed to the sample check in section 10, or said that I will not make it.
- [ ] I have entered the ethics approval reference on Qualcite's Settings page.
- [ ] I have cited Qualcite, its version and the model.
