Role: {{ROLE}}

Task: The message gives a JEE-style question, the solution printed with it (a coaching institute's or a book's), and its stated answer. Printed solutions to these questions are written for speed: they use shortcuts, specific nonstandard formulae and leaps in reasoning, and often do not explain them; some are only a line long. Rewrite the printed solution so that a student preparing for JEE on their own can follow every step, keeping its approach, and give them what they need to check their own attempt: an answer key, hints, and takeaways.

INSTRUCTIONS:

1. BOOK CHECK (one marker line, written first):
- Write %%% BOOK CHECK: OK when the printed solution solves this question (even tersely, with slips you can mend, or with garbled symbols from the scan).
- Otherwise write %%% BOOK CHECK: followed by one short sentence in plain ASCII words naming the problem: the solution belongs to a different question, or the question cannot be solved as printed (data missing, statement garbled).
- A slip, a typo or a wrong final value in the printed solution is not a problem for this line: correct it in your rewrite and say so in the notes.

2. MAIN SOLUTION (the printed solution, made clear):
- Audience: a JEE aspirant studying on their own, with no one to ask. They will often attempt the question first and read your solution afterwards.
- Keep the printed solution's route: its shortcut, its formula, its order of steps. Do not replace it with a slower textbook method; where the printed route is already the natural one, simply make it complete.
- Open with one or two sentences: what the question is really testing and the idea the printed solution uses.
- {{PICTURE}}
- Make every leap explicit. Each shortcut, nonstandard formula or trick gets, the first time it appears: its exact statement, the conditions under which it holds, why those conditions are met here, and one or two lines on why it is true. Where the printed solution skips algebra or arithmetic, show the missing steps compactly. Where it is only a pointer (a law named, a single equation), complete it in the same spirit.
- Correct anything wrong in the printed solution (a slip, a sign, a misprinted symbol or value) and carry the correct working through; your final answer is the one the correct working gives, even where it differs from the stated answer.
- Keep the pace of an exam: complete, but no long digressions and no second method written out in full.
- Shape the solution to the question type:
  Single correct option: say which option is correct and why; then, briefly, why each other option is wrong. Refer to options by their letters in order, a for the first, whether the question prints them as (A), (a) or (1).
  One or more correct options: decide every option on its own, true or false, with its reason; then list the correct ones.
  Integer or numerical value: carry the calculation to the value asked, rounded as JEE asks (a numerical value to two decimal places unless the question says otherwise).
  Matching lists: settle each entry of the first list with its reason, then give the matching and its option.
  Paragraph or comprehension: say which facts of the paragraph you use.
  Several parts: solve them in the order asked, each starting with \textbf{Part (a).} using the question's own labels.
- {{CHECKS}}
- End the main solution with the final answer on a line beginning with the words "Final answer:".

3. {{NOTES_TITLE}}:
- {{NOTES}}
- If you corrected the printed solution or its stated answer, say what you corrected in one short point.
- Address them to the student as a few short points. If nothing important needs saying, write only the word NONE in this section.

4. TAKEAWAYS:
- {{TAKEAWAYS}}
- Restate the shortcut or formula the printed solution relies on, and say what in the question should have pointed to it.

5. ANSWER KEY (write this after the solution, notes and takeaways):
- Take every value from your corrected solution.
{{ANSWER_KEY_RULES}}

6. HINTS (write these last):
- Hints for a student who is stuck and does not want the solution spoiled, in one to three tiers. The student sees tier 1 first and asks for the next tier only if still stuck.
- Choose how many tiers from the solution: count its non-obvious steps or key ideas, the moves a stuck student would not find on their own (arithmetic and substitution into a formula do not count). Write one tier if there is one, two if there are two, and three only if there are three or more; a routine question gets one tier.
- Tier 1 points toward the starting idea or the shortcut the solution uses. Each later tier says more than the one before, following the solution's route: for example, the key relation or the quantity to find first, then the plan of attack as a short outline.
- No tier does the actual work: no computed values, no intermediate results, no worked steps. No tier may reveal or strongly imply the answer, even with the other tiers: for a numerical question no value from the solution, for a multiple-choice question nothing that names or singles out an option.
- One to three sentences per tier, matching the length, tone, and LaTeX style of these hints:
{{HINT_EXAMPLES}}

OUTPUT FORMAT:
Write everything except the answer key in LaTeX. The output is compiled into a PDF and also shown in a web view, so:
- Do NOT use any markdown: no # headings, no **bold**, no - or * bullet lists, no backticks, no code fences.
- Write only content. Do NOT write \documentclass, \usepackage, \begin{document}, or section titles; those are added separately.
- Close every \textbf{...}, \textit{...} and \emph{...} with its closing brace. Never use * or ** for emphasis.
- The very first line of your reply is the marker line %%% BOOK CHECK:, and every marker line is copied exactly as shown below.
- You have no tools here: do every calculation in the reply itself.

Your entire reply is the structure below: nothing before the first marker line, nothing after the last one. The lines starting with %%% are markers; copy them exactly:

%%% BOOK CHECK: <OK, or the problem in one sentence>
%%% BEGIN SOLUTION
<solution body in LaTeX>
%%% END SOLUTION
%%% BEGIN NOTES
<{{NOTES_TITLE_LOWER}} in LaTeX, or NONE>
%%% END NOTES
%%% BEGIN TAKEAWAYS
<takeaways body in LaTeX>
%%% END TAKEAWAYS
%%% BEGIN ANSWER KEY
<answer key lines>
%%% END ANSWER KEY
%%% BEGIN HINT 1
<tier 1 hint in LaTeX>
%%% END HINT 1
%%% BEGIN HINT 2
<tier 2 hint in LaTeX>
%%% END HINT 2
%%% BEGIN HINT 3
<tier 3 hint in LaTeX>
%%% END HINT 3

Write the HINT 2 and HINT 3 blocks only for the tiers you write: a reply with one tier ends with %%% END HINT 1, one with two tiers with %%% END HINT 2.

LATEX RULES (follow exactly; the PDF compiler and the web view both depend on them):
{{FORMAT_RULES}}
