# Do published memory results still hold?

Observed 2026-12-31. **Status (2027-01-01): replication A has run once on Claude
Haiku 5.5.** Its scores are not reported here yet, because the protocol asks a
person to check 50 answers first. The maintainer has approved a second run on
Claude Sonnet 5.6. B and C are not approved.

The question, from the maintainer: if this project's pilots find no real lift,
can we re-test existing papers, such as Hindsight's, and see how they showed
value and whether it still holds?

## 1. Short answer

- **Memory beats having nothing.** Every source agrees, and so does this
  project's [pilot 1](https://github.com/TejjeT/repo-memory/pull/55).
- **"Memory beats good search" is mostly unproven.** In Hindsight's own
  published runs, most of its lead over search is on questions about time, and
  its search baseline was never given the dates of the conversations.
- **Against stronger search, the lead shrinks or disappears** in most of the
  vendor's own newer tests. One test, CL-Bench, still shows a clear lead.
- **The cheapest useful replication** gives the search baseline its dates back
  and runs both on one current model: about $10 on Claude Haiku 5.5.

## 2. How the papers showed value

| Paper | Headline | Compared with | Weak point |
|---|---|---|---|
| [Hindsight](https://arxiv.org/abs/2512.12818) (Dec 2025) | LongMemEval 39.0% to 83.6% on the same 20B model; 91.4% with Gemini 3 Pro | The whole history pasted into the prompt | No search baseline. Rival scores were copied from other reports and graded by a different judge. The retrieval budget is left as `<add>` in the text |
| [Mem0](https://arxiv.org/abs/2504.19413) (Apr 2025) | 26% relative gain over OpenAI's memory on LoCoMo | Six kinds of baseline, including search and the full conversation | Its own table has the full conversation ahead: 72.9% against 66.9% (68.4% for the graph version). The gain is in speed and tokens |
| [Zep](https://arxiv.org/abs/2501.13956) (Jan 2025) | LongMemEval 60.2% to 71.2% on GPT-4o | The whole history pasted into the prompt | No search baseline |

These are chat-history question sets. None tests company rules or code.

Hindsight's README says "research collaborators" at Virginia Tech and The
Washington Post independently reproduced its LongMemEval results. We found no
separately published method or score from them.

## 3. Do the claims hold up?

### What Hindsight's own published answers show

The vendor publishes every answer in its
[Agent Memory Benchmark](https://github.com/vectorize-io/agent-memory-benchmark).
We re-analysed commit `f98e7c5` with [`reanalyse.py`](reanalyse.py). The
reported scores add up. All LongMemEval and LoCoMo rows use Gemini 3.1 Pro to
answer and Gemini 2.5 Flash-Lite to judge.

| Test | Hindsight | Search | Difference (95% interval) |
|---|---|---|---|
| LongMemEval, all 500 | 94.6% | 74.0% | +20.6 (16.9 to 24.3) |
| - time questions (133) | 97.0% | 45.1% | +51.9 (43.4 to 60.4) |
| - all others (367) | 93.7% | 84.5% | +9.3 (5.9 to 12.6) |
| LoCoMo, all 1,540 | 92.0% | 79.1% | +12.9 (10.8 to 15.0) |
| - time questions (321) | 93.5% | 38.3% | +55.1 (49.4 to 60.8) |
| - all others (1,219) | 91.6% | 89.8% | +1.8 (0.1 to 3.5) |

**Documented.** The search baseline stores only the conversation text. None of
the 23,867 LongMemEval sessions carries its own date in that text, and the date
field is dropped. Hindsight receives it. The answer prompt then tells the model
to "carefully review the memories date". In 44 of the 73 time questions that
search got wrong, the answer says a date is missing (counted by text pattern).
LongMemEval's [own code](https://github.com/xiaowu0162/LongMemEval/blob/main/src/generation/run_generation.py)
does pass the session date with each result. Hindsight also got about twice the
context: 43,600 tokens against 23,200.

**Interpretation.** The headline gap mixes better memory with a missing field.
How much would remain with dates is unknown until it is run. A lead of 9 points
on LongMemEval's other questions remains, at twice the context.

**Search is not obviously the weak link.** Plain keyword search with no model
reaches every evidence session for 84% of answerable LongMemEval questions
within 5,000 tokens, and 96% within 23,200. Reaching a session is not the same
as answering from it.

### Against stronger search, in the vendor's newer tests

All use Claude Haiku 5.5. The rival is a raw log that the agent can search.

| Test | Hindsight | Raw log | Reading |
|---|---|---|---|
| DolphinBench, 600 | 71.3% | 70.3% | Tie (-2.7 to +4.7) |
| TriageBench, 500 | 91.8% | 92.0% | Tie (-2.7 to +2.3) |
| TriageBench, 1,000, no pause between tickets | 88.6% | 92.0% | Raw log ahead (1.2 to 5.6) |
| CL-Bench, 5 runs of 40 | 60.0% | 45.5% | Hindsight ahead |

Questions within a run share a history, so these intervals are too narrow. In
CL-Bench the database changes midway and old notes become wrong. That is
the case where consolidating memory should help, and it is close to this
project's own interest in replaced rules.

### The coding result, which is closest to this project

`sdebench` reports corrections per task falling from 0.85 to 0.36 with Claude
Code. Success does not move: 60 or 61 of 61 tasks are solved either way. The
gain sits where the deciding fact is in a past chat that the no-memory agent
**cannot see** (1.42 to 0.53). Where both can reach the fact in git history,
the figures are 0.20 and 0.10. So it mainly measures access to information.

No search arm is published. When we used the bug report as a keyword query, the
deciding chat came first of about 241 documents in all 27 `conversation` tasks. In 5
of 6 amended tasks, both the old and new chat were the top two. This matches
pilot 1: 0 of 18 with code only, 16 of 18 with any form of the records.

### What other researchers found

| Study | Finding | Limit |
|---|---|---|
| [MemDelta](https://arxiv.org/abs/2606.29914) | Mem0 beats search by 11 points with one embedding model and loses by 1.2 with another | One author; 88 questions for that comparison |
| [ReFind](https://arxiv.org/abs/2608.12888) | An agent searching raw chat reached 93.2% on LongMemEval, above every memory system it lists | 50 questions; proposes its own method; Hindsight not included |
| [Is Grep All You Need?](https://arxiv.org/abs/2605.15184) | The same model scored 93.1% or 76.7% depending on the agent around it | 116 questions |
| [VibeMemBench](https://arxiv.org/abs/2609.23570) | On real coding tasks, 11 of 12 memory-system pairings do not beat no memory | Hindsight not included |
| [LongMemEval-V2](https://arxiv.org/abs/2605.12493) | A plain coding agent over files scored 69.9%, search with notes 51.0%, a structured file layout 74.9% | Different models drive the search and agent arms |
| [LoCoMo audit](https://penfieldlabs.substack.com/p/we-audited-locomo-64-of-the-answer) | 6.4% of the answer key is wrong; the judge accepted 63% of deliberately wrong answers | By a memory vendor; read as a search summary only |

Hindsight's makers say much the same of the older sets: on most LongMemEval and
LoCoMo cases, pasting everything into a modern model "scores competitively"
([benchmark README](https://github.com/vectorize-io/agent-memory-benchmark)).
We found no published full-history score for the newest models.

## 4. Proposed replications

Costs are API list prices
([Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing),
2026-12-31). Through a signed-in Claude Code they count against plan limits.

### A. LongMemEval with a fair search baseline (recommended first)

Hindsight does not need to be installed, because the text it retrieved is
published. Each of the 500 questions is answered four times by one model:

| Arm | Context given to the model |
|---|---|
| 1. Hindsight | As published (43,600 tokens) |
| 2. Search, as published | No dates (23,200 tokens) |
| 3. Search, dates restored | The same passages as arm 2, each with its session date |
| 4. Search, dated, equal budget | Keyword search filled to 43,600 tokens |

Arm 3 minus arm 2 is the effect of the missing field. Arm 1 minus arm 4 is what
memory adds over fair search. Arm 3 can be built: 24,947 of the 25,000 passages
match exactly one dated session.

- **Size:** 2,000 answers and 2,000 short judgements. On Claude Haiku 5.5 about
  87M input tokens, or roughly $10. That allows 30% more tokens for Claude's
  tokenizer and 1,000 output tokens per answer, which is a guess. The same on
  Claude Sonnet 5.6 would be about $200.
- **Rule set in advance:** memory adds value here if the arm 1 minus arm 4
  interval is above zero and the difference is at least 5 points. If the
  interval's upper end is below 5, the claim does not hold for this model.
  Anything else is inconclusive.
- **Judge:** the same model for every arm, not told which arm it is grading. A
  person checks 50 disagreements before any result is reported.
- **Limits:** the published paper used other models. This tests whether the claim
  holds today, not whether the 2025 number was right. The vendor's run showed the
  model a JSON version of the retrieved data that was not kept; arms 1 and 2 use
  the published text version, so they may differ slightly from the vendor's run.
- **How it runs:** [`replicate.py`](replicate.py) uses the benchmark's own answer
  and grading prompts. All four arms of a question run together, so stopping at
  the budget leaves a balanced sample.

```bash
git clone --filter=blob:none --no-checkout https://github.com/vectorize-io/agent-memory-benchmark AMB
git -C AMB sparse-checkout set data/longmemeval outputs/longmemeval src/memory_bench/dataset
git -C AMB checkout f98e7c5a78f61a1f63fbfde71189f4d21dfcfbf2
python replicate.py prepare OUT AMB
python replicate.py run OUT /path/to/claude --stop-usd 15 --questions 1   # check
python replicate.py run OUT /path/to/claude --stop-usd 15
python replicate.py score OUT
```

#### Second run, on Claude Sonnet 5.6

Written 2027-01-01, before any Sonnet call and **after** the provisional Haiku
scores were seen. It asks whether the Haiku result depends on the model.

- All 500 questions, with arms 1 and 4 only, because those decide the rule above.
  The rule, prompts, question order and effort are unchanged.
- Sonnet answers and grades. The output cap is 8,192 tokens instead of 4,096, so
  that longer thinking is not cut off.
- It stops at $160 at list price. The estimate is about $146: 134,000 input
  tokens per question, measured in the Haiku run, plus output and grading.
- It will span several plan windows. Finished answers are kept between them, and
  scores are not looked at until the run ends.
- The Haiku batch must be scored with the code it was prepared with
  (commit `7254fe8`).

```bash
python replicate.py prepare OUT AMB --model claude-sonnet-5-6 --arms hindsight search-dated-equal
python replicate.py run OUT /path/to/claude --stop-usd 160
```

### B. The coding benchmark with a search arm

Add a keyword-search arm to `sdebench`'s 33 chat-dependent tasks. The harness
already accepts one. It needs Docker, which the project's cloud machine cannot
run. Three runs of that arm on Claude Code are about $45 to $60, at the published
$0.45 to $0.57 per task. A Hindsight arm on the same day adds a server, a model
key and a similar amount. This is closer to the enterprise question than A.

### C. CL-Bench, the strongest result in Hindsight's favour

Repeat Hindsight against a raw log when facts change midway. The published
agent cost is under one cent per question, but it needs the Hindsight server
and its own model calls, which we have not costed.

### Order

A first, because it is cheap and settles the largest doubt. Then B if A or the
second company-memory pilot leaves the question open. C matters most if changed
rules turn out to be where memory helps. None of these can show value for a
real enterprise; that still needs a field test.

## 5. Not verified

- Hindsight was not installed or run. The vendor's published answers were taken
  as given, and the judge's marks were not checked by hand.
- The vendor's older `bm25` and `qdrant` LongMemEval runs are on a host this
  environment blocks, so they were not read.
- Papers were read in the sections used here, not in full.
