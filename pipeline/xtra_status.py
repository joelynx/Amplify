"""Where the Extra.zip solve stands (2026-12-06; see resume_solving.md). Read-only unless --leftovers.

Prints:
  - the import's rows (ids 89963-196267) by pipeline.db status;
  - every queue file (pipeline/xtra_tiers/*.txt, which the chain runs, and pipeline/xtra_parked/*.txt, which it does
    not): rows, received, unfinished (no status, or `pending` = an errored reply a run never resends), other statuses;
  - the chain log's last lines;
  - each account in pipeline/accounts.json: on/off and its latest five-hour and weekly readings with their resets
    (pipeline/usage_cap_state.json, opened with full sharing so a running solver's rewrite of it never fails).
--leftovers writes the unfinished rows of pipeline/xtra_tiers/ to pipeline/xtra_parked/leftover_{subjects,sub}.txt
(CRLF), for re-queueing after the chain has stopped.
Usage: python -I -X utf8 pipeline/xtra_status.py [--leftovers]"""
import collections, ctypes, ctypes.wintypes as w, hashlib, json, os, sqlite3, sys
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
LO, HI = 89963, 196267
pc = sqlite3.connect(f"file:{(ROOT / 'pipeline/pipeline.db').as_posix()}?mode=ro", uri=True, timeout=60)
status = dict(pc.execute("SELECT question_id, status FROM status WHERE question_id BETWEEN ? AND ?", (LO, HI)))
try:
    gone = {q for (q,) in pc.execute("SELECT question_id FROM delete_queue")}
except sqlite3.Error:
    gone = set()

print(f"Import rows by status ({datetime.now():%Y-%m-%d %H:%M}):")
app = sqlite3.connect(f"file:{(ROOT / 'app/data/appdata/amplify.db').as_posix()}?mode=ro", uri=True)
in_bank = {q for (q,) in app.execute("SELECT question_id FROM questions WHERE question_id BETWEEN ? AND ?", (LO, HI))}
c = collections.Counter(status.get(q, "never sent") for q in in_bank)
for k, n in c.most_common():
    print(f"  {k:14} {n:7}")
print(f"  {'all':14} {len(in_bank):7}")

unfinished = lambda q: q in in_bank and q not in gone and status.get(q) in (None, "pending")
left = {"subjects": [], "sub": []}
for d in ("xtra_tiers", "xtra_parked"):
    print(f"\npipeline/{d}/ ({'run by the chain' if d == 'xtra_tiers' else 'NOT run by the chain'}):")
    for f in sorted((ROOT / "pipeline" / d).glob("*.txt")):
        ids = [int(x) for x in f.read_text(encoding="utf-8").split()]
        un = [q for q in ids if unfinished(q)]
        rec = sum(status.get(q) == "received" for q in ids)
        other = collections.Counter(status.get(q) for q in ids if q in in_bank and not unfinished(q)
                                    and status.get(q) != "received")
        print(f"  {f.name:62} {len(ids):6} rows  {rec:6} received  {len(un):6} unfinished"
              + (f"  other: {dict(other)}" if other else ""))
        if d == "xtra_tiers" and not f.stem.startswith("leftover"):
            left["sub" if f.stem.endswith("_sub") else "subjects"] += un

log = ROOT / "pipeline/xtra_chain.log"
if log.exists():
    print("\nChain log (pipeline/xtra_chain.log), last lines:")
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines()[-3:]:
        print("  " + line[:140])


def read_shared(path: Path) -> bytes:
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = w.HANDLE
    k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    h = k.CreateFileW(str(path), 0x80000000, 7, None, 3, 0x80, None)  # GENERIC_READ, share read|write|delete
    if h == w.HANDLE(-1).value:
        raise OSError(ctypes.get_last_error(), str(path))
    buf, chunk, n = bytearray(), ctypes.create_string_buffer(65536), w.DWORD()
    while k.ReadFile(h, chunk, 65536, ctypes.byref(n), None) and n.value:
        buf += chunk.raw[:n.value]
    k.CloseHandle(h)
    return bytes(buf)


print("\nAccounts (pipeline/accounts.json; readings from pipeline/usage_cap_state.json):")
try:
    accts = json.loads((ROOT / "pipeline/accounts.json").read_text(encoding="utf-8"))
    accts = accts["accounts"] if isinstance(accts, dict) else accts
    state = json.loads(read_shared(ROOT / "pipeline/usage_cap_state.json"))["accounts"]
except (OSError, ValueError, KeyError) as e:
    accts, state = [], {}
    print(f"  could not read: {e!r}")
fmt = lambda x: f"{x[0] * 100:3.0f}% (resets {datetime.fromtimestamp(x[1]):%a %m-%d %H:%M})" if x else "-"
for a in accts:
    try:
        u = json.loads(Path(a["dir"], ".claude.json").read_text(encoding="utf-8"))["oauthAccount"]["accountUuid"]
        label = "account " + hashlib.sha256(u.encode()).hexdigest()[:12]
    except (OSError, ValueError, KeyError, TypeError):
        print(f"  {a['name']:9} {'on ' if a.get('enabled') else 'off'}  not logged in (no oauthAccount)")
        continue
    pts = (state.get(label) or {}).get("points") or []
    if not pts:
        print(f"  {a['name']:9} {'on ' if a.get('enabled') else 'off'}  {label}  no readings")
        continue
    t, _, use = max(pts, key=lambda p: p[0])
    print(f"  {a['name']:9} {'on ' if a.get('enabled') else 'off'}  read {datetime.fromtimestamp(t):%a %m-%d %H:%M}  "
          f"five-hour {fmt(use.get('five_hour'))}  weekly {fmt(use.get('seven_day'))}")

if "--leftovers" in sys.argv:
    for solver, ids in left.items():
        out = ROOT / "pipeline/xtra_parked" / f"leftover_{solver}.txt"
        out.write_bytes(b"\r\n".join(str(q).encode() for q in sorted(set(ids))) + (b"\r\n" if ids else b""))
        print(f"\nwrote {len(set(ids))} unfinished {solver} rows to {out.relative_to(ROOT).as_posix()}")
