"""subjects.option_count: how many options a multiple-choice question prints, for the answer key check."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline" / "scripts"))

import subjects  # noqa: E402


def _mcq(letters: str, stem: str = "Which is right?") -> str:
    return stem + "\n\n" + "\n\n".join(f"({x}) option {x}" for x in letters)


def test_ten_and_more_options_are_counted() -> None:
    # 2026-11-24 (job 20261124-023422): MMLU-Pro and SuperGPQA print (A) to (J); SUPERChem to (K)
    assert subjects.option_count(_mcq("ABCDEFGHIJ")) == 10
    assert subjects.option_count(_mcq("ABCDEFGHIJK")) == 11
    assert subjects.option_count(_mcq("ABCD")) == 4


def test_statements_numbered_in_roman_are_not_options() -> None:
    stem = "Consider the statements:\n(I) the first\n(II) the second\n(III) the third\nWhich are true?"
    assert subjects.option_count(_mcq("ABCD", stem)) == 4


def test_a_key_past_the_eighth_option_is_read() -> None:
    q = _mcq("ABCDEFGHIJ")
    spec, errors = subjects.parse_key("PART a | CHOICE | j | the right option", q)
    assert not errors and spec["parts"][0]["value"] == "j" and spec["parts"][0]["options"] == 10


def test_the_options_after_a_stems_lettered_parts_are_counted() -> None:
    # 2026-11-24: MMLU-Pro stems ask (a), (b), (c), then print (A) to (J)
    stem = "(a) How many lines? (b) How far apart? (c) How wide a prism?\n\nExactly one option is correct."
    assert subjects.option_count(_mcq("ABCDEFGHIJ", stem)) == 10
    # lowercase options after uppercase labels in the stem (JEE matching lists): the options are the lowercase run
    match = "(A) first\n(B) second\nMatch each with:\n\n(a) p\n\n(b) q\n\n(c) r\n\n(d) s"
    assert subjects.option_count(match) == 4


def test_dot_labels_are_counted() -> None:
    # 2026-12-07 (job 20261207-100434): Malvino's self-tests print a. b. c. d., inline, one a line or in two columns
    inline = r"\textbf{An ideal voltage source has} a. Zero internal resistance b. Infinite internal resistance " \
             r"c. A load-dependent voltage d. A load-dependent current"
    assert subjects.option_count(inline) == 4
    lines = "Which of the following devices revolutionized the computer industry?\na. JFET\nb. D-MOSFET\nc. E-MOSFET\nd. Power FET"
    assert subjects.option_count(lines) == 4
    columns = "The voltage gain of a D-MOSFET amplifier is dependent on\na. \\(R_{D}\\) c. \\(g_{m}\\)\nb. \\(R_{L}\\) d. All of the above"
    assert subjects.option_count(columns) == 4
    spec, errors = subjects.parse_key("PART - | CHOICE | d", columns)
    assert not errors and spec["parts"][0]["options"] == 4


def test_inline_uppercase_labels_are_counted() -> None:
    # FIITJEE prints its options inside a line, often two a line, and sometimes inside math
    assert subjects.option_count("the number of such lines is (A)1 (B)2 (C)3 (D)4") == 4
    two = "If all four angles are right angles, then\n(A) they cannot be coplanar (B) they are coplanar\n" \
          "(C) they may be coplanar (D) no such points exist"
    assert subjects.option_count(two) == 4
    assert subjects.option_count("The number of solutions is\n\\(\\mathrm{(A)}0\\) (B)2\n(C)4 (D)3") == 4
    assert subjects.option_count("the ratio is\n\\((\\mathrm{A}) \\frac{7}{3}\\)\n(B) \\(\\frac{5}{4}\\)\n"
                                 "(C) \\(\\frac{19}{13}\\)\n(D) \\(\\frac{15}{19}\\)") == 4


def test_function_notation_and_a_lone_label_are_not_options() -> None:
    assert subjects.option_count("Find P(A) and P(B) when A and B are independent.") is None
    assert subjects.option_count("Part a. Find the current.") is None


def test_matrix_match_column_two_labels_are_the_options() -> None:
    # 2026-12-07 (job 20261207-101853): FIITJEE matrix-match, Column I (A)-(D), Column II (p)-(t); the key gives each
    # Column I entry its matches as a-e for p-t
    q = ("Match Column I with Column II.\n\\begin{tabular}{llll}\n(A) & first & (p) & 2 \\\\\n(B) & second & (q) & 3 \\\\\n"
         "(C) & third & (r) & 5 \\\\\n(D) & fourth & (s) & 4 \\\\\n & & (t) & 1 \\\\\n\\end{tabular}")
    assert subjects.option_count(q) == 5
    spec, errors = subjects.parse_key("PART A | CHOICE | d, e\nPART B | CHOICE | a\nPART C | CHOICE | b, c\nPART D | CHOICE | e", q)
    assert not errors


def test_propositions_p_and_q_alone_are_not_options() -> None:
    assert subjects.option_count("Show that (p) implies (q) when p and q are propositions.") is None
    assert subjects.option_count("Prove (p), (q) and (r).") is None


def test_lowercase_labels_with_spaces_or_in_two_columns_are_counted() -> None:
    # 2026-12-08 (Gupta and Joshi): a first label "( a )", and two columns a, c / b, d
    assert subjects.option_count("is equal to:\n\n( a ) one\n\n(b) two\n\n(c) three\n\n(d) four") == 4
    assert subjects.option_count("a parabola with:\n\n(a) vertex\n\n(c) directrix\n\n(b) focus\n\n(d) latus rectum") == 4


def test_labels_after_a_tex_space_are_counted() -> None:
    # 2026-12-08 (FIITJEE): options in display math, "\quad(\mathrm{C})"
    q = ("find the height.\n\\[\n(\\mathrm{A})\\frac{1}{g}\\quad(\\mathrm{C})\\frac{2}{g}\n\\]\n\n"
         "\\[\n(\\mathrm {B}) \\frac{3}{g}\\quad(\\mathrm {D}) \\frac{4}{g}\n\\]")
    assert subjects.option_count(q) == 4



def test_numbered_options_are_counted() -> None:
    # 2026-12-08 (job 20261208-111555, JEE Main): "(1) ... (4)" inline, and "\text{(1)}\quad ..." in display math
    assert subjects.option_count("The area is: (1) \\(\\frac{14}{3}\\) (2) \\(\\frac{56}{3}\\) (3) 8 (4) 9") == 4
    q = "Then\n\\[\n\\text{(1)}\\quad x=1\n\\]\n\\[\n\\text{(2)}\\quad x=2\n\\]\n\\[\n\\text {(3)}\\quad x=3\n\\]\n(4) x=4"
    assert subjects.option_count(q) == 4
    spec, errors = subjects.parse_key("PART a | CHOICE | c", q)
    assert not errors


def test_numbers_in_maths_are_not_options() -> None:
    # f(1), \mathrm{g}(5), (5)^{1/2} are values, not labels
    assert subjects.option_count("Find f(1) + f(2) where \\(\\mathrm{g}(3)\\) and \\((5)^{1/2}\\) are known.") is None
    assert subjects.option_count("Roots of x^2+(20)^{1/4}x+(5)^{1/2}=0: (1) 10 (2) 100 (3) 50 (4) 160") == 4


def test_numbered_statements_beside_lettered_options_keep_the_letters() -> None:
    q = "Statements (1) x>0 (2) y>0 (3) z>0 (4) w>0 (5) v>0. Which hold?\n(A) 1 and 2\n(B) 2 and 3\n(C) 3 and 4\n(D) all"
    assert subjects.option_count(q) == 4
