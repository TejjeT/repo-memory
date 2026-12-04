# Supersession Options for Issue #41

Run 2026-12-03 with [`supersession_options.py`](supersession_options.py); raw
output in [`results/supersession-options.txt`](results/supersession-options.txt).
Synthetic and model-free, on the same generator as the
[delivery ablation](README.md). **The engine was not changed by this
measurement.** Each option is a post-filter on the resolver as it stood on
2026-12-03, so these numbers show what each choice would do, not code ready to
merge.

**Outcome (2026-12-04):** option A was adopted in the engine, with one
refinement (only readable, applicable links that were themselves superseded
carry a chain); the hidden-successor position (no read-time suppression) was
kept and documented. Because the engine now includes the rule, rerunning this
script today shows "shipped" equal to A. The recorded output was produced at
commit `d0e7189`.

## Options measured

| Option | Behaviour | Reveals hidden information? |
|---|---|---|
| Shipped | An assertion is removed only if an **active, readable** successor names it | No |
| A: transitive | Follow supersession links through inactive successors the caller **can read** (approved → superseded → current) | No |
| B: suppress via hidden | A, and also follow successors the caller **cannot read** | Yes: guidance disappears without a visible reason |

Option (c) in #41, an explicit "restricted guidance exists" marker, would
deliver what A delivers plus a marker in exactly the queries where B differs
from A, so its exposure is the "observable" count below.

## Results (16 systems, k = 5, seeds 0–4)

| Case | n | Shipped clean % | A clean % | B clean % |
|---|---|---|---|---|
| All queries with the governing assertion visible, original assumptions | 1,875 | 97.2 | 99.0 | 100.0 |
| Same, calibrated to real revision rates (89% unmarked) | 1,910 | 99.7 | 99.9 | 100.0 |
| Broken chain, original assumptions | 54 | 3.7 | 64.8 | 83.3 |
| Hidden successor, original assumptions | 41 | 2.4 | 2.4 | 31.7 |

In the hidden-successor case, B turns stale guidance into nothing: misleading
deliveries drop from 63.4% to 0%, and "missed" rises from 4.9% to 68.3%.

**Exposure of option B (or the marker):** B delivers something different from
A in 285 of 1,033 uncleared queries under the original assumptions, and 47 of
1,032 with calibrated rates. Each such difference can tell a caller that
restricted guidance exists in their topic.

## What this suggests (interpretation)

- **Option A is close to free.** It needs no access to hidden data, reveals
  nothing, and fixes most broken chains (3.7% → 64.8% clean). It does not help
  with hidden successors at all, and the remaining broken-chain failures are
  chains that pass through a revision the caller cannot read.
- **Hidden successors are a genuine trade-off**, not a bug. Fixing them means
  telling a caller that something exists they cannot see, in roughly 5% of
  uncleared queries at calibrated rates. That is a policy decision about
  non-interference, and it belongs with #44's survey.
- **The practical stakes are small at real rates.** With calibrated revision
  rates, the shipped engine is already 99.7% clean, and broken chains and
  hidden successors appear in fewer than ten queries out of 2,000. The cases
  matter for correctness of the contract more than for average delivery.
- Governed writes (`docs/lifecycle.md`) already prevent new broken chains:
  approving a successor marks its predecessor superseded in the same commit.
  Option A matters for corpora written directly to storage.

## Limits

- Synthetic generator; the per-case counts are small (54, 41, and fewer than
  ten when calibrated) and not representative of real corpora.
- The observable-difference count assumes the caller sees the top five
  same-scope assertions; an interface that returns more or less changes it.
- Option (c) was not implemented; its exposure is inferred from B.
