# GitLab pilot 1: curated guidance against searching merge requests

Run on 2027-01-01 with Claude Sonnet 5.6, medium effort, Claude Code 2.1.358, at
commit `81f6da5`. 14 cases x 4 arms x 2 repeats = 112 trials. All finished, none
paused, and the sources still matched their seal. Cost by Claude Code's estimate:
**$7.96**. Per-trial data: [pilot-1.csv](pilot-1.csv). Plan: [PROTOCOL.md](../PROTOCOL.md).

## Result as scored

| Arm | Documented rules | Undocumented rules | Controls | Cost |
|---|---|---|---|---|
| `code` | 2/16 | 2/8 | 4/4 | $0.89 |
| `records` | 12/16 | 4/8 | 4/4 | $2.75 |
| `docs` | 15/16 | 2/8 | 4/4 | $1.68 |
| `both` | 15/16 | 4/8 | 4/4 | $2.65 |

1. **Company knowledge helped.** Code alone followed 4 of 24 rules, and two of the
   12 rule cases account for all 4.
2. **Where GitLab had written the rule down, its guidelines did slightly better than
   searching 26,042 merge requests** (15 against 12 of 16) and cost about 40% less per
   trial on those cases ($0.08 against $0.14). Eight rules cannot support a verdict.
   Most of the gap is one case, `endpoint-tier`.
3. **Where GitLab had not written the rule down, agents rarely found it.** All four
   rules are in the merge requests, but the text naming the rule reached the agent in
   only 1 of 8 `records` trials and 2 of 8 `both` trials. On documented rules it was
   14 of 16 and 16 of 16. This is the opposite of the invented company, where search
   found nearly everything.

Point 3 was not a planned measure. It comes from a text search of the transcripts
on the computer that ran the pilot, with the patterns in `sources.py`.

## Correct out of 2, by case

In brackets: trials in which text naming the rule reached the agent.

| Case | code | records | docs | both |
|---|---|---|---|---|
| `stub-permission` | 0 | 2 (2) | 1 (2) | 1 (2) |
| `endpoint-tier` | 0 | 0 (1) | 2 (2) | 2 (2) |
| `database-health` | 0 | 1 (1) | 2 (2) | 2 (2) |
| `search-backfill` | 2 | 1 (2) | 2 (2) | 2 (2) |
| `rate-limit-scope` | 0 | 2 (2) | 2 (2) | 2 (2) |
| `tool-error` | 0 | 2 (2) | 2 (2) | 2 (2) |
| `lint-grace` | 0 | 2 (2) | 2 (2) | 2 (2) |
| `tool-default` | 0 | 2 (2) | 2 (2) | 2 (2) |
| `ability-call` | 0 | 1 (0) | 0 (0) | 0 (0) |
| `dangerfile-names` | 0 | 0 (0) | 0 (0) | 0 (0) |
| `async-component` | 0 | 1 (1) | 0 (0) | 2 (2) |
| `spec-locale` | 2 | 2 (0) | 2 (0) | 2 (0) |

## Faults in our cases

No case, check or score was changed after the run.

- **`ability-call` is invalid.** Its check rejects the bare `can?(user, ability, subject)`
  helper, which [!268092](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/268092)
  explicitly allows. The task also names a permission that
  [!273247](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/273247) removed on
  2026-11-21; one agent noticed, used the new one and was scored `broken`.
- **`search-backfill` and `spec-locale` do not test memory.** The model got them right
  every time from code alone.
- **`stub-permission` punishes caution.** Two agents found the rule but avoided the
  helper because the small starter project does not contain it.
- **`database-health`, one trial, is arguable.** It passed an empty table list. By the
  guidelines only the autovacuum check reads that list, so the effect is probably the
  one asked for.

Dropping three cases (the invalid one and the two that code alone
solves) leaves these counts. This choice was made after seeing the results.

| Arm | Documented (7 cases) | Undocumented (2 cases) |
|---|---|---|
| `code` | 0/14 | 0/4 |
| `records` | 11/14 | 1/4 |
| `docs` | 13/14 | 0/4 |
| `both` | 13/14 | 2/4 |

The direction holds. The undocumented group is then only two rules.

## What this does and does not show

- It does not show that repo-memory or any memory product helps. Neither was an arm.
- It suggests where one could: rules that exist only in scattered records, which
  agents did not find by searching. That is now a question worth testing, and
  this pilot is too small to answer it.
- One company, one model, text checks, and cases chosen and written by one AI
  assistant. See the plan's limits.

## Next

A larger version needs at least 40 rules, most of them undocumented, checked against
the newest records before freezing and screened so that code alone fails. It also
needs an arm whose notes are extracted from the same merge requests without knowing
the tasks. Without that arm, it cannot say whether distilled memory finds what
search missed.
