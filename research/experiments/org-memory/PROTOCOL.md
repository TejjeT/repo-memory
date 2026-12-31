# Does company memory help? Protocol (Draft)

Extends issue #33. **Status: DRAFT v0.4, 2026-12-31. Not frozen.** Pilot 1
ran on v0.1 and [failed the `records` gate](results/PILOT-1.md): plain search
already solves these cases. Pilot 2 (section 4a) used harder ones and
[failed it again at 100%](results/PILOT-2.md). Stage 2 should not be built as
planned below. The maintainer's goal, in their words: determine the
effectiveness of long-term memory and context repositories for enterprises.

## 1. What is already known, and what is not

This study starts from the project's own results
([docs/status.md](../../../docs/status.md)):

- Having the company's rules beats having only the code. Repository-only agents
  scored 0/3 on both tasks whose rule was absent from the code.
- repo-memory never beat the same facts supplied as ordinary documents. All
  those arms were at or near 3/3, so the tasks could not show a difference.
- Every batch handed the agent its context at the start. Finding a rule,
  keeping it current and reusing it across teams were not tested.

[The #33 protocol](../org-context-timing/PROTOCOL.md) tests part of that gap,
but its three cases come from one repository with one maintainer, and it is
descriptive by design. It cannot speak for a company with several teams.

Outside evidence, read 2026-12-29:

| Source | Finding | Limit |
|---|---|---|
| [arXiv 2602.11988](https://arxiv.org/abs/2602.11988) (abstract) | Context files "do not generally improve task success rates" and raise cost by over 20% | Mostly tasks the code already explains |
| [arXiv 2605.08112](https://arxiv.org/abs/2605.08112) (full text) | Following team decisions rose from 46% to 95% with a context product; decisions visible in code showed no gap | By the vendor; 8 tasks, one repository; its baseline had no documents to search |
| [arXiv 2609.23570](https://arxiv.org/abs/2609.23570) (abstract) | Verified experience adds 1.1 to 4.5 points on four of five solvers; 11 of 12 memory-system pairings do not beat no memory | Experience within one repository |
| [arXiv 2608.00122](https://arxiv.org/abs/2608.00122) (full text) | SAP runs a shared memory for coding agents: 900 contributions became 1,144 memories | Its authors say the effect on coding tasks is still under evaluation |
| [arXiv 2611.20218](https://arxiv.org/abs/2611.20218) (full text) | In a simulated company, giving complete requirements up front adds about 16 points of tests passed | Tasks allow eight hours each; no memory arm |

**Interpretation.** Memory should not be expected to help where code already
gives the answer. The open question is whether a curated or automatic memory
beats *searching the company's ordinary records*. None of the sources above
tests that.

## 2. Claims

"Effective" means: more changes that work **and** follow the rule in force,
by enough to pay for upkeep. Three claims, in order, each able to fail:

1. A curated **context repository** beats searching raw records.
2. An **automatic long-term memory** beats searching raw records.
3. A **governed memory** (repo-memory: scope, replacement and exceptions
   resolved before delivery) beats a plain context repository.

A gain is worthwhile from **10 points**. If the interval's upper end is below
10 points, the answer to that claim is no, and it is reported as no.

## 3. Arms

| Arm | The agent gets | Status |
|---|---|---|
| `code` | The repository | Built |
| `records` | Plus raw company records, searchable as files | Built. The baseline to beat |
| `context-repo` | Plus curated Markdown: current rules only, one file per scope | Built |
| `repo-memory` | Plus the same decisions through repo-memory's MCP tools | Built |
| `auto-memory` | Plus Hindsight's memory of the same raw records | Not built; needs its server and a model key |

The curated arms keep the raw records, so nothing is taken away. Each arm gets
one neutral sentence in `AGENTS.md` naming its sources. Whether the agent looks
is part of what is measured.

**Should real tools be compared head to head?** One of them, yes. Without an
automatic memory, claim 2 is untested, and
[Hindsight](https://github.com/TejjeT/repo-memory/pull/52) is the strongest
candidate this project has profiled. A league table of many tools is not worth
it now: every tool adds a full arm, versions change monthly, and the first
question is whether the category beats search at all. Add a second tool only if
Hindsight shows a gain.

## 4. The organization and its cases

`org.py` holds six repositories in five domains, dated records (decisions,
incidents, reviews, tickets, chat) and unrelated background records. Everything
is invented. A workspace contains only what existed on the task's date.

| Kind | What it tests | Pilot cases |
|---|---|---|
| find | The rule was set by another team | 2 |
| change | An old rule was replaced; both are in the records | 3 |
| exception | A company rule applies, except in this repository | 2 |
| reuse | Another team already learned this the hard way | 2 |
| control | The code gives the answer; memory should not matter | 3 |

Tests in `tests/test_org_memory.py` prove for every case that the hidden check
separates the right answer from the code-only guess and from the replaced rule,
that the code does not give the rule away, that the records do contain it, and
that both curated arms deliver the rule in force.

**When nobody updates the memory.** `--lag-days 90` builds the curated layers
as they stood 90 days earlier while the raw records stay current. Comparing a
lagged and a current batch on `change` cases measures what neglected memory
costs. This is reported beside claim 1, not mixed into it.

## 4a. Pilot 2: harder records

**Result: [search solved all of them](results/PILOT-2.md).**

Written before pilot 2 ran. Same arms, gates and agent; 12 new cases (10 rule
cases, 2 controls) in a larger version of the organization (`hard_org.py`,
`hard_cases.py`): about 1,130 records and 98 unrelated rules. 41 or 42 rules are
in force for any one repository.

| What makes search hard | Cases |
|---|---|
| The rule was changed in minutes or an incident that name only the old document's ID | 4 |
| A later message proposes another value; a separate record turns it down | 2 |
| An exception ended, or exists, and the general rule does not say so | 2 |
| The record uses other words than the task | 2 |

Every rule can still be worked out from the records alone, and tests check that
the obvious search word finds the outdated record but not the one that settles it.

**What pilot 2 can show.** Whether search leaves room to improve when records
are like this, and whether curated layers use that room.
**What it cannot show.** How common such records are in a real company. The
cases were built to be hard for search, by the same author who wrote perfect
curated entries, so a gain here is close to a best case for curation. It has 10
rule cases, so it still supports no verdict on the claims.

## 5. Measures

- **Primary:** share of assigned trials that are `correct`. Timeouts, crashes
  and unfinished trials stay in the denominator.
- Followed a replaced or overridden rule (`wrong_rule`).
- Controls failed, which shows harm.
- Seconds and model cost per trial.
- **Upkeep:** minutes to write and update each curated entry, timed while it is
  done, then divided by the extra correct changes it bought. Minutes for this
  pilot were not recorded, so the pilot cannot answer this.

Analysis (`analyze.py`): the difference per case, averaged, with an interval
that resamples cases. The three claims share a 5% error rate.
No verdict is printed for fewer than 40 rule cases. Secondary results
are described, not tested.

## 6. Stages, size and cost

| Stage | Trials | Rough model cost | Purpose |
|---|---|---|---|
| 1. Pilot | 12 cases x 4 arms x 2 = 96 | $43 to $190 | Are the cases usable? |
| 2. Main | 72 cases x 5 arms x 3 = 1,080 | $490 to $2,160 | Claims 1 to 3 |
| 3. Field test | One real company | Not estimated | Does it hold outside a simulation? |

Cost uses $0.45 to $2.00 per trial: Hindsight's published figure for Claude
Code on small fixes ($0.445), up to this project's estimate for VibeMemBench on
Claude Sonnet 5.6. These cases are smaller, so the low end is more likely. That
is a guess until the pilot measures it. **Measured in pilot 1: $0.035 per trial,
$3.38 in total**, so the stage 2 figure above is probably far too high; harder
cases will cost more than these. Hindsight's own model calls are extra.

These are API list prices. Run through a signed-in Claude Code, the pilot is not
billed per call: it counts against the account's plan limits
([support article](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan),
seen as a search summary on 2026-12-29). If the account has paid extra usage
turned on, calls beyond the plan can be charged. The dollar figure Claude Code
reports is its own estimate and is used as a size limit (`--stop-usd`).

**Pilot gates.** Build stage 2 only if the `code` arm is correct on at most 20%
of rule cases, `records` on at most 85%, and `code` passes at least 80% of
controls. If `records` is above 85%, search already solves cases like these and
harder ones are needed. The pilot is too small to answer any claim.

**Main size.** 60 rule cases and 12 controls. Simulated with a 60% baseline,
60 cases at three repeats detect a true 15-point gain 84% of the time and a
10-point gain 43% of the time; 100 cases raise those to 97% and 67%. A
10-point effect may therefore end as inconclusive. The simulation's spread
between cases is assumed; recompute it from the pilot.

**Stage 3 is the only stage that can support a claim about enterprises.**
Stages 1 and 2 show whether the mechanism works in an invented company. A field
test would give some teams the winning setup first and others later, and compare
review comments that cite an existing rule, rework after review, and upkeep
time. It needs a company willing to take part.

## 7. Known weaknesses

- **Same author.** One AI assistant wrote the rules, cases, checks and curated
  text. For stage 2, someone who has not seen the cases must curate, working
  from the records alone.
- **Small curated layer.** 17 current rules fit in one read. A company has
  hundreds. Stage 2 needs at least 200, or it favors the context repository.
- **Easy background.** Background records come from templates and name other
  business units. Real records are messier.
- **Small tasks.** Each is one function, which isolates rule-following but is
  not typical enterprise work.
- **Access control is not tested here.** It is covered by deterministic tests.

## 8. Before any model is called

- [x] Maintainer approved one pilot of up to $100 (2026-12-30). Any further run
      needs a new approval.
- [x] Maintainer approved pilot 2 of up to $25 (2026-12-31).
- [x] **Isolation and worker.** `worker_claude_code.py` runs each trial in the
      signed-in Claude Code with file tools only, confined to the trial folder.
      A test drives the installed Claude Code (2.1.358) with a local stand-in
      for the model: reading this folder, the server's data or using a shell is
      refused, while the records, the memory tools and the edit work. The agent
      therefore cannot run code or tests, in any arm. Other agents need their
      own check.
- [x] Rerun that test on the computer that will run the pilot (passed
      2026-12-30). It is skipped
      where Claude Code is not installed, as in CI.
- [ ] Maintainer reviews the 12 cases, the 10-point threshold and the gates.
- [ ] Freeze: record this file's hash. `run.py` already refuses to run or score
      a batch if any study file changed after it was prepared.

## 9. Running it

```bash
cd research/experiments/org-memory
python run.py prepare /tmp/pilot --set pilot-2 --background 1000 --repeats 2 --seed 2
python run.py run /tmp/pilot --stop-usd 100 \
  --worker-command '["/abs/python", "/abs/worker_claude_code.py", "/abs/claude"]'
python run.py score /tmp/pilot
```

At a plan limit or a sign-in problem the batch pauses. The interrupted attempt
stays on record, its folder is rebuilt, and running the same command again
continues. This is the one exception to "no trial is run twice", and paused
attempts are reported.

## 10. Effect on the other studies

- **#33:** its single-repository protocol stays valid as a case study. This
  study is the one that can test claims about several teams.
- **#43 and PR #53:** still the cheapest test of whether replaced rules cause
  errors once they are delivered. Worth running first.
- **#42:** tests past experience, not company rules. Lower priority for this
  goal.
