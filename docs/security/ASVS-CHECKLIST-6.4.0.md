# Qualcite against the OWASP Application Security Verification Standard: a self-assessment

This checklist was written on 24 December 2026, with the security test of that day, and describes the program as it stands at version 6.4.1. The file keeps the name it was given at 6.4.0 because other documents refer to it.

## 1. Summary

**What this is.** A self-assessment of Qualcite against OWASP ASVS 5.0.0: every item of Level 1, and the Level 2 items that bear on data held on a local disk and served by a web server on the same computer. Each row gives a verdict and says what shows it, so that a person can look.

**The result at Level 1 (70 items).**

| Verdict | Items |
|---|---|
| Not applicable | 33 |
| Met | 29, four of them "in the main" |
| Not met, or met only in part | 8 |

**The main limits.**

- The assessment was made by an AI session (Claude Code), from the program's code, its checks and the test of 24 December 2026. The same family of AI wrote most of Qualcite. **It is not an independent assessment, and it is not a certificate.**
- Nothing here says that Qualcite conforms to the standard. Eight Level 1 items are not met.
- Many items of the standard are written for a public website with many users. Qualcite is not one, and each such item says why it does not apply.
- Level 2 was not assessed in full, and Level 3 not at all.

## 2. Scope and method

**The standard.** OWASP ASVS **5.0.0**, published 30 May 2025, the current released version on owasp.org on the day this was written. Items are cited as the standard asks, `v5.0.0-<chapter>.<section>.<item>`. Below, the prefix `v5.0.0-` is left off. The wording of each item is shortened here. The standard's own text is at github.com/OWASP/ASVS (tag `v5.0.0_release`).

**What Qualcite is, for a reader of this list.** One researcher's program on one Windows computer. It serves pages to that computer only (`127.0.0.1`), to the researcher's own browser. It has no accounts, no passwords, no database and no server on the internet. It is three programs: the workflow, a built site's own program, and Gatehouse, which is the one part that can reach an outside AI.

**How a browser is let in, at 6.4.1.** Several rows rest on this, so it is said once here.

- Each program makes a random key when it starts (a built site: a random *place*, the first part of the path of every page). Nothing is served without it.
- A program opens its own window at an address that carries a one-time ticket. A ticket is random, 192 bits, good once, and gone after 90 seconds if no browser uses it (ten minutes where the address is printed for the researcher to open by hand).
- For the workflow and Gatehouse, the ticket's address redirects once to a *landing* (`/in/<word>`), which gives the page with the key for 20 seconds. The page keeps the key in the window's session storage. For a site, the ticket's address redirects into the site's place.
- A ticket presented a second time changes the key or the place, which shuts out whoever used it first.
- **No cookie is used by any of the three programs.** A browser sends a cookie for this computer to every port of it.
- Every answer carries `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Cross-Origin-Resource-Policy: same-origin`, `Referrer-Policy: no-referrer` and a Content-Security-Policy.

**Verdicts.** Each item is **met**, **not met** or **not applicable**. "Met in the main" is counted as met, and the row says the small part that is not. "Not met in part" and "not met in the letter" are counted as not met, and the row says which part.

**The evidence.** "Test 2.1" and the like are the numbered checks of `SECURITY-TEST-REPORT-6.4.0.md`, run on an invented study. Names such as `entry.same` are a module and a function in the folder `app`. "Since 6.4.0" marks an item that was not met before the repairs of that version.

## 3. Level 1

### V1 Encoding and sanitisation

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 1.2.1 | Output is encoded for where it is put (HTML, attributes) | Met | `sitebuild.esc` on every value put in a page; `esc` in `app/ui/app.js`. Test 2.1: hostile text in themes, codes and notes ran no script on any page. With the encoding switched off on purpose it ran on 8 pages, so the test can see the fault |
| 1.2.2 | Addresses built from untrusted data are encoded; only safe kinds of address | Met | `study.clean_address` (http or https only); a link out of the window is opened only if it begins `https://`; pasted themes cannot make a `javascript:` link (test 2.1) |
| 1.2.3 | Encoding when building JavaScript or JSON | Met | The one script written into a page (Search) is `json.dumps` with `</` broken. Since 6.4.0 it runs only by its hash in the Content-Security-Policy |
| 1.2.4 | Database queries are parameterised | Not applicable | There is no database |
| 1.2.5 | No operating-system command injection | Met | Programs are started with a list of arguments, never through a shell (no `shell=True` or `os.system` in `app` or `gatehouse`) |
| 1.3.1 | Untrusted HTML is cleaned by a well-known library | Not met in the letter | No HTML is accepted. Pasted themes are plain text with a few marks, turned into HTML by Qualcite's own small function with everything encoded (test 2.1). It is not a well-known library |
| 1.3.2 | No `eval` or the like | Met | None in the program. Since 6.4.0 the pages' policy forbids it, and the browser enforces that |
| 1.5.1 | XML is read with unsafe features off | Not met in part | `app/qdpx.py` refuses any document type declaration before reading (test 6.1: five hostile files refused). `tools/word_to_vtt.py`, run by the researcher on their own Word file, does not refuse one. Left open |

### V2 Validation and business logic

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 2.1.1 | The rules for checking input are written down | Met in the main | `docs/DESIGN.md`, for pasted answers and for the project file. They are not gathered in one place |
| 2.2.1 | Input used for a security decision is checked against what is expected | Met | Since 6.4.0 `model.check_sources` (the shape of every file name in the project file); `answers.py` (the return forms); the paths asked of a site (`sitebuild.resolve`, test 1.9) |
| 2.2.2 | Checked on the trusted side, not only in the page | Met | Every check is in the Python program |
| 2.3.1 | Steps happen in their order | Met | The export for an outside AI is refused while a row or suggestion waits (`export_gate`); a package is refused without the ethics approval reference |

### V3 Web front end

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 3.2.1 | A response cannot be shown or loaded in the wrong setting | Met since 6.4.0 | `Cross-Origin-Resource-Policy: same-origin` and `nosniff` on every answer; nothing of a site outside its place. Test 1.13: a page of another site can no longer load the corpus file |
| 3.2.2 | Text is put in the page as text | Met | `textContent` and `esc` throughout; test 2.1 |
| 3.3.1 | Cookies are `Secure` and named `__Host-` or `__Secure-` | Not applicable | No cookie is used (section 2). Test 1.15: a listener on another port of the computer is sent nothing that opens a site or Qualcite |
| 3.4.1 | `Strict-Transport-Security` on every response | Not applicable | No encrypted transport is used: the traffic does not leave the computer |
| 3.4.2 | `Access-Control-Allow-Origin` fixed or checked | Met | The header is never sent, so no other origin may read an answer |
| 3.5.1, 3.5.2 | A change cannot be made from another website | Met | Every change needs a header a form cannot send (`X-Qualcite`; on a site `X-From-Site`), and the key or the site's place. A site also refuses a change whose origin, where the browser names it, is not its own. Tests 1.6, 1.7 |
| 3.5.3 | Changes use POST, not GET | Met in the main | Every change a page makes is a POST. One address read with GET (`paste/code`, used by no page) can replace names in the codebook before it answers. It needs the key |

### V4 API and web service

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 4.1.1 | Every response says what it is, with its character set | Met | `TYPES` in each program; text types carry `charset=utf-8` |
| 4.4.1 | WebSockets are encrypted | Not applicable | None are used |

### V5 File handling

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 5.2.1 | Only files of a size it can cope with | Met in the main | A pasted answer has a limit; a `.qdpx` of 300 MB of zeros is refused (test 6.1). A recording added to the inbox has no limit, by design |
| 5.2.2 | A file is what its name says | Not met in part | A `.qdpx` is checked against its schema. A file added to the inbox is filed by its name alone |
| 5.3.1 | An uploaded file is never run as a program | Met | Nothing uploaded is ever run; a site serves files as data, with `nosniff` |
| 5.3.2 | Paths are built from trusted data | Met since 6.4.0 | `model.own_path`, `model.check_sources`. Tests 4.1 and 4.2b; 4.2a was not run on Windows. `tests/test_security.py` |

### V6 Authentication

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 6.1.1 to 6.4.2 (13 items) | Rules for passwords, sign-in and recovery | Not applicable | Qualcite has no accounts and no passwords. Who may use it is whoever is signed in to Windows on that computer. The nearest thing is the one-time ticket of section 2 (compare item 6.4.1 of the standard) |

### V7 Session management

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 7.2.1 | What lets a browser in is checked by the program, not the page | Met | `entry.same`, on the key and on a site's place |
| 7.2.2 | Made afresh, not a fixed secret | Met | Made at each start of each program |
| 7.2.3 | Random, at least 128 bits | Met | `secrets.token_urlsafe(24)`: 192 bits, for the key, the place, a ticket and a landing |
| 7.2.4 | A new one at each sign-in | Not met in the letter | One key (a site: one place) lasts for one run of the program. Each ticket used in that run is given the same one. It is changed when a ticket is presented a second time |
| 7.4.1 | Ended means ended | Met | Stopping the program ends it: the next start has a new key and place, and the old ones open nothing. There is no "sign out" while it runs |
| 7.4.2 | Ended when an account is removed | Not applicable | No accounts |

### V8 Authorisation

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 8.1.1 | Who may do what is written down | Met | `docs/DESIGN.md` |
| 8.2.1 | Each function needs leave | Met since 6.4.0 | Nothing of a site outside its place; nothing of the workflow without the key, which is given only for a ticket. Tests 1.1 to 1.5, 1.10 to 1.12 |
| 8.2.2 | Each piece of data needs leave | Not applicable | One user; whoever is let in may see the whole study |
| 8.3.1 | Enforced by the program, not the page | Met | As 7.2.1 |

### V9 Self-contained tokens, V10 OAuth and OIDC

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 9.1.1 to 9.2.1, 10.4.1 to 10.4.5 (9 items) | Rules for signed tokens and for OAuth | Not applicable | Neither is used |

### V11 Cryptography

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 11.3.1, 11.3.2 | Only approved ways of encrypting | Not applicable | Qualcite encrypts nothing itself. Encryption at rest is Windows' and OneDrive's. An exported package is not encrypted: left open |
| 11.4.1 | Only approved hash functions for security | Met | SHA-256 to check the model file and downloads. SHA-1 is used only to tell whether a file has changed, not for security |

### V12 Secure communication

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 12.1.1, 12.2.1, 12.2.2 | Encrypted transport for services that face outward | Not applicable | Nothing faces outward. The one outgoing connection, Gatehouse's, must be `https://` (plain `http` to this computer only, for the checks) |

### V13 Configuration

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 13.4.1 | No source-control folders in what is deployed | Met | A release is built from a list of files (`tools/make_release.py`), which has no `.git`; the programs serve only their own named files |

### V14 Data protection

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 14.2.1 | Nothing secret in an address | Not met | By design, since a cookie cannot be used (3.3.1). A site's place is the first part of the address of each of its pages, for one run. A ticket is in the address a browser is opened at, which is why it is good once and a second use is acted on. Since 6.4.1 a landing's word is in the address the ticket sends the browser on to, and gives the key for 20 seconds. The workflow's key is in the address of a download, which a page cannot give a header. No answer is cached, and no address is sent to another site (`no-referrer`) |
| 14.3.1 | Data is cleared from the browser when the session ends | Not met in part | The key is kept in the window's session storage, which the browser clears when the window closes. Every answer says `Cache-Control: no-store`. The Search page of a site keeps recent searches in the browser's storage for the site's window, and they may be names. Left open |

### V15 Secure coding and architecture

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 15.1.1 | Written time limits for updating parts with known faults | Not met | None is written. `SBOM-6.4.0.md` lists the parts and what was known on the day |
| 15.2.1 | No part is past those limits | Not met | No limits to be past. See the bill of materials for Python 3.13.17 and llama.cpp b13024 |
| 15.3.1 | Only the needed fields are returned | Met in the main | The workflow returns counts and anonymised names. A site returns what its pages show, and only within its place |

## 4. Level 2 items that bear on data kept on this computer

These were chosen because they bear on Qualcite's case. The rest of Level 2 was not assessed.

| Item | Asks | Verdict | What shows it |
|---|---|---|---|
| 3.3.2, 3.3.4 | `SameSite` and `HttpOnly` on cookies | Not applicable | No cookie is used |
| 3.4.3 | A Content-Security-Policy with `object-src 'none'` and `base-uri 'none'` | Met since 6.4.0 | `entry.policy`; `tests/test_site.py`, `tests/test_app.py` |
| 3.4.4 | `X-Content-Type-Options: nosniff` everywhere | Met since 6.4.0 | `entry.headers`; Gatehouse sends the same header itself |
| 3.4.5 | A referrer policy | Met since 6.4.0 | `no-referrer` |
| 3.4.6 | `frame-ancestors` on every response | Met since 6.4.0 | `'none'` |
| 5.2.3 | A zip is checked for its unpacked size first | Met in the main | `app/qdpx.py`; test 6.1 |
| 11.5.1 | Unguessable values come from a proper random source, 128 bits or more | Met | `secrets` throughout |
| 13.1.1 | Every connection the program makes is written down | Met | Two: the model server on this computer (`app/localmodel.py`), and Gatehouse's one address. `tests/test_localmodel.py` and `tests/test_gatehouse.py` fail if another appears |
| 13.2.4 | A list of what it may connect to, enforced | Met | The same; Gatehouse's wall |
| 13.3.1 | Secrets in a vault, not in files | Not met | Gatehouse's API key and the model server's key are in files, outside Qualcite's folder and every project folder. Windows' own store for secrets is not used |
| 13.4.2 to 13.4.5 | No debug mode, folder listings, TRACE or stray documentation | Met | None exists; an error returns a plain line. An unexpected fault returns the kind of error and its message, not a trace |
| 14.1.1, 14.1.2 | Sensitive data is named and its protection written down | Met | `docs/DESIGN.md` (the locked store and the project folder); `PRIVACY-IMPACT-ASSESSMENT-6.4.0.md` |
| 14.2.3 | Sensitive data is not sent to untrusted parties | Met for what was tested | Nothing is sent anywhere by the main program. What Gatehouse sends is anonymised text the researcher chooses. Not yet watched from outside the program (see "Not run" in the test report) |
| 14.3.2 | `Cache-Control: no-store` | Met | On every answer of all three programs |
| 14.3.3 | Nothing sensitive in the browser's storage | Not met in part | Recent searches on a site's Search page, as 14.3.1. The run's key is in session storage, which the standard allows for a session's token |
| 15.1.2 | A list of parts is kept | Met since 6.4.0 | `SBOM-6.4.0.md`, `sbom-6.4.0.cdx.json` |
| 15.2.3 | No test code in what is deployed | Met | A release leaves out `tests` (`make_release.py --check` fails otherwise) |
| 15.3.2 | Outgoing calls do not follow redirects | Met | Both connections refuse a redirect (tests) |
| 16.2.5 | Sensitive data is not written to logs | Met | The programs keep no request log; records in the project folder hold counts only |
| 16.5.1 | An error says nothing sensitive | Met in the main | Refusals are plain lines. Since 6.4.0 a refusal about the project file names the interview by its anonymised name and never the place it was pointed at |

## 5. Counts

Level 1, 70 items:

| Verdict | Items | Which |
|---|---|---|
| Not applicable | 33 | Passwords, signed tokens, OAuth, encryption in transit, databases and WebSockets, none of which Qualcite has, and two that need more than one user |
| Met | 29 | Four of them "in the main", with the small part that is not said in the row: 2.1.1, 3.5.3, 5.2.1, 15.3.1 |
| Not met, or met only in part | 8 | 1.3.1, 1.5.1, 5.2.2, 7.2.4, 14.2.1, 14.3.1, 15.1.1, 15.2.1 |

The Level 2 items of section 4 are not counted: they are a selection, not the level.

## 6. What is left open

The items not met are stated in their rows. In brief:

- **By design:** a secret in an address (14.2.1), one key for one run (7.2.4), Qualcite's own small function for pasted themes (1.3.1), keys kept in files (13.3.1).
- **Left open:** a document type declaration in a Word file read by `tools/word_to_vtt.py` (1.5.1), a file added to the inbox filed by its name alone (5.2.2), recent searches kept in the site window's browser storage (14.3.1, 14.3.3), a package that is not encrypted (11.3.1), and no written time limits for updating parts (15.1.1, 15.2.1).

## 7. Limits

1. **Not independent.** An AI session made this assessment, and the same family of AI wrote most of the program. A person who needs assurance should look at what each row names.
2. **A judgement on each row.** Another assessor could read an item differently, above all those marked "not applicable" and "met in the main".
3. **Evidence from an invented study.** The numbered tests were run on four made-up interviews. `SECURITY-TEST-REPORT-6.4.0.md` gives their limits, among them that a release passed every check and could not be opened at a second start.
4. **The standard does not cover the main risk.** A program running under the researcher's own Windows account can read the files itself, whatever these items say. So can anyone at that account.

## Related documents

- `SECURITY-TEST-REPORT-6.4.0.md`: the test, its findings and what was not run.
- `SBOM-6.4.0.md`: the parts Qualcite is built on.
- `PRIVACY-IMPACT-ASSESSMENT-6.4.0.md`: what the program does with personal information.
- `docs/DESIGN.md`: the design, with how a browser is let in.
