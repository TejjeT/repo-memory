# New memory mechanisms: tests without a model

2026-12-31. The question, from the maintainer: understand the memory ecosystem,
then invent better methods. The problem map, sources and reasoning are in the
[write-up](https://claude.ai/artifact/GbsFZSkMQVEVAqFLjejwng). This folder holds
the tests. Predictions and drop rules were [committed first](PREDICTIONS.md).

| Idea | Result | Decision |
|---|---|---|
| A. Look forward: search again from the old record, among later records only | No better than ordinary query expansion | Dropped |
| B. Review cover: one "under review" flag for hidden replacements, real reviews and spot checks | No silent use of replaced rules; attacker held to the 20% cap; 3.8% of sound rules flagged extra | Kept, simulation only |
| C. Recall notices: record which rules shaped each merged change, then notify owners when a rule changes | [Tested with agents](../recall-notices/results/PILOT-1.md): code search already found every affected change | Dropped |

## A. Look-forward check

Each system returns 10 records. A gap is look-forward minus that system, in
points, with a paired 95% interval.

| System | RFC: changing documents found (2,279 older RFCs) | Gap |
|---|---|---|
| BM25 | 61.5% | +2.7 (+1.5 to +3.9) |
| Dense | 56.0% | +8.1 (+6.8 to +9.4) |
| Fused | 61.5% | +2.7 (+1.6 to +3.7) |
| Fused, preferring recent | 58.9% | +5.2 (+4.0 to +6.5) |
| Fused, with feedback from the top 3 hits | 64.0% | **+0.1 (-0.8 to +1.0)** |
| Look-forward | 64.1% | |

The feedback control is the same method without the "later records only" rule.
Because it does as well, the date rule adds nothing on this test. For partial
changes ("updates") every system finds at most 41%.

On LongMemEval-M's 72 knowledge-update questions, look-forward found the latest
evidence session 97.2% of the time. Plain BM25 found it 98.6% of the time, and
the feedback control 97.2%. Keyword search is already near the ceiling there, so
there was little to gain. Full tables: [results/look-forward.txt](results/look-forward.txt).

This measures whether the right record is found, not whether an agent answers well.

**Changes from the plan.** On LongMemEval-M, each question keeps its evidence and
random others up to 200 sessions, not all 500, and the dense model sees the first
800 characters of the user's messages. Both were cut for running time, before any
LongMemEval result was seen. BM25 reads all of the user's text.

## B. Review cover

Run `python cover.py` ([output](results/cover.txt)). The attacker knows every rate and duration and sees each
flag's start, age and which flags started together. The default store has 1,000
rules. Two hidden decisions every four weeks replace 1 to 5 rules each and stay
hidden for 13 weeks on average. All of these are assumptions, not measurements.

- **Why the size and age of spot checks matter.** Matching only their number, or
  their number and age, still exposes 78% and 61% of hidden changes.
- **Least cost.** For each group size, the number of spot checks open at each age
  must be at least `(1 - cap) / cap` times the hidden changes, less the real
  reviews. The smallest curve that also never rises with age is its running
  maximum from the oldest age backwards.
- **Cost grows with secrecy.** At a 20% cap: 0.3% of sound rules for 4 weeks
  hidden, 3.8% for 13, 9.1% for 26 and 19.7% for 52.
- **A deadline was added after the first results.** Without it, secrets that last
  twice as long as planned push certainty to 98.6%. With a 13-week publish-by
  deadline it stays at 15.7%, for 4.7% extra flags.
- **Not solved.** Three times as many hidden changes as assumed gives 42.9%. An
  outside hint worth 10 to 1 gives 71.4%. Owners must answer spot checks and real
  cases alike. Whether agents act sensibly on the flag is unmeasured.

This would be a deliberate, bounded disclosure. It does not meet the strict
non-interference rule in the [retrieval contract](../../../docs/retrieval-contract.md),
and nothing in the engine changes here.

## Run it

```bash
pip install numpy scipy fastembed
python lookforward.py rfc rfc-index.xml rfc.json     # www.rfc-editor.org/rfc-index.xml
python score.py rfc rfc.json
python prepare_lme.py longmemeval_m_cleaned.json ku.jsonl  # xiaowu0162/longmemeval-cleaned
python lookforward.py lme ku.jsonl lme.json
python score.py lme lme.json
python cover.py
```
