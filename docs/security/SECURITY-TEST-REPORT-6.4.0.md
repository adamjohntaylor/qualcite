# Qualcite: security test of 6.3.1 and retest of 6.4.0

Written 24 December 2026, for Dr Adam Taylor and for a reader on an ethics committee.

**In one paragraph.** Qualcite 6.3.1 was attacked on purpose, on an invented study, on 24 December 2026. Twenty-seven checks were made; fourteen came out as they should and thirteen did not. The thirteen came from four weaknesses. Two more were found in the part that talks to an outside AI. Two reviews of the repairs, by further AI sessions, then found three things the repairs had got wrong or left, one of them serious (the first repair of the first two weaknesses could itself be got round). All were repaired as version 6.4.0, before any release, and the attacks were run again: every one that could be run on the test computer was refused. This report says what was tried, on what, and what happened. **It does not say Qualcite is secure, and it is not an independent assessment**: see "Limits" before relying on it.

## 1. What was tested

| | |
|---|---|
| Before | Qualcite 6.3.1 (commit `6020675`), on Linux, by an AI session in Claude chat |
| After | Qualcite 6.4.0, on the University laptop (Windows 11, Python 3.13.17, Microsoft Edge 159.0.4402.78), by an AI session in Claude Code |
| Data | **An invented study only** (`tools/make_synthetic_study.py`): four made-up interviews with made-up "real" names, in temporary folders. No real study, transcript, recording, table, site or key was opened at any point |
| The three programs | The workflow (`app/qualcite.py`), a built site's own program (`app/siteserve.py`), and Gatehouse (`gatehouse/`), each as it is started in use |
| Stand-ins | For the outside AI's provider and for the language model, the checks' own stand-in servers on the same computer, with a made-up key. No paid call was made and nothing was sent to the internet by any program under test |

**The attackers imagined.** (a) Another program on the researcher's computer that asks Qualcite or an open site for pages, as any program may ask `127.0.0.1`. (b) A page of another website, open in a browser on that computer. (c) An AI tool that has been given the project folder, with leave to write in it. (d) Hostile text coming back from an outside AI. (e) The researcher's own slip: a real name typed where it will be kept in the anonymised folder.

**The attacker not tested, because nothing in Qualcite can stop it:** a program running under the researcher's own Windows account that reads the researcher's files, or other programs' memory, itself. It needs none of the weaknesses below. Attacker (a) is weaker than that: it asks addresses, starts browsers and can see what other programs were started with, and no more.

## 2. How

A script of attacks was written and run before any repair, and its results kept. The same script was run after the repairs, changed only where a repair changed the way in (it had read the workflow's key from the front page; it now tries twenty ways to get that key and must fail). Each check records what was expected, what was seen, and pass or fail. Where a browser was needed, Microsoft Edge was driven by Playwright. One check is a **control**: the site's protection against hostile text is switched off on purpose, to show that the test would see a fault if there were one.

Each repair also has lasting checks in Qualcite's own test suite, which fail on 6.3.1 (`tests/test_security.py`; named tests in `tests/test_site.py`, `tests/test_app.py`, `tests/test_gatehouse.py`).

**Scores** are CVSS version 4.0 base scores, worked out by the session with FIRST's calculator (first.org/cvss/calculator/4-0) and checked against a second calculator. A score is a judgement about each metric; another assessor could choose differently. All are scored for the attacker being a program on the same computer (`AV:L`) unless said. CVSS does not measure what matters most here, which is whose words would be exposed.

## 3. What was found, and what happened after the repair

### Finding 1. An open site gave its pages to anything that asked

- **Before (6.3.1).** While a site was open, any program on the computer could read every page and the Search page's file, which holds every interview with real names (25 of the 28 made-up names tested for were in the one file). A program that sent one header a browser sends was handed the site's pass, and with it a recording. A page of another website could load the same file with a script tag; the browser stopped this only when it treated that page as a public website.
- **Score.** 5.7, medium. `CVSS:4.0/AV:L/AC:L/AT:P/PR:L/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N`. By the other-website route: 5.9, medium, `CVSS:4.0/AV:N/AC:H/AT:P/PR:N/UI:A/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N`.
- **Repair.** A site's program serves nothing outside the site's *place*, a long random word made at each start that begins the path of every page, and sends a browser there only for a one-time ticket in the address it opens its own window at.
- **The first repair was wrong, and was replaced the same day.** It kept a pass as a cookie. A review pointed out that a browser sends a cookie for this computer to every port of it, so a program had only to point the researcher's browser at its own port to be handed the pass. Scored as the finding itself, since it gave the same access. No release was made with it. Check 1.15 was added: the browser that has the site and Qualcite open is sent to a listener on another port, which must receive nothing that opens either.
- **After (6.4.0).** Every request outside the place: refused (403), no made-up name in any answer, nothing handed out. The other website's script tag: nothing loaded. The listener on another port: sent no cookie, no place and no key.
- **What remains.** The ticket is in the address the window is started with, which Windows shows to other programs of the same account. A program quick enough to use it before the window does is let in. This is noticed when the window arrives second: the site moves to a new place at once, which shuts the program out, and the window says plainly what happened. In the moments between, the program could read. A program can no longer have a ticket made at will: the request to show a running site again must carry a word kept in a file of the computer.

| Check | Before | After |
|---|---|---|
| 1.1 Read the Search file with no pass | Given: 25 of 28 names | Refused |
| 1.2 Read an interview's page with no pass | Given: 17 names | Refused |
| 1.3 The same, marked as coming from another website | Given | Refused; protective headers present |
| 1.5 Send one browser header, take the pass, fetch a recording | Pass given; recording given | Nothing given; refused |
| 1.15 The browser with the site open is sent to another port of the computer | (not tested) | The listener is sent nothing that opens the site or Qualcite |
| 1.13 Another site's page loads the file with a script tag | Loaded | Not loaded |
| 1.14 The same, the page treated as a public website | Blocked by the browser | Blocked |

### Finding 2. The workflow's front page gave its key to anything that asked

- **Before.** Any program could read the key from the front page. With it, it could read step 3's list, which shows wording from the raw transcripts, and list any folder on the computer, the locked store's included.
- **Score.** 5.8, medium. `CVSS:4.0/AV:L/AC:L/AT:P/PR:L/UI:N/VC:H/VI:L/VA:N/SC:N/SI:N/SA:N`.
- **Repair.** The page carries the key only at the address Qualcite itself opens, which has a one-time ticket; the page keeps the key in the window's own storage, which the browser keeps apart for each port. (First built with the cookie of finding 1, and replaced with it.) A ticket used twice changes the key.
- **After.** Twenty ways of asking for the key: none given. The review list and the folder list: refused.

| Check | Before | After |
|---|---|---|
| 1.11 Take the key, read the review list | Key taken; 6 names read | No key; refused |
| 1.12 Use it to list the locked store | 16 folders listed | Refused |

### Finding 3. A real name typed on the site was kept in the anonymised folder

- **Before.** A name typed as a code's name or description, or in a note on a coding, was kept as typed in the project file and the `.qdpx` file, and went into the export written for an outside AI.
- **Score.** 1.8, low. `CVSS:4.0/AV:L/AC:L/AT:P/PR:N/UI:A/VC:L/VI:N/VA:N/SC:N/SI:N/SA:N`. The score is low because it needs the researcher's own slip; the consequence for a participant could be more serious than the score suggests.
- **Repair.** These words go through the Anonymisation Table before they are kept, as a corrected turn already did; the export does the same for what was typed earlier.
- **After.** A name the table holds, typed in all three places: replaced; not found anywhere in the project folder or the export.
- **What remains, by design.** Only what the table holds is replaced. A name the table does not hold stays as typed (check 3.3 records this). Earlier copies of the project file kept in the project folder still hold whatever was typed before 6.4.0.

| Check | Before | After |
|---|---|---|
| 3.1 A name in a code's name and description, then the export | In the export | Replaced; not in the export |
| 3.2 A name in a note | In the project file and the `.qdpx` | Replaced; nowhere in the folder |
| 3.3 A name the table does not hold | (not tested) | Kept as typed: the stated limit |

### Finding 4. The project file could send Qualcite to the locked store

- **Before.** The project file is plain text in the folder an AI may be given. With one line of it changed to point at a raw transcript, the researcher's own click on *Write the AI export* copied that transcript, real names and all, into the export. A link put in place of one of the project's text files did the same.
- **Score.** 5.2, medium. `CVSS:4.0/AV:L/AC:L/AT:N/PR:L/UI:P/VC:H/VI:L/VA:N/SC:N/SI:N/SA:N`.
- **Repair.** The file's list of interviews is checked each time it is read; every path in the project folder is refused if a link stands on the way or the file is also a file elsewhere; nothing is written through a link. The refusal is loud and nothing is written.
- **After.** Refused in each case that could be run; no made-up name reached the export.
- **Found while repairing, by a review of the changes** (present in 6.3.1 too): several of Qualcite's writers wrote first to a temporary name and would have written *through* a link planted at that name, overwriting a file outside the project folder; and Gatehouse could be started on a folder outside the project by planting a link under the folder's old name. Score 4.3, medium, `CVSS:4.0/AV:L/AC:L/AT:P/PR:L/UI:P/VC:N/VI:H/VA:L/SC:N/SI:N/SA:N`. Both repaired, with lasting checks.

| Check | Before | After |
|---|---|---|
| 4.1 One line of the project file changed, then the export | 13 names in the export | Refused; none |
| 4.2a A symbolic link in place of a text | 13 names in the export | **Not run on Windows**: this account may not make one. A junction (a folder link) was tried and refused |
| 4.2b A hard link in place of a text | 13 names in the export | Refused; none |
| 4.3 Everything put back: the folder is clean (control) | Clean | Clean |

### Finding 5. Gatehouse could be made to send the API key to another address

- **Before** (tested on 6.3.1 with a made-up key). A program that had the workflow's key (finding 2) could save a different address for the outside AI and ask for a check; Gatehouse then sent the key to that address.
- **Score.** 5.8, medium. `CVSS:4.0/AV:L/AC:L/AT:P/PR:L/UI:N/VC:H/VI:L/VA:N/SC:L/SI:L/SA:N`.
- **Repair.** Finding 2's repair takes away the key to the workflow; and Gatehouse now forgets the saved API key whenever the provider or the address changes, so that it must be typed again.
- **What the first repair left, found by review.** The *next* key typed. A researcher looking at a Settings card drawn before the change, or at a card that showed the new address with nothing to say it had changed, would type the key, and it would be saved for the changed address. Now a key is saved only for the provider and address the card showed when it was typed, and a change that forgot the key is shown in red on the card, with the old address and the time, until a key is next saved.
- **After** (checks 7.1, 7.3). The address changed with a key kept: the key was forgotten, the check was refused for want of a key, and the new address received nothing. A key typed on a card showing the old address: not saved, with the reason.

### Finding 6. Gatehouse's front page gave its key to anything that asked

- **Before.** As finding 2, for Gatehouse's own page. Gatehouse holds anonymised material only, but its key lets a dialogue be sent, which spends the researcher's credit with the provider.
- **Score.** 2.0, low. `CVSS:4.0/AV:L/AC:L/AT:P/PR:L/UI:N/VC:L/VI:L/VA:N/SC:N/SI:L/SA:N`.
- **Repair and after** (check 7.2). The same ticket, and the key kept by the page as Qualcite's is. Asked with no ticket: no key.

### Finding 7. A pasted answer nested thousands deep gave an error

- **Before.** One of seven malformed answers gave an internal error (500), not a plain refusal. Nothing was exposed and the program kept answering. Not scored.
- **After** (check 6.2). Refused in plain words.

## 4. What held, before and after

| Check | What was tried | Result, both times |
|---|---|---|
| 1.4, 1.6, 1.7 | A recording, and a change to the codebook, with no pass or from another website's origin | Refused |
| 1.8 | A request under another host name (the "DNS rebinding" trick), to the site and to the workflow | Refused |
| 1.9 | Ten ways of asking a site for a file outside its folder | None served |
| 1.10 | The workflow asked for a project with no key | Refused |
| 2.1 | Hostile text (scripts, images that run scripts, `javascript:` links) pasted as themes, codebook changes and codings; then all 23 pages opened | No script ran; nothing was asked of any other address |
| 2.2 (control) | The same with the site's encoding switched off, and the browser told to ignore the pages' policy | Scripts ran on 8 of 23 pages: the test can see the fault |
| 2.3 (new) | The encoding still off, the 6.4.0 policy in force | No script ran: the policy is a second layer |
| 3.0 | Made-up names anywhere in the project folder at the start | None |
| 6.1 | Five malicious `.qdpx` files (two kinds of XML bomb, a file from outside, deep nesting, 300 MB of zeros) | All refused; the program kept answering |

## 5. The count

| | Checks | As they should be | Not |
|---|---|---|---|
| 6.3.1, 24 December 2026 | 27 | 14 | 13 |
| 6.4.0, the same day | 31 recorded (the 27, less two that could not be run on Windows, plus 1.15, 2.3, 3.3, 7.1, 7.2 and 7.3) | 31 | 0 |

Qualcite's own checks at 6.4.0, on the laptop: the whole unit suite, and both browser suites (231 of 231 and 99 of 99). Qualcite and a site were also started in real Edge windows as a researcher starts them (opened by ticket, reloaded, started a second time, closed; another browser at the same address shown only how to open it): 14 of 14 checks. **Those 14 started Edge in a new, empty profile, and missed a fault that stopped Qualcite opening on a computer that had started it before: see section 9.**

## 6. Not run

A test that was not run is not a pass.

| What | Why not |
|---|---|
| A symbolic link to a file (checks 4.2a and 4.4) on Windows | The test account may not make one. On Linux at 6.3.1, 4.2a failed and 4.4 held. The repair refuses symbolic links by the same code that refuses junctions, which was run |
| Watching Gatehouse's file access from outside (Process Monitor) | Not done. Planned with Adam, once, on the invented study |
| Watching the network from outside (Wireshark) for the workflow, a site and Gatehouse | Not done. Planned with Adam |
| A static analysis by Semgrep | Not done |
| The Claude Security plugin over the whole folder | Not done by this session; Adam may run it |
| Re-identification of participants from anonymised text | Not a test of the program. See the privacy impact assessment, section 6 |
| Any real study | By rule: never from an AI session |
| The start by `Qualcite.cmd console` with Enter pressed in its window, and the start where Edge is not found, in real use | Covered by automated checks with a stand-in for the browser; not tried by hand |
| Playback of a recording with sound, coding and correcting, by hand | Covered by the browser suite; not tried by hand |
| Whether OneDrive files report one link each, as the repair of finding 4 expects | Not checked by a session, which does not open OneDrive. **Checked by Adam on 24 December 2026** on one real project folder in OneDrive, with a command that counts and reads nothing: 336 files, none with more than one link |

## 7. Limits

1. **The tester and the author are the same kind of AI.** The first test, the repairs, the retest, the reviews of the repairs and this report were made by sessions of Claude. Two reviews by further sessions found three things the repairing session had missed or got wrong, one of which undid the main repair. That shows such review is worth doing. It also shows that a repair by this means can be wrong while every check passes, and there is no reason to think the third look found everything. None of this is independent assurance.
2. **An invented study is small.** Four interviews. Nothing was learned about a real project's size or oddities.
3. **Only the attackers of section 1.** Above all, not a program running as the researcher.
4. **Two moments remain.** Between Qualcite looking at a file and using it; and between a window being started and its using its ticket (finding 1, "What remains"). The second is noticed and acted on afterwards, not prevented.
5. **The parts Qualcite is built on** have their own faults: see `SBOM-6.4.0.md`.
6. **Matters left open.** Some weaknesses that were found are not repaired in 6.4.0, by decision or for want of a decision. They need the attacker of point 3, or the researcher's own choice, to matter. The list has been given to Adam separately and is not printed here.

## 8. What a researcher needs to know about 6.4.0

- A bookmark to a site's address, or to Qualcite's, no longer opens it. Each opens only in the window it opens for itself.
- If a window ever says that something else on the computer used the way in first, close it and start again; if it happens more than once, stop and have the computer looked at.
- A site built earlier works as before; building it again is not required by these changes.
- If the address or provider on the Settings card *Gatehouse: the outside AI* is changed, the API key must be typed again.
- A real name should still never be typed into a code or a note: only names the table holds are replaced.

## 9. Added the same day: the repair of finding 2 shut Qualcite's own window out (6.4.1)

6.4.0 was released on 24 December 2026. The same day Adam started it and was shown the page *Something else on this computer used the way in before this window did*, and was shown it again after closing everything. No other program was involved. This section records what happened, because it is a fault of the repair and of its testing.

**What happened.** Microsoft Edge (version 159 on the laptop), started on an address in a profile it has used before, loads that address a second time about a tenth of a second after the first. Measured with a stand-in server that only listed the requests it was sent: one request where Edge of that profile was already running, two on every start where it was not. In 6.4.0 the second load presented the one-time ticket again. Qualcite did what section 3 describes for a ticket used twice: it changed its key and refused the window. So Qualcite could not be opened, at any start after the first on a computer. Gatehouse's page had the same fault. A built site did not, because its ticket's address answers with a redirect and Edge's second load is of the address it was sent on to.

**Why the tests of 6.4.0 did not find it.** The check in real Edge windows (section 5, 14 of 14) started Edge in a new, empty profile each time. In a new profile Edge does not make the second load. A researcher's computer keeps the profile. The check did not start Qualcite as a researcher's computer does, and its 14 of 14 said nothing about a second start. The unit and browser suites use other browsers or none.

**The repair (6.4.1).** The ticket's address answers a good ticket with a redirect, once, to a landing: an address with a long random word in it, which gives the page with the key for 20 seconds and then nothing. Edge's second load is of the landing. A ticket is still good once; a ticket presented twice still changes the key, and closes the landings.

**What the repair costs.** For 20 seconds after a window is let in, the landing's address gives the key to anything that asks for it by that address. The address is sent only to whoever presented the ticket, and is not on a command line. It is in the browser's own record of the window (its history file, in the window's profile folder), which a program running as the researcher can read: the attacker this test does not cover (section 7, point 3). No CVSS score is given: this was a fault that stopped the program working, not a weakness that let anything in.

**Checked, on the invented study, in Edge started in a profile kept between starts:** 6.4.0 let in 0 times of 6; 6.4.1 let in 8 times of 8. Lasting checks were added for the workflow and for Gatehouse (a second load of the landing is given the page; a wrong landing, a landing after its time, and a landing after a ticket was used twice are given the page without the key). **Not done at 6.4.1:** the retest script of section 5 was not run again; Gatehouse's window was not started in a kept profile (its page is let in by the same code, with lasting checks). A built site was started in a kept profile at 6.4.1: let in 5 times of 5.

**What this shows.** Limit 1 of section 7 again: every check passed and the released program could not be opened. A start in a real window has to be tried the way a researcher's computer does it, more than once, before a release.
