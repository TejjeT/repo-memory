# External Benchmark Follow-up: Data Availability

Issue #39. Observed 2026-12-03. Read-only checks; no benchmark was run and
nothing was installed. Follows
[external-benchmark-selection.md](external-benchmark-selection.md).

## SWE-ContextBench (recommended in the selection note)

- **No release link found.** The paper text says "we release SWE-ContextBench
  Lite", but neither the arXiv HTML (v3) nor the abstract page links any code
  or data repository. The only GitHub links in the paper are to the memory
  frameworks it compared (OpenViking, LangMem, Supermemory) and a templated
  `https://github.com/<repo>.git` inside its run configuration.
- A web search found no official GitHub or Hugging Face release. Hugging Face
  results named "ContextBench" belong to a **different** benchmark
  ([arXiv 2602.05892](https://arxiv.org/abs/2602.05892)), not this one.
- The paper itself is CC BY 4.0. A data licence is unknown because no data was
  found.

**Consequence:** the recommendation cannot be acted on until the authors are
asked for the data, or the 99 related tasks are reconstructed from the paper's
description (SWE-Bench Lite instances plus human-selected relations), which
would be a reconstruction, not the benchmark.

## VibeMemBench (fallback)

- **Code:** [AlibabaResearch/DAMO-ConvAI, `VibeMemBench/`](https://github.com/AlibabaResearch/DAMO-ConvAI/tree/main/VibeMemBench),
  repository commit `faf7546` (2026-10-19). The `VibeMemBench/` folder carries
  its own Apache-2.0 licence; the parent repository is MIT.
- **Harness:** `scripts/run_agent.py`, `run_memory.py`, `run_eval.py`, a
  `memory_interface.py` contract (`CONTRACT.md`) for plugging in a memory
  system, and `docker_pool.py`. The README states Python 3.12+, pandas,
  pyarrow, PyYAML, an agent installed at a pinned commit, and Docker for every
  target's sandbox image.
- **Data:** the README says the 111 targets and 3,634 trajectories are
  distributed on Hugging Face as `Tongyi-ConvAI/VibeMemBench`, but its own
  dataset badge reads "HuggingFace coming soon" with a TODO comment.
  **Update 2026-12-04:** with huggingface.co allowed, the dataset API shows it
  is public and not gated: revision `11164976b4f920cdb0d0cd570ca572e49acea1e8`
  (created and last modified 2026-10-19), Apache-2.0, `test.parquet` (111
  targets) plus 3,634 trajectories in nine languages. The badge is stale. File
  downloads redirect to `us.aws.cdn.hf.co`, which is still blocked here, so
  the targets file itself was not read. The dataset card warns that each
  repository's history folder includes the target's own trajectory; only
  earlier issues may be fed.
  **Update 2026-12-28:** the file host is now reachable and the full dataset
  was read. It does **not** include the paper's frozen verified experience, and
  the harness does not ship it either. Every target has at least one earlier
  trajectory, and the harness's leak checks pass on all 111. Details are in the
  [protocol's release check](../experiments/external-benchmark/PROTOCOL.md#release-check-2026-12-28).
- Per-target licences are recorded in a `license` column of the dataset
  (README), so reuse terms may vary by target.

**Interpretation:** VibeMemBench is the more runnable of the two, because it
publishes a harness with a defined memory-plugin contract. It needs Docker and
the dataset; neither is available in this session as configured.

## Mneme as an experiment arm

Not checked in this pass. Installing and running `mneme-hq` (which depends on
an LLM SDK) was declined by this session's permission check, and it was not
attempted another way. The maintainer should decide whether to allow it; the
plan is to install it into an isolated virtual environment and run only its
offline commands, recording the version.

## Needed before #42 can be frozen

1. ~~Ask the SWE-ContextBench authors for the data, or switch the
   recommendation to VibeMemBench.~~ Switched to VibeMemBench on 2026-12-04;
   see the [draft protocol](../experiments/external-benchmark/PROTOCOL.md).
2. ~~Allow `huggingface.co`.~~ Done 2026-12-04. Decide where Docker-based
   runs happen (this session has the Docker client but no daemon).
3. Mneme is excluded from #42 (it stores decision rules, not task
   experience); a decision-applicability comparison is a separate study.
