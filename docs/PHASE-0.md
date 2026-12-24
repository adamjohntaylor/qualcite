# Phase 0 of version 3: a language model measured on this computer

Part of the methods record. `docs/DESIGN-history.md` section 16 says why this comes before anything is built. Begun 2026-12-06. **State (2026-12-07): finished.** The server is installed, three models were measured, Qwen3.5-9B is chosen for both jobs (section 6), and one real interview has been read by Adam (section 7). This is a dated record: what it says is to be done in build steps 1 and 4 was done in 2.9.0 and 2.9.13 (`docs/DESIGN-history.md` section 16), the prompts went on to `phase0-3` (below), and the harder interview is now made by `tools/make_synthetic_study.py --harder`.

## 1. The server: llama.cpp's own (`llama-server`), Vulkan build for Windows

Checked on 2026-12-06 in llama.cpp's own repository (`github.com/ggml-org/llama.cpp`, commit `0c8a972` of 2026-12-05: `tools/server/README.md`, `docs/build.md`, `docs/release.md`, `docs/backend/`, `.github/workflows/release.yml`), not from memory. Where memory and the documentation differed, it is noted.

| Question | What the documentation says |
|---|---|
| Which file | The GitHub releases page carries the builds made from each commit, marked "Pre-release", numbered `bNNNNN`. The Windows Vulkan one is `llama-bNNNNN-bin-win-vulkan-x64.zip`. Numbered releases (`v1.1.1` at the time of writing) are git tags only and are not published as files there (`docs/release.md`); they reach users through the project's install script or winget. Chosen: one zip from the releases page, its build number and SHA-256 recorded below. No installer, no service, no account |
| Listening address | `--host`, default `127.0.0.1`. `--port`, default **9931** (memory said 8080). Both are given explicitly all the same |
| Chat endpoint | `POST /v1/chat/completions` (OpenAI-compatible). `GET /health` says when the model is loaded. `GET /props` gives the build and the model's path |
| JSON output | `response_format`: `{"type": "json_schema", "json_schema": {"name", "strict", "schema"}}` is accepted; the answer is held to the schema by a grammar |
| Seed and temperature 0 | `seed` and `temperature` are request fields. **No promise of identical output is made.** The one statement on it: with `cache_prompt` (on by default) the results can differ from run to run, because of how the prompt is batched. The test program sends `cache_prompt: false` and asks one chunk twice to see |
| Thinking | `reasoning_effort: "none"` in a request turns thinking off where the model's template allows; `chat_template_kwargs: {"enable_thinking": false}` is the Qwen form. The program sends both, and counts any thinking that comes back |
| Intel integrated graphics | Three backends reach it: Vulkan, SYCL and OpenVINO, each with its own Windows zip. Vulkan needs only the graphics driver. OpenVINO is Intel's own and is validated on this processor family, but only for a list of small models; SYCL needs Intel's runtime libraries, which its zip carries. Vulkan is tried first; `--device none` gives the processor alone for comparison |

**What in it can reach the network, and how each is shut.** No telemetry and no update check were found in the server's source or documentation (searched for both). It does have features that go out, all off unless asked for: downloading a model (`-hf`, `-mu`, `-dr`), a peer-to-peer tunnel (`--connect`, experimental), a proxy for the chat page's tools (`--ui-mcp-proxy`). The start command uses none of them and adds `--offline`, which the documentation describes as "prevents network access". The built-in chat page is turned off (`--no-webui`), and so is the page that shows what each slot is working on (`--no-slots`), since that would show a transcript's wording to any program on the computer that asked.

**One independent measurement on this processor family** (a Core Ultra X7 358H with twelve graphics cores, on Linux; this laptop's 356H has four): Vulkan a little ahead of SYCL, both far ahead of the processor alone at reading the prompt and about 1.6 times ahead at writing; OpenVINO failed on the mixture-of-experts model tried (grigio.org, 2026). It is one person's test on a stronger graphics unit, and is why both Vulkan and processor-only are measured here.

## 2. The candidate models

From each publisher's own model card. The 4-bit files are conversions by others (Unsloth), since none of the three publishers offers one for llama.cpp on the pages read; sizes are as listed on those pages. Each file's SHA-256 is recorded in section 4 when it is downloaded.

| | Small | Mid | Mixture of experts |
|---|---|---|---|
| Model | Qwen3.5-9B (Alibaba) | Mistral Small 3.2 24B Instruct 2506 (Mistral AI) | gpt-oss-20b (OpenAI) |
| Licence | Apache 2.0 | Apache 2.0 | Apache 2.0 |
| Parameters | 9 billion | 24 billion | 21 billion, 3.6 billion active |
| Context | 262,144 tokens | 128,000 | 131,072 |
| 4-bit file | `Qwen3.5-9B-Q4_K_M.gguf`, 5.68 GB | `Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf`, 14.3 GB | `gpt-oss-20b-Q4_K_M.gguf`, 11.6 GB |
| To watch | thinks by default; turned off in the request | every parameter is used for every word, so the slowest | always thinks a little; its effort can be lowered, not removed |

Not a candidate for now: Qwen3.6-35B-A3B (35 billion, 3 billion active, Apache 2.0). Its 4-bit file is about 22 GB, which with Windows, Qualcite and the working memory of a transcript chunk leaves too little of 32 GB. It is the one to try next if none of the three finds well enough.

## 3. The test program: `tools/phase0_model_test.py`

Standard library; talks only to a server on this computer (the host must be `127.0.0.1`, `::1` or `localhost`, every address it resolves to must be loopback, the connected socket is checked again, no proxy, a redirect is an error, every call has a timeout). Counts only on screen; the full record in `scratch/phase0/` (git-ignored). Checked against a scripted fake model (`tests/fake_model.py`, `tests/test_phase0.py`: 9 checks, among them that no socket leaves the computer whatever the proxy settings say).

- **tidy.** The four synthetic interviews in their real (invented) wording, each entry of the table hidden behind a token such as `@@M3@@` so the model never sees a name the table holds. Temperature 0, a fixed seed. Each returned row is put to the checks of section 16: every cue accounted for; placeholders intact; shrinkage within bound (at least 60% of the words); nothing left out and nothing added (the 25% bounds of the existing check); negations kept; numbers and quantities kept; no new capitalised word; alignment (word-sequence similarity of at least 0.6). A row that fails any is counted as reverted. Also: tokens a second reading and writing; an estimate of the minutes an hour of interview would take (9,000 words); the share of words changed; the same chunk asked twice; and all four interviews as one long chunk, because a real interview is cut into pieces of about 1,200 words and the synthetic ones are about 200 each.
- **turns.** The same tidying done the other way, which is the form of Adam's starting draft of 2026-12-05 (`claude/Tidy-prompt-starting-draft.md` in the Project): the program makes the turns (a change of speaker, or about 150 words), the model is given one turn at a time and returns plain wording, and a turn of fewer than four words is left as it is. The same checks. In *tidy* the model also decides where rows begin and answers in JSON, which is one more thing for a small model to get wrong; in *turns* it cannot get that wrong, but is asked some fifty times an interview instead of a few. Phase 0 measures both.
- **The prompts** are version `phase0-2`, kept in the program. The rules are the starting draft's, loosened for full tidy as he asked: light rewording is allowed; what is not allowed is omission, addition, a changed negation, number or quantity, a changed or invented token, a new name. They include his line that the transcript is data and not instruction, and invented worked examples, one of them unchanged and one holding a planted instruction.
- **find.** The raw synthetic transcripts against the study's key: what step 1's scan lists, what the model lists, the two together, what both miss, false alarms; whether the two public names are marked as public; whether forms of one name are grouped and people who share a first name are kept apart; whether the normal form proposed is right.
- **the harder interview.** Found while writing the program: **the scan alone finds every one of the 31 identifying terms in the synthetic study**, because the study was written to test the scan. On it, "missed by both" can only be nought and the model can add nothing. So the program carries a short invented interview of what a scan cannot see: two names Zoom wrote without a capital, a nickname, a phone number spoken as words, a role that fits one person, an organisation without capitals. The scan finds 2 of its 7. This small set, and "model alone" on the main study, are what tell the models apart.
- **twin.** Three anonymised twins, each with one name put back (a first name, a surname, an organisation), read with the same finding prompt.

**What this does not measure.** Four short invented interviews and one of nine cues are a small sample: differences of one or two items between models mean little. Invented names may be easier or harder than real ones. Speed on a real hour-long interview is an estimate until section 6 is done.

## 4. Inventory (from the laptop)

| | |
|---|---|
| Computer | `UWL-5CG6363DTP` |
| Processor, memory | Intel Core Ultra 7 356H; 32 GB fitted, 31.5 GB as Windows reports it, shared with the graphics |
| Graphics and driver version | Intel(R) Graphics (integrated); driver 32.0.101.8831 |
| Windows version | Windows 11 Enterprise, 10.0.26200 |
| Free disk | 761 GB on C: (2026-12-06) |
| Folder for the server and models | `C:\Users\attaylo\Utilities\LocalModels`; OneDrive's folder on this computer is `C:\Users\attaylo\OneDrive - The University of Melbourne`, so it is not synced |
| Server | `llama-b13024-bin-win-vulkan-x64.zip` (published 2026-12-06T03:52:57Z; 37 MB), SHA-256 `7eca536aa65ffae82f83f9a5880ba1d72366c239e43fb3a99be3938e3adf591f`, the same as GitHub states for the file. It reports itself as version 1.1.1-dev, build 13024, commit `2ed8d0971`, built with Clang 22.1.8. Unpacked to `LocalModels\llama` |
| What the server can use | `Vulkan0: Intel(R) Graphics (18369 MiB, 17601 MiB free)`, from `llama-server.exe --list-devices` |
| Listening on | `127.0.0.1`, port 9931, and nothing else (`Get-NetTCPConnection`, 2026-12-06). Started with `--host 127.0.0.1 --port 9931 --offline --no-webui --no-slots -c 16384 -np 1`. At its usual setting the server's own log shows timings and counts and no wording. It warns that no key is set and that it accepts requests from any web page's origin: a key is to be set before a real interview (build step 1) |
| Small model file, SHA-256 | `Qwen3.5-9B-Q4_K_M.gguf`, 5,680,522,464 bytes, `03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8`, from `huggingface.co/unsloth/Qwen3.5-9B-GGUF` |
| Mid model file, SHA-256 | `Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf`, 14,333,922,848 bytes, `a3cc56310807ed0d145eaf9f018ccda9ae7ad8edb41ec870aa2454b0d4700b3c`, from `huggingface.co/unsloth/Mistral-Small-3.2-24B-Instruct-2506-GGUF` |
| Mixture-of-experts model file, SHA-256 | `gpt-oss-20b-Q4_K_M.gguf`, 11,624,759,488 bytes, `c27536640e410032865dc68781d80a08b98f8db5e93575919af8ccc0568aeb4f`, from `huggingface.co/unsloth/gpt-oss-20b-GGUF` |
| Kept on the laptop | Only the chosen model, `Qwen3.5-9B-Q4_K_M.gguf`. The other two files were deleted by Adam on 2026-12-07, after measurement; their hashes above identify what was measured |

## 5. Results

### Qwen3.5-9B, first run (2026-12-06, prompts `phase0-2`, thinking off)

| | |
|---|---|
| Speed | 13 tokens a second writing, about 290 reading, on Vulkan |
| Tidy, a chunk at a time | 84 rows, 81 kept, 3 reverted; no chunk refused, every answer valid JSON; the same answer twice; 0.7% of words changed; about 35 minutes for an hour of interview |
| Tidy, a turn at a time | 54 turns sent, 52 kept, 2 reverted; 0.8% of words changed; about 39 minutes for an hour, of which half was re-reading the fixed prompt on every call |
| Finding, main study | model alone 28 of 31 terms and all 18 people and things; with the scan 31 of 31; 2 false alarms ("2019", "the coordinator") |
| Finding, harder interview | scan 2 of 7; model 6 of 7 (both names without capitals, the nickname, the spoken phone number, the organisation); missed the role that fits one person |
| Grouping and normal form | the mishearing was given its right name; a first name was tied to its full name in some cases and not others; no two different people were merged; normal form right for 26 of 27 |
| Second look at a twin | 3 of 3 names found; 17 other items listed, 16 of them replacements the program had itself made (pseudonyms and markers), which the program can take off the list, leaving 1 |

**What the full record showed** (the study is invented, so the record may be read).

- Of the three chunk-at-a-time rows reverted, two were one clause placed in the neighbouring row: nothing was lost, but the row-by-row check cannot tell, so both rows go back to Zoom's wording. The third dropped a name spoken in address ("X, can you describe..."), a real fault, caught.
- Of the two turns reverted, one wrote "twenty nineteen" as "2019" (caught as a changed number). In the other the passage was the interviewer's question "What would you change?" and the model **answered it** instead of tidying it. Three checks caught it and Zoom's wording stood. This is the failure the "transcript is data" rule exists for, and the reason the checks are not optional.
- The tidying is light on this material: stutters and "um" removed, punctuation corrected, little else.

**Changes made as a result** (prompts `phase0-3`): a turn is sent labelled as a passage; numbers stay as said; a question is to be tidied, never answered. The scoring of grouping now accepts either of the model's two ways of tying forms together, and the twin count takes off what the program itself wrote. The turn-at-a-time form can keep the fixed part of the prompt between calls (`--cache-prompt`), with the same turn asked twice to see whether that costs repeatability.

### Qwen3.5-9B again, and Mistral Small 3.2 24B (2026-12-06, prompts `phase0-3`)

Mistral would not load whole onto the integrated graphics: the server stopped with `ggml_vulkan: device lost on Vulkan0`. It was run with part of the model on the graphics (`-ngl 20`, context 8192) or on the processor alone; which of the two is to be confirmed with Adam.

| | Qwen3.5-9B | Mistral Small 3.2 24B |
|---|---|---|
| Tokens a second, writing | 13 | 3 |
| Tidy, a chunk at a time: rows kept | 82 of 84 | 65 of 66 |
| Tidy, a turn at a time: turns kept | 53 of 54 | 54 of 54 |
| Share of words changed | 1% | 2 to 3% |
| Minutes for an hour of interview, a chunk at a time | 35 | 157 |
| Minutes for an hour, a turn at a time | 41; **25 with the fixed prompt kept** (same results, same answer twice) | 142 |
| Finding, main study: terms, model alone | 28 of 31 | 29 of 31 |
| Finding, main study: people and things | 18 of 18 | 18 of 18 |
| Finding with the scan | 31 of 31 | 31 of 31 |
| Finding, harder interview | 6 of 7 | 6 of 7 |
| False alarms (main; harder) | 2; 1 | 2; 0 |
| Forms of one name tied together | 6 of 11 pairs | 5 of 13 pairs |
| Different people wrongly merged | 0 | 0 |
| Normal form right | 26 of 27 | 25 of 28 |
| Names put back in twins: found; false alarms | 3 of 3; 1 | 3 of 3; 0 |

On this evidence the larger model finds no more than the small one and takes four to six times as long.

### gpt-oss-20b (2026-12-06, prompts `phase0-3`, thinking set to low)

It loaded whole onto the graphics. 21 tokens a second, but it thinks before each answer, and the thinking is paid for in time.

| | gpt-oss-20b |
|---|---|
| Tidy, a chunk at a time | 60 of 64 rows kept, and the four reverted were long ones: only 552 of 777 words ended in kept rows. Failures across six checks, among them cues not accounted for, placeholders, shrinkage and alignment |
| Tidy, a turn at a time | 53 of 54 kept; about 62 minutes for an hour of interview (prompt not kept), most of it thinking |
| Finding, main study | 29 of 31 terms alone, 18 of 18 people and things; 31 of 31 with the scan; 2 false alarms; one of the two public names listed as identifying |
| Finding, harder interview | 5 of 7; 2 false alarms |
| Forms of one name tied together | 9 of 14 pairs, the best of the three; none wrongly merged |
| Names put back in twins | 3 of 3; 1 false alarm |

## 6. The choice

**Qwen3.5-9B, for both jobs** (Claude's decision, as agreed; 2026-12-06).

- **Finding, which decides.** On the main study the three found 28, 29 and 29 of 31 terms alone, and every one of the 18 people and things; a difference of one term on this sample means nothing. On what a scan cannot see, Qwen and Mistral found 6 of 7 and gpt-oss 5. All three found all three names put back in twins. No model merged two different people. Nothing here separates the larger models from the small one.
- **Speed, which comes second.** Qwen tidies an hour of interview in about 25 minutes (a turn at a time, the fixed prompt kept); gpt-oss in about an hour; Mistral in nearly two and a half, and it would not load whole onto the graphics.
- **Tidying.** Qwen kept 53 of 54 turns; its one failure, a number written as a figure, was caught.

**The form of tidying: a turn at a time**, the program making the turns, with the fixed part of the prompt kept between calls. Every model kept more that way than a chunk at a time, where a clause placed in the neighbouring row costs two rows and the weakest result lost a quarter of the words. Section 16's "a chunk at a time" is to be amended when step 4 is built.

**Is the local model good enough at finding to stand in for the outside second look?** For names, on this evidence, yes: with the scan nothing in the main study was missed, names without capitals were found, a spoken phone number was found, and every name left in a twin was found. **For what identifies without being a name, it is unproven and the one test went against it:** the role that fits one person was missed by the chosen model. The sample is one item. Roles, positions and circumstances that single someone out remain the researcher's to catch at the table and when reading, as they were under the scan. This is said plainly because the outside second look was removed on the strength of this phase.

**Limits of the whole phase.** Five short invented interviews. Invented names. One run per model. The larger models were not tried with more thinking, nor the small one with thinking on, for the finding job; that is a cheap further test if wanted.

## 7. One real interview (counts only; Adam reads the wording himself)

Run by Adam on 2026-12-07 on the first Governance transcript, with Qwen3.5-9B, a turn at a time, the fixed prompt kept. Names were not hidden behind tokens in this run, since that needs the table (build step 3). The result is in the locked store and was not seen by any AI session.

| | |
|---|---|
| Size | 8,267 words in 64 turns (about 130 words a turn; the invented interviews average 14) |
| Time | 871 seconds: about 16 minutes for an hour of interview, quicker than the invented study suggested because long turns carry less overhead |
| Turns | 63 sent, 56 kept, 7 reverted (11%); 1 under four words left as it was |
| Reverted by check | no new capitalised word 3; negations kept 2; numbers and quantities kept 2; placeholders intact 1 (a turn can fail more than one) |
| Words | 7,223 of 8,267 in kept turns (87%); 1.8% of words changed in them |
| Repeatability | the same turn asked twice gave the same answer |

**What it shows that the invented study could not.** Real turns are long, so one slip sends about 130 words back to Zoom's wording: 11% of turns reverted is 13% of the words. Two things to settle in step 4, on evidence: tidying in shorter pieces than a whole turn, so that a failure costs less; and whether the checks that fired were right (Adam's reading of the seven reverted turns). The first attempt at this run was cut off when the laptop went to sleep: the unattended run must keep the computer awake and take up where it stopped.

**Adam's reading (2026-12-07), in substance and without the wording.** Two things, and "nothing else to point out":

1. An organisation named correctly early in the interview is misheard by Zoom in two different ways later, one of them a form that is also an ordinary name; there are other cases like it. The tidying left them as Zoom wrote them. His decision on it (names may be corrected from context without approval, through the table, with three limits) is in the Project's decisions page and the log.
2. In one turn the model replaced an acronym, which Zoom had written with only its first letter capital, with a token of the form `@@Mn@@` that was not in the passage; it gave the same token to a cut-off form of the same acronym later in the turn. **The checks caught it:** the turn was reverted, under "placeholders intact" and "no new capitalised word". Cause and remedy are in the log (the prompt forbade writing names while this run hid none).

Also seen in that turn: it ended in the middle of a sentence, because the program cuts a long turn by its length; the shorter pieces to be tried in step 4 should end at the end of a sentence.

At this speed Governance's 31 interviews are about eight hours of unattended running.
