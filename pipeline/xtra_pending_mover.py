"""Beside pipeline/xtra_chain.py (2026-12-06): a solver run never resends its own errored rows (they stay `pending`), so
when a chain step ends, this moves the step's unfinished rows (pending, or never given a status) to the head of the
next tier file of the same solver whose step has not started yet (no "start <step>" line in the chain log: the
chain starts the next step in the same second it ends one, so when one tier has no file for the other solver the
very next step can already have read its file; fixed 2026-12-06 after tier 7's 11 rows missed tier 8). Rows skipped for a
figure stay where they are: under the figure lists of 2026-12-05 they do need one. Edits only tier files (CRLF); logs to
pipeline/xtra_pending_moves.log; ends with the chain ("chain done" or "chain stopped" in the chain log, or a failed step).
Usage: python -I pipeline/xtra_pending_mover.py [--from-line N]  (N: chain-log lines already handled)"""
import re, sqlite3, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
CHAIN, TIERS = ROOT / "pipeline/xtra_chain.log", ROOT / "pipeline/xtra_tiers"
OUT = ROOT / "pipeline/xtra_pending_moves.log"
END = re.compile(r"^(\S+ \S+) end (\d\d)_(.+)_(subjects|sub): exit (\d+)")

def log(msg: str) -> None:
    with OUT.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")

def ids_of(p: Path) -> list[int]:
    return [int(x) for x in re.split(r"\s+", p.read_text(encoding="utf-8")) if x.strip()]

def move(tier: str, solver: str) -> None:
    src = next(TIERS.glob(f"{tier}_*_{solver}.txt"))
    ids = ids_of(src)
    pc = sqlite3.connect(f"file:{(ROOT / 'pipeline/pipeline.db').as_posix()}?mode=ro", uri=True, timeout=60)
    st = {}
    for k in range(0, len(ids), 900):
        part = ids[k:k + 900]
        st.update(pc.execute(f"SELECT question_id, status FROM status WHERE question_id IN ({','.join('?' * len(part))})", part))
    pc.close()
    left = [q for q in ids if st.get(q) in (None, "pending")]
    started = set(re.findall(r"^\S+ \S+ start (\S+?):", CHAIN.read_text(encoding="utf-8", errors="replace"), re.M))
    later = sorted(f for f in TIERS.glob(f"*_{solver}.txt") if f.name[:2] > tier and f.stem not in started)
    if not left:
        log(f"{src.name}: nothing unfinished"); return
    if not later:
        log(f"{src.name}: {len(left)} unfinished and no later {solver} file: {left}"); return
    dst = later[0]
    have = ids_of(dst)
    add = [q for q in left if q not in have]
    dst.write_bytes(b"\r\n".join(str(q).encode() for q in add + have))
    log(f"{src.name}: moved {len(add)} unfinished to the head of {dst.name}: {add}")

seen = int(sys.argv[sys.argv.index("--from-line") + 1]) if "--from-line" in sys.argv else 0
log(f"start, chain-log lines already handled: {seen}")
while True:
    lines = CHAIN.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in lines[seen:]:
        m = END.match(line)
        if m and m.group(5) == "0":
            try:
                move(m.group(2), m.group(4))
            except Exception as e:  # noqa: BLE001 - keep watching; the log says what failed
                log(f"move after {m.group(2)}_{m.group(4)} failed: {e!r}")
        if " chain done" in line or (m and m.group(5) != "0"):
            log("chain ended: " + line[20:120]); sys.exit(0)
    seen = len(lines)
    time.sleep(20)
