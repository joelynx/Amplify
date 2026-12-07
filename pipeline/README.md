# Solution pipeline: runbook (API version, prompt_version v5; v6 adds tiered hints)

Regenerates intuition-first solutions for the 36 math sources in `config.json`
through the Claude **Message Batches API** on API credits. One fixed model and
effort (`config.solver`), no triage, no reviewer, no subagents. The owner's
spec is `Solution_Pipeline.md`; the subagent-era implementation it describes
is kept under `legacy/` for reference and is not used.

What one question costs and produces: a single batched request whose reply is
the solution, rigor notes, takeaways, answer, and hint in one marked-up LaTeX
text. Code validates it (markers, LaTeX rules, XeLaTeX compile, KaTeX web
check), stores it in `questions.generated_solution` with the attribution line,
and fills empty Answer / Hint cells.

## Decisions baked in (owner, 2026-10-19)

- **Submissions are closed (owner, 2026-10-21).** `config.submissions_closed`
  is true: `run.py submit` and `run.py loop` refuse to send anything (a
  `--dry-run` still works). The 585 retries and 514 unsolved questions stay as
  they are; the solved set is final. Flip the flag only on the owner's say-so.
- API credits, not the subscription. The key lives in `pipeline/.anthropic_key`
  (git-ignored) or `ANTHROPIC_API_KEY`.
- Fixed model and effort for every question: `config.solver` (default
  `claude-opus-5-5` at `high`, `max_tokens` 32000).
- No review and no triage. Correctness checks are mechanical only; the one
  content check is `check_stored_numeric_answer`: when the stored Answer and the
  solver's answer are both numbers and differ, the question is re-solved once,
  then goes to human review. Since 2026-11-20 (owner: "extend the judge's answer
  comparison") a number may be written with fractions, roots, powers and pi
  (`validate.constant_value`: `\frac{3}{4}`, `2\sqrt{3}`, `\pi/6`, AMC's mixed
  `10\frac{2}{3}`), compared exactly, or to 1e-9 with a root or pi; a decimal
  may stand for the other side rounded to its places when that side has no
  exact decimal form, or when it has 3 places or more. Answers with variables,
  lists or words are not compared.
- Sources are processed in the order of `config.sources` (the list is the
  priority order).
- The old solution (`questions.solution`) is never sent to the model and never
  read when building a prompt. `run.py` refuses a template with an
  `{{OLD_SOLUTION}}` / `{{STORED_ANSWER}}` placeholder.
- Every question that involves an image is skipped (`skipped_image`): any
  `\includegraphics`, or prose that points at a figure. 301 of 12,118.
  (Since 2026-11-10 the subscription runners send the images instead; see
  below.)
- Cost levers: Batch API (half price on every token), the static instructions
  as a cached system prompt (1-hour TTL), one request per question (rigor
  notes and hint come from the same reply), retries only for the questions
  that fail the checks (one retry, with the validator's errors fed back).

## Commands (from the repo root)

```
python pipeline/scripts/run.py check                  # free: is the key (and workspace) accepted?
python pipeline/scripts/run.py status                 # progress by source, in-flight batches, spend
python pipeline/scripts/run.py queue  [--n 20]        # what goes next, in priority order
python pipeline/scripts/run.py submit [--n N] [--ids 1,2,3] [--dry-run]
python pipeline/scripts/run.py collect [--wait]       # fetch ended batches: validate, store, queue retries
python pipeline/scripts/run.py loop [--n N] [--max-batches K] [--budget-usd X]
python pipeline/scripts/run.py cost                   # spend so far, USD per passed question, projection
python pipeline/scripts/run.py cancel                 # cancel in-flight batches (results so far are kept)
python pipeline/scripts/run.py reset --yes            # archive pipeline.db + outputs/ to pipeline/archive/
```

The key is read from `ANTHROPIC_API_KEY` if set, else from the git-ignored
file `pipeline/.anthropic_key` (the key on one line). Alternatives in
PowerShell: `$env:ANTHROPIC_API_KEY = 'sk-ant-...'` (this window) or
`setx ANTHROPIC_API_KEY sk-ant-...` (persistent, new window).

A **multi-workspace personal key** (`sk-ant-usr-...` created without picking
one workspace) is rejected until every request names a workspace. Put the
`wrkspc_...` id (Claude Console, Settings, Workspaces, ID column) on its own
line in `pipeline/.anthropic_key`, or set `ANTHROPIC_WORKSPACE_ID`; the runner
then sends the `anthropic-workspace-id` header on every call. A key created
for a single workspace needs nothing. `run.py check` confirms either case
without spending tokens.

### First run

1. `run.py check` until it prints `"ok": true` with a workspace id.
2. `run.py reset --yes` to archive the subagent-era pilot (mixed models).
3. `run.py submit --n 20` for a pilot batch, then `run.py collect --wait`.
   Read `run.py cost` (real USD per question) and open two `preview.pdf`
   files under `outputs/<id>/` before scaling up.
3. `run.py loop --budget-usd <cap>` to process everything in priority order.
   It submits one batch of `api_batch_size` questions at a time (default 500),
   polls every `poll_seconds`, collects, assembles, writes to the app
   database, and submits the next batch. Ctrl+C is safe: in-flight batches
   stay recorded and `collect` resumes them.

### What collect does with each reply

| Outcome | Status | Next |
|---|---|---|
| passes every check | `passed`, assembled, written to the app db | done |
| fails structure / LaTeX / compile checks | `retry` (attempt 1) | resubmitted with the errors and the previous reply |
| fails again (attempt 2) | `needs_human_review` | nothing stored |
| NUMERICAL answer differs from a numeric stored Answer | `retry` (blind re-solve), then `needs_human_review` | nothing stored |
| cut off at `max_tokens` | `retry` (blind) | |
| model refusal | `needs_human_review` | |
| API error / expired / canceled | back to `pending` (up to `max_api_failures`) | resubmitted |
| hint fails its checks (rules, length, answer leak) | solution still `passed`; hint dropped | Hint cell stays empty |
| a later hint tier fails its checks (v6/s5) | solution `passed`; that tier and the ones after it dropped | the passing tiers are stored |

### Tiered hints (prompt v6 and s5, owner 2026-11-11; tier rule v7 and s6, 2026-11-12)

The reply's hint is one to three tiers, each saying more than the one before.
The model sets the count from its solution (the book's, in aids mode): one
tier per non-obvious step or key idea, three only for three or more; routine
work (a property lookup, a unit conversion, arithmetic, substitution) does not
count, so a routine question gets one tier. v6 and s5 left the count to the
model's sense of difficulty, and the first 159 s5 replies (tie-breaks on hard
questions) used three tiers 79 percent of the time and never one. Assembly
records each reply's own prompt version, not the config's current one:

```
%%% BEGIN HINT 1
<tier 1>
%%% END HINT 1
%%% BEGIN HINT 2        (only with a second tier)
<tier 2>
%%% END HINT 2
%%% BEGIN HINT 3        (only with a third tier)
<tier 3>
%%% END HINT 3
```

`common.split_hint_tiers` reads them; a reply in the older single-block form
(`%%% BEGIN HINT` / `%%% END HINT`) is one tier, so replies already received
judge exactly as before. Mixing the two forms, a gap or wrong order, more than
three tiers, an empty tier, or text between tiers is a structure error.
`subjects.repair_reply` renumbers tier openers in order and reads a misnamed
END as the open tier's. An END line written again right after a tier's END
(`%%% END HINT 2` twice, `%%% END HINTS`, `%%% END ANSWER KEY`; 16 of the 159
s5 tie-breaks of 2026-11-12 were rejected only for it) is dropped, for math
replies too (`common.drop_doubled_hint_ends`, called from `repair_slips`).
Every tier gets the single hint's checks (length,
LaTeX rules, answer leak, XeLaTeX and web view, as pieces `hint`, `hint2`,
`hint3`) and must not repeat an earlier tier; the leading tiers that pass are
kept (`hint_tiers_ok` in `validate_<n>.json`), and `hint_ok` means tier 1
passed. Tier 1 fills `questions.hints` under the usual rule (only an empty or
pipeline-written hint); tiers 2-3 go to `questions.more_hints` as a JSON list
(app migration 012), queued as provenance field `more_hints` right after the
hint fill and written only together with it: NULL for a one-tier hint, and a
human or book hint keeps its own tiers. pipeline.db `finals.more_hints_tex`
holds tiers 2-3 of the accepted reply.

### On the subscription instead of the API (run_sub.py, 2026-11-04)

The same solver on the owner's Claude subscription: Claude Code in print mode,
one fresh single-turn process per question, the pipeline's system prompt
(`--system-prompt-file`; byte-identical to the one every API batch used; from
v6, which the API never ran, the check compares only with API batches of the
same prompt version, so there is none to compare with), the
same user message on stdin, the same model, effort and max_tokens, adaptive
thinking, no tools, nothing saved. Replies land where an API download lands
(`outputs/<id>/solver_<n>.tex`, `response_<n>.json`, status `received`), so
`run.py judge` validates, assembles and writes them unchanged. Scope and order:
`config.subscription` (math sources in priority order; questions whose own
solution is missing or a Gemini one and that have no generated solution yet;
retries first, continuing the API run's attempt 2 with its feedback).
`effort_by_source` raises chosen sources above `config.solver.effort` (owner,
2026-11-04: olympiad/research, undergraduate-competition and famous-puzzle
sources at high) and `max_tokens_by_effort` their output cap (128k at high);
every question of such a source is redone, also the ones the API solved at
medium: the earlier files move to `outputs/<id>/before_<effort>_redo_*/` and the
stored solution stays until the new one passes. Answer / Hint cells the
pipeline itself filled are replaced by the redo (and never used as reference
answers); cells from the source or the owner are never touched. The
attribution line names the effort actually used. `redo_ids` lists questions
whose text changed after the API solved them (owner, 2026-11-04: the
missing-reference rewrites); each is redone the same way, once, at its source's
effort. `submissions_closed` is the API lock and does not apply here.

`subscription.assignments_file` (owner 2026-11-12, the MODS POTD import) names
a JSON file of questions that each carry their own model and effort
(`{"questions": {"<id>": {"model": ..., "effort": ...}}}`; built by
`sources/potd/scripts/assign_models.py`: POTD difficulty 0-3 Opus 5.5 medium,
4-6 Opus 5.5 high, 7+ and the hard-heavy sources Fable 5.2 high). Listing a
question there puts it in the scope. Its request, the reply check and the
stored record use its model, so the attribution line names it; `verify` checks
one sample per model, and since Claude Code's environment block names the model,
each model has its own wrapping fingerprint, every one of which must be accepted.

`subscription.usage_cap` (owner 2026-11-19: "do not exceed 90% of usage on any
account") holds both solvers (`run_sub.py`, `run_subjects.py`) under `max` of
every usage window. Each run reports the account's usage when it started
(`rate_limit_event`: `five_hour`, `seven_day`, and a model's own window on that
model's requests); the reading is kept in the reply's `response_N.json`
(`account_usage`) and printed on its log line. Usage is counted when a reply
finishes and the readings do not lag (2026-11-19: reading = 0.008 + 0.0215 x
cost finished, within rounding). A question is sent only if, for every window
its model counts toward, the latest reading plus the cost of the replies finished
since, plus every reply still running and this one at the most a reply can cost
(`reply_max_usd`: a reply that runs to its output token limit, or the dearest
reply seen, times `reply_cost_scale`, 0.5 since 2026-11-20), times the
window's usage per USD, stays under `max` less `margin`; so fewer run at once as
usage rises. (Valuing running replies at their expected cost let windows end at
0.97 and 0.90: the ones still running are the long ones, and one that runs to the
token limit costs about 8% of a five-hour window.) Usage per USD is fitted from
the readings once they span enough cost, else `prior_per_usd`. No question goes
on a guess: every window its model counts toward needs a reading from the last
`reading_max_age_min`, and a missing one (a new account, a reset window, a model
not asked for a while) is read first by a one-word probe on that model ($0.009
on Fable 5.2), never by a question; no probes go while a window is known to be
over the cap. When nothing may go, the run waits for the window's reset (checking
every 17 minutes at most). The account is Claude Code's
`oauthAccount.accountUuid` in `~/.claude.json` (hashed; without one, the login
file's timestamp), so a token refresh is not a new login; readings are kept per
account in `pipeline/usage_cap_state.json`, a `/login` back to an account resumes
what was known of it, a restart does not send blind, and a reply counts on the
account it started under. Interactive Claude Code sessions on the same account
use the same windows and the solver cannot see them until its next reading
(2026-11-19: one took the account from 0.89 to 0.92 in ten minutes while the
solver held), so `margin` is 0.05: the solver plans to 0.85 and leaves the rest
for them. Simulated on the POTD Fable replies at margin 0.01, 1000 five-hour
windows ended at 0.82 on average and never above 0.885.

Account rotation (owner 2026-11-21; Anthropic advised rotating between one's own
accounts, never a "serving" system that uses several at once): with a
git-ignored `pipeline/accounts.json`, each account logs in once under its own
Claude Code config dir (`CLAUDE_CONFIG_DIR`) and the solver sends new questions
under one account at a time.

The handover (owner 2026-12-07: "Rewrite the one account at a time rule. It is
worth it for this big of cost to throughput", after Anthropic support agreed to
it). A move waits at most `usage_cap.handover_wait_min` (3) for the replies still
running (`run_sub.handover_due`). The ones left then finish on the account they
started under, and count on it, while the next account serves. The total of
claude processes stays within the workers. A limit reported by one of them is
that account's: the question goes again first, and the run carries on. A move
asked while a usage limit has stopped the run still waits for every reply, as
before. With `null` every move waits for all of them.

Before this, a move waited for every running reply. The Extra.zip chain's 161
handovers cost about 822 of 56,939 rows (1.4%), and one of them waited 14.6
minutes behind a 1,164 s reply.

The rules of 2026-12-04 (owner): the run moves on (as above) when the account
in use

1. has served about 30% of its five-hour window since the run moved to it (its
   *stint*; `usage_cap.rotate_share`, `run_sub.share_move`). The replies still
   running count at their mean cost, so the stint ends near 30%. A window reset
   during a stint counts on from 0. With no other account free, it serves on and
   moves as soon as one is;
2. reaches its five-hour stop: 75% by day (`max` 0.90 less
   `margin_by_window.five_hour` 0.15), 100% for a window wholly within
   23:59-10:00 (`hours`, which may run past midnight) or resetting within 30
   minutes (`near_reset`); or
3. reaches its weekly stop: 85% (`max` less `margin`), 100% when resetting within
   30 minutes (`near_reset`); or a usage limit.

The next account is picked among those on, logged in and not held by their own
readings (`run_sub.pick_account`, `UsageCap.rank`): first one whose weekly window
resets within 30 minutes (`priority_reset_minutes`), then one whose five-hour
window does, then the least used (five-hour use, then weekly use; the list's order
breaks ties). An account with room for `rotate_room` replies at once goes before
one near its stop. Only when every account is held does the run wait, for the
first to free. An edit of the list (on/off) applies at the next move, as above;
the account in use is kept if it is still on and free. Owners' one-offs
(`once`) still name one account each. `run_sub.py accounts` shows each account's
windows (reading / stop, reset), which one is in use (with its stint), free or
held, the order the next pick would take, and the pool (mean use over the
accounts on, room left to the stops). Without the file the solver uses Claude
Code's default login, as before.

```
python pipeline/scripts/run_sub.py verify [--qid N] [--accept]   # free: capture the request on a local stand-in server and check it
python pipeline/scripts/run_sub.py status | queue [--n 20]
python pipeline/scripts/run_sub.py accounts [list | add NAME [--dir D] | remove NAME.. | order NAME.. | swap A B | enable NAME.. | disable NAME..]
python pipeline/scripts/run_sub.py solve [--n N] [--ids 1,2] [--workers W] [--wait-on-limit]   # parallel processes: --workers, else subscription.workers_by_effort (medium 12, high 12)
python pipeline/scripts/run_sub.py review [--list] [--ids 1,2] [--workers W] [--wait-on-limit]  # the review solve that replaces human review (below)
python pipeline/scripts/run.py judge                             # XeLaTeX/KaTeX checks, assemble, app-db writes (refused while config.judge_elsewhere: see below)
python pipeline/scripts/run_sub_supervise.py [--judge-every-hours 3] [--judge-workers 2]   # unattended: solve --wait-on-limit, judge (below-normal) every few hours and at the end, further rounds for the retries
```

Claude Code adds a wrapping a subscription login cannot switch off: a billing
line and an identity line before the system prompt, a reminder with the
account email before the question, and an environment block (working
directory `~/.amplify-subscription-solver`, platform, model, date) after it.
`verify` reports it verbatim in `outputs/_sub_verify.json`; `solve` re-checks
the request first and refuses to start unless its wrapping fingerprint (date
and account email excluded) was accepted with `verify --accept`, and stops if Claude Code changes
version mid-run. A usage-limit refusal costs nothing: the question goes back to
the front of the queue and `--wait-on-limit` sleeps until the reset.

The review solve (owner 2026-11-11, as the subjects' `run_subjects.py
adjudicate`): `review` sends every math question in human review once more as a
blind solve with `subscription.review_model` at `review_effort` (Claude Fable
5.2, high); `verify --review` checks that request. The review solve is final:
agreeing with the stored answer it is accepted as usual; disagreeing, it is
accepted and its answer replaces the stored one (the old value is kept in
provenance as `answer_before_replace`). A reply that fails the checks is
retried with feedback, up to `subjects.review_max_attempts` review solves,
then a person decides. `solve` leaves review rows alone.

Questions with images (`config.attach_images`, owner 2026-11-10): the API run
skipped every question with an image. run_sub.py and run_subjects.py now send
a question whose `\includegraphics` files all exist together with them: the
same text block first, then each image after a line `IMAGE
\includegraphics{<name>}:`, as one stream-json user message (`--input-format
stream-json`). In aids mode the book solution's images go too. The system
prompts are unchanged: format rule 11 already asks for whatever a figure
contributes to be said in words, and replies still may not use
`\includegraphics`. `verify` checks the image blocks arrive byte for byte
right after the question and leaves them out of the wrapping fingerprint, which
is therefore the accepted one. A question skipped before goes again; one whose
image file is missing, or whose text points at a figure without an
`\includegraphics` of its own, stays `skipped_image`, unless it is listed in
`subscription.figure_ok_ids` / `subjects.figure_ok_ids`: questions the broad
figure rules flag that were read and need no figure (owner 2026-11-10; the 7
that did point at a missing figure were deleted from the app). Judging needs no images
(the preview PDF is off), so jobs stay as they were. `response_<n>.json` lists
the images sent.

A reply cut off at the output token limit is stored as the API returns one
(stop_reason `max_tokens`), so judge gives it one blind re-solve and then
human review, as in the API run; a safety-classifier stop is stored as a
`refusal` (human review). Claude Code follows such a reply with a turn of its
own ("Output token limit hit. Resume directly..."); the process is ended at
that turn, since a second turn is never used.

### Judging on another machine (remote_judge.py, 2026-11-05)

Every XeLaTeX and KaTeX check runs on a bigger Windows machine (owner decision);
`config.judge_elsewhere` makes `run.py judge` (and `collect`/`loop` without
`--download-only`) refuse here. The databases never leave this machine: a job
carries only what the judge reads for the questions waiting to be judged, the
other machine runs the same judge code on it in a scratch folder, and the
results come back as the rows and files the judge wrote. Jobs and results are
committed encrypted (the repo is public) with `pipeline/.judge_key`, which git
ignores; copy it to the other machine by hand once.

```
# once, on the other machine (Windows): clone, copy pipeline/.judge_key, then
powershell -ExecutionPolicy Bypass -File pipeline\remote\setup.ps1   # MiKTeX with this machine's packages (remote/miktex_packages.txt), Node, uv, npm ci, a test compile

# each round
here:   python pipeline/scripts/remote_judge.py export --push          # every `received` question -> pipeline/jobs/<job>/job.enc
there:  git pull; .venv\Scripts\python.exe -I pipeline\scripts\remote_judge.py run --push   # judges with one worker per core -> results.enc
here:   git pull; python pipeline/scripts/remote_judge.py import [--dry-run]   # backs up both DBs, writes the verdicts, fills the app fields
here:   python pipeline/scripts/run_sub.py solve --wait-on-limit       # sends the retries the judge asked for

python pipeline/scripts/remote_judge.py export --calibrate 200 --push  # questions judged here already; `import` compares the verdicts and writes nothing
python pipeline/scripts/remote_judge.py list | check
```

Small rounds (at most `config.judge_here_max` replies waiting, owner 2026-11-07) are
judged here instead: `python pipeline/scripts/run.py judge --workers 2` backs up the app
database and judges as before; it refuses when more are waiting.

The job carries this machine's `config.json`; the other machine refuses a job
unless its judge code and locked dependencies hash the same (`JUDGE_CODE` in the
script), so commit and push code changes before exporting. `import` applies a
question's verdict only if its status row is unchanged since the export.

### Non-math subjects (run_subjects.py, 2026-11-07)

Subjects listed in `config.subjects.profiles` (Conventional Energy Technologies
first, then the ten other non-math subjects on 2026-11-08) run on the
subscription with their own system prompt: the shared skeleton
`prompts/subject/solve.md` or `aids.md`, filled from the subject's profile
`prompts/subject/profiles/<slug>.md` (role, physical picture, checks, notes
section, takeaways, hint examples, the units its answer keys use) and the
answer-key rules `prompts/subject/answer_key.md`. A new subject needs only a
profile file and a line in `profiles`. The run sends every subject's solve
questions before any aids question.

- `solve` (solution missing or Gemini): a full solution, an
  Assumptions-and-Limits style notes section, takeaways, a Key Points checklist
  for descriptive parts, answer key and hint. The old solution is never sent.
- `aids` (book solution): the book's solution is sent and kept; the reply adds
  an answer key, hint and takeaways (`questions.takeaways`), plus a BOOK CHECK
  line. A flagged book solution goes to human review.

The answer key (`answer_key_spec.md`) is what the quiz grades: one entry per
part (number with unit and tolerance, option letter, true/false, formula, or a
checklist the student self-assesses against). It goes to `questions.answer_key`;
its readable form fills an empty `answer`. A stored source answer (book option
letter or numbers) is compared with the key, as AIME answers are for math.
Replies are stored like run_sub.py's (status rows carry `mode` and `subject`),
and `run.py judge` (here, or via remote_judge.py) settles them.

The comparison with the stored answer (`subjects.reference_mismatch`, tightened
on 2026-11-12 after an audit found replies passing through gaps in it):
- The judge sets the tolerance: 3 percent (`JUDGE_REL_TOL`), or half a unit of
  the stored value's last printed digit when it has decimals (the book's 1.1 kW
  for 1.142 kW), at most 5 percent. A key's own `TOL` is only for grading the
  student in the app; it no longer widens the judge's check. The same rule
  decides whether a tie-break agrees with an earlier solve (`keys_agree`).
- No value goes unchecked. When the key and the stored answer give different
  numbers of values, every value of the shorter list must match one of the
  other's (the book answering some parts only, or listing intermediate
  values). A stored option or true/false value the key has no part for is a
  mismatch.
- Unit factors (powers of ten, percent, per hour or minute, nm against
  angstrom, and hp, kgf, kcal and atm when one side names them; kelvin against
  degrees Celsius) apply only when the two written units differ. The same unit
  on both sides must match as it stands.
- Subscripts (CO_{2}) and unit powers (m^{3}, s^{-1}) are not read as values.
  Powers of ten are read. Products, complex numbers, ranges, functions of
  time and tables are not compared.

`recheck_answers.py` re-runs this comparison over every accepted subject reply
(read-only, no model or compile) and writes `reports/answer_recheck.csv`.

```
python pipeline/scripts/run_subjects.py status
python pipeline/scripts/run_subjects.py prompt --subject "Conventional Energy Technologies" --mode solve
python pipeline/scripts/run_subjects.py verify                      # free: the request check with these prompts
python pipeline/scripts/run_subjects.py solve --ids 1,2,3 [--workers 6] [--wait-on-limit]
python pipeline/scripts/run_subjects.py precheck | review [--ids ...]   # rules only, no XeLaTeX; review writes outputs/_review/<name>.html
```

### Fewer tokens per question (owner 2026-12-04: "Implement 1 and 2")

- **Repair, not re-solve** (`repair.py`, `config.repair`). A reply the checks
  reject for its form used to come back as a full re-solve at the question's
  effort. Now, at the retry:
  - the mechanical repairs run first (`common.repair_text_slips`, `drop_outside_markers`;
    the answer key's *what it is* label in `subjects.repair_reply`): markdown bold,
    unescaped `%`, `&` and `#`, typographic characters, text before the first or after
    the last marker, an over-long or symbol-laden label. When every error the judge
    named is a local one and the previous reply now passes the local checks, it goes
    back to the judge with no model call (`transport: local repair`);
  - otherwise one call at `repair.effort` (low) with the same system prompt: the
    question, the errors and the previous reply, asking for only the sections that
    change (the whole reply when the structure is broken). The sections are spliced
    in and must pass the local checks (no compiles); else the full re-solve follows
    in the same attempt.
  - A repaired attempt the judge rejects again gets the full re-solve, never a second
    repair, and its attempt budget grows by one (`run.judge_one`).
  - The stored reply keeps the question's effort in its attribution; the usage row has
    the repair's own effort; `response_<n>.json` has a `repair` entry. On 2026-11 data
    the local repairs alone settle about 90% of aids, 29% of solve and 13% of maths
    format retries.
- **Disagreement straight to the tie-break** (`subjects.mismatch_to_tiebreak`). A first
  subject solve whose answer disagrees with the stored answer goes to the high-effort
  tie-break, not to a second solve at the same effort (which agreed with the stored
  answer 286 times in about 2,900). `tiebreak_rows` also takes received first attempts.
  Maths keeps its second solve (it agreed 146 times in 387).
- **Answer-key prompt** (s8): the error types the checks caught most are spelled out
  in `answer_key.md`.

### Over the output limit: deleted (owner 2026-12-04)

"I want to delete question rows whose output goes over the 128k tokens limit, from
now on." A reply cut off at an output cap of `subscription.delete_over_output_tokens`
(128000) or more is not retried: the question goes to pipeline.db `delete_queue`
(`common.queue_deletion`) and every solver queue skips it. Then:

```
python -m app.tools.delete_questions --queue [--apply] [--prune-backups 3]
python -m app.tools.delete_questions --ids 1,2 --reason "owner ...: ..." --apply
```

One backup, an archive `pipeline/archive/deleted_<label>_<time>.json` (every row
touched in both databases), the rows deleted, `hold_ids` and the import maps
updated, and the data set ids added to `app/data/appdata/import_deleted.json`, which
`import_extraction.py` reads so a re-import leaves them out.

### Worker ladder (owner 2026-12-04, 2026-12-07)

"I want the 12 - 10 -> 8 -> 6 worker graceful degradation to be followed" (2026-12-07;
from 2026-12-04 it was "10 workers, then 8 when a crash occurs, then 6 as the default").
Chains run each solver through `run_ladder.py`, which adds `--workers` from
`subscription.workers_ladder` ([12, 10, 8, 6]) at the step stored in
`pipeline/workers_ladder.json`. A crash (a traceback, a Windows fault, or 5 "claude did
not start" in a run) steps it down and restarts with `--force-unlock`; at 6 it stays.
A run killed from outside, which takes the ladder down with it (Claude Code's low-memory
reaper, a reboot), is restarted the same way without waiting for the owner, at any hour:
one step further down (the stored step + 1), after the old process tree is gone. Stops a
solver makes itself (the request, version and wrapping checks, the usage caps) are not
crashes and still wait for the owner. A run started by hand without `--workers` uses 6.

```
python pipeline/scripts/run_ladder.py --log pipeline/run_x.log -- python -u pipeline/scripts/run_subjects.py solve --wait-on-limit
python pipeline/scripts/run_ladder.py --show | --reset
```

### JEE and review questions (owner 2026-12-04)

A profile may name a template family (`## family`): `jee` uses
`prompts/subject/jee_solve.md` and `jee_rewrite.md`, `review` uses `review_solve.md`.
- **JEE Mathematics, JEE Physics** (FIITJEE, JEE Main, JEE Advanced and IIT-JEE,
  Gupta and Joshi): a solve is written the way a strong candidate solves under time
  pressure, every shortcut and nonstandard formula stated with its conditions and
  why it holds. A question with a printed solution gets the new `rewrite` mode: the
  printed solution is rewritten to be clearer with its route kept (BOOK CHECK line
  first; the book's solution stays, the rewrite fills the generated solution), at
  `subjects.rewrite_effort`. A tie-break of a rewrite row is a blind solve.
- **Calculus Review**: Thomas' Questions to Guide Your Review, descriptive: a model
  answer, POINTS keys, one or two hints, and connections instead of exercise
  takeaways.
- Routing without a classifier call: `subjects.assignments_file` lists JSON files of
  `{question id: {subject, mode}}` (`run_subjects.routed`); they win over the
  taxonomy and the solution kind.

### Old stored solutions (questions.solution): check and mechanical repair

These never touch the pipeline statuses or `generated_solution`.

```
python pipeline/scripts/check_old_solutions.py --workers 4      # XeLaTeX + KaTeX check of every old solution without a generated one -> reports/old_solutions_check.csv (resumable)
python pipeline/scripts/report_old_solutions.py                 # hard breaks -> reports/old_solutions_breaks.csv, summary -> reports/old_solutions_report.md
python pipeline/scripts/fix_old_solutions.py run --workers 4    # mechanical repairs of the solution-fault rows, each verified by compiling -> reports/old_solutions_fixes.json/.csv
python pipeline/scripts/fix_old_solutions.py apply              # write the verified repairs to questions.solution (originals in pipeline.db solution_fixes)
python pipeline/scripts/fix_old_solutions.py revert             # put the originals back
powershell -ExecutionPolicy Bypass -File pipeline/scripts/confirm_chain.ps1 -SkipApply   # re-check the repaired rows with the independent checker, regenerate the report
```

`fix_old_solutions.py` only does text transformations (lost `\\`, JSON-doubled
backslashes, `_`/`&`/`%` outside math, unclosed environments, blank lines in
`align`, `\mathrm` in text, commands from packages the app does not load, ...),
then log-guided single fixes at the error position; a repair is kept only when
XeLaTeX compiles it with the app template. `run --redo --ids ...` recomputes
chosen rows; `--fresh` discards every previous result. Every XeLaTeX run should
be started at below-normal priority (see `confirm_chain.ps1`).

### Web view (KaTeX) vs PDF

Web-only problems (`\vspace`, figure/center/tabular scaffolding, `\paragraph`,
`\\` in prose, stray braces, ...) are NOT fixed in the database. The app's
renderer strips or converts them at render time
(`frontend/src/components/browser/latexWebSanitize.ts`, called from
`LatexContent.tsx`), so the stored LaTeX and the PDF compile stay untouched.
To measure what the web view still gets wrong, over every stored question
text and solution, without XeLaTeX:

```
python pipeline/scripts/check_web_all.py [--parts solution,question,generated_solution]   # -> reports/web_check.csv + summary
```

It bundles the real renderer (`check_web.mjs` rebuilds the bundle whenever
`LatexContent.tsx` or `latexWebSanitize.ts` changes), so unit tests for the
renderer live in `frontend/src/components/browser/__tests__/` and run with
`npm test` in `frontend/`.

## Files

- `config.json`: everything pinned (model, effort, batch size, prices for the cost view, source order).
- `prompts/solver.md` (system prompt template), `prompts/format_rules.md`, `prompts/hint_examples.md`.
- `scripts/run.py` runner (API); `scripts/run_sub.py` runner (subscription); `scripts/remote_judge.py` judging on another machine; `scripts/validate.py` checks; `scripts/assemble.py` storage;
  `scripts/apply_fields.py` app-db writes; `scripts/check_pdf.py` + `scripts/check_web.mjs` compile checks;
  `scripts/common.py` shared code; `scripts/make_template.py` regenerates `templates/app_template.tex`.
- `pipeline.db`: `status`, `finals`, `provenance`, `events`, `api_batches`, `usage` (tokens per reply).
- `outputs/<id>/`: `solver_<n>.tex` (raw reply), `response_<n>.json`, `validate_<n>.json`,
  `feedback_<n>.json`, `final.tex`, `final_app.json`, `preview.pdf`.
- `run_log.md`: one line per collected batch plus decisions.

## Rules that keep the run consistent

- Never edit `prompts/*` or `config.solver` mid-run. Bump `prompt_version`,
  note it in `run_log.md`, and decide whether earlier questions are rerun.
- Prices in `config.prices_usd_per_mtok` are for the cost view only; verify
  them against the pricing page before trusting a projection.
- The solver pipeline never modifies `questions.solution`; the only writer is
  `fix_old_solutions.py apply` (owner-requested mechanical repairs, originals
  kept in `pipeline.db` table `solution_fixes`, reversible with `revert`).
  `generated_solution` is owned by the pipeline and may be replaced by a rerun.
  Answer / Hint are filled only when empty.
