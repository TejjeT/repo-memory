# GitLab pilot 2: distilled notes against searching merge requests

Run on 2027-01-01 with Claude Sonnet 5.6, medium effort, Claude Code 2.1.358, at commit
`4fb5829`. 44 cases x 4 arms x 2 repeats = 352 trials. All finished, none paused. Cost by
Claude Code's estimate: **$27.58** ($6.45 for the notes, $21.13 for the trials). Per-trial
outcomes: [pilot-2.csv](pilot-2.csv). Plan: [PROTOCOL-2.md](../PROTOCOL-2.md).

## Result as scored

| Arm | All rules | Conventions | Permissions | Controls | Cost | Median seconds |
|---|---|---|---|---|---|---|
| `code` | 9/80 | 7/56 | 2/24 | 8/8 | $2.73 | 14 |
| `records` | 65/80 | 41/56 | 24/24 | 8/8 | $7.10 | 18 |
| `notes` | 67/80 | 43/56 | 24/24 | 8/8 | $4.57 | 15 |
| `both` | 71/80 | 47/56 | 24/24 | 8/8 | $6.72 | 18 |

| All 40 rules | Points | Interval | Verdict |
|---|---|---|---|
| `notes` minus `records` (main comparison) | +2 | -9 to +12 | inconclusive |
| `both` minus `records` | +8 | -1 to +19 | inconclusive |
| `both` minus `notes` | +5 | -2 to +14 | inconclusive |

1. **Access to company knowledge made a large difference.** Agents followed 11% of the rules
   from code alone and 81% to 89% with any company source.
2. **Distilled notes did not clearly beat searching the merge requests.** The data rule out
   a gain above about 12 points and a loss above about 9.
3. **The notes were cheaper to use.** A `notes` trial cost about 36% less than a `records`
   trial, 2.9 cents. At that rate the $6.45 spent on making them is recovered after about
   224 tasks, before any upkeep.
4. **Search did better than pilot 1 suggested.** There, the rule reached the agent in 1 of 8
   undocumented trials. Here, matching text reached it in 64 of 80 `records` trials. Pilot 1
   had only four such rules, and two of them were hard to find here too or already known.

## Why company sources still missed

All 40 rules were in the notes, so no miss comes from distilling. We read the 37 rule trials
that failed with a company source:

| Reason | Trials |
|---|---|
| The agent searched, but the rule never came up | 29 |
| The agent never searched | 3 |
| It found the rule and chose not to apply it, because the helper is not in the starter files | 5 |

**Agents search for the feature they are building. They rarely ask how such code should be
written.** In the six `have-text` trials the agents looked up the registry page under test, and
none met the rule about test matchers. Better stored knowledge cannot fix that, because nothing
tells the agent that a rule exists.

This reading was done by an AI assistant from the transcripts, and was not a planned measure.

## Correct out of 2, where the company arms did not all get 2

| Case | code | records | notes | both |
|---|---|---|---|---|
| `filter-allowed` | 0 | 0 | 0 | 1 |
| `pm-transaction` | 0 | 2 | 0 | 1 |
| `registry-setting` | 0 | 0 | 2 | 2 |
| `domains-regex` | 0 | 0 | 0 | 0 |
| `have-text` | 0 | 0 | 0 | 0 |
| `portable-spec` | 0 | 0 | 0 | 2 |
| `listbox-footer` | 0 | 1 | 2 | 2 |
| `policy-errors` | 0 | 0 | 1 | 1 |
| `attrs-class` | 0 | 1 | 1 | 1 |
| `onboarding-place` | 0 | 2 | 1 | 2 |
| `dangerfile-names` | 0 | 1 | 2 | 1 |

On the other 29 rules every company arm got 2 of 2, so 11 rules carry the whole comparison.

## Faults and limits

- **The five "chose not to apply" trials are arguable**, four of them in `domains-regex`. The
  agent said that the helper does not exist in the files it was given. Counting them as correct
  gives `records` 65, `notes` 69 and `both` 74. `notes` against `records` stays inconclusive
  (+5, -6 to +18). No score was changed.
- **The tasks favor every source.** Most name the feature that the rule's own merge request is
  about, which makes both searches easy. The 12 permission tasks were solved every time and
  add nothing to the comparison.
- **The notes are not selective.** The model took a rule from 16,843 of 26,042 changes,
  although the prompt said most give none: 17,977 rules, about 5 MB. 75 malformed or
  misattributed lines were dropped.
- The other limits are in the protocol: one company, small invented tasks, no view of
  GitLab's code, text checks, and the same AI assistant for cases, prompt and analysis.

## What to test next

More or better notes would not reach the 29 misses in the first row. **Delivering** might:
attach to each rule the kind of file it applies to, and show the matching rules before the agent
edits, instead of waiting for it to search. That is what repo-memory's explicit scope is for,
and no study here has tested it on real records. The hard part is choosing a few rules out of
18,000. A fair test also needs tasks that do not name the rule's feature.
