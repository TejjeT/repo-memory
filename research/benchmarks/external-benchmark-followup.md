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
  dataset badge reads "HuggingFace coming soon" with a TODO comment. Whether
  the dataset is public could not be checked: **huggingface.co is refused by
  this environment's network proxy.**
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

1. Ask the SWE-ContextBench authors for the data, or switch the recommendation
   to VibeMemBench.
2. Allow `huggingface.co` for this environment (to confirm the VibeMemBench
   dataset is public and fetch it), and decide where Docker-based runs happen.
3. Decide whether to install Mneme for evaluation.
