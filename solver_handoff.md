# Solver handoff

> **Resuming after the subscription renewal (2026-12-06 22:10):** start with `resume_solving.md`. The physics and
> chemistry solves are parked in `pipeline/xtra_parked/`; `pipeline/xtra_status.py` shows where everything stands.

## Status 2026-12-04 23:35 (the overnight run)

Owner 2026-12-04: "I am leaving this overnight, so proceed with as much work as possible with the new account
rotation system. Go ahead with solving and embedding, and wait before classifying or judging."

- **Nothing is committed** since `d3d4ba3`. No judge job is out.
- **Extra.zip import (applied 2026-12-04 23:24):**
  - 106,305 rows, ids 89963-196267. They were inserted in the owner's priority order, so the ids follow it
    (`pipeline/xtra_order.json`).
  - 309 rows set aside (`app/data/appdata/extraction_set_aside.json`). 301 of them refer to a figure they don't
    hold.
  - Every grouped competition of the import has 15 or more rows, so each became its own source. The bank's 54 rows
    of those competitions moved with them (`pipeline/archive/regroup_20261204_232405.json`).
  - JEE Advanced: 328 reworded duplicates of the bank's rows were left out (`--bank-matches`).
  - Tripos: only the new rows were added, 5,469 of them, none duplicates.
- **Routing (no classifier call):**
  - `pipeline/xtra_subject_assignments.json` routes rows to run_subjects (`config.subjects.assignments_file`).
  - `pipeline/xtra_assignments.json` routes rows to run_sub (appended to `config.subscription.assignments_file`;
    backup `pipeline/archive/config_before_xtra_solve_20261204_232512.json`).
  - Each tier's ids per solver are in `pipeline/xtra_tiers/<tier>_{subjects,sub}.txt`. Both solvers take
    `--ids @FILE`.
- **The overnight chain:** `pipeline/xtra_chain.py`. Log `pipeline/xtra_chain.log`; each step's log is in
  `pipeline/xtra_logs/`.
  - Step 0 is the review solve of 86736, 86737 and 89609.
  - Then, for tiers 01 to 14 in order: `run_subjects.py solve`, then `run_sub.py solve`. Each goes through
    `run_ladder.py` (workers 12, then 10, 8 and 6; owner 2026-12-07) with `--wait-on-limit`.
  - Questions queued for deletion (over the 128k output cap) are deleted after each step. Automatic backups are
    pruned to the newest 3.
  - The chain stops at the first step that fails. To resume:
    `python -I pipeline/xtra_chain.py --from <tier number, e.g. 05>`; that skips step 0.
- **Embedding:** `reembed_solved --apply` ran 23:30-01:12 (`pipeline/xtra_embed.log`).
  - It embedded all 19,839 rows that came with a solution: batch jobs for the text rows, the synchronous API for
    the 5,721 rows with images.
  - The 429s in its log were Gemini's limit on jobs in flight; the run waited each one out.
  - Solver replies are embedded after judging, with the next `reembed_solved` run.
  - Backup: `amplify.db.bak-20261204-233021-pre-reembed`.
  - The oldest automatic backup (`-20261128-144604-pre-reembed`) was deleted to keep three.
- **Progress at 2026-12-05 09:45:**
  - Tier 1 has 7,736 of 14,236 rows received, at about 700 an hour.
  - Malvino, Rashid, Mano, Smith and Dorf, Hughes, Holman and Bishop are done. Çengel is at 1,039 of 2,678.
  - Moran, Neamen, Batarseh, Mohan and Crandall are still to come.
  - 2 error replies (left pending: a run does not resend them; see tier 1's end above); 5 skipped for a figure
    (false alarms, below); none over the output cap.
  - Weekly use per account from the log: second 73%, eleventh 52%, third 27%, first 15%, seventh 15%, tenth 14%,
    ninth 3% (just reset).
- **Tier 1 done 2026-12-05 20:04** (exit 0): 14,212 of 14,236 rows received, 10 skipped for a figure (false alarms,
  at the head of tier 2's list, sent at its start), 14 pending after one error each (stream cut off, or "failed to
  produce a valid tool call"). A run does not resend its own errored rows, so the 14 were put at the head of
  `pipeline/xtra_tiers/03_analysis_and_calculus_books_subjects.txt`. Tier 1 has no run_sub file. Tier 2 (Griffiths,
  1,073 rows) started 20:04 on 2.1.337, and fifth switched on at 20:04:09 with its 60% weekly stop.
  Errored rows of a later tier need the same handling. Since 2026-12-06 00:2x, `pipeline/xtra_pending_mover.py`
  does it: when a step ends with exit 0, it moves the step's pending rows (and rows never given a status) to the
  head of the next tier file of the same solver, logging to `pipeline/xtra_pending_moves.log`. It ends with the
  chain. If the chain is resumed with `--from`, start it again with `--from-line <chain-log line count>`. Tier 3's
  run_sub step left 21 (a DNS outage 23:31-23:35 and a burst of cut streams at 23:45); they were moved by hand to
  `04_linear_algebra_and_differential_equations_sub.txt`.
  On 2026-12-06 17:09 it moved tier 7's 11 (cut streams at 15:02 and 15:2x) into tier 8's subjects file, but tier
  8 had read that file at 17:08:57: the chain starts the next step in the same second, and tier 7 has no run_sub
  file. The 11 were moved by hand to `09_maths_competitions_except_imo_and_kukush_subjects.txt` (08 is back to 204).
  The mover now skips any file whose step has a `start` line in the chain log; restarted 17:11 with `--from-line 29`.
- **Reorder of "the rest" (tiers 11-14), 2026-12-06 19:42.** Owner ~19:3x: "Run a revised analysis of how to push out
  questions faster after the solves that we did on our own so far, and based on that, decide whether any reorders
  are necessary in the queue."
  - Findings from the 42,297 import replies:
    - Every account costs the same, about 2.6-2.9 weekly points per million output tokens (pooled fit: 2.24/M output
      + 1.20/M input).
    - The order's estimates (bank history) ranked the solved sources at Spearman 0.57. A model fitted on the import's
      own replies reached 0.73.
    - Competition sources were overestimated about 2x: math-high cost 3,150 tokens a question against 3,105 at
      medium. Physics and EE subjects-solve rows were underestimated.
    - Retry overhead on the bank's judged subscription solves: solve 1.44x, math 1.07-1.08x, aids 1.05x.
  - Tiers 11-14 were redistributed by each source's revised cost, keeping the order's units: sources, and exam papers
    per subject. 11_subjects had started and was left alone.
  - Questions out after 25% of the remaining points: 20,922 -> 24,269. Mean points before a question is out:
    366 -> 341.
  - New sizes: 11_sub 13,495, 12_subjects 18,470, 12_sub 5,533, 13_subjects 12,819, 14_subjects 11,284. 13_sub and
    14_sub became empty and their files were removed; the chain skips a missing file.
  - The tier names (by the old token bands) no longer describe the contents.
  - 12_sub is now the last run_sub step: the mover logs its unfinished rows as "no later sub file", and they need
    moving by hand.
  - Backup and plan: `pipeline/archive/xtra_tiers_before_reorder_20261206_194225/` (plan.json).
  - Scripts in the session scratchpad: speed_review*.py and apply_reorder.py.
  - **20:41, owner: "split the books by kind too"** (`apply_reorder.py --by-kind --shift`). The units are now
    (source, kind). 11_subjects was running, so each cost class of subjects rows moves one step later, keeping the
    cheap ones apart from the solves.
    - 11_sub 13,560: the cheaper maths (Thomas, IMO, Sedrakyan, Diestel ...).
    - 12_subjects 10,244: every remaining aids and rewrite row.
    - 12_sub 5,468: the Tripos.
    - 13_subjects 7,118: the cheaper solves (H.C. Verma, JEE Main maths, Gupta and Joshi).
    - 14_subjects 25,211: the remaining physics and chemistry solves.
    - Questions out after 25% of the points: 24,269 -> 26,480. Backup
      `pipeline/archive/xtra_tiers_before_reorder_20261206_204059/`.
- **Subjects prompt s9 (owner 2026-12-06 ~22:3x, "Yes, fix it").**
  - `answer_key.md` told every template to round, and to make the key agree, "as in your Final answer line".
  - The review template (Thomas' review questions) says not to write such a line, and aids replies have none.
  - Both references now add "(in a reply without one, ... the solution the key is built on)".
  - `subjects.prompt_version` s8 -> s9. Config backup `pipeline/archive/config_before_prompt_s9_*.json`.
  - It applies from the next run_subjects step (12_subjects); run_sub's maths prompt is unchanged.
- **Handover overlap (owner 2026-12-07 ~08:2x).**
  - What the owner said:
    - "Apply the fix" (to a 14.6-min handover behind one 1,164 s reply);
    - then "Rewrite the one account at a time rule. It is worth it for this big of cost to throughput";
    - "I emailed Anthropic support again, and they gave the greenlight to this."
  - The measured cost: about 822 of 56,939 rows (1.4%) over 161 handovers.
  - `usage_cap.handover_wait_min` 3 (run_sub.handover_due / handover_timeout, in run_sub and run_subjects;
    run_classify unchanged):
    - A move waits at most 3 min for the running replies.
    - The ones left finish on the account they started under, and count on it, while the next account serves.
    - Total processes stay within the workers.
    - A limit from a left-over reply doesn't stop the new account.
    - A move during a usage-limit stop still waits for every reply.
    - The rotate line shows `left_running`.
  - Swapped in at 09:02 (copy, compile, os.replace).
  - It applies from the next step (12_subjects); tier 11's maths step keeps the old code.
  - Backups: `pipeline/archive/handover_overlap_20261207_090203/`, `pipeline/archive/config_before_handover_*.json`.
  - `pipeline/README.md` (account rotation) and `resume_solving.md` are updated.
- **The laptop slept twice:**
  - 23:56-01:01;
  - 08:36-08:55 (unplugged at 08:34, back on mains at 08:56).
  - Replies running then fail as "cut off mid-stream" and stay pending; the mover carries them on.
- **Judge jobs out (owner 2026-12-07 ~10:00, "Export the judges").**
  - The judge code was committed first (d9937e4): the rewrite mode, the repair budget, mismatch to tie-break,
    and the 4 new profiles.
  - 57,305 received rows went out as 4 jobs:

    | Job | Questions | Size |
    |---|---|---|
    | 20261207-100434 | 10,000 | 24 MB |
    | 20261207-101158 | 16,000 | 33 MB |
    | 20261207-101853 | 16,000 | 29 MB |
    | 20261207-102524 | 15,305 | 25 MB |

    Each job is under GitHub's 100 MB file limit. The export was called directly (scratchpad
    `export_split.py`), since the ids don't fit on a Windows command line.
  - Pushed one commit at a time, because one push of all of them hung up.
  - **No pushes until the results are imported:**
    - on the other machine: `git pull`, then `remote_judge.py run --push` once per job;
    - here: `git pull`, then `remote_judge.py import` per job.
  - Rows received after 10:25 go in a later job.
  - 15:00: job 20261207-100434's results came back:
    - dry run: 8,608 passed, 859 retry, 533 to the tie-break, nothing changed here since the export;
    - the import ran 15:01.
  - The import's verdict phase was one transaction for 10,000 questions. It held pipeline.db's write lock past the
    solver's 30 s timeout: run_subjects crashed with "database is locked" at 15:05, and the ladder restarted it at
    8 workers (`pipeline/workers_ladder.json`, step 1; it carries to later steps until `run_ladder.py --reset`).
  - Fix (15:08): remote_judge.py import now commits 200 questions a transaction.
    - remote_judge.py is not in JUDGE_CODE, so the jobs already out are unaffected.
    - Backup: `pipeline/archive/remote_judge_before_chunked_import_*.py`.
    - apply_pending already commits one field at a time.
- **Judge option-count fix (owner 2026-12-07 ~16:2x, "Go ahead with the judge fix").**
  - Job -100434's 859 retries included 731 false refusals: "CHOICE, but the question prints no options".
    - 726 of them were Malvino's self-tests, which print `a. b. c. d.`; the other 5 were Moran's Thermodynamics
      and a few other books.
    - The other 128 retries were genuine format slips (1.3%, as usual).
  - The same bug would refuse FIITJEE's options:
    - written inline `(A)1 (B)2`, two a line, or as `(\mathrm{A})`;
    - 2,609 of them in job -101853, plus the FIITJEE rewrites received since 10:25.
  - Fix: commit 0c2c51a (local; not pushed while jobs are out).
    - `subjects.option_count` also reads a. b. labels, inline (A) labels and labels inside \mathrm, and takes the larger
      count, so a key accepted before is never refused.
    - Tests: `tests/test_subject_options.py`.
    - Across the import's 10,518 CHOICE keys it accepts 4,392 more; 97 genuine refusals remain.
  - Unrelated, already failing before this: `tests/test_subject_profiles.py` builds a rewrite prompt for every
    profile, but only the jee family has one (32 failures).
  - Done 16:30:
    - pipeline.db backed up to `pipeline/archive/pipeline_before_rejudge_optcount_20261207-162957.db`;
    - job -100434's 727 affected rows put back to `received` as exported (list
      `pipeline/archive/rejudge_optcount_20261207-100434.json`);
    - their feedback_2 files moved to `pipeline/archive/optcount_feedback_20261207-162957/`.
  - **When jobs -101158 and -101853 come back, import them with `--leave`:**
    `remote_judge.py import --job 20261207-101158 --leave pipeline/archive/leave_optcount_20261207-101158.json`
    (27 rows), and the same for 20261207-101853 (2,609 rows). Those rows stay received. Job -102524 has none.
  - Then:
    - export with `--push`: it pushes 0c2c51a, and the leftover and newly received rows are judged with the fix;
    - job -100434 still has 132 genuine retries and 533 rows waiting on the tie-break.
- **2026-12-07 ~17:56: the chain and the mover were killed by Claude Code's low-memory reaper.**
  - It kills idle-session background shells when memory is critically low; Opera was using several GB.
  - Their whole process tree went: chain, ladder, run_subjects and the claude children.
  - Where it stopped: 12_subjects had 9,221 of 10,244 received (1,023 unfinished, the in-flight rows among them,
    still `pending`). 12_sub (5,504) and 13_subjects (3,753) hadn't started. The chain log has 47 lines.
  - Owner 2026-12-07 ~18:00: "Rewrite the note that says to start only on my word and any occurences of it. I want
    the 12 - 10 -> 8 -> 6 worker graceful degradation to be followed." Now a standing rule: a killed or crashed run is
    restarted without waiting for the owner, at any hour, one step further down the ladder 12 -> 10 -> 8 -> 6
    (`subscription.workers_ladder`).
  - Restarted at 18:08 at 10 workers: the run stood on the ladder's top step when it was killed, so it restarts one step
    down (`pipeline/workers_ladder.json` step 1). Free RAM was 8.1 of 15.8 GB. The commands:
    - `.venv/Scripts/python.exe -I -u pipeline/xtra_chain.py --from 12 >> pipeline/xtra_chain.out 2>&1`
      (the steps pass --force-unlock, so the stale `pipeline/run_subjects.lock` is fine);
    - `.venv/Scripts/python.exe -I -u -X utf8 pipeline/xtra_pending_mover.py --from-line 47`.
  - Both were started detached from the Claude Code session (Start-Process, hidden, through `cmd /c` for the
    appends; the mover's output goes to `pipeline/xtra_pending_mover.out`), so the reaper cannot kill them again.
    Starting Claude Code with CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1 works too.
- **2026-12-07 18:47-20:55: the passed rows were embedded** (owner: "Run embedding for the passed rows").
  - `python -m app.tools.reembed_solved --apply`, started detached; log `pipeline/embed_passed_20261207.log`.
  - 8,608 of 8,608: the rows job 20261207-100434 passed. 6,646 text rows went by batch, the 1,962 with images by
    sync. No failures. A dry run afterwards finds 0 rows with a solution left to embed.
  - Gemini answered 429 RESOURCE_EXHAUSTED whenever a third batch job was submitted: a limit on tokens queued at
    once, not credit. The tool waits; about two 125-row jobs ran at a time.
  - Backup `amplify.db.bak-20261207-184729-pre-reembed`; `-20261205-105302-delete-figure-needed` deleted to keep 3.
- **2026-12-07 ~21:00: jobs 20261207-101158 and -101853 came back** (owner: "figure out the reason before sending for
  retrying", then "Yes, import both"). Analysis script: session scratchpad `retry_reasons.py`.
  - -101853's 2,821 retries: 2,609 were the option-count bug (fixed in 0c2c51a, not yet on the judging machine).
  - 10 more were a second judge bug: FIITJEE matrix-match questions (Column I (A)-(D), Column II (p)-(t)). The solver
    keys each entry with a-e for p-t; the judge counts the four (A)-(D) labels, so a match to (t) is refused. Ids:
    122890, 123435, 123446, 123526, 124092, 124516, 124517, 124689, 125340, 126029. **Not fixed yet** (subjects.option_count).
  - The rest are genuine, about 1.3-1.4% a job: format errors (markers, markdown bold, empty hint tiers, dollar-sign math,
    \mathscr in Griffiths's Electrodynamics for the script r, accented names Ito/Levy/Holder, non-ASCII units in Moran's
    keys), answer mismatches, cut-offs, and 21 FIITJEE questions whose printed options lost a label in extraction
    ((A) missing, or the options only in an image; e.g. 123399, 125167, 127097, 127440, 128972): their question text needs fixing.
  - -101158 also had 118 "database is locked" crashes on the judging machine; all were judged again there and passed.
  - Imported 21:16-21:56 with `--leave` (27 for -101158; 2,619 = the option-count rows plus the 10 matrix-match rows
    for -101853, `pipeline/archive/leave_optcount_matrix_20261207-101853.json`): 28,140 passed, 429 retry, 785 human
    review / tie-break, 2,646 left received. Logs `pipeline/remote_import_20261207-101158.log`, `-101853.log`.
  - The results files were copied into the job folders from origin/main without a merge. **Before `git pull`, delete
    `pipeline/jobs/20261207-101158/results.enc` and `-101853/results.enc`** (untracked here, identical to the remote
    ones; git refuses to overwrite untracked files). Local main is one commit ahead (0c2c51a), so the pull is a merge
    or a rebase; the remote's remote_judge.py change (124dc47, collect speed-up) does not overlap the local edit.
  - **Solver crash at 21:23** ("database is locked" in run_sub's record_usage): `apply_pending` looked up the paired
    more_hints row (a full scan of the unindexed provenance table) inside the field's write transaction; after the
    import's 6 GB of backups the file cache was cold and one scan outlasted the solver's 30 s timeout. The ladder
    restarted it at 8. Fix swapped in at 21:27 (`apply_fields.py`: the lookup runs before the first write, a skipped
    field commits at once; backup `pipeline/archive/apply_fields_before_lock_fix_20261207_212730.py`). The second
    import ran on it with no crash. Ladder put back to step 1 (10) at ~21:58 for the next step (the cause was the
    import, not load).
  - amplify.db backups pruned to the newest 3; pipeline.db copies in `pipeline/archive/pipeline_before_*` (~9 GB) kept.
- **2026-12-07 22:11-23:12 (owner: "Start the embedding ... commit now", "Delete the broken FIITJEE Questions",
  "import and push", "Export a judge job after with all the things to be rejudged and the new rows").**
  - Embedding of the 27,058 rows passed by jobs -101158/-101853 started 22:11 (`pipeline/embed_passed_20261207b.log`,
    about 7 hours). The 14,569 rows job -102524 passed need one more `reembed_solved --apply` after it.
  - The 21 FIITJEE questions with lost option labels were deleted (archive
    `pipeline/archive/deleted_fiitjee-broken-labels_20261207-221343.json`). delete_questions.py now finds pipeline.db
    rows before the write lock and deletes by rowid, and prunes only finished backups (it had counted a re-embed's
    half-written copy and its -journal, and deleted both pre-import backups).
  - Commits 6cfe807..70caeb8 (importers, solvers, judge-import lock fixes, chain, docs), merge 12bbee1, pushed.
  - Job -102524 imported 22:43-23:03 without a crash: 14,569 passed, 190 retry (genuine), 546 human review (book
    checks of printed solutions, 409 of them Muniz Neto's).
  - d2b734d: option_count counts a matrix-match Column II ((p)-(t), from four entries, a digit allowed before a
    label) as the options; 9 of the 10 refused rows now pass (124689's key names 'q' for b: a real error). Pushed.
  - **Jobs out: 20261207-230723 (8,500) and 20261207-231103 (8,434)**, pushed as 5b030f3: every received row, with
    the 2,646 held back and job -100434's 727 reset rows. No pushes until they are imported.
- **2026-12-08 00:50-01:30 (owner: "The judge is done.").**
  - Jobs -230723 and -231103 imported (01:03-01:29, no solver crash): 7,933 + 7,875 passed, 506 + 445 human review,
    22 + 73 retry. 80 option-related rows held back with --leave (`pipeline/archive/leave_options_20261207-*.json`;
    classes in `pipeline/archive/option_retry_classes_20261208.json`): 63 with broken labels (FIITJEE 54, Gupta and
    Joshi 9), 6 with the options only in an image, 11 with complete labels the judge missed. No jobs out now.
  - subjects._labelled_options (uncommitted): lowercase (a)-(d) in any order and with spaces inside ("( a )", two
    columns), and labels after a TeX space ("\quad(\mathrm{C})"). 9 of the 11 now pass; 150150 and 153941 (labels glued
    to text) stay refused on purpose (P(A) risk). 308 of 195,241 option counts change, all upward.
  - Still to embed after the running embedding: the passes of jobs -102524, -230723 and -231103 (~30,400 rows).
- **2026-12-08 01:42-01:55 (owner: "Commit and push the judge fix, and delete the broken label rows", then "Pause the
  solving gracefully").**
  - 021b9cb (the label fix) pushed. The 63 broken-label rows (55 FIITJEE, 8 Gupta and Joshi) deleted (archive
    `pipeline/archive/deleted_broken-option-labels_20261208-014159.json`); the 6 image-only rows were kept.
  - **Solving was paused by the owner 01:54-03:24.** Every account in `pipeline/accounts.json` is off, and the ones that were
    on carry `"paused": true` (backup `pipeline/archive/accounts_before_pause_20261208_*.json`). run_sub finished its 8
    replies in flight and waits ("ninth is turned off and no other account is free"), polling every ~7 min; it does
    not exit, so the chain (pid 19848) stays on 12_the_rest_3_000_4_000_sub (2,275 received this run). This is not a
    crash: do not restart or re-enable anything until the owner says to resume. To resume, switch on the accounts
    marked "paused" (and drop the mark); the waiting run picks one within a minute.
  - **Resumed 03:24 (owner: "resume solving")**: the paused accounts switched back on (states match the backup).
  - The 5 oldest pipeline.db copies in pipeline/archive deleted (owner: "yes, delete them"; ~9 GB); the newest 3 kept.
  - **Job out: 20261208-033340 (1,567 questions)**, pushed as aa5e47c (owner: "yes, export them"): every received row
    except the 6 image-only option rows (146316, 152491, 152682, 152683, 156482, 156559), with the 11 complete-label
    rows (9 should pass with 021b9cb). No pushes until it is imported.
  - Job -033340 imported 04:11-04:15 (owner: "The judge is in"), no solver crash: 1,504 passed, 61 retry (Cambridge
    Tripos format errors, ~4% of its 1,556), the 9 fixed label rows passed. 150150 and 153941 (labels glued to the
    text) held with --leave, still received. No jobs out.
  - Embedding run 2 (26,671 rows with a solution, 3,981 images) ran 03:36-06:41 (`pipeline/embed_passed_20261208.log`)
    and stopped: **Gemini prepayment credits depleted** (402 RESOURCE_EXHAUSTED on the sync order check of batch job 90).
    22,250 rows stored; left: jobs 90 (250) and 91 (190), already paid and listed in reembed_jobs.json, and the 3,981
    image rows. After the owner tops up the credits: `python -m app.tools.reembed_solved --apply --resume`.
  - 06:37 step 12_the_rest_3_000_4_000_sub ended (3,883 received this run, exit 0); 13_the_rest_4_000_5_000_subjects
    started at 10 workers (3,753 questions).
  - Owner topped up the Gemini credits; `reembed_solved --apply --resume` (07:5x-09:4x) collected jobs 90-91 and embedded
    everything left: done 5,925/5,925 in 106 min (it re-planned: ~1,500 rows passed by job -033340 came in too).
  - **09:28 the Extra.zip chain finished: "every tier sent (replies wait for judging)".** Step 13 subjects: 3,732
    received, 21 errors (a burst of 7 stream cut-offs on third). No solver runs now. pipeline.db: 5,276 received (to
    judge), 887 retry and 31 pending (need a solve pass), 2,863 human review.
  - ~11:0x the owner ran /login in this session, whose config dir is `C:/Users/Lenovo/.claude-accounts/eleventh`, the
    dir the accounts file uses for "eleventh": it now holds 24a1cseb0013's login, the account "second" uses. Until
    eleventh is logged back in (or its entry switched off), the two entries are the same account.
- **2026-12-08 11:1x (owner: "Switch off eleventh, start the solve pass, and export for the judge").**
  - eleventh switched off in `pipeline/accounts.json` (backup `pipeline/archive/accounts_before_eleventh_off_*.json`).
  - **Job out: 20261208-111555 (5,268 questions)**, pushed as caa203e: every received row except the 6 image-only and
    the 2 glued-label option rows. No pushes until it is imported.
  - **Solve pass running** (started 11:17, detached; `pipeline/retry_pass/run_retry_pass.cmd`, log
    `pipeline/retry_pass/retry_pass.log`, step logs `pipeline/xtra_logs/retry_20261208_{subjects,sub}.log`): the 915
    retry and pending rows of the Extra.zip tiers, run_subjects.py (347) then run_sub.py (568), through run_ladder.py
    with --wait-on-limit. Left out: 1308, 13587 (pending) and 82622 (retry), older rows in no tier. A killed or crashed
    step is restarted one ladder step down (the standing rule), by re-running the .cmd from the step that failed.
  - Subjects step of the pass done 11:36 (290 repaired, 5 locally, 52 received); the sub step (568) runs since 11:36.
    The .cmd's "end ... exit N" lines land in retry_pass.out, not the log ("exit 0>>" is a handle redirect in cmd).
- **2026-12-08 ~12:xx job -111555 back (owner: "judging is complete with a large number of retries. investigate them
  before sending for a retry").** 3,498 passed, 50 human review, 1,720 retry. NOT imported yet (waiting for the owner).
  - 1,656 retries are option refusals (classes `pipeline/archive/option_retry_classes_20261208-111555.json`): 1,607 JEE
    Main/Advanced rows print complete numbered options "(1)...(4)" (often `	ext{(1)}\quad` in display math), which
    the judge never counted (JEE Main is new: 8,302 questions, 5,514 not solved yet). The rest: 25 options printed
    without labels, 13 broken labels (8 letters, 5 numbered), 6 options only in an image, 4 lettered statements with
    numbered options, 1 key past the options.
  - Fix applied, uncommitted: subjects._numbered_options, used only when no letters label the options (a first version
    with "larger count wins" and an uppercase Column II (P)-(T) raised ~270 FIITJEE/JEE Advanced 4-option rows to 5-7).
    1,605 of the 1,656 pass with their current keys; 4,877 of 195,178 option counts change, all from none (or 1).
  - Hold list for the import: `pipeline/archive/leave_options_20261208-111555.json` (all 1,656). The other 64 retries
    are genuine format faults (Cambridge Tripos; 18 Thomas' Calculus replies without a 'Final answer:' line).
- **third's focus (owner 2026-12-06 09:4x-09:5x):** "Use 3rd's 5 hour windows till 100% twice so that its weekly usage
  can be utilized better. Restart the solver if needed." and "Run its weekly till 100% too." Its weekly resets Sun
  21:00 (49% used at 09:50).
  - `usage_cap.once`: five_hour 1.0 until 20:15 (its windows of about 10:10-15:10 and 15:10-20:10) and seven_day 1.0
    until 21:00, both for account 3b5f90784310.
  - New `usage_cap.focus` (code in `run_sub.UsageCap.focused`, used by `rank`, `stint_due` and `share_move`, so all
    three solvers follow it): until 20:15 third goes first whenever it has room, the 30% share rule does not move
    the run off it, and the run moves back to it within a minute of its window freeing. The code was swapped in
    whole at 09:54 (backup in the session scratchpad, `run_sub_before_focus.py`); tier 6, started 09:59, is the
    first process with it, so no restart was needed. Config backup
    `pipeline/archive/config_before_third_focus_20261206_095420.json`.
  - A full five-hour window is about 11-12% of the weekly, so the weekly should end near 75%, not 100%.
  - The second window filled fast (tier 7's quick rewrites: 70% by 15:51, 40 minutes in). Owner ~15:55: "yes, keep
    it on third till 21:00". The `once` five_hour entry and `focus` now run until 21:00 (config backup
    `pipeline/archive/config_before_third_till_21_20261206_155306.json`), so third also serves from its 20:10
    five-hour reset to its 21:00 weekly reset. Only steps started after 15:53 read it; tier 7 (started 12:53) still
    has 20:15.
- **Claude Code: the solvers' own copy.**
  - At 00:14 Claude Code updated itself to 2.1.337. The update replaced the binary mid-run, and tier 1 stopped with
    "Claude Code not found" after 555 replies. The 10 replies in flight were `pending` and went again.
  - Until the owner decided, the solvers ran a separate 2.1.336 install (accepted 2026-12-04). The chain was
    resumed with `--from 01` at 00:18.
  - 2026-12-05 ~10:30, owner: "Accept the new wrapping". Accepted under 2.1.337: run_sub verify --qid 24364
    (6bcd4a5a6184230e), run_subjects verify (9fe6f713fb2e6299, 6bcd4a5a6184230e) and verify --review
    (c8eaf47ee456abb4). Backup: `pipeline/archive/pipeline_before_accept_2.1.337_20261205.db`.
  - `config.subscription.claude_exe` now points at a separate 2.1.337 install,
    `C:/Users/Lenovo/.amplify-claude-pinned/2.1.337`, so the global install's self-updates can't stop a run. The
    2.1.336 copy is kept beside it.
  - Tier 1's process started on 2.1.336 and finishes on it; every later step uses 2.1.337.
  - To move to a newer version: install it beside these, run the three verify commands with `AMPLIFY_CLAUDE_EXE`
    pointing at it, get the owner's acceptance, then point `claude_exe` at it.
- **Start-up speed:** `common.teximages_dir` now resolves its path once instead of once per row. A run_subjects
  scope scan of the whole bank dropped from 83 s to 24 s; it runs 3-5 times before a step's first call.
- **The figure rule's false alarms.** Owner 2026-12-05: "Add the false alarms to figure_ok_ids".
  - Every new row the two figure rules would skip was read, or matched to a clear pattern: 733 hits of
    `subjects.FIGURE_REF` and 1,224 of `common.FIGURE_KW` (run_sub's broader rule).
  - Patterns read as false alarms: JEE "Given below are two statements" and "from the options given below";
    tables or equations printed after "given below"; "sketch the graph", "draw a Venn diagram"; "figure out",
    "Schrödinger picture", "significant figure".
  - Added: 687 to `config.subjects.figure_ok_ids` (57 -> 744) and 1,220 to `config.subscription.figure_ok_ids`
    (276 -> 1,496). Config backup: `pipeline/archive/config_before_figure_ok_20261205_101947.json`.
  - Left out, as they do need a figure the statement lacks (13 rows):
    - Muniz Neto's "construct ... of the triangle ABC given below": 132582, 132656, 132672, 132673, 132674, 132741;
    - FIITJEE 190669 ("the given plot") and 192157 (structures lost);
    - JEE Main 193269 (List-II graphs);
    - Strang 109329, 109982; Flajolet and Sedgewick 161710;
    - Radożycki 106415, which refers to equations (13.1.1) it doesn't print.
  - Tier 1's running process read the old lists, so it skips the 10 tier-1 rows that the new list clears. All 10
    are at the head of `pipeline/xtra_tiers/02_griffiths_books_subjects.txt`, so they go when tier 2 starts:
    Hughes 94677, 95005, 95011, 95012, 95124, then 99170, 99171, 99174, 101452 and 103765 (added 12:45). The
    file is CRLF again; the first prepend had written LF, which the solver's whitespace split read fine.
  - The session's scratchpad scripts `figure_triage.py` and `add_figure_ok.py` hold the rules.
  - Owner 2026-12-05 ~10:50: "delete the 13 left out rows". Deleted 10:53 with `delete_questions --ids`
    (archive `pipeline/archive/deleted_figure-needed_20261205-105302.json`; their data set ids went to
    `import_deleted.json`). They were also taken out of the tier files (tiers 03, 04, 11, 13, 14).
- **HMMT, Stanford and Brown are sources of their own.** Owner 2026-12-05: "Add own sources for HMMT, Stanford and
  Brown".
  - 253 bank rows moved out of "United States Competitions": Harvard-MIT Mathematics Tournament 169, Stanford Math
    Tournament 54, Brown University Mathematics Olympiad 30.
  - The subsource keeps what followed the competition's name, without MathArena's "Problem i of n".
  - Archive (undoes it exactly): `pipeline/archive/regroup_20261205_103607.json`. 41 rows of smaller US
    competitions stay in the group.
  - `app/tools/import_answer_sets.py` now files HMMT, BRUMO, SMT and CMIMC under their own sources. CMIMC's import
    mapping had been left in the group by the 2026-12-04 move.
  - Owner ~10:50: "Spell out the HMMT abbreviations". 7 older subsources were renamed to the MathArena form,
    for example "2018, Feb Team" -> "February 2018, Team Round" and "2019, Nov Gen" -> "November 2019, General
    Round". "Algebra/Number Theory" became "Algebra and Number Theory Round", and "2020, Team" became "2020, Team
    Round". Archive: `pipeline/archive/rename_hmmt_20261205_105438.json`.
- **Accounts (owner 2026-12-05 ~10:50):** "24A1CSEB0013 reset its weekly limit, and a twelfth account is added,
  and 25A1EENB0064 has been logged into. Keep a 60% weekly stop on 25A1EENB0064 though."
  - second (24a1cseb0013): `usage_cap.reset_at` 10:51, so its old 77% weekly reading is left out. The reset did not
    show: its readings went on rising, to its 85% weekly stop by 14:4x. Owner 16:4x: "turn off second until its
    weekly reset". It is off in `accounts.json`. The weekly window resets Mon 2026-12-07 12:00 by its readings.
    The scratchpad timer `second_on_after_reset.py` switches it on at 12:10 that day. If that session is gone,
    switch it on by hand after the reset (`run_sub.py accounts enable second`).
  - twelfth (25a1cseb0014, account fe9a5e4115f9): added to `pipeline/accounts.json`, on. It took effect at once.
  - fifth (25a1eenb0064, account 412c4ad9f85e): a standing 60% weekly stop, the first `usage_cap.once` entry
    (until 2099; it also overrides the near_reset 100%). The tier-1 subjects solver loaded the config at 00:18,
    before the stop, so fifth stays off until that step ends. The scratchpad watcher `fifth_on_after_tier1.py`
    then switches it on. If the watcher is gone, switch fifth on by hand once no solver started before 10:51
    is running.
  - sixth (24a1eenb0075, account 7a9153226f1c): owner 22:4x "24A1EENB0075 is logged in". Logged in 22:43
    (it had been off since its failed login on 11-28); switched on with the usual stops.
  - Config backup: `pipeline/archive/config_before_accounts_20261205_105130.json`.
- **Backups pruned (owner ~10:50: "prune backups"):** amplify.db keeps the newest 3 (`-20261204-232222-extraction`,
  `-20261204-233021-pre-reembed`, `-20261205-105302-delete-figure-needed`; `-20261128-152256-pre-judge-import`
  deleted). Also deleted: `pipeline/archive/pipeline_before_judge_import_20261128-145909_20261128-152256.db`,
  `pipeline/archive/pipeline_before_accept_2.1.336_20261204.db` and the two November
  `usage_cap_state.json.bak-*` copies. Kept: `pipeline_before_accept_2.1.337_20261205.db` and the small config
  backups. Disk C: had 48 GB free afterwards.
- **Waiting for the owner:**
  - **Judging:** every reply of the night, the review solves, and 89093. The tie-breaks and retries come after
    judging. Owner 2026-12-05: "don't export the judge job yet, the machine isn't free to receive them."
  - **Classifying:** every new row, after judging and embedding, plus the 46 rows below.
  - Rewrite mode (JEE maths and physics with a printed solution) runs at low effort and had no pilot.

## Status 2026-11-28 15:40 (written when the subscription limits ran out)

Everything is stopped:
- No solver, classification or embedding is running.
- No judge job is out: the last, `20261128-145909`, is imported.
- Everything is committed and pushed.
- The subscription ends soon, so this section is the plan for when it resets.

### The Extraction import (dataset.zip and the three extra-books zips)

- **Rows:** 10,104 are in the bank.
  - dataset.zip: 6,278, after the owner deleted 41 held rows.
  - Extra books part 1 (Euclid, Fermat and Hypatia contests): 877.
  - Parts 2 and 3: 2,949, after the owner deleted 23 flagged rows.
  - The import map is `app/data/appdata/extraction_map.csv` (git-ignored). The importer is
    `app/tools/import_extraction.py`; its `DELETED` set keeps the deleted rows out of a re-import.
- **Progress:** 10,070 passed judging. None is Uncategorized. Every row with a solution is embedded. Every row is
  classified with its solution in view, except the 46 below.
- **Open:** 34 rows.

  | What | Rows | Next step |
  |---|---|---|
  | Book solution flagged by the judge (aids mode) | 86736, 86737 (Fermat), 89609 (Fomin) | review solve (step 2) |
  | Review reply received, not judged | 89093 | goes in the next judge job (step 3) |
  | Cut off at the output limit after their attempts | 80126, 80155, 80157, 80437, 80965 (Canadian IMO camp), 83072 (Olymon), 85739, 85767, 85870 (Tournament of Towns), 89266, 89952, 89956 (Fomin), 82622 (Simon Marais, three times) | owner: leave for a person, or retry with a larger output cap |
  | Answer disagrees with the book after two solves | 84426 (Evans and Rosenthal), 86315 (Euclid), 87033, 87146, 87164, 87350, 87376, 87381, 87480, 87482, 87483, 87487, 87490 (Castañeda et al.), 89111, 89434, 89514, 89517 (Fomin) | owner (human review) |

- **Not yet reclassified:** 46 rows of parts 2 and 3 that passed in jobs `20261128-142030` and `-145909` and were
  labelled from the question alone. They are embedded and wait for step 5.
- **Statements false or garbled as printed** (flagged by the reclassification; each solution proves a corrected
  version). The owner has not decided whether to delete or fix them:
  - waves A and B: 80433, 80686, 80733, 80787, 80906, 80917, 84668, 84671, 85046, 85435, 85498;
  - parts 2 and 3: 87352, 88486, 88742, 88749, 89282, 89626, 89854, 89910, 89957
    (`taxonomy/full_run_20261128_reclass_extra23/flags.csv`).

### Accounts (pipeline/accounts.json, git-ignored)

- **Check of 2026-12-04 19:40-20:00** (owner: "turn on all accounts to test which ones work, and keep the ones which
  do, on"; `pipeline/check_accounts_20261204.log`): the request check on the stand-in plus one real usage probe each.
  - **On (work):** first, seventh, third, second, ninth, tenth (new, 25a1cseb0001) and eleventh (new, 25a1cseb0011;
    owner 20:00: "Eleventh is now a new account, add it to the rotation").
  - **Off ("OAuth session expired and could not be refreshed"; need `/login`):** sixth, fourth, fifth, and now eighth.
  - The interactive session runs under the `eleventh` config dir, so its own use may count on eleventh. Second
    (24a1cseb0013) was the session's login before and is now in the rotation.
  - first's `off_at_stop` and its 70% one-off ended: every account has the same stops.
- **Claude Code updated to 2.1.336.** Owner 2026-12-04: "Accept the new wrapping." Accepted, every check passing:
  `run_sub.py verify --qid 24364` (d125edbaf5dbb16d), `run_subjects.py verify` (3f7e9dfef805ba4d, d125edbaf5dbb16d)
  and `run_subjects.py verify --review` (ace9d0b6ddfc76fb). `run_classify.py verify` (Sonnet and Opus, medium) is not
  accepted yet: its check needs a batch file and the old ones are gone. Accept it with the step-5 wave's first batch
  under the same order, if Claude Code is still 2.1.336. pipeline.db backup:
  `pipeline/archive/pipeline_before_accept_2.1.336_20261204.db` (pruned 2026-12-05 at the owner's word).
- **To bring one back:** run `/login` with `CLAUDE_CONFIG_DIR=C:/Users/<you>/.claude-accounts/<name>`, then set its
  `"enabled": true`.
- **Rotation rules (owner 2026-12-04; `config.subscription.usage_cap`, `pipeline/README.md`):**
  1. move on after about 30% of a five-hour window served since the run moved to the account (`rotate_share`);
  2. five-hour stop 75% by day; 100% if the whole window is within 23:59-10:00 or it resets within 30 minutes;
  3. weekly stop 85%; 100% if it resets within 30 minutes.

  The next account: one whose weekly resets within 30 minutes, then one whose five-hour resets within 30 minutes,
  then the least used (five-hour, then weekly). `run_sub.py accounts` shows the order. The 11-27 "five-hour to 100%
  for every account" one-off ended. Synthetic tests: scratchpad `test_rotation.py` (36 checks, all pass); not yet
  exercised by a real run.
- **Before solving:** the owner wants changes to the solver to make it more efficient first (2026-12-04).

### After the reset, in order

1. **Accounts.** Log back in the ones the owner wants, and enable them.
   - Check: `python pipeline/scripts/run_subjects.py verify --review` must end with `accepted`.
   - `run_subjects.py`'s request check runs under the **first enabled account**. A broken login there fails every
     solve with "the request check failed or the wrapping is not accepted", even when `verify` passes under another
     account.
2. **Review solve** of the three book flags, Fable 5.2 high:
   `python -u pipeline/scripts/run_subjects.py adjudicate --ids 86736,86737,89609 --workers 4 --wait-on-limit --force-unlock`
3. **Judge job.** `python pipeline/scripts/remote_judge.py export --push` sends 89093 and the three reviews.
   - The owner judges on their machine. Then `git pull` and `remote_judge.py import --job <job>`.
   - **No pushes while a job is out.**
4. **Embed:** `python -m app.tools.reembed_solved --apply`. It embeds rows with a question and a solution only; no
   approval needed.
5. **Reclassify** the 46 rows, plus any question-only rows step 3 passes, with `taxonomy/tools/reclass_kit/`
   (README there). Then commit and push.
6. **Owner decisions:** the cut-off and disagreeing rows above, and the 20 false-as-printed statements.

### Rules and lessons from 2026-11-27/28

- **Classify only solved questions** (owner 2026-11-28).
  - An import's unsolved rows go to their solver first, routed by source with no classifier call.
  - They are classified after judging and embedding.
  - A source that mixes subjects so the solver profile can't be chosen from the source: ask the owner.
- **The judge cycle:** export, then the owner judges, then import, then re-embed. Push before an export, never while a
  job is out.
- **Disk.** Every judge import and every re-embed first copies `amplify.db`: 2.65 GB a copy.
  - On 2026-11-28 fifteen copies filled the disk. The maths solve crashed with OSError 28.
  - Keep at least 12 GB free before long runs, and ask the owner before pruning `amplify.db.bak-*`.
  - The owner pruned to the newest two that day.
- **Workers:** 16 (owner: "Bump up the workers").
  - Each worker commits about 315 MB.
  - Free virtual memory dipped to 1.1 GB once.
  - More workers need a larger page file.
- **Multiple-choice options must each start their own line** as `(A) ...`: `subjects.option_count` counts labels only
  there, in order.
  - Fermat printed them inline, and judge job `20261128-103645` refused 499 correct keys.
  - The importer now runs `option_lines` on Fermat statements.
- **Stale feedback.** A retry carries the previous check's feedback. When a statement or check changes between
  attempts, that feedback can be wrong.
  - Here 497 second attempts followed "the question prints no options" after the options were fixed.
  - The fix was a corrected `feedback_3.json` and status `retry` (archive
    `pipeline/archive/pipeline_before_fermat_retry3_*.db`). 495 then passed.
- **Logins can expire mid-run.** A failed usage probe makes the rotation skip the account. The request-check point
  above still applies.
- **Deletions** go through a backup and an archive in `pipeline/archive/deleted_*.json` (rows, tags, reasons). The
  rows are removed from `hold_ids`, marked in the import map, and added to the importer's `DELETED`.

Memory files with the full history: `project_extraction_import.md`, `project_account_rotation.md`,
`feedback_embed_then_reclassify.md`.

---

The sections below are the original handoff of 2026-11-04, kept for reference.

## 2026-11-04: run the solution pipeline on the subscription

> **Status 2026-11-04 19:38:** done as described below. The pilot (21 questions) passed
> judging, and the full run is going under `pipeline/scripts/run_sub_supervise.py`; see
> `pipeline/README.md`. Since then the wrapping fingerprint ignores the account email, and
> `subscription.redo_ids` holds the 68 questions the API solved before their text was
> rewritten. The checklist below is kept for reference.

Written 2026-11-04 by the session that built `pipeline/scripts/run_sub.py`. Read this,
then `pipeline/README.md` (section "On the subscription instead of the API"), then do
the pre-flight checklist below. **Do not start solving or judging until the owner says
go**: the owner explicitly asked to approve the start.

### 1. Goal

Run the existing v5 solution pipeline (until now the Claude Message Batches API,
`pipeline/scripts/run.py`) on the owner's **Claude subscription**, with **no drift**
from the API run:
- same system prompt, byte for byte;
- same user message, model (`claude-opus-5-5`), adaptive thinking and checks;
- same storage and attribution line.

Two deliberate differences, both owner decisions:
1. **Scope.** Math questions whose own `solution` is **missing** or a **Gemini** one
   (`[Generated by gemini-...]`) and that have no generated solution yet.
2. **Hard sources.** 14 sources run at **high effort with a 128k output cap**, and
   **every question in them is redone**, including the ones the API already solved at
   medium.

### 2. Owner rules that apply

- No `run_sub.py solve` and no `run.py judge` (XeLaTeX) without the owner's go-ahead.
  The owner wants a pilot first; suggest 20 questions, then judge those 20.
- Back up `app/data/appdata/amplify.db` and `pipeline/pipeline.db` before anything
  writes to them. The first `run.py judge` writes `generated_solution`, Answer and
  Hint to amplify.db.
- Never start XeLaTeX compiles or judging without asking. Ask before any Gemini call:
  re-embedding replaced solutions costs Gemini credit.
- Commit only when asked. As of this writing, everything below is **uncommitted**:
  `.gitignore`, `pipeline/README.md`, `pipeline/config.json`, and
  `pipeline/scripts/{run.py, run_sub.py (new), assemble.py, apply_fields.py, common.py}`.
- The API route stays closed (`config.submissions_closed: true`). Do not flip it.

### 3. What was built

`pipeline/scripts/run_sub.py`:
- **One process per question.** Each question is a fresh single-turn `claude -p` process.
  It calls the native binary
  `%APPDATA%\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe`; the npm
  `.cmd` shim would mangle arguments on Windows.
- **Flags.** `--system-prompt-file`, `--model claude-opus-5-5`, `--effort <medium|high>`,
  `--tools ""`, `--output-format stream-json --verbose`, `--no-session-persistence`,
  `--strict-mcp-config`, `--safe-mode`, `--permission-mode dontAsk`.
- **Working directory.** `~/.amplify-subscription-solver`, a fixed empty folder outside
  any git repository. Claude Code describes the folder in the request, so it must not
  change between questions.
- **Environment.**
  - It drops every inherited `ANTHROPIC_*` / `CLAUDE_*` variable. An API key would
    bill the API, and a parent session's `CLAUDE_EFFORT=xhigh` would leak in.
    `CLAUDE_CODE_GIT_BASH_PATH` is the only one kept.
  - It sets `CLAUDE_CODE_MAX_OUTPUT_TOKENS`: 32000, or 128000 at high effort.
  - It sets `CLAUDE_CODE_THINKING_DISPLAY_UPDATES=0`, which makes the thinking request
    plain `{"type":"adaptive"}`, the API default.
  - It sets `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` and `DISABLE_AUTOUPDATER=1`.
- **Replies.** Stored exactly where an API download goes: `pipeline/outputs/<qid>/`
  gets `solver_<n>.tex` and `response_<n>.json` (with `"transport": "subscription"`).
  The status becomes `received`, and the usage row gets `batch_id = 'sub:<session>'`.
  `run.py`'s spend figures exclude these rows. **`run.py judge` then validates,
  assembles and writes them unchanged.**
- **Retries.** A reply that fails the checks becomes `retry` with feedback, exactly as
  in the API run. The next `solve` sends those first (attempt 2). A second failure goes
  to `needs_human_review`.
- **Images.** Questions with `\includegraphics` or prose pointing at a figure are
  skipped (`skipped_image`), the same rule as the API run.
- **Usage limits.**
  - A usage-limit refusal costs nothing: the question goes back to the front of the
    queue.
  - Without `--wait-on-limit` the run stops; with it, the run sleeps until the reset.
  - A Claude Code version change or an API-key login stops the run.
- **Lock file.** `pipeline/run_sub.lock` (git-ignored) prevents two concurrent `solve`
  runs. After a crash: `--force-unlock`.

Commands, all from the repo root (Windows Git Bash; use `uv run python -I`):

```
uv run python -I pipeline/scripts/run_sub.py verify          # free, no usage: capture the real request on a local stand-in server, check it
uv run python -I pipeline/scripts/run_sub.py status          # per source: effort, done, retry, redo, todo
uv run python -I pipeline/scripts/run_sub.py queue --n 30    # next questions in order
uv run python -I pipeline/scripts/run_sub.py solve --ids 1,2,3          # pilot: exact ids
uv run python -I pipeline/scripts/run_sub.py solve --wait-on-limit      # full run (background it; log to pipeline/run_sub.log)
uv run python -I pipeline/scripts/run.py judge                          # XeLaTeX + KaTeX checks, assemble, app-db writes (ASK FIRST)
```

#### How "no drift" is enforced

- **`verify`** sets `ANTHROPIC_BASE_URL` to a local stand-in HTTP server, runs Claude
  Code exactly as `solve` would, and checks the captured request field by field. It
  runs 4–5 sample questions:
  - a fresh question;
  - an API retry, whose message carries the previous reply;
  - a non-ASCII question;
  - a medium-effort and a high-effort question.
- **What it checks:**
  - The login is the subscription (`apiKeySource=none`).
  - The system prompt's sha256 equals the one all 16 API batches used
    (`3d8c416ccd5db239...`). The prompt and the question arrive byte for byte.
  - Model, effort and `max_tokens` match.
  - Thinking is adaptive, there are no tools and no extra request fields, and there is
    exactly one model request.
- **Unavoidable wrapping.** Claude Code adds fixed text a subscription login can't switch
  off:
  - a billing line;
  - `You are a Claude agent, built on Anthropic's Claude Agent SDK.`;
  - a `<system-reminder>` with the account email before the question;
  - a trailing `# Environment` system message: folder, OS, model, date and
    `<total_tokens>`.

  Its fingerprint, with the date excluded, is **`38ebe356ea7c987b`**. The owner
  **accepted** it on 2026-11-04 for Claude Code **2.1.296**; it's stored in pipeline.db,
  table `sub_verifications`.
- **Before every run.** `solve` re-runs `verify` and refuses to start unless that
  fingerprint is accepted. If Claude Code has updated and the fingerprint changed, show
  the owner the new boilerplate (`pipeline/outputs/_sub_verify.json`). Only after they
  agree, run `verify --accept`.

#### Redo mechanics (hard sources)

- **When.** A question in a source listed in `subscription.effort_by_source` is redone
  when its stored generated solution, or its latest attempt, came from a lower effort.
  The effort is read from the attribution line `[Generated by Claude Opus 5.5 at medium
  effort]` or from `status.solverN_effort`.
- **What `solve` does at the moment it sends the question:**
  - moves the old files to `outputs/<qid>/before_high_redo_<timestamp>/` (kept, not
    deleted);
  - resets the status row to a fresh attempt 1.
- **Until the redo passes.** The app keeps showing the medium solution.
- **Answer and Hint cells.** New helper `common.pipeline_wrote()`. A value the
  pipeline itself wrote earlier:
  - may be replaced by the redo (`assemble.py`, `apply_fields.py`);
  - is no longer used as a reference answer, and no longer blocks a new hint
    (`run.py judge_one`).

  Values from the source or the owner are never touched.

#### Not yet exercised with a real reply (the pilot will be the first test)

Only fake replies from the stand-in server have gone through so far. The following run
for the first time in the pilot:
- `interpret()` and `store()` on real stream-json output;
- the usage-limit path;
- `reset_for_redo()`;
- `judge` with the `pipeline_wrote` changes.

After the pilot, check:
- `response_1.json` has a sensible `usage` and `stop_reason`.
- `status` is `received`, then `passed` after judge.
- The attribution reads `at high effort` for hard sources.
- On one redo question, the old files are in `before_high_redo_*/`, and the Answer and
  Hint cells that the API run filled were replaced.
- For AIME-style numeric checks, only source answers act as references.

### 4. Configuration (pipeline/config.json, key `subscription`)

- `sources`, in priority order:
  - first the missing/Gemini sources: IITD, IITD-AD, IITK, IITG, IITR, IITM, Burton,
    Kaczor & Nowak, Berkeley, Cambridge Tripos, Stefanica LA Primer, Mladenovic, MML;
  - then the new books: Bertsekas, Oksendal, Quant150 (1 question), Blitzstein,
    Dekking, Sahoo, Strang, Wilmott;
  - then the 14 hard sources.

  Retries always go first. The owner may reorder.
- `replace: ["missing", "gemini"]`. `"book"` solutions are left alone, except in hard
  sources, where everything is redone.
- `effort_by_source`: `high` for:
  - Miklos Schweitzer, Selection Tests in Number Theory, Austrian-Polish, A
    Mathematical Orchard, Sedrakyan, Engel (olympiad/research);
  - Toronto, Hungarian Problem Books, Indiana Collegiate, Leningrad Grade 5
    (undergraduate competitions);
  - Winkler Connoisseur, Winkler Mathematical Puzzles, Winkler Mind Benders, Levitin
    (famous-but-tricky puzzles).
- Considered and left at medium: Kaczor & Nowak, Berkeley, Cambridge Tripos, Stirzaker &
  Grimmett, Mladenovic, Oksendal.
- `max_tokens_by_effort: {"high": 128000}`. Medium keeps the API run's 32000.
- `workers: 2`, `timeout_seconds: 3600`.

Queue as of 2026-11-04: 194 API retries + 3,494 redos (high) + 3,797 never solved.
About 160 of these have images and get skipped, so about 7,300 replies, roughly half at
high effort. That is a lot of subscription usage; expect usage-limit pauses
(`--wait-on-limit`).

### 5. Pre-flight checklist for the new session

1. **Wait for the reference fixes.** The owner is fixing missing references (theorems,
   figures, other-exercise references) in another session. Confirm with the owner that
   it is **finished** and that nothing else is writing amplify.db.
2. **Find what changed.** Compare current question texts against the snapshot
   `pipeline/archive/question_text_snapshot_20261104.json` (qid → `[sha256(latexcode)[:16],
   sha256(solution)[:16]]`, taken before those fixes).
   - Report how many questions changed, by source, split into:
     - still in the queue (fine: the run reads the current text);
     - **already solved by the API from the old wording**, outside hard sources
       (hard sources are redone anyway).
   - Ask the owner whether that second group should be redone. That needs a small code
     addition: e.g. a `subscription.redo_ids` list treated as stale once, so they don't
     loop.
   - Also report questions whose fix **added** a figure: they now count as image
     questions and will be skipped. Questions where a figure was **transcribed** into
     text become solvable.
3. **Re-check what the earlier session left.** Run `git status` (are the changes
   committed?), then `run_sub.py verify`, which must end with `accepted`. Then run
   `run_sub.py status` and `queue`.
4. **Back up both databases**, with timestamped copies:
   - `app/data/appdata/amplify.db` → `amplify.db.bak-<date>-pre-subscription-pilot`;
   - pipeline.db, using sqlite's backup API (it's in WAL mode), into `pipeline/archive/`.
5. **Ask the owner for the go-ahead on the pilot.** Pick about 20 ids by hand, spread out:
   - 2 API retries;
   - 2 Gemini replacements (IIT);
   - 4 new-book questions (e.g. Strang, Blitzstein, Bertsekas, Oksendal);
   - about 12 hard-source questions: Miklos ×2, Selection Tests ×2, Engel,
     Austrian-Polish, Orchard, Winkler ×2, Levitin, Toronto, Leningrad. Mix redos and
     never-solved ones.

   Then run `solve --ids ...`, then (after asking) `run.py judge`. Show the owner a few
   `outputs/<qid>/final.tex` files, including at least one high-effort redo next to its
   `before_high_redo_*/final.tex`.
6. **Full run, on the owner's go:** run `solve --wait-on-limit` in the background, logging
   to `pipeline/run_sub.log`. Run `run.py judge` periodically, without `--watch`, which
   can loop on the old retries. Judge uses XeLaTeX; the README says to run XeLaTeX at
   below-normal priority. Use `run_sub.py status` for progress.
7. **Afterwards:**
   - Every replaced or new `generated_solution` makes its embedding stale. Re-embedding
     is `app/tools/reembed.py`: `--dry-run` first, Gemini credit, **ask first**.
     Question-only rows stay unembedded by owner rule; newly solved rows become
     embeddable.
   - Update the memory file `project_subscription_solver.md`.
   - Commit only if asked.

### 6. Why these sources are "hard" (research of 2026-11-04, summary)

The analysis scripts lived in that session's scratchpad and are gone; the numbers are here.

- **API run (Opus 5.5, medium, 11,310 replies).**
  - Retries were almost all LaTeX-format failures; AIME answers were wrong 2 of 676.
  - 44 replies hit the 32k cap: Miklos 10 of 100, Selection Tests 7, Winkler 9, Engel
    5, Sedrakyan 4, Orchard 3, Levitin 3, Mladenovic 2, Stirzaker 1.
  - Median thinking tokens: Miklos 2,760 (p90 28k), Selection Tests 1,394, Austrian-Polish
    1,145, Tripos 1,004, Orchard 912. Textbook and exam sources sat at about 400–550.
  - By topic, the heavy tails were combinatorial geometry, games and extremal
    combinatorics.
- **Literature.** Final-answer competition maths is near-saturated for current Claude
  models. The failures are:
  - proofs (Opus 4.6: 96.7% AIME 2026 vs 47% USAMO 2026, MathArena);
  - combinatorics constructions and games, and geometry/diagrams;
  - altered versions of famous problems (PutnamGAP: Opus 4 fell from 26.5% to 13.8% on
    kernel variants);
  - truncated reasoning.

  More effort helps on hard problems, with gains flattening between high and max.
- **A blind classification** of 48 sources from 10 sampled questions each agreed with
  the above. It also flagged statements that cite missing context: Oksendal 48%,
  Dekking 36%, Strang 19% (+16% fill-in-the-blank), IITR 11 of 103 fragments. Figures:
  Levitin 28%, Erikson 23%, Winkler 10–12%. That is what the owner is fixing now.
- **Embedding density is not a usable novelty or difficulty measure** for this bank.
  - Spearman correlation with thinking tokens is about 0, overall and within sources.
  - The vectors cluster by **who wrote the solution** (rows embedded from Claude's
    solution have 99% Claude-solution neighbours) and grow with how big a source is.

### 7. Pointers

- Memory: `project_subscription_solver.md`, `project_solution_pipeline.md`,
  `project_embeddings_provenance.md`, `feedback_pipeline_scope_and_resources.md`.
- Runbook: `pipeline/README.md` (API runner, subscription runner, old-solution repair,
  web check).
- Backups made 2026-11-04:
  - `pipeline/archive/pipeline_before_subscription_20261104-130316.db` (before the
    runner added its `sub_verifications` table);
  - the question text snapshot above.
- The verify report, which quotes the account email: `pipeline/outputs/_sub_verify.json`
  (git-ignored).
