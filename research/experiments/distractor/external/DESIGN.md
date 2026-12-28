# #43 external held-out set: design

**Status: DRAFT, not frozen; 2026-12-05, revised 2026-12-28.** No model has been called. Before
any paid call this needs approval of the design, the decision rule (drafted for
the synthetic pilot and still pending) and a budget.

The 220-call synthetic pilot is unchanged and separate: it checks the harness.
This set asks whether the synthetic finding transfers to real rule histories.
When a replaced rule is delivered next to its replacement, does it cause errors
(L4 − RM)? Does one precedence sentence remove them (L4P − RM)? Expected
answers come from the quoted source text. repo-memory's output is used for
the RM delivery only.

## Unit of analysis

A **rule history** is a connected component of declared replacement links:
RFC `obsoletes`/`obsoleted-by` in the RFC index, and PEP `Replaces`/`Superseded-By`.
The counted set has one question per history. Every count reported is a count
of distinct histories, never of variants or calls.

| Category | What it tests | Delivery | Counted as |
|---|---|---|---|
| `stale-rule` | a replaced rule gives a different answer | RM removes at least one competing document that L4 delivers | primary |
| `complement` | an older rule still governs beside the document that updates it | L4 = RM, so the prompts are identical (a noise control); L4P tests whether the sentence over-removes | separate |
| `scoped` | two rules both hold, each within its own scope | L4 = RM | separate |

`build.py check` enforces each category's delivery condition. For `complement`
and `scoped` it also requires a delivered document that does not govern, and for
`complement` a governing document older than one that does not. Without that, the
newest document alone gives the right answer and dropping the older one would
never show as an error. Whether the other document really misleads is for the
reviewer to judge.

**Groups.** Two cases whose one-hop neighbourhoods share a document belong to
the same group. A neighbourhood is the history plus every document one declared
relation away. Resampling is by group, and no group may cross the
construction/held-out split.

## Building a case

The rules below are fixed before any held-out case is selected.

1. **Corpus.** The candidate documents are fixed by rule, the same for every
   arm. They are the history, plus every document one relation away
   (`obsoletes`, `obsoleted-by`, `updates`, `updated-by`), plus, for PEPs only,
   documents a history member cites. A document stays in when its text matches
   the case's topic pattern in at least one whitespace-normalised paragraph.
   `check` recomputes this set, so a document added or dropped by hand fails.
2. **Lifecycle mapping.**
   - RFC: `HISTORIC` maps to `archived`; every other published RFC maps to `approved`.
   - PEP: `Final`, `Active` and `Accepted` map to `approved`; `Superseded` to
     `superseded`; `Withdrawn` and `Rejected` to `rejected`; `Draft`,
     `Deferred` and `Provisional` to `proposed`.
3. **Engine input.** The engine receives only the relations a document prints
   in its own header: RFC `Obsoletes:`, and PEP `Replaces:`/`Superseded-By:`.
   - Every arm sees these same headers, plus `Updates:`.
   - An update is never treated as supersession.
   - `build.py` parses these lines, and the date, from the document itself.
     The RFC index can disagree: RFC 7158 prints `Obsoletes: 4627` and March
     2013, while the index has no such link and says March 2014.
   - The index's `obsoleted-by` is used to find histories. No arm sees it and
     the engine does not receive it. See "What L4 leaves out" below.
4. **Excerpts.** `check` re-derives each excerpt from an anchor in the pinned
   text. Governing and competing quotes must appear verbatim in the delivered
   excerpt. Section labels carry line numbers.
5. **Answer.** Each case records:
   - closed options, with the as-of date 2026-12-01 and a target scope;
   - an expected answer and every stale answer, each with the quote that
     establishes it;
   - `scope_check`: why the old rule gives the wrong answer in that scope;
   - `old_rule_still_applies`: where the old rule does still hold.

   A replacement link alone is never taken as proof that the old rule stopped
   applying.
6. **Review.** Every case starts as `needs-independent-review`.
   - A reviewer who did not build the case checks the answer against the
     quotes, the scope, the provenance of each stale answer, and the review flags.
   - On disagreement the case is fixed or excluded, and the exclusion is logged
     in `exclusions.jsonl` before the freeze.

## Arms

These three arms run on identical cases; no new arms are added.

| Arm | Delivered documents | Instruction |
|---|---|---|
| L4 | the corpus, filtered to `approved` and active at the as-of date (access and scope filters pass everything here) | none |
| L4P | the same documents as L4 | `cases.PRECEDENCE`, verbatim |
| RM | `resolve_assertions` over the same corpus at the as-of date | none |

**Held constant across arms:**
- the model and its settings;
- `collect.PROMPT`;
- the question, with the as-of date and options;
- the delivery channel (one user message through the `collect.py` worker);
- document order (one seeded order per case; RM keeps L4's relative order);
- option order (seeded per case, never chosen by the builder);
- the bytes of every delivered document, text and metadata. `render` refuses
  any difference, any field name from the answer key, and any case ID.

**Fairness notes:**
- Each arm sees the replacement headers the engine uses. The arms differ only
  in which documents are delivered and in the one sentence.
- **What L4 leaves out.** The RFC index marks replaced RFCs `obsoleted-by`. A
  filter on that field would remove most stale RFCs without an engine. L4
  does not use it, because the documents do not print it. L4 − RM therefore
  measures following replacement links against a filter that ignores them, not
  against the best filter available for this corpus. Whether to add that
  filter as an arm is open (see Decisions needed).
- The sentence's exception clause is inert here, because no external case has
  an approved exception. It is used unchanged.

## Scoring (frozen with the case selection)

**Question format:** "As of 2026-12-01: {question} Answer with exactly one of
these options, copied exactly: a | b".

**Matching** (`build.py` `normalize`/`classify`): whitespace is collapsed,
surrounding quotes and backticks and one trailing period are removed, and case
is folded. The answer must then match an option exactly. Each answer gets one
outcome:
- `correct`
- `followed-stale`
- `other-option`
- `unparseable`
- `no-response`

**Errors.** Any outcome other than `correct` is an error. A missing receipt or
a harness failure counts as `no-response`, and `score` also lists it separately.

**Scoring path.** `build.py score --study DIR` reads `collect.py` receipts. The
`score` command in `collect.py` serves the synthetic set only. A dry run of all
48 construction rows through `collect.py prepare/run`, with a scripted worker
and no model, reproduced every scripted outcome.

## Splits and freezing

**Construction.** The 16 prototype histories (15 groups) are used to build and
debug the tooling and are never counted.

**Held out.**
- `histories.py --held-out-seed S --manifest manifest.jsonl` lists RFC
  candidates whose neighbourhoods share no document with any construction
  neighbourhood, in one seeded order. There are 540 such candidates.
- The pool and its order are computed from the committed index snapshot
  (`rfc-index.jsonl.gz`, taken 2026-12-28). The live index changes with every
  new RFC, and one added history reorders the whole draw.
- Proposed seed: **20261201**. It is fixed by this design, and no order has
  been drawn with it.
- Candidates are taken strictly in order. Each one is either built and checked,
  or logged as an exclusion with a quote and a reason, so nothing is skipped
  unlogged.
- The held-out set is RFC-only. Every PEP history whose predecessor still reads
  `Final` is already used (3) or logged (2). In the rest, L4's status filter
  already drops the predecessor, so they cannot discriminate.

**Freeze, before the first counted call.** `FREEZE.json` records:
- the sha256 of `sources.json`, `rfc-index.jsonl.gz`, the held-out manifest, `exclusions.jsonl`,
  `build.py` (the scorer), this file, `PROTOCOL.md`, and the rendered `cases.jsonl`;
- n, the model, the settings and the decision rule.

The held-out manifest stays out of the public repository until the run ends;
only its hash is committed. It is published with the results.

**After the freeze:**
- no reruns, and one attempt per call (`collect.py` never re-issues);
- no change to the margin, scorer or case set;
- an exclusion is allowed only for a harness failure, and is reported.

## Analysis

- **Primary:** L4 − RM error rate on held-out `stale-rule` histories, paired by
  history.
- **Pre-registered second contrast:** L4P − RM.
- **Interval.** `score` reports two intervals:
  - a cluster bootstrap over groups (percentile, 10,000 resamples, seed 43);
  - the Agresti–Min paired interval.

  The decision uses the wider of the two. This is the one difference from the
  synthetic rule, which uses the bootstrap alone. Here most groups hold one
  history and few pairs may disagree, and the dry run showed the percentile
  bootstrap collapsing to a single point in small strata.

**Decision rule** (drafted for the pilot, awaiting approval, applied
unchanged). Δ is the arm's error rate minus RM's, in percentage points.

- (a) **Measurably worse:** lower bound above 0. **Better:** upper bound below 0.
- (b) **Within the 5-point tolerance:** upper bound below +5. **Beyond:** lower
  bound above +5.
- **L4P − RM:** within tolerance means prefer the simpler approach for the
  tested conditions, even if (a) holds. Beyond tolerance means favour the
  engine. Anything else is inconclusive.
- **L4 − RM:** reported as findings only.
- **+1 to +4 points.** Example wording: "L4P is measurably worse than RM by
  3 points (95% CI 1.2 to 4.6), inside the 5-point tolerance." Each arm's error
  rate and counts always come with it. If the interval crosses +5, the result
  is inconclusive.

**Reported separately, and never averaged into a pooled verdict:**
- security-relevant histories (`security_relevant`; 3 of 16 here). A pooled
  "prefer simpler" verdict does not extend to them unless their own upper bound
  is below +5, which this corpus will not have the power to show;
- governing text from 2020 on versus earlier, as a contamination proxy;
- histories where a competing document stays in RM;
- `complement` and `scoped` cases.

**Contamination.** The tested model has probably read most of these RFCs. An
arm can answer correctly from memory despite stale documents, which pushes
L4 − RM toward zero. A null result here is therefore weaker than a null result
on the synthetic set.
- 2020 or later is a weak proxy for unseen text, not an unseen set.
- arXiv 2609.31342 isolates retrieval-caused errors with a no-retrieval
  baseline. That would be a new arm, so it is not part of this design.

## How many histories, and what the corpus can support

**Distinct eligible histories today:**
- 16, all in the construction split, none yet independently reviewed: 12
  `stale-rule` (9 RFC, 3 PEP), 2 `complement` and 2 `scoped`;
- 0 verified in the held-out split.

**Pool, an upper bound.**
- RFC: 574 histories have a normative head and a predecessor not reclassified
  HISTORIC. 540 remain after removing construction neighbourhoods, 94 of them
  with a governing document from 2020 on.
- PEP: none remain (see Splits).

**Yield screen.** I drew 20 of the candidates (`random.Random(43)`, from a
looser 555-history pool; 19 of the 20 are in the 540) and screened them from
abstracts and change sections. This is my judgement, not reviewed.

| Screen | Histories | Share (Wilson 95%) | Implied eligible in 540 |
|---|---|---|---|
| likely | 7 | 35% (18–57%) | ~190 (98–306) |
| likely or possible | 16 | 80% (58–92%) | ~430 (315–496) |

- Likely (7): RFC 5429, 6531, 7162, 7766, 7989, 8570, 8711.
- Possible (9): RFC 1939, 2347, 2850, 2865, 3411, 3461, 4524, 8966, 9346.
- Unlikely (4): RFC 3635, 4502, 5932, 6019.

Planning figure: **150–300 eligible held-out histories**, and about 20–85 with
a governing document from 2020 on (the same rates applied to the 94). Stage 1
measures the real figure.

**Sample size.** The tables below come from `power.py`: paired binary outcomes,
two-sided 95%, power 0.8. p_d is the share of histories where exactly one of
the two arms errs; it is unknown until runs exist.

*Histories for the L4P − RM upper bound to fall below +5 (prefer the simpler approach):*

| true Δ | p_d 0.02 | 0.05 | 0.10 | 0.15 | 0.20 | 0.30 |
|---|---|---|---|---|---|---|
| 0 | 63 | 157 | 314 | 471 | 628 | 942 |
| +1 | 98 | 245 | 491 | 736 | 981 | 1,472 |
| +2 | 171 | 433 | 869 | 1,305 | 1,741 | 2,613 |
| +3 | – | 964 | 1,945 | 2,926 | 3,907 | 5,869 |

*Histories for the L4P − RM lower bound to rise above +5 (favour the engine):*
- Δ = +10: 283–911 (p_d 0.10–0.30).
- Δ = +15: 101–218 (p_d 0.15–0.30).

*Histories for the L4 − RM lower bound to rise above 0:*
- Δ = +10: 71–228 (p_d 0.10–0.30).
- Δ = +15: 45–97 (p_d 0.15–0.30).

*Half-width of the 95% interval at Δ = 0, in points:*

| histories | p_d 0.05 | 0.10 | 0.20 |
|---|---|---|---|
| 100 | ±4.4 | ±6.2 | ±8.8 |
| 150 | ±3.6 | ±5.1 | ±7.2 |
| 200 | ±3.1 | ±4.4 | ±6.2 |
| 300 | ±2.5 | ±3.6 | ±5.1 |

**Clustering.** A second or third question per history would reduce the
histories needed to 0.53–0.80× (m = 2–3, ρ = 0.3–0.6). It would raise calls to
1.3–2.2× and still needs the group bootstrap. I don't propose it; the counted
set stays at one question per history.

**Reading the tables.**
- With 150–300 histories, the external set can detect an L4 − RM difference of
  10 points or more.
- It can favour the engine if L4P − RM is about 15 points or more.
- It bounds L4P − RM to about ±3–7 points.
- It can only show "within 5 points" if discordance is at most about 5%
  (n = 150) or 10% (n = 300) and L4P and RM truly agree.
- If L4P is truly 1 point worse, that takes 245 histories at p_d 0.05 and 491
  at 0.10. At 2 points worse it takes 433 and 869, beyond the likely pool.
- Results that cannot resolve the margin are reported as "inconclusive at
  5 points", with the achieved interval. The margin is not changed.

## Stages and budget

**Prices.** The model proposed for the synthetic pilot costs $4 per million
input tokens and $20 per million output tokens.
- Expected: about $0.023 per call, assuming ~800 input and ~1,000 output
  tokens (output is unmeasured; the synthetic pilot measures it).
- Worst case: $0.083 per call, if every call reaches `max_tokens` 4,000.

| Stage | Calls | Expected | Worst case | Proposed cap | People |
|---|---|---|---|---|---|
| 0. Prototype, tooling, dry runs (done) | 0 | $0 | $0 | – | – |
| Optional debug run: 16 construction cases × 3 arms, uncounted, only after the synthetic pilot's gates pass | 48 | $1.11 | $3.99 | $5 | – |
| 1. Process 60 held-out candidates in seed order; independent review of every built case and of 10 random exclusions | 0 | $0 | $0 | – | ~25–45 h |
| 2a. Counted run, n = 150 | 450 | $10.44 | $37.44 | $40 | 88–112 h total |
| 2b. Counted run, n = 300 (if yield allows) | 900 | $20.88 | $74.88 | $80 | 175–225 h total |

- The proposed caps for the counted runs equal the worst case, so a cap cannot
  cut a counted run short.
- People are the binding cost: about 35–45 minutes per history to build and
  review.

## Go / no-go

**Recommendation: conditional go.**

- **Go now, at no cost:** Stage 1. It measures the real yield, reviewer
  agreement and minutes per case, which decide whether the external evaluation
  is feasible.
- **No-go now:** any counted external run, and any claim at the 5-point margin
  from this corpus. The settings most likely in practice need 300–900 or more
  histories, and the eligible pool is probably 150–300.

**Stage 2 goes ahead** (with separate approval) only if all of these hold:
1. the synthetic pilot's gates pass;
2. Stage 1 yield is at least 30% of processed candidates (about 160 or more
   eligible in the pool);
3. reviewers agree on at least 90% of expected answers before reconciliation;
4. building and reviewing take at most 60 minutes per eligible history on average.

Stage 2 is then framed in advance: L4 − RM is the primary test, and L4P − RM is
reported as an estimate with its interval. "Inconclusive at 5 points" is an
accepted outcome.

**Fallback:**
- If yield is 15–30%, run about 75 histories as a descriptive check (half-width
  ±5–10 points) with no margin claims.
- If reviewer agreement is below 80%, stop: the answer key is not reliable
  enough.

## Decisions needed

1. The decision rule, as drafted or edited.
2. Stage 1: 60 candidates, seed 20261201, and who reviews.
3. Where the held-out manifest is kept privately until the run.
4. Optional: the 48-call debug run with a $5 cap.
5. Whether to add a filter that uses the index's `obsoleted-by` as an arm, or
   keep the three arms and report the limit stated under Fairness notes.
6. Later, after Stage 1: n and the cap for Stage 2.

## Files and commands

| File | Content |
|---|---|
| `manifest.jsonl` | 16 construction cases |
| `exclusions.jsonl` | 12 logged candidates, with quotes |
| `sources.json` | source pins |
| `rfc-index.jsonl.gz` | RFC index snapshot: titles, status, dates and relations |
| `rfc_index.py` | makes and reads the snapshot |
| `build.py` | `check` / `render` / `score` |
| `histories.py` | pool counts and held-out order |
| `power.py` | sample size and cost tables |
| `DATASET_CARD.md` | dataset card |

```bash
python build.py check  --rfc-dir RFC_DIR --peps PEPS_DIR
python build.py render --rfc-dir RFC_DIR --peps PEPS_DIR --out NEW_DIR
python ../collect.py prepare STUDY --cases NEW_DIR/cases.jsonl --model M --worker-command '[...]'
python ../collect.py run STUDY
python build.py score --study STUDY
python histories.py --peps PEPS_DIR --summary
python power.py
```
