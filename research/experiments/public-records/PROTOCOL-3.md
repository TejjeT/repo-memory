# Do rules shown before an edit beat notes the agent has to search? Plan for pilot 3

Extends issue #33. **Status: draft, 2027-01-02. Nothing has run.** It follows
[pilot 2](results/PILOT-2.md), where every rule was in the company's notes, and 29 of 37 misses
were rules that the agent never met although it searched.

## 1. Question

An agent cannot search for a rule it does not suspect. If a script picks the notes that fit the
file and the task, and puts them in front of the agent before it edits, does it follow more of
the company's rules?

| Arm | The agent gets |
|---|---|
| `code` | The starter file |
| `notes` | Plus the folder of 17,977 notes, as in pilot 2 |
| `remind` | The same, plus an instruction to look for rules before every edit |
| `shown` | The same as `notes`, plus about 40 notes picked for the file |

`remind` is there because one sentence costs nothing. If it does as well as `shown`, nobody
needs to build anything.

## 2. How notes are picked

[match.py](match.py), no model. A note comes from a merge request, and git says which files that
merge request touched, so each note has a scope that nobody had to write.

- **30 best matches:** words shared with the path, the task and the file, plus how much of the
  path is shared with the files the merge request touched.
- **10 enforced rules:** the best of the rest whose merge request changed a lint rule and touched
  the same kind of file.

The numbers were chosen on the 40 rules of pilot 2, where the right rule is among the picked
notes for 37. Then the script was frozen and measured once on the new rules: **30 of 40**
(21 of 24 helpers, 9 of 16 habits). That is known before the run, and it is not tuned further.
It means that `shown` can only help directly with 30 rules.

The notes stand in the agent's instructions from the start. In practice a hook would
add them when a file is opened. That is a delivery detail this pilot does not test.

## 3. Cases

[cases_3.py](cases_3.py) has 40 rules and 4 controls, checked by script. None is from pilot 1 or 2.

- **24 helpers:** the class that does a job now, often after GitLab removed an older method. A
  model that learned the older code has no reason to look.
- **16 habits:** how any code of that kind is written, whatever the feature.

A task says what the code must do and never that there is a rule. All agents are told that the
rest of GitLab's code exists elsewhere, because agents in pilot 2 skipped rules whose helper
they could not see.

**These rules were picked from the notes**, then read in their merge request and checked against
the guidelines at commit `506af53`, which do not state them. So all 40 are in the notes by
choice. The pilot measures whether a rule reaches the agent, and says nothing new about how many
rules distilling catches.

## 4. Reading the result

Main comparison: `shown` minus `notes` over all 40 rules, paired by case. A gain is worth paying
for from 10 points. Habits and helpers are also reported apart.

- `shown` above both `notes` and `remind`: deliver rules by scope, do not leave them to search.
- `shown` above `notes` but not above `remind`: tell agents to look first.
- No worthwhile gain: search is enough here, or 40 mostly irrelevant notes get ignored.

`run.py shown` lists where each rule stands in the picked notes. Misses are split into: not
picked, picked but not followed, and followed in a way the check does not know. This explains
the result and does not change the score.

Two repeats of 40 cases gave intervals of about 10 points either way in pilot 2. They will be
wider if the arms differ on more rules. A gain of 25 points would be clear. One near 10 would
stay open.

## 5. Size and cost

44 cases x 4 arms x 2 repeats = 352 trials with Claude Sonnet 5.6 at medium effort. Pilot 2's 352
trials cost $21.13. Estimate: $18 to $26, stop at $28. Nothing needs to be distilled again. It
runs through the signed-in Claude Code and counts against the plan's limits.

## 6. Limits

- One company, one period, small invented tasks with one file. In the real code, neighboring
  files would show some of these rules.
- The same assistant wrote the matcher and the tasks. The matcher was frozen before it saw a new
  task, but the tasks were written by someone who knew how it works.
- Some tasks can be solved in another valid way, for example with a query of one's own. The
  check counts that as not following the rule, so every failure gets read.
- Keeping notes current, and rules that no longer hold, are not tested.

## 7. Order of work

- [x] Matcher, cases, runner and tests, without a model.
- [ ] Maintainer approves the run and its limit.
- [ ] `run.py seal --pilot 3`, `run.py shown --pilot 3`, and check that it still says 30 of 40.
- [ ] `run.py prepare --pilot 3 --repeats 2 --seed 7`, one trial, then the rest.
