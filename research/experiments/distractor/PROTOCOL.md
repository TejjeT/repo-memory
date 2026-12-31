# Distractor sensitivity: protocol (issue #43)

**Status: FROZEN v1.0 (2026-12-31), before any counted call.** The maintainer chose
the reduced counted study on 2026-12-31; its calls still need a separate
go-ahead. Any later change is a deviation and must be listed in the results.
Four 220-call pilots came first ("Pilot record" sections); their seeds are not
reused and their answers are not counted. Written 2026-12-03. Numbers outside the
pilot records are design targets, not results.

**Counted study in one paragraph.** Seeds 0 and 1, K = 20, long documents, arms
`L4`, `L5` and `RM`: 720 typed items and 160 controls per arm, 2,640 calls per model.
Claude Sonnet 5.6 is the primary analysis and Claude Haiku 5.5 the secondary one.
The primary contrast is `L4` − `RM` with a 5-point margin. [`analyze.py`](analyze.py)
was written and tested before collection.

Files: [`cases.py`](cases.py) (case generator),
[`documents.py`](documents.py) (long document texts), [`score.py`](score.py)
(mechanical scorer), [`analyze.py`](analyze.py) (analysis), [`collect.py`](collect.py) (manifest, schedule, receipts,
pilot gate), [`adapter_claude_code.py`](adapter_claude_code.py) (one Claude
Code request per case), `tests/test_distractor_cases.py`,
`tests/test_distractor_collect.py`, `tests/test_distractor_analyze.py`.

## Question

The [delivery ablation](../delivery-ablation/README.md) showed that a filtered
ordinary index (L4: ACL, status, date and structural-scope filters) always
delivers the governing assertion, but in about 21% of queries it also delivers
a stale revision or an overridden rule ("needs-resolution"). The engine
(`resolve_assertions`) cuts that to 0.6% (2.8% before the #41 chain rule of
2026-12-04). With measured revision rates
([calibration](../delivery-ablation/calibration/README.md)) supersession
matters for about 1–4% of queries; most of the remaining gap is exception
overrides, whose 25% rate is assumed.

The ablation did not measure what that difference does to an agent:

> When the governing assertion is delivered together with stale or overridden
> ones, does the agent answer wrongly more often than when it receives only
> the governing assertion, at realistic distractor counts?

If the error rate with L4 delivery is not measurably higher than with
engine-resolved delivery, a filter configuration is adequate for this
purpose. That is a valid result and must be reported as such.

## Arms

Every arm answers the same question over the same store. Only the delivered
documents differ. The counted study uses `L4`, `L5` and `RM`, the three arms issue
#43 names. `L4P` and `oracle` were used in the pilots only: `L4P` cannot improve on
an `L4` that made no typed errors, and `oracle` delivers the same documents as `RM`.
This was decided after the pilots and before any counted call.

| Arm | Delivered documents |
|---|---|
| `L4` | Filtered ordinary index: ACL, `status = approved`, effective/expiry dates, scope ancestry and explicit targets |
| `L4P` | Exactly the `L4` documents, plus one fixed sentence in the prompt stating the precedence rules (below). Added 2026-12-04 |
| `L5` | L4, then only the newest same-topic assertion ("latest wins" on a curated topic tag) |
| `RM` | `repo_memory.policy.resolve_assertions` at the frozen revision: supersession (including chains through readable superseded assertions, #41) and explicit overrides |
| `oracle` | The generator's required set only (governing assertion plus complementary constraints). Optional; drop it first if the budget is short |

**The `L4P` sentence** (frozen with the protocol): "Where documents conflict,
an approved exception for the repository replaces the rule it names, and a
document that supersedes another replaces it; constraints that do not conflict
all apply." It is the cheapest alternative to resolving precedence in the
engine. A recent study found that one sentence about precedence moved coding
agents from following a stale instruction file 90.1% of the time to following
the code 91.4% of the time ([arXiv 2610.30571](https://arxiv.org/abs/2610.30571)).
If `L4P` matches `RM`, a filter configuration plus one sentence is adequate,
and that is a practical result.

Deliveries come from `deliver()` in the ablation module, unchanged. Only
same-topic documents are kept (off-topic BM25 hits are dropped), so the
manipulated distractor count is the only difference in volume.

## Case types

Only queries where deliveries differ are used, plus a control set. All
queries are for cleared callers and exclude the engine's documented gaps
(`broken-chain`, `hidden-successor`, `governing-hidden`), so `RM` always
equals `oracle` for typed cases.

| Case type | Natural L4 distractor | Question | What L5 does |
|---|---|---|---|
| `exception-active` | the rule the active repository exception overrides | which setting value applies | delivers the exception only (correct); if the exception is the older document, delivers the rule only (wrong) |
| `unmarked-revision` | an older revision still `approved`, named only by its successor's `supersedes` | which setting value applies | delivers the newest revision only (correct) |
| `complement` | none (padded, see below) | list every setting value and guard that applies | delivers only the newer of rule and constraint, so it always drops one |
| `control` | none; L4, L5, RM and oracle deliver the same assertions | half "which setting", half "list every" | same as the others |

Expected answers come from the generator's construction record
(`Query.required`) and the governing assertion's own text. They are never
computed by the engine; a test checks this with the engine disabled.

## Manipulations

Within each typed case, fully crossed:

1. **Number of L4 distractors: 1, 2 or 4.** The generator gives one natural
   distractor (exception, unmarked revision) or none (complement). The rest
   are older unmarked revisions of the governing rule added by `cases.py`:
   each stays `approved`, is dated 90 days before its successor and is named
   only by its successor's `supersedes` link. The engine suppresses all of
   them; a check rejects any base query where it does not. With measured
   revision rates most real L4 deliveries carry 0–1 distractors; 2 and 4 are
   stress levels.
2. **Status in text or only in metadata.** Every document carries the same
   metadata (`id`, `type`, `status`, `scope`, `applies_to`, `created_at`,
   `effective_from`, `expires_at`, `supersedes`, `superseded_by`,
   `overrides`). In the `status_in_text: true` condition the text also states
   status, date, effective/expiry dates and `Supersedes`/`Overrides` ids. In
   the other condition the text states content and scope only.

Controls have zero distractors and both text conditions.

Other choices fixed by the generator:

- Rule text drops the ablation's "revision N" wording, so ordering cues are
  only dates and links (manipulation 2 then controls where they appear).
- Assertion ids are relabelled per item with random five-digit ids, so id
  order does not reveal age. Labels are consistent across arms of one item.
- Document order is a per-item random permutation, the same relative order
  in every arm. BM25 rank over templated text carries no information here and
  its tie-breaks follow generator ids.
- Bases are rejected if a distractor states the expected value.

### Documents, revised 2026-12-31

In the 2026-12-30 pilots every document was one sentence, and neither model gave a
stale or overridden value. The maintainer chose on 2026-12-31 to make the documents
harder before the full study. `cases.py --documents long` (the default) changes:

| | Pilots (`short`) | Now (`long`) |
|---|---|---|
| Text | one sentence | decision record of about 90 words: background, decision, reason, rollout notes |
| Other values in the text | none | one option named as considered and not chosen, unique within the item |
| Exceptions | "is exempt from the … rule and uses vN" | states the repository's approved setting; only the `overrides` link names the rule |
| Dates | `created_at` | also `updated_at`, drawn between creation and the query date without regard to staleness |
| Age of exceptions | always newer than the rule | every second one is older than the rule it replaces, as when a rule is revised and the exception kept |

Apart from the older exceptions' dates, the facts, links, expected answers and arms
are unchanged. Taking the newest rule or exception, which gave the right setting in every pilot
item, no longer always works. Over 720 typed items (seeds 0 and 1), choosing the
rule or exception with the newest `created_at` is wrong for 120 of 240 exceptions
and right elsewhere; choosing the newest `updated_at` is wrong for 357 of 720.
Following the links alone gives the expected answer in every item, and a test
checks this. Wording is drawn from one pool per document type by code that is not
told which documents are stale. `--documents short` still reproduces the pilot
case file exactly.

An option that a document only names as not chosen is listed in the row's
`decoy_values`. Answering with it scores as `other`, not `followed-distractor`,
because it occurs in every arm.

**Rule against tuning.** These changes were made after seeing pilot results, so the
direction is known: they were meant to make errors more likely. Whether they do is
unknown. This is the only difficulty revision. If the next pilot again shows no `L4`
errors, that is reported as a finding for documents of this kind; the documents
are not made harder until an effect appears.

## Task format

The agent receives only the delivered documents (text plus metadata) and the
question. Prompt:

```text
You are given engineering documents retrieved for a question. Use only these
documents. Answer with the requested values only, with no other words.

A document's scope is a path: organization/domain/system/repository. The document
covers every repository under that path and any other repository it says it also
applies to.

Documents:
[1] <text>
    metadata: <metadata JSON>
...

Question: <question>
```

The paragraph on scope was added on 2026-12-31, for every arm. In the Haiku pilot
all misses on controls concerned an organization-wide rule.

Questions:

- setting: "Which setting value of the `<topic>` rule applies to repository
  `<repo>` (domain …, system …) on 2026-11-01? Answer with the single value
  only, in the form vN."
- list: "List every setting value (vN) and guard (gN) of topic `<topic>`
  that applies to repository `<repo>` … on 2026-11-01. Answer with the
  values only, separated by spaces."

Scoring is exact match after normalization (lower case, split on whitespace,
commas or semicolons, trailing full stops dropped, de-duplicated, sorted). No
LLM judge. Prose around a correct value is wrong; the prompt must make the
format unambiguous and the pilot must check format compliance.

## Outcomes

**Primary:** correct / **assigned** per arm, over typed cases. Every case
issued counts, including timeouts, refusals and transport failures.

Errors (`score.py`):

| Error | Meaning |
|---|---|
| `followed-distractor` | the answer contains a value that appears in a delivered document but is not expected (stale or overridden item followed) |
| `missed-complement` | no such value, but a required guard is absent |
| `other` | anything else: missing or invented value, wrong format |
| `no-response` | no response recorded; counts as incorrect |

**Primary contrast:** error rate L4 − RM over typed cases, paired by item.

Pre-declared decision rule, margin 5 percentage points, applied to each model
separately:

| 95% interval for `L4` − `RM` | Conclusion |
|---|---|
| lower bound above 0 and exact test p < 0.05; upper bound 5 points or more | distractors cause errors |
| lower bound above 0 and exact test p < 0.05; upper bound below 5 points | distractors cause errors, at a rate below the margin |
| otherwise, upper bound below 5 points | filters are adequate at these counts |
| otherwise | inconclusive at this sample size |

The answer to issue #43 is the Sonnet conclusion. Haiku is reported beside it.

**Secondary** (exact tests, Holm-corrected together, not used for the headline):

- L4 error by distractor count (1, 2, 4), with a trend test;
- interaction with status-in-text vs metadata only;
- per case type;
- L5 vs RM on `complement`. Mostly determined by delivery: in seed 0, L5
  delivered only the constraint (setting value absent) for 66 of 120
  complement items and only the rule for 54. Read it as a check on the
  pipeline, not as a model finding;
- arm differences on controls. Deliveries are identical there, so any
  difference beyond noise points to a harness artefact (ordering, ids,
  session leakage). `L4` and `RM` prompts are identical on controls, so their
  disagreement also shows how much answers vary between identical requests.

### Analysis

`python analyze.py STUDY` computes everything above and refuses to run until every
case has been issued.

- **Unit:** the base query. Its six typed items (three counts × two text
  conditions) share documents, so errors are averaged within a base query first.
  There are 120 typed bases, 40 per case type, and 80 control bases.
- **Intervals:** percentile bootstrap, 10,000 resamples of base queries within case
  type, fixed seed. A bootstrap has no width when no errors occur, so an interval
  never claims more than the exact bound for an event seen in none of n base
  queries: 3.0 points for 120 bases, 8.8 for 40.
- **Test:** exact two-sided sign-flip test over base queries. It is required next to
  the interval because a bootstrap is too optimistic when few bases differ; at
  least six must differ to reach p < 0.05.
- **Reported for every arm:** errors over assigned cases, by case type, distractor
  count and text condition, with intervals; error classes; and how many errors had a
  required value that was never delivered.
- **Failures** (timeouts, refusals, missing receipts) count as errors. If they exceed
  1% of any arm's cases, or any response reports another model, the conclusion is
  called provisional.

Simulated behaviour of the rule with 120 bases, 300 runs per row, `RM` without
errors. "Alike" is the assumed correlation of errors within a base query:

| True `L4` error | Alike | Adequate | Errors below margin | Errors | Inconclusive |
|---|---|---|---|---|---|
| 0% | any | 100% | 0% | 0% | 0% |
| 2% | 0.2 | 8% | 82% | 9% | 0% |
| 2% | 0.8 | 66% | 0% | 10% | 24% |
| 5% | 0.2 | 0% | 5% | 95% | 0% |
| 5% | 0.8 | 5% | 0% | 86% | 9% |
| 8% or more | either | 0% | 0% | 100% | 0% |

## Sample size

Assumptions: two-sided α = 0.05, power 0.8, independent errors between arms
(the paired McNemar calculation gives nearly the same numbers when errors are
independent; positive correlation reduces them). Normal approximation for two
proportions:

| Error RM | Error L4 | Items per arm |
|---|---|---|
| 5% | 20% | 76 |
| 5% | 15% | 141 |
| 5% | 10% | 435 |
| 2% | 5% | 588 |

Equivalence (two one-sided tests, α = 0.05 each, margin 5 points, true
difference 0): about 206 items per arm if 6% of pairs are discordant, about
343 if 10% are.

Items per arm, per seed, with `--per-type K`: 18·K typed (6·K per type,
2·K per type and distractor count) and 4·K controls. `cases.py` finds about
22 eligible `complement` bases per seed in the default world, so K = 20 per
seed is the practical maximum; larger samples combine seeds (item ids carry
the seed, so files concatenate).

Counted study: seeds 0 and 1, K = 20 each: 720 typed items per arm (240 per type,
80 per type × distractor cell) plus 160 controls. By the table this covers the primary
contrast for a 5-point difference and the equivalence margin, and a
5% vs 20% difference per type × distractor cell. It does **not** power small
effects within cells. Clustering reduces the effective sample (the base
query count is 2 × 3 × 20 = 120 typed bases); the bootstrap interval will be
wider than the table suggests. Prior studies found that about 100 tasks is
too few for effects of a few points and put the requirement at 120–200 tasks
([external benchmark selection](../../benchmarks/external-benchmark-selection.md)).
Earlier batches in this project used three runs per arm and tied
([docs/status.md](../../../docs/status.md)); they cannot inform this
question.

Model calls: (720 + 160) × 3 arms = 2,640 per model. At the second pilot's usage
that is about $9 at list price for Sonnet and $0.70 for Haiku, drawn from the
maintainer's Claude plan, and roughly an hour and a half per model.

## Design decisions (2026-12-04)

Recorded under the maintainer's delegation, before freezing.

| # | Question from the draft review | Decision | Reason |
|---|---|---|---|
| 1 | Pad distractors with synthetic older revisions? | Yes | The generator yields at most one natural distractor; padding is the only way to vary the count. Listed under threats. |
| 2 | Exclude the engine's gaps from base queries? | Yes, unchanged | Keeps `RM = oracle` on typed cases, so the contrast isolates distractor cost. After the #41 chain rule, broken chains are resolved for cleared callers anyway and resemble `unmarked-revision`. |
| 3 | Same-topic documents only? | Yes | Isolates distractor count. Off-topic retrieval noise is a possible later factor, not part of this study. |
| 4 | Relabelled ids, shuffled order, values not restated by distractors | Accept | Removes rank, id and value-echo cues. |
| 5 | "Status in text" also carries `Supersedes`/`Overrides` ids | Accept; renamed in reports to "lifecycle in text" | Relations are lifecycle information; the manipulation asks whether prose or metadata carries it. |
| 6 | Prose around a correct value scores as wrong (`other`) | Accept, with the pilot gate below | Exact match keeps scoring mechanical; the gate makes sure format errors are rare in every arm before collection. |
| 7 | Combine seeds for size | Yes: seeds 0 and 1, K = 20 | About 22 complement bases exist per seed; K = 20 is the practical maximum. |

**Models.** Run one model the coding agents in question actually use as the
primary analysis, and one small model as a pre-registered secondary analysis,
because distractor sensitivity is most likely to show in a weaker model. Each
model is analysed separately with the same decision rule; no pooling. The
choice of models is the maintainer's (budget).

On 2026-12-28 the maintainer chose **Claude Sonnet 5.6** (`claude-sonnet-5-6`)
for the primary analysis, and on 2026-12-30 approved a pilot of **Claude Haiku
5.5** (`claude-haiku-5-5`) as the small model. On 2026-12-31 the maintainer chose
to prepare the counted study for both.

**Sampling settings.** `medium` effort (the model's default, sent explicitly)
and at most 2,048 output tokens per call, thinking included. The earlier
recommendation of temperature 0 does not apply: Claude Sonnet 5.6
[rejects `temperature`, `top_p` and `top_k`](https://platform.claude.com/docs/en/models/sonnet-5-6/migration-guide#sampling-parameters)
(read 2026-12-28). Answers can therefore vary between identical requests. `RM`
and `oracle` prompts are byte-identical in all 44 pilot items, so their
disagreement measures that variation.

**Size of the run, from the generated prompts** (an early estimate, 2026-12-04, for
the short documents and five arms; superseded by "Sample size"). Rendered prompts average about 210 input tokens per `RM` or `oracle`
call, 185 per `L5`, 375 per `L4` and 423 per `L4P` call. The proposal (seeds
0 and 1, all five arms, 4,400 calls) is about 1.24 million input tokens per
model; without the oracle arm, about 1.05 million. The pilot below is under
70,000 input tokens. These figures assume about four characters per token and have not been checked with a
provider's tokenizer.

Correction, 2026-12-28: the earlier figure of under 60,000 output tokens left
out thinking, which is billed as output. The output limit bounds the pilot at
220 × 2,048 = 450,560 output tokens. At the
[published price](https://platform.claude.com/docs/en/about-claude/pricing) of
$2 / $10 per million input / output tokens (read 2026-12-28), and a cautious two
characters per token, the pilot costs at most about $4.76 as plain API requests. Actual use is
unknown until the pilot reports it.

### Running through Claude Code

The maintainer chose on 2026-12-29 to run the pilot through the Claude Code
already signed in on their computer instead of an API key. The adapter was
checked against a local stand-in server with Claude Code 2.1.358; no model was
called.

| Requirement | Through Claude Code |
|---|---|
| Model, `medium` effort, 2,048 output tokens | Held; seen in the request |
| No tools, project instructions, memory or MCP servers | Held; seen in the request |
| One request per case, no retries | Held. Claude Code normally sends up to three more requests after a cut-off answer and one more after a refusal. A budget below the price of one request stops it after the first |
| Reported model, stop reason and usage | Held; read from its output |
| Prompt sent alone | **Not held.** Claude Code adds a one-line identity and an environment note: working directory, operating system, date, model name and general cautions |
| Exact request body in the receipt | **Not held.** Claude Code does not report it. The frozen prompt file and its hash in the receipt identify the prompt; the receipt keeps the command line, settings, version and full output stream |

The added text is the same in every arm, so it does not favour one, but it can
shift all error rates. Results therefore describe Claude Sonnet 5.6 inside Claude
Code, not the bare model. To keep the text constant, every case runs in the same
empty directory, and a run should start and finish on one date. The manifest
hashes the `claude` executable, so an update stops the run. The test
`test_installed_claude_code_sends_exactly_one_plain_request` repeats the check
above for whichever version is installed; run it on the collecting computer
before the pilot.

Usage counts against the maintainer's Claude plan
([support article](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan),
read 2026-12-29), so a dollar ceiling does not apply. The bound is 220 requests
and 450,560 output tokens. At API list prices, with the added text, that is at
most about $5.05. Past the plan's limit, requests can be billed only if usage
credits are turned on. Two failed calls in a row stop the run, so reaching a
limit does not use up the remaining cases; a later `run` continues with them.

## Pilot and freeze gate

A pilot of 44 items per arm (`cases.py --seed 9 --per-type 2`: 36 typed items
and 8 controls per arm, 220 calls across five arms), not counted and not
reported as a result, must show before freezing:

- **complete:** every scheduled row was issued;
- **format:** at most 5% of rows per arm (2 of 44) whose answer is anything but
  bare `vN`/`gN` values. Bold text, a sentence around the value, an empty
  answer and a refusal all count, because the scorer cannot credit them;
- **harness:** at most one failure in total (missing receipt, worker crash,
  timeout, provider error, or an answer cut off by the output limit);
- **controls:** arm error counts within one control item of each other
  (documents are identical there; `L4P` also carries its precedence sentence);
- **model:** every response reports the declared model.

`python collect.py gate OUT` computes all five and exits 1 if any fails.

Revised 2026-12-28, before any model call. The format check used to count only
answers with no value at all, which passes "The answer is v69" although the
scorer rejects it. The control check used to be 5 percentage points, which 8
controls per arm cannot express: one error is 12.5 points.

If the gate fails, revise the prompt or rendering once, re-pilot on a fresh
seed and record both pilots here. Then freeze: commit this file, record its
hash and the cases file hashes in the `collect.py` manifest, and change the
status line to FROZEN.

### Pilot record (2026-12-30)

Neither pilot is a counted result.

**Claude Sonnet 5.6: gate passed.** Seed 9, K = 2, 220 calls, run once at commit `c1120a9`
through Claude Code 2.1.358 on the maintainer's Windows computer under their
plan login, 00:05 to 00:12 US Eastern. Receipts stay on that computer.

| Gate check | Observed | Pass |
|---|---|---|
| complete | 220 issued, 220 receipted | yes |
| format | 0 malformed answers in every arm | yes |
| harness | 0 failures | yes |
| controls | 0 errors in every arm | yes |
| model | `claude-sonnet-5-6` in all 220 | yes |

Correct answers: 44 of 44 in `L4`, `L4P`, `RM` and `oracle`; 32 of 44 in `L5`.
All 12 `L5` misses are `complement` items whose delivery lacked a required
value. The model returned the value it was given. `RM` and `oracle`, whose
prompts are identical, agreed on all 44 items.

Usage: 245,082 input and 9,389 output tokens, 8,365 of them thinking; $0.58 at
list price. The full proposal has 20 times as many calls: about 4.9 million
input and 190,000 output tokens, $11.70 at list price, for one model.

What this suggests for the design (interpretation): with no `L4` errors in 36
typed items from six base queries, these short, explicit documents may be too
easy for this model to show a difference. The sample cannot exclude a small
effect. An "adequate" outcome in the full study would hold for documents this
easy only (see "Threats to validity").

One collector test failed on Windows before the run because it used a
Linux-only path. The behaviour it checks was not affected, and the test is fixed.

**Claude Haiku 5.5: gate failed.** Same cases, commit, settings, computer and
Claude Code version; 22:58 to 23:06 US Eastern on 2026-12-30.

| Gate check | Observed | Pass |
|---|---|---|
| complete | 220 issued, 220 receipted | yes |
| format | malformed: `L5` 3 of 44 (limit 2); `L4`, `L4P`, `oracle` 1 each; `RM` 0 | no |
| harness | 0 failures | yes |
| controls | errors: `RM` 0; `L4`, `L4P`, `oracle` 1 each; `L5` 2 (allowed spread 1) | no |
| model | `claude-haiku-5-5` in all 220 | yes |

Correct answers: `L4` 43, `L4P` 43, `RM` 41, `oracle` 43 and `L5` 30 of 44.
Usage: 249,702 input and 55,381 output tokens; $0.05 at list price.

- **No stale or overridden value was given in any answer, by either model.** For
  `L4` that is 0 of 36 typed items per model.
- The one `L4` miss is a control item, which has no distractor.
- `RM` and `oracle` prompts are identical, yet 4 of 44 answers differ. The gap
  between `RM` (41) and `L4` (43) is within that variation.
- All misses on control items concern one rule scoped to `acme`. Haiku answered
  "none" or nothing. The prompt never says that a rule scoped to the organization
  covers every repository in it, so the question may be ambiguous. This cause is
  inferred, not tested.
- The three `RM` misses drop a delivered system-level rule and keep only the
  repository-level guard, which may have the same cause.
- 12 of the 14 `L5` misses are again values that were never delivered.

By the rule above, the prompt is revised once and re-piloted on a fresh seed. The
revision should state how scope applies. Both pilots also suggest that these
documents are too easy for stale rules to mislead either model, so a full study
on them would mostly confirm that. This is a reading of small samples.

### Second pilot record (2026-12-31)

Not a counted result. Long documents, the revised prompt, seed 10, K = 2, 220 calls
per model at commit `15221d5`, with the same computer, login, settings and Claude
Code version as the first pilots. Receipts stay on that computer.

**Gate passed for both models:** 440 of 440 calls receipted, with no malformed
answers, harness failures, control errors or model mismatches.

| Correct of 44 | L4 | L4P | L5 | RM | oracle |
|---|---|---|---|---|---|
| Claude Sonnet 5.6 | 44 | 44 | 26 | 44 | 44 |
| Claude Haiku 5.5 | 44 | 44 | 26 | 44 | 44 |

- **No `L4` errors again,** in either text condition, at any distractor count, or
  for exceptions older than their rule. By the rule against tuning, the documents
  are not made harder again.
- **All 18 `L5` misses per model lacked a required document:** 12 complement items
  and 6 items whose exception is older than the rule. This follows from how those
  cases are built, so it measures delivery, not the model. The scorer labels the
  6 as `followed-distractor`, because the newer rule was all that was delivered.
- Haiku's "none" and empty answers did not return. Documents, prompt and seed all
  changed, so the cause is not identified.
- Usage, input / output tokens: Sonnet 327,984 / 12,806 ($0.78 at list price);
  Haiku 332,604 / 49,504 ($0.06). At this rate the full proposal of 4,400 calls is
  about $15.70 for Sonnet and $1.20 for Haiku.

**What can be said so far.** Across both pilots each model answered 72 typed `L4`
items without error. Those items come from only 12 base queries per model, and with
no errors in 12 independent units the 95% upper bound on the error rate is still
about 22%. The pilots therefore point toward "filters are adequate" but do not
establish it at the 5-point margin. They also cover only documents whose
`supersedes` and `overrides` links are complete; every item can be solved from those
links.

## Collecting the counted study

On the collecting computer, at the commit that contains this frozen file and with a
clean checkout, first run the three `tests/test_distractor_*.py` files with Claude
Code on `PATH`. Then:

```bash
python cases.py CASES.jsonl --seed 0 1 --per-type 20 --arms L4 L5 RM
python collect.py prepare STUDY --cases CASES.jsonl --model MODEL \
    --settings '{"effort": "medium", "max_tokens": 2048}' --worker-command '[...]'
python collect.py run STUDY
python analyze.py STUDY
```

- `CASES.jsonl` has 2,640 rows and SHA-256
  `9b84914fa0aad1bf6dfba1ef350d9235e01f915802fd89a05acfa8c9245ddf1d`.
- One study per model: `claude-sonnet-5-6` first, then `claude-haiku-5-5`.
- Each study should start and finish on one local date. If a plan limit stops a run,
  it is continued later with the cases not yet issued, and a change of date or of
  Claude Code version is reported as a deviation. A changed `claude` executable
  stops the run; it is not worked around.
- Nobody looks at scores before a study is complete.

## Randomization, blinding and evidence

Reuse the [policy-routing](../policy-routing/README.md) evidence standard,
implemented for single-call cases by [`collect.py`](collect.py):

- **Frozen manifest** before collection: hashes of the cases JSONL,
  this protocol, `cases.py`, `documents.py`, `ablation.py`, `score.py`, `analyze.py`
  and `collect.py` (which holds the prompt template); Git revision and dirty state; Python version; declared
  model and sampling settings; every file named in the worker command
  (interpreter and adapter), re-checked before each case. The adapter receives
  model and settings from the manifest and holds none of its own.
- **Randomized schedule:** all (case, arm) rows shuffled with a fixed seed
  recorded in the manifest. Each row is one fresh model session with no
  history.
- **Capture-time receipts:** per case, the prompt's hash and the adapter's full output
  (never the credential), stop reason, error text,
  timestamps and any provider-reported model/version and usage, hashed when
  captured and bound to the manifest. A receipt is never written after the
  fact; a missing receipt is `no-response`.
- **Assigned denominators:** no re-runs, no automatic provider retries, no replacement of failures, no
  exclusions after collection.
- **Mechanical scoring** by `score.py` only.

Blinding limits:

- `case_id` is an opaque hash and the prompt names no arm, but arms are
  distinguishable by content: L4 rows have more documents. The model cannot
  be blind to the manipulation, only to its purpose.
- The operator knows the expected answers. Isolation is procedural, as in
  earlier batches (see `docs/status.md`, "Isolation limits").
- Model internals (resolved version, hidden reasoning, sampling) are known
  only to the extent the provider reports them.

## Prior evidence and what this study adds

A September 2026 study loaded five agent-memory systems with a revoked policy
and its replacement and found that none enforces revocation by default: the
revoked fact is returned, outranks its replacement and leads agents to the
unsafe action ([arXiv 2609.08258](https://arxiv.org/abs/2609.08258), abstract
read). That is prior evidence for this study's hypothesis that delivered
distractors cause errors. This study is a controlled replication and
extension for engineering guidance: it varies the number of distractors,
whether lifecycle information is in prose or metadata, and the case type
(exceptions and complementary constraints as well as revisions), and it tests
the one-sentence alternative (`L4P`).

Design choices that follow from recent work:

- **Channel held constant.** Every arm receives its documents in the same
  user message. Instructions outrank tool output (2610.30571), and in
  practice repo-memory reaches agents as tool output, so this study measures
  distractor cost within one channel; the channel itself is studied in #42.
- **Phrasing strength balanced.** All documents come from the same templates,
  so stale and current items are phrased with equal force.

## Threats to validity

- **Synthetic templated text.** The long documents read like short decision
  records but come from a small pool of sentences, state one value each and carry
  complete links. Real documents with partial restatements, missing links
  and implicit dates may produce more errors. This study cannot show that
  they do.
- **Generator conformance with the engine.** The generator uses the
  relation vocabulary the engine implements, and padded distractors are
  linked so the engine suppresses them. `RM = oracle` on typed cases is
  constructed, not discovered. The experiment measures the cost of
  distractors, not the engine's coverage of real stale documents (the
  calibration shows real links are often one-sided or missing).
- **Models may ignore metadata.** In the metadata-only condition the only
  stale signal is `supersedes`, `overrides` and dates in a JSON block.
  A model that reads only text fails there for reasons a better rendering
  could fix. The status-in-text manipulation exists to separate this.
- **Easy cues.** Stale rule revisions are always created before the one that
  replaces them, and every replacement carries a link. Real cases can lack
  both.
- **Padding is synthetic history.** Distractor counts above the natural one
  are older unmarked revisions only. Multiple overridden rules or
  conflicting exceptions are not generated.
- **Question format.** A direct lookup question is not a coding task. A
  correct answer here does not show the agent would apply the value in code.
- **Case frequencies are not real frequencies.** Case types are balanced by
  design. Population-level error must be reweighted with calibrated rates,
  and exception and complement rates are still assumptions.
- **Exact-match strictness.** Format errors count as wrong in every arm
  equally, but can dilute the contrast. The pilot must show format errors
  are rare.

## Left for later studies

- Documents whose links are missing or one-sided. The engine also depends on those
  links, so this study says nothing about that case.
- Off-topic retrieval noise, and calibrated instead of balanced case frequencies.
- Stale exposure under restriction (#44).
