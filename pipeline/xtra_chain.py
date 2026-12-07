"""The overnight solve chain for the Extra.zip import (owner 2026-12-04: "I am leaving this overnight, so proceed with
as much work as possible with the new account rotation system. Go ahead with solving and embedding, and wait before
classifying or judging.").

Steps, one at a time (one account at a time: the solvers' own rotation picks it):
  0. the review solve of the three book flags (solver_handoff.md step 2: 86736, 86737, 89609);
  1. every tier of pipeline/xtra_order.json in order (pipeline/xtra_tiers/<tier>_{subjects,sub}.txt, by route_xtra.py):
     run_subjects.py solve, then run_sub.py solve, each through run_ladder.py (workers 12 -> 10 -> 8 -> 6) with
     --wait-on-limit, so a run waits for the accounts' windows instead of ending;
  after each step, questions queued for deletion (over the 128k output limit; owner 2026-12-04) are deleted with
  app/tools/delete_questions.py (backup, archive; automatic backups pruned to the newest 3).
No judging, no classification. Stops at the first step that ends with an exit code other than 0, so the session is
told (the chain runs as a background task). Log: pipeline/xtra_chain.log; each step's log in pipeline/xtra_logs/.
--from TIER skips the tiers before it (resume); --skip-review skips step 0.
"""
import datetime as dt
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\Lenovo\Onedrive\Desktop\Amplify")
PY = str(ROOT / ".venv/Scripts/python.exe")
LOG = ROOT / "pipeline/xtra_chain.log"
LOGS = ROOT / "pipeline/xtra_logs"
LOGS.mkdir(exist_ok=True)


def log(msg: str) -> None:
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def run(cmd: list[str], name: str) -> int:
    log(f"start {name}: {' '.join(cmd)}")
    rc = subprocess.run(cmd, cwd=ROOT).returncode
    log(f"end {name}: exit {rc}")
    return rc


def ladder(solver_args: list[str], name: str) -> int:
    return run([PY, "-I", "pipeline/scripts/run_ladder.py", "--log", str(LOGS / f"{name}.log"), "--",
                PY, "-I", "-u", *solver_args, "--wait-on-limit", "--force-unlock"], name)


def deletions(label: str) -> None:
    pc = sqlite3.connect(ROOT / "pipeline/pipeline.db")
    try:
        n = pc.execute("SELECT COUNT(*) FROM delete_queue WHERE deleted_at IS NULL").fetchone()[0]
    except sqlite3.OperationalError:
        n = 0
    pc.close()
    if n:
        # -I keeps the repo root off sys.path for -m: run the module with the root put back
        rc = run([PY, "-I", "-c", "import sys; sys.path.insert(0, '.'); import runpy; "
                  "runpy.run_module('app.tools.delete_questions', run_name='__main__', alter_sys=True)",
                  "--queue", "--apply", "--label", label, "--prune-backups", "3"], f"delete {n} queued ({label})")
        if rc:
            raise SystemExit(f"delete_questions ended with {rc}")


def main() -> None:
    args = sys.argv[1:]
    start = args[args.index("--from") + 1] if "--from" in args else None
    units = json.loads((ROOT / "pipeline/xtra_order.json").read_text(encoding="utf-8"))["units"]
    tiers = list(dict.fromkeys(u["tier"] for u in units))
    log(f"chain start: {len(tiers)} tiers" + (f", from {start}" if start else ""))
    if "--skip-review" not in args and not start:
        rc = ladder(["pipeline/scripts/run_subjects.py", "adjudicate", "--ids", "86736,86737,89609"], "00_review_solve")
        if rc:
            raise SystemExit(f"review solve ended with {rc}")
    slugs = [re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_") for t in tiers]
    first = next(i for i, s in enumerate(slugs) if s.startswith(start)) if start else 0  # --from 05: tier 05 on
    for slug in slugs[first:]:
        for solver, script in (("subjects", "run_subjects.py"), ("sub", "run_sub.py")):
            f = ROOT / "pipeline/xtra_tiers" / f"{slug}_{solver}.txt"
            if not f.exists():
                continue
            rc = ladder([f"pipeline/scripts/{script}", "solve", "--ids", f"@{f.relative_to(ROOT).as_posix()}"],
                        f"{slug}_{solver}")
            if rc:
                raise SystemExit(f"{slug}_{solver} ended with {rc}")
            deletions(f"xtra-{slug[:2]}-{solver}")
    log("chain done: every tier sent (replies wait for judging)")


if __name__ == "__main__":
    main()
