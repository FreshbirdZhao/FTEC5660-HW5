# FTEC5660 Homework 5: A Self-Improving Analyst

An equity research desk answers questions about company annual reports in its
own **house style**. For example, it may always answer "the change in revenue"
as a percentage, or "growth over three years" as an average per year. The
house style is **not written down anywhere**. New analysts learn it by being
corrected.

In this homework your LLM analyst learns the house style the same way. You
build a **self-improving loop** (Pattern 16, Learning and Adaptation; Tutorial
11, Part 3):

```
   instructions ──► answer last quarter's questions ──► compare with the desk
        ▲                                                       │
        │ keep the new version only if it scores better         ▼
   new instructions ◄────────── an optimizer LLM reads the mistakes
```

**We grade your loop, not your instructions.** Task 1 runs your `improve()`
on a different desk (also a research desk, with the same kinds of questions)
whose house style is different. Rules you copy by hand from this desk's
answers will not help there: only a loop that really learns will.

## The data

`public_desk/` is the Harbour Equity Research desk:

| File | Questions | What it is for |
| --- | --- | --- |
| `learn.json` | 80 | last quarter's questions **with the desk's answers**: find the mistakes here |
| `check.json` | 100 | more answered questions: test a new version here before you keep it |
| `test.json` | 100 | new questions, used only at the end to print your score |

Each question is about a **real** table and its notes from a company's annual
report (from the TAT-QA dataset, see below). One item looks like this (shortened):

```json
{
  "id": "L000",
  "report": "TABLE\n | 2019 | 2018\nPackaging | 110 | 102\n...\n\nTEXT\n[1] ...",
  "question": "What was the average Packaging over 2018 and 2019?",
  "answer": 106.0
}
```

`answer` is always a number: an amount in the units of the table, or a
percentage written as a number (12.5 means 12.5%). An answer is **correct** if
it is within 0.5% of the desk's number (or within 0.01). So **do not round**:
3.0 for 3.0221 is wrong. Watch for optimizer rules like "round to one decimal".

## Setup

You need **Python 3.10 or newer** (on a Mac, the built-in `python3` may be 3.9:
install a newer Python, e.g. from python.org, and use `python3.12 -m venv .venv`).

```bash
git clone <your fork's url>
cd FTEC5660-HW5
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
echo "DEEPSEEK_API_KEY=your_key_here" > .env
python3 hw5.py --desk public_desk
```

The starter runs as it is, without learning anything. It prints the score of
`INITIAL_INSTRUCTIONS` on `test.json` and writes:

- `best_instructions.txt`: the instructions your loop kept,
- `history.csv`: one row per round of your loop,
- `results.csv`: every test question with your answer and the desk's answer.

A full run with a working loop takes about 5-15 minutes and about US$0.30-0.50
of DeepSeek credit.

## What you write

In `hw5.py`:

| Part | Must you change it? | What it is |
| --- | --- | --- |
| `improve(llm, llm_creative, learn, check, max_rounds)` | **yes** (`### YOUR CODE HERE`) | your self-improving loop; returns `(best_instructions, history)` |
| `INITIAL_INSTRUCTIONS` | optional | where the loop starts (do **not** write this desk's house style here) |
| `answer(llm, instructions, item)` | optional | how the analyst answers one question; e.g. ask for a formula and compute it with `calc()` |

`llm` (temperature 0) answers the questions. `llm_creative` (temperature 0.8)
is for your optimizer, which writes new instructions. Useful helpers, all
provided:

| Helper | What it does |
| --- | --- |
| `score(llm, instructions, items)` | answers every item, returns `(accuracy %, rows)`; each row has `id`, `question`, `report`, `model_answer`, `correct_answer`, `correct` |
| `mistake_text(row)` | one wrong row as text, ready for your optimizer prompt |
| `ask(llm, system, user)` | one model call, returns the reply text |
| `parse_json(text)`, `to_float(x)` | read the model's JSON reply / a number |
| `calc(formula)` | a safe calculator: `calc("(169.8 - 157.5) / 157.5 * 100")` |

Limits (set in `hw5.py`, the same when we grade): at most **5 rounds** and
**1,500 model calls** in `improve()`. After 1,500 calls the model returns empty
replies, so stop before that. One `score()` on `check.json` is 100 calls.

## Data source

The tables and their notes come from TAT-QA (Zhu et al., "TAT-QA: A Question
Answering Benchmark on a Hybrid of Tabular and Textual Content in Finance",
ACL 2021, <https://github.com/NExTplusplus/TAT-QA>), licence CC BY 4.0. The
questions and the desks' answers were written for this course.

## Homework 5 solution

### Task 1 and Task 2: implementation and experiment

**Public test accuracy was 100/100.** On 6 December 2026, two accepted rewrites
raised check accuracy from **56% to 91% to 100%** using 462 calls to
`deepseek-v4-flash`. On 15 December I evaluated the same final instructions
on all 100 test questions in a single run with four workers. Every question
received a numeric answer. The [final results](results.csv) come entirely
from that run. No test examples were used to revise the instructions.

```mermaid
flowchart TD
    A[Initial generic instructions] --> B[Score baseline on check]
    B --> H{Stop or insufficient budget?}
    H -->|No| C[Score current instructions on learn or reuse cached answers]
    C --> D[Sample mistakes and successes by question family]
    D --> E[Optimizer proposes complete replacement instructions]
    E --> V{Valid new instructions?}
    V -->|Yes| F[Score candidate on check]
    V -->|No| I[Keep current instructions and record rejection]
    F --> G{Strictly better?}
    G -->|Yes| J[Keep candidate and clear cached answers]
    G -->|No| I
    J --> H
    I --> H
    H -->|Yes| K[Return best instructions and history]
    K --> L[Runner evaluates test once and saves artifacts]
```

The analyst requests a formula and a numeric answer in one JSON response per
question. It evaluates the formula with `calc()` and falls back to the number
if evaluation fails. After measuring the baseline on check, the loop scores
the current instructions on learn. It uses a seeded shuffle each round to show
the optimizer up to four mistakes and two correct answers per question family.
The optimizer must infer general formulas, distinguish errors in reading the
table from errors in interpreting the question, and preserve precision. It sees
the most recent rejected proposal and its score when available, but never the
check questions. The loop accepts a proposal only if accuracy on the full
check set increases. Otherwise it reuses the current learn answers. It stops
at 100% check accuracy, five proposals, two consecutive rejections, or when
the remaining budget cannot cover a complete round.

For the supplied split sizes, the worst-case planned budget is
`100 + 5 * (80 + 1 + 100) = 1005` calls in `improve()`, followed by 100 separate
test calls. Empty, duplicate, or oversized optimizer responses are rejected
without evaluating them. Here a duplicate means an exact match to the current
instructions. History includes round zero, candidate check accuracy,
incumbent accuracy, acceptance, cumulative calls, and candidate instructions.

The strict improvement rule accepts a one-question gain on this check set; this
can overfit validation noise. A larger margin would reduce that risk but could
also reject useful small improvements. The private-desk evaluation is necessary
to establish generalization. No public-desk formula is encoded in the loop.

#### Reproduce the experiment

Use Python 3.10+ and the dependencies in `requirements.txt`, configure your own
`DEEPSEEK_API_KEY` in an ignored `.env`, and run:

```bash
python3 hw5.py --desk public_desk
```

The full run overwrites `best_instructions.txt`, `history.csv`, and `results.csv`.
The optimizer samples at temperature 0.8, so a new run may learn different
instructions. To reproduce just the four-worker test with the saved instructions,
run the following in a fresh checkout. It writes a separate CSV.

```bash
python3 - <<'PY'
from pathlib import Path
import hw5

hw5.load_env_file()
hw5.WORKERS = 4
test = hw5.load_desk(Path("public_desk"))["test"]
instructions = Path("best_instructions.txt").read_text(encoding="utf-8")
llm, _ = hw5.make_llms(5 * len(test))
accuracy, rows = hw5.score(llm, instructions, test)
hw5.write_results(rows, Path("results_replay.csv"))
print(f"Test accuracy = {accuracy:.1f}%")
PY
```

#### Recorded results

![Check accuracy per optimization round](check_scores.png)

`plot_history.py` plots [history.csv](history.csv). Both proposals were
accepted, so the two curves overlap. The baseline took 100 calls. The first
round brought the total to 281 and the second to 462, triggering early stopping.

| Public test run | Workers | Correct | Empty | Outcome |
| --- | ---: | ---: | ---: | --- |
| [6 Dec, initial](results_initial.csv) | 16 | 40/100 | 60 | HTTP 429, concurrency limit |
| [6 Dec, retry](results_402.csv) | 4 | 20/100 | 80 | HTTP 402, insufficient balance |
| [15 Dec, full retest](results.csv) | 4 | **100/100** | **0** | 100 model calls in 97.9 seconds |

Empty predictions count as incorrect. The final test covered 25 change,
20 growth, 20 share, 15 “by how much”, 10 average and 10 ratio questions.
The largest absolute difference from a reference was about 0.0000474 on
T084, well below the minimum tolerance of 0.01.

#### Learned instructions

The exact optimizer output is included in [best_instructions.txt](best_instructions.txt).
With earlier and later values denoted by A and B, the learned conventions are:

- **Change:** `100 * (B - A) / A`, a signed percentage change.
- **Growth:** `100 * ((B / A) ** (1 / n) - 1)`, compound annual growth over
  `n = later_year - earlier_year` elapsed years.
- **Share:** `100 * (later_numerator / later_denominator - earlier_numerator /
  earlier_denominator)`, a signed percentage-point difference.
- **By how much:** `B - A` for an increase, and `A - B` for a decrease, in table units.
- **Average:** the arithmetic mean of the named periods.
- **Ratio:** numerator divided by denominator, without multiplying by 100.

The clearest correction between rounds was the sign of a decrease. In check
question **C003**, basic weighted average shares fell from 20,721 to 17,424.
Round one used `B - A` for both directions, which gives −3,297. Round two
used `A - B` for a decrease, giving the desk's **3,297**. The check set has
nine such decrease questions, consistent with the nine-point gain. The history
records aggregate scores, so it cannot establish which individual answers
changed. The final instructions preserve printed signs and prohibit rounding.
All 100 check answers passed the tolerance, though the instructions leave
zero denominators and non-real compound growth undefined.

#### Test error analysis

There was no incorrect row in the completed test. An earlier failure on
**T005** illustrates a remaining limitation. The question asks for growth
in operating activities from 2017 to 2019. The first run logged HTTP 429
errors and returned a blank for T005. When a request fails after retries,
`ask()` returns an empty string. The analyst then has neither a formula nor
a numeric answer, so the scorer assigns zero.

With the same instructions, the final run returned **27.06436455734531**
against **27.0644**. The table gives 210,027 in 2017 and 339,096 in 2019,
so `100 * ((339096 / 210027) ** (1 / 2) - 1)` reproduces the prediction.
Lower concurrency reduced the load, but the analyst can still lose a
question if the service fails.

Offline checks verified formula evaluation, acceptance of an improving proposal,
rollback after regression, tie rejection, stopping after two rejections, and
handling empty training data. These checks do not establish live model accuracy.

### Task 3: Reflection

[Download the standalone Task 3 reflection (PDF)](Reflection.pdf)

I see a productive human–AI partnership as a division of responsibility: people
set the goal, choose what counts as evidence, and remain accountable for the
result; AI helps generate alternatives, implement ideas, and inspect repetitive
details. A plausible explanation is a hypothesis until it survives a check.
In this assignment, a fluent instruction rewrite can still reduce accuracy, so
measuring it and retaining a working version are essential parts of collaboration.

My first rule is to predict a few answers by hand and explain the formulas
in my own words. C003 is a useful check. A signed change of −3,297 and a
decrease of 3,297 describe the same event, yet only one answers the desk's
question. I need to decide which interpretation the evidence supports.

My second rule is to read individual failures before changing a prompt.
The initial 40% test score looked like a reason to rewrite the instructions.
Looking at the rows showed that all 60 misses were blanks. Holding the
instructions fixed and testing again made it possible to investigate service
reliability without tuning the model on the test set.

AI should expand the choices available to a person. Reversible changes, visible
evaluation records, explicit costs, and understandable stopping rules help me
remain in control of an agent. Credentials should stay outside source control,
and unavailable experiments should remain explicitly unverified. When evidence
is missing, an honest limitation is more useful than an invented result.

Building this agent encourages habits I can apply beyond programming: state an
assumption, seek counterexamples, change one approach deliberately, and accept
correction when the evidence warrants it. My responsibility is to understand
and defend the submitted work, including any AI-assisted writing or code, rather
than treating a generated answer as a substitute for learning.
