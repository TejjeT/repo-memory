# Recall notices, pilot 1 (2026-12-31)

**Dropped under decision rule 1.** Notices had to find at least 10 points more
affected changes than code search. The gap was 0: every arm found every one.

| Arm | Affected changes found | Older files found | False alarms | Cost |
|---|---|---|---|---|
| `code` | 60/60 | 20/20 | 4 | $1.49 |
| `history` | 60/60 | 20/20 | 4 | $1.58 |
| `notices` | 60/60 | 0/20 | 0 | $0.68 |
| `code` and `notices` joined | 60/60 | 20/20 | 4 | $2.18 |

60 is 30 affected changes looked for twice; 20 is 10 older files looked for twice.
100 tasks, none failed. $4.51 in total at Claude Code's list-price estimate.
Per task: [finders](pilot-1-finders.csv), [writers](pilot-1-writers.csv).

The lists used as they are, with no agent checking them:

| Record | Affected changes in it | Share of the list that is affected |
|---|---|---|
| *given* (what the memory returned) | 30/30 | 30/88 (34%) |
| *named* (what the agent said it used) | 30/30 | 30/30 |

## Against the predictions

| Quantity | Predicted | Measured |
|---|---|---|
| Changes that follow the rule | at least 90% | 100% |
| *given*: affected changes in it / precision | at least 95% / 30% to 50% | 100% / 34% |
| *named*: affected changes in it / precision | 85% to 95% / at least 90% | 100% / 100% |
| `code`, all | 75% | **100%** |
| `code`, named / derived / silent | 90% / 60% / 60% | **100% / 100% / 100%** |
| `history` | 88% | **100%** |
| `notices` | 92% | 100% |
| Older files, `code` / `notices` | 75% / 0% | **100%** / 0% |

The central belief was wrong: that search misses code where a rule shows only as
something left out. Told what changed, the agent looked for the subject of the
rule (customers, partners, Meridian), not for the rule's words, and judged each
place itself.

## Could the setup explain it?

- **Rule IDs in the code: no.** 11 of the 30 changes carry their rule's ID, and
  agents did search for it. The other 19, and the 10 older files, do not, and all
  were found.
- **Size: possibly.** The company has 286 small files. Several searches used words
  as broad as "customer" or "for" and read back every match, which works here and
  would not on a very large codebase. This pilot cannot say where search breaks.
- **Labels: they understate search.** All 8 false alarms are the same two files,
  `ledger/partner_statement.py` for R-117 and `partner-portal/customer_download.py`
  for R-145. Read again, both fall under a second rule the author had not
  noticed, so the agents were probably right. Scores are left as planned. Notices
  could not have found either file.

## What is left of the idea

- Notices cost less than half as much as search ($0.034 against $0.074 a rule
  change) but missed all code older than the record, so search is needed anyway.
- What a memory *returned* is a poor record of what was used: two in three
  entries were irrelevant. What the agent *named* was exact here. Anyone who does
  keep such a record should keep that, in the change description. One model on
  small, clear tasks; not evidence that agents always report this correctly.
- Only a codebase too large to search, or one the searcher may not read, could
  reopen the question. That needs a real codebase, not a larger invented one.

## Run

Commit `2f8d909`, Claude Sonnet 5.6 at medium effort, Claude Code 2.1.358 on
Windows, plan sign-in, three tasks at a time, two first to check the setup.
Transcripts stay on that computer.
