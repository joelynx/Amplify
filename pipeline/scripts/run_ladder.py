"""Run a solver with the owner's worker ladder (owner 2026-12-07: "I want the 12 - 10 -> 8 -> 6 worker graceful
degradation to be followed"; it was 10, 8, 6 from 2026-12-04).

The solver command is started with --workers from config.subscription.workers_ladder ([12, 10, 8, 6]) at the step
the ladder stands on (pipeline/workers_ladder.json, shared by every chain step, so a crash lowers the workers for
the rest of the chain too). A crash steps it down and restarts the command with --force-unlock, after the old
process tree is gone (no waiting for the owner):
  * the process dies with a Python traceback, MemoryError or OSError, or by a Windows fault (no clean SystemExit);
  * or claude processes fail to start for want of memory ("claude did not start", 5 in a run): the run is ended.
At the last step (6) it stays, and a crash restarts it there (at most --max-restarts times in all). A clean end,
or a stop the solver reports itself (the request check, a version change, nothing to send), ends the ladder run
with the solver's exit code.

Usage (repo root):
  python pipeline/scripts/run_ladder.py --log pipeline/run_x.log -- python -u pipeline/scripts/run_subjects.py solve --wait-on-limit
  python pipeline/scripts/run_ladder.py --show            # the step the ladder stands on
  python pipeline/scripts/run_ladder.py --reset           # back to the first step (12)
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import PIPELINE_DIR, load_config, now_iso  # noqa: E402

STATE = PIPELINE_DIR / "workers_ladder.json"
NO_START = "claude did not start"
CRASH_MARKS = ("Traceback (most recent call last)", "MemoryError", "OSError")


def ladder() -> list[int]:
    return [int(x) for x in (load_config().get("subscription") or {}).get("workers_ladder") or [12, 10, 8, 6]]


def step() -> int:
    try:
        return int(json.loads(STATE.read_text(encoding="utf-8")).get("step", 0))
    except (OSError, ValueError):
        return 0


def set_step(k: int, why: str) -> None:
    STATE.write_text(json.dumps({"step": k, "workers": ladder()[k], "at": now_iso(), "why": why}), encoding="utf-8")


def kill_tree(pid: int) -> None:
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)


def run_once(cmd: list[str], log: Path) -> tuple[int, str]:
    """Run the command once, appending to the log; returns (exit code, 'crash' | 'memory' | 'clean')."""
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ladder_start": cmd, "at": now_iso()}) + "\n")
        f.flush()
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                errors="replace")
        no_start, crashed = 0, False
        for line in proc.stdout:
            f.write(line)
            f.flush()
            if NO_START in line:
                no_start += 1
                if no_start >= 5:  # memory: end the run and step down
                    kill_tree(proc.pid)
                    proc.wait()
                    return proc.returncode, "memory"
            if any(m in line for m in CRASH_MARKS):
                crashed = True
        code = proc.wait()
    if code == 0:
        return code, "clean"
    # a SystemExit with a message (a stop the solver reports) is exit 1 with no traceback; anything else is a crash
    return code, "crash" if crashed or code not in (1, 2) else "clean"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", type=Path)
    ap.add_argument("--max-restarts", type=int, default=6)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    steps = ladder()
    if a.reset:
        set_step(0, "reset")
    if a.show or a.reset:
        print(json.dumps({"ladder": steps, "step": step(), "workers": steps[min(step(), len(steps) - 1)]}))
        return
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd or not a.log:
        raise SystemExit("usage: run_ladder.py --log LOG -- <solver command>")
    restarts = 0
    unlock: list[str] = []
    while True:
        k = min(step(), len(steps) - 1)
        code, how = run_once(cmd + ["--workers", str(steps[k])] + unlock, a.log)
        if how == "clean":
            sys.exit(code)
        restarts += 1
        nxt = min(k + 1, len(steps) - 1)
        set_step(nxt, f"{how} at {steps[k]} workers (exit {code})")
        with a.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ladder": f"{how} at {steps[k]} workers (exit {code}); restart {restarts} at "
                                          f"{steps[nxt]} workers", "at": now_iso()}) + "\n")
        if restarts > a.max_restarts:
            sys.exit(code or 1)
        time.sleep(30)  # let Windows reclaim the dead processes' memory
        unlock = ["--force-unlock"]


if __name__ == "__main__":
    main()
