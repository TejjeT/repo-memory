# Pilot 2 results (2026-12-31)

**Searching the raw records solved every case, so curated layers had nothing to
add.** The records were made messy on purpose (changes named only by document
ID, proposals turned down elsewhere, ended exceptions, other wording). It did
not matter for this model.

| Arm | Rule cases correct | Controls correct | Cost | Median seconds |
|---|---|---|---|---|
| `code` | 0/20 | 4/4 | $0.38 | 7.0 |
| `records` | 20/20 | 4/4 | $1.22 | 13.0 |
| `context-repo` | 20/20 | 4/4 | $1.35 | 14.2 |
| `repo-memory` | 20/20 | 4/4 | $2.03 | 12.7 |

20 rule trials are 10 cases run twice. Per-trial outcomes:
[pilot-2.csv](pilot-2.csv). The `records` gate (at most 85%) **failed** again at
100%; the two `code` gates passed.

## What it shows, for these cases only

- Company knowledge decided the outcome again: 0 of 20 without it.
- With about 1,130 records to search, the agent usually searched several times
  and followed document IDs to the later change. In 19 of 20 `records` trials the
  text that settles the rule appeared in what it read.
- `repo-memory` cost about two thirds more than `records` for the same result.
  A likely reason, not measured: `memory_search` returns all 41 or 42 rules in
  force for the repository, about 33,000 characters, without ranking them.
- In 7 of 20 `repo-memory` trials the agent never saw the settling record and
  was right anyway, so the memory did deliver the rule. It was not needed.

## Limits

- **Three cases are weaker than intended.** In `hard-rows`, `hard-reminder` and
  `hard-name` the original rule is still the right answer, so an agent that
  never notices the conflict also passes. One `records` trial did (`t0053`).
- In 14 `code` trials the agent left the function unwritten and asked for the
  rule, which is sensible but scored `broken`.
- One model, one search method (local files), invented records in which every
  rule was written down somewhere. Rules that live only in people's heads, records
  an agent cannot reach, and a much larger archive are not covered.
- 10 rule cases support no verdict on the protocol's claims.

## Consequence

Two pilots with this model leave no room for curation to improve on search.
Making invented records harder until memory wins would manufacture a difference,
so the next step should change the question or use real records, not add
more traps.

## Run

96 trials, all finished; no failure, timeout or pause. Commit `9b51037`, set
`pilot-2`, 1,000 background records, seed 2, two repeats, Claude Sonnet 5.6 at
medium effort in Claude Code 2.1.358 on Windows, file tools only, plan login.
$4.98 at Claude Code's own list-price estimate. The confinement test passed there
first. Another small run may have overlapped, so timings are rough. How often
agents saw a record was counted from transcripts, which stay on that computer.
