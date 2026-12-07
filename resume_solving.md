# Resuming the Extra.zip solve after the subscription renewal

Written 2026-12-06 22:10 for a fresh agent. The full history is in `solver_handoff.md`. This file is the runbook.

## Why solving stopped

Owner, 2026-12-06 ~22:00: "Put the physics and chemistry solves in the backburner for now. The subscription ends on
an unknown time on wednesday, and we need the accounts for further work on the app. Write a document that a fresh
agent can look at to resume solving once the subscription is renewed."

- **The physics and chemistry solve rows are parked:** 28,576 rows of subjects-mode `solve` in physics and chemistry
  subjects. They were taken out of the chain's queue into `pipeline/xtra_parked/`.
  - The physics and chemistry `aids` and `rewrite` rows stayed queued; they are cheap.
  - The maths solves stayed queued too (JEE Mathematics, Thomas' review questions).
- **The rest of the queue (32,060 rows at 22:07) was left running.** It was expected to end around Tue 2026-12-08
  02:00, if the weekly limits held. The chain then writes `chain done` in its log.
  - If the subscription ended first, the rows it had not reached are simply unsent.
  - A reply that errored is left `pending`; a run never resends its own errors.
- **Nothing has been judged or classified.** Nothing is committed since `d3d4ba3`; that includes this file and
  `pipeline/xtra_status.py`.

## Step 0: see where things stand

```
.venv/Scripts/python.exe -I -X utf8 pipeline/xtra_status.py
```

It is read-only and prints four things:
- the import's rows by status;
- every queue file with its rows received and unfinished;
- the chain log's last lines;
- each account's on/off flag and latest five-hour and weekly readings.

At 22:07 on 12-06 the import stood as follows (ids 89963-196267, 106,292 rows):

| | Rows |
|---|---|
| Received (awaiting judging) | 45,656 |
| Queued in the chain | 32,060 |
| Parked | 28,576 |

Check the status first. Then confirm no solver is still running before starting anything: no `python` process running
`xtra_chain.py`, `run_sub.py` or `run_subjects.py`. The chain was a background task of the session that wrote this, so
it ends with that session.

## How the solve is organised

- **The chain.** `pipeline/xtra_chain.py` runs the tiers of `pipeline/xtra_order.json` in order (00 to 14).
  - Per tier it runs `run_subjects.py solve --ids @pipeline/xtra_tiers/<tier>_subjects.txt`, then
    `run_sub.py solve --ids @pipeline/xtra_tiers/<tier>_sub.txt`.
  - Each goes through `run_ladder.py` with `--wait-on-limit --force-unlock`. A step whose file does not exist is
    skipped.
  - The tier list is read once, at start. Tier file contents are read when each step starts.
  - Log: `pipeline/xtra_chain.log`. Each step logs to `pipeline/xtra_logs/<step>.log`; its last line is
    `{"finished": ...}` with the counts.
  - `--from NN` resumes at tier NN and skips step 00 (the review solve, already done).
  - The chain stops at the first step that exits non-zero.
- **Within a step, rows run in question-id order** (retries first). A tier file only selects which ids run, in any
  order and with any whitespace; the existing files use CRLF.
- **The two solvers.**
  - `run_subjects.py` covers the profiled subjects (modes `solve`, `aids`, `rewrite`; routing in
    `pipeline/xtra_subject_assignments.json`).
  - `run_sub.py` covers the maths rows (effort per row in `pipeline/xtra_assignments.json`: competitions high,
    textbooks medium).
  - Each takes only ids of its own kind. `run_sub.py` refuses ids outside its scope.
- **The pending-row mover.** `pipeline/xtra_pending_mover.py` runs beside the chain.
  - When a step ends with exit 0, it moves that step's unfinished rows (no status, or `pending`) into the next tier
    file of the same solver whose step has not started.
  - The last step of each solver has nothing after it, so the mover only logs its leftovers. Log:
    `pipeline/xtra_pending_moves.log`.
- **Order of "the rest" (tiers 11-14).** On 2026-12-06 they were reordered by measured cost, cheapest
  (source, kind) first (owner: "split the books by kind too").
  - The tier names (old token bands such as "under 3,000 tokens") no longer describe the contents.
  - Backups of the earlier files are in `pipeline/archive/xtra_tiers_before_reorder_*` and
    `xtra_tiers_before_park_*`.
- **Accounts and rotation.**
  - Accounts: `pipeline/accounts.json` (git-ignored). Each has its own Claude Code config dir under
    `C:/Users/Lenovo/.claude-accounts/<name>`.
  - New questions go under one account at a time. It moves on after about 30% of its five-hour window.
    A move waits at most 3 minutes (`usage_cap.handover_wait_min`) for the replies still running; those left
    finish on the old account while the next serves (owner 2026-12-07, after Anthropic support agreed).
  - Stops: five-hour 75% by day, weekly 85%, with 100% near a reset.
  - Rules are in `config.subscription.usage_cap` and `pipeline/README.md`; `run_sub.py accounts` shows the serving
    order.
  - Running solvers re-read `accounts.json` live, but read `config.json` only at start.
- **Claude Code.**
  - The solvers run their own pinned copy (`config.subscription.claude_exe`, 2.1.337 under
    `C:/Users/Lenovo/.amplify-claude-pinned/`).
  - A self-update of the global Claude Code cannot break a run. See `solver_handoff.md`, "Claude Code: the solvers'
    own copy".

## The queue files when this was written

Run by the chain (`pipeline/xtra_tiers/`; tiers 01-10 and 11_subjects are all received):

| File | Rows | Contents |
|---|---|---|
| `11_the_rest_under_3_000_tokens_a_question_sub.txt` | 13,560 | maths: Thomas' Calculus, IMO, Sedrakyan, Diestel and others (running at 22:07, 965 received) |
| `12_the_rest_3_000_4_000_subjects.txt` | 10,244 | every remaining aids and rewrite row (FIITJEE and Gupta and Joshi rewrites, aids of many books) |
| `12_the_rest_3_000_4_000_sub.txt` | 5,468 | maths: the Cambridge Tripos |
| `13_the_rest_4_000_5_000_subjects.txt` | 3,753 | maths solves: JEE Mathematics 3,415, Thomas' Calculus Review 338 |

These files no longer exist: `13_..._sub`, `14_..._sub` and `14_..._subjects`. They emptied in the reorder or the
parking. The chain skips them.

NOT run by the chain (`pipeline/xtra_parked/`):

| File | Rows | Contents |
|---|---|---|
| `physics_chemistry_solve_1_cheaper.txt` | 3,365 | the cheaper physics solves (mostly H.C. Verma) |
| `physics_chemistry_solve_2_rest.txt` | 25,211 | FIITJEE Chemistry and Physics, JEE Main Physics and Chemistry, Serway, Savchenko, Irodov, Pathfinder, JEE Advanced, Lim and others |

## Resuming, in order

1. **Ask the owner** which accounts to use and whether the parked physics and chemistry solves come back now. They
   cost the most: see "Cost and speed" below.

2. **Accounts.** Logins may have expired with the subscription.
   - For each account the owner wants: run `claude` with `CLAUDE_CONFIG_DIR=C:/Users/Lenovo/.claude-accounts/<name>`,
     then `/login`.
   - Then `.venv/Scripts/python.exe -I pipeline/scripts/run_sub.py accounts enable <name>`.
     `run_sub.py accounts` lists the order.
   - fifth has a standing 60% weekly stop (owner 2026-12-05, the `usage_cap.once` entry until 2099). Keep it unless
     the owner says otherwise.
   - The other `once` and `focus` entries for third expired on 2026-12-06 21:00 and do nothing.
   - Weekly reset times come from the readings themselves. After a renewal they will be new; nothing needs editing.

3. **Check the request wrapping.** Both checks must end with `accepted`:
   - `.venv/Scripts/python.exe -I pipeline/scripts/run_subjects.py verify --review`
   - `.venv/Scripts/python.exe -I pipeline/scripts/run_sub.py verify --qid 24364`

   `run_subjects.py`'s request check runs under the **first enabled account**. A broken login there fails every solve.

   If Claude Code has to change version (the pinned copy is gone, or the owner wants a newer one), see
   `solver_handoff.md` and the memory file `project_claude_code_pin.md`. **Never accept a new wrapping without the
   owner.**

4. **Collect what is left.**
   `.venv/Scripts/python.exe -I -X utf8 pipeline/xtra_status.py --leftovers` writes the unfinished rows of the chain's
   files to `pipeline/xtra_parked/leftover_subjects.txt` and `leftover_sub.txt`.

5. **Build the queue for `--from 12`.** Replace these files' contents; each is CRLF, one id per line:
   - `pipeline/xtra_tiers/12_the_rest_3_000_4_000_subjects.txt`: `leftover_subjects.txt`.
   - `pipeline/xtra_tiers/12_the_rest_3_000_4_000_sub.txt`: `leftover_sub.txt`.
   - If the physics and chemistry solves come back:
     - `pipeline/xtra_tiers/13_the_rest_4_000_5_000_subjects.txt`: `physics_chemistry_solve_1_cheaper.txt`, plus
       any leftovers of the old 13 file that are not already in the 12 file.
     - `pipeline/xtra_tiers/14_the_rest_over_5_000_subjects.txt` (create it): `physics_chemistry_solve_2_rest.txt`.
   - Delete any tier file of tiers 12-14 left empty. The chain does not try an empty `--ids` file.
   - Copy the files you replace to `pipeline/archive/` first.

6. **Start the chain and the mover** (both in the background).
   1. Note the line count of `pipeline/xtra_chain.log` first.
   2. Start the chain:
      ```
      .venv/Scripts/python.exe -I -u pipeline/xtra_chain.py --from 12 >> pipeline/xtra_chain.out 2>&1
      ```
   3. Start the mover with that line count:
      ```
      .venv/Scripts/python.exe -I -u -X utf8 pipeline/xtra_pending_mover.py --from-line <that line count>
      ```

   Watch `pipeline/xtra_chain.log` and the step logs:
   - `{"finished": ...}` lines;
   - `"outcome": "error"` bursts (brief network cuts are normal; those rows stay `pending` and the mover carries them
     on);
   - `"rotate"` lines (account moves);
   - `Traceback`.

   The last subjects step's and the last maths step's leftovers need re-queueing by hand (step 4 again).

7. **After solving: judging and classifying are the owner's call.** Do neither until the owner says so.
   - The judge cycle: `python pipeline/scripts/remote_judge.py export --push`, then the owner judges on their machine,
     then `git pull` and `remote_judge.py import --job <job>`.
   - **No pushes while a job is out.**
   - Then `python -m app.tools.reembed_solved --apply`, then classification
     (`taxonomy/tools/reclass_kit/`, only for solved questions).
   - Cut replies (16 at 32k so far) are retried at high effort after judging.
   - See `solver_handoff.md`, "After the reset, in order", and "Waiting for the owner".

## Cost and speed (measured 2026-12-06 on 42,297 of the import's replies)

- **Weekly cost** is about 2.7 points per million output tokens on every account. Input adds about 1.2 per million.
  One account's week, to its 85% stop, is about 31M output tokens.
- **Output tokens per question, first attempt:**

  | Kind | Mean | Median | Later retries (bank history) |
  |---|---|---|---|
  | aids | 1,840 | 1,640 | +5% |
  | rewrite | 2,250 | 2,150 | not known yet |
  | maths, medium | 3,100 | 2,730 | +7% |
  | maths, high | 3,140 | 2,820 | +8% |
  | subjects solve | 4,500 | 4,080 | +44% |

  High effort costs about the same as medium.
- **The parked physics and chemistry solves:**
  - about 13 weekly points per 1,000 questions on the first attempt (18 with retries);
  - so about 370 weekly points first time round and about 530 with retries, roughly 4-6 account-weeks;
  - at about 700 rows an hour with 10 workers, about 40 hours of solving.
- **Throughput** was about 1,250 rows an hour overall.
- **The biggest lever** (owner's call): each account leaves up to 15% of its weekly unused at each reset because of
  the 85% stop. On 2026-12-06 the owner had third run to 100% before its reset (`usage_cap.once` and `usage_cap.focus`,
  in `run_sub.UsageCap`). The same could be done for any account near its weekly reset.

## Standing rules (owner)

- Judging is approved (owner 2026-12-07: "Export the judges"). Classifying waits until the owner says so.
- New questions go under one account at a time; a handover may overlap up to 3 minutes (owner 2026-12-07). Never raise usage caps without the owner. Never accept a wrapping without the owner.
- Commit only when asked. No pushes while a judge job is out.
- Keep `amplify.db` backups pruned to the newest 3. Keep at least 12 GB free on C:.
- A killed or crashed run is restarted without waiting for the owner, at any hour (owner 2026-12-07: "I want the 12 - 10 -> 8 -> 6 worker graceful degradation to be followed"):
  - one step further down `subscription.workers_ladder` [12, 10, 8, 6] (`pipeline/workers_ladder.json`); at 6 it stays;
  - `run_ladder.py` does this itself for a crash. When the whole tree is killed (the low-memory reaper, a reboot),
    kill any leftovers, raise the stored step by one, restart the chain (`--from <tier>`) and the mover detached, and
    report it after;
  - stops a solver makes itself (the request, version and wrapping checks, the usage caps) still wait for the owner.
- Never open `pipeline/usage_cap_state.json` normally while a solver runs. `xtra_status.py` reads it with full
  sharing.
- To change code a running chain imports: build it on a copy, `py_compile` it, then `os.replace`.
- Don't put the owner's email or other private details in anything sent outside.

## Accounts when this was written

| Account | State | Weekly reset |
|---|---|---|
| first | on | Tue 04:00 |
| sixth | on | Sat 11:00 |
| seventh | on | Sat 18:00 |
| third | on | Sun 21:00 |
| fifth | on, 60% weekly stop | Sat 08:00 |
| ninth | on | Sat 07:00 |
| tenth | on | Fri 14:00 |
| eleventh | on | Sat 10:00 |
| twelfth | on | Wed 20:00 |
| second | off until its Mon 12-07 12:00 reset; a timer in the writing session turns it on at 12:10 | Mon 12:00 |
| fourth | off (login expired) | |
| eighth | off | |

The interactive session ran under eleventh's config dir. After the renewal, read the real state from
`xtra_status.py`.
