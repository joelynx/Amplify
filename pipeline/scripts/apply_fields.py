"""Apply queued Answer / Hint fills to the app database.

Fills are queued in pipeline.db (table `provenance`, applied_at NULL) by
assemble.py (and subjects.py, which also fills answer_key and takeaways). They are written to app/data/appdata/amplify.db only when
config.app_db_writes is true (or --force is given), and only into fields that
are still empty at write time. Filled fields are never overwritten, except a
value the pipeline itself wrote earlier: a redo at a higher effort replaces it,
while a value from the source or the owner is never touched.

Hint tiers 2 and 3 (field more_hints, a JSON list, app migration 012) are queued
right after the hints fill they belong to and written only together with it:
when the hint is written, its tiers replace the column (NULL for a one-tier
hint); when the hint is kept, its tiers are kept too.

Usage: python apply_fields.py [--force] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import app_conn, is_blank, load_config, now_iso, pipe_conn, pipeline_wrote  # noqa: E402


def _ensure_schema(app) -> None:
    """Apply the app's own pending migrations (adds the generated_solution
    column, migration 005) exactly as the app does at startup, so the app and
    the pipeline never disagree about the schema."""
    from common import REPO_DIR

    sys.path.insert(0, str(REPO_DIR))
    from app.persistence.db import migrate  # noqa: WPS433

    migrate(app)


def _more_hints_row(pc, hints_row):
    """The more_hints fill queued with a hints fill: the first pending one for the question after
    it, and before the question's next hints fill (assemble queues the two together)."""
    qid, hid = hints_row["question_id"], hints_row["id"]
    return pc.execute(
        "SELECT * FROM provenance WHERE question_id=? AND field='more_hints' AND applied_at IS NULL AND id>? "
        "AND id < COALESCE((SELECT MIN(id) FROM provenance WHERE question_id=? AND field='hints' AND id>?), 9e18) "
        "ORDER BY id LIMIT 1",
        (qid, hid, qid, hid),
    ).fetchone()


_LOOK_UP = object()


def _apply_more_hints(app, pc, hints_row, *, has_column: bool, more=_LOOK_UP) -> None:
    """Write hint tiers 2-3 together with the tier-1 fill just written (NULL for a one-tier hint,
    which clears the tiers of an older pipeline hint). `more`: the more_hints row, looked up before the
    caller's first write (the lookup scans provenance; inside the write transaction it held pipeline.db's
    lock past a running solver's 30 s timeout, 2026-12-07 21:23)."""
    if more is _LOOK_UP:
        more = _more_hints_row(pc, hints_row)
    if more is None:
        return
    if not has_column:  # an app database without migration 012; the value stays in provenance
        pc.execute("UPDATE provenance SET applied_at=? WHERE id=?", (f"skipped:no-column:{now_iso()}", more["id"]))
        return
    app.execute("UPDATE questions SET more_hints=? WHERE question_id=?", (more["value"], more["question_id"]))
    pc.execute("UPDATE provenance SET applied_at=? WHERE id=?", (now_iso(), more["id"]))


def apply_pending(cfg: dict, pc, *, force: bool = False, dry_run: bool = False) -> dict:
    pending = pc.execute("SELECT * FROM provenance WHERE applied_at IS NULL ORDER BY id").fetchall()
    if not pending:
        return {"applied": 0, "skipped_not_empty": 0, "queued": 0}
    if not (cfg.get("app_db_writes") or force):
        return {"applied": 0, "skipped_not_empty": 0, "queued": len(pending), "note": "app_db_writes is false; fills stay queued"}
    app = app_conn(cfg, readonly=False)
    if not dry_run:
        _ensure_schema(app)
    has_more = "more_hints" in {r[1] for r in app.execute("PRAGMA table_info(questions)")}
    gen_col = cfg.get("generated_solution_column") or "generated_solution"
    applied = skipped = 0
    sentinels = cfg["empty_answer_sentinels"]
    for row in pending:
        field = row["field"]
        if field not in ("answer", "hints", "answer_key", "takeaways", "answer_replace", gen_col):
            continue  # more_hints rows are written with their hints row (_apply_more_hints)
        # answer_replace: the source's answer, which a high-effort tie-break showed to be wrong (owner
        # 2026-11-07), is overwritten; its old value is kept in provenance as answer_before_replace.
        col = "answer" if field == "answer_replace" else field
        cur = app.execute(f"SELECT {col} FROM questions WHERE question_id=?", (row["question_id"],)).fetchone()
        if cur is None:
            continue
        if field in (gen_col, "answer_replace"):
            # Pipeline-owned column: a newer run may replace an older one.
            empty = True
        else:
            empty = (is_blank(cur[0], sentinels if field == "answer" else ())
                     or pipeline_wrote(pc, row["question_id"], field, cur[0], before_id=row["id"]))
        if not empty:
            skipped += 1
            if not dry_run:
                more = _more_hints_row(pc, row) if field == "hints" else None  # before the write: it scans provenance
                pc.execute("UPDATE provenance SET applied_at=? WHERE id=?", (f"skipped:not-empty:{now_iso()}", row["id"]))
                if more is not None:  # the hint kept also keeps its own tiers
                    pc.execute("UPDATE provenance SET applied_at=? WHERE id=?", (f"skipped:not-empty:{now_iso()}", more["id"]))
                pc.commit()  # never hold the write lock across the next fields' reads
            continue
        if dry_run:
            applied += 1
            continue
        more = _more_hints_row(pc, row) if col == "hints" else None  # before the first write: it scans provenance
        if field == "answer_replace":
            now = now_iso()
            pc.executemany("INSERT INTO provenance (question_id, field, value, prompt_version, created_at, applied_at) "
                           "VALUES (?,?,?,?,?,?)",
                           [(row["question_id"], "answer_before_replace", cur[0], row["prompt_version"], now, "recorded"),
                            (row["question_id"], "answer", row["value"], row["prompt_version"], now, now)])
        app.execute(f"UPDATE questions SET {col}=? WHERE question_id=?", (row["value"], row["question_id"]))
        pc.execute("UPDATE provenance SET applied_at=? WHERE id=?", (now_iso(), row["id"]))
        if col == "hints":
            _apply_more_hints(app, pc, row, has_column=has_more, more=more)
        if col in ("answer", "hints"):
            flag = "answer_filled" if col == "answer" else "hint_filled"
            pc.execute(f"UPDATE finals SET {flag}=1 WHERE question_id=?", (row["question_id"],))
        applied += 1
        if not dry_run:
            # one field at a time: a solver writing pipeline.db meanwhile waits seconds, not the whole import
            # (2026-11-23: a 2,098-field import held the write lock ~40 min and both running solvers failed)
            app.commit()
            pc.commit()
    if not dry_run:
        app.commit()
        pc.commit()
    app.close()
    return {"applied": applied, "skipped_not_empty": skipped, "queued": 0 if not dry_run else len(pending), "dry_run": dry_run}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cfg = load_config()
    pc = pipe_conn()
    print(json.dumps(apply_pending(cfg, pc, force=a.force, dry_run=a.dry_run)))


if __name__ == "__main__":
    main()
