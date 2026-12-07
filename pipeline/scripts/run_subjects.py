"""Non-math subjects on the Claude subscription: full solutions and study aids.

The questions of every subject that has a profile in config.subjects.profiles:
  solve  their own solution is missing or a Gemini one (config.subjects.solve_kinds), as in the
         math run: a new solution, answer key, hint and takeaways.
  aids   they carry the book's own solution (config.subjects.aids_kinds): an answer key, a hint
         and takeaways built on it; the book's solution stays.
Transport, request checks and storage are run_sub.py's (one fresh `claude -p` per question,
replies stored as `received`); the prompts are subjects.py's, one system prompt per subject and
mode. `run.py judge` (here or through remote_judge.py) validates, assembles and writes them.

Usage (from the repo root):
  python pipeline/scripts/run_subjects.py status
  python pipeline/scripts/run_subjects.py queue    [--n 20] [--ids 1,2,3]
  python pipeline/scripts/run_subjects.py prompt   --subject NAME --mode solve|aids   # print the system prompt
  python pipeline/scripts/run_subjects.py verify                                     # free request check
  python pipeline/scripts/run_subjects.py solve    [--n N] [--ids 1,2,3] [--workers W] [--wait-on-limit]
  python pipeline/scripts/run_subjects.py tiebreak [--list] [--workers W]   # third solve, high effort, after two disagreed with the stored answer
  python pipeline/scripts/run_subjects.py adjudicate [--list] [--workers W] # the review solve (review model) that replaces human review
                                                     [--noisy-keys]         # ... also for the questions waiting for a tie-break
  python pipeline/scripts/run_subjects.py verify --review                  # the request check for it
  python pipeline/scripts/run_subjects.py precheck [--ids ...]   # structure and LaTeX rules only (no XeLaTeX)
  python pipeline/scripts/run_subjects.py review   [--ids ...]   # local HTML page of the replies
"""

from __future__ import annotations

import argparse
import html
import json
import os
import random
import sys
import time
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repair  # noqa: E402
import run_sub  # noqa: E402
import subjects  # noqa: E402
from common import (  # noqa: E402
    read_ids,
    IMG_RE,
    OUTPUTS_DIR,
    PIPELINE_DIR,
    REPO_DIR,
    app_conn,
    fetch_question,
    get_status,
    is_blank,
    is_done,
    load_config,
    log_event,
    now_iso,
    q_dir,
    read_json,
    read_text,
    resolve_image,
    teximages_dir,
    queue_deletion,
    queued_deletions,
    upsert_status,
    write_progress,
    write_text,
)

LOCK = PIPELINE_DIR / "run_subjects.lock"
REVIEW_DIR = OUTPUTS_DIR / "_review"  # git-ignored: the page quotes question text


def scfg(cfg: dict) -> dict:
    return subjects.subj_cfg(cfg)


def call_cfg(cfg: dict, review: bool = False) -> dict:
    """The config run_sub's transport and storage read: the subjects' model (the review model for
    the review solve) and prompt version."""
    s = scfg(cfg)
    model = s["review_model"] if review else s["model"]
    return dict(cfg, prompt_version=s["prompt_version"], solver=dict(cfg["solver"], model=model))


def effort_for(cfg: dict, mode: str) -> str:
    s = scfg(cfg)
    if mode == "rewrite" and s.get("rewrite_effort"):  # owner 2026-12-04: the JEE rewrite pass
        return s["rewrite_effort"]
    return s.get("aids_effort") if mode == "aids" and s.get("aids_effort") else s["effort"]


def routed(cfg: dict) -> dict[int, dict]:
    """Questions routed by an import, with no classifier call (owner 2026-11-28: an import's unsolved rows go
    to their solver first, routed by source): config.subjects.assignments_file, JSON files of
    {question id: {"subject": a profiled subject, "mode": solve | aids | rewrite}}. Their subject and mode win
    over the taxonomy's and the solution kind's (owner 2026-12-04: Extra.zip, with JEE and Thomas' review
    questions on prompts of their own)."""
    out: dict[int, dict] = {}
    for f in scfg(cfg).get("assignments_file") or ():
        path = REPO_DIR / f
        if path.exists():
            out.update({int(k): v for k, v in json.loads(path.read_text(encoding="utf-8")).items()})
    return out


# --- scope ----------------------------------------------------------------------------


def scope_rows(cfg: dict, app, ours: set[int] = frozenset()) -> list[dict]:
    """Every question of a profiled subject with its mode: solve questions first (they have no
    worked solution of their own yet), then aids, each in subject order (config order) and
    question id. A solve question that already has a generated solution is left out unless
    it is in `ours` (it got that solution from this run)."""
    s = scfg(cfg)
    order = {name: i for i, name in enumerate(s["profiles"])}
    solve_kinds, aids_kinds = set(s.get("solve_kinds") or ()), set(s.get("aids_kinds") or ())
    hold = set(s.get("hold_ids") or ())  # held for the owner (statement needs data it does not give, or is garbled)
    # maths subjects: run_sub.py solves them; here they only get aids for the source's own solution (owner 2026-11-23),
    # and no aids for questions too easy to need them ("Don't add aids for extremely easy questions, like the SOA ones")
    aids_only = set(s.get("aids_only") or ())
    skip_src, skip_ids = set(s.get("aids_skip_sources") or ()), set(s.get("aids_skip_ids") or ())
    sub_solves = set(run_sub.assigned(cfg)) if aids_only else set()  # run_sub solves these whatever their solution
    route = routed(cfg)
    out = []
    for r in app.execute("SELECT question_id, source, topic, branch, subtopic, type, latexcode, solution, "
                         "generated_solution FROM questions ORDER BY question_id"):
        a = route.get(r["question_id"])
        subject = a["subject"] if a else subjects.subject_of(dict(r))
        if subject not in order or r["question_id"] in hold:
            continue
        kind = run_sub.solution_kind(r["solution"])
        mode = "solve" if kind in solve_kinds else "aids" if kind in aids_kinds else None
        if a:
            mode = a["mode"]
            if mode in ("solve", "rewrite") and not is_blank(r["generated_solution"]) and r["question_id"] not in ours:
                continue
            images, figure = subjects.attachments(cfg, dict(r), mode)
            out.append({"id": r["question_id"], "source": r["source"], "subject": subject, "mode": mode, "kind": kind,
                        "type": r["type"], "figure": figure, "images": len(images)})
            continue
        if subject in aids_only and (mode == "solve" or r["question_id"] in sub_solves
                                     or (not is_blank(r["generated_solution"]) and r["question_id"] not in ours)):
            continue  # a generated solution (or the one run_sub will write) carries hints and takeaways
        if mode == "aids" and (r["source"] in skip_src or r["question_id"] in skip_ids) and r["question_id"] not in ours:
            continue
        if mode is None or (mode == "solve" and not is_blank(r["generated_solution"]) and r["question_id"] not in ours):
            continue
        images, figure = subjects.attachments(cfg, dict(r), mode)
        out.append({"id": r["question_id"], "source": r["source"], "subject": subject, "mode": mode, "kind": kind,
                    "type": r["type"], "figure": figure, "images": len(images)})
    # an import's routed rows after the rest, by question id: the import inserted them in the owner's priority order
    # (owner 2026-12-04), whatever their mode and subject
    out.sort(key=lambda x: (x["id"] in route, x["id"] if x["id"] in route else 0, x["mode"] != "solve",
                            x["mode"] != "rewrite", order[x["subject"]], x["id"]))
    return out


def candidates(cfg: dict, app, pc, ids: list[int] | None = None) -> list[dict]:
    """Unfinished questions in order: retries first, then the rest. A status row written by the
    math run (mode NULL) is never touched, nor one that went to the review solve (adjudicate)."""
    status = {r["question_id"]: r for r in pc.execute("SELECT * FROM status")}
    rows = scope_rows(cfg, app, {q for q, r in status.items() if r["mode"] is not None})
    if ids:
        want = set(ids)
        rows = [x for x in rows if x["id"] in want]
        missing = want - {x["id"] for x in rows}
        if missing:
            raise SystemExit(f"not in the subjects' scope: {sorted(missing)}")
    retry, fresh = [], []
    gone = queued_deletions(pc)  # queued for deletion (over the output limit): never sent again
    for x in rows:
        r = status.get(x["id"])
        if x["id"] in gone:
            continue
        if r is not None and r["mode"] is not None and r["status"] == "skipped_image" and not x["figure"]:
            fresh.append(x)  # skipped before config.attach_images: now it goes with its images
            continue
        if r is not None and (r["mode"] is None or r["review_from"] is not None
                              or r["status"] in ("submitted", "received", "skipped_image") or is_done(r)):
            continue
        (retry if r is not None and r["status"] == "retry" else fresh).append(x)
    return retry + fresh


def plan_attempt(pc, qid: int) -> tuple[int, dict | None]:
    row = get_status(pc, qid)
    attempt = (int(row["attempts"]) if row else 0) + 1
    fb = q_dir(qid) / f"feedback_{attempt}.json"
    return attempt, (read_json(fb) if (row is not None and row["status"] == "retry" and fb.exists()) else None)


def uses_tools(cfg: dict, subject: str, mode: str) -> bool:
    """Tools mode (config.tools, owner 2026-11-21): the solver gets the calc tool to check its work
    in the subjects and modes listed there."""
    t = run_sub.tools_cfg(cfg)
    return bool(t.get("enabled")) and subject in (t.get("subjects") or ()) and mode in (t.get("modes") or ("solve",))


# solve.md's rule for solves without the tool, and what tools mode says instead (owner 2026-11-23: the solver
# had the tool but the prompt told it "You have no tools here", so re-solves often made no call)
NO_TOOLS_RULE = "- You have no tools here: do every calculation in the reply itself."
TOOLS_RULE = ("- Check every calculation with your python tool (described at the end), and still write all the working "
              "in the reply itself.")


def system_file(cfg: dict, mode: str, subject: str, tools: bool = False) -> tuple[Path, str]:
    text = subjects.system_prompt(cfg, mode, subject)
    if tools and NO_TOOLS_RULE in text:
        text = text.replace(NO_TOOLS_RULE, TOOLS_RULE)
    if tools:  # the subject's prompt, then how to use the calc tool, then the profile's own tool notes (## tools)
        text = text.rstrip() + "\n\n" + read_text(REPO_DIR / run_sub.tools_cfg(cfg).get("prompt", "pipeline/prompts/subject/tools.md")).strip() + "\n"
        extra = subjects.load_profile(cfg, subject).get("tools")
        if extra:
            text += "\n" + extra.strip() + "\n"
    run_sub.SUB_CWD.mkdir(parents=True, exist_ok=True)
    path = run_sub.SUB_CWD.parent / f".amplify-subject-{mode}-{scfg(cfg)['profiles'][subject]}{'-tools' if tools else ''}.txt"
    path.write_bytes(text.encode("utf-8"))
    return path, text


# --- verify ---------------------------------------------------------------------------


def verify(cfg: dict, app, pc, quiet: bool = False, review: bool = False, accept: bool = False) -> dict:
    """run_sub's request check on one question of each mode with the subjects' prompts (with
    review, one review solve with the review model and effort): the request must pass every check
    and Claude Code's wrapping must be one the owner accepted."""
    ccfg = call_cfg(cfg, review)
    picks: dict[str, dict] = {}
    pool = [dict(x, mode="solve") for x in review_rows(cfg, app, pc)] if review else []
    for x in pool or candidates(cfg, app, pc) or scope_rows(cfg, app):
        if not x["figure"]:  # one question of each mode, and one with images of each mode when sent (each with and without tools)
            tools = uses_tools(cfg, x["subject"], x["mode"])
            picks.setdefault(x["mode"] + (" with images" if x["images"] else "") + (" with tools" if tools else ""), x)
    if not review and run_sub.tools_cfg(cfg).get("enabled") and not any(k.endswith("with tools") for k in picks):
        # tools mode on but nothing waiting uses it: check (and let the owner accept) its wrapping on a solved question
        ours = {r[0] for r in pc.execute("SELECT question_id FROM status WHERE mode IS NOT NULL")}
        x = next((x for x in scope_rows(cfg, app, ours) if not x["figure"] and not x["images"]
                  and uses_tools(cfg, x["subject"], x["mode"])), None)
        if x is not None:
            picks[x["mode"] + " with tools"] = x
    if not picks:
        raise SystemExit("no question to verify with")
    accepted = run_sub.accepted_fingerprints(pc)
    reports = []
    for x in picks.values():
        mode = x["mode"]
        q = fetch_question(app, x["id"])
        tools = uses_tools(cfg, x["subject"], mode)
        path, system = system_file(cfg, mode, x["subject"], tools)
        text = subjects.user_text(q, mode, None, cfg)
        images, _skip = subjects.attachments(cfg, q, mode)
        effort = scfg(cfg)["review_effort"] if review else effort_for(cfg, mode)
        captured, out = run_sub.capture_request(ccfg, path, text, effort, images, tools)
        rep = run_sub.check_request(ccfg, system, text, effort, captured, out, set(), images, tools)
        rep.update(question_id=x["id"], mode=mode, effort=effort, images=len(images), tools=tools,
                   claude_code_version=rep["init"].get("claude_code_version"),
                   accepted=rep["fingerprint"] in accepted)
        reports.append(rep)
    if accept:  # the owner's acceptance of this wrapping, stored as run_sub.py verify --accept stores it
        if not all(r["ok"] for r in reports):
            raise SystemExit("refusing --accept: the request failed a check")
        summary = {"at": now_iso(), "ok": True, "fingerprint": reports[0]["fingerprint"], "accepted": True,
                   "source": "run_subjects.py verify" + (" --review" if review else ""),
                   "reports": [{k: v for k, v in r.items() if k != "init"} for r in reports]}
        pc.execute("INSERT INTO sub_verifications (created_at, claude_code_version, fingerprint, ok, accepted, report_json) "
                   "VALUES (?,?,?,?,?,?)", (now_iso(), reports[0]["claude_code_version"], reports[0]["fingerprint"], 1, 1,
                                            json.dumps(summary)))
        pc.commit()
        for r in reports:
            r["accepted"] = True
    ok = all(r["ok"] and r["accepted"] for r in reports)
    if not quiet:
        for r in reports:
            print(f"question {r['question_id']} ({r['mode']}, {r['effort']} effort"
                  f"{', ' + str(r['images']) + ' image(s)' if r['images'] else ''}): "
                  f"{'ok' if r['ok'] else 'FAILED'}; wrapping {(r['fingerprint'] or '')[:16]} "
                  f"{'accepted' if r['accepted'] else 'NOT accepted (run_sub.py verify --accept after review)'}")
            for name, good, detail in r["checks"]:
                if not good:
                    print(f"  FAIL {name}  [{detail}]")
    return {"ok": ok, "claude_code_version": reports[0]["claude_code_version"], "reports": reports}


# --- solve ----------------------------------------------------------------------------


def tiebreak_rows(cfg: dict, app, pc, ids: list[int] | None = None) -> list[dict]:
    """Solve questions whose solves disagreed with the stored answer and that have no tie-break yet:
    those sent to human review for it (after two solves, or after one when recheck_answers.py
    --requeue found an accepted reply disagreeing under the tightened check), and second attempts
    received but not judged whose reply is well formed and still disagrees (checked here without
    the PDF and web compiles)."""
    status = {r["question_id"]: r for r in pc.execute("SELECT * FROM status WHERE mode IN ('solve', 'rewrite') "
                                                      "AND tiebreak=0 AND review_from IS NULL")}
    rows = {x["id"]: x for x in scope_rows(cfg, app, set(status))}
    # owner 2026-12-04 ("Implement 2", config.subjects.mismatch_to_tiebreak): a first solve that disagrees
    # goes straight to the tie-break, so a received first attempt is checked here as a second one was
    first = 1 if scfg(cfg).get("mismatch_to_tiebreak") else 2
    gone = queued_deletions(pc)
    out = []
    for qid, r in sorted(status.items()):
        if (ids and qid not in ids) or qid not in rows or int(r["attempts"] or 0) < 1 or qid in gone:
            continue
        if r["status"] == "needs_human_review" and r["answer_mismatch"]:
            out.append(dict(rows[qid], mode="solve"))
        elif r["status"] == "received" and int(r["attempts"]) >= first:
            q = fetch_question(app, qid)
            stored = None if is_blank(q["answer"], cfg["empty_answer_sentinels"]) else q["answer"]
            res = subjects.validate_reply(qid, read_text(q_dir(qid) / f"solver_{r['attempts']}.tex"), cfg, q, r["mode"],
                                          stored, compile_checks=False)
            if res["ok"] and res.get("answer_mismatch"):
                out.append(dict(rows[qid], mode="solve"))
    return out


def review_rows(cfg: dict, app, pc, ids: list[int] | None = None, noisy_keys: bool = False) -> list[dict]:
    """Questions for the review solve that replaces human review (config.subjects.review_*), as
    solve-mode questions: every subject question in human review that has not had it (or whose
    review request never came back), except one still waiting for its tie-break, and review solves
    the checks sent back (retry) or whose request failed (pending). With noisy_keys, the questions
    waiting for their tie-break are taken too (owner 2026-11-25: "go ahead with fable high solves for
    the noisy keys": the review solve decides them instead of the tie-break)."""
    status = {r["question_id"]: r for r in pc.execute(
        "SELECT * FROM status WHERE mode IS NOT NULL AND status IN ('needs_human_review', 'retry', 'pending')")}
    rows = {x["id"]: x for x in scope_rows(cfg, app, set(status))}
    waiting = set() if noisy_keys else {x["id"] for x in tiebreak_rows(cfg, app, pc, ids)}
    waiting |= queued_deletions(pc)  # queued for deletion (over the output limit): never sent again
    out = []
    for qid, r in sorted(status.items()):
        if (ids and qid not in ids) or qid not in rows or qid in waiting:
            continue
        rf = r["review_from"]
        if r["status"] == "needs_human_review":
            take = rf is None or int(r["attempts"] or 0) < rf
        else:
            take = rf is not None
        if take:
            out.append(dict(rows[qid], mode="solve"))
    return out


def solve(cfg: dict, app, pc, n: int | None, ids: list[int] | None, workers: int | None, wait_on_limit: bool,
          force_unlock: bool, tiebreak: bool = False, review: bool = False, noisy_keys: bool = False) -> None:
    """Send the unfinished questions; with tiebreak, a third solve at config.subjects.tiebreak_effort
    for the questions tiebreak_rows names; with review, the review solve (config.subjects.review_model
    at review_effort, solve mode) for the questions review_rows names. Neither sends the stored answer.
    Accounts rotate as in run_sub.py (owner 2026-11-21: "port the rotation"; rules of 2026-12-04): one account
    at a time from pipeline/accounts.json, moving on after its share of a five-hour window or at a stop, to the
    next by priority (run_sub.pick_account). Only one of the solvers runs at a time, so no two accounts ever
    serve together."""
    for other in (run_sub.LOCK, run_sub.CLASSIFY_LOCK):
        if other.exists():
            raise SystemExit(f"another run holds {other.as_posix()} (pid {other.read_text().strip()}): one at a time, "
                             "so that only one account serves; wait for it or remove a stale lock")
    rotation = [a for a in run_sub.load_accounts() if a.get("enabled", True) and run_sub.account_id(a)]
    if rotation:  # account rotation: the request check runs under the first account in serving order
        run_sub._ACTIVE_DIR[0] = str(Path(rotation[0]["dir"]))
    pre = verify(cfg, app, pc, quiet=True, review=review)
    if not pre["ok"]:
        raise SystemExit("the request check failed or the wrapping is not accepted; run `run_subjects.py verify`")
    version = pre["claude_code_version"]
    ccfg = call_cfg(cfg, review)
    if LOCK.exists() and not force_unlock:
        raise SystemExit(f"{LOCK.as_posix()} exists: another solve may be running (pid {LOCK.read_text().strip()})")
    LOCK.write_text(str(os.getpid()))
    if review:
        queue = review_rows(cfg, app, pc, ids, noisy_keys)
    else:
        queue = tiebreak_rows(cfg, app, pc, ids) if tiebreak else candidates(cfg, app, pc, ids)
    if n is not None:
        queue = queue[:n]
    limit = workers or int(scfg(cfg).get("workers", 4))
    files: dict[tuple[str, str, bool], Path] = {}  # (mode, subject, tools mode)
    print(json.dumps({"questions": len(queue), "workers": limit, "claude_code_version": version,
                      "model": ccfg["solver"]["model"], "modes": dict(Counter(x["mode"] for x in queue)),
                      "prompt_version": ccfg["prompt_version"], **({"tiebreak": True} if tiebreak else {}),
                      **({"review": True} if review else {})}), flush=True)
    summary: Counter = Counter()
    t0 = time.time()
    stop_reason = None
    paused_until = None  # the reset time of the limit that stopped the run (kept until the wait)
    run_sub.keep_awake(True)
    try:
        with ThreadPoolExecutor(max_workers=limit) as ex:
            running: dict = {}
            model = ccfg["solver"]["model"]
            cap = run_sub.UsageCap((cfg.get("subscription") or {}).get("usage_cap") or {}, run_sub.LOGIN_FILE,
                                   run_sub.CAP_STATE, run_sub.ACCOUNT_FILE)
            started: dict = {}
            account_of: dict = {}  # the account each running reply started under
            no_repair: set[int] = set()  # questions whose repair call was not used: the full re-solve next
            active = None  # account rotation (as run_sub.solve): the accounts file's entry in use
            name_of: dict[str, str] = {}  # account -> its name in the accounts file
            if rotation:
                active = run_sub.pick_account(run_sub.load_accounts(), cap, [model])[0] or rotation[0]
                run_sub.use_account(active, cap)
                name_of[cap.account] = active["name"]
                print(json.dumps({"rotation": [a["name"] for a in rotation], "account": active["name"],
                                  "picked": cap.rank_note(cap.account), "at": now_iso()}), flush=True)
            seen_list = run_sub.accounts_mtime()  # an edit of the accounts file (order, on/off) applies from then on
            tried: set[str] = set()  # accounts left since the last question went out: not taken again before a wait
            move_to = None  # an account to move to once the replies still running are done, or at handover_wait_min
            move_since = None  # when that move was asked (run_sub.handover_due)
            move_why = "serving order"
            off = False  # the active account is turned off and no other is free
            repick = False

            def flying() -> list[tuple[str, float]]:
                return [(model, started[f]) for f in running if account_of[f] == cap.account]

            def rotate_to(a: dict, why: str, left: int = 0) -> None:
                nonlocal active
                before = active["name"]
                picked = cap.rank_note(run_sub.account_id(a) or "")
                run_sub.use_account(a, cap)
                active, name_of[cap.account] = a, a["name"]
                print(json.dumps({"rotate": {"from": before, "to": a["name"], "why": why, "picked": picked,
                                             **({"left_running": left} if left else {})},
                                  "account": cap.account, "at": now_iso()}), flush=True)

            while queue or running:
                if cap.login_changed():
                    print(json.dumps({"login": "changed", "account": cap.account, "at": now_iso()}), flush=True)
                if rotation:
                    if run_sub.accounts_mtime() != seen_list:  # the owner edited the list: its order applies from now
                        seen_list, repick = run_sub.accounts_mtime(), True
                    if repick:  # the account in use if it is still on and free, else the next by priority; a move
                        repick = False  # waits for the running replies, at most handover_wait_min
                        listed = run_sub.load_accounts()
                        keep = None if cap.stint_due([m for m, _ in flying()]) else active["name"]
                        a = run_sub.pick_account(listed, cap, [model], prefer=keep)[0]
                        off = a is None and not any(x["name"] == active["name"] and x.get("enabled", True) for x in listed)
                        move_to = a if a is not None and a["name"] != active["name"] else None
                        move_why = "priority"
                        if move_to is not None and running:
                            print(json.dumps({"rotate_when_done": move_to["name"], "running": len(running)}), flush=True)
                    if move_to is None and queue and stop_reason is None and not off:  # rule 1: its share served
                        move_to = run_sub.share_move(cap, active, [model], [m for m, _ in flying()])
                        if move_to is not None:
                            move_why = run_sub.share_why(cap, active)
                            print(json.dumps({"rotate_when_done": move_to["name"], "running": len(running),
                                              "why": move_why}), flush=True)
                    if move_to is None:
                        move_since = None
                    elif move_since is None:
                        move_since = time.time()
                    if move_to is not None and (not running or (stop_reason is None and run_sub.handover_due(cap, move_since))):
                        rotate_to(move_to, move_why, left=len(running))  # those left finish on the account before
                        move_to = move_since = None
                if queue and stop_reason is None and move_to is None and not off and cap.probe_due(model, flying()):
                    got = run_sub.read_usage(ccfg, model, version, cap, run_sub.SUB_CWD.parent)
                    if got["kind"] == "limited":
                        stop_reason, paused_until = "usage limit: " + got["why"], got.get("resets_at")
                    elif got["kind"] == "stop":
                        stop_reason, wait_on_limit = got["why"], False
                while (queue and stop_reason is None and move_to is None and not off and len(running) < limit
                       and cap.allows(model, flying())):
                    x = queue.pop(0)
                    qid, mode = x["id"], x["mode"]
                    q = fetch_question(app, qid)
                    images, figure = subjects.attachments(cfg, q, mode)
                    if figure:  # a figure that cannot go with the question: not sent
                        upsert_status(pc, qid, status="skipped_image", note=figure, mode=mode, subject=x["subject"],
                                      prompt_version=ccfg["prompt_version"])
                        log_event(pc, qid, "skip", figure)
                        summary["skipped_image"] += 1
                        continue
                    tools = uses_tools(cfg, x["subject"], mode)
                    if (mode, x["subject"], tools) not in files:
                        files[(mode, x["subject"], tools)] = system_file(cfg, mode, x["subject"], tools)[0]
                    attempt, feedback = plan_attempt(pc, qid)
                    extra = {"tiebreak": 1} if tiebreak else {}
                    if review:
                        effort = scfg(cfg)["review_effort"]
                        if get_status(pc, qid)["review_from"] is None:
                            extra["review_from"] = attempt
                    else:
                        effort = scfg(cfg)["tiebreak_effort"] if tiebreak else effort_for(cfg, mode)
                    upsert_status(pc, qid, mode=mode, subject=x["subject"], **extra)
                    # a format rejection: the repaired reply, not a full re-solve (repair.py, owner 2026-12-04)
                    fix = None if qid in no_repair else repair.plan(cfg, app, pc, qid, feedback, mode)
                    if fix == "local":
                        run_sub.store_local_repair(pc, ccfg, qid, attempt, effort, feedback)
                        summary["repaired_locally"] += 1
                        print(json.dumps({"question_id": qid, "mode": mode, "attempt": attempt,
                                          "outcome": "repaired locally"}), flush=True)
                        continue
                    text = (repair.message(subjects.user_text(q, mode, None, cfg), feedback) if fix == "call"
                            else subjects.user_text(q, mode, feedback, cfg))
                    fut = ex.submit(run_sub.call_claude, ccfg, files[(mode, x["subject"], tools)],
                                    text, repair.effort(cfg) if fix == "call" else effort, None, images,
                                    q_dir(qid) / f"tools_{attempt}.jsonl" if tools else None)
                    running[fut] = (x, attempt, effort, [name for name, _ in images], feedback if fix == "call" else None)
                    started[fut], account_of[fut] = time.time(), cap.account
                    tried.clear()
                if rotation and queue and running and stop_reason is None and move_to is None and not off:
                    move_to = run_sub.tail_move(cap, active, [model])  # as run_sub.solve
                    if move_to is not None:
                        move_why = f"{active['name']} has room for fewer than {cap.room} replies at once"
                        print(json.dumps({"rotate_when_done": move_to["name"], "running": len(running), "why": move_why}), flush=True)
                if not running:
                    if not queue:
                        break
                    if stop_reason is None:  # (a limit a probe found falls through to the move or the wait below)
                        held = cap.held_until(model)
                        if off:
                            held = (time.time() + 300, f"{active['name']} is turned off and no other account is free")
                        if not held:
                            break
                        paused_until, why = held  # the usage cap: wait as for a usage limit (with rotation: move on first)
                        stop_reason = "usage limit: " + why
                if move_to is not None and move_since is None:
                    move_since = time.time()
                done = (wait(running, timeout=run_sub.handover_timeout(cap, move_since if move_to is not None else None),
                             return_when=FIRST_COMPLETED)[0] if running else set())
                for fut in done:
                    x, attempt, effort, names, fixing = running.pop(fut)
                    qid, mode = x["id"], x["mode"]
                    out = fut.result()
                    info = run_sub.interpret(out, ccfg, version)
                    kind = info["kind"]
                    readings = run_sub.usage_readings(out)
                    info["account_usage"] = readings
                    tokens = int(((info.get("result") or {}).get("usage") or {}).get("output_tokens") or 0) if kind == "ok" else 0
                    acct_of_reply = account_of.pop(fut)
                    cap.record(model, started.pop(fut), time.time(), readings,
                               run_sub.spent_usd(out, info, cap.usd_per_token()), tokens, acct_of_reply)
                    raw = run_sub.save_failure(qid, attempt, out, info) if kind in ("error", "stop", "cut") else None
                    if fixing is not None and kind in ("ok", "cut"):  # a repair call
                        got = repair.merge(cfg, app, pc, qid, mode, fixing, info["text"]) if kind == "ok" else None
                        if got is not None:
                            info["text"] = got["text"]
                            run_sub.store(pc, ccfg, qid, attempt, effort, info, out.get("seconds", 0), names, got["meta"])
                            summary["repaired"] += 1
                        else:
                            run_sub.store_repair_failed(pc, qid, attempt, info, repair.effort(cfg),
                                                        "cut off" if kind == "cut" else "sections did not fit or failed the checks")
                            no_repair.add(qid)
                            queue.insert(0, x)  # the full re-solve, in the same attempt
                            summary["repair_not_used"] += 1
                    elif kind in ("ok", "cut"):
                        run_sub.store(pc, ccfg, qid, attempt, effort, info, out.get("seconds", 0), names)
                        if run_sub.over_output_limit(cfg, info, effort):  # owner 2026-12-04: deleted, not retried
                            queue_deletion(pc, qid, f"reply cut off at the {run_sub.max_tokens_for(cfg, effort)} "
                                                    "output token limit")
                            summary["queued_for_deletion"] += 1
                        summary["received" if kind == "ok" else info["result"]["stop_reason"]] += 1
                    elif kind == "limited":
                        queue.insert(0, x)  # the same row, mode included, goes again after the wait
                        summary["limited"] += 1
                        if stop_reason is None and acct_of_reply == cap.account:  # one left running on the account
                            stop_reason = "usage limit: " + info["why"]          # before: that one's limit, not this one's
                            paused_until = info.get("resets_at")
                    elif kind == "stop":
                        queue.insert(0, x)
                        stop_reason = info["why"]
                        wait_on_limit = False
                    else:
                        summary[run_sub.api_failure(pc, ccfg, qid, attempt, info["why"])] += 1
                    print(json.dumps({"question_id": qid, "mode": mode, "attempt": attempt, "outcome": kind,
                                      **({"account": name_of.get(acct_of_reply)} if rotation else {}),
                                      **({"tool_calls": info["tool_calls"]} if info.get("tool_calls") is not None else {}),
                                      "seconds": out.get("seconds"), **({"why": info["why"]} if kind != "ok" else {}),
                                      **({"raw": raw} if raw else {}),
                                      **({"usage": {w: u for w, (u, _) in readings.items()}} if readings else {}),
                                      "elapsed_min": round((time.time() - t0) / 60, 1), **summary}), flush=True)
                if stop_reason and not running:
                    if wait_on_limit and stop_reason.startswith("usage limit") and queue:
                        until = float(paused_until) if paused_until else time.time() + 900
                        if rotation:  # the next free account by priority, before any wait
                            a, hold = run_sub.pick_account(run_sub.load_accounts(), cap, [model],
                                                           skip=tried | {active["name"]})
                            if a is not None:
                                tried.add(active["name"])
                                rotate_to(a, stop_reason)
                                stop_reason = paused_until = None
                                off = False
                                continue
                            if hold:  # every account is held: wait for the first to free
                                until = min(until, hold[0])
                        secs = max(60, min(int(until - time.time()) + 120, 1020))  # short polls catch a /login switch
                        print(f"{stop_reason}; waiting {secs // 60} min, then continuing", flush=True)
                        deadline = time.time() + secs
                        while time.time() < deadline:  # by the clock: one long sleep does not count time the machine sleeps
                            time.sleep(min(60, max(1, deadline - time.time())))
                            if cap.login_changed():
                                print(json.dumps({"login": "changed", "account": cap.account, "at": now_iso()}), flush=True)
                                break
                            if rotation and run_sub.accounts_mtime() != seen_list:
                                break
                        stop_reason = paused_until = None
                        tried.clear()
                        repick = bool(rotation)
                        continue
                    break
    finally:
        run_sub.keep_awake(False)
        LOCK.unlink(missing_ok=True)
        write_progress(pc)
    print(json.dumps({"finished": now_iso(), "stopped": stop_reason, "left_in_this_run": len(queue), **summary,
                      "next": "run.py judge (on the judging machine: remote_judge.py export, run, import)"}), flush=True)


# --- status / queue / pilot -----------------------------------------------------------


def status(cfg: dict, app, pc) -> None:
    st = {r["question_id"]: r for r in pc.execute("SELECT * FROM status WHERE mode IS NOT NULL")}
    per: dict[tuple[str, str], Counter] = {}
    for x in scope_rows(cfg, app, set(st)):
        c = per.setdefault((x["subject"], x["mode"]), Counter())
        c["total"] += 1
        r = st.get(x["id"])
        if x["figure"] and r is None:
            c["figure"] += 1
        elif r is None:
            c["todo"] += 1
        elif r["status"] == "skipped_image" and not x["figure"]:
            c["images"] += 1  # skipped before config.attach_images; goes with its images now
        else:
            c[r["status"]] += 1
    cols = ("total", "todo", "images", "figure", "received", "retry", "passed", "needs_human_review", "skipped_image")
    print(f"{'subject':42} {'mode':5} " + " ".join(f"{c[:8]:>8}" for c in cols))
    for (s, m), c in per.items():
        print(f"{s[:42]:42} {m:5} " + " ".join(f"{c[k]:>8}" for k in cols))


def pilot_ids(cfg: dict, app, subject: str, k_solve: int, k_aids: int, seed: int = 7) -> list[int]:
    """A spread over question types for a pilot: solve questions by type (multiple choice,
    descriptive, numerical, several parts), including some with a stored source answer, and
    a few aids questions."""
    rows = [x for x in scope_rows(cfg, app) if x["subject"] == subject and not x["figure"]]
    rng = random.Random(seed)
    tex = {x["id"]: fetch_question(app, x["id"]) for x in rows}

    def multi(x) -> bool:
        return x["type"] != "objective" and "\\begin{enumerate}" in tex[x["id"]]["latexcode"]

    def has_answer(x) -> bool:
        return not is_blank(tex[x["id"]]["answer"], cfg["empty_answer_sentinels"])

    solve = [x for x in rows if x["mode"] == "solve"]
    groups = [
        [x for x in solve if x["type"] == "objective"],
        [x for x in solve if x["type"] == "explanation/reasoning" and not multi(x)],
        [x for x in solve if x["type"] == "numerical" and not multi(x) and has_answer(x)],
        [x for x in solve if x["type"] == "numerical" and not multi(x) and not has_answer(x)],
        [x for x in solve if multi(x)],
        [x for x in solve if x["kind"] == "missing"],
    ]
    share = [0.25, 0.25, 0.15, 0.1, 0.2, 0.05]
    picked: list[int] = []
    for g, f in zip(groups, share):
        pool = [x["id"] for x in g if x["id"] not in picked]
        picked += rng.sample(pool, min(len(pool), max(1, round(k_solve * f))))
    aids = [x["id"] for x in rows if x["mode"] == "aids"]
    picked += rng.sample(aids, min(len(aids), k_aids))
    return sorted(set(picked))


# --- precheck / review ----------------------------------------------------------------


def latest_reply(qid: int) -> tuple[int, str] | None:
    d = OUTPUTS_DIR / str(qid)
    tries = sorted(d.glob("solver_*.tex"), key=lambda p: int(p.stem.split("_")[1])) if d.exists() else []
    return (int(tries[-1].stem.split("_")[1]), read_text(tries[-1])) if tries else None


def reviewed_ids(pc, ids: list[int] | None) -> list[int]:
    if ids:
        return ids
    return [r[0] for r in pc.execute("SELECT question_id FROM status WHERE mode IS NOT NULL ORDER BY question_id")]


def precheck(cfg: dict, app, pc, ids: list[int] | None) -> dict[int, dict]:
    """subjects.validate_reply without the PDF and web compiles (those run on the judging
    machine): structure, answer key, LaTeX rules, lengths, hint leaks, the stored answer."""
    out: dict[int, dict] = {}
    for qid in reviewed_ids(pc, ids):
        row = get_status(pc, qid)
        got = latest_reply(qid)
        if row is None or got is None or row["mode"] is None:
            continue
        q = fetch_question(app, qid)
        stored = None if is_blank(q["answer"], cfg["empty_answer_sentinels"]) else q["answer"]
        res = subjects.validate_reply(qid, got[1], cfg, q, row["mode"], stored, compile_checks=False)
        res["attempt"] = got[0]
        out[qid] = res
        print(json.dumps({"question_id": qid, "mode": row["mode"], "ok": res["ok"], "hint_ok": res["hint_ok"],
                          "hint_tiers": f"{res.get('hint_tiers_ok', 0)}/{res.get('hint_tiers', 0)}",
                          "mismatch": res.get("mismatch"), "book_problem": res.get("book_problem"),
                          "errors": res["errors"][:4], "hint_errors": res["hint_errors"][:3]}, ensure_ascii=False))
    print(json.dumps({"prechecked": len(out), "ok": sum(r["ok"] for r in out.values()),
                      "hint_ok": sum(r["hint_ok"] for r in out.values()),
                      "mismatch": sum(bool(r.get("mismatch")) for r in out.values()),
                      "book_flagged": sum(bool(r.get("book_problem")) for r in out.values())}))
    return out


PAGE_HEAD = """<!doctype html><html><head><meta charset="utf-8"><title>Subject pilot review</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>
<style>
body{font:15px/1.55 system-ui,sans-serif;max-width:980px;margin:0 auto;padding:16px;background:#fafafa;color:#222}
section{background:#fff;border:1px solid #ddd;border-radius:8px;padding:14px 18px;margin:18px 0}
h2{font-size:17px;margin:0 0 6px} h3{font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:#666;margin:16px 0 4px}
.meta{color:#666;font-size:13px} .bad{color:#b00020} .ok{color:#137333} pre{white-space:pre-wrap;font-size:13px;background:#f4f4f4;padding:8px;border-radius:6px}
.book{border-left:3px solid #aaa;padding-left:10px;color:#333} nav a{margin-right:8px}
</style></head><body>"""
PAGE_TAIL = """<script>
document.addEventListener("DOMContentLoaded",()=>renderMathInElement(document.body,{delimiters:[
{left:"\\\\[",right:"\\\\]",display:true},{left:"\\\\(",right:"\\\\)",display:false},
{left:"$$",right:"$$",display:true},{left:"$",right:"$",display:false}],throwOnError:false}));
</script></body></html>"""


def tex_html(s: str | None, tex_dir: Path | None = None) -> str:
    """Rough LaTeX-to-HTML for reading: text commands and lists converted, math left to KaTeX, and
    with tex_dir each \\includegraphics shown as the image file it names."""
    import re

    if not s:
        return "<i>(none)</i>"
    t = html.escape(s, quote=False)
    if tex_dir is not None:
        def img(m: re.Match) -> str:
            p = resolve_image(m.group(1), tex_dir)
            return f'<img src="{p.as_uri()}" style="max-width:100%;display:block">' if p else m.group(0)
        t = IMG_RE.sub(img, t)
    t = re.sub(r"\\textbf\{([^{}]*)\}", r"<b>\1</b>", t)
    t = re.sub(r"\\(?:textit|emph)\{([^{}]*)\}", r"<i>\1</i>", t)
    t = re.sub(r"\\begin\{itemize\}", "<ul>", t)
    t = re.sub(r"\\end\{itemize\}", "</ul>", t)
    t = re.sub(r"\\begin\{enumerate\}(\[[^\]]*\])?", "<ol>", t)
    t = re.sub(r"\\end\{enumerate\}", "</ol>", t)
    t = re.sub(r"\\item\s*", "<li>", t)
    t = re.sub(r"\\(?:medskip|noindent|hfill|smallskip|bigskip)\b", "", t)
    t = re.sub(r"\n\s*\n", "</p><p>", t)
    return f"<p>{t}</p>"


def review(cfg: dict, app, pc, ids: list[int] | None, name: str) -> Path:
    checks = precheck(cfg, app, pc, ids)
    blocks = []
    for qid, res in checks.items():
        row = get_status(pc, qid)
        q = fetch_question(app, qid)
        parts, _ = subjects.parse_reply(read_text(q_dir(qid) / f"solver_{res['attempt']}.tex"), row["mode"])
        verdict = (f"<span class=ok>checks pass</span>" if res["ok"] else
                   "<span class=bad>checks fail: " + html.escape("; ".join(res["errors"])[:600]) + "</span>")
        extra = []
        if res.get("mismatch"):
            extra.append(f"<span class=bad>differs from the stored answer: {html.escape(res['mismatch'])}</span>")
        if res.get("book_problem"):
            extra.append(f"<span class=bad>book check: {html.escape(res['book_problem'])}</span>")
        if res["hint_errors"]:
            extra.append("<span class=bad>hint: " + html.escape("; ".join(res["hint_errors"])) + "</span>")
        resp = read_json(q_dir(qid) / f"response_{res['attempt']}.json")
        out_tok = (resp.get("usage") or {}).get("output_tokens")
        b = [f"<section id=q{qid}><h2>{qid} &middot; {html.escape(row['mode'])} &middot; {html.escape(q['type'] or '')}</h2>",
             f"<div class=meta>{html.escape(q['source'] or '')} &middot; {html.escape(q['topic'])} / {html.escape(q['branch'])} / "
             f"{html.escape(q['subtopic'])} &middot; attempt {res['attempt']} &middot; {out_tok} output tokens</div>",
             f"<div>{verdict}</div>", *[f"<div>{e}</div>" for e in extra],
             "<h3>Question</h3>", tex_html(q["latexcode"], teximages_dir(cfg))]
        if not is_blank(q["answer"], cfg["empty_answer_sentinels"]):
            b += ["<h3>Stored answer (source)</h3>", tex_html(q["answer"])]
        if parts:
            if row["mode"] == "aids":
                b += ["<h3>Book solution (kept as is)</h3>", f"<div class=book>{tex_html(q['solution'], teximages_dir(cfg))}</div>",
                      "<h3>Book check</h3>", html.escape(parts["book_check"])]
            else:
                b += ["<h3>Solution</h3>", tex_html(parts["solution"]),
                      "<h3>" + html.escape(subjects.load_profile(cfg, row["subject"])["notes_title"]) + "</h3>",
                      tex_html(parts["notes"])]
            b += ["<h3>Takeaways</h3>", tex_html(parts["takeaways"]),
                  "<h3>Answer key (as the quiz will grade it)</h3>",
                  f"<pre>{html.escape(json.dumps(res.get('answer_key'), indent=1, ensure_ascii=False))}</pre>",
                  "<h3>Answer field</h3>", tex_html(res.get("answer_display"))]
            tiers = parts["hint_tiers"] or [parts["hint"]]
            for k, tier in enumerate(tiers):
                b += [f"<h3>Hint{f' {k + 1} of {len(tiers)}' if len(tiers) > 1 else ''}</h3>", tex_html(tier)]
        blocks.append("\n".join(b) + "</section>")
    nav = "<nav>" + " ".join(f"<a href=#q{q}>{q}</a>" for q in checks) + "</nav>"
    page = PAGE_HEAD + f"<h1>{html.escape(name)}</h1><p class=meta>{len(checks)} questions, {now_iso()}</p>" + nav + \
        "\n".join(blocks) + PAGE_TAIL
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    path = REVIEW_DIR / f"{name}.html"
    write_text(path, page)
    print(json.dumps({"review": path.as_posix()}))
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("status")
    p = sp.add_parser("queue")
    p.add_argument("--n", type=int, default=20)
    p.add_argument("--ids")
    p = sp.add_parser("prompt")
    p.add_argument("--subject", required=True)
    p.add_argument("--mode", choices=subjects.MODES, required=True)
    p = sp.add_parser("verify")
    p.add_argument("--review", action="store_true", help="check a review solve (review model and effort)")
    p.add_argument("--accept", action="store_true", help="record the owner's acceptance of the wrapping")
    p = sp.add_parser("pilot")
    p.add_argument("--subject", required=True)
    p.add_argument("--solve", type=int, default=20)
    p.add_argument("--aids", type=int, default=6)
    for name in ("solve", "tiebreak", "adjudicate"):
        p = sp.add_parser(name)
        p.add_argument("--n", type=int)
        p.add_argument("--ids")
        p.add_argument("--workers", type=int)
        p.add_argument("--wait-on-limit", action="store_true")
        p.add_argument("--force-unlock", action="store_true")
        if name in ("tiebreak", "adjudicate"):
            p.add_argument("--list", action="store_true", help="only list the questions")
        if name == "adjudicate":
            p.add_argument("--noisy-keys", action="store_true",
                           help="also the questions waiting for their tie-break (the review solve decides them)")
    for name in ("precheck", "review"):
        p = sp.add_parser(name)
        p.add_argument("--ids")
        if name == "review":
            p.add_argument("--name", default="subjects_review")
    a = ap.parse_args()

    cfg = load_config()
    pc = run_sub.conn()
    app = app_conn(cfg)
    ids, from_file = read_ids(getattr(a, "ids", None))
    if from_file and a.cmd == "solve":  # a tier file: its rows still in the scope (owner 2026-12-04 priority order)
        status_ = {r["question_id"]: r for r in pc.execute("SELECT * FROM status")}
        scope = {x["id"] for x in scope_rows(cfg, app, {q for q, r in status_.items() if r["mode"] is not None})}
        ids = [q for q in ids if q in scope]
    if from_file and not ids:
        print(f"{a.ids}: no question of it is in the scope; nothing to do")
        return
    if a.cmd == "status":
        status(cfg, app, pc)
    elif a.cmd == "queue":
        for x in candidates(cfg, app, pc, ids)[: a.n]:
            print(json.dumps(x))
    elif a.cmd == "prompt":
        print(subjects.system_prompt(cfg, a.mode, a.subject))
    elif a.cmd == "verify":
        if not verify(cfg, app, pc, review=a.review, accept=a.accept)["ok"]:
            raise SystemExit(1)
    elif a.cmd == "pilot":
        print(",".join(map(str, pilot_ids(cfg, app, a.subject, a.solve, a.aids))))
    elif a.cmd == "solve":
        solve(cfg, app, pc, a.n, ids, a.workers, a.wait_on_limit, a.force_unlock)
    elif a.cmd == "tiebreak":
        if a.list:
            print(",".join(str(x["id"]) for x in tiebreak_rows(cfg, app, pc, ids)))
        else:
            solve(cfg, app, pc, a.n, ids, a.workers, a.wait_on_limit, a.force_unlock, tiebreak=True)
    elif a.cmd == "adjudicate":
        if a.list:
            print(",".join(str(x["id"]) for x in review_rows(cfg, app, pc, ids, a.noisy_keys)))
        else:
            solve(cfg, app, pc, a.n, ids, a.workers, a.wait_on_limit, a.force_unlock, review=True,
                  noisy_keys=a.noisy_keys)
    elif a.cmd == "precheck":
        precheck(cfg, app, pc, ids)
    elif a.cmd == "review":
        review(cfg, app, pc, ids, a.name)


if __name__ == "__main__":
    main()
