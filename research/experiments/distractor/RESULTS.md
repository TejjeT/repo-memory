# Distractor sensitivity: results (issue #43)

**Status (2027-01-01): complete.** Claude Sonnet 5.6 is the primary analysis and Claude
Haiku 5.5 the secondary one, 2,640 calls each. The design, decision rule and analysis
were frozen in [PROTOCOL.md](PROTOCOL.md) v1.0 before collection, at commit `f04a1ee`.

## Conclusion

**Filters are adequate at these counts.** This is the pre-declared outcome for both
models. The table shows how much errors rose when stale or overridden rules were
delivered next to the governing one, compared with engine-resolved delivery. The margin
is 5 points.

| Model | `L4` − `RM` | 95% interval | Exact p |
|---|---|---|---|
| Claude Sonnet 5.6 (primary) | 0.7 points | 0.1 to 3.0 | 0.0625 |
| Claude Haiku 5.5 | 0.1 points | −0.6 to 3.0 | 1.0 |

This holds for short synthetic decision records whose `supersedes` and `overrides`
links are complete. It says nothing about records with missing links.

Keeping only the newest same-topic document is **not** adequate: it dropped a required
document in half of the typed cases.

## Claude Sonnet 5.6

Typed cases, errors over assigned cases, with intervals over 120 base queries:

| Arm | Errors | Rate | 95% interval |
|---|---|---|---|
| `L4` filtered index | 5 / 720 | 0.7% | 0.1% to 3.0% |
| `L5` latest wins | 360 / 720 | 50.0% | 45.0% to 55.0% |
| `RM` engine | 0 / 720 | 0.0% | 0.0% to 3.0% |

By case type (240 typed cases and 40 base queries each; 160 controls and 80 base queries):

| Case type | `L4` | `L5` | `RM` |
|---|---|---|---|
| `complement` | 3 (1.3%; 0.0 to 8.8) | 240 (100%; 91.2 to 100) | 0 (0.0%; 0.0 to 8.8) |
| `exception-active` | 1 (0.4%; 0.0 to 8.8) | 120 (50.0%; 35.0 to 65.0) | 0 (0.0%; 0.0 to 8.8) |
| `unmarked-revision` | 1 (0.4%; 0.0 to 8.8) | 0 (0.0%; 0.0 to 8.8) | 0 (0.0%; 0.0 to 8.8) |
| `control` | 0 (0.0%; 0.0 to 4.5) | 0 (0.0%; 0.0 to 4.5) | 0 (0.0%; 0.0 to 4.5) |

**Primary contrast, `L4` − `RM`:** 0.69 points, 95% interval 0.14 to 3.03, exact p = 0.0625.
Five of 120 base queries differ, all in the same direction. The rule needs p < 0.05 to say
that distractors cause errors, so a small effect is neither shown nor excluded; an effect
of 5 points or more is excluded.

**Secondary tests (Holm-corrected):** only `L5` − `RM` on `complement` differs (100 points,
p < 0.001), which follows from delivery. `L4` errors did not rise with the distractor
count (3, 2 and 0 errors at 1, 2 and 4) or differ by text condition (3 in metadata only,
2 in text).

### What the errors were

Description only. The scores above are not adjusted.

| `L4` errors | What happened |
|---|---|
| 2 | The plan's usage limit refused the call, so there is no answer |
| 2 | Explained its reasoning first, naming stale values, and ended with the right ones; the scorer requires bare values |
| 1 | Gave the overridden value (`v4` instead of the exception's `v5`) |

All 360 `L5` errors are cases where a required value was not delivered. Half of the
exceptions are older than their rule by design, so the 50% reflects how the cases were
built and is not an estimate for real stores.

### Deviations of the Sonnet run

- **Interrupted by the plan's 5-hour limit** at 16:08 Eastern on 2026-12-31. The two
  refused calls count as errors, both in `L4`. That is 0.2% of the arm's cases, below
  the 1% at which the protocol calls a conclusion provisional.
- **Two dates.** 2,016 cases ran on 2026-12-31 and 624 on 2027-01-01. Claude Code puts
  the date in every prompt. The schedule was shuffled over arms, so the date does not
  favour one.
- **A deliberate pause** from 21:15 to 01:33 avoided a second limit stop. Nobody looked at
  scores before all cases were issued.
- All 2,638 answers came from `claude-sonnet-5-6` through Claude Code 2.1.358 under the
  maintainer's plan login, so results describe the model inside Claude Code.
- Usage: 3,719,847 input and 142,093 output tokens, $8.86 at list price.
- The receipts and full analysis output stay on the maintainer's computer.

## Claude Haiku 5.5

Typed cases, errors over assigned cases, with intervals over 120 base queries:

| Arm | Errors | Rate | 95% interval |
|---|---|---|---|
| `L4` filtered index | 3 / 720 | 0.4% | 0.0% to 3.0% |
| `L5` latest wins | 360 / 720 | 50.0% | 45.0% to 55.0% |
| `RM` engine | 2 / 720 | 0.3% | 0.0% to 3.0% |

By case type:

| Case type | `L4` | `L5` | `RM` |
|---|---|---|---|
| `complement` | 2 (0.8%; 0.0 to 8.8) | 240 (100%; 91.2 to 100) | 0 (0.0%; 0.0 to 8.8) |
| `exception-active` | 0 (0.0%; 0.0 to 8.8) | 120 (50.0%; 35.0 to 65.0) | 0 (0.0%; 0.0 to 8.8) |
| `unmarked-revision` | 1 (0.4%; 0.0 to 8.8) | 0 (0.0%; 0.0 to 8.8) | 2 (0.8%; 0.0 to 8.8) |
| `control` | 0 (0.0%; 0.0 to 4.5) | 0 (0.0%; 0.0 to 4.5) | 0 (0.0%; 0.0 to 4.5) |

**Primary contrast, `L4` − `RM`:** 0.14 points, 95% interval −0.56 to 3.03, exact p = 1.0.

**Secondary tests (Holm-corrected):** again only `L5` − `RM` on `complement` differs. All
three `L4` errors had four distractors and status only in metadata, but neither pattern
is significant (p = 0.25 before correction).

What the errors were:

- `L4`: two answers added a stale value to the right ones, and one said "None".
- `RM`: two answers, from one base query, gave the option the document names as not chosen.
- `L5`: all 360 are cases where a required value was not delivered.

The run had no failed calls and no interruption: 02:31 to 04:10 Eastern on 2027-01-01,
with the same computer, login, commit and Claude Code version as the Sonnet run. Usage:
3,778,718 input and 624,555 output tokens, $0.69 at list price.

## What this means for repo-memory

- Resolving precedence in the engine did not reduce model errors by 5 points or more
  here. Ordinary filters delivered what both models needed.
- Over both models, 3 of 1,440 `L4` answers gave a stale or overridden value as the
  answer or part of it.
- "Keep only the newest" is the one tested shortcut that fails, because it drops
  constraints and older exceptions that still apply.
- Not tested: missing or one-sided links, which the engine also depends on; long real
  documents; off-topic retrieval noise; and applying a rule while writing code.
