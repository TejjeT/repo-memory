# External benchmark study: protocol (issue #42)

**Status: DRAFT v0.2 (2026-12-28); not frozen; do not collect.** No model has
been called. v0.2 records what the released data and harness contain; see
[Release check](#release-check-2026-12-28). Written by an AI assistant under the maintainer's delegation;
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

**Experience text: open, blocks the freeze.** The benchmark's frozen verified
experience is **not in the release** (see
[Release check](#release-check-2026-12-28)), so `inject` cannot use it as v0.1
assumed. Options, in order of preference:

1. Obtain the frozen records from the benchmark's authors. `inject` then means
   what the paper means by it.
2. Build our own: pick one earlier trajectory per target with a fixed
   retriever, distil it once with a pinned model into the paper's four fields
   (bug class, root cause, fix pattern, reusable lesson), then freeze and
   hash. This text is **distilled, not verified**: nobody has shown it helps.
   Primary contrast 1 would then ask "does distilled history help?", and the
   paper's memory-system rows, not its verified-experience rows, are the
   closest comparison. Distillation calls are an extra, separately reported
   cost.

The harness's bundled `demo` method is a word-overlap teaching example, which
its own documentation says "does not represent the results of any real memory
system". It is used here for plumbing checks only, never as an arm.

**Not included:**

- **Mneme.** It stores architectural decision rules, not task experience, so
  there is no equivalent input. A fair Mneme comparison belongs in a
  decision-applicability evaluation; Mneme's own O1A scenarios (100
  human-reviewed decisions from five public repositories, noted in the
  [landscape update](../../landscape-update-2026-12.md)) are a candidate.
- **A 2×2 of format × channel** (raw text vs assertion, instruction vs tool).
  It would separate representation from channel, at twice the cost. A later
  study, if `inject` and `tool` differ.

## Release check (2026-12-28)

Read: dataset revision `11164976` (all 3,634 trajectories and `test.parquet`,
SHA-256 `22238743…feebb98`) and the harness at `faf7546`. No model was called
and no task image was run.

| Question | Finding |
|---|---|
| Does `meta` carry the verified experience? | **No.** For all 111 targets it holds only `llm_metadata` (task-quality annotations), modified file and line counts, and PR author, labels and URL. |
| Is it elsewhere in the release? | **No.** Apart from the trajectories, the dataset holds only the targets file, the card and two images. The harness ships only the `demo` method. |
| Does every target have usable history? | Yes. Earlier trajectories per target: minimum 1, median 14, maximum 247. Ten targets have three or fewer. |
| Is the target's own trajectory present? | Yes, for all 111. The filter matters. |
| Do the harness's leak checks pass? | Yes. Stage 1 with `demo` succeeded for 111 of 111 targets, feeding 3,858 earlier trajectories. No target's `patch`, `test_patch` or `pr_description` appeared whole in fed history or retrieved text. One 81 MB trajectory (`qiskit__qiskit-terra-8741`) was skipped by the default size cap. |

Stage 1 ran on Python 3.13 with pandas 3.1.2 and pyarrow 27.0.0, not the
versions the harness pins (`pandas<=2.2.3`, `pyarrow<=17.0.0`), because the
pinned set failed to install on this Python. Counted runs should use the pins.

Harness behaviour that conflicts with this protocol unless handled:

- **`run.log` contains the API key.** `run_agent.py` writes the full command,
  including `api_key`, to every run's log. Redact before storing or publishing
  any artifact.
- **Seeds are labels.** The seed number names the output directory; it is not
  passed to the agent or the model. Repeats are independent samples, not
  reproducible or matched draws, so "paired by seed" below means paired by
  repeat index only.
- **`--skip-existing` reruns** any run that ended abnormally, which breaks the
  one-attempt rule. Do not use it.
- **Defaults:** temperature 0.5, 250 steps, $3 cost limit per run. A run that
  hits the cost limit counts as unresolved, so the limit is part of the
  design. Confirm that the chosen model accepts a temperature setting and that
  the agent knows its price; otherwise the cost limit may not work.
- **The `tool` arm does not exist in the harness.** Memory can only be injected
  into the prompt. The `memory_search` command is ours to build and test.

## Leakage controls

- The history folder for each repository **contains the target's own solved
  trajectory**. Only earlier issues (smaller trailing number in `instance_id`)
  may be fed to any arm; the harness enforces this. Verify it for every
  target and record the check.
- The target's `patch`, `test_patch` and `pr_description` must not appear in
  any memory text (the harness's "gold red line"). Scan the frozen experience
  text for them before collection. `FAIL_TO_PASS` test names are not a usable
  leak signal: the harness's authors found them 167 times in legitimate
  earlier history, across 42 targets. The scan matches whole fields only, so
  it would miss a paraphrased or partial leak.
- Fresh sandbox per run; no network inside the sandbox unless the harness
  requires it for dependency installation, recorded either way.
- Model-training contamination is possible: targets are public pull requests.
  It affects all arms equally but inflates `base`.
- **Selection favours memory.** Targets were kept only when memory-off scored
  below 4/4 and an injected experience improved the reference solver
  (`deepseek-v4-flash`). A gain here describes these selected tasks, not
  repository work in general.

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

The paper's own intervals agree. With four repeats, its five
verified-experience intervals have half-widths of 4.2 to 5.8 points, which
implies 80% power only for differences of about 6 to 8 points. Two repeats
would raise that to at most about 8 to 12 (the upper bound assumes all variance
is between repeats). The largest gain it reported was 4.5 points. **`inject` −
`base` is therefore likely to be inconclusive at either size**, unless the
chosen model behaves very differently. More repeats cannot fully fix this: the
number of targets is fixed at 111.

Analysis: paired difference with a cluster bootstrap over targets (95%
interval). Pre-declared reading for each primary contrast:

- interval excludes 0: a difference of that sign;
- interval within ±5 points: equivalent within the margin (unlikely to be
  reachable at this size; report it if so);
- otherwise: inconclusive at this size.

Runs: 4 arms × 111 targets × 2 seeds = 888 agent runs per model; 666 without
`distractor`.

**Cost.** v0.1 borrowed a per-run figure from another benchmark. VibeMemBench
reports its own memory-off usage: 1.56–4.06 million input and 15–55 thousand
output tokens per run. At Claude Sonnet 5.6 list prices on 2026-12-28 ($2
input, $2.50 cache write, $0.10 cache read, $10 output per million tokens;
[pricing](https://platform.claude.com/docs/en/about-claude/pricing)), using
1.5–4.06 million input and 15–60 thousand output tokens:

| | Per run | Pilot (40 runs) | Full study (888 runs) |
|---|---|---|---|
| 90% of input read from cache (assumed) | $0.66–$1.98 | $26–$79 | $590–$1,760 |
| No caching | $3.15–$8.72 | $126–$349 | $2,800–$7,740 |

The 90% is an assumption, not a measurement, and token counts come from other
models. Whether the harness's agent uses prompt caching with the chosen model
decides which row applies; check it on the first pilot run. Docker host time is
extra.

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
- **Model(s) and budget** (maintainer). No spending is approved.
- **Experience text source.** Resolved as a question on 2026-12-28: the release
  does not carry it. Choose between asking the authors and distilling our own
  (see "Experience text" above).
- **MemDev-Bench** (555 tasks with relevance-annotated histories) would be a
  stronger benchmark for the harm question, but no data release was found on
  2026-12-04. Revisit if it appears.
