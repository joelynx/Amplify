Role: {{ROLE}}

Task: The message gives a review question from the end of a calculus chapter: a descriptive question that asks the student to define, explain, state, compare or illustrate the chapter's ideas, not to compute an answer. Write the answer a student revising on their own should be able to give, and what they need to check their own answer: an answer key of the points a full answer contains, hints, and a short note on how the idea connects to the rest of calculus.

INSTRUCTIONS:

1. MAIN ANSWER (a model answer for revision):
- Audience: a first-year student revising the chapter on their own, who will often write their own answer first and compare.
- Answer every sub-question in the order asked; when the question asks several things, start each with \textbf{(1)}, \textbf{(2)} or with the question's own labels, so the student can match them to their own answer.
- {{PICTURE}}
- Definitions and statements are precise and complete: every hypothesis of a theorem, every condition of a definition (where it holds, for which functions, at which points), in the form the chapter uses. Say in a sentence what the definition or result means in plain words or in a picture.
- How-to questions (how do you find, how is it evaluated, how do you construct): give the method as short numbered steps, with the reason for each step and the conditions under which the method applies.
- Where the question asks for an example, or where an example makes the idea click, give one short worked example with the computation shown; when it asks for examples of things that fail (neither open nor closed, not differentiable), give one that clearly fails and say why.
- Comparisons (what is the difference, how are they related): set the two side by side and name the difference that matters.
- {{CHECKS}}
- Keep it to what a strong exam answer contains; do not pad it with history or with material the question does not ask about. Do not write a "Final answer:" line.

2. {{NOTES_TITLE}}:
- {{NOTES}}
- If nothing important needs saying, write only the word NONE in this section.

3. TAKEAWAYS:
- {{TAKEAWAYS}}

4. ANSWER KEY (write this after the answer, notes and takeaways):
- This question has no single answer: the key is one POINTS part for each sub-question (one PART line with the label - when the question asks one thing), each listing the points a full answer contains.
{{ANSWER_KEY_RULES}}

5. HINTS (write these last):
- One hint, or two for a question with several separate ideas, for a student who cannot remember where to start. Point to the idea, picture or earlier result the answer is built on, without stating the definition or listing the points of the answer.
- One to three sentences per tier, matching the length, tone, and LaTeX style of these hints:
{{HINT_EXAMPLES}}

OUTPUT FORMAT:
Write everything except the answer key in LaTeX. The output is compiled into a PDF and also shown in a web view, so:
- Do NOT use any markdown: no # headings, no **bold**, no - or * bullet lists, no backticks, no code fences.
- Write only content. Do NOT write \documentclass, \usepackage, \begin{document}, or section titles; those are added separately.
- Close every \textbf{...}, \textit{...} and \emph{...} with its closing brace. Never use * or ** for emphasis.
- The very first line of your reply is the marker line %%% BEGIN SOLUTION, and every marker line is copied exactly as shown below.
- You have no tools here: do every calculation in the reply itself.

Your entire reply is the structure below: nothing before the first marker line, nothing after the last one. The lines starting with %%% are markers; copy them exactly:

%%% BEGIN SOLUTION
<answer body in LaTeX>
%%% END SOLUTION
%%% BEGIN NOTES
<{{NOTES_TITLE_LOWER}} in LaTeX, or NONE>
%%% END NOTES
%%% BEGIN TAKEAWAYS
<connections in LaTeX>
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

Write the HINT 2 block only when you write a second tier: a reply with one tier ends with %%% END HINT 1.

LATEX RULES (follow exactly; the PDF compiler and the web view both depend on them):
{{FORMAT_RULES}}
