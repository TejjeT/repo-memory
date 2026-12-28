# External benchmark study: protocol (issue #42)

**Status: DRAFT v0.1 (2026-12-04); not frozen; do not collect.** No model has
been called. Written by an AI assistant under the maintainer's delegation;
every design choice below is open to change before freezing. Numbers are
design targets, not results.

## Why this study, and what it cannot show

Earlier repo-memory trials used three runs per arm on four synthetic tasks and
tied ([docs/status.md](../../../docs/status.md)). Published studies indicate
that about 100 tasks cannot detect effects of a few points
([external-benchmark-selection.md](../../benchmarks/external-benchmark-selection.md)).
This study moves to a public benchmark with executable tests, chosen by
someone else, at a size that can detect large effects.

**What the benchmark can and cannot exercise.** VibeMemBench's memory is the
history of earlier solved issues in the same repository. It has no
organizational scope, no exceptions, no lifecycle and no access control, and
its harness already enforces same-repository scope and earlier-issues-only
causality. repo-memory's resolution semantics therefore have nothing to act on
here; they are tested by the distractor experiment (#43). This study measures
two things that do generalize to any memory layer, repo-memory included:

1. **Does verified experience help a frontier coding model?** VibeMemBench's
   authors omitted proprietary frontier models for budget reasons and could
   not separate their gains (1.1–4.5 points) from zero at 111 targets.
2. **Does the delivery channel matter?** repo-memory, Mneme, OpenViking and
   most memory layers reach agents as tool output. A recent study found that
   coding agents follow an instruction file over contradicting code 90.1% of
   the time and attributes it to the channel: instructions outrank tool output
   ([arXiv 2610.30571](https://arxiv.org/abs/2610.30571)). Agents also rarely
   go looking for rules unprompted (3.5% in RepoComplianceBench,
   [arXiv 2607.26819](https://arxiv.org/abs/2607.26819)).

A tie, or a result that favours injection over a tool, is a valid and useful
outcome.

## Benchmark

| Item | Pinned value |
|---|---|
| Dataset | [`Tongyi-ConvAI/VibeMemBench`](https://huggingface.co/datasets/Tongyi-ConvAI/VibeMemBench), revision `11164976b4f920cdb0d0cd570ca572e49acea1e8` (2026-10-19), Apache-2.0; verified public and ungated on 2026-12-04 |
| Targets | `test.parquet`: 111 targets from 90 repositories, 9 languages, SWE-bench format |
| History | 3,634 earlier-issue trajectories under `history/` |
| Harness | [AlibabaResearch/DAMO-ConvAI `VibeMemBench/`](https://github.com/AlibabaResearch/DAMO-ConvAI/tree/main/VibeMemBench) at `faf7546`, Apache-2.0; agent installed at the README's pinned commit |
| Outcome | Resolved: every `FAIL_TO_PASS` and `PASS_TO_PASS` test passes in the target's Docker image |

Per-target upstream licences vary (MIT 45, Apache-2.0 29, project-specific 20,
BSD-3-Clause 10, MIT-0 5, per the dataset card). Raw trajectories and patches
from this study are kept out of this repository unless the target's licence
allows redistribution.

## Arms

All arms use the same model, agent, tools, sandbox image, step and token
budget, and seeds. Only the memory condition differs.

| Arm | Memory condition | Channel |
|---|---|---|
| `base` | none (the harness's matched baseline) | none |
| `distractor` | the harness's fixed everyday passage, same injection rule | instruction (control for "any text helps") |
| `inject` | the experience text for each target, in the harness's `<relevant_experiences>` block | instruction |
| `tool` | the **same** experience text, not injected; available through a `memory_search` shell command in the sandbox that returns it, served from Engineering Assertions through repo-memory's tool layer; the task prompt adds one fixed sentence saying the command exists | tool output |

`inject` and `tool` carry identical text per target, so their difference is the
channel (and whether the agent calls the command at all), not the content. In
the `tool` arm each experience record becomes one assertion with
`scope.repository` set to the target repository and provenance pointing at the
history trajectory id. The text is not rewritten.

**Experience text.** Use the benchmark's frozen verified experience per target
if the released data carries it (the card describes a hidden `meta` column of
construction annotations; this could not be read from this environment
because the file host was blocked). Otherwise, use the experience the
harness's reference memory plugin returns for each target under its causality
filter, generated once and frozen before collection.

**Not included:**

- **Mneme.** It stores architectural decision rules, not task experience, so
  there is no equivalent input. A fair Mneme comparison belongs in a
  decision-applicability evaluation; Mneme's own O1A scenarios (100
  human-reviewed decisions from five public repositories, noted in the
  [landscape update](../../landscape-update-2026-12.md)) are a candidate.
- **A 2×2 of format × channel** (raw text vs assertion, instruction vs tool).
  It would separate representation from channel, at twice the cost. A later
  study, if `inject` and `tool` differ.

## Leakage controls

- The history folder for each repository **contains the target's own solved
  trajectory**. Only earlier issues (smaller trailing number in `instance_id`)
  may be fed to any arm; the harness enforces this. Verify it for every
  target and record the check.
- The target's `patch`, `test_patch`, `pr_description` and `FAIL_TO_PASS`
  values must not appear in any memory text (the harness's "gold red line").
  Scan the frozen experience text for them before collection.
- Fresh sandbox per run; no network inside the sandbox unless the harness
  requires it for dependency installation, recorded either way.
- Model-training contamination is possible: targets are public pull requests.
  It affects all arms equally but inflates `base`.

## Outcomes

**Primary:** resolved / assigned per arm. Every scheduled run counts;
timeouts, crashes and harness failures after the task is delivered are
unresolved.

**Primary contrasts** (paired by target and seed):

1. `inject` − `base`: does verified experience help this model?
2. `tool` − `inject`: does delivering the same text as a tool cost anything?

**Secondary:**

- `distractor` − `base`: does any injected text change outcomes?
- **Harm:** targets resolved in `base` but not in the arm. MemDev-Bench found
  memory harms 4.8–9.9% of otherwise solvable tasks, mostly when agents reuse
  it without reassessing applicability
  ([arXiv 2610.27524](https://arxiv.org/abs/2610.27524)).
- In `tool`: whether `memory_search` is called at all, and when.
- Steps, tokens, wall time, cost per run.

## Sample size and decision rule

111 targets × 2 seeds per arm gives 222 target-seed pairs per contrast,
clustered by target. For a paired binary outcome with 20% discordant pairs, a
10-point difference needs about 155 independent pairs at α = 0.05 two-sided and
80% power (McNemar normal approximation); clustering raises that, so this
study can detect differences of roughly 10 points or more, not the 1–4 point
gains VibeMemBench reported. That is stated in advance.

Analysis: paired difference with a cluster bootstrap over targets (95%
interval). Pre-declared reading for each primary contrast:

- interval excludes 0: a difference of that sign;
- interval within ±5 points: equivalent within the margin (unlikely to be
  reachable at this size; report it if so);
- otherwise: inconclusive at this size.

Runs: 4 arms × 111 targets × 2 seeds = 888 agent runs per model; 666 without
`distractor`. As an order of magnitude only, SWE-ContextBench reported
$0.53–$0.72 per instance for Claude Code on SWE-bench Lite tasks
([arXiv 2602.08316](https://arxiv.org/abs/2602.08316)), which would put 888
runs at roughly $470–$640 per model, plus Docker host time. The real figure
depends on the model and must come from the pilot.

## Pilot and freeze gate

Before freezing: run 10 targets × 4 arms × 1 seed (40 runs, not counted).
Check that every image builds and its tests run, that the `tool` command works
inside the sandbox and is logged, that the leakage scans pass, and measure
cost per run. Then freeze this file, record its hash, the dataset revision and
the frozen experience file hashes in the manifest, and change the status line.

## Evidence standard

As in #43 ([`collect.py`](../distractor/collect.py)): frozen manifest with
input and code hashes; seeded schedule; one attempt per run; receipts written
at capture time; no reruns, replacements or post-hoc exclusions; mechanical
scoring by the benchmark's own evaluator. The shared receipt module is
extracted when this or #43 is funded, whichever comes first.

## Blockers and decisions needed

- **A Docker host.** Every target runs in its own image. This cloud session
  has the Docker client but no daemon.
- **Model(s) and budget** (maintainer).
- **Experience text source:** confirm whether the released `meta` column
  carries the frozen verified experience. Reading the 1 MB targets file needs
  the Hugging Face file host `us.aws.cdn.hf.co` (blocked here) or a download
  elsewhere.
- **MemDev-Bench** (555 tasks with relevance-annotated histories) would be a
  stronger benchmark for the harm question, but no data release was found on
  2026-12-04. Revisit if it appears.
