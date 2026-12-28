# #43 external held-out set: design

**Status: DRAFT, not frozen; 2026-12-05, revised 2026-12-28.** No model has been called. Before
any paid call this needs approval of the design, the decision rule (drafted for
the synthetic pilot and still pending) and a budget.

The 220-call synthetic pilot is unchanged and separate: it checks the harness.
This set asks whether the synthetic finding transfers to real rule histories.
When a replaced rule is delivered next to its replacement, does it cause errors
(L4 − RM)? Does one precedence sentence remove them (L4P − RM)? Does a plain
"drop documents marked as replaced" filter do as well (L4S − RM)? Expected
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
   - The index's `obsoleted-by` is used to find histories. Only arm
     L4S filters on it; no prompt prints it and the engine does not receive it.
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
   - **Blind AI review.** A separate AI agent answers every question from the
     full source texts. It sees the question, the options and the document list,
     never the expected answer, the stale answers, the notes or the builder's
     reasoning. It also reports whether the question is ambiguous.
   - **Human spot check.** A person checks every case where that answer differs
     from the key or the agent calls it ambiguous, plus 10 agreed cases drawn
     with `random.Random(20261201)`. The person checks the answer against the
     quotes, the scope, the stale answers and the review flags.
   - The builder and the reviewer are the same kind of model and can share a
     mistake. Results must say "AI-reviewed, with a human spot check". A stronger
     claim needs full human review.
   - On disagreement the case is fixed or excluded, and the exclusion is logged
     in `exclusions.jsonl` before the freeze.

## Arms

These four arms run on identical cases. L4S was added on 2026-12-28, before any
model was called.

| Arm | Delivered documents | Instruction |
|---|---|---|
| L4 | the corpus, filtered to `approved` and active at the as-of date (access and scope filters pass everything here) | none |
| L4P | the same documents as L4 | `cases.PRECEDENCE`, verbatim |
| L4S | L4 minus every document its source lists as replaced: index `obsoleted-by` for RFCs, header `Superseded-By:` for PEPs | none |
| RM | `resolve_assertions` over the same corpus at the as-of date | none |

**Held constant across arms:**
- the model and its settings;
- `collect.PROMPT`;
- the question, with the as-of date and options;
- the delivery channel (one user message through the `collect.py` worker);
- document order (one seeded order per case; L4S and RM keep L4's relative order);
- option order (seeded per case, never chosen by the builder);
- the bytes of every delivered document, text and metadata. `render` refuses
  any difference, any field name from the answer key, and any case ID.

**Fairness notes:**
- Each arm sees the replacement headers the engine uses. The arms differ only
  in which documents are delivered and in the one sentence.
- **L4 is a weak baseline here; L4S is the strong one.** The RFC index marks
  replaced RFCs `obsoleted-by`. L4 ignores that field, because the documents do
  not print it. L4 − RM therefore measures following replacement links against
  a filter that ignores them. L4S uses the field, with no engine.
- **L4S has information the engine lacks.** The field comes from the index; the
  engine gets printed headers only. That is deliberate: L4S asks what the
  publisher's own status metadata achieves.
- **Case selection favours the engine over L4S.** `check` requires RM to keep
  every governing document and, for `stale-rule`, to remove a competing one. A
  history where only L4S removes the stale rule is not eligible. If L4S drops a
  governing document, the case stays and `check` reports it
  (`governing_lost_by_l4s`; none today).
- The sentence's exception clause is inert here, because no external case has
  an approved exception. It is used unchanged.

**L4S and RM mostly deliver the same documents.** This needs no model call:
- Construction cases: identical in 15 of 16. They differ in R05, where L4S also
  drops RFC 1738 (see the dataset card).
- Held-out pool: identical in 493 of 540 (91%). This is an estimate from the
  index alone, before topic filtering and case selection (`histories.py`,
  `l4s_equals_rm_index_only`).

Where the documents are the same, so are the prompts, and L4S − RM there can only
measure run-to-run noise. At about 9%, a 150-history run would hold roughly 13
histories that can tell the two apart, and a 300-history run about 26. So the
delivery agreement rate is the main L4S result, and on this corpus it says the
engine adds little over the status field. It says nothing about corpora that
lack such a field, or about overrides and exceptions, which RFCs do not have.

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
64 construction rows through `collect.py prepare/run`, with a scripted worker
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
- Proposed seed: **20261201**. It is fixed by this design. The order was
  first drawn on 2026-12-28, to start Stage 1.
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
- **Pre-registered third contrast:** L4S − RM, reported next to the delivery
  agreement rate and split by whether the two deliveries differ. Histories with
  identical deliveries serve as a noise control.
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
- **L4S − RM:** reported as findings only. "Within tolerance" is not evidence of
  equal quality when most prompts are identical, so the agreement rate is always
  quoted with it.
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

**Prices.** The model now planned for the synthetic pilot, Claude Sonnet 5.6,
costs $2 per million input tokens and $10 per million output tokens
([pricing](https://platform.claude.com/docs/en/about-claude/pricing), read
2026-12-28).
- Expected: about $0.012 per call, assuming ~800 input and ~1,000 output
  tokens (output is unmeasured; the synthetic pilot measures it).
- Worst case: $0.022 per call, if every call reaches the planned `max_tokens` of
  2,048.

| Stage | Calls | Expected | Worst case | Proposed cap | People |
|---|---|---|---|---|---|
| 0. Prototype, tooling, dry runs (done) | 0 | $0 | $0 | – | – |
| Optional debug run: 16 construction cases × 4 arms, uncounted, only after the synthetic pilot's gates pass | 64 | $0.74 | $1.41 | $2 | – |
| 1. Process 60 held-out candidates in seed order; blind AI review of every built case and of 10 random exclusions; human spot check | 0 | $0 | $0 | – | ~2.5 h, plus ~15 min per disagreement |
| 2a. Counted run, n = 150 | 600 | $6.96 | $13.25 | $14 | 88–112 h total |
| 2b. Counted run, n = 300 (if yield allows) | 1,200 | $13.92 | $26.50 | $27 | 175–225 h total |

- The proposed caps are the worst case rounded up, so a cap cannot
  cut a counted run short.
- People are the binding cost: about 35–45 minutes per history to build and
  review.

## Stage 1 result so far (2026-12-28)

The human spot check is still open, so the Stage 2 gates are not yet met.

- **Yield:** 49 of the 60 candidates became cases (82%). 11 were excluded: 8 with
  no usable conflict, 2 with an ambiguous old rule, 1 where the newer RFC prints no
  `Obsoletes` line. All 49 cases are RFC stale-rule cases and pass `check`.
- **Blind AI review:** the reviewer chose the expected answer on 49 of 49 questions
  in the first round. A second, separate reviewer did the same on 3 of 3 questions
  written or changed after it. Agreement this high also fits two copies of one kind of model
  sharing a view; it is not proof that the key is right.
- **What the review changed:** two cases were withdrawn because the old text
  contradicts itself. Two first-round exclusions were wrong and became cases. One of
  those came from a parser fault (`Obsoletes: RFC-948` was not read), now fixed.
- **L4S and RM** deliver the same documents in 47 of the 49 cases. This confirms the
  index-only estimate: L4S − RM has almost nothing to measure on this corpus.
- **Strength of the old rule:** 11 of the 49 differ only in the requirement level
  (such as SHOULD to MUST).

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
3. the blind AI reviewer agrees with at least 90% of expected answers before
   reconciliation, and the human spot check overturns none of the 10 agreed cases;
4. building and reviewing take at most 60 minutes per eligible history on average.

Stage 2 is then framed in advance: L4 − RM is the primary test, and L4P − RM and
L4S − RM are reported as estimates with their intervals. "Inconclusive at 5 points" is an
accepted outcome.

**Fallback:**
- If yield is 15–30%, run about 75 histories as a descriptive check (half-width
  ±5–10 points) with no margin claims.
- If blind-review agreement is below 80%, stop: the answer key is not reliable
  enough.

## Decisions needed

1. The decision rule, as drafted or edited.
2. The human spot check for Stage 1 (60 candidates, seed 20261201): who does it.
3. Where the held-out manifest is kept until the run. For now it is in the
   project's private files, not in this repository.
4. Optional: the 64-call debug run with a $2 cap.
5. Later, after Stage 1: n and the cap for Stage 2, and whether L4S runs on every
   history or only on those where its delivery differs from RM's.

Decided 2026-12-28: AI review with a human spot check for Stage 1; the `obsoleted-by` filter is added as arm L4S.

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
