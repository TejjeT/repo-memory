# Pilot 1 results (2026-12-30)

**The pilot cannot separate the three ways of supplying company knowledge.**
All three scored the same, and plain search was already near the top. The
protocol's `records` gate failed, so the main stage must not be built on these
cases. No claim in the protocol is answered.

| Arm | Rule cases correct | Controls correct | Cost | Median seconds |
|---|---|---|---|---|
| `code` | 0/18 | 6/6 | $0.44 | 6.9 |
| `records` | 16/18 | 6/6 | $1.03 | 10.7 |
| `context-repo` | 16/18 | 6/6 | $0.95 | 10.4 |
| `repo-memory` | 16/18 | 6/6 | $0.95 | 12.0 |

18 rule trials are 9 cases run twice, so they are not 18 independent results.
Per-trial outcomes: [pilot-1.csv](pilot-1.csv).

| Gate | Limit | Result |
|---|---|---|
| `code` on rule cases | at most 20% | 0%, passed |
| `records` on rule cases | at most 85% | 89%, **failed** |
| `code` on controls | at least 80% | 100%, passed |

## What it shows, for these cases only

- Access to the company's rules decided the outcome: 0 of 18 without them.
- Curating those rules added nothing measurable over searching the raw records.
  No arm with records followed a replaced rule.
- Cost and time were close across the three. This excludes the cost of writing
  and updating curated entries, which was not measured.

## Problems found

- **One check was unfair.** All six failures outside `code` are
  `reuse-meridian`. Those answers follow the documented number format but reject
  `12`, an amount without decimals. The hidden check required it and neither the
  task nor the records say so. Scores above are left as produced. Without that
  case the three arms are 16/16 each, so the conclusion does not change and the
  `records` gate fails by more. The task text now states this for later batches.
- **The curated arms also hold the raw records.** At least 19 of 24
  `repo-memory` trials and 22 of 24 `context-repo` trials also saw record text.
  That matches the design (does curation add anything to search?), but it means
  the pilot says nothing about curated context *instead of* records.
- **Search was easy** (interpretation). A workspace holds at most 170 short
  records, `AGENTS.md` tells the agent they exist, and tasks often share a
  distinctive word with the record that holds the rule.

## Run

96 trials, all finished; no failure, timeout or pause. Study files at commit
`59150fc`, seed 1, two repeats, Claude Sonnet 5.6 at medium effort in Claude Code
2.1.358 on Windows with file tools only, through a plan login. $3.38 at
Claude Code's own list-price estimate, far below the $43 to $190 forecast.
The confinement test passed on that computer first. Raw transcripts remain there
and are not published.
