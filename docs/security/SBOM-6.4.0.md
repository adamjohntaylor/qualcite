# Qualcite 6.4.0: software bill of materials

Written 24 December 2026. The same list, in the CycloneDX 1.6 format that tools read, is in `sbom-6.4.0.cdx.json` beside this file.

Versions were taken from the university laptop on the day and from `tools/setup.ps1`, which is what sets up a new computer. Advisories were looked up on the same day, by an AI session reading the public pages named below; the look-up was not repeated by a person. A version that is clean today may not be tomorrow.

## What Qualcite is made of

Qualcite's own code (the folders `app` and `gatehouse`) uses the Python standard library and nothing else. Two packages are used, only by the scripts in `app/pipeline`.

| Part | Version | Where it comes from | What it is for | Advisories found on 24 December 2026 |
|---|---|---|---|---|
| Python | 3.13.17 | python.org's installer, its signature checked by Setup | Runs Qualcite, a site's program and Gatehouse | See "Python" below |
| openpyxl | 3.1.5 | pypi.org | Reads and writes the Anonymisation Table | None listed for this version (PyPI, OSV) |
| et_xmlfile | 2.0.0 | pypi.org | Needed by openpyxl | None listed (PyPI, OSV) |
| lxml | 6.2.1 (libxml2 2.11.9, libxslt 1.1.45) | pypi.org | Checks the `.qdpx` file against its schema | None listed for 6.2.1. The four advisories of 2026 in lxml's own list are fixed in 6.2.0 or 6.2.1. The libraries inside the Windows build could not be checked from an authoritative list |
| llama.cpp, `llama-server` | build b13024, Windows, Vulkan. Zip SHA-256 `7eca536a…adf591f` | github.com/ggml-org/llama.cpp, checked by its hash | The language model's server, on this computer only | See "llama.cpp" below |
| Language model | `Qwen3.5-9B-Q4_K_M.gguf`, 5,680,522,464 bytes, SHA-256 `03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8` | huggingface.co/unsloth/Qwen3.5-9B-GGUF, checked by its hash at Setup and by Qualcite | Drafts the table and tidies wording, on this computer | Not applicable: a data file. Its hash is checked so that it is the file that was tested |
| FFmpeg (optional) | 9.1 on the laptop. Setup takes the newest "release essentials" build and checks it against the hash published beside it; the version is not fixed | gyan.dev | Only `tools/word_to_vtt.py --audio` | Nothing listed for 9.1 by name on ffmpeg.org; not checked further |
| Microsoft Edge | 159.0.4402.78 on the laptop | Part of Windows; updated by Windows | Shows Qualcite, a site and Gatehouse in a window of their own | The newest build of 159 on Microsoft's page that day |
| Microsoft Visual C++ runtime (three files, only where Windows lacks them) | As supplied at Setup; each file's Microsoft signature checked | pypi.org package `msvc-runtime`, else Microsoft's installer | Needed by the model server | Not checked |

### Used to build and check, not part of what runs

| Part | Version | What it is for |
|---|---|---|
| Playwright | 1.66.1 | The browser checks |
| `actions/checkout` | `v4` | The release workflow on GitHub |
| `actions/setup-python` | `v5` | The same |
| `actions/setup-node` | `v4` (Node 22) | The same |
| `actions/upload-artifact` | `v4` | The same |

The four GitHub Actions are named by a tag that their owner can move, not by a fixed commit, and all four are several versions behind (the current one of each is v7). This is item 3 of the list of matters left open, given to Adam separately.

## Python

3.13.17 is the last release of Python 3.13 with an installer for Windows. Python 3.13 now receives security fixes as source code only. Python 3.13.18 (25 October 2026) fixed faults that 3.13.17 therefore has. Those that could bear on Qualcite:

- `http.cookiejar`: Qualcite does not use it (one line in `tools/make_release.py --check` does, against its own test copy).
- `tarfile`, `ssl`, `mimetypes` reading a system file on Windows (CVE-2024-3220), and the bundled XML reader (Expat): Qualcite does not unpack tar files and makes no encrypted connection of its own (Gatehouse does, to the one address of its settings). `app/qdpx.py` reads XML with the standard library and refuses a document type declaration first.

Faults fixed in Python 3.14.11 (8 December 2026) may or may not be in 3.13; that could not be confirmed. Two concern how Windows resolves paths (`os.path.realpath`) and drive-relative names. Qualcite's check of paths in the project folder (6.4.0) does not rest on `realpath` alone: it looks at each folder on the way itself.

**For Adam to decide:** whether to move Setup to Python 3.14, which still has Windows installers and fixes. Qualcite is checked on 3.13 only.

## llama.cpp

Build b13024 was published on 6 December 2026. Two advisories published since name a range of builds that includes it, and no fix had been merged when they were read:

- CVE-2026-155920 (critical) and CVE-2026-158483 (high), both in `ggml-rpc-server`.

**Qualcite does not start that program.** It starts `llama-server`, listening on this computer only, with a key. The RPC server is a separate program in the same zip, for spreading a model across several computers; it is put on the disk by Setup and never run by Qualcite.

The advisories about the HTTP server and about loading a model file that give a fixed build give one earlier than b13024. Several others give no fixed build, so whether b13024 has them could not be confirmed. What reduces the risk in Qualcite's use: the server listens on `127.0.0.1` only and asks for a key; the one model file it loads is checked against a known SHA-256; no model file from anywhere else is loaded.

**For Adam to decide:** whether to move to a newer build once the two RPC faults are fixed. A new build means measuring the drafting and tidying again, since the build is part of what was measured.

## Sources read on 24 December 2026

- python.org downloads and the change lists of 3.13.18 and 3.14.11
- pypi.org's record of each package version, and osv.dev
- github.com/lxml/lxml security advisories
- github.com/ggml-org/llama.cpp security advisories, and the GitHub Advisory Database
- ffmpeg.org/security.html
- Microsoft's Edge security release notes
