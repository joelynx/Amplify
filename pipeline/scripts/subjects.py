"""Non-math subjects: per-subject prompts, answer keys, and the judge for their replies.

Two modes (status.mode; NULL is the math run):
  solve  a full solution for a question whose own solution is missing or a Gemini one,
         as in the math run: SOLUTION, NOTES, TAKEAWAYS, ANSWER KEY, HINT
         (prompts/subject/solve.md). The old solution is never sent.
  aids   study aids around the book's own solution, which stays as the book wrote it:
         BOOK CHECK, TAKEAWAYS, ANSWER KEY, HINT (prompts/subject/aids.md).
From prompt s5 the hint is one to three numbered tiers (%%% BEGIN HINT 1 ...; see
common.split_hint_tiers); a reply with the single HINT block reads as one tier.
Both prompts are filled from the subject's profile (prompts/subject/profiles/<slug>.md, one
"## name" section per {{NAME}} placeholder) and the shared answer-key rules
(prompts/subject/answer_key.md). The answer key goes to questions.answer_key as JSON
(pipeline/answer_key_spec.md) and its readable form to `answer`.

run_subjects.py sends the questions; run.judge_one hands their replies to validate_reply and
assemble_one here, so the judge (here or on the other machine) settles them like math replies.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from common import (
    PROMPTS_DIR,
    REPO_DIR,
    asked_sentence,
    check_web_parts,
    content_problems,
    drop_doubled_hint_ends,
    drop_outside_markers,
    fetch_question,
    get_status,
    hint_piece_name,
    hint_tier_checks,
    hint_tier_of,
    is_blank,
    kept_hint_tiers,
    log_event,
    model_display,
    negative_by_name,
    now_iso,
    pipeline_wrote,
    q_dir,
    question_images,
    queue_more_hints,
    read_text,
    repair_line_slips,
    repair_text_slips,
    settle_hint_tiers,
    split_hint_tiers,
    strip_code_fences,
    teximages_dir,
    upsert_status,
    write_json,
    write_text,
)

SUBJECT_PROMPTS = PROMPTS_DIR / "subject"
TAXONOMY_JSON = REPO_DIR / "taxonomy" / "taxonomy.json"
MODES = ("solve", "aids", "rewrite")
# rewrite (owner 2026-12-04, JEE): the stored solution is rewritten to be clearer; the reply has the solve
# sections after a BOOK CHECK line, and its solution goes where a solve's does (the book's solution stays)
WITH_BOOK = ("aids", "rewrite")

SOLVE_MARKERS = [
    "%%% BEGIN SOLUTION", "%%% END SOLUTION",
    "%%% BEGIN NOTES", "%%% END NOTES",
    "%%% BEGIN TAKEAWAYS", "%%% END TAKEAWAYS",
    "%%% BEGIN ANSWER KEY", "%%% END ANSWER KEY",
    "%%% BEGIN HINT", "%%% END HINT",
]
AIDS_MARKERS = [
    "%%% BOOK CHECK:",
    "%%% BEGIN TAKEAWAYS", "%%% END TAKEAWAYS",
    "%%% BEGIN ANSWER KEY", "%%% END ANSWER KEY",
    "%%% BEGIN HINT", "%%% END HINT",
]
REWRITE_MARKERS = ["%%% BOOK CHECK:"] + SOLVE_MARKERS


def markers_for(mode: str) -> list[str]:
    return {"solve": SOLVE_MARKERS, "aids": AIDS_MARKERS, "rewrite": REWRITE_MARKERS}[mode]
KINDS = ("NUMBER", "CHOICE", "TRUEFALSE", "EXPRESSION", "POINTS")
# A reply that writes out a tool call (the solver has no tools; seen when a question asks for a
# computer solution): the feedback says so plainly, since a missing marker alone does not explain it.
TOOL_CALL = re.compile(r"<(?:\w+:)?invoke\s+name=|<parameter\s+name=")
TOOL_CALL_ERROR = ("the reply tries to run a tool, but no tools are available here: do every computation inside "
                   "the solution itself (by hand, or a clearly described numerical scheme with the values it gives), "
                   "and write the whole reply in the required format from its first line")
# How run.judge_one words a blind re-solve after a disagreement with the stored answer.
MISMATCH_REASON = "its final answer did not match the stored reference answer"

# Prose that points at a figure the question does not carry. Unlike the math run's rule, a
# question that asks the student to draw ("explain with a neat sketch") is not skipped: the
# solution describes the sketch instead.
FIGURE_REF = re.compile(
    r"\bfig(?:ure)?\.?\s*\d"
    r"|\b(?:figure|diagram|sketch|graph|picture|drawing)\s+(?:shown|below|above|given|alongside)\b"
    r"|\b(?:shown|given|illustrated)\s+(?:in|below|above)\s+(?:the\s+)?(?:fig|figure|diagram|sketch|graph)\b"
    r"|\b(?:shown|given)\s+(?:below|above)\b"
    r"|\bthe following (?:figure|diagram|picture|graph)\b",
    re.I,
)
IMG_RE = re.compile(r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}")
# Hint markers of the numbered form (common.split_hint_tiers), for repair_reply.
HINT_NUMBERED = re.compile(r"%%% (?:(?:BEGIN|END) )?HINT \d+")
HINT_OPEN = re.compile(r"%%% (?:BEGIN )?HINT(?: \d+)?")


def subj_cfg(cfg: dict) -> dict:
    s = cfg.get("subjects")
    if not s or not s.get("profiles"):
        raise SystemExit("config.json has no subjects.profiles")
    return s


def figure_reason(latex: str) -> str | None:
    """Why a question cannot be solved without a figure it does not carry, or None."""
    names = IMG_RE.findall(latex)
    if names:
        return "references image(s): " + ", ".join(n.strip() for n in names[:3])
    m = FIGURE_REF.search(latex)
    return f"text refers to a figure ('{m.group(0)}')" if m else None


def attachments(cfg: dict, q: dict, mode: str) -> tuple[list[tuple[str, Path]], str | None]:
    """The images to send with a question (in aids mode the book solution's too), and why it is
    skipped instead (None: send it). Without config.attach_images figure_reason decides, as before.
    With it, every image named must exist, and a question that points at a figure without an
    \\includegraphics of its own is still skipped. config.subjects.figure_ok_ids lists questions
    the rule flags that were read and need no figure: they are sent."""
    reason = figure_reason(q["latexcode"])
    if reason and not IMG_RE.search(q["latexcode"]) and q["question_id"] in set(subj_cfg(cfg).get("figure_ok_ids") or ()):
        reason = None  # read and found not to need a figure (the rule's hit is a false alarm)
    if not cfg.get("attach_images"):
        return [], reason
    texts = [q["latexcode"]] + ([q["solution"] or ""] if mode in WITH_BOOK else [])
    images, missing = question_images(texts, teximages_dir(cfg))
    if missing:
        return [], missing
    if reason and not IMG_RE.search(q["latexcode"]):
        return [], reason
    return images, None


# --- subjects and prompts -------------------------------------------------------------


@lru_cache(maxsize=1)
def subject_map() -> dict[tuple[str, str, str], str]:
    nodes = json.loads(TAXONOMY_JSON.read_text(encoding="utf-8"))
    return {(n["topic"], n["branch"], n["subtopic"]): n["subject"] for n in nodes}


def subject_of(q: dict) -> str | None:
    return subject_map().get((q["topic"], q["branch"], q["subtopic"]))


def load_profile(cfg: dict, subject: str) -> dict[str, str]:
    slug = subj_cfg(cfg)["profiles"].get(subject)
    if not slug:
        raise SystemExit(f"no profile for subject {subject!r} in config.subjects.profiles")
    text = read_text(SUBJECT_PROMPTS / "profiles" / f"{slug}.md")
    out: dict[str, str] = {}
    for m in re.finditer(r"^## (\w+)\n(.*?)(?=^## |\Z)", text, flags=re.M | re.S):
        out[m.group(1)] = m.group(2).strip()
    need = {"role", "picture", "checks", "notes_title", "notes", "takeaways", "hint_examples", "units"}
    if need - set(out):
        raise SystemExit(f"profile {slug}.md lacks sections: {sorted(need - set(out))}")
    return out


def system_prompt(cfg: dict, mode: str, subject: str) -> str:
    """The system prompt for one subject and mode. Refuses a template that could carry the old
    solution or the stored answer (the aids mode sends the book's solution in the message)."""
    prof = load_profile(cfg, subject)
    # a profile may name its template family (owner 2026-12-04: JEE and Thomas' review questions get prompts of
    # their own): ## family jee -> subject/jee_solve.md, jee_rewrite.md; otherwise subject/<mode>.md
    fam = (prof.get("family") or "").strip()
    tpl_name = f"{fam}_{mode}.md" if fam else f"{mode}.md"
    tpl = read_text(SUBJECT_PROMPTS / tpl_name)
    for banned in ("{{OLD_SOLUTION}}", "{{STORED_ANSWER}}", "{{NEW_SOLUTION}}"):
        if banned in tpl:
            raise SystemExit(f"refusing to build the {mode} prompt: template references {banned}")
    fills = {k.upper(): v for k, v in prof.items() if k != "family"}
    fills.update({
        "NOTES_TITLE": prof["notes_title"].upper(),
        "NOTES_TITLE_LOWER": prof["notes_title"].lower(),
        "ANSWER_KEY_RULES": read_text(SUBJECT_PROMPTS / "answer_key.md").strip().replace("{{UNITS}}", prof["units"]),
        "FORMAT_RULES": read_text(PROMPTS_DIR / "format_rules.md").strip(),
    })
    for k, v in fills.items():
        tpl = tpl.replace("{{" + k + "}}", v)
    leftover = sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", tpl)))
    if leftover:
        raise SystemExit(f"unfilled placeholders in subject/{tpl_name}: {leftover}")
    return tpl.strip() + "\n"


def user_text(q: dict, mode: str, feedback: dict | None, cfg: dict) -> str:
    """The question (and in aids mode the book's solution and answer); a retry adds what the
    checks said, worded as in run.user_text."""
    text = "QUESTION (in LaTeX):\n" + q["latexcode"].strip() + "\n"
    if mode in WITH_BOOK:
        text += "\nTHE BOOK'S SOLUTION (in LaTeX):\n" + q["solution"].strip() + "\n"
        if not is_blank(q["answer"], cfg["empty_answer_sentinels"]):
            text += "\nTHE BOOK'S STATED ANSWER:\n" + q["answer"].strip() + "\n"
    if not feedback:
        return text
    if feedback["kind"] == "feedback":
        bullets = "\n".join(f"- {e}" for e in feedback["errors"])
        text += (
            "\nYour previous reply to this question is below. It was rejected by the automatic checks "
            "for these reasons:\n" + bullets + "\n\n"
            "Write the complete reply again in the required structure with these problems fixed. "
            "Do not mention the previous reply.\n\nPREVIOUS REPLY:\n" + feedback["previous_text"].strip() + "\n"
        )
    elif feedback["reason"].startswith(MISMATCH_REASON):
        # Never the stored answer itself: these books' answers are often wrong, and a solver
        # told the expected value bends its working to reach it.
        text += (
            "\nNote: an earlier attempt at this question gave a final result that disagrees with a reference "
            "answer, which may itself be wrong. Work it carefully from scratch and double-check every final value; "
            "if the question lacks data needed for a result, say so rather than assuming a value.\n"
        )
    elif "output token limit" in feedback["reason"]:  # cut off: the next reply must be shorter
        text += (
            "\nNote: an earlier attempt at this question ran past the output limit and was cut off before it "
            "finished. Keep this reply well within it: give the working the question needs, do not explore "
            "alternatives or repeat checks at length, and complete every section through the hint.\n"
        )
    else:  # blind re-solve
        text += (
            f"\nNote: an earlier attempt at this question was rejected ({feedback['reason']}). "
            "Work it carefully from scratch and double-check every final value before writing it.\n"
        )
    return text


# --- reply parsing --------------------------------------------------------------------


def split_sections(text: str, markers: list[str]) -> tuple[dict | None, list[str]]:
    """{marker: line index} for a reply that has every marker exactly once, in order, and
    nothing outside the sections; else (None, errors)."""
    errors: list[str] = []
    lines = text.replace("\r\n", "\n").split("\n")
    pos: dict[str, list[int]] = {}
    for i, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("%%%"):
            continue
        m = next((m for m in markers if s == m or (m.endswith(":") and s.startswith(m))), None)
        if m is None:
            errors.append(f"line {i + 1}: unexpected marker line '{s[:60]}'")
        else:
            pos.setdefault(m, []).append(i)
    for m in markers:
        if len(pos.get(m, [])) != 1:
            errors.append(f"marker '{m}' appears {len(pos.get(m, []))} times (expected exactly once)")
    if errors:
        return None, errors
    order = [pos[m][0] for m in markers]
    if order != sorted(order):
        return None, ["marker lines are out of order"]
    if "\n".join(lines[: order[0]]).strip():
        errors.append(f"content before the {markers[0]} marker")
    if "\n".join(lines[order[-1] + 1:]).strip():
        errors.append(f"content after the {markers[-1]} marker")
    for i, m in enumerate(markers[:-1]):
        if m.startswith("%%% END") or m.endswith(":"):
            if "\n".join(lines[order[i] + 1: order[i + 1]]).strip():
                errors.append(f"content between sections after '{m}'")
    return {"lines": lines, "pos": dict(zip(markers, order))}, errors


def repair_reply(text: str, markers: list[str]) -> tuple[str, list[str]]:
    """Mechanical repairs of the two slips the solver makes most, done before any check:
    \\emph{...}, \\textit{...} or \\textbf{...} closed with a markdown * or ** instead of a
    brace (only on a line whose braces do not balance), and a marker line that is missing at
    the very start, misnamed (%%% HINT, an END of the wrong section) or doubled next to the
    right one. A line break with extra space (\\\\[4pt]) becomes a plain one, a star just
    inside an emphasis's closing brace (\\emph{word*}) is dropped, \\lt and \\gt (web view only)
    become < and >, and POINT lines the answer key puts under a part that is not a POINTS part
    (a checklist of steps after a NUMBER) are dropped. Everything repaired still goes through
    every check; the repairs are reported. The line repairs are common.repair_line_slips, and an
    END line written again after the hint's END goes (common.drop_doubled_hint_ends)."""
    lines = text.replace("\r\n", "\n").split("\n")
    # owner 2026-12-04 ("repair formatting failures instead of re-solving"): also markdown bold,
    # unescaped % & #, typographic characters, text outside the sections, an over-long 'what it is'
    notes = repair_line_slips(lines) + drop_doubled_hint_ends(lines) + repair_text_slips(lines)

    def same(s: str, m: str) -> bool:
        s = s.strip()
        return s == m or (m.endswith(":") and s.startswith(m))

    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if (first is not None and not lines[first].strip().startswith("%%%") and not markers[0].endswith(":")
            and not any(same(line, markers[0]) for line in lines) and sum(same(line, markers[1]) for line in lines) == 1):
        lines.insert(first, markers[0])
        notes.append(f"missing first marker '{markers[0]}' added")
    notes += drop_outside_markers(lines, markers[0])
    at = [i for i, line in enumerate(lines) if line.strip().startswith("%%%")]
    drop: set[int] = set()
    k = 0  # the marker expected next
    for j, i in enumerate(at):
        if k >= len(markers):
            break
        s, want = lines[i].strip(), markers[k]
        if want == "%%% BEGIN HINT" and any(HINT_NUMBERED.fullmatch(lines[x].strip()) for x in at[j:]):
            repair_hint_tiers(lines, at[j:], notes)  # the hint is the last section
            break
        if same(s, want):
            k += 1
            continue
        nxt = lines[at[j + 1]].strip() if j + 1 < len(at) else None
        if nxt is not None and same(nxt, want):
            drop.add(i)
            notes.append(f"stray marker '{s[:40]}' dropped")
        elif want.startswith("%%% BEGIN ") and s == "%%% " + want[len("%%% BEGIN "):]:
            lines[i] = want
            notes.append(f"'{s}' read as '{want}'")
            k += 1
        elif want.startswith("%%% END ") and s.startswith("%%% END "):
            lines[i] = want
            notes.append(f"'{s}' read as '{want}'")
            k += 1
        else:
            break
    in_key, kind = False, None
    for i, line in enumerate(lines):
        s = line.strip()
        if s == "%%% BEGIN ANSWER KEY":
            in_key, kind = True, None
        elif s == "%%% END ANSWER KEY":
            in_key = False
        elif in_key and s.startswith("PART "):
            f = [x.strip() for x in s[len("PART "):].split("|")]
            kind = f[1] if len(f) > 1 else None
            # 'what it is' is a plain label of at most 100 characters: = : ; [ ] _ get plain spellings
            # (at x = 0.8 m -> at x equal to 0.8 m; N_SE -> NSE) and a longer one is cut at a word
            ask = {"NUMBER": 4, "CHOICE": 3, "TRUEFALSE": 3, "POINTS": 2}.get(kind)
            if ask is not None and len(f) == ask + 1 + (kind == "NUMBER" and len(f) == 6) and f[ask]:
                new = re.sub(r"\s*=\s*", " equal to ", f[ask])
                new = re.sub(r"\s*[:;]\s*", ", ", new).replace("[", "(").replace("]", ")").replace("_", "")
                if len(new) > 100:
                    new = new[:101].rsplit(" ", 1)[0].rstrip(" ,;:-")
                if new != f[ask]:
                    f[ask] = new
                    lines[i] = line[: len(line) - len(line.lstrip())] + "PART " + " | ".join(f)
                    notes.append(f"line {i + 1}: 'what it is' made a plain label")
        elif in_key and s.startswith("POINT ") and kind not in (None, "POINTS") and i not in drop:
            drop.add(i)
            notes.append(f"line {i + 1}: POINT line under a {kind} part dropped")
    return "\n".join(line for i, line in enumerate(lines) if i not in drop), notes


def repair_hint_tiers(lines: list[str], at: list[int], notes: list[str]) -> None:
    """repair_reply for a hint written in numbered tiers (at: the marker lines from the hint on):
    each opening marker ('%%% BEGIN HINT n', '%%% HINT n', or an unnumbered '%%% BEGIN HINT' among
    numbered ones) is renumbered 1, 2, 3 in order, and an END line that closes an open tier under
    another name ('%%% END HINT', '%%% END HINT m', the END of another section) is read as that
    tier's END. Anything else is left for the checks to report."""
    n, open_tier = 0, None
    for i in at:
        s = lines[i].strip()
        if open_tier is None and HINT_OPEN.fullmatch(s):
            n += 1
            open_tier, want = n, f"%%% BEGIN HINT {n}"
        elif open_tier is not None and s.startswith("%%% END"):
            want, open_tier = f"%%% END HINT {open_tier}", None
        else:
            continue
        if s != want:
            lines[i] = want
            notes.append(f"'{s}' read as '{want}'")


def parse_reply(text: str, mode: str) -> tuple[dict | None, list[str]]:
    """Split a reply into its sections (after repair_reply). parts: solution, notes (None for
    NONE), takeaways, key_text, hint (solve); book_check, takeaways, key_text, hint (aids);
    hint_tiers: every hint tier (one for a reply in the single-block form), hint being tier 1;
    repairs: what repair_reply changed."""
    markers = markers_for(mode)
    text, _ = strip_code_fences(text)
    text, repairs = repair_reply(text, markers)
    folded, tiers, herrs = split_hint_tiers(text.split("\n"))
    if herrs:
        return None, herrs
    sec, errors = split_sections("\n".join(folded), markers)
    if sec is None:
        return None, errors
    lines, pos = sec["lines"], sec["pos"]

    def body(name: str) -> str:
        return "\n".join(lines[pos[f"%%% BEGIN {name}"] + 1: pos[f"%%% END {name}"]]).strip()

    hint = body("HINT")
    if tiers is None:  # the single-block form: one tier
        tiers = [hint] if hint else []
    parts: dict = {"mode": mode, "takeaways": body("TAKEAWAYS"), "key_text": body("ANSWER KEY"),
                   "hint": tiers[0] if tiers else hint, "hint_tiers": tiers, "repairs": repairs}
    if mode in ("solve", "rewrite"):
        parts["solution"] = body("SOLUTION")
        notes = body("NOTES")
        parts["notes"] = None if notes == "" or notes.rstrip(".").strip().upper() == "NONE" else notes
        if not parts["solution"]:
            errors.append("empty solution body")
    if mode in WITH_BOOK:
        bc = lines[pos["%%% BOOK CHECK:"]].strip()[len("%%% BOOK CHECK:"):].strip()
        parts["book_check"] = bc
        if not bc:
            errors.append("empty BOOK CHECK line")
    for name in ("takeaways", "hint"):
        if not parts[name]:
            errors.append(f"empty {name} body")
    if not parts["key_text"]:
        errors.append("empty answer key")
    return parts, errors


# --- the answer key -----------------------------------------------------------------

NUM_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")
UNIT_RE = re.compile(r"[A-Za-z0-9/^ .()*-]+")
ASK_RE = re.compile(r"[A-Za-z0-9 ,.'()/+-]*")
LABEL_RE = re.compile(r"-|[A-Za-z0-9]{1,8}(?:\.[A-Za-z0-9]{1,4}){0,2}")
MAX_TOL_PERCENT = 50
MICRO_BASES = ("m", "s", "F", "H", "A", "V", "W", "g", "mol", "Pa", "J", "C", "T", "Wb", "N", "L", "ohm")


def key_unit(u: str) -> str:
    """The key's display unit from the solver's ASCII unit: percent -> %, degC -> °C, a u
    prefix -> µ; a dash means no unit."""
    u = re.sub(r"\s+", " ", u.strip())
    if u in ("", "-"):
        return ""
    if u.lower() == "percent":
        return "%"
    u = re.sub(r"\bdegC\b", "°C", u)
    u = re.sub(r"\bdegF\b", "°F", u)
    u = re.sub(r"\bdeg\b", "°", u)
    u = re.sub(rf"\bu(?=(?:{'|'.join(MICRO_BASES)})\b)", "µ", u)
    return re.sub(r"ohm\b", "Ω", u)


def unit_latex(u: str) -> str:
    """A key unit as LaTeX inside math mode (ASCII only, as the format rules require)."""
    if u == "%":
        return r"\%"
    if u.startswith("°"):
        rest = u[1:].strip()
        return "^{\\circ}" + (unit_latex(rest) if rest else "")
    s = u.replace("µ", r"\mu{}").replace("Ω", r"\Omega{}").replace("°", "{}^{\\circ}")
    # powers: m^2, s^-1, m^0.5, m^(1/2)
    s = re.sub(r"\^(?:\((-?\d+(?:[./]\d+)?)\)|(-?\d+(?:\.\d+)?))", lambda m: "^{" + (m[1] or m[2]) + "}", s)
    s = s.replace(" ", r"\,")
    return r"\mathrm{" + s + "}"


# Labels the runs below miss (2026-12-07, job 20261207-100434: 731 right CHOICE keys refused, and about 3,600 more
# in the next jobs): a. b. c. d. (Malvino's and Moran's self-tests, inline, one a line or in two columns
# "a. x  c. y / b. z  d. w"), A. B. at a line's start, (A) (B) inside a line (FIITJEE: "... is (A)1 (B)2 (C)3 (D)4",
# often two a line), and labels inside math ((\mathrm{A}), \mathrm{(B)}, (\mathrm {C})).
_DOT_LOWER = re.compile(r"(?:^|(?<=\s))([a-h])\.(?=\s)", re.M)
_DOT_UPPER = re.compile(r"(?m)^[ \t]*([A-H])\.(?=\s)")
_PAREN_UPPER = re.compile(r"(?<![A-Za-z0-9])\(\s*([A-H])\s*\)")  # not f(A), P(A)
# A matrix-match question's Column II, (p) (q) (r) (s) (t): its entries are the options a, b, c, ... the key names for
# each Column I entry (2026-12-07, job 20261207-101853: FIITJEE's Column I (A)-(D) was counted, so every match to (t)
# was refused).
# (a digit may come right before a label: extraction runs the column together, "(p) -1(q) 0(r) 1(s) 4(t) 5")
_PAREN_LIST2 = re.compile(r"(?<![A-Za-z])\(\s*([p-w])\s*\)")
_MATHRM_LABEL = re.compile(r"\\mathrm\s*\{\s*(\(?\s*[A-H]\s*\)?)\s*\}")
# (a) (b) ... in any order and with spaces inside, "( a )" (2026-12-08, Gupta and Joshi: two columns a, c / b, d, and a
# first label "( a )"; the in-order run below missed both)
_PAREN_LOWER = re.compile(r"(?<![A-Za-z0-9])\(\s*([a-h])\s*\)")
# a LaTeX spacing command right before a label ("\quad(\mathrm{C})", FIITJEE) is a space
_TEX_SPACE = re.compile(r"\\(?:qquad|quad|enspace|enskip|hspace\*?\{[^}]*\}|[,;:! ])")
# Numbered options (1) (2) (3) (4) (2026-12-08, JEE Main: 1,607 rows of job 20261208-111555 printed them, often as
# "\text{(1)}\quad ..." in display math). Not f(1), x_(1), 2(1), \mathrm{g}(5), (5)^{1/2}.
_TEXT_NUM_LABEL = re.compile(r"\\(?:text|textbf|textrm|mathrm|mathbf)\s*\{\s*(\(\s*[1-9]\s*\))\s*\}")
_PAREN_NUM = re.compile(r"(?<![A-Za-z0-9_^}\)\]])\(\s*([1-9])\s*\)(?!\s*[\^_])")


def _numbered_options(latex: str) -> int | None:
    """How many numbered labels (1), (2), ... the text prints, in any order, at least two; None otherwise."""
    plain = _TEXT_NUM_LABEL.sub(lambda m: " " + m.group(1), _TEX_SPACE.sub(" ", latex))
    present = {m.group(1) for m in _PAREN_NUM.finditer(plain)}
    n = 0
    while str(n + 1) in present:
        n += 1
    return n if n >= 2 else None


def _labelled_options(latex: str) -> int | None:
    """The most options one kind of label names (a. b. ..., A. B. ... at a line's start, (A) (B) ... anywhere
    after a non-alphanumeric, or a matrix-match Column II's (p) (q) ...): the letters a, b, c, ... (or p, q, ...)
    present, in any order (two columns print a, c before b, d), at least two; None when no kind has two."""
    plain = _TEX_SPACE.sub(" ", _MATHRM_LABEL.sub(lambda m: m.group(1).replace(" ", ""), latex))
    most = None
    # a Column II counts from four entries on: (p) and (q) alone are propositions or parts, not options
    for rx, first, least in ((_DOT_LOWER, "a", 2), (_DOT_UPPER, "A", 2), (_PAREN_UPPER, "A", 2), (_PAREN_LOWER, "a", 2),
                             (_PAREN_LIST2, "p", 4)):
        present = {m.group(1) for m in rx.finditer(plain)}
        n = 0
        while chr(ord(first) + n) in present:
            n += 1
        if n >= least and (most is None or n > most):
            most = n
    return most


def option_count(latex: str) -> int | None:
    """How many options a multiple-choice question prints: the \\items of its first enumerate,
    else (a), (b), ... labels, else (A), (B), ... labels that start a line (JEE and UGPhysics; MMLU-Pro and
    SuperGPQA print up to ten or more, (A) to (J) and on: 2026-11-24, job 20261124-023422 refused 752 keys
    whose option was past (H)). Labels count only in order, so statements (I), (II) are not options. With
    both kinds, the run that ends last is the options: a stem's parts (a), (b), (c) come before them.
    The labels those runs miss (_labelled_options) count too, and the larger count wins: a key the runs
    accept is never refused for them."""
    m = re.search(r"\\begin\{enumerate\}(.*?)\\end\{enumerate\}", latex, flags=re.S)
    if m:
        n = len(re.findall(r"\\item\b", m.group(1)))
        if n:
            return n
    best = None  # (where the run ends, how many labels)
    for pattern, first in ((r"\(([a-h])\)", "a"), (r"(?m)^[ \t]*\(([A-Z])\)", "A")):
        seq, end = 0, -1
        for lab in re.finditer(pattern, latex):
            if ord(lab.group(1)) - ord(first) == seq:
                seq, end = seq + 1, lab.end()
        if seq and (best is None or end > best[0]):
            best = (end, seq)
    found = best[1] if best else None
    more = _labelled_options(latex)
    if more is None and (found or 0) < 2:  # numbered labels only when no letters label the options: numbered
        more = _numbered_options(latex)    # statements beside (A)-(D) keep four options (FIITJEE, JEE Advanced)
    return found if more is None else max(found or 0, more)


def parse_key(key_text: str, question_latex: str) -> tuple[dict | None, list[str]]:
    """The answer key block -> {"v": 1, "parts": [...]} (answer_key_spec.md), or errors."""
    errors: list[str] = []
    parts: list[dict] = []
    current = None
    n_opts = option_count(question_latex)
    for ln, raw in enumerate(key_text.split("\n"), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("POINT "):
            if current is None or current["kind"] != "points":
                errors.append(f"key line {ln}: POINT line not under a POINTS part")
                continue
            current["points"].append(line[len("POINT "):].strip())
            continue
        if not line.startswith("PART "):
            errors.append(f"key line {ln}: neither a PART nor a POINT line: '{line[:60]}'")
            continue
        f = [x.strip() for x in line[len("PART "):].split("|")]
        if len(f) < 2 or f[1] not in KINDS:
            errors.append(f"key line {ln}: expected PART <label> | <{'|'.join(KINDS)}> | ...")
            continue
        label, kind = re.sub(r"^-\s*\.\s*", "", f[0]), f[1]  # "-.1" for the first of several things: "1"
        if not LABEL_RE.fullmatch(label):
            errors.append(f"key line {ln}: bad label '{label[:20]}'")
            continue
        lab = "" if label == "-" else label
        if kind == "NUMBER":
            if len(f) not in (5, 6):
                errors.append(f"key line {ln}: NUMBER needs value | unit | what it is [| TOL n]")
                continue
            value, unit, ask = f[2], f[3], f[4]
            if not NUM_RE.fullmatch(value):
                errors.append(f"key line {ln}: value '{value[:30]}' is not a plain number")
                continue
            if unit not in ("", "-") and not UNIT_RE.fullmatch(unit):
                errors.append(f"key line {ln}: unit '{unit[:30]}' is not plain ASCII")
                continue
            tol = None
            if len(f) == 6:
                m = re.fullmatch(r"TOL\s+(\d+(?:\.\d+)?)\s*(?:percent|%)?", f[5])
                if not m or not 0 < float(m.group(1)) <= MAX_TOL_PERCENT:
                    errors.append(f"key line {ln}: bad tolerance '{f[5][:20]}' (TOL <percent>, at most {MAX_TOL_PERCENT}; "
                                  "a result known only to its order of magnitude is a POINTS part)")
                    continue
                tol = round(float(m.group(1)) / 100, 6)
            num = float(value)
            v = int(num) if re.fullmatch(r"[-+]?\d+", value) else num
            current = {"label": lab, "ask": ask, "kind": "number", "value": v, "unit": key_unit(unit), "tol": tol,
                       "_raw": value}
        elif kind == "CHOICE":
            letters = [x.strip().lower() for x in (f[2] if len(f) > 2 else "").split(",") if x.strip()]
            if not letters or not all(re.fullmatch(r"[a-z]", x) for x in letters):
                errors.append(f"key line {ln}: CHOICE needs option letters (a, b, ...)")
                continue
            if not n_opts:
                errors.append(f"key line {ln}: CHOICE, but the question prints no options; when it names the "
                              "candidates in a sentence, give the right ones as a POINTS part")
                continue
            if any(ord(x) - ord("a") >= n_opts for x in letters):
                errors.append(f"key line {ln}: option {letters} but the question prints {n_opts} options")
                continue
            current = {"label": lab, "ask": f[3] if len(f) > 3 else "", "kind": "choice",
                       "value": letters[0] if len(letters) == 1 else sorted(set(letters))}
            if n_opts:
                current["options"] = n_opts
        elif kind == "TRUEFALSE":
            v = (f[2] if len(f) > 2 else "").upper()
            if v not in ("TRUE", "FALSE"):
                errors.append(f"key line {ln}: TRUEFALSE needs TRUE or FALSE")
                continue
            current = {"label": lab, "ask": f[3] if len(f) > 3 else "", "kind": "truefalse", "value": v == "TRUE"}
        elif kind == "EXPRESSION":
            expr = "|".join(f[2:]).strip()
            if not expr:
                errors.append(f"key line {ln}: empty EXPRESSION")
                continue
            current = {"label": lab, "ask": "", "kind": "expression", "value": expr}
        else:  # POINTS
            current = {"label": lab, "ask": "|".join(f[2:]).strip(), "kind": "points", "points": []}
        if current["ask"] and (not ASK_RE.fullmatch(current["ask"]) or len(current["ask"]) > 100):
            errors.append(f"key line {ln}: 'what it is' must be plain ASCII words, at most 100 characters")
        parts.append(current)
    labels = [p["label"] for p in parts]
    if not parts:
        errors.append("the answer key has no PART line")
    elif "" in labels and len(parts) > 1:
        errors.append("the label - is only for a question with a single thing to answer")
    if len(set(labels)) != len(labels):
        errors.append(f"repeated labels in the answer key: {sorted({x for x in labels if labels.count(x) > 1})}")
    for p in parts:
        if p["kind"] == "points" and not 2 <= len(p["points"]) <= 10:
            errors.append(f"part {p['label'] or '-'}: POINTS needs 3 to 8 POINT lines, has {len(p['points'])}")
    if errors:
        return None, errors
    return {"v": 1, "parts": parts}, []


def public_key(key: dict) -> dict:
    """The key as stored: without the parse bookkeeping (fields starting with _)."""
    return {"v": key["v"], "parts": [{k: v for k, v in p.items() if not k.startswith("_")} for p in key["parts"]]}


def fmt_number(p: dict) -> str:
    """The value as the solver wrote it, with e-notation as a power of ten."""
    s = p.get("_raw") or str(p["value"])
    s = s.lstrip("+")
    if "e" in s or "E" in s:
        mant, exp = re.split(r"[eE]", s)
        return f"{mant} \\times 10^{{{int(exp)}}}"
    return s


def part_display(p: dict) -> str | None:
    """One part of the readable answer (LaTeX), or None for a checklist part."""
    k = p["kind"]
    if k == "number":
        u = p["unit"]
        if not u:
            return f"\\({fmt_number(p)}\\)"
        sep = "" if u.startswith("°") else r"\," if u == "%" else r"\ "
        return f"\\({fmt_number(p)}{sep}{unit_latex(u)}\\)"
    if k == "choice":
        v = p["value"] if isinstance(p["value"], list) else [p["value"]]
        return ", ".join(f"({x})" for x in v)
    if k == "truefalse":
        return "True" if p["value"] else "False"
    if k == "expression":
        return f"\\({p['value']}\\)"
    return None


def answer_display(key: dict) -> str | None:
    """The `answer` field: the key's definite answers, labelled when there are several."""
    shown = [(p["label"], d) for p in key["parts"] if (d := part_display(p)) is not None]
    if not shown:
        return None
    if len(key["parts"]) == 1 and not shown[0][0]:
        return shown[0][1]
    return "; ".join(f"({lab}) {d}" if lab else d for lab, d in shown)


def points_block(key: dict) -> str | None:
    """LaTeX for the checklist parts, as the Key Points section of a generated solution."""
    pts = [p for p in key["parts"] if p["kind"] == "points"]
    if not pts:
        return None
    out = []
    for p in pts:
        items = "\\begin{itemize}\n" + "\n".join(f"\\item {x}" for x in p["points"]) + "\n\\end{itemize}"
        out.append(f"\\textbf{{Part ({p['label']}).}}\n{items}" if p["label"] else items)
    return "\n\n".join(out)


# --- checks ---------------------------------------------------------------------------


# How close a solve's number must be to the source's stored answer, or to another solve's
# (owner 2026-11-12). The judge sets this, not the solver: a key's TOL says how close a student's
# answer must be in the app, and using it here let a solve pass by widening its own check (to 20
# percent and more). A stored value printed with decimals also matches within half a unit of
# its last digit, so the book's rounded 1.1 kW accepts 1.142 kW; that allowance is capped at
# JUDGE_ROUNDING_CAP, since a value printed to one figure says little.
JUDGE_REL_TOL = 0.03
JUDGE_ROUNDING_CAP = 0.05

# Unit differences a stored answer often has: a power of ten (kW against MW, nm against
# angstrom), a fraction against a percentage, per hour or per minute against per second. They
# are tried only when the stored value's unit is missing or differs from the key's: the same
# unit on both sides has to match as it stands (a factor of 1000 is then an error, not a unit).
UNIT_FACTORS = (1, 10, 0.1, 1e3, 1e-3, 1e6, 1e-6, 100, 0.01, 3600, 1 / 3600, 60, 1 / 60)
# Older units the books use, tried with the powers of ten only when one of the two units names
# them: horsepower (metric and imperial) in kW, kilogram-force in N, kilocalories in kJ, atm in kPa;
# also the scale words a key's unit may carry (10 billion USD against \$10{,}000{,}000{,}000).
NAMED_UNIT_FACTORS = {"hp": (0.7355, 0.7457), "kgf": (9.80665,), "kcal": (4.1868,), "atm": (101.325,),
                      "billion": (1e9,), "trillion": (1e12,)}
_POWERS_OF_TEN = (1, 10, 0.1, 100, 0.01, 1e3, 1e-3, 1e4, 1e-4, 1e6, 1e-6)


def _named_factors(ua: str, ub: str) -> list[float]:
    text = f"{ua} {ub}".lower().replace(".", "")
    out: list[float] = []
    for name, fs in NAMED_UNIT_FACTORS.items():
        if name in text:
            out += [x for f in fs for p in _POWERS_OF_TEN for x in (f * p, p / f)]
    return out

_STORED_NUM = re.compile(
    r"(?<![\w.^#])(?P<num>-?\d+(?:\.(?P<dec>\d+))?)"
    r"(?:\s*(?:\\times|\\cdot|×)\s*10\s*\^\s*\{?\s*(?P<exp>-?\d+)\s*\}?|[eE](?P<exp2>[-+]?\d+)\b)?")
_STORED_UNIT = re.compile(r"[ \t]*(%|°\s*[CFK]?|Å|[A-Za-zµΩ][A-Za-z0-9µΩ/^{}·*+.-]*)")
_UNIT_POWER = re.compile(r"(?<=[A-Za-zµΩ)}])\^\s*\{?\s*-?\d+\s*\}?")  # m^{3}, s^-1: part of a unit


# A number that names one of several players, bidders, options and the like (2026-11-26: GameTheory-Bench's
# "Winner: Bidder 2 (\$95), Price: \$10" read as the values 2, 95, 10 failed 91 correct keys)
_ENTITY_LABEL = re.compile(r"(?i)\b(bidders?|players?|firms?|agents?|buyers?|sellers?|candidates?|voters?|options?"
                           r"|strateg(?:y|ies)|alternatives?|projects?|machines?|workers?|jobs?|nodes?|items?)\s+\d+\b")


def _plain_stored(s: str) -> str:
    """A stored answer as plain text for reading values off it: LaTeX wrappers, degrees, ohms,
    micro and angstrom as characters; subscripts (CO_{2}, T_1), part labels and thousands
    separators dropped."""
    t = re.sub(r"\\(?:text|mathrm|textrm|mbox|operatorname)\s*\{([^{}]*)\}", r" \1 ", s)
    t = t.replace("\\$", "")  # a currency sign: -\$724 is -724
    t = re.sub(r"(?<=\d)(?:\{,\}|\\,)(?=\d{3}(?!\d))", ",", t)  # 3{,}978 and 3\,978 are 3,978
    t = t.replace("\\%", "%").replace("$", " ").replace("−", "-").replace("μ", "µ")
    t = re.sub(r"\^\s*\{?\s*\\circ\s*\}?|\\circ\b|\\degree\b", "°", t)
    t = re.sub(r"\\AA\b|\\r\{A\}", "Å", t)
    t = re.sub(r"\\Omega\b", "Ω", t)
    t = re.sub(r"\\mu\b\s*", "µ", t)
    t = re.sub(r"\\[,;:! ]|~|\\q?quad\b|\\(?:left|right)\s*[.()\[\]|]?", " ", t)
    t = re.sub(r"\\[()\[\]]", " ", t)
    t = re.sub(r"_\s*\{[^{}]*\}|_\s*[A-Za-z0-9]", " ", t)
    t = re.sub(r"\(\s*(?:[a-h]|i{1,3}|iv|v|vi{0,3}|\d)\s*\)", " ", t)  # part labels
    t = _ENTITY_LABEL.sub(r"\1", t)  # "Winner: Bidder 2 (\$95)": the 2 names a bidder, it is not a value
    t = re.sub(r"\s+\^", "^", t)  # "m ^{-3}": the power belongs to the unit before it
    return re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)  # thousands separators


def stored_reference(stored: str | None) -> dict | None:
    """What a source's stored answer says, when it is plain enough to compare: option letters,
    true/false, or a list of values, each with the half unit of its last printed digit (0 for
    a plain integer) and the unit written after it ("" when none). Fractions, roots and powers
    are not read."""
    if stored is None:
        return None
    s = stored.strip()
    m = re.fullmatch(r"\(?\s*([A-Ha-h])\s*\)?\.?", s)
    if m:
        return {"kind": "choice", "value": [m.group(1).lower()]}
    if re.fullmatch(r"[A-Ha-h](?:\s*,\s*[A-Ha-h])+", s):
        return {"kind": "choice", "value": sorted({x.strip().lower() for x in s.split(",")})}
    if s.upper() in ("TRUE", "FALSE"):
        return {"kind": "truefalse", "value": s.upper() == "TRUE"}
    if re.search(r"\\d?frac|\\sqrt|\\pi\b|/\s*\d|\d\s*/", s):
        return None
    # Not a list of values: a product (1624 \times 4.187), a complex number or phasor (2.43+j3.97,
    # 2.2 /-46.7), a range (0.45 < a < 0.68, a \pm), or a function of time (187 - 29.9 e^{-0.7t}).
    if re.search(r"\\(?:times|cdot)(?!\s*10\s*\^)|(?<![A-Za-z])j\s*\d|\\angle|∠|/\s*-\s*\d|[<>]|\\[lg]eq?\b|\\pm"
                 r"|e\s*\^|\\exp\b|\\(?:sin|cos|tan|ln|log)\b|\(\s*t\s*\)", s):
        return None
    if re.search(r"\\begin\s*\{(?:array|tabular|aligned|align\*?|cases)\}", s):
        return None  # a table of values: which entry is which part is not readable here
    t = _plain_stored(s)
    masked = _UNIT_POWER.sub(lambda mm: "#" * len(mm.group(0)), t)  # same length as t
    values, halves, units = [], [], []
    for mm in _STORED_NUM.finditer(masked):
        if masked[mm.end():].lstrip().startswith("^"):
            return None  # a power such as 2^{10}
        exp = int(mm.group("exp") or mm.group("exp2") or 0)
        dec = mm.group("dec") or ""
        values.append(float(mm.group("num")) * 10.0 ** exp)
        halves.append(0.5 * 10.0 ** (exp - len(dec)) if dec or exp else 0.0)
        um = _STORED_UNIT.match(t, mm.end())
        units.append(um.group(1) if um else "")
    if not values:
        return None
    return {"kind": "numbers", "value": values, "half": halves, "units": units}


def _unit_id(u: str) -> str:
    """A unit in one spelling for comparing two of them: no spaces or braces, powers as ^n."""
    u = re.sub(r"[\s{}·*]", "", u or "").rstrip(".,;:")
    return re.sub(r"\^\(?([-+]?\d+)\)?", r"^\1", u)


def value_matches(a: float, a_unit: str, b: float, b_unit: str = "", b_half: float = 0.0) -> bool:
    """`a` (a key's value in `a_unit`) is `b`: within JUDGE_REL_TOL or half a unit of b's last
    printed digit (at most JUDGE_ROUNDING_CAP), whichever is wider. A unit factor (UNIT_FACTORS)
    is allowed only when the two units are not the same written unit."""
    ua, ub = _unit_id(a_unit), _unit_id(b_unit)
    same_unit = bool(ua) and ua == ub
    factors = (1,) if same_unit else UNIT_FACTORS + tuple(_named_factors(a_unit, b_unit))
    if b == 0:
        return abs(a) <= max(1e-9, b_half)
    allowed = max(JUDGE_REL_TOL * abs(b), min(b_half, JUDGE_ROUNDING_CAP * abs(b))) * (1 + 1e-9)
    candidates = [a * f for f in factors]
    if {ua, ub} == {"K", "°C"}:  # a temperature in kelvin against one in degrees Celsius
        candidates.append(a - 273.15 if ua == "K" else a + 273.15)
    return any(abs(c - b) <= allowed for c in candidates)


def _values_agree(n_key: int, n_ref: int, match) -> bool:
    """Whether the key's values and the stored ones agree: pairwise in order, or else every
    value of the shorter list (both lists, when as long) matches some value of the other. That
    allows the book answering only some parts, adding intermediate values, listing the parts in
    another order or writing a value two parts share once, but no value goes unchecked."""
    if n_key == n_ref and all(match(i, i) for i in range(n_key)):
        return True
    key_in_ref = all(any(match(i, j) for j in range(n_ref)) for i in range(n_key))
    ref_in_key = all(any(match(i, j) for i in range(n_key)) for j in range(n_ref))
    if n_key == n_ref:
        return key_in_ref and ref_in_key
    return ref_in_key if n_ref < n_key else key_in_ref


def reference_mismatch(key: dict, ref: dict | None, question: str | None = None) -> str | None:
    """Why the key disagrees with the source's stored answer, or None (also when they cannot
    be compared). The comparison never skips a part silently: a stored option or true/false
    value the key has no part for is a mismatch, and differing numbers of values are matched
    as _values_agree says. A quantity negative by its name (common.negative_by_name: a part whose
    ask names one, or the only number of a question asking for one) is compared without its sign."""
    if ref is None:
        return None
    parts = key["parts"]
    if ref["kind"] in ("choice", "truefalse"):
        same = [p for p in parts if p["kind"] == ref["kind"]]
        if not same:
            what = "option" if ref["kind"] == "choice" else "true/false"
            return f"stored answer {ref['value']}, but the key has no {what} part"
        if len(same) > 1:
            return None  # which of several parts the stored answer is for is unknown
        got = same[0]["value"]
        if ref["kind"] == "choice":
            got = sorted(got) if isinstance(got, list) else [got]
        return None if got == ref["value"] else f"key {got}, stored answer {ref['value']}"
    nums = [p for p in parts if p["kind"] == "number"]
    if not nums:
        return None
    vals = ref["value"]
    asks_unsigned = len(nums) == 1 and negative_by_name(asked_sentence(question))
    unsigned = [negative_by_name(p.get("ask")) or asks_unsigned for p in nums]

    def match(i: int, j: int) -> bool:
        a, b = float(nums[i]["value"]), vals[j]
        if unsigned[i]:
            a, b = abs(a), abs(b)
        return value_matches(a, nums[i]["unit"], b, ref["units"][j], ref["half"][j])

    if _values_agree(len(nums), len(vals), match):
        return None
    shown = [q["value"] for q in nums]
    extra = f" ({len(nums)} key values against {len(vals)} stored)" if len(nums) != len(vals) else ""
    return f"key {shown}, stored answer {vals}{extra}"


def keys_agree(a: list[dict], b: list[dict]) -> bool:
    """Two answer keys give the same definite answers: as many numbers, each pair within
    JUDGE_REL_TOL (the solvers' own TOL plays no part), and the same options and true/false
    values. A quantity negative by its name (either part's ask) is compared without its sign."""
    def pick(parts: list[dict], kind: str) -> list[dict]:
        return [p for p in parts if p["kind"] == kind]

    def norm(v):
        return sorted(v) if isinstance(v, list) else v

    def same(x: dict, y: dict) -> bool:
        u, v = float(x["value"]), float(y["value"])
        if negative_by_name(x.get("ask")) or negative_by_name(y.get("ask")):
            u, v = abs(u), abs(v)
        return value_matches(u, x["unit"], v, y["unit"])

    na, nb = pick(a, "number"), pick(b, "number")
    if len(na) != len(nb) or not all(same(x, y) for x, y in zip(na, nb)):
        return False
    for kind in ("choice", "truefalse"):
        ca, cb = pick(a, kind), pick(b, kind)
        if len(ca) != len(cb) or any(norm(x["value"]) != norm(y["value"]) for x, y in zip(ca, cb)):
            return False
    return bool(na or pick(a, "choice") or pick(a, "truefalse"))


def earlier_agreement(qid: int, attempt: int, q: dict, mode: str) -> int | None:
    """The latest earlier attempt whose answer key gives the same definite answers as this one's
    (a tie-break agreeing with an earlier solve against the stored answer), or None."""
    d = q_dir(qid)
    now = parse_reply(read_text(d / f"solver_{attempt}.tex"), mode)[0]
    key, _ = parse_key(now["key_text"], q["latexcode"]) if now else (None, [])
    if key is None:
        return None
    for att in range(attempt - 1, 0, -1):
        f = d / f"solver_{att}.tex"
        parts = None
        for m in ([mode] + [x for x in ("solve", "rewrite", "aids") if x != mode]) if f.exists() else []:
            parts = parse_reply(read_text(f), m)[0]
            if parts is not None:
                break
        old, _ = parse_key(parts["key_text"], q["latexcode"]) if parts else (None, [])
        if old is not None and keys_agree(key["parts"], old["parts"]):
            return att
    return None


def hint_leaks(hint: str, key: dict) -> list[str]:
    """The hint must not carry a value of the key."""
    errs = []
    flat = re.sub(r"\s+", "", hint)
    for p in key["parts"]:
        if p["kind"] == "number":
            raw = p.get("_raw") or str(p["value"])
            digits = re.sub(r"[^0-9.]", "", raw.split("e")[0].split("E")[0]).strip(".")
            if len(digits.replace(".", "")) >= 2 and re.search(rf"(?<![\d.]){re.escape(digits)}(?![\d])", hint):
                errs.append(f"leak: hint contains the value {digits} of part {p['label'] or '-'}")
        elif p["kind"] == "expression":
            e = re.sub(r"\s+", "", p["value"])
            if len(e) >= 3 and e in flat:
                errs.append(f"leak: hint contains the expression of part {p['label'] or '-'}")
    return errs


def validate_reply(qid: int, text: str, cfg: dict, q: dict, mode: str, stored_answer: str | None,
                   compile_checks: bool = True) -> dict:
    """Mechanical checks on one reply, as validate.validate_solver_text does for math:
    structure, the answer key, LaTeX rules, length, the source's stored answer, and (with
    compile_checks) the PDF and web-view checks. No model is consulted."""
    res: dict = {"question_id": qid, "mode": mode, "checked_at": now_iso(), "errors": [], "hint_errors": [],
                 "answer_mismatch": False}
    if TOOL_CALL.search(text):
        res["errors"].append(TOOL_CALL_ERROR)
    parts, errs = parse_reply(text, mode)
    res["errors"] += [f"structure: {e}" for e in errs]
    if parts is None:
        res.update(ok=False, hint_ok=False)
        return res
    if parts["repairs"]:
        res["repairs"] = parts["repairs"]
    key, kerrs = parse_key(parts["key_text"], q["latexcode"])
    res["errors"] += [f"answer key: {e}" for e in kerrs]
    main: dict[str, str] = {}
    if mode in ("solve", "rewrite"):
        main["solution"] = parts["solution"]
        if parts["notes"]:
            main["notes"] = parts["notes"]
    main["takeaways"] = parts["takeaways"]
    if key is not None:
        disp = answer_display(key)
        if disp:
            main["answer"] = disp
        pb = points_block(key)
        if pb:
            main["points"] = pb
        res["answer_key"] = public_key(key)
        res["answer_display"] = disp
    for name, body in main.items():
        res["errors"] += [f"rules [{name}]: {p}" for p in content_problems(body)]
    if mode in ("solve", "rewrite"):
        n = len(parts["solution"])
        lo = int(subj_cfg(cfg).get("solution_min_chars", 400))
        if n < lo:
            res["errors"].append(f"length: solution {n} chars < min {lo}")
        if key is not None and any(p["kind"] != "points" for p in key["parts"]) and "Final answer:" not in parts["solution"]:
            res["errors"].append("solution body has no 'Final answer:' line")
    if mode in WITH_BOOK:
        bc = parts["book_check"]
        res["book_check"] = bc
        if not re.fullmatch(r"OK\.?", bc, flags=re.I):
            res["book_problem"] = bc[:300]

    # Each hint tier gets the checks the single hint got; the leading tiers that pass are kept.
    tiers = parts["hint_tiers"] or [parts["hint"] or ""]
    tier_errs = hint_tier_checks(tiers, cfg, (lambda h: hint_leaks(h, key)) if key is not None else (lambda h: []))

    if compile_checks and not res["errors"]:
        from check_pdf import check_parts

        pieces = dict(main)
        for k, tier in enumerate(tiers):
            pieces[hint_piece_name(k)] = tier
        pdf = check_parts(pieces, cfg=cfg)
        res["pdf_ok"] = pdf["ok"]
        for e in pdf["errors"]:
            k = hint_tier_of(e, len(tiers))
            (tier_errs[k] if k is not None else res["errors"]).append(f"pdf: {e}")
        if not pdf["ok"]:
            res["pdf_log_tail"] = pdf["log_tail"][-1200:]
        web = check_web_parts(pieces, q_dir(qid))
        res["web_ok"] = web["ok"]
        for e in web["errors"]:
            k = hint_tier_of(e, len(tiers))
            (tier_errs[k] if k is not None else res["errors"]).append(f"web: {e}")

    if key is not None and not res["errors"]:
        why = reference_mismatch(key, stored_reference(stored_answer), q["latexcode"] if q else None)
        if why:
            res["answer_mismatch"] = True
            res["stored_answer"] = stored_answer
            res["mismatch"] = why
    res["ok"] = not res["errors"]
    settle_hint_tiers(res, tiers, tier_errs)
    return res


# --- assemble -------------------------------------------------------------------------


def title(t: str) -> str:
    return f"\\medskip\\noindent\\textbf{{{t}}}"


def assemble_one(qid: int, cfg: dict, app, pc) -> dict:
    """Store a passed reply: the generated solution (solve) or the takeaways block (aids), the
    readable answer, the answer key and the hint, queued for apply_fields like math fills.
    Whether answer_key and takeaways are still empty is decided when they are written (the
    judging machine's copy of the question has neither column)."""
    from check_pdf import check_pdf

    row = get_status(pc, qid)
    # The version the reply was written with (the config may have moved on since it was sent).
    pv = row["prompt_version"] or subj_cfg(cfg)["prompt_version"]
    q = fetch_question(app, qid)
    d = q_dir(qid)
    acc = int(row["accepted_attempt"])
    mode = row["mode"]
    text, _ = strip_code_fences(read_text(d / f"solver_{acc}.tex"))
    parts, errs = parse_reply(text, mode)
    key, kerrs = parse_key(parts["key_text"], q["latexcode"]) if parts else (None, [])
    if parts is None or key is None:
        return {"question_id": qid, "ok": False, "errors": errs + kerrs}
    tiers = kept_hint_tiers(row, d, parts["hint_tiers"])
    hint = tiers[0] if tiers else None
    more = json.dumps(tiers[1:], ensure_ascii=False) if len(tiers) > 1 else None
    acc_model = row["solver2_model"] if acc >= 2 else row["solver1_model"]
    acc_effort = row["solver2_effort"] if acc >= 2 else row["solver1_effort"]
    attribution = f"\\hfill [Generated by {model_display(cfg, acc_model)} at {acc_effort} effort]"
    prof = load_profile(cfg, row["subject"])

    final = takeaways_value = None
    if mode in ("solve", "rewrite"):
        blocks = [parts["solution"].strip()]
        if parts["notes"]:
            blocks += [title(prof["notes_title"]), parts["notes"].strip()]
        blocks += [title("Takeaways"), parts["takeaways"].strip()]
        pb = points_block(key)
        if pb:
            blocks += [title("Key Points"), pb]
        final = "\n\n".join(blocks) + "\n\n" + attribution + "\n"
    else:
        takeaways_value = parts["takeaways"].strip() + "\n\n" + attribution
    answer_value = answer_display(key)
    key_json = json.dumps(public_key(key), ensure_ascii=False)

    errors: list[str] = []
    pieces = {}
    tier_pieces = tuple((hint_piece_name(k), t) for k, t in enumerate(tiers))
    for name, body in (("final", final), ("takeaways", takeaways_value), ("answer", answer_value), *tier_pieces):
        if body:
            pieces[name] = body
            r = check_pdf(body, cfg=cfg)
            errors += [f"pdf[{name}]: {e}" for e in r["errors"]]
    w = check_web_parts(pieces, d)
    errors += [f"web{e}" for e in w["errors"]]
    if errors:
        write_json(d / "assemble_errors.json", {"errors": errors, "at": now_iso()})
        upsert_status(pc, qid, status="needs_human_review", note="assembled content failed checks: " + "; ".join(errors)[:300])
        log_event(pc, qid, "assemble", "FAILED: " + "; ".join(errors)[:300])
        return {"question_id": qid, "ok": False, "errors": errors}

    if final:
        write_text(d / "final.tex", final)
    else:
        write_text(d / "takeaways.tex", takeaways_value)
    write_json(d / "answer_key.json", public_key(key))
    sentinels = cfg["empty_answer_sentinels"]
    ans_empty = is_blank(q["answer"], sentinels) or pipeline_wrote(pc, qid, "answer", q["answer"])
    hint_empty = is_blank(q["hints"]) or pipeline_wrote(pc, qid, "hints", q["hints"])
    fill_answer = answer_value if (ans_empty and answer_value and row["status"] == "passed") else None
    # A tie-break that agreed with an earlier solve against the stored answer replaces that answer.
    # an accepted tie-break or review solve that disagrees with the stored answer replaces it
    reviewed = "review_from" in row.keys() and row["review_from"]
    replace_answer = answer_value if ((row["tiebreak"] or reviewed) and row["answer_mismatch"] and answer_value) else None
    if replace_answer:
        fill_answer = None
    fill_hint = hint if (hint_empty and hint) else None
    fill_more = more if fill_hint else None  # tiers 2-3 go wherever tier 1 goes
    gen_col = cfg.get("generated_solution_column") or "generated_solution"
    fields = ((gen_col, final), ("takeaways", takeaways_value), ("answer", fill_answer),
              ("answer_replace", replace_answer), ("answer_key", key_json), ("hints", fill_hint))
    write_json(d / "final_app.json", {"question_id": qid, "mode": mode, "subject": row["subject"],
                                      **{f: v for f, v in fields}, **({"more_hints": fill_more} if fill_more else {}),
                                      "status": row["status"], "accepted_attempt": acc,
                                      "model": acc_model, "effort": acc_effort,
                                      "prompt_version": pv})
    pc.execute(
        """INSERT OR REPLACE INTO finals
           (question_id, status, final_tex, solution_tex, rigor_tex, takeaways_tex, answer_type, answer_tex,
            hint_tex, answer_field_value, hint_field_value, answer_filled, hint_filled, prompt_version, created_at,
            mode, answer_key, book_check, more_hints_tex)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (qid, row["status"], final, parts.get("solution"), parts.get("notes"), parts["takeaways"], "KEY",
         answer_value, hint, fill_answer or replace_answer, fill_hint, 0, 0, pv, now_iso(),
         mode, key_json, parts.get("book_check"), more),
    )
    for field, value in fields:
        if value is None:
            continue
        if not pc.execute("SELECT 1 FROM provenance WHERE question_id=? AND field=? AND applied_at IS NULL",
                          (qid, field)).fetchone():
            pc.execute("INSERT INTO provenance (question_id, field, value, prompt_version, created_at) VALUES (?,?,?,?,?)",
                       (qid, field, value, pv, now_iso()))
            if field == "hints":
                queue_more_hints(pc, qid, fill_more, pv)
    pc.commit()
    upsert_status(pc, qid, assembled=1)
    log_event(pc, qid, "assemble", f"ok ({mode}); fills answer={fill_answer is not None} hint={fill_hint is not None}"
                                   + ("; replaces the stored answer" if replace_answer else ""))
    return {"question_id": qid, "ok": True, "mode": mode, "answer_field": fill_answer, "parts": len(key["parts"])}
