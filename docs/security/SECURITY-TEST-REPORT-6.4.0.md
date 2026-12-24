# Qualcite: security test report

This report describes the security test of 24 December 2026 and the program as it stands at version 6.4.1. Qualcite 6.3.1 was tested, the repairs were released as 6.4.0 and tested again, and a fault in one of those repairs was put right in 6.4.1, all on the same day. The file keeps the name it was given at 6.4.0 because other documents refer to it.

Qualcite is owned and maintained by Dr Adam Taylor, Faculty of Education, The University of Melbourne, called "the owner" below.

## 1. Summary

**What was tested.** Qualcite's three programs (the workflow, a built site's own program, and Gatehouse) were attacked on purpose, on an invented study, by sessions of an AI (Claude). No real study was opened.

**The result.**

- On 6.3.1, 27 checks were made. Fourteen came out as they should and 13 did not.
- The 13 came from four weaknesses. Two more were found in Gatehouse, the part that talks to an outside AI, and one fault in how a malformed answer was refused. That makes the seven findings of section 4.
- Reviews of the repairs, by further AI sessions, found three things the repairs had got wrong or left. One was serious: the first repair of the first two weaknesses could itself be got round. It was replaced before any release.
- All were repaired in version 6.4.0. The attacks were run again on 6.4.0: 31 checks recorded, 31 as they should be. Every attack that could be run on the test computer was refused.
- 6.4.0 was released, and the same day was found to shut its own window out at every start but a computer's first. No other program was involved: it was a fault of the repair, and the tests of 6.4.0 had missed it. Version 6.4.1 repaired it.

**The main limits.**

- This is not an independent assessment. The tests, the repairs, the reviews and this report were all made by sessions of the same kind of AI, which also wrote most of the program.
- The test used an invented study of four interviews.
- A program running under the researcher's own Windows account, which can read the researcher's files itself, was not tested. Nothing in Qualcite can stop it.
- Every check passed at 6.4.0 and the released program could not be opened a second time. A pass in these checks is evidence, not proof.
- Some tests were not run (section 8), and some weaknesses that were found are left as known limits (section 9).

This report says what was tried, on what, and what happened. It does not say Qualcite is secure.

## 2. Scope

### What was tested

| | |
|---|---|
| Before the repairs | Qualcite 6.3.1 (commit `6020675`), on Linux, by an AI session in Claude chat |
| After the repairs | Qualcite 6.4.0, on a University laptop (Windows 11, Python 3.13.17, Microsoft Edge 159.0.4402.78), by an AI session in Claude Code |
| After the fault in 6.4.0 | Qualcite 6.4.1, on the same laptop: the checks of section 5 only. The retest script was not run again |
| Data | **An invented study only** (`tools/make_synthetic_study.py`): four made-up interviews with made-up "real" names, in temporary folders. No real study, transcript, recording, table, site or key was opened at any point |
| The three programs | The workflow (`app/qualcite.py`), a built site's own program (`app/siteserve.py`), and Gatehouse (`gatehouse/`), each as it is started in use |
| Stand-ins | For the outside AI's provider and for the language model, the checks' own stand-in servers on the same computer, with a made-up key. No paid call was made, and nothing was sent to the internet by any program under test |

### The attackers imagined

| | Attacker |
|---|---|
| (a) | Another program on the researcher's computer that asks Qualcite or an open site for pages, as any program may ask `127.0.0.1`. It asks addresses, starts browsers and can see what other programs were started with, and no more |
| (b) | A page of another website, open in a browser on that computer |
| (c) | An AI tool that has been given the project folder, with leave to write in it |
| (d) | Hostile text coming back from an outside AI |
| (e) | The researcher's own slip: a real name typed where it will be kept in the anonymised folder |

### The attacker not tested

A program running under the researcher's own Windows account that reads the researcher's files, or other programs' memory, itself. It needs none of the weaknesses below, and nothing in Qualcite can stop it. Attacker (a) is weaker than that.

## 3. Method

**The attack script.** A script of attacks was written and run on 6.3.1 before any repair, and its results were kept. The same script was run on 6.4.0, changed only where a repair changed the way in: it had read the workflow's key from the front page, and it now tries twenty ways to get that key and must fail. Each check records what was expected, what was seen, and pass or fail. Where a browser was needed, Microsoft Edge was driven by Playwright.

**A control.** One check is a control: the site's protection against hostile text is switched off on purpose, to show that the test would see a fault if there were one.

**Lasting checks.** Each repair also has checks in Qualcite's own test suite, which fail on 6.3.1: `tests/test_security.py`, and named tests in `tests/test_site.py`, `tests/test_app.py` and `tests/test_gatehouse.py`.

**Real windows.** Qualcite and a site were started in real Edge windows as a researcher starts them. At 6.4.0 this was done in a new, empty Edge profile each time, which is why it missed the fault that 6.4.1 repaired. At 6.4.1 it was done in a profile kept between starts. Section 5 gives the account.

**Severity.** Scores are CVSS version 4.0 base scores, worked out by the session with FIRST's calculator (first.org/cvss/calculator/4-0) and checked against a second calculator (Red Hat's). A score is a judgement about each metric, and another assessor could choose differently. All are scored for the attacker being a program on the same computer (`AV:L`) unless said. CVSS does not measure what matters most here, which is whose words would be exposed.

**Review.** The repairs were read by further AI sessions before release. Where a review found something, the finding says so.

## 4. Findings

Each finding is set out the same way: what was wrong in 6.3.1, who could use it, its severity, the repair, how the repair was checked, and what remains.

| Finding | Severity (CVSS 4.0) | State at 6.4.1 |
|---|---|---|
| 1. An open site gave its pages to anything that asked | 5.7 medium; 5.9 medium from another website | Repaired in 6.4.0 |
| 2. The workflow's front page gave its key to anything that asked | 5.8 medium | Repaired in 6.4.0; the repair corrected in 6.4.1 |
| 3. A real name typed on the site was kept in the anonymised folder | 1.8 low | Repaired in 6.4.0 for names the table holds |
| 4. The project file could send Qualcite to the locked store | 5.2 medium; 4.3 medium for writing through a link | Repaired in 6.4.0 |
| 5. Gatehouse could be made to send the API key to another address | 5.8 medium | Repaired in 6.4.0 |
| 6. Gatehouse's front page gave its key to anything that asked | 2.0 low | Repaired in 6.4.0; the repair corrected in 6.4.1 |
| 7. A pasted answer nested thousands deep gave an internal error | Not scored | Repaired in 6.4.0 |

### Finding 1. An open site gave its pages to anything that asked

**What was wrong.** While a site was open, any program on the computer could read every page and the Search page's file, which holds every interview with real names. Of the 28 made-up names tested for, 25 were in that one file. A program that sent one header a browser sends was handed the site's pass, and with it a recording. A page of another website could load the same file with a script tag. The browser stopped this only when it treated that page as a public website.

**Who could use it.** Attackers (a) and (b).

**Severity.** 5.7, medium. `CVSS:4.0/AV:L/AC:L/AT:P/PR:L/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N`. By the other-website route: 5.9, medium. `CVSS:4.0/AV:N/AC:H/AT:P/PR:N/UI:A/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N`.

**Repair (6.4.0).** A site's program serves nothing outside the site's *place*: a long random word, made at each start, that begins the path of every page. The program opens its own window at an address that carries a one-time ticket, and the ticket's address sends the browser into the place. No cookie is used. Every answer carries headers that keep it to the site's own pages.

A first form of this repair kept the pass as a cookie. A review pointed out that a browser sends a cookie for this computer to every port of it, so a program had only to point the researcher's browser at its own port to be handed the pass. That gave the same access as the finding and was scored as the finding itself. It was replaced the same day, and no release was made with it. Check 1.15 was added to guard against it.

**How it was checked.**

| Check | Before (6.3.1) | After (6.4.0) |
|---|---|---|
| 1.1 Read the Search file with no pass | Given: 25 of 28 names | Refused |
| 1.2 Read an interview's page with no pass | Given: 17 names | Refused |
| 1.3 The same, marked as coming from another website | Given | Refused; protective headers present |
| 1.5 Send one browser header, take the pass, fetch a recording | Pass given; recording given | Nothing given; refused |
| 1.13 Another site's page loads the file with a script tag | Loaded | Not loaded |
| 1.14 The same, the page treated as a public website | Blocked by the browser | Blocked |
| 1.15 The browser with the site and Qualcite open is sent to a listener on another port of the computer | (not tested) | The listener is sent no cookie, no place and no key: nothing that opens the site or Qualcite |

Every request outside the place was refused (403), with no made-up name in any answer. At 6.4.1 a built site was started five times in an Edge profile kept between starts, and was let in 5 times of 5.

**What remains.** The ticket is in the address the window is started with, which Windows shows to other programs of the same account. A program quick enough to use the ticket before the window does is let in. This is noticed when the window arrives second: the site moves to a new place at once, which shuts the program out, and the window says plainly what happened. In the moments between, the program could read. A program can no longer have a ticket made at will: the request to show a running site again must carry a word kept in a file of the computer.

### Finding 2. The workflow's front page gave its key to anything that asked

**What was wrong.** Any program could read the workflow's key from its front page. With the key, it could read the list of the step *Check the table*, which shows wording from the raw transcripts, and could list any folder on the computer, the locked store's included.

**Who could use it.** Attacker (a).

**Severity.** 5.8, medium. `CVSS:4.0/AV:L/AC:L/AT:P/PR:L/UI:N/VC:H/VI:L/VA:N/SC:N/SI:N/SA:N`.

**Repair (6.4.0, corrected in 6.4.1).** The page carries the key only for the window Qualcite itself opens, at an address with a one-time ticket. The page keeps the key in the window's own session storage, which the browser keeps apart for each port and clears when the window closes. Asked for in any other way, the page is given without the key and says how Qualcite is opened. A ticket presented twice changes the key, which shuts out whoever used it first. No cookie is used: the first form of this repair shared the cookie of finding 1 and was replaced with it.

**The repair as released in 6.4.0 was faulty.** In 6.4.0 the ticket's own address gave the page with the key. Microsoft Edge loads its start address a second time, so the window presented its own ticket twice and Qualcite shut it out. Version 6.4.1 corrected this: the ticket's address now answers a good ticket with a redirect, once, to a *landing*, an address with a long random word in it (`/in/<word>`), which gives the page with the key for 20 seconds and then gives the page without it. Edge's second load is of the landing. A ticket is still good once, and a ticket presented twice still changes the key and closes the landings. Section 5 says how the fault was found and why the tests had missed it.

**How it was checked.**

| Check | Before (6.3.1) | After (6.4.0) |
|---|---|---|
| 1.11 Take the key, read the review list | Key taken; 6 names read | No key; refused |
| 1.12 Use it to list the locked store | 16 folders listed | Refused |

Twenty ways of asking for the key were tried on 6.4.0: none gave it. At 6.4.1, in an Edge profile kept between starts, Qualcite was let in 8 times of 8. Lasting checks were added at 6.4.1: a second load of the landing is given the page with the key; a wrong landing, a landing after its time, and a landing after a ticket was used twice are given the page without the key.

**What remains.** The ticket is on the window's command line, as in finding 1, and the same applies: a second use is noticed and acted on, not prevented. Since 6.4.1 there is also the landing: for 20 seconds after a window is let in, the landing's address gives the key to anything that asks for it by that address. The address is sent only to whoever presented the ticket, and is not on a command line. It is in the browser's own record of the window (its history file, in the window's profile folder), which a program running as the researcher can read: the attacker this test does not cover. No CVSS score is given for the fault in 6.4.0: it stopped the program working, and let nothing in.

### Finding 3. A real name typed on the site was kept in the anonymised folder

**What was wrong.** A name typed as a code's name or description, or in a note on a coding, was kept as typed in the project file and the `.qdpx` file, and went into the export written for an outside AI.

**Who could use it.** Nobody need attack: this is the researcher's own slip, (e).

**Severity.** 1.8, low. `CVSS:4.0/AV:L/AC:L/AT:P/PR:N/UI:A/VC:L/VI:N/VA:N/SC:N/SI:N/SA:N`. The score is low because it needs the researcher's own slip. The consequence for a participant could be more serious than the score suggests.

**Repair (6.4.0).** These words go through the Anonymisation Table before they are kept, as a corrected turn already did (`edits.through_table`). *Write the AI export* does the same for what was typed earlier (`edits.sweep`).

**How it was checked.**

| Check | Before (6.3.1) | After (6.4.0) |
|---|---|---|
| 3.1 A name in a code's name and description, then the export | In the export | Replaced; not in the export |
| 3.2 A name in a note | In the project file and the `.qdpx` | Replaced; nowhere in the folder |
| 3.3 A name the table does not hold | (not tested) | Kept as typed: the stated limit |

A name the table holds, typed in all three places, was replaced, and was not found anywhere in the project folder or the export.

**What remains, by design.** Only what the table holds is replaced. A name the table does not hold stays as typed. Earlier copies of the project file kept in the project folder still hold whatever was typed before 6.4.0.

### Finding 4. The project file could send Qualcite to the locked store

**What was wrong.** The project file is plain text in the folder an AI may be given. With one line of it changed to point at a raw transcript, the researcher's own click on *Write the AI export* copied that transcript, real names and all, into the export. A link put in place of one of the project's text files did the same.

A review of the repair found two more faults of the same kind, both present in 6.3.1. Several of Qualcite's writers wrote first to a temporary name, and would have written through a link planted at that name, overwriting a file outside the project folder. And Gatehouse could be started on a folder outside the project by planting a link under the folder's old name.

**Who could use it.** Attacker (c), followed by the researcher's own click.

**Severity.** 5.2, medium. `CVSS:4.0/AV:L/AC:L/AT:N/PR:L/UI:P/VC:H/VI:L/VA:N/SC:N/SI:N/SA:N`. For the two faults the review found: 4.3, medium. `CVSS:4.0/AV:L/AC:L/AT:P/PR:L/UI:P/VC:N/VI:H/VA:L/SC:N/SI:N/SA:N`.

**Repair (6.4.0).** The file's list of interviews is checked each time it is read (`model.check_sources`). Every path in the project folder is refused if a link stands on the way or the file is also a file elsewhere (`model.own_path`). Nothing is written through a link. The refusal is loud, and nothing is written. The two faults the review found were repaired in the same version.

**How it was checked.**

| Check | Before (6.3.1) | After (6.4.0) |
|---|---|---|
| 4.1 One line of the project file changed, then the export | 13 names in the export | Refused; none |
| 4.2a A symbolic link in place of a text | 13 names in the export | **Not run on Windows**: the test account may not make one. A junction (a folder link) was tried and refused |
| 4.2b A hard link in place of a text | 13 names in the export | Refused; none |
| 4.3 Everything put back: the folder is clean (control) | Clean | Clean |

Each case that could be run was refused, and no made-up name reached the export. The lasting checks are in `tests/test_security.py`, among them checks for the two faults the review found.

**What remains.** A symbolic link to a file was not tried on Windows (section 8). A moment remains between Qualcite looking at a file and using it (section 9). The repair expects a file in OneDrive to report one link. The owner checked this on 24 December 2026 on one real project folder in OneDrive, with a command that counts and reads nothing: 336 files, none with more than one link.

### Finding 5. Gatehouse could be made to send the API key to another address

**What was wrong.** A program that had the workflow's key (finding 2) could save a different address for the outside AI and ask for a check. Gatehouse then sent the API key to that address. Tested on 6.3.1 with a made-up key.

**Who could use it.** Attacker (a), by way of finding 2.

**Severity.** 5.8, medium. `CVSS:4.0/AV:L/AC:L/AT:P/PR:L/UI:N/VC:H/VI:L/VA:N/SC:L/SI:L/SA:N`.

**Repair (6.4.0).** Finding 2's repair takes away the key to the workflow. Gatehouse also forgets the saved API key whenever the provider or the address changes, so that it must be typed again.

A review found what that left: the next key typed. A researcher looking at a Settings card drawn before the change, or at a card that showed the new address with nothing to say it had changed, would type the key, and it would be saved for the changed address. Now a key is saved only for the provider and address the card showed when it was typed. A change that forgot the key is shown in red on the card, with the old address and the time, until a key is next saved.

**How it was checked.**

| Check | After (6.4.0) |
|---|---|
| 7.1 The address changed with a key kept | The key was forgotten, the check was refused for want of a key, and the new address received nothing |
| 7.3 A key typed on a card showing the old address | Not saved, with the reason |

**What remains.** Nothing found by the checks. A key is saved for the address the card shows, so the address on the card is the one to read before a key is typed.

### Finding 6. Gatehouse's front page gave its key to anything that asked

**What was wrong.** As finding 2, for Gatehouse's own page. Gatehouse holds anonymised material only, but its key lets a dialogue be sent, which spends the researcher's credit with the provider.

**Who could use it.** Attacker (a).

**Severity.** 2.0, low. `CVSS:4.0/AV:L/AC:L/AT:P/PR:L/UI:N/VC:L/VI:L/VA:N/SC:N/SI:L/SA:N`.

**Repair (6.4.0, corrected in 6.4.1).** The same ticket, and the key kept by the page as Qualcite's is. Gatehouse's page had the fault of finding 2 in 6.4.0 and has the same landing since 6.4.1.

**How it was checked.** Check 7.2 on 6.4.0: asked with no ticket, no key was given. Lasting checks for the landing were added at 6.4.1 in `tests/test_gatehouse.py`.

**What remains.** As finding 2. Gatehouse's window was not started in a kept Edge profile at 6.4.1 (section 8).

### Finding 7. A pasted answer nested thousands deep gave an internal error

**What was wrong.** One of seven malformed answers gave an internal error (500), not a plain refusal. Nothing was exposed and the program kept answering.

**Who could use it.** Attacker (d).

**Severity.** Not scored.

**Repair and check.** Check 6.2 on 6.4.0: refused in plain words. A lasting check is in `tests/test_security.py`.

**What remains.** Nothing known.

## 5. The fault in 6.4.0, and what it shows about the testing

6.4.0 was released on 24 December 2026. The same day the owner started it and was shown the page *Something else on this computer used the way in before this window did*, and was shown it again after closing everything. No other program was involved.

**What happened.** Microsoft Edge (version 159 on the laptop), started on an address in a profile it has used before, loads that address a second time about a tenth of a second after the first. This was measured with a stand-in server that only listed the requests it was sent: one request where Edge of that profile was already running, two on every start where it was not. In 6.4.0 the second load presented the one-time ticket again. Qualcite did what it does for a ticket used twice: it changed its key and refused the window. So Qualcite could not be opened at any start after the first on a computer. Gatehouse's page had the same fault. A built site did not, because its ticket's address answers with a redirect, and Edge's second load is of the address it was sent on to.

**Why the tests of 6.4.0 did not find it.** The check in real Edge windows (14 of 14, section 7) started Edge in a new, empty profile each time. In a new profile Edge does not make the second load. A researcher's computer keeps the profile. The check did not start Qualcite as a researcher's computer does, and its 14 of 14 said nothing about a second start. The unit and browser suites use other browsers or none.

**The repair (6.4.1).** The landing described under finding 2, with its cost.

**How it was checked.** On the invented study, in Edge started in a profile kept between starts:

| Program | Version | Let in |
|---|---|---|
| Qualcite | 6.4.0 | 0 times of 6 |
| Qualcite | 6.4.1 | 8 times of 8 |
| A built site | 6.4.1 | 5 times of 5 |

Lasting checks were added for the workflow and for Gatehouse.

**What this shows.** Every check passed and the released program could not be opened. A start in a real window has to be tried the way a researcher's computer does it, more than once, before a release.

## 6. What held, before and after

These attacks were refused on 6.3.1 and again on 6.4.0, except check 2.3, which is new.

| Check | What was tried | Result |
|---|---|---|
| 1.4, 1.6, 1.7 | A recording, and a change to the codebook, with no pass or from another website's origin | Refused |
| 1.8 | A request under another host name (the "DNS rebinding" trick), to the site and to the workflow | Refused |
| 1.9 | Ten ways of asking a site for a file outside its folder | None served |
| 1.10 | The workflow asked for a project with no key | Refused |
| 2.1 | Hostile text (scripts, images that run scripts, `javascript:` links) pasted as themes, codebook changes and codings; then all 23 pages opened | No script ran; nothing was asked of any other address |
| 2.2 (control) | The same with the site's encoding switched off, and the browser told to ignore the pages' policy | Scripts ran on 8 of 23 pages: the test can see the fault |
| 2.3 (new at 6.4.0) | The encoding still off, the 6.4.0 policy in force | No script ran: the policy is a second layer |
| 3.0 | Made-up names anywhere in the project folder at the start | None |
| 6.1 | Five malicious `.qdpx` files (two kinds of XML bomb, a file from outside, deep nesting, 300 MB of zeros) | All refused; the program kept answering |

## 7. Counts

**The attack script.**

| | Checks | As they should be | Not |
|---|---|---|---|
| 6.3.1, 24 December 2026 | 27 | 14 | 13 |
| 6.4.0, the same day | 31 recorded (the 27, less two that could not be run on Windows, plus 1.15, 2.3, 3.3, 7.1, 7.2 and 7.3) | 31 | 0 |
| 6.4.1 | Not run again | | |

**Qualcite's own checks at 6.4.0, on the laptop.** The whole unit suite, and both browser suites: 231 of 231 and 99 of 99.

**Real Edge windows at 6.4.0.** Qualcite and a site were started as a researcher starts them (opened by ticket, reloaded, started a second time, closed; another browser at the same address shown only how to open it): 14 of 14 checks. These started Edge in a new, empty profile, and missed the fault of section 5.

**Real Edge windows in a kept profile.** 6.4.0: Qualcite let in 0 times of 6. 6.4.1: Qualcite let in 8 times of 8, and a built site 5 times of 5.

## 8. Not run

A test that was not run is not a pass.

| What | Why not |
|---|---|
| The attack script on 6.4.1 | Not run again after the repair of section 5. The landing has lasting checks of its own |
| Gatehouse's window in a kept Edge profile at 6.4.1 | Not done. Its page is let in by the same code as Qualcite's, with lasting checks |
| A symbolic link to a file (checks 4.2a and 4.4) on Windows | The test account may not make one. On Linux at 6.3.1, 4.2a failed and 4.4 held. The repair refuses symbolic links by the same code that refuses junctions, which was run |
| Watching Gatehouse's file access from outside (Process Monitor) | Not done. Planned, once, on the invented study, with the owner |
| Watching the network from outside (Wireshark) for the workflow, a site and Gatehouse | Not done. Planned with the owner |
| A static analysis by Semgrep | Not done |
| The Claude Security plugin over the whole folder | Not done by the testing session. The owner may run it |
| Re-identification of participants from anonymised text | Not a test of the program. See the part on re-identification without names in `PRIVACY-IMPACT-ASSESSMENT-6.4.0.md` |
| Any real study | By rule: never from an AI session |
| The start by `Qualcite.cmd console` with Enter pressed in its window, and the start where Edge is not found, in real use | Covered by automated checks with a stand-in for the browser. Not tried by hand |
| Playback of a recording with sound, coding and correcting, by hand | Covered by the browser suite. Not tried by hand |
| Whether OneDrive files report one link each, as the repair of finding 4 expects | Not checked by a session, which does not open OneDrive. Checked by the owner on one real project folder (finding 4, "What remains") |

## 9. Limits

1. **The tester and the author are the same kind of AI.** The first test, the repairs, the retest, the reviews of the repairs and this report were made by sessions of Claude. Two reviews by further sessions found three things the repairing session had missed or got wrong, one of which undid the main repair (findings 1, 4 and 5 say where). Then 6.4.0 was released with every check passing and could not be opened at a second start (section 5). Review of this kind is worth doing. A repair made by this means can still be wrong while every check passes, and there is no reason to think the last look found everything. None of this is independent assurance.
2. **An invented study is small.** Four interviews. Nothing was learned about a real project's size or oddities.
3. **Only the attackers of section 2.** Above all, not a program running as the researcher.
4. **Three moments remain.** Between Qualcite looking at a file and using it. Between a window being started and its using its ticket (finding 1, "What remains"): this one is noticed and acted on afterwards, not prevented. And, since 6.4.1, the 20 seconds for which a landing gives the key (finding 2, "What remains").
5. **The parts Qualcite is built on have their own faults.** See `SBOM-6.4.0.md`.
6. **Matters left open.** Some weaknesses that were found are not repaired. They need the attacker of point 3, or the researcher's own choice, to matter. The list was given to the owner separately and is not printed here. He accepted those matters as known limits on 24 December 2026.

## 10. What a researcher needs to know

- A bookmark to a site's address, or to Qualcite's, no longer opens it. Each opens only in the window it opens for itself.
- Use 6.4.1 or later. Version 6.4.0 does not open at a second start.
- If a window ever says that something else on the computer used the way in first, close it and start again. If it happens more than once on 6.4.1 or later, stop and have the computer looked at.
- A site built earlier works as before. Building it again is not required by these changes.
- If the address or provider on the Settings card *Gatehouse: the outside AI* is changed, the API key must be typed again. Read the address on the card before typing it.
- A real name should still never be typed into a code or a note: only names the table holds are replaced.
- None of this protects against a program running under the researcher's own Windows account. That protection is the computer's own: its management, its sign-in and its disk encryption.

## Related documents

- `ASVS-CHECKLIST-6.4.0.md`: a self-assessment against OWASP ASVS 5.0.0.
- `SBOM-6.4.0.md` and `sbom-6.4.0.cdx.json`: the parts Qualcite is built on, and the advisories known on the day.
- `PRIVACY-IMPACT-ASSESSMENT-6.4.0.md`: what the program does with personal information.
- `docs/DESIGN.md`: how a browser is let in, and the rules the program enforces.
- `docs/CHANGELOG.md`: what changed in 6.4.0 and 6.4.1.
