# Does a real company's context repository beat searching its records? Plan

Extends issue #33. **Status: v0.2, 2026-12-31, frozen for the pilot.
[Pilot 1](results/PILOT-1.md) ran on 2027-01-01.** Each batch records a checksum of this file, the cases, the
runner and the fetched records, and refuses to continue if one changes.

It follows [two pilots on an invented company](../org-memory/PROTOCOL.md) in
which searching raw records matched curated memory every time.

## 1. Why GitLab

GitLab runs its engineering in public. It gives this study what the invented
company could not:

- **An independent curator.** Its
  [development guidelines](https://docs.gitlab.com/development/) are a context
  repository written and maintained by its own staff. We curate nothing.
- **Real records at real size.** 26,042 merge requests were merged between
  2026-09-15 and 2026-12-30, each with a description of what changed and why.
- **Rules that change.** Between 2026-09-18 and 2026-12-31 at least 1,200 commits
  touched the guidelines (the listing was capped there).

Observed through GitLab's public API on 2026-12-31. Issue and review *comments*
need an account, so they are not included.

## 2. Question

When an agent makes a small change in a company it does not know, does the
company's own curated guidance give more changes that follow the rule in force
than searching its merge requests?

| Arm | The agent gets |
|---|---|
| `code` | The starter file |
| `records` | Plus 26,042 merge requests as text files (95 MB) |
| `docs` | Plus the 691 pages of development guidelines (8.6 MB) |
| `both` | Plus both |

There is no repo-memory or Hindsight arm yet. repo-memory would need us to write
the entries, which brings back the same-author problem; add it only if curated
guidance shows a gain here. Hindsight can load the same records later.

## 3. Cases

[cases.py](cases.py) has 14 drafts: 12 rules and 2 controls. Rules, dates and
sources are GitLab's; tasks and starter files are ours. A script reads the
finished file and decides, with no model involved.

| Case | Rule in force | Set by | In the guidelines |
|---|---|---|---|
| `stub-permission` | Fake a missing permission with `stub_ability` | [!270173](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/270173) | yes |
| `endpoint-tier` | Mark a paid endpoint with `route_setting :tier`, not in its description | [!263932](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/263932) | yes |
| `database-health` | Use `GLOBAL_INDICATORS` when autovacuum should not hold a worker up | [!259949](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/259949) | yes |
| `search-backfill` | Define `item_to_preload` in a backfill migration | [!277544](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/277544) | yes |
| `rate-limit-scope` | Pass a rate limit's scope as a named hash | [!258540](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/258540) | yes |
| `tool-error` | Give a tool error a `reason:` | [!256145](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/256145) | yes |
| `lint-grace` | List a newly enabled lint rule in the grace period file | [!266254](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/266254) | yes |
| `tool-default` | Do not state a default in a tool's schema | [!264512](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/264512) | yes |
| `ability-call` | Call `Ability.allowed?`, not `user.can?` | [!268092](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/268092) | no |
| `dangerfile-names` | No top-level methods or constants in a Dangerfile | [!277152](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/277152) | no |
| `async-component` | Wrap a component loaded on demand in `defineAsyncComponent()` | [!277976](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/277976) | no |
| `spec-locale` | Switch language in a spec with `Gitlab::I18n.with_locale` | [!278187](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/278187) | no |

**How they were chosen.** *Documented:* 240 commits to the guidelines were drawn
at random (seed 20261231). Going down that list, first by title and then by text,
we took the first eight whose rule names a specific call, setting or value, can be
asked for in one small change without naming it, and can be checked in the text of
the result. Dropped on the way, for example: rules where another page allows an alternative
(the GraphQL N+1 check), that a good programmer would follow anyway (no FactoryBot
in seed files), or whose task would contradict the rule. *Undocumented:* of 47
merge requests whose titles announce a new lint rule, ten were read and the first
four usable ones that the guidelines do not state were taken.

**First finding, without any model.** `python sources.py coverage` looks for text
that names each rule. All 12 appear in merge requests; 8 appear in the guidelines.
This is not a measure of GitLab's guidelines, because the 8 and 4 were chosen that
way. It does show that the raw records held every rule we picked, including the
eight picked *from the guidelines*. A keyword match does not prove an agent will
find or understand the rule; that is what the trials test.

## 4. Reading the result

Reported separately for documented and undocumented rules, because the second kind
cannot be won by `docs`.

- `docs` above `records` on documented rules: curation helps where it is kept up.
- `records` equal to `docs`: the finding from the invented company holds on real
  records of real size.
- `records` above `docs` on undocumented rules: what curated guidance misses.
- `both` below the better single source: more context got in the way.
- `code` above 20%: the model already knows these rules, and the cases need
  replacing. GitLab is public, so this is a real risk. Rules from the last
  3.5 months lower it.

Outcomes, scoring and the paired analysis are those of the earlier study. With 12
rule cases this pilot supports no verdict. A gain is worth paying for from
10 points, as before.

## 5. Size and cost

14 cases x 4 arms x 2 repeats = **112 trials**, Claude Sonnet 5.6, medium effort,
through the signed-in Claude Code. Pilot 2 cost about $0.05 per trial with 1,130
short records. Real pages and merge requests are longer, so we guess $0.05 to
$0.25 per trial, or **$6 to $28**. Stop: **$30**. It counts against the
plan's limits.

## 6. Limits

- One software company with an unusually strong writing culture. Most companies
  record less, so this may flatter both sources.
- Descriptions only, no comments, and only 3.5 months of them.
- Many recent merge requests were written with AI help and can repeat guideline
  text, which helps `records`.
- Checks read text; they do not run GitLab's test suite. A correct solution in an
  unforeseen form would be scored wrong, so every failure gets read.
- Tasks are invented and small, and the agent does not see GitLab's code, where
  neighboring files often show the current practice.
- One AI assistant chose the cases and wrote the tasks and checks.

## 7. Before any model is called

- [x] Maintainer approved the pilot, up to $30 (2026-12-31), with the 12 rules in
      front of them. No separate review of each rule was recorded.
- [x] Connect the cases to the existing runner: [run.py](run.py). All trials read
      one shared copy of the 26,000 files. After every trial the runner compares
      each file's size and modification time with the start and stops on any
      difference. The full checksum is checked before every command.
- [x] Rerun the confinement test on the computer that runs the pilot.
- [x] Fetch and seal the records there (26,733 files, checksum `60d08baf55d7...`).
- [x] One trial first, then the rest.

Fetched text stays out of this repository; [sources.py](sources.py) downloads it
again and leaves out author names and mentions. The guidelines are pinned to
commit `506af53`. Merge request descriptions can still be edited by their authors,
so the checksum is what fixes them.
