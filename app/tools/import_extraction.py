"""
Import the Extraction data set: competition archives and probability and physics textbooks, OCR'd to LaTeX
-----------------------------------------------------------------------------------------------------------
Owner 2026-11-27: "C:\\Users\\Lenovo\\Downloads\\dataset.zip Extract all the content from this zip, and integrate them
into the database. Integration includes normalizing the source and subsource to fit current guidelines, routing
unsolved questions to their suitable solvers, making sure images are imported correctly, embedding and
classification."

The zip (folder dataset/) was built on the owner's machine from twelve archives of PDFs (429 PDFs) with a local OCR
tool and checked against the PDFs (its README says how): questions.jsonl holds 7,155 problems, one a line, with
their answers, solutions and notes as LaTeX, the figures they use under figures/, and per problem the source and a
subsource dict read from the document. Fields used here: id, collection, source, subsource, question (the statement
rewritten to stand by itself where the document's leaned on something it does not state), answer, solutions
([{title, tex}]), notes (remarks, comments; on a camp sheet without solutions, hints), figures, same_problem_as.

Kept as the bank stores them:
  * source: the bank's name for the competition or book (SOURCES; the bank's own names where it has the source).
  * subsource: a group, never an id (owner 2026-11-23): competitions "<year>" or "<year>, <paper/round/category>"
    ("2015, Fall, Junior A-Level", "2012, Senior", "2017, Session A"); camp handouts "<year>, Winter Camp";
    books "Chapter <n>" (Chenlo's book has topics: "Topic <n>"). The dataset's id, collection and the rest of its
    subsource go in the map (MAP_PATH), not the bank.
  * latexcode: the statement; answer: the short answer where printed; solution: the solutions in order (each under
    its title when there are several), then the notes (remarks and comments); a row without a solution keeps its
    notes as hints (the camp sheets' hints).
  * figures: copied to the app's image folder as extr-<sha1 of the file[:16]>.<ext>, and every \\includegraphics
    names that file with the bank's options ([max width=<w>\\textwidth, alt={}]; a trim/clip is kept).
  * Physics Brawl's first 2012 round is printed in Czech only (40 problems): left out (owner 2026-11-27: "Delete
    non-english questions").
  * Sources the bank already had (IN_BANK: Dekking et al., the Canadian Mathematical Olympiad, the University of
    Toronto competition) are left out whole (owner 2026-11-27); the Tournament of Towns, of which the bank held 35
    problems against the set's 480, adds the problems the bank lacks.
  * Duplicates: one row of each same_problem_as group (one with a solution, from the competition rather than a camp
    sheet), near-duplicates inside the set (85% of 5-word shingles), and problems the bank has
    (import_answer_sets.duplicates) are not added; the bank's matches are listed and kept in the map.

The extra books, part 1 (owner 2026-11-28: "C:\\Users\\Lenovo\\Downloads\\dataset-extra-part1.zip Extract the questions
from this as well, and integrate them into the database the same way"): the same format, folder dataset-extra-part1/,
1,062 problems of the CEMC's Euclid, Fermat and Hypatia contests with their solutions (collection extra_books). The
printed instruction of Fermat's Part C (answers coded as two digits) is left out; each question says what it asks for.
Part 2 (owner 2026-11-28: "C:\\Users\\Lenovo\\Downloads\\dataset-extra-part2.zip Extract and integrate these questions in
the same way"), folder dataset-extra-part2/: 1,971 problems of eight finished books: Andreescu and Feng's 102
Combinatorial and 103 Trigonometry Problems, Castañeda et al. and Meshalkin on probability, Howell's Algorithms, the
Russian Physics Olympiad (2005-2017), Holics's physics problems and discrete-structures course papers (IIT Kharagpur,
IIT Delhi, Berkeley; source the institution, subsource the course, as for the bank's IITD rows). Most of the
probability, algorithms and physics problems come without a solution and go to the solvers.

The Extra set (owner 2026-12-04: "C:\\Users\\Lenovo\\Downloads\\Extra.zip must also be integrated into the database, with
certain questions/sources handled differently"): 50 folders in the same format (dataset-extra-part3 to -part35,
dataset-new-part1 to -part17), 109,384 problems of 86 sources (85 bank sources): textbooks (calculus, discrete mathematics, analysis,
probability, physics, engineering), Indian exam papers (JEE Main, JEE Advanced, the FIITJEE test series, the IISER
Aptitude Test) and competitions. --data takes all the folders (or the folder holding them); each row's figures are
read from its own folder and the rows are deduplicated together. Handled differently:
  * Sources the bank holds are left out whole (IN_BANK): Fomin et al.'s Mathematical Circles and Andreescu and Feng's
    102 Combinatorial Problems (imported from the extra books, parts 2 and 3). The Cambridge Tripos (bank 783 vs 5,473,
    14%) and JEE Advanced (bank 515 from JEEBench vs 1,521 with the IIT-JEE of 2012, 34%) add the rows the bank lacks
    (owner 2026-12-04: "Import only the new tripos rows", "Yes, add the new JEE Advanced rows too"). --admit SOURCE
    adds an IN_BANK source anyway (the rows the bank lacks).
  * Source names as the bank's (owner 2026-12-04, NAMES and bank_names below); a competition with at least 15 problems
    (the bank's and the import's together) is a source of its own, the bank's rows of it moved out of their group on
    --apply (owner 2026-11-12, sources/potd/thresholds.md; 2026-12-04: "The criteria for moving into a regional
    competition was a question number threshold").
  * --order FILE inserts the rows in the owner's priority order, so their question ids and the solvers' queues follow
    it (owner 2026-12-04).
  * The IISER Aptitude Test's Biology rows are left out: the bank has no Biology subject.
  * FIITJEE Chemistry rows carry no solution (by the owner's request when the set was built): imported, to be solved.
  * subsource as above ("2019, January 9, Shift 1" for a JEE Main paper, "2014, CRT-I, Paper 1" for a FIITJEE test,
    "1989, Shortlist" for the IMO Compendium, "Part 1" for Irodov, "Unit 3" for Saurabh A.'s NSEP book).
  * Each row carries, for the routing after the import (dump; on --apply ROUTING_PATH): group ("math": the maths solver;
    "subject": physics, chemistry, engineering, CS), from the paper's subject for the mixed sources; subject_hint (a
    one-subject book's subject as in config subjects.profiles, a physics or electrical-engineering book's chapter
    title, "JEE Mathematics"/"JEE Physics"/"JEE Chemistry" for the JEE sources, the Tripos course); jee (FIITJEE, JEE
    Main, JEE Advanced, IIT-JEE, Gupta and Joshi's JEE problems); thomas_review (Thomas' "Questions to Guide Your
    Review", list "review").
  * Duplicates: the data set's same_problem_as also links variants (other numbers or answers), and a book's exercises
    under one instruction differ only in formulas, which the word shingles drop. So the Extra rows are compared as
    tokens with their TeX: a repeat has the same tokens, a same_problem_as copy 90% of their runs and the same digits,
    and neither has another answer (a same statement with another answer keeps both, listed); a bank match also needs
    70% of the row's 3-token runs in the bank question.
  * A lone solution titled "Hint" (Bartle and Sherbert, Pathfinder) is a hint. Notes that are remarks, footnotes or
    comments ("\\textit{Remark}", "\\(^{7}\\)...", "No option matching") are not hints: without a solution they are
    left out (listed). A statement that points at a figure it does not hold is a check problem.

On --apply: backup, figures copied, rows inserted Uncategorized, MAP_PATH written (question_id, set, number, collection,
bank_duplicate). Classification, the solver queues (unsolved maths rows to run_sub through an assignments file,
the other subjects to run_subjects), judging and embedding follow in the pipeline.

Usage (repo root):
  python -m app.tools.import_extraction --data DIR [DIR ...] --dry-run [--dump rows.json] [--set-aside [--exclude fails.json]]
  python -m app.tools.import_extraction --data DIR [DIR ...] --apply [--set-aside [--exclude fails.json]]
DIR is a data set folder (the zip's dataset/, dataset-extra-partN/), or a folder of them (Extra.zip's Extra/).
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path

from app.tools.import_answer_sets import NEAR, TEXIMAGES, shingles
from app.tools.import_mods_potd import DB_PATH, UNCATEGORIZED, backup_db, check, latex_hash

SET = "Extraction"
MAP_PATH = Path("app/data/appdata/extraction_map.csv")
SET_ASIDE_PATH = Path("app/data/appdata/extraction_set_aside.json")
ROUTING_PATH = Path("app/data/appdata/extraction_routing.json")  # question id -> group, subject_hint, jee, thomas_review
IMAGE_PREFIX = "extr"

TOT, CMO_ = "Tournament of Towns", "Canadian Mathematical Olympiad"
FIITJEE, JEE_MAIN, JEE_ADV = ("FIITJEE All India Test Series", "Joint Entrance Examination Main",
                              "Joint Entrance Examination Advanced")  # the bank's name for JEE Advanced (JEEBench)
TRIPOS, THOMAS, JEE_MATHS = ("Cambridge Tripos", "Thomas' Calculus: Early Transcendentals",
                             "Gupta and Joshi's Advanced Problems in Mathematics for JEE (Main & Advanced)")
SOURCES = {  # the data set's source -> the bank's
    "Canadian IMO training camp (Canadian Mathematical Society)": "Canadian IMO Training Camp",
    "Canadian Mathematical Olympiad": CMO_,
    "Canadian Open Mathematics Challenge": "Canadian Open Mathematics Challenge",
    "European Mathematical Cup": "European Mathematical Cup",
    "Balkan Student Mathematical Competition": "Balkan Student Mathematical Competition",
    "Fyziklani (FYKOS)": "Fyziklani",
    "Physics Brawl Online (FYKOS)": "Physics Brawl Online",
    "Problem of the Week, Purdue University Department of Mathematics": "Purdue Problem of the Week",
    "Simon Marais Mathematics Competition": "Simon Marais Mathematics Competition",
    "Olymon, Mathematical Olympiads Correspondence Program (Canadian Mathematical Society and University of Toronto "
    "Department of Mathematics)": "Olymon",
    "University of Toronto Undergraduate Mathematics Competition": "University of Toronto Mathematics Competitions",
    "International Mathematics Tournament of Towns": TOT,
    "400 Solved Exercises of University Physics": "Chenlo Romero's 400 Solved Exercises of University Physics",
    "A Modern Introduction to Probability and Statistics":
        "Dekking et al.'s A Modern Introduction to Probability and Statistics",
    "Introduction to Probability Models": "Ross's Introduction to Probability Models",
    "Probability and Statistics: The Science of Uncertainty":
        "Evans and Rosenthal's Probability and Statistics: The Science of Uncertainty",
    "University of New South Wales School Mathematics Competition":
        "University of New South Wales School Mathematics Competition",
    # the extra books, part 1 (CEMC, University of Waterloo): one paper a year, so the subsource is the year
    "Euclid Contest": "Euclid Mathematics Contest",
    "Fermat Contest": "Fermat Mathematics Contest",
    "Hypatia Contest": "Hypatia Mathematics Contest",
    # the extra books, part 2
    "102 Combinatorial Problems: From the Training of the USA IMO Team": "Andreescu and Feng's 102 Combinatorial Problems",
    "103 Trigonometry Problems: From the Training of the USA IMO Team": "Andreescu and Feng's 103 Trigonometry Problems",
    "Introduction to Probability and Stochastic Processes with Applications":
        "Castañeda et al.'s Introduction to Probability and Stochastic Processes with Applications",
    "Algorithms: A Top-Down Approach": "Howell's Algorithms: A Top-Down Approach",
    "Collection of Problems in Probability Theory": "Meshalkin's Collection of Problems in Probability Theory",
    "Russian Physics Olympiads 2005-2017": "Russian Physics Olympiad",
    "300 Creative Physics Problems with Solutions": "Holics's 300 Creative Physics Problems with Solutions",
    # the extra books, part 3
    "Mathematical Circles (Russian Experience)": "Fomin et al.'s Mathematical Circles (Russian Experience)",
    # the Extra set (Extra.zip): books "<author>'s <title>" ("<first author> et al.'s" for three or more), exams and
    # competitions by their name
    "FIITJEE All India Test Series (AITS)": FIITJEE,  # FIITJEE's JEE mock tests, 2013-2023
    "JEE (Main)": JEE_MAIN,  # NTA papers 2019-2025, named as the bank's JEE Advanced
    "JEE (Advanced)": JEE_ADV,
    "IIT-JEE": JEE_ADV,  # the 2012 exam, JEE Advanced's name that year
    "IISER Aptitude Test (IAT)": "IISER Aptitude Test",
    "Cambridge Mathematical Tripos": TRIPOS,  # the bank's name
    "102 Combinatorial Problems from the Training of the USA IMO Team": "Andreescu and Feng's 102 Combinatorial Problems",
    "Thomas' Calculus: Early Transcendentals": THOMAS,  # Hass, Heil, Bogacki, Weir; the title names its author
    "Hughes Electrical & Electronic Technology": "Hughes Electrical & Electronic Technology",  # likewise (rev. Hiley et al.)
    "Concepts of Physics": "Verma's Concepts of Physics",  # H. C. Verma, volumes 1 and 2
    "Discrete Mathematics": "Johnsonbaugh's Discrete Mathematics",
    "Discrete Mathematics and Its Applications": "Rosen's Discrete Mathematics and Its Applications",
    "Physics for Scientists and Engineers": "Serway and Beichner's Physics for Scientists and Engineers",
    "Thermodynamics: An Engineering Approach": "Çengel et al.'s Thermodynamics: An Engineering Approach",
    "Advanced Problems in Mathematics for JEE (Main & Advanced)": JEE_MATHS,  # Vikas Gupta, Pankaj Joshi
    "Fundamentals of Engineering Thermodynamics": "Moran et al.'s Fundamentals of Engineering Thermodynamics",
    "Electronic Principles": "Malvino et al.'s Electronic Principles",
    "Savchenko. Problems in Physics": "Savchenko's Problems in Physics",  # translated from Russian
    "The IMO Compendium": "Djukić et al.'s The IMO Compendium",  # the IMO's contest, shortlisted, longlisted problems
    "Problems in General Physics": "Irodov's Problems in General Physics",
    "Electronic Circuit Analysis and Design": "Neamen's Electronic Circuit Analysis and Design",
    "Circuits, Devices and Systems: A First Course in Electrical Engineering":
        "Smith and Dorf's Circuits, Devices and Systems: A First Course in Electrical Engineering",
    "Connecting Discrete Mathematics and Computer Science":
        "Liben-Nowell's Connecting Discrete Mathematics and Computer Science",
    "Pathfinder for Olympiad and JEE Advanced Physics":
        "Tiwari and Singh's Pathfinder for Olympiad and JEE Advanced Physics",
    "Problems in Probability": "Shiryaev's Problems in Probability",
    "Differential Equations and Linear Algebra": "Strang's Differential Equations and Linear Algebra",
    "Heat Transfer": "Holman's Heat Transfer",
    "Problem Book for First Year Calculus": "Bluman's Problem Book for First Year Calculus",
    "Physics Olympiad with Solved Papers 2016-2019 NSEP & INPhO":  # the author as printed (Arihant)
        "Saurabh A.'s Physics Olympiad with Solved Papers 2016-2019 NSEP & INPhO",
    "An Excursion through Elementary Mathematics, Volume I: Real Numbers and Functions":
        "Muniz Neto's An Excursion through Elementary Mathematics, Volume I: Real Numbers and Functions",
    "An Excursion through Elementary Mathematics, Volume II: Euclidean Geometry":
        "Muniz Neto's An Excursion through Elementary Mathematics, Volume II: Euclidean Geometry",
    "Algebraic Inequalities": "Sedrakyan and Sedrakyan's Algebraic Inequalities",
    "Mathematics for Computer Science": "Lehman et al.'s Mathematics for Computer Science",
    "Rice Math Tournament": "Rice Math Tournament",
    "Introduction to Real Analysis": "Bartle and Sherbert's Introduction to Real Analysis",
    "Theory of Stochastic Processes: With Applications to Financial Mathematics and Risk Theory":
        "Gusak et al.'s Theory of Stochastic Processes: With Applications to Financial Mathematics and Risk Theory",
    "Power Electronics: Devices, Circuits, and Applications": "Rashid's Power Electronics: Devices, Circuits, and Applications",
    "Linear Algebra Done Right": "Axler's Linear Algebra Done Right",
    "Problems in Real Analysis: Advanced Calculus on the Real Axis":
        "Rădulescu et al.'s Problems in Real Analysis: Advanced Calculus on the Real Axis",
    "The Mandelbrot Competition": "Mandelbrot Competition",
    "Introduction to Electrodynamics": "Griffiths's Introduction to Electrodynamics",
    "MIT Integration Bee": "MIT Integration Bee",
    "Enumerative Combinatorics, Volume 1": "Stanley's Enumerative Combinatorics, Volume 1",
    "An Introduction to the Mechanics of Solids": "Crandall et al.'s An Introduction to the Mechanics of Solids",
    "Graph Theory": "Diestel's Graph Theory",
    "Probability Through Problems": "Capinski and Zastawniak's Probability Through Problems",
    "Problems and Solutions on Mechanics": "Lim's Problems and Solutions on Mechanics",  # US PhD qualifying questions
    "Problems on Partial Differential Equations": "Borodzik et al.'s Problems on Partial Differential Equations",
    "Solving Problems in Mathematical Analysis": "Radożycki's Solving Problems in Mathematical Analysis",
    "Elementary Analysis: The Theory of Calculus": "Ross's Elementary Analysis: The Theory of Calculus",  # Kenneth A. Ross
    "Methods of Solving Nonstandard Problems": "Grigorieva's Methods of Solving Nonstandard Problems",
    "500 Examples and Problems of Applied Differential Equations":
        "Agarwal et al.'s 500 Examples and Problems of Applied Differential Equations",
    "Pattern Recognition and Machine Learning": "Bishop's Pattern Recognition and Machine Learning",
    "Power Electronic Circuits": "Batarseh's Power Electronic Circuits",
    "A Problem Book in Real Analysis": "Aksoy and Khamsi's A Problem Book in Real Analysis",
    "Introduction to Quantum Mechanics": "Griffiths's Introduction to Quantum Mechanics",
    "Undergraduate Mathematics Competitions (1995-2016): Taras Shevchenko National University of Kyiv":
        "Brayman and Kukush's Undergraduate Mathematics Competitions (1995-2016)",  # Kyiv's competition, by year
    "Aptitude Test Problems in Physics": "Krotov's Aptitude Test Problems in Physics",  # ed. S. S. Krotov
    "An Introduction to Diophantine Equations: A Problem-Based Approach":
        "Andreescu et al.'s An Introduction to Diophantine Equations: A Problem-Based Approach",
    "Introduction to Elementary Particles": "Griffiths's Introduction to Elementary Particles",
    "Digital Design": "Mano's Digital Design",
    "Regional Mathematical Olympiad (RMO)": "Indian Regional Mathematical Olympiad",  # as the bank's Indian Olympiads
    "104 Number Theory Problems: From the Training of the USA IMO Team": "Andreescu et al.'s 104 Number Theory Problems",
    "A Guide to Physics Problems, Part 2: Thermodynamics, Statistical Physics, and Quantum Mechanics":
        "Cahn et al.'s A Guide to Physics Problems, Part 2: Thermodynamics, Statistical Physics, and Quantum Mechanics",
    "Differential Equations": "Phillips's Differential Equations",  # H. B. Phillips, 1922
    "Pre-Regional Mathematical Olympiad (PRMO)": "Indian Pre-Regional Mathematical Olympiad",
    "Power Electronics: Converters, Applications, and Design": "Mohan et al.'s Power Electronics: Converters, Applications, and Design",
    "Recurrent Sequences: Key Results, Applications, and Problems":
        "Andrica and Bagdasar's Recurrent Sequences: Key Results, Applications, and Problems",
    "An Excursion Through Partial Differential Equations": "Georgiev's An Excursion Through Partial Differential Equations",
    "Undergraduate Physics in a Hurry": "Dempsey's Undergraduate Physics in a Hurry",  # Princeton prelim problems
    "Indian National Mathematical Olympiad (INMO)": "Indian National Mathematical Olympiad",
    "Bulgarian IPhO Team Selection Test": "Bulgarian IPhO Team Selection Test",
    "IOQM": "Indian Olympiad Qualifier in Mathematics",
    "More (Almost) Impossible Integrals, Sums, and Series": "Vălean's More (Almost) Impossible Integrals, Sums, and Series",
    "(Almost) Impossible Integrals, Sums, and Series": "Vălean's (Almost) Impossible Integrals, Sums, and Series",
    "Principles of Partial Differential Equations": "Komech and Komech's Principles of Partial Differential Equations",
    "generatingfunctionology": "Wilf's generatingfunctionology",
    "100+1 Problems in Advanced Calculus": "Toni et al.'s 100+1 Problems in Advanced Calculus",
    "UNSW Mathematics Society Integration Bee": "UNSW Mathematics Society Integration Bee",
    "Mathematical Explorations for Young Minds": "Hujter et al.'s Mathematical Explorations for Young Minds",
    "Theory and Problems for Chemistry Olympiad: Challenging Concepts in Chemistry":
        "Nan and Zhang's Theory and Problems for Chemistry Olympiad: Challenging Concepts in Chemistry",
    "Analytic Combinatorics": "Flajolet and Sedgewick's Analytic Combinatorics",
    "Boston Area Undergraduate Physics Competition": "Boston Area Undergraduate Physics Competition",
    "Applying Power Series to Differential Equations": "Sochacki and Tongen's Applying Power Series to Differential Equations",
    "CMIMC Integration Bee": "CMIMC Integration Bee",  # Carnegie Mellon's
}
# Mathematical Circles sets a run of problems under one sentence of its running text (the data set's subsource
# context); the problem alone is then a bare word or equation ("``VECTOR''."). Each gets the sentence it needs, as a
# standalone statement says it: without "the next eight problems", the book's problem numbers or its bibliography.
CIRCLES = "Mathematical Circles (Russian Experience)"
CIRCLES_CONTEXT = [  # (the context's opening words, the statement's opening, what joins it to the problem)
    ("Problems 10 and 11 concern a set of dominoes",
     r"Consider a set of dominoes consisting of \(2\times1\) rectangles with 0 to 6 spots on each square. All 28 possible"
     " pairs of numbers of spots (including doubles) are represented. The game is played by forming a chain in which"
     " squares of adjacent dominoes have equal numbers of spots.", "\n\n"),
    ("For convenience of notation we introduce",
     "Any finite sequence of English letters is called a ``word'' (whether or not it can be found in a dictionary). For"
     " example, we can form six words using the letters A, B, and C each exactly once: ABC, ACB, BAC, BCA, CAB, and CBA."
     " Calculate the number of different words that can be obtained by rearranging the letters of the word", " "),
    ("The next eight problems take place on an island",
     "On an island, all the inhabitants are either ``knights'' who always tell the truth or ``knaves'' who always lie.",
     "\n\n"),
    ("Prove that for any natural number n", "Prove that for any natural number \\(n\\),", " "),
    ("Our trio of standard MMI themes", "Prove the inequality", " "),
    ("Solve, for integer values of the variables", "Solve, for integer values of the variables:", " "),
]


OPT_LABEL_RE = re.compile(r"\\textbf\{\s*\(\s*([A-E])\s*\)\s*\}|\(\s*\\textbf\{\s*([A-E])\s*\}\s*\)|\(\s*([A-E])\s*\)")
OPT_IN_MATH = [  # a label the OCR set inside math, "\(\mathbf{(A)}60^{\circ}\)" or "\((\mathbf {E}) \frac{3}{2}\)", or
    (re.compile(r"\\\(\s*\\mathbf\s*\{\s*\(\s*([A-E])\s*\)\s*\}"), r"(\1) \\("),  # with its parenthesis inside the
    (re.compile(r"\\\(\s*\(\s*\\mathbf\s*\{\s*([A-E])\s*\}\s*\)"), r"(\1) \\("),  # bold, "(\textbf{C)}": taken out
    (re.compile(r"\(\s*\\textbf\{\s*([A-E])\s*\)\s*\}"), r"(\1)"),
    (re.compile(r"\\\(\s*\\\)"), ""),
]


def option_lines(t: str) -> str:
    """Fermat's options (A) to (E), printed inline as "(A)11 (B)8", "\\textbf{(A)} 28" or "(\\textbf{A}) 22.5", each
    on a line of its own with a plain label: the solvers' answer-key check counts options only where a label starts
    a line, in order (subjects.option_count), and judge job 20261128-103645 sent back 499 Fermat keys for it. The last
    five labels count when they are A to E: in that order, each takes the text up to the next; out of order (a two
    column layout the OCR read down a column), each takes its first paragraph, in order A to E, and the rest follows
    them. A run inside a table is left alone."""
    s = t
    for pat, rep in OPT_IN_MATH:
        s = pat.sub(rep, s)
    labs = list(OPT_LABEL_RE.finditer(s))[-5:]
    letters = [m.group(1) or m.group(2) or m.group(3) for m in labs]
    if sorted(letters) != list("ABCDE"):
        return t
    before = s[:labs[0].start()]
    if before.count(r"\begin{tabular}") > before.count(r"\end{tabular}"):
        return t
    ends = [m.start() for m in labs[1:]] + [len(s)]
    if letters == list("ABCDE"):
        opts = [s[m.end():e].strip() for m, e in zip(labs, ends)]
        rest = [opts[-1].split("\n\n", 1)[1]] if "\n\n" in opts[-1] else []
        opts[-1] = opts[-1].split("\n\n", 1)[0]
    else:
        opts, rest = {}, []
        for m, e, c in zip(labs, ends, letters):
            paras = [p for p in s[m.end():e].strip().split("\n\n") if p.strip()] or [""]
            opts[c] = paras[0].strip()
            rest += paras[1:]
        opts = [opts[c] for c in "ABCDE"]
    lines = [before.rstrip()] + [f"({c}) {o}".rstrip() for c, o in zip("ABCDE", opts)] + [p.strip() for p in rest]
    return "\n\n".join(x for x in lines if x)


def circles_statement(r: dict) -> str:
    q, ctx = r["question"].strip(), (r["subsource"].get("context") or "").strip()
    if r["source"] != CIRCLES or not ctx:
        return q
    lead, joiner = next((lead, j) for start, lead, j in CIRCLES_CONTEXT if ctx.startswith(start))
    return lead + joiner + q
# course papers go under their institution, as the bank's IITD rows do (subsource the course): COL202 is IIT Delhi's,
# CS21001 IIT Kharagpur's (also on the papers that do not print the institution), CS70 Berkeley's
COURSE_PAPERS = "Discrete Structures course papers (IIT Kharagpur CS21001 and others)"
COURSES = {"COL202": "IITD", "CS21001": "IITKGP", "CS70": "UC Berkeley"}
PHYSICS = {"Fyziklani", "Physics Brawl Online", "Chenlo Romero's 400 Solved Exercises of University Physics",
           "Russian Physics Olympiad", "Holics's 300 Creative Physics Problems with Solutions"}


def course(r: dict) -> str:
    """The course code of a course paper: "COL202", "CS21001" (the CS21201/CS21001 papers too) or "CS70"."""
    return next(c for c in COURSES if c in r["subsource"]["course"])


def bank_source(r: dict) -> str:
    return COURSES[course(r)] if r["source"] == COURSE_PAPERS else SOURCES[r["source"]]
# sources the bank already had before this import: none of their rows is added (owner 2026-11-27: "Are there any sources
# that are repeated in the bank and the import? if so, discard those import-questions."), unless the bank held under
# 10% of the import's count ("If there is a CLEAR mismatch (<10%) in the number of questions imported and in the bank,
# add the extra imported questions"): bank vs import, Dekking et al. 360 vs 353, Canadian MO 45 vs 50, Toronto 145 vs 84
# (left out); Tournament of Towns 35 vs 480 (its rows the bank lacks are added).
IN_BANK = {"Dekking et al.'s A Modern Introduction to Probability and Statistics", CMO_,
           "University of Toronto Mathematics Competitions",
           # the Extra set, bank vs import (2026-12-04): Fomin et al. 1,038 vs 1,044 and Andreescu and Feng 81 vs 102 (the
           # bank's rows came from the extra books, parts 2 and 3). Not here, their rows the bank lacks added as the
           # Tournament of Towns': the Cambridge Tripos (783 vs 5,473, 14%; owner 2026-12-04, "Import only the new tripos
           # rows") and JEE Advanced (515 from JEEBench, 2016-2023, vs 1,521, 2012-2025, 34%; owner 2026-12-04, "Yes, add
           # the new JEE Advanced rows too")
           "Fomin et al.'s Mathematical Circles (Russian Experience)", "Andreescu and Feng's 102 Combinatorial Problems"}
# the Extra set's sources: (group, subject_hint). group "math" goes to the maths solver, "subject" to the subjects'
# (physics, chemistry, engineering, CS); None: the paper's subject decides (Mathematics: "math"). subject_hint, for the
# routing: a one-subject book's subject (config subjects.profiles), or CHAPTER (a physics or electrical-engineering
# book: its chapter title, else its part title), JEE ("JEE " + the paper's subject), PAPER (the paper's subject), COURSE
# (the Tripos course); None for a book or competition of several areas
CHAPTER, JEE, PAPER, COURSE = "<chapter>", "<jee>", "<paper>", "<course>"
CALC, COMB, LADE, PROB = ("Calculus", "Combinatorics", "Linear Algebra and Differential Equations",
                          "Probability and Stochastic Processes")
XTRA = {
    FIITJEE: (None, JEE), JEE_MAIN: (None, JEE), JEE_ADV: (None, JEE), "IISER Aptitude Test": (None, PAPER),
    TRIPOS: ("math", COURSE), THOMAS: ("math", CALC), JEE_MATHS: ("math", "JEE Mathematics"),
    "Fomin et al.'s Mathematical Circles (Russian Experience)": ("math", None),
    "Andreescu and Feng's 102 Combinatorial Problems": ("math", COMB),
    **dict.fromkeys(["Johnsonbaugh's Discrete Mathematics", "Rosen's Discrete Mathematics and Its Applications",
                     "Liben-Nowell's Connecting Discrete Mathematics and Computer Science",
                     "Lehman et al.'s Mathematics for Computer Science", "Stanley's Enumerative Combinatorics, Volume 1",
                     "Diestel's Graph Theory", "Wilf's generatingfunctionology",
                     "Flajolet and Sedgewick's Analytic Combinatorics"], ("math", COMB)),
    **dict.fromkeys(["Bluman's Problem Book for First Year Calculus", "Bartle and Sherbert's Introduction to Real Analysis",
                     "Rădulescu et al.'s Problems in Real Analysis: Advanced Calculus on the Real Axis",
                     "Radożycki's Solving Problems in Mathematical Analysis",
                     "Ross's Elementary Analysis: The Theory of Calculus", "Aksoy and Khamsi's A Problem Book in Real Analysis",
                     "Vălean's More (Almost) Impossible Integrals, Sums, and Series",
                     "Vălean's (Almost) Impossible Integrals, Sums, and Series",
                     "Toni et al.'s 100+1 Problems in Advanced Calculus", "MIT Integration Bee",
                     "UNSW Mathematics Society Integration Bee", "CMIMC Integration Bee"], ("math", CALC)),
    **dict.fromkeys(["Strang's Differential Equations and Linear Algebra", "Axler's Linear Algebra Done Right",
                     "Borodzik et al.'s Problems on Partial Differential Equations",
                     "Agarwal et al.'s 500 Examples and Problems of Applied Differential Equations",
                     "Phillips's Differential Equations", "Georgiev's An Excursion Through Partial Differential Equations",
                     "Komech and Komech's Principles of Partial Differential Equations",
                     "Sochacki and Tongen's Applying Power Series to Differential Equations"], ("math", LADE)),
    **dict.fromkeys(["Shiryaev's Problems in Probability", "Capinski and Zastawniak's Probability Through Problems",
                     "Gusak et al.'s Theory of Stochastic Processes: With Applications to Financial Mathematics and Risk "
                     "Theory"], ("math", PROB)),
    "Muniz Neto's An Excursion through Elementary Mathematics, Volume II: Euclidean Geometry": ("math", "Geometry"),
    **dict.fromkeys(["Sedrakyan and Sedrakyan's Algebraic Inequalities",
                     "Andrica and Bagdasar's Recurrent Sequences: Key Results, Applications, and Problems"], ("math", "Algebra")),
    **dict.fromkeys(["Andreescu et al.'s An Introduction to Diophantine Equations: A Problem-Based Approach",
                     "Andreescu et al.'s 104 Number Theory Problems"], ("math", "Number Theory")),
    **dict.fromkeys(["Djukić et al.'s The IMO Compendium", "Rice Math Tournament", "Mandelbrot Competition",
                     "Muniz Neto's An Excursion through Elementary Mathematics, Volume I: Real Numbers and Functions",
                     "Grigorieva's Methods of Solving Nonstandard Problems",
                     "Brayman and Kukush's Undergraduate Mathematics Competitions (1995-2016)",
                     "Indian Regional Mathematical Olympiad", "Indian Pre-Regional Mathematical Olympiad",
                     "Indian National Mathematical Olympiad", "Indian Olympiad Qualifier in Mathematics",
                     "Hujter et al.'s Mathematical Explorations for Young Minds"], ("math", None)),
    **dict.fromkeys(["Verma's Concepts of Physics", "Serway and Beichner's Physics for Scientists and Engineers",
                     "Savchenko's Problems in Physics", "Irodov's Problems in General Physics",
                     "Tiwari and Singh's Pathfinder for Olympiad and JEE Advanced Physics",
                     "Saurabh A.'s Physics Olympiad with Solved Papers 2016-2019 NSEP & INPhO",
                     "Lim's Problems and Solutions on Mechanics", "Krotov's Aptitude Test Problems in Physics",
                     "Cahn et al.'s A Guide to Physics Problems, Part 2: Thermodynamics, Statistical Physics, and Quantum "
                     "Mechanics", "Griffiths's Introduction to Electrodynamics",
                     "Griffiths's Introduction to Quantum Mechanics", "Griffiths's Introduction to Elementary Particles",
                     "Dempsey's Undergraduate Physics in a Hurry", "Hughes Electrical & Electronic Technology",
                     "Smith and Dorf's Circuits, Devices and Systems: A First Course in Electrical Engineering"],
                    ("subject", CHAPTER)),
    **dict.fromkeys(["Bulgarian IPhO Team Selection Test", "Boston Area Undergraduate Physics Competition"],
                    ("subject", "Physics")),
    **dict.fromkeys(["Çengel et al.'s Thermodynamics: An Engineering Approach",
                     "Moran et al.'s Fundamentals of Engineering Thermodynamics"], ("subject", "Thermodynamics")),
    "Holman's Heat Transfer": ("subject", "Heat Transfer"),
    **dict.fromkeys(["Malvino et al.'s Electronic Principles", "Neamen's Electronic Circuit Analysis and Design"],
                    ("subject", "Circuits and Electronics")),
    **dict.fromkeys(["Rashid's Power Electronics: Devices, Circuits, and Applications",
                     "Mohan et al.'s Power Electronics: Converters, Applications, and Design",
                     "Batarseh's Power Electronic Circuits"], ("subject", "Power Systems and Power Electronics")),
    "Mano's Digital Design": ("subject", "Digital Logic and Computer Architecture"),
    "Bishop's Pattern Recognition and Machine Learning": ("subject", "Machine Learning and Data Science"),
    "Crandall et al.'s An Introduction to the Mechanics of Solids": ("subject", "Mechanics"),
    "Nan and Zhang's Theory and Problems for Chemistry Olympiad: Challenging Concepts in Chemistry": ("subject", "Chemistry"),
}
JEE_SOURCES = {FIITJEE, JEE_MAIN, JEE_ADV, JEE_MATHS}  # jee: true (IIT-JEE is filed under JEE Advanced)
# rows the owner deleted (2026-11-28: "Delete the flagged rows.": the extra books' rows the classification flagged for an
# answer that contradicts the problem, missing data or broken text; archive pipeline/archive/deleted_extra23_flagged_*)
DELETED = {
    "extra_books/castaneda-exercises/chapter-2-2-26", "extra_books/castaneda-exercises/chapter-4-4-48",
    "extra_books/castaneda-exercises/chapter-5-5-11", "extra_books/castaneda-exercises/chapter-11-11-23",
    "extra_books/castaneda-exercises/chapter-11-11-28", "extra_books/castaneda-exercises/chapter-12-12-1",
    "extra_books/howell-algorithms/chapter-3-analyzing-algorithms-3-24",
    *(f"extra_books/howell-algorithms/chapter-16-np-completeness-16-{n}" for n in range(31, 39)),
    "extra_books/imo-trigonometry/advanced-problems-20", "extra_books/lazlo-300-creative/1-mechanics-problems-7",
    "extra_books/lazlo-300-creative/1-mechanics-problems-1-2-dynamics-16",
    "extra_books/probability-collection/2-1-conditional-probability-independence-88",
    "extra_books/probability-collection/2-1-conditional-probability-independence-92",
    "extra_books/probability-collection/6-3-series-of-independent-random-variables-351",
    "extra_books/mathematical-circles/chapter-3-divisibility-and-remainders-56",
    "extra_books/mathematical-circles/chapter-16-inequalities-36",
    # owner 2026-11-28: "Delete the held rows": the dataset.zip rows its classification held for the same reasons
    # (archive pipeline/archive/deleted_held_extraction_*)
    "CIMO/games-2004winter/7", "CIMO/mock-solutions/9", "CIMO/seq-ineq/easier-problems-imo-0-1-4-level-5",
    "COMC/exam2001/part-a-8", "fyziklani/fyziksolutions-13/db", "physbrawl/2013-sol/x-3", "physbrawl/2014-sol/e-4",
    "physbrawl/2022-sol/41", "physbrawl/2023-sol/14", "purdue_POW/solution02-3/2", "purdue_POW/solution10-4/10",
    "purdue_POW/solution12-4/12", "simon_marais/smmc-2017-solutions-preliminary-1/session-b-b4",
    *(f"simon_marais/smmc-{y}-solutions-1/session-b-b4" for y in range(2018, 2022)),
    "simon_marais/smmc2023solutions/session-b-b4",
    *(f"uncategorized_books/gregorio-chenlo-400-solved-exercises-of-university-physics-2/{n}"
      for n in (4, 19, 31, 39, 40, 53, 57, 63, "topic-2-classic-mechanics-136",
                "topic-5-thermometry-calorimetry-and-thermodynamics-303",
                "topic-5-thermometry-calorimetry-and-thermodynamics-309",
                "topic-6-electric-field-magnetic-field-and-direct-current-381", "topic-7-alternating-current-435")),
    *(f"uncategorized_books/processed-introduction-to-probability-models/chapter-{c}"
      for c in ("8-52", "4-77", "8-3", "9-8", "9-11", "9-21", "10-15")),
    "uncategorized_books/processed-probability-and-statistics-the-science-of-uncertai/section-1-6-continuity-of-p-1-6-9",
    "uncategorized_books/processed-probability-and-statistics-the-science-of-uncertai/section-5-5-some-basic-inferences-5-5-1",
    "unsw_school_comp/2013-unsw-school-mathematics-competition-problems-answers-v2/senior-division-4",
}
# rows deleted later by app/tools/delete_questions.py (e.g. owner 2026-12-04: a reply over the 128k output limit)
DELETED_FILE = Path("app/data/appdata/import_deleted.json")
if DELETED_FILE.exists():
    DELETED |= set(json.loads(DELETED_FILE.read_text(encoding="utf-8")))
# a same_problem_as group keeps its competition's row before a camp sheet's copy
COLLECTION_RANK = {"CMO": 0, "tott": 1, "torontoolymon": 2, "CIMO": 9}


IMG_RE = re.compile(r"\\includegraphics\s*(?:\[([^\]]*)\])?\s*\{([^}]+)\}")
WIDTH_RE = re.compile(r"(?:^|,)\s*width\s*=\s*([\d.]*)\s*\\(?:linewidth|textwidth)")
TRIM_RE = re.compile(r"trim\s*=\s*\{[^}]*\}\s*,\s*clip")


LAYOUT_RE = re.compile(r"\\begin\{adjustbox\}\{[^}]*\}|\\renewcommand\{[^}]*\}\{[^}]*\}|\\(?:begin|end)\{[^}]*\}"
                       r"(?:\[[^\]]*\]|\{[|lcr ]*\})?|\\includegraphics\s*\[[^\]]*\]\{[^}]*\}")


def digits(t: str) -> collections.Counter:
    """The digits of a statement's numbers, layout left out and decimals without trailing zeros: a contest's or a
    book's variants of one problem (junior and senior, the next exercise on the same data) share nearly all their
    words and differ in these, while a copy in other markup (OCR spacing "6 5 6. 8 8", 0.360 for 0.36) does not."""
    t = re.sub(r"(\.\d*?)0+(?!\d)", r"\1", LAYOUT_RE.sub(" ", t))
    return collections.Counter(ch for ch in t if ch.isdigit())


CONTENT_STOP = set("the a an of and to in is are what which that be by for with if on as at it its this from or then let "
                   "prove show find each all any there such".split())


def content_overlap(a: str, b: str) -> float:
    """Jaccard share of two statements' content words (TeX commands and frame words left out). A copy shares most of
    them (the part 2 matches: 0.80 and up); two short statements that only share "Prove that" share none."""
    def words(t: str) -> set[str]:
        return {w for w in re.findall(r"[a-z]+|\d+", re.sub(r"\\[a-zA-Z]+", " ", t).lower())
                if w not in CONTENT_STOP and len(w) > 1}
    wa, wb = words(a), words(b)
    return len(wa & wb) / max(1, len(wa | wb))


def same_problem(a: str, b: str) -> bool:
    """Two statements that share (nearly) all their 5-word shingles are one problem unless each has digits the other
    lacks (a citation or a year added on one side only does not count)."""
    da, db = digits(a), digits(b)
    return not (da - db and db - da)


_KEYS = list(SOURCES)
XTRA_KEYS = set(_KEYS[_KEYS.index("FIITJEE All India Test Series (AITS)"):])  # the Extra set's sources (SOURCES above)
MONTHS = "January February March April May June July August September October November December".split()
PART_NO = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5, "Six": 6}  # Irodov's "Part Three"
COMPETITION = {  # the Extra set's papers and competitions: "<year>" and these keys of the data set's subsource
    "Rice Math Tournament": ("round",), "MIT Integration Bee": ("round",), "CMIMC Integration Bee": (),
    "UNSW Mathematics Society Integration Bee": ("round", "stage"), "Bulgarian IPhO Team Selection Test": ("round",),
    "Boston Area Undergraduate Physics Competition": (), "IISER Aptitude Test (IAT)": (),
    "Indian National Mathematical Olympiad (INMO)": (), "Regional Mathematical Olympiad (RMO)": ("paper", "region"),
    "Pre-Regional Mathematical Olympiad (PRMO)": ("paper",), "IOQM": ("paper",),
}


def join(*parts) -> str | None:
    return ", ".join(str(p) for p in parts if p not in (None, "")) or None


def chapter(s: dict) -> str | None:
    """A book's chapter as the bank files it: "Chapter 3", "Chapter VIII" (Bluman, Flajolet), "Appendix A"."""
    ch = s.get("chapter")
    if ch in (None, ""):  # Rosen's appendix 1 (appendix: 1), Johnsonbaugh's (part: "Appendix B")
        return f"Appendix {s['appendix']}" if isinstance(s.get("appendix"), int) else \
            s["part"] if str(s.get("part", "")).startswith("Appendix") else None
    ch = str(ch)
    if ch.startswith("Appendix"):
        return ch
    if ch in ("A", "B", "C"):  # Batarseh's, Komech's and Sochacki's appendices
        return f"Appendix {ch}"
    m = re.fullmatch(r"[IVX]+\.(\d+)", ch)  # Andreescu et al.'s "I.1": chapter 1 of Part I (the problems)
    return f"Chapter {m.group(1) if m else ch}"


def years_of_study(cat: str | None) -> str | None:
    """Kyiv's categories as one style: "1-2-Years Students" -> "Years 1-2", "3-year" -> "Year 3"."""
    spans = re.findall(r"(\d(?:-\d)?)-years?", cat or "", re.I)
    return (("Years " if len(spans) > 1 or "-" in spans[0] else "Year ") + " and ".join(spans)) if spans else None


def xtra_subsource(r: dict) -> str | None:
    """The Extra set's groups (owner 2026-11-23): a paper ("<year>, <paper/shift/round>"), a book's chapter."""
    s, src = r["subsource"], r["source"]
    y = s.get("year")
    if src.startswith("FIITJEE"):  # "2014, CRT-I, Paper 1"; the JEE (Main) pattern paper of a test: "Main"
        return join(y, s["test_code"], s.get("paper") or ("Main" if s.get("exam") == "JEE (Main)" else None))
    if src == "JEE (Main)":  # a paper is a date and a shift: "2019, January 9, Shift 1"
        d = s.get("date_iso")
        return join(y, d and f"{MONTHS[int(d[5:7]) - 1]} {int(d[8:10])}", s["shift"])
    if src in ("JEE (Advanced)", "IIT-JEE"):
        return join(y, f"Paper {s['paper']}")
    if src == "Cambridge Mathematical Tripos":
        return join(y, f"Part {s['part']}", f"Paper {s['paper']}")
    if src == "The IMO Compendium":  # "1989, Shortlist", "1959-1966, Longlist"
        return join(y or s["years"], s["list"].capitalize())
    if src == "The Mandelbrot Competition":  # "2009-10, National Level Round 1", "2009-10, Team Play Round 2"
        return join(s["season"], s["section"])
    if src.startswith("Undergraduate Mathematics Competitions"):
        return join(y, years_of_study(s.get("category")))
    if src.startswith("Physics Olympiad with Solved Papers"):  # the book's units, then its solved papers
        return f"Unit {s['chapter']}" if s.get("chapter") else s["paper"]
    if src in COMPETITION:  # "2016, Paper 1", "2013, Mumbai Region", "2023, Round 3, Grand Final"; IOQM's M1 is a code
        return join(y, *(str(s[k]).replace(" region", " Region") for k in COMPETITION[src]
                         if s.get(k) not in (None, "", "M1", "M01")))
    if src == "Problems in General Physics":  # Irodov: six parts, no chapters
        return f"Part {PART_NO[s['part'].split()[-1]]}"
    if src in ("Problems and Solutions on Mechanics", "Solving Problems in Mathematical Analysis"):  # chapters by part
        return join(f"Part {s['part'].removeprefix('Part ')}", s.get("chapter") and f"Chapter {s['chapter']}")
    return chapter(s)


def subsource(r: dict) -> str | None:
    """The group the problem belongs to (owner 2026-11-23: year, paper or round, chapter; never the problem)."""
    if r["source"] in XTRA_KEYS:
        return xtra_subsource(r)
    s, col = r["subsource"], r["collection"]
    y = s.get("year")
    src = r["source"]
    if col == "extra_books" and src == COURSE_PAPERS:
        return course(r)
    if col == "extra_books" and src.startswith(("102 Combinatorial", "103 Trigonometry")):
        return s["section"]  # "Introductory Problems", "Advanced Problems"
    if col == "extra_books" and src.startswith("Russian Physics"):
        return f"{y}, {s['round']}"  # "2005, Final stage"
    if col == "extra_books" and src.startswith("300 Creative"):
        return f"Chapter {s.get('chapter') or 4}"  # Optics, the fourth chapter, prints no number
    if col == "extra_books" and src == CIRCLES and s.get("chapter") is None:
        return "Appendix A"  # the sample contest problems
    if col == "extra_books" and s.get("chapter") is not None:  # Castañeda et al., Howell, Meshalkin, Fomin et al.
        return f"Chapter {s['chapter']}"
    if col == "uncategorized_books":
        if r["source"].startswith("400 Solved"):  # exercises 1-64 open the book under Topic 1, whose title page it lacks
            return f"Topic {s.get('topic') or 1}"
        return f"Chapter {s['chapter']}" if s.get("chapter") else None
    parts = [str(y)] if y else []
    if col == "CIMO":
        where = " ".join(str(s.get(k) or "") for k in ("event", "document", "season")).lower()
        camp = "Winter Camp" if "winter" in where else "Summer Camp" if "summer" in where else None
        parts += [camp] if camp else []
    elif col == "tott":
        parts += [s["season"], s["paper"]]
    elif col == "europeanmathematical_cup":
        parts += [s["category"]]
    elif col == "simon_marais":
        parts += [s["section"]]
    elif col == "unsw_school_comp":
        parts += [s["division"]]
    elif col == "purdue_POW":
        parts += [s["season"]]
    return ", ".join(parts) or None


def graphic(opts: str | None, name: str) -> str:
    """\\includegraphics in the bank's style for a copied figure: its width as a share of the text width (the data
    set's [width=w\\linewidth,height=...\\textheight,keepaspectratio]), a trim/clip kept."""
    m = WIDTH_RE.search(opts or "")
    w = min(float(m.group(1) or 1), 1.0) if m else 0.5
    keep = (TRIM_RE.search(opts or "").group(0) + ", ") if TRIM_RE.search(opts or "") else ""
    width = "" if w >= 1 else f"{w:.2f}".rstrip("0").rstrip(".")
    return rf"\includegraphics[{keep}max width={width}\textwidth, alt={{}}]{{{name}}}"


class Figures:
    """The data sets' figures, each under its content hash; the texts' \\includegraphics rewritten to them. A path is
    relative to the folder of the row's data set."""

    def __init__(self):
        self.files, self.missing, self.names = {}, [], {}

    def name(self, path: Path) -> str | None:
        if path not in self.names and path.is_file():
            self.names[path] = f"{IMAGE_PREFIX}-{hashlib.sha1(path.read_bytes()).hexdigest()[:16]}{path.suffix.lower()}"
        return self.names.get(path)

    def rewrite(self, t: str, where: str, data: Path) -> str:
        def one(m: re.Match) -> str:
            path = data / m.group(2).strip()
            if not self.name(path):
                self.missing.append(f"{where}: {m.group(2)}")
                return m.group(0)
            self.files[self.names[path]] = path
            return graphic(m.group(1), self.names[path])
        return IMG_RE.sub(one, t)


def _group_end(t: str, i: int) -> int:
    """The index after the brace group that opens at t[i] ("{")."""
    depth, k = 0, i
    while k < len(t):
        if t[k] == "\\":
            k += 2  # an escaped character (\{, \}, \\) opens or closes nothing
            continue
        depth += {"{": 1, "}": -1}.get(t[k], 0)
        if depth == 0:
            return k + 1
        k += 1
    return -1


BIG_GROUP_RE = re.compile(r"(\\[bB]igg?[lrm]?)\s*\{(\\[a-zA-Z]+|\\.|[^{}\\])\}")
ARRAY_SPEC_RE = re.compile(r"(\\begin\{array\}\{)((?:[^{}]|\{[^{}]*\}|\{[^{}]*\{[^{}]*\}[^{}]*\})*)\}")
STAR_RE = re.compile(r"\*\{(\d+)\}\{([^{}]*)\}")


def expand_columns(t: str) -> str:
    """An array's column spec as KaTeX reads it: *{17}{c} (which KaTeX cannot parse) written out as 17 c's."""
    return ARRAY_SPEC_RE.sub(lambda m: m.group(1) + STAR_RE.sub(lambda s: s.group(2) * int(s.group(1)), m.group(2)) + "}", t)


def plain_cells(t: str) -> str:
    """Table cells as the app's preamble and web view can show them: \\multirow{n}{width}{text} (the multirow package,
    which neither loads) becomes its text, left in the first of the rows it spanned."""
    while (i := t.find("\\multirow{")) >= 0:
        k, args = i + len("\\multirow"), []
        for _ in range(3):
            end = _group_end(t, k) if k < len(t) and t[k] == "{" else -1
            if end < 0:
                return t
            args.append(t[k + 1:end - 1])
            k = end
        t = t[:i] + args[2] + t[k:]
    return t


def title(t: str) -> str:
    """A solution's title as a heading: plain text from the document ("Solution #2", "Solution 1 [Y. Zhao]"), its
    TeX specials escaped and the closing punctuation left to the heading."""
    return re.sub(r"(?<!\\)([#%&_$])", r"\\\1", t.strip().rstrip(".:"))


# a lone solution under one of these titles needs no heading: the book's name for its answers section
PLAIN_TITLE_RE = re.compile(r"solution\.?|answer|(?:selected )?hints? and (?:solutions?|answers)(?: to selected exercises)?",
                            re.I)
# the Extra set's notes that are no hint (a remark, comment, footnote, an answer-key note): only next to a solution
REMARK_RE = re.compile(r"\s*(?:\\\(\s*\^\{?\d+\}?\s*\\\)|\^\{?\d+\}?|\d\s|\*|(?:\\text(?:it|bf)\{\s*)?(?:Remarks?|Notes?|"
                       r"Comments?|Taking it further)\b|No option|In the answers to)", re.I)


def lone_hint(r: dict) -> str | None:
    """The Extra set's lone solution titled "Hint" (Bartle and Sherbert's hints, Pathfinder's): a hint, not a solution."""
    sols = [s for s in r["solutions"] if (s.get("tex") or "").strip()]
    if r["source"] in XTRA_KEYS and len(sols) == 1 and sols[0]["title"].strip().rstrip(".:").lower() == "hint":
        return sols[0]["tex"].strip()
    return None


def solution_text(r: dict) -> str | None:
    sols = [s for s in r["solutions"] if (s.get("tex") or "").strip()]
    if not sols or lone_hint(r):
        return None
    if len(sols) == 1 and PLAIN_TITLE_RE.fullmatch(sols[0]["title"].strip()):
        parts = [sols[0]["tex"].strip()]
    else:
        parts = [rf"\textbf{{{title(s['title'])}.}}" + "\n" + s["tex"].strip() for s in sols]
    notes = (r.get("notes") or "").strip()
    if notes:
        parts.append(notes if re.match(r"\\text(?:it|bf)\{", notes) else r"\textit{Remark.} " + notes)
    return "\n\n".join(parts)


# The Extra set's repeats: a book's exercises under one instruction differ only in their formulas (Thomas' "find the
# derivative" over \sin and \cos, Johnsonbaugh's 3+5>2 and 3+5<2), which import_answer_sets.shingles drops, and the
# data set's same_problem_as also links variants (other numbers, another answer: Mandelbrot's regional and national
# rounds, FIITJEE's reworked questions). So a statement is read as tokens (words, digits, TeX commands, operators; its
# layout left out, a figure by its file's hash): a repeat has the same tokens, a same_problem_as copy 90% of their
# 5-token shingles and the same digits; and neither has another answer.
TEX_LAYOUT_RE = re.compile(r"\\(?:left|right|[bB]igg?[lrm]?|mathrm|mathbf|mathit|mathsf|boldsymbol|bm|text|textbf|textit|"
                           r"textrm|operatorname|displaystyle|textstyle|limits|quad|qquad|[,;:! ])(?![A-Za-z])")
TEX_SAME = {r"\dfrac": r"\frac", r"\tfrac": r"\frac", r"\le": r"\leq", r"\leqslant": r"\leq", r"\ge": r"\geq",
            r"\geqslant": r"\geq", r"\ldots": r"\dots", r"\cdots": r"\dots", r"\neq": r"\ne", r"\to": r"\rightarrow",
            r"\varepsilon": r"\epsilon"}
TOKEN_RE = re.compile(r"\\[A-Za-z]+|[^\W\d_]+|\d|[^\s{}$\\()\[\].,;:&'\"`]")  # any other sign: +, <, ², ≤


def tokens(t: str) -> list[str]:
    return [TEX_SAME.get(x, x) if x[0] == "\\" else x.lower() for x in TOKEN_RE.findall(TEX_LAYOUT_RE.sub(" ", t))]


def answer_key(a: str | None) -> str:
    """An answer for comparison: "A, B" as "AB", "\\textbf{B}" as "B", "00002.00" as "2.0"."""
    a = re.sub(r"[^0-9A-Za-z.\-]", "", re.sub(r"\\[A-Za-z]+", "", a or "")).upper().rstrip(".")
    return str(float(a)) if re.fullmatch(r"-?\d+(?:\.\d*)?", a) else a


def agree(a: dict, b: dict) -> bool:
    ka, kb = answer_key(a.get("answer")), answer_key(b.get("answer"))
    return not ka or not kb or ka == kb


def formula_match(row: str, bank: str) -> bool:
    """The Extra set's check of a bank match, its TeX read too (the shingles drop it: an Integration Bee's \\int x^2
    \\sin^2 x\\,dx "matched" a U-MATH integral): 70% of the row's 3-token runs in the bank question, and a short
    statement not found inside a long question (Sedrakyan's a^2+b^2+c^2 >= ab+bc+ca in a competition problem)."""
    ta, tb = tokens(row), tokens(bank)
    ga, gb = ({" ".join(t[i:i + 3]) for i in range(max(len(t) - 2, 1))} for t in (ta, tb))
    return len(ga & gb) >= 0.7 * len(ga) and (len(ta) >= 20 or len(tb) <= 2 * len(ta))


def data_sets(dirs: list[Path]) -> list[Path]:
    """The data set folders: each DIR holding questions.jsonl, or the folders in it that do (Extra.zip's Extra/)."""
    return [p for d in dirs for p in ([d] if (d / "questions.jsonl").is_file()
                                      else sorted(q.parent for q in d.glob("*/questions.jsonl")))]


def routing(r: dict, source: str) -> dict:
    """group, subject_hint, jee and thomas_review of a row (XTRA): for the solver queues after the import."""
    s = r["subsource"]
    group, hint = XTRA[source] if r["source"] in XTRA_KEYS else ("subject" if source in PHYSICS else "math", None)
    hint = {JEE: f"JEE {s.get('subject')}", PAPER: s.get("subject"), COURSE: s.get("course"),
            CHAPTER: s.get("chapter_title") or s.get("part_title") or "Physics"}.get(hint, hint)
    return {"group": group or ("math" if s.get("subject") == "Mathematics" else "subject"), "subject_hint": hint,
            "jee": source in JEE_SOURCES, "thomas_review": source == THOMAS and s.get("list") == "review"}


def load(dirs: list[Path], admit: set[str] = frozenset()) -> tuple[list[dict], dict, Figures, dict, dict]:
    """The rows to import (before the bank check), what was left out and why, the figures they use, the notes left
    out (remarks of rows without a solution) and every row's bank source."""
    raw = []
    for d in data_sets(dirs):
        for line in (d / "questions.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                raw.append(dict(json.loads(line), _data=d))
    left: dict[str, str] = {}
    by_id = {r["id"]: r for r in raw}
    pos = {r["id"]: i for i, r in enumerate(raw)}
    if len(by_id) < len(raw):
        raise SystemExit(f"{len(raw) - len(by_id)} ids stand twice in the data sets")
    for r in raw:
        lang = str(r["subsource"].get("language", "en"))  # "English (translated from Russian)" is English
        if not re.match(r"en\b|english", lang, re.I):  # owner 2026-11-27: "Delete non-english questions"
            left[r["id"]] = f"not in English ({lang})"
        elif r["source"] == "IISER Aptitude Test (IAT)" and r["subsource"].get("subject") == "Biology":
            left[r["id"]] = "Biology: no subject in the bank"
        elif bank_source(r) in IN_BANK - admit:
            left[r["id"]] = "source already in the bank"
        elif r["id"] in DELETED:
            left[r["id"]] = "deleted by the owner"
    figs, remarks, toks, conflicts = Figures(), {}, {}, []

    def xtra_tokens(r: dict) -> list[str]:
        if r["id"] not in toks:
            toks[r["id"]] = tokens(IMG_RE.sub(lambda m: f" {figs.name(r['_data'] / m.group(2).strip()) or m.group(2)} ",
                                              r["question"]))
        return toks[r["id"]]

    def copy(a: dict, b: dict) -> bool:  # the Extra set's same_problem_as: a copy, not a variant
        if a["source"] not in XTRA_KEYS:
            return True
        ga, gb = ({" ".join(t[i:i + 5]) for i in range(max(len(t) - 4, 1))} for t in (xtra_tokens(a), xtra_tokens(b)))
        return len(ga & gb) >= 0.9 * len(ga | gb) and digits(a["question"]) == digits(b["question"]) and agree(a, b)

    # same_problem_as: one row of each group
    def rank(r: dict) -> tuple:
        return (not r["solutions"], COLLECTION_RANK.get(r["collection"], 5), pos[r["id"]])
    for r in raw:
        if r["id"] in left or not r.get("same_problem_as"):
            continue
        group = [r] + [by_id[x] for x in r["same_problem_as"] if x in by_id and x not in left and copy(r, by_id[x])]
        best = min(group, key=rank)
        if best is not r:
            left[r["id"]] = f"same problem as {best['id']}"
    keep = [r for r in raw if r["id"] not in left]
    # repeats the data set does not name: the one with a solution (else the first) stays. Only a full match counts
    # here: a book's and a contest's variants (junior and senior, the next exercise on the same data) share 85-95%.
    # A full match holds the row's rarest shingle, so only the rows with that one are compared. The Extra set's rows:
    # the same tokens and no other answer
    index: dict[str, list[int]] = collections.defaultdict(list)
    sh = [set() if r["source"] in XTRA_KEYS else shingles(r["question"]) for r in keep]
    keyed: dict[str, int] = {}
    order = sorted(range(len(keep)), key=lambda i: rank(keep[i]))
    kept_idx: list[int] = []
    for i in order:
        if keep[i]["source"] in XTRA_KEYS:
            key = " ".join(xtra_tokens(keep[i]))
            j = keyed.setdefault(key, i)
            if j != i and agree(keep[i], keep[j]):
                left[keep[i]["id"]] = f"repeat of {keep[j]['id']}"
                continue
            if j != i:
                conflicts.append((keep[i]["id"], keep[j]["id"]))
        elif len(sh[i]) >= 4:
            rare = min(sh[i], key=lambda g: len(index.get(g, ())))
            j = next((j for j in index.get(rare, ()) if sh[i] <= sh[j]
                      and same_problem(keep[i]["question"], keep[j]["question"])), None)
            if j is not None:
                left[keep[i]["id"]] = f"repeat of {keep[j]['id']}"
                continue
        kept_idx.append(i)
        for g in sh[i]:
            index[g].append(i)
    for a, b in conflicts:
        print(f"same statement, another answer (both kept): {SET} {a} / {b}")

    def fix(t: str, r: dict) -> str:  # \Big{(}: KaTeX takes a sized delimiter only bare, \Big(
        return expand_columns(BIG_GROUP_RE.sub(r"\1\2", plain_cells(figs.rewrite(t, r["id"], r["_data"]))))

    rows = []
    for i in sorted(kept_idx):
        r = keep[i]
        source = bank_source(r)
        sol = solution_text(r)
        notes = (r.get("notes") or "").strip()
        if notes and not sol and r["source"] in XTRA_KEYS and REMARK_RE.match(notes):
            remarks[r["id"]], notes = notes, ""
        hints = "\n\n".join(x for x in (lone_hint(r), "" if sol else notes) if x)
        row = {
            "potd": f"{SET} {r['id']}", "set": SET, "idx": r["id"], "orig": r["collection"], "source": source,
            "subsource": subsource(r),
            "latexcode": (option_lines if source == "Fermat Mathematics Contest" else str)(fix(circles_statement(r), r)),
            "answer": fix(r["answer"].strip(), r) if (r.get("answer") or "").strip() else None,
            "solution": fix(sol, r) if sol else None,
            "hints": fix(hints, r) if hints else None,
            "more_hints": None, "ref_solution": "", **routing(r, source), "effort": None,
        }
        row["image"] = sorted({n for t in (row["latexcode"], row["answer"], row["solution"], row["hints"]) if t
                               for n in re.findall(rf"\{{({IMAGE_PREFIX}-[0-9a-f]{{16}}\.\w+)\}}", t)})
        rows.append(row)
    return rows, left, figs, remarks, {r["id"]: bank_source(r) for r in raw}


# a statement that points at a figure (the subjects solver's test, pipeline/scripts/subjects.FIGURE_REF, without its
# "given below", which tables and lists answer): a check problem when the statement holds no \includegraphics
FIGURE_REF = re.compile(
    r"\bfig(?:ure)?s?\.?\s*[A-Z]?\d"
    r"|\b(?:figure|diagram|sketch|graph|picture|drawing)\s+(?:shown|below|above|given|alongside)\b"
    r"|\b(?:shown|given|illustrated)\s+(?:in|below|above)\s+(?:the\s+)?(?:fig|figure|diagram|sketch|graph)\b"
    r"|\bthe following (?:figure|diagram|picture|graph)\b", re.I)


# The bank's names (owner 2026-12-04: "We also need to normalize the imported source names so that they match the style
# and give the same information as existing source names"), given after the checks (XTRA and the rest key on the names
# above). Books "<authors>'s <title>", naming up to three authors by surname as the bank's "Stefanica, Radoicic and
# Wang's" and "Di Pasquale, Do and Mathews'" ("et al." for four or more, as "Dekking et al.'s"); two authors of one
# surname "A & A's" ("Levitin & Levitin's"), the Sedrakyans as the bank's other book of theirs ("Sedrakyan's Stair Step
# Approach in Mathematics"); Indian textbooks' authors with their initials ("R.K. Rajput's", "P.K. Nag's", "P.C. Sen's").
NAMES = {
    "Çengel et al.'s Thermodynamics: An Engineering Approach":
        "Çengel, Boles and Kanoğlu's Thermodynamics: An Engineering Approach",
    "Malvino et al.'s Electronic Principles": "Malvino, Bates and Hoppe's Electronic Principles",
    "Lehman et al.'s Mathematics for Computer Science": "Lehman, Leighton and Meyer's Mathematics for Computer Science",
    "Rădulescu et al.'s Problems in Real Analysis: Advanced Calculus on the Real Axis":
        "Rădulescu, Rădulescu and Andreescu's Problems in Real Analysis: Advanced Calculus on the Real Axis",
    "Agarwal et al.'s 500 Examples and Problems of Applied Differential Equations":
        "Agarwal, Hodis and O'Regan's 500 Examples and Problems of Applied Differential Equations",
    "Andreescu et al.'s An Introduction to Diophantine Equations: A Problem-Based Approach":
        "Andreescu, Andrica and Cucurezeanu's An Introduction to Diophantine Equations: A Problem-Based Approach",
    "Andreescu et al.'s 104 Number Theory Problems": "Andreescu, Andrica and Feng's 104 Number Theory Problems",
    "Cahn et al.'s A Guide to Physics Problems, Part 2: Thermodynamics, Statistical Physics, and Quantum Mechanics":
        "Cahn, Mahan and Nadgorny's A Guide to Physics Problems, Part 2: Thermodynamics, Statistical Physics, and "
        "Quantum Mechanics",
    "Mohan et al.'s Power Electronics: Converters, Applications, and Design":
        "Mohan, Undeland and Robbins' Power Electronics: Converters, Applications, and Design",
    "Toni et al.'s 100+1 Problems in Advanced Calculus": "Toni, Lamberti and Drago's 100+1 Problems in Advanced Calculus",
    "Hujter et al.'s Mathematical Explorations for Young Minds":
        "Hujter, Lenger and Szűcs' Mathematical Explorations for Young Minds",
    "Sedrakyan and Sedrakyan's Algebraic Inequalities": "Sedrakyan's Algebraic Inequalities",
    "Komech and Komech's Principles of Partial Differential Equations":
        "Komech & Komech's Principles of Partial Differential Equations",
    "Verma's Concepts of Physics": "H.C. Verma's Concepts of Physics",
    JEE_MATHS: "V. Gupta and P. Joshi's Advanced Problems in Mathematics for JEE (Main & Advanced)",
    "Tiwari and Singh's Pathfinder for Olympiad and JEE Advanced Physics":
        "A. Tiwari and S. Singh's Pathfinder for Olympiad and JEE Advanced Physics",
    "Hughes Electrical & Electronic Technology": "Hughes's Electrical & Electronic Technology",  # Edward Hughes
    # as the bank's "United States of America Team Selection Test for the European Girls' Mathematical Olympiad"
    "Bulgarian IPhO Team Selection Test": "Bulgaria Team Selection Test for the International Physics Olympiad",
}
# competitions: a source of their own from OWN_SOURCE_MIN problems (the bank's and the import's), else the group the
# bank files them under, the subsource leading with the competition's name ("Indian Olympiads": "Indian National
# Mathematical Olympiad, 2023"; "University Mathematics Competitions": "Miklos Schweitzer Mathematical Competition,
# 1952"): source -> (group, name, what follows the year). All of the Extra set's reach it.
OWN_SOURCE_MIN = 15  # owner 2026-11-12 (sources/potd/thresholds.md): "a competition with at least T problems is its own
# source", T = 15
GROUPED = {
    "Indian National Mathematical Olympiad": ("Indian Olympiads", "Indian National Mathematical Olympiad", ""),
    "Indian Regional Mathematical Olympiad": ("Indian Olympiads", "Indian Regional Mathematical Olympiad", ""),
    "Indian Pre-Regional Mathematical Olympiad": ("Indian Olympiads", "Indian Pre-Regional Mathematical Olympiad", ""),
    "Indian Olympiad Qualifier in Mathematics": ("Indian Olympiads", "Indian Olympiad Qualifier in Mathematics", ""),
    "Rice Math Tournament": ("United States Competitions", "Rice Math Tournament", ""),
    "Mandelbrot Competition": ("United States Competitions", "Mandelbrot Competition", ""),
    "CMIMC Integration Bee": ("United States Competitions", "Carnegie Mellon Informatics and Mathematics Competition",
                              ", Integration Bee"),
    "MIT Integration Bee": ("University Mathematics Competitions", "MIT Integration Bee", ""),
    "UNSW Mathematics Society Integration Bee": ("University Mathematics Competitions",
                                                 "University of New South Wales Mathematics Society Integration Bee", ""),
}
IMO_COMPENDIUM = "Djukić et al.'s The IMO Compendium"


def in_group(conn: sqlite3.Connection, group: str, name: str) -> list[tuple[int, str]]:
    """The bank's rows of competition `name` in group source `group`: (question id, subsource)."""
    return [(q, sub) for q, sub in conn.execute("SELECT question_id, subsource FROM questions WHERE source = ?", (group,))
            if sub == name or str(sub or "").startswith(name + ", ")]


def own_sources(rows: list[dict], conn: sqlite3.Connection) -> set[str]:
    """The GROUPED competitions with at least OWN_SOURCE_MIN problems, the bank's and these rows' together."""
    n = collections.Counter(r["source"] for r in rows if r["source"] in GROUPED)
    return {src for src, (group, name, _) in GROUPED.items()
            if n[src] + len(in_group(conn, group, name)) >= OWN_SOURCE_MIN}


def bank_names(rows: list[dict], own: set[str]) -> None:
    """The bank's source and subsource for each row (NAMES, GROUPED; `own`: the competitions that are sources of their
    own); the IMO Compendium's problems are the bank's "International Mathematical Olympiad" ("2019, Shortlist", "1989,
    Longlist"; the contest's by year alone, "1959"); a season as the bank writes it ("2009/10", as "Harvard-MIT
    Mathematics Tournament, 2024/25")."""
    for r in rows:
        src, sub = r["source"], r["subsource"] or ""
        if src == IMO_COMPENDIUM:
            r["source"], r["subsource"] = "International Mathematical Olympiad", re.sub(r", Contest$", "", sub)
        elif src in GROUPED:
            group, name, tail = GROUPED[src]
            sub = re.sub(r"^(\d{4})-(\d{2})\b", r"\1/\2", sub)
            if src in own:
                r["source"], r["subsource"] = name, sub + tail
            else:
                r["source"], r["subsource"] = group, ", ".join(x for x in (name, sub) if x) + tail
        else:
            r["source"] = NAMES.get(src, src)


def regroup_bank(conn: sqlite3.Connection, own: set[str]) -> list[dict]:
    """Move the bank's rows of the competitions that are now sources of their own out of their group: source the
    competition, subsource what followed its name, without a problem number (owner 2026-11-23: "Including the entire
    question number defeats the purpose of subsource"; the bank's CMIMC rows read "2025, Problem 1 of 40"). Returns
    the changes (question id, before, after) for the archive."""
    out = []
    for src in sorted(own):
        group, name, _ = GROUPED[src]
        for q, sub in in_group(conn, group, name):
            rest = re.sub(r",? ?Problem \d+ of \d+$", "", str(sub)[len(name):].lstrip(", "))
            out.append({"question_id": q, "before": [group, sub], "after": [name, rest or None]})
            conn.execute("UPDATE questions SET source = ?, subsource = ? WHERE question_id = ?", (name, rest or None, q))
    return out


def priority(rows: list[dict], path: Path) -> list[dict]:
    """The rows in the owner's priority order (owner 2026-12-04): `path` holds {"units": [{"source": ...,
    "subject_hint": ... (optional)}, ...]}; each row goes with the first unit it matches, in its own order within it.
    A row no unit matches stops the run."""
    units = json.loads(path.read_text(encoding="utf-8"))["units"]

    def rank(r: dict) -> int:
        return next((i for i, u in enumerate(units) if u["source"] == r["source"]
                     and ("subject_hint" not in u or u["subject_hint"] == r.get("subject_hint"))), -1)
    ranks = [rank(r) for r in rows]
    stray = collections.Counter((r["source"], r.get("subject_hint")) for r, k in zip(rows, ranks) if k < 0)
    if stray:
        raise SystemExit(f"--order: rows of no unit: {dict(stray)}")
    return [r for _, _, r in sorted(zip(ranks, range(len(rows)), rows), key=lambda t: t[:2])]


def figure_refs(rows: list[dict]) -> list[str]:
    return [f"{r['potd']} latexcode: refers to a figure it does not hold ('{m.group(0)}')" for r in rows
            if r["source"] in XTRA and not IMG_RE.search(r["latexcode"]) and (m := FIGURE_REF.search(r["latexcode"]))]


def bank_duplicates(rows: list[dict], conn: sqlite3.Connection) -> dict[int, tuple[int, float]]:
    """import_answer_sets.duplicates for 100k rows: the same test (a bank question with NEAR of the row's 5-word
    shingles, the one with the most), comparing only the bank questions that hold one of the row's rarest shingles: a
    question with NEAR of them holds one of any len - ceil(NEAR * len) + 1."""
    bank = list(conn.execute("SELECT question_id, latexcode, latex_hash FROM questions"))
    by_hash = {h: q for q, _, h in bank}
    ids: dict[str, int] = {}
    index: dict[int, list[int]] = collections.defaultdict(list)
    sets: dict[int, set[int]] = {}
    for q, t, _ in bank:
        sets[q] = {ids.setdefault(g, len(ids)) for g in shingles(t)}
        for g in sets[q]:
            index[g].append(q)
    out = {}
    for k, r in enumerate(rows):
        if latex_hash(r["latexcode"]) in by_hash:
            out[k] = (by_hash[latex_hash(r["latexcode"])], 1.0)
            continue
        sh = shingles(r["latexcode"])
        g, n = {ids.get(x, -1) for x in sh}, len(sh)  # -1: the shingles no bank question has
        rare = sorted(g, key=lambda x: len(index.get(x, ())))[:n - math.ceil(NEAR * n) + 1]
        hits = collections.Counter({q: len(g & sets[q]) for q in {q for x in rare for q in index.get(x, ())}})
        if hits:
            q, m = hits.most_common(1)[0]
            if m / n >= NEAR:
                out[k] = (q, round(m / n, 2))
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, nargs="+", required=True, help="data set folders, or folders of them")
    p.add_argument("--admit", action="append", default=[], help="add this IN_BANK source anyway (the rows the bank lacks)")
    p.add_argument("--dump", type=Path, help="write the rows to import as JSON")
    p.add_argument("--order", type=Path, help="JSON {\"units\": [{source, subject_hint?}, ...]}: insert in this order")
    p.add_argument("--only", help="the rows of this (bank) source only")
    p.add_argument("--set-aside", action="store_true", help="leave out rows that fail the checks (listed in SET_ASIDE_PATH)")
    p.add_argument("--exclude", type=Path, help="with --set-aside: JSON {row label: why} of rows the render checks failed")
    p.add_argument("--bank-matches", type=Path, help="JSON {\"matches\": {data set id: bank question id}}: rows the bank "
                   "holds reworded (the text check misses them), left out as bank duplicates")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    a = p.parse_args()

    t0 = time.time()
    rows, left, figs, remarks, sources = load(a.data, set(a.admit))
    if a.only:  # a source added after the first apply: its rows only, the rest are in the bank already
        rows = [r for r in rows if r["source"] == a.only]
        left = {k: v for k, v in left.items() if v.startswith("same problem") or v.startswith("repeat")}
    t1 = time.time()
    conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    dup = bank_duplicates(rows, conn)
    variants = {}
    for k, (q, _share) in list(dup.items()):  # a variant with other numbers is a problem of its own
        bank_text = conn.execute("SELECT latexcode FROM questions WHERE question_id = ?", (q,)).fetchone()[0]
        if content_overlap(rows[k]["latexcode"], bank_text) < 0.3 or (  # a short "Prove that ..." matched on its frame
                rows[k]["source"] in XTRA and not formula_match(rows[k]["latexcode"], bank_text)):  # or its words alone
            dup.pop(k)
        elif not same_problem(rows[k]["latexcode"], bank_text):
            variants[k] = dup.pop(k)
    conn.close()
    if a.bank_matches:  # e.g. the extra set's Fermat problems that Omni-MATH holds reworded, without their options
        matched = json.loads(a.bank_matches.read_text(encoding="utf-8"))["matches"]
        for k, r in enumerate(rows):
            if r["idx"] in matched and k not in dup:
                variants.pop(k, None)
                dup[k] = (matched[r["idx"]], 0.0)
    for k, (q, share) in sorted(dup.items()):
        print(f"in the bank: {rows[k]['potd']} = question {q} ({f'{share:.0%}' if share else 'reworded'})")
    for k, (q, share) in sorted(variants.items()):
        print(f"variant of a bank question, added: {rows[k]['potd']} ~ question {q} ({share:.0%})")
    new = [r for k, r in enumerate(rows) if k not in dup]
    t2 = time.time()
    problems = check(new) + [f"{SET} {x.split(':')[0]}: figure file missing" for x in figs.missing] + figure_refs(new)
    t3 = time.time()
    for x in problems:
        print("CHECK", x)
    for key, note in remarks.items():
        print(f"note not kept (a remark, no solution): {SET} {key}: {note[:100]!r}")
    if a.set_aside:
        excluded = json.loads(a.exclude.read_text(encoding="utf-8")) if a.exclude else {}
        why = {r["potd"]: [x for x in problems if r["potd"] + ":" in x or r["potd"] + " " in x] or [excluded[r["potd"]]]
               for r in new if any(r["potd"] + ":" in x or r["potd"] + " " in x for x in problems) or r["potd"] in excluded}
        SET_ASIDE_PATH.write_text(json.dumps([dict(r, problems=why[r["potd"]]) for r in new if r["potd"] in why],
                                             ensure_ascii=False, indent=1), encoding="utf-8")
        new = [r for r in new if r["potd"] not in why]
        print(f"set aside for a hand fix: {len(why)} rows in {SET_ASIDE_PATH}")
        problems = []
    conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    own = own_sources(new, conn)
    conn.close()
    bank_names(new, own)  # after the checks: they key on the names above
    if a.order:
        new = priority(new, a.order)
    for key, why_left in left.items():
        print(f"left out: {key}: {why_left}")
    reason = {k: re.sub(r" [^ ]*/.*| \(.*", "", v) for k, v in left.items()}
    per = collections.defaultdict(collections.Counter)  # per bank source: left out (why), in the bank, to add
    for k, v in reason.items():
        per[sources[k]][v] += 1
    for k, (q, _) in dup.items():
        per[rows[k]["source"]]["in the bank (duplicate)"] += 1
    for r in new:
        per[r["source"]].update({"to add": 1, "with solution": bool(r["solution"]), "with answer": bool(r["answer"]),
                                 "with hints": bool(r["hints"]), "with figures": bool(r["image"])})
    print(json.dumps({"rows": len(rows) + len(left), "left_out": collections.Counter(reason.values()),
                      "in_bank": len(dup), "to_add": len(new), "check_problems": len(problems),
                      "check_kinds": collections.Counter(re.sub(r"^\S+ \S+ (?:\S+: )?|\('.*|\[.*|\\\w+$", "", x).strip()
                                                         for x in problems),
                      "by_source": collections.Counter(r["source"] for r in new),
                      "with_solution": sum(bool(r["solution"]) for r in new), "with_answer": sum(bool(r["answer"]) for r in new),
                      "with_hints": sum(bool(r["hints"]) for r in new), "with_figures": sum(bool(r["image"]) for r in new),
                      "figure_files": len({n for r in new for n in r["image"]}),
                      "by_group": collections.Counter(r["group"] for r in new), "notes_not_kept": len(remarks),
                      "seconds": {"load": round(t1 - t0), "bank check": round(t2 - t1), "render checks": round(t3 - t2)},
                      "sources": {s: dict(c) for s, c in sorted(per.items())}},
                     ensure_ascii=False, indent=1))
    if a.dump:
        a.dump.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.dry_run:
        return
    if problems:
        raise SystemExit("fix the check problems first")
    backup_db("extraction")
    TEXIMAGES.mkdir(parents=True, exist_ok=True)
    copied = 0
    for name in sorted({n for r in new for n in r["image"]}):  # figures, before their questions exist
        if not (TEXIMAGES / name).exists():
            shutil.copy2(figs.files[name], TEXIMAGES / name)
            copied += 1
    conn = sqlite3.connect(DB_PATH)
    added = []
    try:
        moved = regroup_bank(conn, own)
        if moved:
            arch = Path("pipeline/archive") / f"regroup_{time.strftime('%Y%m%d_%H%M%S')}.json"
            arch.write_text(json.dumps(moved, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"moved {len(moved)} bank rows out of their group ({sorted(own)}); before/after in {arch}")
        existing = {h for (h,) in conn.execute("SELECT latex_hash FROM questions")}
        for r in new:
            h = latex_hash(r["latexcode"])
            if h in existing:
                continue
            cur = conn.execute(
                """
                INSERT INTO questions (topic, branch, subtopic, latexcode, type, in_syllabus,
                                       source, subsource, answer, solution, hints, more_hints, latex_hash)
                VALUES (?, ?, ?, ?, NULL, 1, ?, ?, ?, ?, ?, ?, ?)
                """,
                (UNCATEGORIZED, UNCATEGORIZED, UNCATEGORIZED, r["latexcode"], r["source"], r["subsource"], r["answer"],
                 r["solution"], r["hints"], r["more_hints"], h),
            )
            existing.add(h)
            added.append((cur.lastrowid, r))
        conn.commit()
    finally:
        conn.close()
    with MAP_PATH.open("a" if MAP_PATH.exists() else "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if f.tell() == 0:
            w.writerow(["question_id", "set", "number", "collection", "bank_duplicate"])
        w.writerows((q, SET, r["idx"], r["orig"], "") for q, r in added)
        w.writerows(("", SET, rows[k]["idx"], rows[k]["orig"], q) for k, (q, _) in sorted(dup.items()))
    routes = json.loads(ROUTING_PATH.read_text(encoding="utf-8")) if ROUTING_PATH.exists() else {}
    routes.update({str(q): {k: r[k] for k in ("group", "subject_hint", "jee", "thomas_review")} for q, r in added})
    ROUTING_PATH.write_text(json.dumps(routes, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"added={len(added)} ids {added[0][0] if added else '-'}..{added[-1][0] if added else '-'}; "
          f"figures copied={copied}; map={MAP_PATH}; routing={ROUTING_PATH}")


if __name__ == "__main__":
    main()
