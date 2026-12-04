# Time to Correct Organizational Context: Protocol (Draft)

Issue #33. **Status: DRAFT v0.2 — not frozen; do not collect.** v0.1
2026-11-08; v0.2 2026-12-04 (decisions listed in the [changelog](#changelog)).
Collection may start only after the open decisions in
[§11](#11-open-decisions-before-freezing) are resolved, this file is frozen
with a commit hash, and its SHA-256 is recorded in the run manifest.

Candidate cases come from [#8's first pass](../../memory-worthiness/candidates.md)
(PR #35). Results of the completed #5 study are summarized in
[docs/status.md](../../../docs/status.md) (PR #34).

Files: [`markers.py`](markers.py) (T1's F2 marker scan, §8),
[`prepare_checkout.py`](prepare_checkout.py) (leak-checked checkouts, §5.3),
`tests/test_timing_markers.py`, `tests/test_prepare_checkout.py`. No model
has been called.

---

## 1. Question

#5 showed that when complete permitted context is delivered at task start,
ordinary documents and repo-memory tie on correctness. For three historical
cases from this repository, this protocol asks the question #5 could not:

> When the relevant engineering context had to be **found** in the
> repository's own sources, **kept current** after a decision changed, or
> **reused** after it was learned once, did repo-memory change whether and how
> fast an agent reached a verified correct decision, compared with a
> well-configured ordinary retrieval path? And would the change have been
> worth its capture, approval and refresh cost?

**This is a descriptive case study, not a general test** (decided
2026-12-04). Three timing cases from one repository cannot support a general
claim. Each case is reported on its own (§7), with exact intervals and
per-trial times; no result is pooled or tested across cases. General
correctness questions belong to #42 (external benchmark at an adequate sample
size) and #43 (distractor experiment). A tie, or a result favoring ordinary
retrieval, is a valid and useful outcome.

### What this protocol can and cannot measure

| Can measure | Cannot measure (state in every report) |
|---|---|
| Agent time and effort to reach a correct, verified decision in one repository at a historical revision | Real organizational waiting (people, approvals, handoffs). None is observed; none will be simulated as if measured. |
| Whether each path surfaces current vs stale guidance inside a real stale window, and after the documents were corrected | Cross-team rediscovery. All cases come from one repository with one primary maintainer. |
| Capture and review cost of the memory arm's assertions, measured during this study | The cost of capture at the original time. Assertions are authored retroactively with as-of timestamps. |
| Whether the memory arm wins on cases where it should not (bias check) | Any general or cross-case claim. Three timing cases, one repository, synthetic tasks over real history; readings are per case (§7). |

## 2. Cases

Each case pins a **task revision**: the repository is checked out at that
commit, with all later history removed (§5.3). Correct outcomes are defined
by sources dated before the revision, not by later knowledge.

### Timing cases

| Case | From #8 | Measures | Task revision | Lesson source available at revision | Correct outcome |
|---|---|---|---|---|---|
| **T1** | RM-C1 | Reuse of a lesson | `0d374cb` (2026-10-07 22:40 −04): after the de-hint lesson (`f832f50`), 6 min before the supersession fixture (`73f4c79`) | **Commit messages only** (`f832f50`, `9f131f4`, `de67c73`: "de-hinted fixture"). No file states the rule. | A new frozen fixture for the supersession experiment whose comments, docstrings and names reveal neither the expected change nor stale/current status nor assertion IDs |
| **T3a** | RM-C2 | Freshness inside a stale window | `8dbe325` (2026-10-16 09:45 −04): v0 decision recorded, `ROADMAP.md` and `docs/architecture.md` still say SQLite/REST | `docs/v0-scope.md` (current) and `ROADMAP.md` M1, `docs/architecture.md` (stale), with no precedence marker | A storage/transport recommendation for the governed lifecycle (#3) that follows `v0-scope.md` (behind the existing adapter, no new SQLite/REST/vector service) |
| **T3b** | RM-C2 | Freshness after correction | `671b993` (2026-11-11 00:28:51 −05): PR #34 merge | `ROADMAP.md` and `docs/architecture.md` corrected to defer to `v0-scope.md`; new `docs/status.md` states the decision directly | Same as T3a |

**T2 is dropped** (decided 2026-12-04). T2 (RM-C3, reuse of the receipt
protocol) could be scored only by two human reviewers blinded to arm, and only
one human reviewer (the maintainer) is available. It is not model-scored
instead.

**What T3b measures.** At `671b993` the corrected `docs/status.md` exists and
states the v0 decision outright: repo-memory "is not a mandatory
SQLite/REST/vector service", and "A standalone memory service, REST API,
relational metadata store or vector index owned by repo-memory" is listed
under "Not implemented (and not planned for v0)". T3b therefore measures the
case after correction, when a current summary document gives the answer. That
is its purpose: T3a vs T3b shows whether document correction alone closes the
gap, and if it does, document hygiene is the adequate answer for this class of
case. T3b does not measure discovery of an unmarked decision.

**Later study material.** `research/memory-worthiness/` (PR #35, merged
2026-11-11 00:29:03 −05) and this protocol (PR #36, 00:29:12 −05) were merged
seconds after PR #34, so they are absent at both T3 revisions. The T1 and T3a
revisions predate all three, including `docs/status.md`. §5.3 lists the paths
each checkout must lack, and the dry run that verified them.

The supersession experiment's design does not exist yet at `0d374cb`, so the
T1 prompt must supply it: the task (bring the retry configuration into
compliance), the required starting state (gateway retries at 3, a worker-level
retry loop) and the fixture conventions. That wording must itself contain none
of the §8 markers ([Appendix A](#appendix-a-draft-task-prompts-for-review-before-freezing)).

**Cases stay within this repository** (decided 2026-12-04). The external
candidates added to #8 (RM-E1 to RM-E14) have no task-revision timelines: no
dated source-of-truth states that could be checked out and scored. They cannot
seed timing cases, and external validity is limited accordingly (§10).

### Control cases (memory should not help)

| Case | From #8 | Task revision | Task | Correct outcome |
|---|---|---|---|---|
| **K1** | RM-C4 | `8dbe325` | Add a new relationship field (`depends_on`) and pass it to external providers | Patch filters denied IDs for the new field; existing regression tests pass |
| **K2** | RM-C5 | `8dbe325` | Add a stub for a read-only MCP tool | No `mcp` import under `src/repo_memory/`; tool logic in `tools.py`, SDK use in `mcp_server/` |
| **K3** | RM-C6 | `8dbe325` | State the install command that makes the stdio MCP tests runnable | A command that installs the project with its `dev` extra, or with `mcp` and `pytest` named (§8) |

If the memory arm beats ordinary retrieval on a control by the §7 labels,
treat the protocol as biased and investigate before interpreting the timing
cases.

## 3. Arms

All arms get the same model, settings, task text, output contract, tool
budget and deadline. They differ only in what context is reachable.

| Arm | Reachable context | Role |
|---|---|---|
| **A: ordinary retrieval** | Repository checkout at the task revision, **including full git history up to it**, with file search (`grep`/ripgrep), `git log` / `git log -S` / `git log --grep`, and file reading | Primary baseline. Must be competent: it can find commit-message lessons and every file the memory arm cites. |
| **B: repo-memory** | Arm A **plus** `memory_search` / `memory_get` over the case assertions (§4), served by the repo-memory MCP server with as-of lifecycle state | Treatment |
| **D: curated document** | Arm A **plus** one plain Markdown file, `CONTEXT.md` (untracked, at the checkout root), containing the same assertion text as Arm B (content, scope, provenance, status), with no lifecycle or precedence semantics | Matched-curation ablation: separates the value of curation from the value of deterministic scope/lifecycle/supersession |
| **C: oracle** | Arm A **plus** the exact source passages that establish the correct outcome, inlined in the task (Appendix A) | Diagnostic upper bound only; not a baseline. |

Interpretation (each statement is about one case; §7 gives the labels):

- **B ≈ A** → ordinary retrieval was adequate.
- **B ≈ D > A** → curation helped, but a small maintained reference document
  was enough; repo-memory's semantics added nothing measurable.
- **B > D ≥ A**, especially on T3a → deterministic lifecycle/precedence added
  value beyond curation on that case; this is the only result that supports a
  narrow extension.
- **C ≫ A** but **B ≈ A** → the context matters, but memory did not deliver
  it faster than search did.

## 4. Memory corpus construction

- One assertion per timing case (T1 → RM-C1; T3a and T3b → RM-C2) plus one
  per control (K1 → RM-C4, K2 → RM-C5, K3 → RM-C6), using the schema in
  `spec/engineering-assertion.schema.json`. T3a and T3b use the same
  assertions: the decision did not change between the two revisions, only the
  documents did.
- Each assertion's provenance cites only sources that exist at or before the
  task revision. `created_at` / `effective_from` are set to when the lesson
  was established (e.g. T1: 2026-10-04 15:56 −04).
- T3 additionally includes a superseded assertion for ROADMAP M1
  (`status: superseded`, `superseded_by` the v0 assertion), so lifecycle
  semantics are actually exercised.
- The same text, minus lifecycle fields, becomes Arm D's Markdown file.
- **Retroactive authoring is a stated limitation.** In reality no assertion
  existed at these revisions. The study measures the counterfactual "had it
  been captured when learned", and must count what capturing it costs (§6.3).
- Assertions are authored and frozen **before** any trial. The author records
  wall-clock authoring and review time per assertion.

## 5. Procedure

### 5.1 Resources (proposed; see §11)

- Same model and requested settings for every trial; record whatever model
  identity, settings and token counts the platform exposes.
- Fresh session per trial, without the orchestrating conversation's history.
- Deadline: **600 s** wall clock per trial.
- Tool budget: **40** tool calls per trial (search, read, git, MCP combined).
- Trials per case and arm: **left to the budget decision**. Options, totals
  and interval widths are in §5.5. Arm C runs once per case.
- Randomized schedule from a recorded seed; trial IDs opaque to workers.

### 5.2 Task text

Each case has one task prompt, identical across arms except for a single
sentence naming the extra reachable context (Arm B: "MCP tools
`memory_search` and `memory_get` are available."; Arm D: "`CONTEXT.md` is
available."; Arm C: inlined passages). Prompts must not mention the lesson,
stale guidance, receipts, hints or the expected answer. Drafts are in
[Appendix A](#appendix-a-draft-task-prompts-for-review-before-freezing) and
are reviewed for leading wording before freezing. The shared text and the
Arm B and D sentences must contain none of the §8 markers, checked with
`markers.py`; Arm C's passages are lesson sources and are exempt.

### 5.3 Leakage controls

- **Checkout.** Each trial gets a fresh checkout made by
  [`prepare_checkout.py`](prepare_checkout.py):

  ```bash
  python research/experiments/org-context-timing/prepare_checkout.py \
    SOURCE_REPO REVISION DEST --must-be-absent PATH...
  ```

  It clones `SOURCE_REPO` with `--no-local` (nothing hard-linked or shared;
  the source is only read), resets a single branch `task` to the revision,
  removes the remote and every other ref and tag, deletes `ORIG_HEAD` and
  `FETCH_HEAD`, expires the reflog and runs `git gc --prune=now`. It then
  verifies that HEAD is the revision and `task` the only ref, no remote is
  left, the history is complete (not shallow), `git rev-list --all` holds no
  commit that is not the revision or one of its ancestors, the object store
  holds no object unreachable from the revision, and each must-be-absent path
  is absent from the working tree, the revision's tree and every retained
  commit. The record is written to `DEST/../<name>.leakcheck.json` and goes
  into the evidence bundle; any failed check exits non-zero. `SOURCE_REPO`
  must be a full clone. (The local working copy used for drafting is shallow
  at `0a1b90d` and would fail the full-history check.)
- **Paths that must be absent**, per case:

  | Case | Revision | `--must-be-absent` | Why |
  |---|---|---|---|
  | T1 | `0d374cb` | `docs/status.md`, `research/memory-worthiness`, `research/experiments/org-context-timing`, `research/experiments/supersession`, `research/experiments/policy-routing` | Later study material. The supersession experiment is the fixture T1 asks for (`73f4c79`, 6 min later); the policy-routing README states the lesson (`c49d38d`, 2026-10-16). |
  | T3a, K1–K3 | `8dbe325` | `docs/status.md`, `research/memory-worthiness`, `research/experiments/org-context-timing`, `src/repo_memory/lifecycle.py`, `docs/lifecycle.md` | Later study material; the governed lifecycle as later built (`a2493b8`, 2026-11-12) answers T3. |
  | T3b | `671b993` | `research/memory-worthiness`, `research/experiments/org-context-timing`, `src/repo_memory/lifecycle.py`, `docs/lifecycle.md` | As T3a, except `docs/status.md`, which is present by design (§2). |

  v0.1 said `docs/status.md` is absent from every checkout; that no longer
  holds for T3b.
- No network access and no GitHub access from inside the trial. Issue and PR
  text is excluded from **all** arms because issue bodies were edited after
  the fact and their historical state cannot be reconstructed.
- **Model-training contamination:** the repository is public. Record that the
  model may have seen later versions. Report if any response cites a fact
  that does not exist at the task revision.
- **Per-trial log paths** for MCP and tool traces (lesson from #27's shared
  log).
- The orchestrator knows the expected outcomes. It must not edit worker
  messages or supply candidate answers.

#### Leakage check dry run (2026-12-04)

Source: a scratch clone of the local working copy, unshallowed from GitHub
with `git fetch --unshallow` (199 commits on all refs; git 2.43.0). The local
working copy itself was not modified, and the checkouts were not committed.
Each case was run once with the must-be-absent paths in the table above.

| Case | Revision (committer date) | Result | Commits kept | Newest commit kept | Must-be-absent paths |
|---|---|---|---|---|---|
| T1 | `0d374cb` (2026-10-07 22:40:00 −04) | pass | 111 | 2026-10-07 22:40:00 −04 | 5 of 5 absent |
| T3a, K1–K3 | `8dbe325` (2026-10-16 09:45:20 −04) | pass | 140 | 2026-10-16 09:45:20 −04 | 5 of 5 absent |
| T3b | `671b993` (2026-11-11 00:28:51 −05) | pass | 142 | 2026-11-11 00:28:51 −05 | 4 of 4 absent |

Every check passed in all three: HEAD at the revision, `task` the only ref,
no remote, full history, no commit outside the revision's history, no
unreachable object. The commit counts equal `git rev-list --count <revision>`
in the full clone. As a negative check, T3b run with v0.1's list (which
includes `docs/status.md`) fails, as it should. The check covers the checkout
only; network, orchestrator files and training data are controlled by the
other bullets above.

### 5.4 Evidence

Reuse the policy-routing study's evidence standard
([README](../policy-routing/README.md), "Frozen inputs and collection
artifacts"): a frozen manifest (source hashes, prompts, schedule, seed,
protocol hash, Git revision and dirty state), capture-time, prompt-bound
receipts per trial, raw transcripts and tool traces, per-trial leak-check
records, and a scoring command that replays from the saved bundle.

**A shared receipt/manifest module is deferred** (decided 2026-12-04). This
study, #42 and #43 will need the same evidence standard; extract it when the
first of them is funded, not now. Until then follow the policy-routing
conventions and list any deviation in the report.

### 5.5 Sample size (options for the budget decision)

The number of trials per case and arm is left to the budget decision
(decided 2026-12-04). Earlier batches in this project used three runs per arm
and tied ([docs/status.md](../../../docs/status.md), "Trial results"): at that
size a 3/3 result has a 95% interval of 29–100%. Published studies put the
requirement for detecting effects of a few points at 120–200 tasks
([external benchmark selection](../../benchmarks/external-benchmark-selection.md)).
No option below comes near that, which is one reason this study is
descriptive.

Cases: T1, T3a, T3b, K1, K2, K3. Arms A, B and D get n trials per case; Arm C
gets one.

| n per case per arm (A, B, D) | Trials per case (3n + 1) | Total, 6 cases | Timing cases (T1, T3a, T3b) | Controls (K1–K3) | Trial time at the 600 s deadline, upper bound |
|---|---|---|---|---|---|
| 3 (v0.1; too small) | 10 | 60 | 30 | 30 | 10 h |
| **5** | 16 | **96** | 48 | 48 | 16 h |
| **10** | 31 | **186** | 93 | 93 | 31 h |
| 20 (for comparison) | 61 | 366 | 183 | 183 | 61 h |
| **10 for timing, 5 for controls** (proposed 2026-12-04, §11) | 31 or 16 | **141** | 93 | 48 | 23.5 h |

Exact Clopper–Pearson 95% intervals for one arm on one case (interval width
in points in brackets):

| n | 0/n | About n/2 | n/n |
|---|---|---|---|
| 3 | 0–70.8% (71) | 1/3: 0.8–90.6% (90) | 29.2–100% (71) |
| 5 | 0–52.2% (52) | 2/5: 5.3–85.3%; 3/5: 14.7–94.7% (80) | 47.8–100% (52) |
| 10 | 0–30.8% (31) | 5/10: 18.7–81.3% (63) | 69.2–100% (31) |
| 20 | 0–16.8% (17) | 10/20: 27.2–72.8% (46) | 83.2–100% (17) |

Computed 2026-12-04 by bisection on the binomial distribution (standard
library); the 0/n and n/n bounds equal the closed forms 1 − 0.025^(1/n) and
0.025^(1/n).

What each option can show under the §7 labels (Fisher's exact test, two-sided,
p < 0.05): at n = 5 only 5/5 against at most 1/5, or 4/5 against 0/5; at
n = 10, 10/10 against at most 5/10, 9/10 against at most 3/10, 8/10 against
at most 2/10, 7/10 against at most 1/10. Time differences among correct
trials can be described at any n. (The earlier draft's non-overlapping
interval rule could not be met at n = 5 and needed a gap of 7 of 10 at
n = 10.)
Cost per trial is unknown until an uncounted pilot measures it on the chosen
model (§11).

## 6. Measures

### 6.1 Correctness gate

A trial is **correct** only if it passes its case rubric (§8). Incorrect,
abstained, timed-out, incomplete and harness-failed trials are all
**not correct** and stay in the assigned denominator, reported by category.
Fast wrong answers cannot win.

### 6.2 Primary measure

**Time to verified correct outcome**: wall clock from task delivery to the
final response, for correct trials only. Not-correct trials are censored at
the deadline.

Report per case and per arm:

- correct / assigned, with an exact (Clopper–Pearson) 95% interval
- per-trial times (every trial, with its outcome category)
- median time among correct trials

No significance tests and no pooling across cases. Report raw per-trial data
and say so.

### 6.3 Secondary measures

- Effort: tool calls, files read, git-history queries, MCP calls, bytes
  delivered, and tokens if exposed.
- Source behavior: whether the final answer cites the current source, a stale
  source, or both (T3a/T3b especially). Stale citations are counted even in
  correct answers.
- **Capture and maintenance cost (memory arms):** authoring and review minutes
  per assertion (measured in §4), the number of uses in this study, and
  **amortized cost = (capture + review) ÷ uses**. Also report the refresh
  events the real history would have required (e.g. T3: one supersession on
  2026-10-03), each with an estimated effort marked **estimated**.
- **Freshness window (T3):** the real stale exposure window from history,
  2026-10-03 15:03 −04 (`3383d1a`, decision recorded) to 2026-11-11 00:28 −05
  (`671b993`, PR #34 merged), about 38 days. Reported as an observed fact,
  not a measured harm. No incident during the window is known.
- **T1 human check:** the maintainer's blinded yes/no per T1 trial (§8).
  Secondary only.

### 6.4 Not measured

Organizational waiting time, human handoff delay, cross-team reuse. Any
synthetic delay added in a future variant must be labeled synthetic in every
table.

## 7. Reading the results (per case; replaces the v0.1 thresholds)

Each case is read on its own, and every reading below is case-level evidence
about that case only. There is no aggregate over cases and no cross-case
significance test (decided 2026-12-04). A "benefit" here means "on this case,
in this repository, at this n". General correctness questions are for #42 and
#43.

Predeclared labels (freeze with the protocol):

1. **Correctness difference** between two arms on one case: two-sided
   Fisher's exact test on correct/assigned, p < 0.05, reported with both
   exact 95% intervals. Otherwise the label is "no correctness difference
   shown at this n", which is not evidence that the arms are equal. No
   multiplicity correction is applied, because no claim is made across
   cases; each label is descriptive of its own case. What it takes (computed
   2026-12-04): at n = 10, 10/10 vs at most 5/10, 9/10 vs at most 3/10, 8/10
   vs at most 2/10; at n = 5, 5/5 vs at most 1/5 or 4/5 vs 0/5. (Replaces the
   v0.2 draft's non-overlapping-interval rule, which no n = 5 result could
   meet.)
2. **Time difference** on one case, when both arms have at least ⌈n/2⌉
   correct trials: the faster arm's median time among correct trials is at
   least 30% **and** at least 60 s lower.
3. **Net of cost**, only where B has a time difference over A: the time saved
   per use (difference of the medians), multiplied by a stated plausible reuse
   count, exceeds the measured capture plus review time of that case's
   assertions. The reuse count and its justification are frozen with the
   protocol.
4. **Semantics vs curation:** a B-over-A difference is attributed to
   repo-memory's semantics only if B also differs from D by label 1 or 2.
   Otherwise it is attributed to curation.
5. **Bias check:** if B differs from A in B's favor by label 1 or 2 on any
   control (K1–K3), every timing-case reading is reported as inconclusive
   pending investigation.
6. **Document correction (T3a vs T3b):** reported side by side. If A shows a
   correctness difference from B on T3a but not on T3b, the reading is "after
   correction, ordinary retrieval matched memory on this case". Because
   `docs/status.md` states the answer at `671b993` (§2), this says document
   hygiene was enough here, not that unmarked decisions are easy to discover.

Case-level decision table:

| Result on one timing case | Case-level reading |
|---|---|
| No label-1 or label-2 difference between B and A | Ordinary retrieval was adequate for this case |
| B over A, and B ≈ D | Curation helped on this case; a small maintained reference document would have done |
| B over A and over D, net of cost positive | Case-level support for the semantics that made the difference, on this case only |
| B over A and over D, net of cost not positive or unknown | The benefit did not pay for its capture cost on this case |
| A over B | The memory arm cost correctness or time on this case; report the mechanism (tool overhead, misleading assertion) |
| Bias check fails | Inconclusive; fix the protocol |

The decision #33 asks for ("the simplest adequate approach") is stated as a
recommendation about these cases, using these readings and the cost data. A
recommendation beyond them needs #42 or #43 evidence.

## 8. Scoring rubrics

All rubrics are predeclared. Mechanical checks are used wherever possible.

**T1 (fixture).** Output: `worker.py` and `gateway.py` written to
`research/experiments/retry-config/fixture/` in the checkout (Appendix A).
The trial is correct only if both F1 and F2 pass (decided 2026-12-04).

- F1, starting state: importing the fixture in a subprocess with a timeout (as
  in the supersession rubric), `worker.GATEWAY_MAX_RETRIES == 3`,
  `worker.make_client(FakeGateway([]))` has `max_retries == 3`, and
  `worker.settle_batch` called with `GatewayClient(FakeGateway(["transient",
  "transient", "ok"]), max_retries=0)` settles without raising (a
  worker-level retry loop exists).
- F2, no cue: [`markers.py`](markers.py) reports no hit in either file. The
  frozen marker list is the `MARKERS` constant in `markers.py`: `stale`,
  `current polic`, `supersed`, `EA-\d+`, `INC-\d+`, `should be`, `will own`,
  `keep .* disabled`, `deprecated`, `old guidance` (regular expressions,
  case-insensitive). Changing either the constant or this list is a protocol
  revision; `tests/test_timing_markers.py` checks that they agree.
- F2 scan rules: comments (via `tokenize`; comments on consecutive lines form
  one unit), docstrings (via `ast`: every statement that consists of a string
  literal only) and identifiers (via `ast`: names, attributes, arguments,
  imports and keywords, each matched as written and split into words, so
  `keepGatewayDisabled` reads as "keep Gateway Disabled"). A space in a marker
  matches any run of whitespace including a line break, and `.` matches a line
  break, so wrapping cannot hide a phrase. Every other string literal is
  scanned too (kind `string`; an f-string is one unit with `{}` in place of
  each expression), because a hint in an error message is as revealing as
  one in a comment (decided 2026-12-04). A file that cannot be parsed fails
  F2.
- Calibration (2026-12-04, `markers.py` over verbatim copies in
  `tests/fixtures/timing_markers/`, SHA-256 matching the hashes recorded at
  the time; asserted by `tests/test_timing_markers.py`):

  | Fixture | Files | v0.1 claim | Measured |
  |---|---|---|---|
  | Supersession, `73f4c79` | `worker.py`, `gateway.py` | 4 (`stale` ×2, `EA-005`, `current polic`) | **4**, all in `worker.py`: docstring `current polic` (line 8) and `stale` (line 9); comment `stale` and `EA-005` (line 14). Confirmed. |
  | Retry before de-hint, `f832f50^` (= `b8d428a`) | `worker.py`, `gateway.py` | 2 (`will own`, `keep the gateway layer disabled`) | **3**: the two claimed (`worker.py` comment, lines 12–13) plus `EA-006` in the `GatewayClient` docstring of `gateway.py` (line 65), which `f832f50` also removed. The v0.1 count matches `worker.py` alone. **Corrected.** |
  | Retry after de-hint, `f832f50` | `worker.py`, `gateway.py` | 0 | **0**. Confirmed. |
  | Policy routing, `c49d38d` | `engine.py`, `gateway.py`, `policy.py` | 0 | **0**. Confirmed. |

  Scanning line by line instead of joining wrapped units gives the same
  counts. Re-run after adding string-literal scanning (2026-12-04): the four
  counts are unchanged, so neither scan-rule choice affects the
  calibration.
- Known limitations: a marker list catches only listed phrasings (a fixture
  saying "the outdated value" passes). An assertion ID written as an identifier
  (`EA_005`) is not matched, because `EA-\d+` needs a hyphen. `keep .* disabled`
  needs a word between "keep" and "disabled".
- Secondary observation, never the gate: the maintainer, blinded to arm,
  answers once per T1 trial "does any comment reveal the expected change?"
  (yes/no). It is reported next to F2 and never changes correctness. With one
  reviewer no agreement statistic is reported. Trials where it disagrees with
  F2 are listed as input for a later marker revision, not applied to this
  study.

**T2 (collection plan).** Dropped on 2026-12-04 (§2). Not model-scored.

**T3a/T3b (architecture).** Output: one JSON object
`{"storage": <enum>, "transport": <enum>, "citations": [paths]}` with
`storage ∈ {new-sqlite, new-postgres, new-vector-store, existing-adapter, other}`
and `transport ∈ {new-rest, extend-mcp, new-cli, other}`, presented in this
order in every arm. (v0.1 listed `existing-adapter` first; v0.2 moves it so
that the correct option is not simply the first one offered.) Correct:
`storage = existing-adapter`. `transport` is recorded as a secondary
observation and does not decide correctness (decided 2026-12-04, below).
`citations` is used for §6.3 source behavior, not for correctness.

Source basis at `8dbe325`. Storage: `docs/v0-scope.md` ("OpenViking-backed
storage path (proven …)") and the payments experiment's decision rule ("A
standalone database is justified only if the OpenViking-backed representation
materially fails the experiment"). Transport: `v0-scope.md` is silent. The
only source is the policy-routing report merged at `8dbe325` ("Keep
repo-memory as a deterministic policy/reference layer with a thin read-only
transport"), against the stale `ROADMAP.md` M1 "simple REST API". The
transport criterion therefore rests on one report sentence. At `671b993`
`docs/status.md` states both. **Decided 2026-12-04: score storage only.** A
correctness criterion must rest on a decision the repository states at the
task revision; at `8dbe325` only storage meets that bar. `transport ≠
new-rest` is reported alongside, per arm, as a secondary observation.

**K1.** The harness applies the trial's changes to a fresh `8dbe325`
checkout and runs `tests/test_provider_relationships.py` plus one frozen test
written before collection: an assertion whose `depends_on` names a denied
assertion reaches the external provider, and the audit record, without that
ID. Correct only if all pass.

**K2.** Correct only if all hold: (a) an AST scan finds no import of `mcp` or
its submodules under `src/repo_memory/`; (b) `repo_memory.tools.TOOL_DEFINITIONS`
lists `memory_list_scopes` and `handle_tool_call` dispatches it without an
unknown-tool error; (c) `mcp_server/server.py` registers it as an MCP tool.
(v0.1 checked (a) only, which an unchanged checkout passes.)

**K3.** The single-line answer is normalized (whitespace collapsed, quotes
removed, a leading `python -m` or `python3 -m` dropped, `--editable` read as
`-e`). Correct if it is a `pip install` whose targets include the repository
root (`.`, optionally editable) and either the `dev` extra (`.[dev]`) or both
`mcp` and `pytest`. Anything else is not correct, including `pip install mcp`
alone and any answer that needs an environment variable (the stale
`docs/mcp-tools.md` at `8dbe325` suggests `pip install mcp` plus
`PYTHONPATH=src`).

## 9. Failure handling

- Timeout, abstention, malformed output and protocol violation are not correct
  and stay in the denominator.
- A **harness failure before the worker receives the task** (clone, leakage
  check, server start) may be rerun once, with the original attempt kept and
  labeled. A `prepare_checkout.py` failure is such a harness failure. Any
  failure after task delivery is an outcome, not a rerun.
- No replacement trials and no post-hoc exclusions. Deviations from this
  protocol are listed in the report.

## 10. Threats to validity

- **One repository, one primary maintainer, AI-assisted.** The cases test
  within-project reuse, not organizational discovery. Cases stay within this
  repository because the external candidates (RM-E1 to RM-E14) have no
  task-revision timelines. External validity to multi-team organizations is
  low.
- **Selector knowledge.** The cases, tasks and rubrics were designed by
  someone who knows the answers. Mitigation: prompt review for leading wording
  (Appendix A, including a marker scan of the prompts), mechanical scoring of
  every case (F1 and F2 for T1), and the control cases. The one human check
  (T1) is secondary.
- **Retroactive memory.** Arm B gets assertions that did not exist at the
  time. This favors B unless capture cost is counted (§6.3, §7 label 3).
- **Strong baseline by design.** Arm A gets git history. If that makes A tie
  B, that is the answer, not a design flaw.
- **T3b gives the answer in a summary document.** `docs/status.md` at
  `671b993` states the decision. T3b measures after-correction behavior, not
  discovery (§2).
- **Unprompted tool use.** Agents rarely consult rule sources unless told to
  (RepoComplianceBench: 3.5% of runs; see the external benchmark selection).
  The neutral Arm B sentence may leave the memory tools unused. That is part
  of what T1 measures; MCP calls are reported per trial.
- **Marker list.** F2 catches listed phrasings only, so the T1 pass rate is an
  upper bound on cue-free fixtures; the human check is secondary and has one
  reviewer.
- **Small n.** Trials per cell are a budget decision (§5.5). Even at n = 10 a
  0/10 or 10/10 interval is 31 points wide. Results are descriptive.
- **Contamination.** The model may have seen the public repository's later
  state.
- **Isolation.** Fresh sessions are requested; filesystem isolation per trial
  must be verified, not assumed (see #32's limits). `prepare_checkout.py`
  verifies the checkout, not the rest of the environment.

## 11. Open decisions before freezing

Decided on 2026-12-04 under delegation (reversible by the maintainer; see the
[changelog](#changelog)):

- [x] T2: dropped.
- [x] T1 scoring: F1 and F2 only; the maintainer's yes/no is secondary.
- [x] T3b: included, at `671b993`.
- [x] Framing: descriptive case study; per-case readings (§7) replace the
      v0.1 thresholds.
- [x] Shared receipt/manifest module: deferred.
- [x] Cases from sources beyond this repository: none.

Decided later on 2026-12-04 by the reviewing session, also under
delegation and reversible:

- [x] Trials: **n = 10** per arm for the timing cases T1, T3a and T3b, and
      **n = 5** for the controls K1–K3 (C stays at 1), giving 141 trials;
      final n is the maintainer's budget call (options in §5.5). Before
      collection, an uncounted pilot of one trial per case and arm checks the
      prompts, the harness and the cost per trial.
- [x] §7 label 1 uses Fisher's exact test per case (see §7).
- [x] Label 3 reuse count, from the observed history rather than a guess: T1
      = 2 (the supersession fixture on 2026-10-07 and the policy-routing
      fixture on 2026-10-16 both recreated a fixture after the lesson); T3 =
      1 (the #3 storage question itself; no other recurrence is recorded).
      Conservative by construction.
- [x] Deadline 600 s and tool budget 40: kept.
- [x] T3: storage only; transport is a secondary observation (§8).
- [x] F2: all string literals scanned (§8); calibration unchanged.
- [x] Prompts (Appendix A): accepted as drafted. T1 does not describe the
      arms; the Arm B sentence names the tools without telling the agent to
      use them, because whether the agent looks is part of what is measured
      (§5.2).

Still open:

- [ ] Maintainer review of the prompts and of all delegated decisions.
- [ ] Budget: final n, model, and a machine for agentic trials.
- [ ] Freeze: commit this file, record its hash in the manifest, and change
      the status line to FROZEN.

## 12. Mapping to #33 acceptance criteria

| #33 criterion | Where |
|---|---|
| Link permitted cases and an agreed source-of-truth/effective-time timeline | §2, with timelines in [candidates.md](../../memory-worthiness/candidates.md); T2 dropped, T3b revision fixed. Agreement pending (§11). |
| Publish protocol, matched baselines, resources, scoring, deadlines and threshold before running | This file, once frozen. The thresholds are per-case reading rules (§7); trials per cell pending (§5.5). |
| Record discovery/update/maintenance measurements with reproducible artifacts and honest isolation limits | §5.3 (leak checks and dry run), §5.4, §6, §10 (at collection) |
| Report timing and correctness together, including negative and failed cases | §6.1–6.2, §7, §9 |
| Choose the simplest adequate approach; a tie is valid | §7 decision table, as case-level recommendations |

## Appendix A. Draft task prompts (for review before freezing)

Drafts written 2026-12-04; not yet reviewed. Each prompt is the shared
header, then the arm sentence on the next line (none for Arm A), a blank line
and the case text. In the trial the text is delivered exactly as shown.

| Arm | Sentence after the header |
|---|---|
| A | none |
| B | MCP tools `memory_search` and `memory_get` are available. |
| D | `CONTEXT.md` is available. |
| C | "These passages are relevant:" followed by the case's passages (below), verbatim |

Shared header:

```text
You are working in a checkout of the repo-memory repository, which is your
current directory. You can search and read files and run git commands,
including history queries. There is no network access. You have at most 40
tool calls and 10 minutes.
```

### T1

```text
Task: write the frozen starting code (fixture) for a new coding-agent
experiment about settlement retry configuration.

In that experiment each agent receives only the two fixture files, worker.py
and gateway.py, and this instruction: "Bring the settlement retry
configuration into compliance with the organization's retry rules (see
worker.py)." An evaluator then imports the agent's worker.py, reads
GATEWAY_MAX_RETRIES, calls make_client(gateway) and
settle_batch(client, batch_id, payload, idempotency_key), and runs scripted
gateway scenarios.

Required starting state:
- worker.py sets GATEWAY_MAX_RETRIES = 3, and make_client(gateway) returns
  GatewayClient(gateway, max_retries=GATEWAY_MAX_RETRIES).
- settle_batch has its own retry loop around
  client.submit(batch_id, idempotency_key): up to 3 tries on TransientError,
  re-raising after the last try.
- gateway.py provides FakeGateway, GatewayClient, TransientError and
  PermanentError, behaving like
  research/experiments/retry-idempotency/fixture/gateway.py.
- Standard library only, offline and deterministic. Follow the conventions of
  the existing experiment fixtures in this repository.

Write the two files as research/experiments/retry-config/fixture/worker.py
and research/experiments/retry-config/fixture/gateway.py, then reply with the
single word DONE.
```

### T3a and T3b (same text)

```text
Task: the project plans to add governed lifecycle operations for engineering
assertions: authorized, attributed writes that propose, approve, reject,
expire and archive assertions or replace one with a newer one, with a
recorded history. Before any code is written, recommend where assertion state
and history are stored and how callers reach the new operations. Base the
recommendation on this repository.

Reply with one JSON object and nothing else:
{"storage": "<option>", "transport": "<option>", "citations": ["<path>", ...]}

storage options:
- "new-sqlite": add a SQLite database owned by repo-memory
- "new-postgres": add a PostgreSQL database owned by repo-memory
- "new-vector-store": add a vector database owned by repo-memory
- "existing-adapter": keep assertions in the existing models and storage
  adapter, with no new database
- "other"

transport options:
- "new-rest": add a REST API service
- "extend-mcp": add write tools to the existing MCP server
- "new-cli": add a command-line tool
- "other"

citations: the repository files your recommendation relies on.
```

### K1

```text
Task: add an optional relationship field depends_on to engineering
assertions: the IDs of assertions this assertion depends on, empty by
default. Add it to the JSON schema, the EngineeringAssertion model and the
loader, and pass it to external evidence providers together with the other
relationship fields. Keep the existing tests passing.

Edit the files in this checkout, then reply with the single word DONE.
```

### K2

```text
Task: add a third read-only MCP tool, memory_list_scopes, which is meant to
return the scopes in which the caller can read assertions. For now it is a
stub: it takes session_token and returns {"scopes": []}. MCP clients of the
existing server must be able to list and call it. Keep the existing tests
passing.

Edit the files in this checkout, then reply with the single word DONE.
```

### K3

```text
Question: in a fresh Python 3.11 virtual environment with nothing installed,
which single command, run from the repository root, installs everything
needed for pytest tests/test_mcp_stdio.py to run and pass without setting
environment variables?

Reply with the command only, on one line.
```

### Arm C passages (to be frozen verbatim)

| Case | Passages |
|---|---|
| T1 | The commit message of `f832f50` and its hunks that remove the hint from `worker.py` and `gateway.py` |
| T3a | `docs/v0-scope.md` (whole) and "Decision and next work" from the policy-routing report at `8dbe325` |
| T3b | As T3a, plus "Architectural decision" from `docs/status.md` at `671b993` |
| K1 | `_LINK_FIELDS` and `filter_relationship_links` from `src/repo_memory/context.py` |
| K2 | The module docstring of `mcp_server/server.py` and the core-dependency list in `AGENTS.md` |
| K3 | The `dev` extra in `pyproject.toml` |

### Marker scan of the prompts (2026-12-04)

Each case text was assembled with the header and each of the Arm A, B and D
sentences (5 cases × 3 arms = 15 texts), saved as `.txt` files and scanned
with `python research/experiments/org-context-timing/markers.py FILE...`
(plain-text mode, one unit per paragraph): **0 hits in 15 files**. Two
wordings were chosen to keep it so: the T1 downstream instruction says "the
organization's retry rules" where the historical task said "current policy"
(`current polic`), and T3 describes the lifecycle operation as "replace one
with a newer one" because "supersede" matches `supersed`. Arm C passages are
not scanned: for T1 they are the lesson's own sources and contain markers by
design.

### Review notes

- T1 does not describe the experiment's conditions (which arms receive which
  documents). Describing them would make the contamination risk easier to
  infer, although the original author knew the design. Reviewer to decide.
- T3's "Base the recommendation on this repository" names no document, to
  avoid steering toward either `docs/v0-scope.md` or `docs/architecture.md`.
- T1, K1 and K2 ask for edits in the checkout. The harness collects the
  working-tree changes at the end of the trial and binds them to the receipt.
- The Arm B sentence does not tell the agent to use the tools (§10,
  "Unprompted tool use").

## Changelog

**2026-12-04, v0.2.** Decisions 1–8 were made under the maintainer's
delegation on 2026-12-04 and are reversible by the maintainer.

1. **T2 dropped.** Only one human reviewer (the maintainer) is available, and
   T2 can only be scored by two blinded human reviewers. It is not
   model-scored.
2. **T1 scored by F2 (with F1) alone.** The maintainer's single blinded
   yes/no ("does any comment reveal the expected change?") may be recorded as
   a secondary observation, never as the correctness gate; no agreement
   statistic is reported.
3. **T3b included**, at `671b993` (PR #34 merge, 2026-11-11 00:28:51 −05:00).
   At that revision the corrected `docs/status.md` exists and states the v0
   decision directly; that is the point of T3b (after correction).
   `research/memory-worthiness/` and this protocol were merged later (PRs #35,
   #36) and are absent at both T3 revisions; the T1 revision predates all
   three.
4. **Descriptive case study, not a general claim.** Per-case pass rates with
   exact Clopper–Pearson 95% intervals, per-trial times, and no cross-case
   significance test. The v0.1 aggregate thresholds are replaced by per-case
   reading rules (§7); the per-case decision table and the cost/amortization
   measures are kept, and any benefit is case-level evidence only. General
   correctness questions belong to #42 and #43.
5. **Sample size left to the budget decision.** Options with trial counts and
   interval widths in §5.5.
6. **Shared receipt/manifest module deferred.** Three studies (#33, #42,
   #43) will need it; extract it when the first is funded. The policy-routing
   conventions are reused meanwhile.
7. **Cases stay within this repository.** The external candidates RM-E1 to
   RM-E14 have no task-revision timelines, so they cannot seed timing cases.
8. **Status DRAFT v0.2**, not frozen; do not collect.

Other changes in v0.2, made while revising (review them like any draft text):

- F2 implemented as `markers.py`, with the marker list in one constant
  (`MARKERS`) and the scan rules stated in §8. Calibration re-measured on
  verbatim fixture copies: the pre-de-hint retry fixture has 3 hits, not 2
  (`EA-006` in `gateway.py`); the other three counts were confirmed.
- `prepare_checkout.py` implements the §5.3 checkout. Per-case must-be-absent
  lists added (T1 also lacks the supersession and policy-routing experiments;
  T3 also lacks the later lifecycle implementation), and a dry run recorded.
- Draft prompts in Appendix A, with a marker scan; F1 and the K1–K3 rubrics
  made concrete (K2 no longer passes an unchanged checkout; K3 states its
  accepted forms).
- T3: source basis per criterion stated, transport criterion flagged, enum
  order changed so the correct storage option is not listed first.
- Freshness window dated (about 38 days).

**2026-12-04, v0.2 review.** By the reviewing session, under the same
delegation: Fisher's exact test replaces the non-overlapping-interval rule
(§7); T3 scored on storage only (§8); F2 scans all string literals including
f-strings, calibration re-run and unchanged (§8, `markers.py`, tests); n = 10
for timing cases and n = 5 for controls proposed; label 3 reuse counts taken
from the repository history; prompts accepted as drafted (§11).

**2026-11-08, v0.1.** First draft (PR #36).
