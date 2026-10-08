#!/usr/bin/env python3
"""Study guide for needle. python3 docs/guide.py (local) or --share (links to GitHub)."""
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.claude/skills/dumb-it-down/scripts"))
from guidekit import (configure, chapter, glossary, glossary_chapter, t,   # noqa: E402
                      code, snippet, callout, table, sequence, depmap, build)

REF = "d58d88f"

configure(
    title="needle",
    subtitle="study guide",
    eyebrow=f"karimbabasf/needle · commit {REF}",
    lede="needle asks a model the same question many times, then decides how many times to ask and "
         "how to pick the winner, per prompt, with no setting from you. This guide explains it simply "
         "enough to teach, and lists what a research paper on it can and cannot claim. The surprise: "
         "the right answer is in the pile 98% of the time on MATH, and no picking method gets near that.",
    root="~/Developer",
    out="~/Developer/artifacts/html/needle-guide.html",
    remotes={"needle": ("karimbabasf/needle", REF)},
    footer=f"Built from ~/Developer/needle at commit {REF}, 2026-10-08.",
    share_footer=f"Built from github.com/karimbabasf/needle at commit {REF}.",
)

glossary({
    "sample": ("sample", "One answer written by the model. Ask the same question 100 times at a "
                         "nonzero temperature and you get 100 different samples."),
    "coverage": ("coverage", "The share of problems where at least one sample in the pile is right. "
                             "It is a ceiling: you can never pick better than this."),
    "vote": ("majority vote", "Pull the final answer out of every sample and pick the most common one. "
                              "Also called self-consistency."),
    "adaptive": ("Adaptive-Consistency", "A 2023 method: vote, but stop drawing samples once the "
                                         "leading answer is very likely to stay in the lead. The main "
                                         "rival on answer tasks."),
    "cluster": ("filter and cluster", "The AlphaCode method for code: throw away programs that fail "
                                     "the given tests, run the rest on new inputs, group the ones that "
                                     "print the same things, pick from the biggest group."),
    "kind": ("kind", "needle's first label for a prompt, named by how an answer can be checked: code "
                     "(has tests), checked (has a checker), answer (wants one final answer), open (free text)."),
    "level": ("level", "How hard the prompt is for this model: easy, medium, hard or extreme. Set by "
                       "how much a few probe samples agree."),
    "probe": ("probe", "The first few samples, drawn only to measure how hard the prompt is."),
    "registry": ("registry", "A table, one row per kind and level, that says which strategy to run and "
                             "how much to spend. It is a plain text file you can edit."),
    "logreg": ("logistic regression", "The simplest trained classifier: multiply each input fact by a "
                                      "learned weight, add them, squash the total into a probability "
                                      "between 0 and 1."),
    "flag": ("flag", "A label needle puts on a result that looks off, such as split (the vote is weak) or "
                     "doubt (the checker does not trust the winner)."),
    "slip": ("arithmetic slip", "A sample that writes a sum like '15 * 50 = 700' that is simply wrong. "
                                "needle recomputes these and stops that sample from voting."),
    "auroc": ("AUROC", "How well a confidence score separates right answers from wrong ones. 0.5 is a coin "
                       "flip, 1.0 is perfect."),
    "replay": ("replay", "Instead of calling a live model, serve samples that were stored earlier, in a "
                         "fixed shuffled order. Every method sees the same samples, so the comparison is fair "
                         "and free."),
    "fold": ("fold", "One half of the problems. The checker is trained on one half and scored on the other, "
                     "then the halves swap, so it is never graded on problems it learned from."),
    "ladder": ("model ladder", "A list of models from cheapest to strongest. needle tries the cheap one first "
                               "and moves up only when the checker doubts the result."),
    "ci": ("95% interval", "The range the true difference probably sits in. If it crosses zero, you cannot "
                           "claim one method beats the other."),
})


chapter("read", "00", "How to read this page", "orientation", """
<p class="wide">Chapters 01 to 03 are the whole idea with no code: read those and you can explain needle to
anyone. Chapter 04 walks the real code. Chapter 05 is a real run. Chapter 07 is the paper.</p>
""" + table(
    ["What you see", "What it does"],
    [[t("sample", "a dotted underline"), "A term you may not know. Hover it. All of them are in the last chapter."],
     ["<code>&#9656; needle/pipeline.py</code>", "Click a code header and the real file opens at that line."],
     ["The grey band above code", "What to look for in the lines below. Read it first."]],
))


chapter("idea", "01", "The idea in one minute", "teach it with this", """
<h3>The setup</h3>
<p>Ask a language model the same math question once and it is often wrong. Ask it 1,000 times and the right
answer is almost always somewhere in the pile. That share is called """ + t("coverage") + """. The 2024 paper
<i>Large Language Monkeys</i> showed coverage keeps climbing as you draw more """ + t("sample", "samples") + """.</p>

<h3>The catch</h3>
<p>Having the right answer in the pile is useless unless you can pick it out. There are many ways to pick:
""" + t("vote") + """, """ + t("adaptive") + """, """ + t("cluster") + """ for code, and more. Each one is the
best choice for some problems and wasteful for others. Today a person chooses the method, the number of
samples and the stop rule by hand, per task.</p>

<h3>What needle does</h3>
<p>needle makes that choice per prompt. It looks at the prompt, draws a few samples to see how hard it is,
looks up the right method in a table, runs it, has a tiny trained judge rate the winner, and fixes what it can.
You hand it a prompt and a model. It hands back an answer, a confidence, and how much it spent.</p>
""" + callout("The analogy that works in class",
              "<p>A teacher marking a quiz by asking the whole class. If 28 of 30 kids shout the same number, "
              "stop asking and take it. If the class splits five ways, keep asking, and write \"not sure\" next "
              "to the answer. If the question is code, do not poll anyone: run their programs. needle is "
              "that teacher, with the rules written down.</p>"))


chapter("pipeline", "02", "The five steps", "no code yet", """
<p class="wide">Every prompt goes through the same five steps. Steps 1, 2, 3 and 5 are fixed rules. Step 4
is the only learned part.</p>
""" + table(
    ["#", "Step", "Question it answers", "How"],
    [["1", "classify", "What " + t("kind") + " of problem is this?",
      "Tests given: code. Checker given: checked. Otherwise word patterns pick answer or open text."],
     ["2", "probe", "How hard is it for this model?",
      "Draw 4 to 16 " + t("probe") + " samples. If they mostly agree, it is easy. Gives a " + t("level") + "."],
     ["3", "route and run", "Which method, how many samples, when to stop?",
      "Look up the row for (kind, level) in the " + t("registry") + ", then draw batches until its stop rule fires."],
     ["4", "check", "Is the winner probably right?",
      "A " + t("logreg") + " over about a dozen facts about the vote. Below the row's trust line, it raises a " + t("flag") + "."],
     ["5", "fix", "Can we do better?",
      "One remedy per flag: draw more, distrust flaky passes, re-read as free text, or move up the " + t("ladder") + "."]],
) + """
<h3>The four strategies</h3>
""" + table(
    ["Kind", "Strategy", "Picks", "Stops when"],
    [["answer", "vote", "the most common final answer", "the leader is 95% likely to stay ahead"],
     ["code", "cluster", "a program from the biggest group that passes tests and behaves alike", "the biggest group has 2 to 4 members"],
     ["checked", "first-pass", "the first sample your checker accepts", "one passes"],
     ["open", "medoid", "the text that shares the most words with all the others", "the cap is spent"]],
) + callout("Look at what is not here",
            "<p>No second model judging the text, no reward model, no fine-tuning. The judge in step 4 reads "
            "only counts (how big the winning group is, how far ahead, how many samples botched their own "
            "arithmetic). It runs in microseconds. Ask your students why that is a feature.</p>"))


chapter("maps", "03", "The maps", "how it fits together", """
<h3>One prompt, step by step</h3>
""" + sequence(
    lanes=[("solve()", "pipeline.py"), ("Run", "strategies.py"), ("Model", "any sampler"), ("checker", "checker.py")],
    rows=[
        {"phase": "SIZE IT UP"},
        {"self": 0, "label": "classify(task) -> kind", "step": "1"},
        {"from": 1, "to": 2, "label": "draw(probe)", "kind": "money", "step": "2"},
        {"self": 1, "label": "agreement -> level"},
        {"phase": "RUN THE ROW"},
        {"from": 0, "to": 1, "label": "route(kind, level) -> row", "kind": "setup", "step": "3"},
        {"from": 1, "to": 2, "label": "draw(batch) until done()", "kind": "money"},
        {"phase": "JUDGE AND FIX"},
        {"from": 0, "to": 3, "label": "check(run) -> flags", "step": "4"},
        {"from": 3, "to": 2, "label": "fix: draw more, or next model", "kind": "money", "step": "5"},
        {"note": "doubt with a stronger model left: skip fix, move up", "at": 0},
    ],
    label="Map 1", caption="One call to solve()",
    legend=[("var(--signal)", "costs samples"), ("var(--accent)", "a decision"), ("var(--ink-3)", "a lookup")],
) + """
<h3>Which file does what</h3>
""" + depmap(
    nodes=[
        {"id": "pipe", "label": "pipeline.py", "sub": "solve()", "col": 1, "row": 0, "kind": "core"},
        {"id": "cls", "label": "classify.py", "sub": "step 1", "col": 0, "row": 1},
        {"id": "cx", "label": "complexity.py", "sub": "step 2", "col": 1, "row": 1},
        {"id": "rt", "label": "router.py", "sub": "step 3", "col": 2, "row": 1},
        {"id": "reg", "label": "registry.toml", "sub": "the table", "col": 2, "row": 2, "kind": "app"},
        {"id": "st", "label": "strategies.py", "sub": "Run, vote, stop", "col": 1, "row": 2, "kind": "core"},
        {"id": "ck", "label": "checker.py", "sub": "step 4", "col": 3, "row": 1, "kind": "core"},
        {"id": "fx", "label": "fixer.py", "sub": "step 5", "col": 3, "row": 2},
        {"id": "ans", "label": "answers.py", "sub": "parse, slips", "col": 0, "row": 3},
        {"id": "sb", "label": "sandbox.py", "sub": "run code", "col": 1, "row": 3},
    ],
    edges=[("pipe", "cls", "1"), ("pipe", "cx", "2"), ("pipe", "rt", "3"), ("pipe", "ck", "4"),
           ("pipe", "fx", "5"), ("rt", "reg", "reads"), ("cx", "st", "uses"), ("st", "ans", "answers"),
           ("st", "sb", "code"), ("fx", "ck", "re-checks"), ("ck", "st", "reads facts", "cross")],
    groups=[{"label": "needle/", "cols": [0, 1, 2, 3]}],
    label="Map 2", caption="About 1,000 lines of Python, no dependencies",
))


chapter("code", "04", "The code, step by step", "the real thing", """
<p class="wide">Read in this order. Each file is short.</p>
<h3>4.0 &nbsp;The whole idea in one function</h3>
""" + code("needle/needle/pipeline.py", [
    (12, 34, "<p>The input checks, then step 1. Note the cache: the same prompt and model never pay twice.</p>"),
    (35, 58, "<p>The loop is over the model ladder. On each model: measure the level, route, spend, check. "
             "If the checker doubts and a stronger model is left, it skips fixing and moves up.</p>"),
]) + """
<h3>4.1 &nbsp;Step 1: classify</h3>
""" + code("needle/needle/classify.py", [
    (26, 35, "<p>Tests or a checker decide it outright. Otherwise count regex hits for answer-like phrasing "
             "(\"how many\", <code>\\frac</code>) against open-text phrasing (\"explain\", \"write a\").</p>"),
]) + """
<h3>4.2 &nbsp;Step 2: how hard</h3>
""" + code("needle/needle/complexity.py", [
    (15, 35, "<p>Draw the probe, compute one number: the share of samples behind the top answer (or the "
             "pass rate for code). The registry's cut-offs turn that number into a level. If under a quarter "
             "of samples state any answer, the prompt is treated as free text.</p>"),
]) + """
<h3>4.3 &nbsp;Step 3: the table</h3>
<p>This is the part you change to change behaviour. No code involved.</p>
""" + code("needle/needle/registry.toml", [
    (15, 45, "<p>Answer rows. Easy prompts get at most 8 samples, hard ones up to 128. <code>fix = 0</code>: "
             "on the benchmark, extra samples rarely rescued a doubted answer, so doubt becomes a flag.</p>"),
], highlight=False) + """
<h3>4.4 &nbsp;Running a row: vote and stop</h3>
""" + code("needle/needle/strategies.py", [
    (76, 92, "<p>Group samples into candidates. The one original twist: on answer tasks, a sample that "
             "gets its own arithmetic wrong (an " + t("slip") + ") does not vote.</p>"),
    (94, 105, "<p>The stop rules. Answers stop when the leader is likely to hold. Code stops when enough "
              "passing programs agree.</p>"),
    (114, 120, "<p>The stop math, borrowed from " + t("adaptive") + ": given a votes for the leader and b "
               "for the runner-up, how likely is the leader truly ahead?</p>"),
    (132, 137, "<p>Spend: draw a batch, check the stop rule, repeat until the cap.</p>"),
]) + """
<h3>4.5 &nbsp;Step 4: the judge</h3>
""" + code("needle/needle/checker.py", [
    (34, 54, "<p>The facts the judge reads: winner's share, its margin over second place, how many samples "
             "answered at all, how spread out the answers are, how many slipped on arithmetic, whether the "
             "winner was copied from an example in the prompt.</p>"),
    (57, 70, "<p>Weighted sum, squashed to a probability. The weights live in "
             "<code>checker.json</code> and come from <code>bench/train_checker.py</code>.</p>"),
    (73, 96, "<p>Flags: <code>split</code> when the vote is weaker than the row expects, "
             "<code>doubt</code> when confidence is under the row's trust line, plus code-only ones.</p>"),
]) + """
<h3>4.6 &nbsp;Step 5: fix</h3>
""" + code("needle/needle/fixer.py", [
    (16, 35, "<p>One remedy per flag, then the checker looks again. Note the hard budget: the fixer can "
             "never spend more than the row's <code>fix</code> value.</p>"),
]))


chapter("run", "05", "Watching it run", "two real problems", """
<p class="wide">Two GSM8K problems, Llama-3 8B, replayed from the stored samples (seed 0). Captured
2026-10-08 at commit """ + REF + """.</p>

<h3>An easy one: Jill's salary</h3>
<p><i>"$20 an hour teaching, $30 coaching, 50 weeks, 35 and 15 hours a week. Annual salary?"</i></p>
""" + table(
    ["Step", "What happened"],
    [["probe (4)", "3 of 4 say 57500. Score 0.75: level easy."],
     ["vote", "Row allows 8. After 8, six say 57500 and two slipped on arithmetic, so they do not vote. Stop."],
     ["check", "Confidence 0.977. No flags."],
     ["result", "<b>57500</b>, right, for 8 samples. Majority vote at 10,000 samples spends 1,250x more."]],
) + """
<h3>A hard one: Bryce's pizzas</h3>
<p><i>"Five people, 12 slices each. Three eat 2/3, two eat 3/4. How many slices are left?"</i> Right answer: 18.
Only 12% of this model's 10,000 samples get it.</p>
""" + table(
    ["Step", "What happened"],
    [["probe (4)", "Answers 46, 133/100, 10. Score 0.25: level hard."],
     ["vote", "Spends the full cap of 128. 62 samples slip on arithmetic. Top answers: 18, 14 and 6 tie at 8 votes each, 26 has 7."],
     ["check", "Confidence 0.32. Flags: <code>split</code>, <code>doubt</code>."],
     ["result", "<b>18</b>, right, but by tie-break (first seen). needle says it does not trust it, and that is the honest answer."]],
) + callout("Ask your students",
            "<p>Problem 2 was right by luck. Is a correct answer with a doubt flag a success or a failure? "
            "What should a system do with it: ship it, ask a person, or try a bigger model?</p>", kind="warn")
+ snippet("cd ~/Developer/needle\npython3 - <<'PY'\nimport sys; sys.path[:0] = ['.', 'bench']\n"
          "from data import load; from needle import solve; from needle.generators import Replay\n"
          "p = {p.id: p for p in load('GSM8K_Llama-3-8B-Instruct')}[724]\n"
          "print(solve(p.prompt, Replay(p.samples, seed=0), cache=None))\nPY", lang_label="reproduce it"))


chapter("results", "06", "What the numbers say", "the benchmark", """
<p class="wide">Every method sees the same """ + t("replay", "replayed") + """ samples from the Large Language
Monkeys dataset: Llama-3 8B and 70B, 10,000 samples per problem on GSM8K and MATH, 1,000 on CodeContests.
20 shuffles per problem. Checker trained on one """ + t("fold") + """, scored on the other.</p>
""" + table(
    ["Task, model", "needle", "Best rival, same samples", "Difference, " + t("ci")],
    [["GSM8K 8B", "87.4% (12 samples)", "87.1% Adaptive-Consistency", "+0.2 (-0.8 to +1.7)"],
     ["GSM8K 70B", "96.7% (6)", "96.8%", "-0.1 (-0.4 to +0.1)"],
     ["MATH 8B", "41.3% (49)", "41.6%", "-0.2 (-1.5 to +1.0)"],
     ["MATH 70B", "59.4% (33)", "60.6%", "-1.2 (-2.7 to +0.1)"],
     ["CodeContests 8B", "12.0% (786)", "11.9% filter + cluster", "+0.1 (-0.5 to +0.7)"],
     ["CodeContests 70B", "24.6% (664)", "23.8%", "<b>+0.8 (+0.1 to +1.9)</b>"]],
) + """
<p>Read it as: <b>level with the best method on every task, without choosing a method</b>. The one clear win
is CodeContests 70B. The one lean the wrong way is MATH 70B.</p>
<h3>The flags are the most useful output</h3>
""" + table(
    ["Task, model", "Flagged", "Right if not flagged", "Right if flagged"],
    [["GSM8K 8B", "8.9%", "90.8%", "52.4%"], ["MATH 8B", "65.2%", "72.8%", "24.5%"],
     ["CodeContests 70B", "86.5%", "74.4%", "16.9%"]],
) + """
<p>Checker """ + t("auroc") + """ on unseen problems: 0.88 to 0.90 on answers, 0.66 to 0.73 on code.</p>
""" + callout("The ceiling",
              "<p>On MATH, coverage at 10,000 samples is 98%. Voting finds 44% (8B) to 60% (70B). No picking "
              "rule closes that gap without a real verifier. needle does not pretend to. It tells you which "
              "answers to doubt.</p>", kind="money"))


chapter("paper", "07", "Writing the paper", "what you can and cannot claim", """
<h3>A title and a one-line thesis</h3>
<p><i>needle: Per-prompt routing of repeated-sampling strategies.</i> Thesis: a fixed rule table plus a
microsecond judge matches the best hand-picked sampling method on every task tested, and tells you which
answers not to trust.</p>

<h3>Contributions, in the order to write them</h3>
<ol>
<li><b>The router.</b> Kind by checkability, level by probe agreement, a registry row per (kind, level).
No per-task tuning by the user.</li>
<li><b>Arithmetic slip filtering.</b> Samples that botch their own written sums lose their vote. Cheap, and
the reason GSM8K 8B reaches 10,000-vote accuracy with about 24 samples.</li>
<li><b>A count-only judge.</b> Logistic regression over vote statistics, AUROC 0.88 to 0.90 on held-out
answer problems, used to flag rather than re-rank.</li>
<li><b>A cheapest-first ladder.</b> GSM8K: 90.1% at cost 18, against 96.3% at cost 40 for 70B alone.</li>
</ol>
""" + table(
    ["Claim", "Safe to make?", "Why"],
    [["Matches the best per-task method", "Yes", "Every interval at the default budget is within about a point."],
     ["Beats filter + cluster on CodeContests 70B", "Yes, narrowly", "+0.8, interval +0.1 to +1.9. Held-out half: +0.4, crosses zero."],
     ["Beats Adaptive-Consistency on math", "No", "Every interval crosses zero; MATH 70B leans behind."],
     ["Flags separate right from wrong", "Yes, strongly", "MATH 8B: 73% vs 25% right."],
     ["The ladder saves money", "Only on GSM8K", "On MATH the 70B alone is the better buy at every cost."],
     ["Works on live models", "Not yet shown", "All results are replays. The live NEAR AI run hit a 402 (no credit)."]],
) + """
<h3>Threats to validity, write these yourself before a reviewer does</h3>
<ul>
<li>Registry rows and two answer rules were tuned by looking at fold 0 of some configs. Report the
held-out table separately (it is in the README).</li>
<li>Two model sizes, one model family, three datasets.</li>
<li>Code verdicts depend on timing on one laptop; flaky passes are rerun but not eliminated.</li>
<li>About 128 problems per math config: intervals are wide.</li>
</ul>
<h3>Related work to cite</h3>
<p>Large Language Monkeys (Brown et al. 2024), self-consistency (Wang et al. 2023), Adaptive-Consistency
(Aggarwal et al. 2023), Early-Stopping Self-Consistency (Li et al. 2024), AlphaCode (Li et al. 2022).</p>
""" + callout("The paper's honest headline",
              "<p>Not \"needle beats the state of the art\". It is \"you no longer have to pick a sampling "
              "method, you lose nothing measurable by not picking, and you get a trustworthy doubt signal for "
              "free\".</p>"))

glossary_chapter()
build()
