"""Repair instead of re-solve (owner 2026-12-04: "Implement 1": fix formatting failures without a
full re-solve).

A reply the judge rejected for its form (feedback kind "feedback": structure, LaTeX rules, the
answer key, a compile error) used to go back as a complete re-solve: "Write the complete reply
again", at the question's full effort. Now the solvers do this instead, at the retry:

1. Local: the checks' mechanical repairs (common.repair_slips, subjects.repair_reply) have grown;
   when every error the judge named is one the local checks see (not a PDF or web-view compile
   error) and the previous reply now passes them, it goes back to the judge as the next attempt
   with no model call at all.
2. A repair call: the same system prompt and model, at config.repair.effort (low), with the
   question, the errors and the previous reply, asking for only the sections that need a change
   (the complete reply when the structure itself is broken). The sections are put into the
   previous reply in place of their old versions, and the result must pass the local checks
   (no compiles) before it is stored as the next attempt; otherwise the question gets the full
   re-solve as before, in the same attempt.
3. A repaired attempt the judge still rejects gets the full re-solve (never a second repair), and
   its attempt budget grows by one (run.judge_one), so a question has as many full solves as before.

The stored reply keeps the effort of the question (its attribution: the content is the original
reply's); the usage row records the repair call's own effort.
"""

from __future__ import annotations

import re

from common import (
    HINT_END,
    fetch_question,
    is_blank,
    pipeline_wrote,
    q_dir,
    read_json,
    repair_slips,
    strip_code_fences,
)

# The sections of each reply format: (name, BEGIN line, END line); a one-line marker has END None.
FORMATS = {
    "math": [("SOLUTION", "%%% BEGIN SOLUTION", "%%% END SOLUTION"),
             ("RIGOR NOTES", "%%% BEGIN RIGOR NOTES", "%%% END RIGOR NOTES"),
             ("TAKEAWAYS", "%%% BEGIN TAKEAWAYS", "%%% END TAKEAWAYS"),
             ("ANSWER TYPE", "%%% ANSWER TYPE:", None),
             ("ANSWER", "%%% BEGIN ANSWER", "%%% END ANSWER"),
             ("HINT", "%%% BEGIN HINT", "%%% END HINT")],
    "solve": [("SOLUTION", "%%% BEGIN SOLUTION", "%%% END SOLUTION"),
              ("NOTES", "%%% BEGIN NOTES", "%%% END NOTES"),
              ("TAKEAWAYS", "%%% BEGIN TAKEAWAYS", "%%% END TAKEAWAYS"),
              ("ANSWER KEY", "%%% BEGIN ANSWER KEY", "%%% END ANSWER KEY"),
              ("HINT", "%%% BEGIN HINT", "%%% END HINT")],
    "aids": [("BOOK CHECK", "%%% BOOK CHECK:", None),
             ("TAKEAWAYS", "%%% BEGIN TAKEAWAYS", "%%% END TAKEAWAYS"),
             ("ANSWER KEY", "%%% BEGIN ANSWER KEY", "%%% END ANSWER KEY"),
             ("HINT", "%%% BEGIN HINT", "%%% END HINT")],
}
HINT_BEGIN = re.compile(r"%%% (?:BEGIN )?HINT(?: \d+)?")
COMPILED = ("pdf:", "web:")


def cfg_of(cfg: dict) -> dict:
    return cfg.get("repair") or {}


def enabled(cfg: dict) -> bool:
    return bool(cfg_of(cfg).get("enabled", False))


def effort(cfg: dict) -> str:
    return str(cfg_of(cfg).get("effort", "low"))


def fmt_of(mode: str | None) -> str:
    return mode if mode in ("solve", "aids") else "math"


def blocks(lines: list[str], fmt: str) -> dict[str, tuple[int, int]]:
    """{section: (first line, last line)} for each section whose marker lines appear exactly once
    (the hint: its first BEGIN to its last END, every tier), in a reply split into lines."""
    out: dict[str, tuple[int, int]] = {}
    stripped = [ln.strip() for ln in lines]
    for name, begin, end in FORMATS[fmt]:
        if name == "HINT":
            starts = [i for i, s in enumerate(stripped) if HINT_BEGIN.fullmatch(s)]
            ends = [i for i, s in enumerate(stripped) if HINT_END.fullmatch(s)]
            if starts and ends and ends[-1] > starts[0]:
                out[name] = (starts[0], ends[-1])
            continue
        if end is None:
            at = [i for i, s in enumerate(stripped) if s.startswith(begin)]
            if len(at) == 1:
                out[name] = (at[0], at[0])
            continue
        b = [i for i, s in enumerate(stripped) if s == begin]
        e = [i for i, s in enumerate(stripped) if s == end]
        if len(b) == 1 and len(e) == 1 and e[0] > b[0]:
            out[name] = (b[0], e[0])
    return out


def base_text(prev: str, fmt: str) -> str:
    """The previous reply as the checks read it: code fences off, the mechanical repairs made."""
    text = strip_code_fences(prev)[0]
    if fmt == "math":
        return repair_slips(text)[0]
    import subjects

    return subjects.repair_reply(text, subjects.SOLVE_MARKERS if fmt == "solve" else subjects.AIDS_MARKERS)[0]


def splice(prev: str, patch: str, fmt: str) -> tuple[str, list[str]] | None:
    """The previous reply with the patch's sections in place of its own; the patch alone when it
    is a complete reply. None when the patch holds no section, or one the previous reply cannot
    take (its own markers for it are missing or doubled)."""
    patch = strip_code_fences(patch)[0].replace("\r\n", "\n").strip("\n")
    p_lines, q_lines = prev.replace("\r\n", "\n").split("\n"), patch.split("\n")
    pb, qb = blocks(p_lines, fmt), blocks(q_lines, fmt)
    if not qb:
        return None
    names = [n for n, _, _ in FORMATS[fmt]]
    if set(qb) == set(names):
        return patch, names
    if any(n not in pb for n in qb):
        return None
    for name in sorted(qb, key=lambda n: pb[n][0], reverse=True):
        s, e = pb[name]
        qs, qe = qb[name]
        p_lines[s:e + 1] = q_lines[qs:qe + 1]
    return "\n".join(p_lines), sorted(qb, key=names.index)


def local_check(cfg: dict, app, pc, qid: int, text: str, mode: str | None) -> dict:
    """The judge's checks without the XeLaTeX and web-view compiles, with the reference answer the
    judge would use (run.judge_one)."""
    q = fetch_question(app, qid)
    own = pipeline_wrote(pc, qid, "answer", q["answer"])
    stored = None if is_blank(q["answer"], cfg["empty_answer_sentinels"]) or own else q["answer"]
    if fmt_of(mode) == "math":
        from validate import validate_solver_text

        return validate_solver_text(qid, text, cfg, stored, q["latexcode"], compile_checks=False)
    import subjects

    return subjects.validate_reply(qid, text, cfg, q, mode, stored, compile_checks=False)


def was_repair(qid: int, attempt: int) -> bool:
    f = q_dir(qid) / f"response_{attempt}.json"
    try:
        return bool(f.exists() and read_json(f).get("repair"))
    except Exception:
        return False


def plan(cfg: dict, app, pc, qid: int, feedback: dict | None, mode: str | None) -> str | None:
    """What a retry does: 'local' (the previous reply now passes; no call), 'call' (a repair
    call), or None (the full re-solve: not a format rejection, repairs off, or the rejected
    attempt was itself a repair)."""
    if not enabled(cfg) or not feedback or feedback.get("kind") != "feedback" or not feedback.get("previous_text"):
        return None
    if was_repair(qid, int(feedback.get("from_attempt") or 0)):
        return None
    errors = feedback.get("errors") or []
    if errors and not any(e.startswith(COMPILED) for e in errors):
        res = local_check(cfg, app, pc, qid, feedback["previous_text"], mode)
        if res["ok"]:
            return "local"
    return "call"


def message(base: str, feedback: dict) -> str:
    """The repair request: the question (as the solve sends it), the checks' errors and the
    previous reply; only the sections that change come back, or the whole reply when its
    structure is what failed."""
    bullets = "\n".join(f"- {e}" for e in feedback.get("errors") or [])
    whole = any(e.startswith("structure:") for e in feedback.get("errors") or [])
    ask = ("Its structure is broken, so write the complete reply again in the required structure, keeping its "
           "content and fixing only these problems." if whole else
           "Fix only these problems and keep everything else as it is. Reply with only the sections that need "
           "a change, each written out in full between its own marker lines exactly as in the required structure "
           "(for a change in the hint, the whole hint section with every tier). Leave out every section that needs "
           "no change, and write nothing outside the sections.")
    return (base + "\nYour previous reply to this question is below. It was rejected by the automatic checks for "
            "these reasons:\n" + bullets + "\n\n" + ask + " Do not solve the question again and do not change any "
            "result unless a reason above names it. Do not mention the previous reply.\n\nPREVIOUS REPLY:\n"
            + feedback["previous_text"].strip() + "\n")


def merge(cfg: dict, app, pc, qid: int, mode: str | None, feedback: dict, patch: str) -> dict | None:
    """The repaired reply ({"text", "meta"}) when the patch fits the previous reply and the result
    passes the local checks; else None (the full re-solve follows)."""
    fmt = fmt_of(mode)
    got = splice(base_text(feedback["previous_text"], fmt), patch, fmt)
    if got is None:
        return None
    text, sections = got
    res = local_check(cfg, app, pc, qid, text, mode)
    if not res["ok"]:
        return None
    return {"text": text, "meta": {"from_attempt": feedback.get("from_attempt"), "effort": effort(cfg),
                                   "sections": sections, "errors": (feedback.get("errors") or [])[:12]}}

