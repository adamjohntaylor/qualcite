# app/prompts: the prompts given to the local model

Qualcite uses a language model that runs on the researcher's own computer for three jobs: finding
names the rule-based scan missed, tidying the wording of a transcript, and an optional check of the
anonymised copies. This folder holds the exact instructions the model is given for each job, one
plain text file for each. They are written for a technical reader, and for a researcher who needs to
say in a methods section what the model was asked.

These files are inputs to the program. They are not sent anywhere: the model server runs on the same
computer, and Qualcite connects to nothing else.

## The rule: a prompt is never edited

The name of a file is the prompt's version: `find-1.txt`, and a changed prompt would be
`find-2.txt`. The name is written into the record of every run, and it is part of what decides
whether a transcript already read must be read again. So a result can always be traced to the exact
words that produced it.

**Do not edit a prompt file.** A change of wording goes into a new file with the next number, and
the program is pointed at it. An older file is kept, so that work done with it can still be traced.

## The files

| File | In use | Job | Used by |
|---|---|---|---|
| `find-1.txt` | yes | Reading a piece of a raw transcript and listing everything in it that could identify a person, an organisation or a place: the words as written, the kind of thing, which forms are one person or thing, the correct form of a name, and whether a name is a public one that is only mentioned | `app/draft.py` (step 2, **Add what the local model finds**); `app/secondlook.py` |
| `mishear-2.txt` | yes | The second reading: given a piece of a transcript and the names already known for the study, which words in the piece are mishearings of those names | `app/draft.py` (step 2, and the *mishearings* part of the run) |
| `tidy-2.txt` | yes | Tidying the wording of one short passage of one speaker's turn. Each call says which tokens the passage holds (a token stands in for a name the table holds), or that it holds none. A name or acronym written out in the passage is copied letter for letter | `app/tidying.py` (the *tidy* part of the run) |
| `twin-note-1.txt` | yes | A note put before `find-1` when an anonymised copy is read: the text is already anonymised, so list only what was missed | `app/secondlook.py` (the optional check of the anonymised copies) |
| `mishear-1.txt` | no | The first version of the second reading. `mishear-2` adds one worked case: a mishearing that came out as an ordinary first name | kept for tracing |
| `tidy-1.txt` | no | The first version of the tidying prompt. `tidy-2` adds one sentence to the rule on numbers and one worked example, so that a year said in words stays in words | kept for tracing |

The first line of a prompt names its job: `JOB: find`, `JOB: mishear`, `JOB: turn`. `twin-note-1` is
a note put before another prompt and has no such line.

## What is not in a prompt

- **The settings of the model.** Temperature 0, a fixed seed and thinking turned off are set by the
  program (`app/localmodel.py`), not written in a prompt.
- **The shape of the answer.** For finding and for mishearings the program requires an answer in a
  fixed JSON form.
- **The checks.** The model's answer is never taken on trust. An item it lists is kept only if its
  words are in the transcript as written. A tidied passage is kept only if it passes every check in
  `app/tidy.py` (nothing large dropped or added, no new capitalised word, every token still there, and more);
  otherwise the passage stays as Zoom wrote it.
- **The replacements.** The model does not choose what replaces a name. The program writes every
  replacement (`app/pipeline/references/pseudonym-conventions.md`), and the researcher accepts or
  rejects each suggestion.

## What the model reads

The finding and mishearing prompts are used on raw transcripts, and the tidying prompt on wording
in which each name the table holds is hidden behind a token and any other name still stands. That
material is identifiable. It is read on the
researcher's own computer, by a model server Qualcite starts there, and it does not leave the
computer. `twin-note-1` with `find-1` is the one case where the model reads anonymised text.

## Limits

- The model can miss an identifier, and it can list something that is not one. One known case: a
  mishearing that came out as an ordinary first name, in a study that also has a person of that
  name. The prompts reduce such misses; they do not remove them.
- The same prompt, model file and seed are meant to give the same answer on the same computer. A
  different model file, or a different build of the model server, can answer differently.

## Where to read more

- `docs/DESIGN.md`: how the local model is used, and what keeps it on the computer.
- `docs/HOWTO-mishearings-rerun.md`: what is asked again after the names in the table change.
- `docs/HOWTO-run-progress.md`: the parts of the run.
- `app/pipeline/README.md`: the scripts that apply the table.
- The report of a run (step 4, *The report of the whole run*, under *Model and settings used (for
  your methods section)*) names the prompts, the model file and the seed that run used.
