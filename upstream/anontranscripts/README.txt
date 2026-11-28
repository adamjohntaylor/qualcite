FROM ZOOM DOWNLOAD TO A CODED, SYNCED SITE
==========================================
The start-to-end process for interview transcripts, using the AnonTranscripts
routines in this folder and the Claude skills that sit between them.
Revised 26 November 2026 (eighth revision: AnonTranscripts_UI.bat, the same routines in your
browser; see section 7. Seventh revision: the Spark route. Step 4 now sets out two
alternatives for the AI's part, Claude or the University's Spark AI, makes everything ready
for both, and ends by asking which you want: C copies the sentence for Claude, S runs the
Spark route there and then. There is no separate Spark routine to run; see section 3b. Sixth revision, 22 November 2026: step 6, 6_BuildNVivo.bat, an NVivo project file
with synchronised recordings; the menu now offers every routine in this folder.
Fifth revision, 19 November 2026: the numbered sequence, with 4_Handover.bat
and the web update renamed 5_UpdateWeb.bat. Fourth revision: cohorts. Third revision:
the lock; Ethics page; naturalising in one skill; folders renamed Data_locked and
Data_anonymised).

THE SEQUENCE. Six numbered routines, run in order for each new interview (the sixth
only if you want the NVivo file):

  1_Scan.bat        you      list the speakers and candidate identifiers
  2_Build.bat       you      put your decisions, and the cohort, into the table
  3_Apply.bat       you      write the anonymised transcript
  4_Handover.bat    you      says what is waiting for an AI, and sets out two alternatives
     EITHER         Claude   in the project "Strong Beginnings", anonymised folder only:
                             tidy, add to the project, code
     OR             Spark    the University's Spark AI, in your browser: choose S at the end
                             of 4_Handover.bat, which then tidies chunk by chunk, adds to the
                             project and codes section by section, with you pasting and copying
  5_UpdateWeb.bat   you      identifiable project, site, recordings
  6_BuildNVivo.bat  you      NVivo project file (.qdpx) with synchronised recordings

Step 4 is the hand-over. It reads the anonymised folder, lists what is new or
re-classified, and sets out two ways of giving the work to an AI. Alternative 1 is
Claude: it gives you the sentence to say and the skills Claude will use. Alternative 2
is Spark: it cuts each new anonymised transcript into chunk files and tells you how they
are used (section 3b). It then asks which you want: C copies the sentence for Claude; S
runs the Spark route in the same window; Enter leaves the decision for later. Use one
alternative or the other for an interview, not both.
The AI's work happens between 4 and 5.
(5_UpdateWeb.bat was called 4_UpdateWeb.bat until 19 November 2026.)

COHORTS. GenIFER interviews four groups of people. Each interview belongs to one:

  PST   pre-service teachers      source PST_<pseudonym>   Set and folder PSTs
  BT    beginning teachers        source BT_<pseudonym>    Set and folder BTs
  MT    mentor teachers           source MT_<pseudonym>    Set and folder MTs
  ITE   ITE educators             source ITE_<pseudonym>   Set and folder ITE

The cohort is recorded once, in the Cohort column of the table's Participants sheet
(2_Build.bat asks for it). It is not an identifier, so it crosses the lock: 3_Apply.bat
writes it to <anonymised>\_cohorts.json, Claude files the tidied text under the right
prefix and folder, the anonymised project carries one Set per cohort, and
5_UpdateWeb.bat gives the identifiable project the same Sets. The site then has a
cohort filter on the Corpus, Search and code pages, and a Cohorts page. One primary
cohort per interview, even for someone who holds two roles.

The process has three parts:

  PART A  You, on this computer, with no AI.    Raw transcript -> anonymised transcript.
          (1_Scan, 2_Build, 3_Apply)             Ends with 4_Handover, which sends you to an AI.
  PART B  An AI, on anonymised text only:        Anonymised transcript -> tidied text,
          Claude (section 3) OR Spark (3b).      anonymised project, first-pass coding.
  PART C  You, on this computer, with no AI.    Coded anonymised project -> identifiable
          (5_UpdateWeb, 6_BuildNVivo)            project, local site with recordings, and an
                                                 NVivo project file with synchronised recordings.

THE LOCK. The anonymised material is in a folder of its own, and that is the only folder you connect
to an AI session. The identifiable folders are never connected, so the AI cannot reach them. 
The lock is only as good as that habit:

  - Connect ONLY <anonymised> to a Claude session.
  - If Claude asks for access to <transcripts>, the web folder or a parent of
    either, decline.
  - Do not set a scheduled task for this work to skip approvals.
  - Into Spark, paste only what the Spark routines put on the clipboard. They read the
    anonymised folder and nothing else.

Nothing in Part B should start until Part A is finished and you have read the
anonymised transcript yourself. Whatever the table missed is still in it, and
Part B is where an AI first sees the text.


1. WHERE EVERYTHING LIVES
-------------------------
<transcripts> is the folder the Zoom files were downloaded to. For the GenIFER
interviews (all four cohorts) that is O:\Research\GenIFER\Interview_Data\Data_locked.
<anonymised> is the separate folder beside it that holds the anonymised material:
O:\Research\GenIFER\Interview_Data\Data_anonymised. (Until 19 November 2026 these two
folders were called PSTs and PSTs_anonymised.)

  <transcripts>\                      IDENTIFIABLE. Never connected to an AI.
      *.vtt, *.mp4, *.m4a             raw Zoom transcripts and recordings
      Anonymisation_Table.xlsx        the table: every decision, the re-identification key.
                                      Its Participants sheet has a Cohort column.
      Anonymisation_Review.xlsx       the workbook you fill in
      audit\                          one *_audit.md per transcript, manifest.json, table_check.md
      backups\                        dated copies of the table and the review workbook
      website_local_build\            the identifiable side of the site build:
          txt\                          identifiable text of each interview (the "twins")
          *_identifiable.qdpx           the identifiable project, uncoded and _coded
          site.json                     the site's settings, including the home-page statement
                                        and the text of the Ethics page
          logs\                         the full log of every Part C run
          _previous\                    the last five identifiable projects
      nvivo_build\                    the identifiable NVivo project file written by
                                      6_BuildNVivo.bat (GenIFER_Interviews_NVivo_identifiable.qdpx)
      Qualcite\                       the Qualcite project (holds identifiable text too)

  <anonymised>\           ANONYMISED. The only folder connected to an AI.
      *_anon.vtt                      one per interview (written by 3_Apply.bat)
      _cohorts.json                   the cohort and pseudonym of each *_anon.vtt (written by
                                      3_Apply.bat from the table's Cohort column; no real names)
      cohorts.json                    the four cohorts: codes, prefixes, Sets, the labels the site
                                      shows, and the codes marked as schedule-specific
      _review\candidates.md           capitalised words left in the anonymised text
      _review\suggested_rows.md       rows Claude suggests for the table (you enter them)
      _nvivo_work\<name>\             Claude's tidying work; rows.final.json records where each
                                      row starts (cue numbers and times, no text)
      nvivo\                          the tidied turns as Word tables: a working file that the
                                      next step reads. NVivo itself is not needed.
      qdpx_source\<cohort folder>\    source texts for the anonymised project, one folder per
                                      cohort (PSTs, BTs, MTs, ITE), named <PREFIX>_<pseudonym>.txt
      GenIFER_Interviews.qdpx         the anonymised project, uncoded (GenIFER_PSTs.qdpx until
                                      19 November 2026). One Set per cohort.
      GenIFER_Interviews_coded.qdpx   the anonymised project, coded. All coding is done here.
      GenIFER_Interviews_codings.json every coding with its passage and note
      _web_update\last_update.json    numbers-only record of the last Part C run
      _nvivo_build\last_build.json    numbers-only record of the last 6_BuildNVivo.bat run
      GenIFER_Interviews_NVivo_media.qdpx   the ANONYMISED edition of the NVivo file (pseudonym
                                      text; it names the recordings but does not contain them)
      _scripts\, ~archive\            working copies of scripts; earlier files

  O:\Research\GenIFER\web\            the local site (IDENTIFIABLE, plays the recordings)

The rule that keeps this safe: anonymised material is in <anonymised>
and nowhere else. Everything in <transcripts> and in web is identifiable, whatever
it is called. The old child folder <transcripts>\anonymised is no longer used.

Use one table for the whole project and add to it as transcripts arrive. Keep
a separate table only for a separate study.


2. PART A: ANONYMISE (you, no AI)
---------------------------------
Double-click AnonTranscripts.bat for a menu, or use the numbered files. The menu offers
every routine in this folder under the same numbers as the files (1 to 6), with letters for
the rest: A all of Part A in one go, C and K check runs, N the anonymised NVivo edition,
F and O the Part A folders, S the Part C settings files, R this file.
Scan, Build and Apply each ask four things and remember your answers (press Enter to
reuse them). Handover asks nothing: it uses the output folder Apply was given.

  Transcript folder   <transcripts>. Type, paste, or B to browse.
  Table               The project's existing Anonymisation_Table.xlsx. You can work on a
                      transcript anywhere and still point at the project's table.
  Pattern             A file NAME, not a path. *.vtt is every transcript in the folder;
                      GMT20261117-232948*.vtt is one. Use the narrow pattern for a new
                      transcript, so earlier ones are not regenerated.
  Output (Apply)      Press Enter for <anonymised>, the separate folder beside the
                      transcripts. It cannot be the transcript folder or a folder inside it.

The steps:

  A1  1_Scan.bat      Writes Anonymisation_Review.xlsx beside the table and offers to open it.

  A2  Speakers sheet  Find rows where "In table as" is blank: those speakers are new.
                      Fill the yellow cells: Role, Participant code, Pseudonym.
                      - The Participant code must not already be in use. Reusing one merges
                        the new speaker with the existing participant.
                      - If the label is a user name, put the full real name in "Same person as".
                      - Rows where "In table as" is filled need nothing.
                      Leave the Candidates sheet alone. Save and close Excel.

  A3  2_Build.bat     Copies your decisions into the table. For each NEW participant it
                      asks which cohort the transcript belongs to:
                          Which cohort? PST, BT, MT, ITE   (press Enter for PST)
                      Type the code, or press Enter for the one shown, which is the last one
                      you gave. The answer goes in the Cohort column of the Participants
                      sheet. The first time, Build adds that column and sets every existing
                      row to PST. To change a cohort later, edit the cell in the table: it
                      has a drop-down list of the four codes (PST pre-service teacher, BT
                      beginning teacher, MT mentor teacher, ITE ITE educator).
                      Build then offers to scan again. Say yes. The speakers' own names then
                      drop off the Candidates sheet.

  A4  Candidates      For each undecided row set Decision:
      sheet             replace  give the Substitution, and in Sheet choose where it belongs in
                                 the table (Third parties, Organisations, Places, Dates,
                                 Contacts, Other identifiers)
                        keep     a public figure or harmless name; protected from replacement
                        ignore   an ordinary word; not asked again
                      A misheard form of a speaker's name: replace, the speaker's pseudonym,
                      Sheet = Third parties. Save and close Excel.

  A5  2_Build.bat     Read the counts it prints. They should be additions only. If it reports
                      conflicts, open audit\table_check.md and resolve them in the table itself.

  A6  3_Apply.bat     Writes <anonymised>\<name>_anon.vtt. For each file it prints
                      cues, substitutions, ambiguous decisions and possible leftovers.
                      It also records each file's cohort in <anonymised>\_cohorts.json and
                      prints the tally ("Cohorts of the files written: BT 1"). Check the tally.

  A7  Check           Open audit\<raw transcript name>_audit.md in Notepad:
                        "Possible leftovers"  a table term still present in another letter case.
                                              Often an ordinary word. If it is the name, add
                                              that form to the table.
                        "AMBIGUOUS"           a first name shared by a researcher and the
                                              interviewee, decided by who was speaking.
                      Then read the *_anon.vtt yourself, with _review\candidates.md beside it,
                      for names the scan could not see: lower-case names, garbled names,
                      identifying descriptions ("the only ... in ...").

  A8  Repeat          Anything found: add it (Candidates sheet, or directly in the table),
                      then Build and Apply again. Stop when a read finds nothing new.

Build never changes a row already in the table, and backs the table up first.
To change an earlier decision, edit Anonymisation_Table.xlsx itself.


2a. THE HAND-OVER: 4_Handover.bat (you, no AI)
----------------------------------------------
Run it when Part A is finished and you have read the anonymised transcript. It looks
only in <anonymised> and reports each *_anon.vtt as one of:

  already in the project   tidied, in the coded project, and coded
  new                      not yet tidied, or tidied but not yet in the coded project,
                           or in it but not yet coded
  changed cohort           filed under one cohort while the table now gives another
                           (you changed a Cohort cell and ran 3_Apply.bat again)
  NO COHORT                Apply recorded no cohort for it: go back to Build and Apply

Then it tells you what to do, by one of two alternatives.

ALTERNATIVE 1: CLAUDE

  1. Open Claude and go to the project "Strong Beginnings".
  2. Connect ONLY <anonymised> to the session.
  3. Say the sentence it prints. It offers to copy the sentence to the clipboard.
       new interviews:    "Naturalise the new interviews, add them to the project and
                           code them."
       a changed cohort:  "A cohort has changed in the anonymisation table. Sync the
                           cohorts in the anonymised project."
     and it names the skills Claude will use: Naturalise transcripts, qdpx-augment,
     qdpx-auto-code (Part B below), and cohorts.py sync for a changed cohort.
  4. When Claude says it has finished, run 5_UpdateWeb.bat.

ALTERNATIVE 2: SPARK

  For each new interview Handover cuts the anonymised transcript into chunk files
  (<anonymised>\_nvivo_work\<transcript>\chunk-NN.md, about 2,000 words each) and lists
  what is ready: how many chunks, and whether rows have already been saved for any. If
  the coded project has changed since the coded-examples files for the Spark dataset were
  written, it rewrites those too and says so. It then gives the steps: open Spark, choose
  S, and afterwards run 5_UpdateWeb.bat. Section 3b has the detail. A changed cohort is not
  part of the Spark route: use Alternative 1 for that.

WHICH ALTERNATIVE? Handover ends with one question:

  C      copies the sentence for Claude to the clipboard (Alternative 1), and stops.
  S      starts the Spark route now, in the same window (Alternative 2): naturalise, add to
         the project, code, straight through.
  U      shown only while Spark's dataset of coded examples is behind the coded project:
         leads you through updating it (section 3b). Do it before S.
  Enter  decide later. Run 4_Handover.bat again when you have.

The chunk files do no harm if you then choose Claude: they are the same files Claude's
own first step would cut, and Claude carries on from them.

If nothing is waiting for an AI it says so, and says whether the site is behind the
coded project (run 5_UpdateWeb.bat) or up to date (nothing to do).

A changed cohort ALWAYS needs this step. Changing the cell and running Apply and
5_UpdateWeb.bat alone changes nothing on the site, because the site takes each
interview's cohort from the anonymised project, and only Claude's sync moves it there.

Until you choose S, Handover reads the anonymised transcripts only to cut them into chunks,
and writes only those chunk files (and cues.json beside them) in <anonymised>\_nvivo_work
and, when they are out of date, the examples files in <anonymised>\_spark. It changes no
project, no codings file and nothing on the identifiable side. It can be run at any time
to see where things stand.


3. PART B: TIDY, BUILD AND CODE (Claude, anonymised folder only)
----------------------------------------------------------------
4_Handover.bat tells you which of these to ask for. Each step is a request to Claude,
in the project "Strong Beginnings", with ONLY <anonymised> connected.
Claude cannot see the raw transcripts, the table, the review workbook or the site.

Claude starts by listing the *_anon.vtt files in the folder. A transcript with no
*_anon.vtt there has not finished Part A: Claude will say so, and cannot check
further, because the review workbook is on your side of the lock.

  B1  "Review the anonymised transcripts"            skill: Naturalise transcripts
      Only if you ask for it. Claude lists anything that still identifies someone and
      writes the rows it suggests to _review\suggested_rows.md. Claude cannot add them
      to the table: enter the ones you accept in the Candidates sheet or the table
      yourself, then 2_Build.bat and 3_Apply.bat (A5, A6).

  B2  "Naturalise the new transcripts"               skill: Naturalise transcripts
      The same skill as B1: naturalising is its main job. Claude tidies the anonymised
      text turn by turn and keeps its work in _nvivo_work\. No NVivo is needed.
      It lists each transcript as TO DO, PART DONE, DONE or REDO. REDO means the
      anonymised file has changed since it was tidied: say whether you want it redone.
      The tidied text is filed by cohort: qdpx_source\<cohort folder>\<PREFIX>_<pseudonym>.txt,
      the cohort coming from _cohorts.json. If a transcript is not listed there, Claude
      asks you rather than guessing.
      The identifiable twin is NOT made here any more. Part C makes it.

  B3  "Add the transcripts to the project"           skill: qdpx-augment
      The anonymised project (GenIFER_Interviews.qdpx) is rebuilt from qdpx_source\ and the
      existing coding is carried across by script. Each source joins the Set of its cohort;
      a cohort with no interviews yet keeps an empty Set.

  B4  "Code the new transcripts"                     skill: qdpx-auto-code
      Claude codes the anonymised project against the existing codebook, adding codes
      where the data does not fit. Written:
        GenIFER_Interviews_coded.qdpx    the coded anonymised project
        GenIFER_Interviews_codings.json  every coding with its passage and note
      All hand coding is also done on the coded anonymised project.

  B5  "Sync the cohorts in the anonymised project"   script: cohorts.py sync
      Only after you have changed a Cohort cell in the table and run 3_Apply.bat again.
      The interview is renamed (PST_<pseudonym> becomes BT_<pseudonym>), moved to its new
      cohort's folder and Set, and renamed in the codings file. Nothing is re-coded.

One request covers B2 to B4: "naturalise the new interviews, add them to the project
and code them". Claude finishes by telling you to run 5_UpdateWeb.bat.


3b. PART B BY SPARK: S at the end of 4_Handover.bat (you, with Spark)
---------------------------------------------------------------------
The alternative to section 3. Spark is the University's own AI service
(https://spark.unimelb.edu.au). It has no skills and cannot see your folders, so the two
jobs that need a language model are done there by paste and copy, and everything else is
done on this computer by the same scripts Claude runs. The routine contacts nothing: text
reaches Spark only when you paste it, and comes back only when you copy it.

SET UP ONCE (done 26 November 2026). In Spark, AI Studio > Projects:

  Qualcite 1 Naturalise  model Claude 4.6 Sonnet, temperature Precise (0). Its Instructions
                         are the naturalising rules. Its dataset is empty on purpose.
  Qualcite 2 Code        the same model and temperature. Its Instructions are the coding
                         rules and the whole codebook. Its dataset, "GenIFER coded examples",
                         holds the passages already coded, as precedents.

(The two projects were first called GenIFER 1 Naturalise and GenIFER 2 Code; renamed the
same day. Their names are set in spark.json.)

The texts of both Instructions, the codebook and the dataset files are kept in
<anonymised>\_spark\. A Spark project chat has no attach button: text is pasted.

THE RUN. Open Spark in your browser, run 4_Handover.bat and choose S. For each interview
that is waiting it does two things, one after the other.

  NATURALISE   Start a New thread in "Qualcite 1 Naturalise" for the interview. For each
               chunk the routine:
                 1. puts the chunk on the clipboard and waits;
                 2. you paste it into Spark, send it, and when the reply is complete copy
                    the whole reply (Spark adds a sentence or two of its own after the rows;
                    that does no harm);
                 3. you press Enter; it finds the rows in what you copied, checks them
                    (every cue covered, no row across a change of speaker, every [marker]
                    kept, nothing large dropped or added, no new capitalised word) and
                    saves rows-NN.json.
               If the check finds a problem it offers F: it puts a correction request on
               the clipboard for you to paste into the same thread. A warning alone can be
               accepted with A.
               When every chunk is in, it checks the whole interview, writes
               rows.final.json (step 5 needs it) and the tidied text, files the text by
               cohort in qdpx_source\, backs both projects and the codings file up into
               ~archive\pre_add_<pseudonym>_<date>, adds the interview to both anonymised
               projects and its cohort's Set, and cuts the tidied text into sections for
               coding (_spark\work\<source>\).
               Spark's notes on each chunk (possible missed identifiers, words corrected
               or left) are saved as _spark\work\<transcript>\notes-NN.txt. Read them: a
               missed identifier is fixed in the table (2_Build, 3_Apply), not here.

  CODE         Start a New thread in "Qualcite 2 Code" for the interview. The same
               to-and-fro, section by section. Every coding Spark returns is placed on its
               passage before it is accepted: the time must be a participant's turn in the
               section, the first and last words must be found in it, and every code must
               be in the codebook or proposed as new. F asks Spark to fix what could not be
               placed; D drops those codings and goes on. At the end it lists any new codes
               Spark proposes, with their descriptions: keep all, keep none, or give the
               numbers to drop. It then backs up (~archive\pre_code_<pseudonym>_<date>),
               applies the coding to the coded anonymised project under the name in
               spark.json, adds it to the codings file, writes the interview's own codings
               file, rewrites the coded-examples files and offers to lead you through updating
               Spark's dataset with them (below). Then run 5_UpdateWeb.bat.

STOPPING AND CARRYING ON. S at any prompt stops. Everything saved so far is kept. Run
4_Handover.bat again and choose S: it works out where each interview stands and carries on
from the next chunk or section. There is nothing else to run.

KEEPING SPARK'S PRECEDENTS CURRENT. The Spark dataset does not update itself, and until
it is updated Spark codes the next interview without seeing how the latest ones were
coded. The routine leads you through the update, one step at a time, waiting for Enter
after each:

  1. it lists the new examples files in <anonymised>\_spark\ (O opens that folder and
     Spark's Datasets page for you);
  2. open the dataset "GenIFER coded examples" > Data files;
  3. tick every old file and delete them (otherwise Spark retrieves each example twice);
  4. upload the new dataset_coded_examples_*.txt files and stay on the page until every one
     shows READY;
  5. only if the codebook has changed: it puts the new codebook list on the clipboard and
     tells you where in the coding project's Instructions to paste it.

You are offered this at the end of the coding (Enter = now, L = later). If you choose
later, or the coding was done by Claude, 4_Handover.bat says SPARK IS BEHIND and offers U
until you have done it. The examples files themselves are rewritten automatically whenever
the coded project has changed. What you confirmed, and when, is kept in
<anonymised>\_spark\dataset_uploaded.json; the routine cannot see into Spark, so it goes
by your Enter at steps 4 and 5.

  spark.json   the Spark address, the two project names, the name codings are recorded
               under, the words per chunk and per section, and the names of the two
               projects and the codings file. If Spark stops part-way through a reply,
               lower chunk_words or section_words.

What the Spark route does not do. It does not sync a changed cohort (ask Claude, or see B5).
It does not review the anonymised transcript for you (B1), beyond the notes Spark returns.
It does not update README_AI.md in the anonymised folder: it writes _spark\last_run.json
and _spark\history.jsonl instead, which the next Claude session reads.

The coding is a first pass by an AI, recorded under your name because you carry
responsibility for it. Spark does not see how earlier interviews were coded except through
the retrieved examples, so expect it to be less consistent than Claude with the whole
project in view. Review it.

Tested 26 November 2026 on the invented fixture with stand-in replies, on Linux. The
clipboard steps and the edited AnonTranscripts.ps1 use Windows PowerShell and were not run
there: the first real run is their first test. If 4_Handover.bat shows a parse error,
restore archive\AnonTranscripts.ps1.before_spark_20261126.


3a. PART C: UPDATE THE SITE: 5_UpdateWeb.bat (you, no AI)
---------------------------------------------------------
Run it when Part B is finished (Claude has said so, or the Spark route has). Double-click 5_UpdateWeb.bat. It reads update_web.json in this folder for the three
folders (transcripts, anonymised, web) and does these things:

  1 twins     For every interview Claude has tidied, writes the identifiable text with
              the same rows and times, from the raw .vtt. Interviews tidied before the
              lock keep the identifiable text they already have.
  2 project   Builds the identifiable project from those texts.
  3 transfer  Copies every coding from the coded anonymised project onto it, matching
              turns by their times.
    cohorts   Gives the identifiable project the same cohort Sets as the anonymised
              project, pairing each interview with its anonymised twin by turn times.
  4 site      Rebuilds O:\Research\GenIFER\web, with the cohort filters and the Cohorts
              page (it reads <anonymised>\cohorts.json for the cohort names).
              Then writes the Ethics page and puts "Ethics" on every page's menu. The
              text of both the home-page statement and the Ethics page is in
              <transcripts>\website_local_build\site.json ("intro_blocks" and "ethics_page").
  5 media     Links each transcript on the site to its recording again.

It prints one line per step. Read them:

  "NOT PLACED n"            n coded passages could not be found in the identifiable
                            text (usually where a name sat at the edge of a passage).
                            They stay coded in the anonymised project; they are only
                            missing from the site.
  "skipped"  (step 1)       a tidied interview whose raw transcript was not found or
                            does not match. It will be missing from the site.
  "cohorts   PSTs 9, ..."   how many interviews the site has in each cohort. "sources in no
                            cohort" should be 0; if not, an interview on the site has no
                            anonymised twin, or its twin is in no cohort Set.
  "Result: OK"              the site is up to date.

Then, if Start-local-site.cmd is running, close its window and start it again. A
server left running does not know about recordings linked after it started, and the
new interviews will show "The recording could not be opened".

Two records are kept:
  <transcripts>\website_local_build\logs\update_web_<time>.log     the full log. Yours only.
  <anonymised>\_web_update\last_update.json            numbers only.

The numbers-only record is the one thing this routine passes back to the AI: counts,
step results and Zoom file names (which carry the date and time of each recording).
No transcript text, speaker name or error message goes in it. If something fails,
Claude can read that record and tell you which step failed; to go further you would
have to read the full log yourself, or choose to show Claude part of it.

To see what a run would change without changing anything, choose C in the menu, or open
a command window in this folder and type:   5_UpdateWeb.bat --check


3b. PART C, STEP 6: THE NVIVO PROJECT FILE (you, no AI)
-------------------------------------------------------
Optional. Run it after 5_UpdateWeb.bat. Double-click 6_BuildNVivo.bat (or 6 in the menu).
It reads build_nvivo.json in this folder and writes one file:

  <transcripts>\nvivo_build\GenIFER_Interviews_NVivo_identifiable.qdpx

built from the coded identifiable project that step 5 leaves in website_local_build. In it:

  - one video source per interview, pointing to its recording in <transcripts>. The
    recording is linked, not copied into the file;
  - the transcript beside it, synchronised to the recording, one row per speaker turn. A
    turn is split into separate rows wherever a coded passage begins or ends inside it,
    because NVivo codes a transcript through this format by whole rows;
  - all the coding on those rows, and the codebook with its definitions;
  - one Case per participant with the cohort as an attribute, and one Set per cohort;
  - memos: about the project, the code-by-cohort matrix, counts per source, and the
    analytic notes on individual codings (one memo per interview).

Sources and Cases are named by cohort and pseudonym (PST_<pseudonym>), as in the anonymised
project. To name them by recording instead, set "source_names" to "recording".

To open it: in NVivo choose File, Open and pick the .qdpx (or double-click it). In the
Convert Project window, SAVE THE CONVERTED PROJECT TO A LOCAL FOLDER, for example on D:.
Saving into OneDrive fails with "Conversion failed" or "Failed to create project".

What NVivo will show differently from the site:
  - It counts coded ROWS, so a passage that runs across two rows counts twice. The routine
    prints both figures ("894 coded passages ... NVivo will count 915 coded rows").
  - Times of rows that begin inside a turn are worked out from the turn's start and the next
    turn's start, so such a row plays from about the right moment, not exactly.
  - The speaker's name is in the row text; there is no separate Speaker column.

Two limits of NVivo 15.7 are built into the routine (found by test, 22 November 2026): a coded
transcript row may not begin beyond character 32,767 of its transcript, and a memo may not be
longer than that. NVivo reports either as "Value was either too large or too small for an
Int16". So each transcript is stored in parts of at most 30,000 characters ("part_chars") and
long memos are split ("memo_chars"). Do not raise either above 32000.

The anonymised edition. N in the menu, or  6_BuildNVivo.bat --edition anonymised , builds the
same file from the coded anonymised project instead: pseudonym text beside the real
recordings, written to <anonymised>\GenIFER_Interviews_NVivo_media.qdpx. That file is safe
in the anonymised folder (it names the recordings but does not contain them). The NVivo
project you convert from EITHER edition plays the real recordings, so it is identifiable:
keep it on D: or in <transcripts>, never in a folder connected to an AI.

One record is passed back to the AI, numbers only:
  <anonymised>\_nvivo_build\last_build.json     counts and Zoom file names

To see the counts without writing a file, choose K in the menu or type:   6_BuildNVivo.bat --check


4. THINGS THAT GO WRONG
-----------------------
  "NOT WRITTEN: speaker label not in the table"   A2 was skipped for that speaker. Scan, fill
                                                   in the Speakers sheet, Build, Apply.
  "No transcript ... matches"                      The pattern is wrong for the folder. Give a
                                                   file name pattern, not a path.
  "That is the folder holding the raw              The output folder was set to <transcripts> or
   transcripts, or a folder inside it"             a folder inside it. Press Enter for the
                                                   suggested <anonymised>.
  Build reports conflicts                          One term has two substitutions. See
                                                   audit\table_check.md; fix in the table.
  "participant name forms added" when you          A Participant code was reused. Check the
   added a new person                              Participants sheet of the table.
  An earlier transcript's *_anon.vtt changed       Apply was run with *.vtt after the table
                                                   changed. Claude reports it as REDO. Ask for
                                                   B2-B4 to be redone for that interview, then
                                                   run 5_UpdateWeb.bat.
  An interview is in the wrong cohort              Correct the Cohort cell in the table's
                                                   Participants sheet (it has a drop-down), run
                                                   3_Apply.bat for that transcript, then
                                                   4_Handover.bat: it gives you the sentence that
                                                   has Claude sync the cohorts. Then run
                                                   5_UpdateWeb.bat.
  The cohort was changed but the site still        The Claude step between 4 and 5 was skipped.
   shows the old one                               Run 4_Handover.bat and follow it.
  4_Handover.bat: "NO COHORT"                      Apply could not tell whose interview it is, or
                                                   the row has no cohort. Build, Apply, Handover.
  4_UpdateWeb.bat is missing                       It is now 5_UpdateWeb.bat. The old file was kept
                                                   as 4_UpdateWeb.bat.before_handover_20261119.
  Build did not ask for a cohort                   It asks only for participants new to the table.
                                                   For an existing participant, edit the cell.
  The same person is interviewed in a second role  Not handled yet: the table holds one cohort per
                                                   participant. Raise it with Claude before Build.
  NVivo: "Conversion failed" or "Failed to create  NVivo could not save the converted project where
   project. Check your permissions"                it was told to. Save it to a local folder (D:),
                                                   not OneDrive.
  NVivo: "Value was either too large or too        A coded transcript row or a memo lies beyond
   small for an Int16"                             character 32,767. Check "part_chars" and
                                                   "memo_chars" in build_nvivo.json are at most 32000.
  6_BuildNVivo.bat: "Run 5_UpdateWeb.bat first"    The coded identifiable project is not in
                                                   website_local_build. Run step 5, then step 6.
  6_BuildNVivo.bat: "CHECK: n recordings not       No recording in the "media" folder starts with
   found in the media folder"                      that interview's GMT name. NVivo will open the
                                                   transcript but not play it.
  6_BuildNVivo.bat: "CHECK: n interviews with no   _cohorts.json does not list them. Run 3_Apply.bat
   cohort record"                                  for those transcripts, then steps 4 to 6.
  5_UpdateWeb.bat: "CHECK: Cohorts page missing"   <anonymised>\cohorts.json is missing or unreadable.
  5_UpdateWeb.bat: "The lxml package is missing"   Type:  py -3 -m pip install lxml   and run it
                                                   again.
  5_UpdateWeb.bat: "FAILED at step ..."            Open the full log named on the last lines.
  The recording could not be opened                Restart Start-local-site.cmd (see Part C), or
                                                   open index.html directly.
  Start-local-site.cmd does nothing                Python is not on the path, or
                                                   web\media-sync\media_sync.py is empty. Run
                                                   5_UpdateWeb.bat, which writes it again.


5. WHAT IS IDENTIFIABLE
-----------------------
Never share, and never connect to an AI: <transcripts> (the raw .vtt files and
recordings, Anonymisation_Table.xlsx, Anonymisation_Review.xlsx, audit\, backups\,
website_local_build\, nvivo_build\, Qualcite\), the web site folder, and any NVivo
project (.nvp) converted from either edition of the NVivo file, since it plays the recordings.

Anonymised means names and the identifiers in the table replaced. Occupations,
circumstances and stories remain, and a small cohort can make a participant
recognisable from those alone. The AI reads those.

Anything you paste or screenshot into a chat crosses the lock. A screenshot of the
site, or a paragraph from the full log, is identifiable text given to the AI.


6. ABOUT THESE ROUTINES
-----------------------
Needs Python 3.8 or later with the openpyxl package (Part A) and the lxml package
(Part C). The Part A routines look for Python (py -3, python, python3) and offer to
install openpyxl if it is missing.

  AnonTranscripts.bat   menu of everything in this folder: 1 Scan, 2 Build, 3 Apply, 4 Handover,
                        (4 also runs the Spark route, added 26 November 2026: section 3b),
                        5 Update web, 6 Build NVivo (the same numbers as the files); A Build +
                        Scan + Apply in one go; C check the web update; K check the NVivo build;
                        N the anonymised NVivo edition; F and O change the Part A folders;
                        S show or edit update_web.json and build_nvivo.json; R this file.
                        (Until 22 November 2026 options 5, 6 and 7 were Build + Scan + Apply and
                        the two folder changes; they are now A, F and O.) The menu no longer asks
                        the Part A questions before it appears: it asks them the first time you
                        choose a Part A step.
  1_Scan.bat, 2_Build.bat, 3_Apply.bat, 4_Handover.bat
  scripts\spark\spark.py   the Spark route (section 3b), run by 4_Handover.bat; spark.json holds
                        its settings. (Three separate files, 4a_SparkPrepare.bat,
                        4b_SparkNaturalise.bat and 4c_SparkCode.bat, existed for an hour on
                        26 November 2026 and are in archive\; nothing uses them.)
                        scripts\spark\kit\ holds copies of two helper scripts, used only if the
                        anonymised folder's own _scripts copies are missing or older.
  AnonTranscripts.ps1   the routine behind all of those and the menu. It can also run steps 5 and 6
                        (-Mode UpdateWeb, -Mode BuildNVivo), which is what menu options 5 and 6 do.
  settings.json         your last Part A answers
  5_UpdateWeb.bat       Part C, step 5 (4_UpdateWeb.bat until 19 November 2026)
  6_BuildNVivo.bat      Part C, step 6 (added 22 November 2026). Takes --check and
                        --edition anonymised on a command line.
  build_nvivo.json      the folders, file names and the two NVivo limits step 6 uses. Edit it
                        for another study.
  scripts\nvivo\        build_nvivo.py (v1.0.0), step 6. Standard library only.
  update_web.json       the three folders and the project names Part C uses. Edit it for
                        another study. "identifiable_project_was" names the identifiable
                        project before the rename of 19 November 2026, so its GUIDs carry over.
  scripts\              anon_table.py (v2.1.1, with the Cohort column and its drop-down), anonymise_vtt.py
                        (writes _cohorts.json) and handover.py (v1.0.0, step 4; it reads the
                        anonymised folder only). These are AHEAD of the copies in the
                        anonymise-transcripts skill (v2.0.0), which know nothing of cohorts.
  scripts\web\          update_web.py (v1.2.0), and in kit\ the scripts it runs: nvivo_build.py
                        (2.0.0), auto_code.py (1.0.0) and media_sync.py (1.0.1), copied from
                        the skills, and build_site.py with its assets, which is AHEAD of the
                        qdpx-to-website skill: it has the --cohorts option, the Cohorts page
                        and assets\cohort.js. Do not replace build_site.py or its assets with
                        the skill's copy until the skill has been brought up to date.
  *before_nvivo_20261122*     the files as they were before step 6 was added (README.txt,
                        AnonTranscripts.ps1), in archive\
  *before_handover_20261119*  the files as they were before step 4 was added (README.txt,
                        AnonTranscripts.ps1, 4_UpdateWeb.bat)
  *before_cohorts_20261119*   the files as they were before cohorts (README.txt, update_web.json,
                        and scripts\before_cohorts_20261119\)
  *.before_lock_20261118*   the files as they were before the lock


7. THE BROWSER VERSION: AnonTranscripts_UI.bat (added 26 November 2026)
-----------------------------------------------------------------------
Double-click AnonTranscripts_UI.bat. A small window opens and stays open; your browser then
shows AnonTranscripts at http://127.0.0.1:8765/. It is another front end to the same
scripts, settings files and checks as the numbered files and the menu: use whichever you
like, and switch between them freely. Nothing about the process in sections 1 to 6 changes.

WHAT IS ON THE PAGE

  The line at the top    says the one thing that most needs doing now, with a button to go there.
  The six steps          in three groups, with a padlock between them: your computer (real
                         names), an AI (anonymised text only), your computer again. A dot marks
                         a step with something waiting.
  The left panel         what the chosen step does, where things stand for it, and its buttons.
                         Step 4 shows the two routes side by side: Claude (the sentence, with a
                         Copy button) and Spark (what is waiting, Start the Spark route, and
                         Update Spark's dataset when it is behind).
  The right panel        what the step prints, as it runs. When a step asks you something (the
                         cohort of a new participant in Build; every stage of the Spark route)
                         the question appears there with a button for each answer.
  Settings               Folders (the four Part A answers, with Browse and a check as you
                         type); Spark route, Update web and NVivo (spark.json, update_web.json,
                         build_nvivo.json as forms; the earlier version of a file you save goes
                         to archive\); Look and behaviour (colours, text size, spacing, whether
                         it asks before a step that writes files, whether it tells you when a
                         step is waiting, the Claude project name, the port).
  Guide                  this file, with a search box.
  Quit                   stops it. So does closing the small window.

WHAT IT WILL AND WILL NOT DO

  - It listens on 127.0.0.1 only: nothing outside this computer can reach it, and it sends
    nothing anywhere. It loads no fonts, scripts or images from the internet.
  - Each time it starts it makes a new key, which the page is given when it loads. Another
    web page open in your browser cannot use it.
  - It shows what the scripts print (counts and file names) and reads only file names, the
    settings files, the numbers-only records in the anonymised folder and this file. It
    never reads a transcript, the table or the review workbook.
  - It opens only the files and folders the routines already offer to open.
  - It is for you, on this computer. Do not connect the ui folder's address to an AI, and
    do not paste the page's output from steps 1 to 3 into one: it names your files.

  ui\server.py            the program behind the page (Python, standard library only)
  ui\index.html           the page
  ui\ui_settings.json     your Look and behaviour choices (made the first time you save them)
  ui\icon.ico, icon.svg,  the app's icon (27 November 2026): a padlock on the line between the
  icon-192.png, -512.png  identifiable side and the anonymised side. It shows in the browser tab and
                         at the top of the page.
  AnonTranscripts.lnk     a shortcut to AnonTranscripts_UI.bat that carries the icon (a .bat file
                         cannot). Made beside the .bat files the first time the browser version
                         starts; Settings > Look and behaviour can put one on the Desktop. In
                         Chrome or Edge, Install (in the address bar) gives the page its own
                         window and taskbar icon as well.

Tested 26 November 2026 on the invented fixture, on Linux: the overview, the hand-over, the
Spark route's questions and answers, the settings checks and the refusal of requests without
the key. The Windows-only parts (Browse, the Open buttons, the clipboard, and the launcher
itself) were not run there: the first real run is their first test.
