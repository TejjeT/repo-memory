# Recall notices: plan and predictions

Written 2026-12-31, before any case was built or any agent ran. This file is not
edited after results exist; changes to the plan are listed in the README.

## Idea

When an agent merges a change, record which version of which rules it was given.
When a rule changes, that record lists the merged changes, in every repository,
that may now be wrong. Code search can only find what the code shows.

## Test

**Stage 1, 40 agent tasks.** Agents write small functions in an invented company
with six repositories and a rule memory that returns its five best matches. 30
tasks depend on one of 10 rules (three each). 10 are on the same topics but
depend on none. The harness records, from the event stream:

- *given*: every rule the memory returned during the task;
- *named*: the rules the agent said shaped the change, if it was also given them.

**Stage 2, 60 agent tasks.** Each of the 10 rules changes. An agent must list
every file that has to change. Three arms, two repeats:

- `code`: search all six repositories;
- `history`: the same, plus the description each change was merged with;
- `notices`: the list of merged changes that were given the rule, to check.

The repositories also hold unrelated code and, for each rule, one older file
that follows it but was written before any record existed.

**Truth** is behaviour, not opinion: a file is affected if it does what the old
rule says and not what the new one says, by a hidden check. A stage 1 change that
did not follow the old rule is left out of scoring.

The author labels each dependent task before the run: *named* (the value or
behaviour is written in the code), *derived* (the code holds a number worked out
from the rule) or *silent* (the rule shows only as something the code leaves out).

## Decision rules

Measure: share of affected merged changes found.

1. **Drop the idea** if `notices` finds less than 10 points more than `code`.
2. If it passes 1 but finds less than 10 points more than `history`, the useful
   habit is a good change description, not a new record. Do not build it.
3. If it passes both, it is worth a test on a real repository, not a product claim.

Also reported: false alarms, cost, older files found, and the lists used as they
are without an agent checking them. `code` and `notices` findings are also joined
by script, because in practice nobody would switch code search off.

## Predictions

| Quantity | Prediction |
|---|---|
| Stage 1 changes that follow the rule | at least 90% |
| Affected changes in the *given* record | at least 95% |
| Of the changes in the *given* record, truly affected | 30% to 50% |
| Affected changes in the *named* record | 85% to 95% |
| Of the changes in the *named* record, truly affected | at least 90% |
| `code` finds, all / named / derived / silent | 75% / 90% / 60% / 60% |
| `history` finds | 88% |
| `notices` finds | 92% |
| Older files: `code` finds / `notices` finds | 75% / 0% |

So the expected verdict is rule 2: better than code search, not clearly better
than reading change descriptions.

## Known limits, stated in advance

The author chose the rules and the mix of kinds, so the overall share depends on
that mix; results are given by kind. 10 rules is few. One model does everything.
The company is small enough for an agent to read much of it, which favours search.
Descriptions here are complete and honest, which favours `history`.
