# The working prompts of the language model on this computer

One text file for each prompt, and a new file for each change: `find-1.txt`, then `find-2.txt`. The
name of the file is the prompt's version, and it is written into the record of every run, so a result
can always be traced to the exact words that produced it. A file is never edited once a run has used it.

| File | Job | From |
|---|---|---|
| `find-1.txt` | Finding what identifies, a piece of a raw transcript at a time (`app/draft.py`) | Word for word the finding prompt of Phase 0, version `phase0-3` (`docs/PHASE-0.md`) |
| `mishear-1.txt` | The second pass: which words in a piece are mishearings of names already known (`app/draft.py`) | New in 2.9.1. Measured 2026-12-07; replaced by `mishear-2`, and kept so that run can be traced |
| `mishear-2.txt` | The same, in use since 2.9.2, with one more worked case: a mishearing that came out as an ordinary first name, told from a person of that name by what the words are said to do | 2.9.2, after the first measurement (2026-12-07: five of six mishearings found; the one missed was of this kind) |
| `tidy-1.txt` | Tidying the wording, one piece of a speaker's turn at a time (`app/tidying.py`) | Build step 4 (2.9.13); replaced by `tidy-2` in 2.9.15. The rules of Phase 0's `phase0-3` turn prompt, changed in three ways after Adam's reading of one real interview (`docs/PHASE-0.md` section 7): every call says which tokens the passage holds, or that it holds none; a name or acronym written out in the passage is copied letter for letter and never turned into a token; and the rules themselves show no token that could be copied. Measured 2026-12-08 (`docs/DESIGN.md` section 16, "Step 4 measured") |
| `tidy-2.txt` | The same, in use since 2.9.15 | After the first measurement (2026-12-08): the one piece reverted in every run was a year said in words that the model wrote in figures. One sentence added to the rule on numbers, and one worked example with a year in words. Measured 2026-12-08: 86 of 86 pieces kept on the invented study |
| `twin-note-1.txt` | Put before `find-1` when an anonymised twin is read (`app/secondlook.py`, since 2.9.17; `tools/phase0_model_test.py` uses it too) | Phase 0, `phase0-3` |

The first line of a prompt names its job (`JOB: find`, `JOB: mishear`, `JOB: turn`); `twin-note-1` is a note put
before `find-1` and has none. Temperature 0, a fixed seed and thinking off are
the program's own (`app/localmodel.py`) and are not written in a prompt. The prompts still in
`tools/phase0_model_test.py` are Phase 0's own, kept so that its measurements can be repeated.
