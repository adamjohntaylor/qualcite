# Qualcite: software bill of materials

This list was made on 24 December 2026, with the security test of that day, and describes the program as it stands at version 6.4.1. Nothing in it changed between 6.4.0 and 6.4.1: that release changed Qualcite's own code only. The file keeps the name it was given at 6.4.0 because other documents refer to it.

The same list, in the CycloneDX 1.6 format that tools read, is in `sbom-6.4.0.cdx.json` beside this file. That file names the program as 6.4.0, the version it was made for.

## 1. Summary

**What this is.** Every part Qualcite is built on or installs, with its version, where it comes from, what it is for, and the security advisories found for it on the day.

**The headline.**

- Qualcite's own code (the folders `app` and `gatehouse`) uses the Python standard library and nothing else. Two packages, openpyxl and lxml, are used only by the scripts in `app/pipeline`.
- Two parts have known faults that are not fixed in the version used: Python 3.13.17 and llama.cpp build b13024. Sections 4 and 5 say which faults, and why they are thought not to bear on Qualcite's use.
- Two decisions are open for the owner: whether to move to Python 3.14, and whether to move to a newer build of llama.cpp.

**The main limits.**

- Advisories were looked up on 24 December 2026 by an AI session (Claude) reading the public pages named in section 7. The look-up was not repeated by a person.
- A version that is clean on one day may not be on the next. This list is not kept up to date by itself.
- Some things could not be checked. Each is said where it arises.

## 2. How the list was made

Versions were taken from two places: the University laptop on which Qualcite was tested, on the day, and `tools/setup.ps1`, the script that sets a new computer up.

Setup fixes some versions and not others:

| Fixed by Setup, and checked | Not fixed by Setup |
|---|---|
| Python 3.13.17 (the installer's signature) | openpyxl and lxml: the newest of each on pypi.org on the day of Setup |
| llama.cpp build b13024 (the zip's SHA-256) | FFmpeg: the newest "release essentials" build, checked against the hash published beside it |
| The language model file (its SHA-256) | Microsoft Edge: whatever Windows has |
| | The Visual C++ runtime files: as supplied, each file's Microsoft signature checked |

Where a version is not fixed, the table below gives the version on the laptop on 24 December 2026. Another computer may have a later one.

## 3. What Qualcite is made of

### Parts that run

| Part | Version | Where it comes from | What it is for | Advisories found on 24 December 2026 |
|---|---|---|---|---|
| Python | 3.13.17 | python.org's installer, its signature checked by Setup | Runs Qualcite, a site's program and Gatehouse | See section 4 |
| openpyxl | 3.1.5 on the laptop | pypi.org | Reads and writes the Anonymisation Table | None listed for this version (PyPI, OSV) |
| et_xmlfile | 2.0.0 on the laptop | pypi.org | Needed by openpyxl | None listed (PyPI, OSV) |
| lxml | 6.2.1 on the laptop (libxml2 2.11.9, libxslt 1.1.45) | pypi.org | Checks the `.qdpx` file against its schema | None listed for 6.2.1. The four advisories of 2026 in lxml's own list are fixed in 6.2.0 or 6.2.1. The libraries inside the Windows build could not be checked from an authoritative list |
| llama.cpp, `llama-server` | Build b13024, Windows, Vulkan. Zip SHA-256 `7eca536aa65ffae82f83f9a5880ba1d72366c239e43fb3a99be3938e3adf591f` | github.com/ggml-org/llama.cpp, checked by its hash | The language model's server, on this computer only | See section 5 |
| Language model | `Qwen3.5-9B-Q4_K_M.gguf`, 5,680,522,464 bytes, SHA-256 `03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8` | huggingface.co/unsloth/Qwen3.5-9B-GGUF, checked by its hash at Setup and by Qualcite | Drafts the table and tidies wording, on this computer | Not applicable: a data file. Its hash is checked so that it is the file that was tested |
| FFmpeg (optional) | 9.1 on the laptop | gyan.dev | Only `tools/word_to_vtt.py --audio` | Nothing listed for 9.1 by name on ffmpeg.org. Not checked further |
| Microsoft Edge | 159.0.4402.78 on the laptop | Part of Windows; updated by Windows | Shows Qualcite, a site and Gatehouse in a window of their own | The newest build of 159 on Microsoft's page that day |
| Microsoft Visual C++ runtime: `msvcp140.dll`, `vcruntime140.dll`, `vcruntime140_1.dll` (only where Windows lacks them) | As supplied at Setup; each file's Microsoft signature checked | pypi.org package `msvc-runtime`, else Microsoft's installer | Needed by the model server | Not checked |

### Used to build and check, not part of what runs

| Part | Version | What it is for |
|---|---|---|
| Playwright | 1.66.1 | The browser checks |
| `actions/checkout` | `v4` | The release workflow on GitHub |
| `actions/setup-python` | `v5` (Python 3.13) | The same |
| `actions/setup-node` | `v4` (Node 22) | The same |
| `actions/upload-artifact` | `v4` | The same |

The four GitHub Actions are named by a tag that their owner can move, not by a fixed commit, and all four are several versions behind (the current one of each was v7 on the day). This is among the matters left open that were given to the owner separately and accepted by him as known limits on 24 December 2026.

## 4. Python

**The position.** 3.13.17 is the last release of Python 3.13 with an installer for Windows. Python 3.13 now receives security fixes as source code only. Python 3.13.18 (25 October 2026) fixed faults that 3.13.17 therefore has.

**Those that could bear on Qualcite.**

| Fixed in 3.13.18 | Qualcite's use |
|---|---|
| `http.cookiejar` | Not used. No program of Qualcite uses a cookie |
| `tarfile` | Qualcite does not unpack tar files |
| `ssl` | The main program makes no encrypted connection. Gatehouse does, to the one address of its settings |
| `mimetypes` reading a system file on Windows (CVE-2024-3220) | The workflow and a site's program name the type of each kind of file they serve themselves, and fall back on `mimetypes` only for a kind they do not name |
| The bundled XML reader (Expat) | `app/qdpx.py` reads XML with the standard library and refuses a document type declaration first |

**Not confirmed.** Faults fixed in Python 3.14.11 (8 December 2026) may or may not be in 3.13. That could not be confirmed. Two concern how Windows resolves paths (`os.path.realpath`) and drive-relative names. Qualcite's check of paths in the project folder (since 6.4.0) does not rest on `realpath` alone: it looks at each folder on the way itself.

**Open decision for the owner.** Whether to move Setup to Python 3.14, which still has Windows installers and fixes. Qualcite is checked on 3.13 only.

## 5. llama.cpp

**The position.** Build b13024 was published on 6 December 2026. Two advisories published since name a range of builds that includes it, and no fix had been merged when they were read:

- CVE-2026-155920 (critical) and CVE-2026-158483 (high), both in `ggml-rpc-server`.

**Qualcite does not start that program.** It starts `llama-server`, listening on this computer only, with a key. The RPC server is a separate program in the same zip, for spreading a model across several computers. It is put on the disk by Setup and never run by Qualcite.

**Other advisories.** The advisories about the HTTP server and about loading a model file that give a fixed build give one earlier than b13024. Several others give no fixed build, so whether b13024 has them could not be confirmed.

**What reduces the risk in Qualcite's use.** The server listens on `127.0.0.1` only and asks for a key. The one model file it loads is checked against a known SHA-256. No model file from anywhere else is loaded.

**Open decision for the owner.** Whether to move to a newer build once the two RPC faults are fixed. A new build means measuring the drafting and tidying again, since the build is part of what was measured.

## 6. Limits

1. **A reading of public pages on one day.** By an AI session, not repeated by a person.
2. **Not everything could be checked.** The libraries inside lxml's Windows build; FFmpeg beyond its own page; the Visual C++ runtime files; whether faults fixed in Python 3.14.11 are in 3.13; llama.cpp advisories that give no fixed build.
3. **Versions on another computer may differ** where Setup does not fix them (section 2).
4. **No written time limit for updating a part.** None has been set. `ASVS-CHECKLIST-6.4.0.md` records this as not met.
5. **Windows itself is not listed,** nor OneDrive, on which the locked store is kept. Both are the University's to manage.

## 7. Sources read on 24 December 2026

- python.org downloads and the change lists of 3.13.18 and 3.14.11
- pypi.org's record of each package version, and osv.dev
- github.com/lxml/lxml security advisories
- github.com/ggml-org/llama.cpp security advisories, and the GitHub Advisory Database
- ffmpeg.org/security.html
- Microsoft's Edge security release notes

## Related documents

- `sbom-6.4.0.cdx.json`: this list in CycloneDX 1.6.
- `SECURITY-TEST-REPORT-6.4.0.md`: the security test of 24 December 2026.
- `ASVS-CHECKLIST-6.4.0.md`: a self-assessment against OWASP ASVS 5.0.0.
- `PRIVACY-IMPACT-ASSESSMENT-6.4.0.md`: what the program does with personal information.
