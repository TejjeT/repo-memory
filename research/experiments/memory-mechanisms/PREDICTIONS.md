# Predictions, written before any test ran

2026-12-31. No paid model calls are used. This file is not edited after the
first result; corrections go in README.md.

## A. Look-forward check

**Idea.** A question finds the old rule, but the record that changes the rule
is often worded unlike the question. It may be closer to the *old rule*. So
after retrieving a record, search again using that record as the query, among
later records only.

**Prediction.** At the same number of results, this finds the later record
more often than any ordinary search tested.

**Tests.**

1. RFC index: the query is an older RFC's title; the targets are the RFCs that
   directly update or obsolete it. Searchable text is title, abstract and
   keywords. The index's own update links are never searchable.
2. LongMemEval-M, knowledge-update questions (about 500 sessions each): the
   target is the latest evidence session.

**Systems, 10 results each.** BM25; dense (`bge-small-en-v1.5`); both fused by
reciprocal rank; fused plus feedback from its top 3 hits without the date rule
(the control: is this just query expansion?); fused with a preference for
recent records; look-forward, which keeps the fused top 6 and fills 4 places
from later records nearest to the top 3 hits.

**Keep** if look-forward beats the best other system by at least 5 points with
a paired 95% interval above zero, on both tests. **Partly keep** if on one.
**Drop** otherwise. If the feedback control matches it, the date rule adds
nothing and the idea is ordinary query expansion.

## B. Review cover for hidden changes

**Idea.** A rule the caller can read may have been replaced by one they cannot
read. Today the system either stays silent (the caller follows a dead rule) or
marks it (which reveals the hidden decision). Instead, use one "under review"
flag for hidden replacements, ordinary overdue reviews, and a computed number
of decoys, so that a flag stays weak evidence of a hidden change.

**Prediction.** No silent use of a replaced rule, while a caller who knows the
whole design and sees every flag's history is never more than the chosen
percentage sure that a given flag hides a replacement.

**Tests.** Simulate weekly flags. The attacker computes the exact probability
from the flag's start, age and same-week neighbours. Designs: silent, truthful
marker, flag everything, fresh noise on every read, shared flag without decoys,
decoys matched on number only, decoys matched on age, decoys matched on age
and on group size.

**Keep** if one design has no silent stale use, keeps the attacker at or below
the cap, and flags less than a quarter of sound rules at a 20% cap, in the
default setting. **Drop** if every design that meets the cap flags more.

**Expected failures.** Fresh noise will be averaged away. Number-only decoys
will be exposed by age, because hidden cases stay open longer. Age-only decoys
will be exposed when one hidden decision replaces several rules at once.
