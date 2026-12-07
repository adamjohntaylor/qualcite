# The working prompts of the language model on this computer

One text file for each prompt, and a new file for each change: `find-1.txt`, then `find-2.txt`. The
name of the file is the prompt's version, and it is written into the record of every run, so a result
can always be traced to the exact words that produced it. A file is never edited once a run has used it.

| File | Job | From |
|---|---|---|
| `find-1.txt` | Finding what identifies, a piece of a raw transcript at a time (`app/draft.py`) | Word for word the finding prompt of Phase 0, version `phase0-3` (`docs/PHASE-0.md`) |
| `mishear-1.txt` | The second pass: which words in a piece are mishearings of names already known (`app/draft.py`) | New in 2.9.1; not yet measured on the laptop |
| `mishear-2.txt` | The same, with one more worked case: a mishearing that came out as an ordinary first name, told from a person of that name by what the words are said to do | 2.9.2, after the first measurement (2026-12-07: five of six mishearings found; the one missed was of this kind) |
| `twin-note-1.txt` | Put before `find-1` when an anonymised twin is read (build step 7; `tools/phase0_model_test.py` uses it now) | Phase 0, `phase0-3` |

The first line of a prompt names its job (`JOB: find`). Temperature 0, a fixed seed and thinking off are
the program's own (`app/localmodel.py`) and are not written in a prompt. The tidying prompt joins these
files at build step 4; until then it is in `tools/phase0_model_test.py`.
