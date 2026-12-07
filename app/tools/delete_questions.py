"""
Delete questions from the bank, the way the owner's earlier deletions were done
-------------------------------------------------------------------------------
Owner 2026-12-04: "I want to delete question rows whose output goes over the 128k tokens limit, from now on."
The solvers queue such a question in pipeline.db's delete_queue (common.queue_deletion) and never send it again;
this tool deletes the queued rows (--queue) or the given ids (--ids, with --reason) in one pass:

  * one backup of amplify.db (amplify.db.bak-<time>-delete-<label>); with --prune-backups N, only the newest N
    amplify.db.bak-* copies are kept afterwards (the owner's 2026-12-04 choice for long runs: newest 3);
  * an archive, pipeline/archive/deleted_<label>_<time>.json: every row the deletion touches in amplify.db
    (questions, question_tags, pset_questions, quiz_questions, answer_events, question_notes, review_dismissals,
    content_flags) and pipeline.db (status, reviews, finals, provenance, solution_fixes), with each one's reason;
  * the rows deleted in both databases (the outputs/<id>/ folders stay, as before);
  * config.subjects.hold_ids loses them; the import maps (app/data/appdata/*_map.csv with a question_id column)
    mark them "deleted <date>"; their data set ids go to app/data/appdata/import_deleted.json, which the importers
    read so that a re-import leaves them out;
  * the queued rows get delete_queue.deleted_at.

Usage (repo root):
  python -m app.tools.delete_questions --queue [--apply] [--prune-backups 3]
  python -m app.tools.delete_questions --ids 1,2,3 --reason "..." [--label name] [--apply]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import sys
import time
from pathlib import Path

from app.tools.import_mods_potd import DB_PATH, backup_db

PIPELINE_DB = Path("pipeline/pipeline.db")
ARCHIVE = Path("pipeline/archive")
CONFIG = Path("pipeline/config.json")
APPDATA = Path("app/data/appdata")
DELETED_IDS = APPDATA / "import_deleted.json"
APP_TABLES = ["questions", "question_tags", "pset_questions", "quiz_questions", "answer_events", "question_notes",
              "review_dismissals", "content_flags"]
PIPE_TABLES = ["status", "reviews", "finals", "provenance", "solution_fixes"]
QUEUE_SQL = ("CREATE TABLE IF NOT EXISTS delete_queue (question_id INTEGER PRIMARY KEY, reason TEXT NOT NULL, "
             "created_at TEXT NOT NULL, deleted_at TEXT)")


def rows_of(conn: sqlite3.Connection, table: str, ids: list[int]) -> list[dict]:
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info('{table}')")]
    if "question_id" not in cols:
        return []
    out = []
    for k in range(0, len(ids), 500):
        part = ids[k:k + 500]
        q = f"SELECT * FROM {table} WHERE question_id IN ({','.join('?' * len(part))})"
        out += [dict(zip(cols, r)) for r in conn.execute(q, part)]
    return out


def drop_hold_ids(ids: set[int]) -> int:
    """config.subjects.hold_ids without the deleted rows, edited in place (the file's layout kept)."""
    text = CONFIG.read_text(encoding="utf-8")
    m = re.search(r'("hold_ids": )\[([^\]]*)\]', text)
    if not m:
        return 0
    held = [int(x) for x in m.group(2).split(",") if x.strip()]
    kept = [x for x in held if x not in ids]
    if len(kept) == len(held):
        return 0
    text = text[:m.start()] + m.group(1) + "[" + ", ".join(map(str, kept)) + "]" + text[m.end():]
    json.loads(text)
    CONFIG.write_text(text, encoding="utf-8", newline="\n")
    return len(held) - len(kept)


def mark_maps(ids: set[int], day: str) -> list[str]:
    """Mark the rows in every import map that has question_id and bank_duplicate columns (the importers' maps);
    returns the data set ids of the rows marked."""
    dataset_ids = []
    for path in sorted(APPDATA.glob("*_map.csv")):
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        if not rows or "question_id" not in rows[0] or "bank_duplicate" not in rows[0]:
            continue
        head = rows[0]
        qi, bi = head.index("question_id"), head.index("bank_duplicate")
        ni = head.index("number") if "number" in head else None
        changed = False
        for r in rows[1:]:
            if r and r[qi].strip().isdigit() and int(r[qi]) in ids:
                if ni is not None:
                    dataset_ids.append(r[ni])
                r[qi], r[bi] = "", f"deleted {day}"
                changed = True
        if changed:
            with path.open("w", encoding="utf-8", newline="") as f:
                csv.writer(f).writerows(rows)
    return dataset_ids


def prune_backups(keep: int) -> list[str]:
    # finished copies only: a copy still being written has a -journal (or -wal/-shm) file beside it, and
    # counting that as a backup pruned one finished copy too many (2026-12-07 22:14, during a re-embed's backup)
    baks = sorted((p for p in DB_PATH.parent.glob(f"{DB_PATH.name}.bak-*")
                   if not p.name.endswith(("-journal", "-wal", "-shm"))
                   and not any(p.with_name(p.name + s).exists() for s in ("-journal", "-wal"))),
                  key=lambda p: p.stat().st_mtime)
    gone = []
    for p in baks[:-keep] if keep > 0 else []:
        p.unlink()
        gone.append(p.name)
    return gone


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--queue", action="store_true", help="the rows pipeline.db delete_queue holds")
    g.add_argument("--ids", help="comma-separated question ids")
    ap.add_argument("--reason", help="with --ids: why they are deleted (the owner's words)")
    ap.add_argument("--label", help="archive and backup label (default over-output-limit for --queue)")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--prune-backups", type=int, default=0, help="keep only the newest N amplify.db backups after")
    a = ap.parse_args()

    pc = sqlite3.connect(PIPELINE_DB)
    pc.execute(QUEUE_SQL)
    if a.queue:
        why = {q: r for q, r in pc.execute("SELECT question_id, reason FROM delete_queue WHERE deleted_at IS NULL")}
        label = a.label or "over-output-limit"
        reason = ("owner 2026-12-04: 'I want to delete question rows whose output goes over the 128k tokens limit, "
                  "from now on.'")
    else:
        if not a.reason:
            raise SystemExit("--ids needs --reason")
        why = {int(x): a.reason for x in a.ids.split(",") if x.strip()}
        label, reason = a.label or "ids", a.reason
    ids = sorted(why)
    app = sqlite3.connect(DB_PATH)
    present = {r["question_id"] for r in rows_of(app, "questions", ids)}
    print(json.dumps({"to_delete": len(ids), "in_the_bank": len(present), "ids": ids[:50]}, ensure_ascii=False))
    if not ids or not a.apply:
        return
    stamp = time.strftime("%Y%m%d-%H%M%S")
    app.close()
    backup_db(f"delete-{label}")
    app = sqlite3.connect(DB_PATH)
    archive = {"at": stamp, "reason": reason, "why": {str(q): why[q] for q in ids}}
    for t in APP_TABLES:
        archive[t] = rows_of(app, t, ids)
    archive["pipeline"] = {t: rows_of(pc, t, ids) for t in PIPE_TABLES}
    day = time.strftime("%Y-%m-%d")
    archive["dataset_ids"] = mark_maps(set(ids), day)
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    path = ARCHIVE / f"deleted_{label}_{stamp}.json"
    path.write_text(json.dumps(archive, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    try:
        for t in APP_TABLES[::-1]:
            app.executemany(f"DELETE FROM {t} WHERE question_id = ?", [(q,) for q in ids])
        app.commit()
    finally:
        app.close()
    # Rows found first (one scan a table, no write lock held), then deleted by rowid: provenance and events have
    # no question_id index, and a per-id DELETE scanned the whole table inside the write transaction while a
    # solver waited (its busy timeout is 30 s; 2026-12-07 21:23 such a lock crashed run_sub).
    marks = ",".join("?" * len(ids))
    doomed = {}
    for t in PIPE_TABLES:
        if "question_id" in [r[1] for r in pc.execute(f"PRAGMA table_info('{t}')")]:
            doomed[t] = [r[0] for r in pc.execute(f"SELECT rowid FROM {t} WHERE question_id IN ({marks})", ids)]
    queued = [r[0] for r in pc.execute(f"SELECT rowid FROM delete_queue WHERE question_id IN ({marks})", ids)]
    for t, rowids in doomed.items():
        for k in range(0, len(rowids), 500):
            part = rowids[k:k + 500]
            pc.execute(f"DELETE FROM {t} WHERE rowid IN ({','.join('?' * len(part))})", part)
    for k in range(0, len(queued), 500):
        part = queued[k:k + 500]
        pc.execute(f"UPDATE delete_queue SET deleted_at = ? WHERE rowid IN ({','.join('?' * len(part))})", [stamp] + part)
    pc.execute("INSERT INTO events (question_id, stage, detail, created_at) VALUES (NULL, 'delete', ?, ?)",
               (f"{len(ids)} questions deleted ({label}); archive {path.name}", time.strftime("%Y-%m-%dT%H:%M:%S")))
    pc.commit()
    held = drop_hold_ids(set(ids))
    if archive["dataset_ids"]:
        old = json.loads(DELETED_IDS.read_text(encoding="utf-8")) if DELETED_IDS.exists() else []
        DELETED_IDS.write_text(json.dumps(sorted(set(old) | set(archive["dataset_ids"])), indent=1), encoding="utf-8")
    pruned = prune_backups(a.prune_backups) if a.prune_backups else []
    print(json.dumps({"deleted": len(present), "archive": path.as_posix(), "hold_ids_removed": held,
                      "dataset_ids": len(archive["dataset_ids"]), "backups_pruned": pruned}, ensure_ascii=False))


if __name__ == "__main__":
    main()
