# Solver handoff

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

- **On:** seventh, third and ninth. Ninth was added 2026-11-30 (owner: "make sure its added to the rotation").
- **Check of 2026-11-30 04:15** (`pipeline/check_accounts_20261130.log`): first, second, third, seventh, eighth and
  ninth log in and pass the request check. Sixth, fourth and fifth fail with "OAuth session expired and could not be
  refreshed" and need a fresh login before they can be turned on.
- **Off:**
  - fourth: its login expired at 13:11, "OAuth session expired and could not be refreshed"; owner: "turn off the
    fourth account for now".
  - sixth: its login failed at 14:50; owner: "turn off sixth as well".
  - eighth and second: owner, "Turn off eighth as well as this account". Second is the interactive session's login.
  - first (stops at 70%, then off) and fifth: already off before.
- **To bring one back:** run `/login` with `CLAUDE_CONFIG_DIR=C:/Users/<you>/.claude-accounts/<name>`, then set its
  `"enabled": true`.
- **Usage caps** (`config.subscription.usage_cap`): every account's five-hour window may run to 100% until 2026-12-31,
  except first, which stops at 70%. Weekly windows keep the usual stop.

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
