# Do notes distilled from the records beat searching the records? Plan for pilot 2

Extends issue #33. **Status: v1.0, 2027-01-01, frozen for the run.
[Pilot 2](results/PILOT-2.md) ran the same day.** It follows [pilot 1](results/PILOT-1.md), where agents searching 26,042
merge requests met the rule in only 1 of 8 trials when GitLab's guidelines did not state it.

## 1. Question

A company's rules often exist only in the changes that set them. If a cheap model
reads every change once and writes down the rules, do agents follow more of them than
agents that search the changes themselves?

This is the case for long-term memory that pilot 1 left open. Nobody curates: the notes
hold nothing that the records do not.

| Arm | The agent gets |
|---|---|
| `code` | The starter file |
| `records` | Plus the 26,042 merge request descriptions |
| `notes` | Plus the notes distilled from them |
| `both` | Plus both |

The guidelines are left out, because they state none of these rules. There is no separate
repo-memory arm: its entries would be these notes, and its scope and precedence logic
would have little to act on in one repository with one reader.

## 2. Cases

[cases_2.py](cases_2.py) has 40 rules and 4 controls, checked by script.

- **28 conventions:** a required call, a renamed setting, a replaced component, a place
  where code belongs.
- **12 permissions:** the name of the permission now in force. They look alike, so they
  are also reported apart.

Each rule was read in its merge request. Searching the guidelines at commit `506af53` for
each rule's names found none of the 40 rules. Candidates came from merge requests
whose titles announce a lint rule or a changed interface (381 after filtering). Dropped:
rules that the guidelines state, that allow more than one right answer, that need more than one
small file, or that a good programmer would follow anyway. Two rules and two controls come
from pilot 1.

## 3. How the notes are made

[distill.py](distill.py), run once:

1. Drop template sections and hidden comments, and cut descriptions at 8,000 characters
   (1,107 of 26,042 are cut).
2. Claude Haiku 5.5 reads all 537 batches, about 48 changes each, with no tools. It lists
   the rules that someone writing new code would need.
3. A script adds the date and link, groups by topic and sorts newest first. Rules that
   disagree both stay.

The prompt names no rule, and a test checks that. The notes are not edited, and the step is not
rerun to improve them. The same assistant wrote the prompt and the cases, so the prompt is not
blind in the strict sense. The model that applies it sees no case.

## 4. Reading the result

Main comparison: `notes` minus `records` over all 40 rules, cases weighted equally, with the
paired analysis of the earlier studies. A gain is worth paying for from 10 points.

- `notes` above `records`: distilling pays when rules are only in the changes.
- No worthwhile gain: search is enough here too, or the notes missed the rules.
- `both` against `notes`: whether the raw records are still needed.

**Where a miss comes from.** `run.py captured` shows which rules reached the notes, and we
read each match. A rule the notes lack is a failure of distilling. A rule they hold that the
agent did not meet is a failure of finding. This split explains the result and
does not change the score.

**What 40 cases can show.** With two repeats, we expect an interval of roughly 20 points
either way. A large gain or harm would show. A gain near 10 points would stay inconclusive.

## 5. Size and cost

| Step | Calls | Estimate | Stop |
|---|---|---|---|
| Distill | 537, Haiku 5.5 | $3 to $6 | $8 |
| Trials | 44 x 4 x 2 = 352, Sonnet 5.6, medium effort | about $25 | $32 |

Pilot 1 cost $0.07 per trial. Distilling reads 63 million characters at $0.10 per million
input tokens (list price, 2026-12-10). Both run through the signed-in Claude Code and count
against the plan's limits. The stop is checked between calls, so the last ones can pass it
slightly.

## 6. Limits

- One company, one period, small invented tasks. Agents do not see GitLab's code, where
  neighboring files would show some of these rules. That makes every source look more
  useful than it may be at work.
- We chose rules that can be named in one sentence, which is also what distilling keeps
  best. Rules that need judgment are not covered.
- We chose rules from titles that announce them. Rules buried in an ordinary change would
  be harder both to distill and to find.
- Notes are made once, from a finished period. Keeping them current is not tested.
- A single cheap model writes the notes. A stronger one might do better.
- Checks read text, so every failure gets read.

## 7. Order of work

- [x] Cases, distilling step, runner and tests, without a model.
- [x] Maintainer approved both steps, up to $40 together (2027-01-01).
- [x] `distill.py prepare`, then `run` with `--limit 1` to check the format, then the rest.
- [x] `distill.py write`, `run.py captured`, and `run.py seal --pilot 2`.
- [x] `run.py prepare --pilot 2 --repeats 2 --seed 5`, one trial, then the rest.
