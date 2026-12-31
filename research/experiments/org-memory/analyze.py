"""Paired analysis, pilot gates and sample-size simulation. Standard library only."""

from __future__ import annotations

import math
import random
import statistics
from collections import Counter, defaultdict

#: Smallest gain worth paying for, in correct outcomes per trial.
WORTHWHILE = 0.10
#: (treatment, baseline), in the order the claims are made.
PRIMARY = (("context-repo", "records"), ("auto-memory", "records"),
           ("repo-memory", "context-repo"))
#: Below this many cases a batch describes itself and supports no claim.
MIN_CASES = 40
KNOWLEDGE = ("find", "change", "exception", "reuse", "proposal")


def case_rates(rows: list[dict], arm: str, kinds=KNOWLEDGE) -> dict[str, float]:
    """Share correct per case. Every assigned trial stays in the denominator."""
    seen = defaultdict(list)
    for r in rows:
        if r["arm"] == arm and r["kind"] in kinds:
            seen[r["case"]].append(r["outcome"] == "correct")
    return {case: sum(v) / len(v) for case, v in seen.items()}


def contrast(rows: list[dict], treatment: str, baseline: str, *, kinds=KNOWLEDGE,
             level: float = 1 - 0.05 / len(PRIMARY), draws: int = 10_000, seed: int = 1) -> dict:
    """Mean paired difference with a bootstrap interval that resamples cases."""
    a, b = case_rates(rows, treatment, kinds), case_rates(rows, baseline, kinds)
    if set(a) != set(b) or len(a) < 2:
        raise ValueError("both arms need the same cases, at least two")
    d = [a[c] - b[c] for c in sorted(a)]
    rng = random.Random(seed)
    means = sorted(statistics.fmean(rng.choices(d, k=len(d))) for _ in range(draws))
    tail = (1 - level) / 2
    low, high = means[int(tail * draws)], means[min(draws - 1, int((1 - tail) * draws))]
    return {"difference": statistics.fmean(d), "low": low, "high": high, "cases": len(d),
            "verdict": verdict(statistics.fmean(d), low, high) if len(d) >= MIN_CASES
            else f"no verdict, fewer than {MIN_CASES} cases"}


def verdict(difference: float, low: float, high: float) -> str:
    if high < 0:
        return "harms"
    if high < WORTHWHILE:
        return "no worthwhile gain"
    if low > 0 and difference >= WORTHWHILE:
        return "worthwhile gain"
    return "gain, size unclear" if low > 0 else "inconclusive"


def pilot_gates(rows: list[dict]) -> dict[str, bool]:
    """All must hold before the main batch is built. Otherwise change the cases."""
    def mean(arm: str, kinds=KNOWLEDGE) -> float:
        return statistics.fmean(case_rates(rows, arm, kinds).values())
    return {
        "code alone rarely knows the rule (at most 20%)": mean("code") <= 0.20,
        "searching records leaves room to improve (at most 85%)": mean("records") <= 0.85,
        "controls are doable from code (at least 80%)": mean("code", ("control",)) >= 0.80,
    }


def upkeep_minutes_per_extra_correct(minutes: float, gain: float, uses: int) -> float:
    """Human upkeep paid for each additional correct change."""
    return math.inf if gain <= 0 or uses <= 0 else minutes / (gain * uses)


def report(rows: list[dict]) -> str:
    arms = list(dict.fromkeys(r["arm"] for r in rows))
    out = ["| Arm | Rule cases correct | Followed a replaced rule | Controls correct | Cost |",
           "|---|---|---|---|---|"]
    for arm in sorted(arms):
        mine = [r for r in rows if r["arm"] == arm]
        rule = Counter(r["outcome"] for r in mine if r["kind"] != "control")
        ctrl = Counter(r["outcome"] for r in mine if r["kind"] == "control")
        costs = [r["cost_usd"] for r in mine if r["cost_usd"] is not None]
        cost = f"${sum(costs):.2f}" if len(costs) == len(mine) else "not recorded"
        out.append(f"| {arm} | {rule['correct']}/{rule.total()} | "
                   f"{rule['wrong_rule']}/{rule.total()} | {ctrl['correct']}/{ctrl.total()} | "
                   f"{cost} |")
    unfinished = sum(r["outcome"] == "incomplete" for r in rows)
    if unfinished:
        out.append(f"\n{unfinished} of {len(rows)} trials did not finish and count as not correct.")
    if unfinished == len(rows):
        return "\n".join(out)
    for t, b in PRIMARY:
        if t in arms and b in arms:
            c = contrast(rows, t, b)
            out.append(f"\n{t} minus {b}: {100 * c['difference']:+.0f} points "
                       f"({100 * c['low']:+.0f} to {100 * c['high']:+.0f}, {c['cases']} cases): "
                       f"{c['verdict']}")
    return "\n".join(out)


def power(cases: int, repeats: int, base: float, gain: float, *, sims: int = 1000,
          case_sd: float = 1.5, arm_sd: float = 0.5, seed: int = 1) -> float:
    """Chance that a true ``gain`` gives an interval above zero (normal approximation)."""
    rng = random.Random(seed)
    zs = [rng.gauss(0, 1) for _ in range(2000)]

    def rate(x: float) -> float:
        return 1 / (1 + math.exp(-x))

    def centre(target: float) -> float:
        low, high = -9.0, 9.0
        for _ in range(40):
            mid = (low + high) / 2
            if statistics.fmean(rate(mid + case_sd * z) for z in zs) < target:
                low = mid
            else:
                high = mid
        return low

    a, b = centre(base), centre(base + gain)
    z = statistics.NormalDist().inv_cdf(1 - 0.05 / len(PRIMARY) / 2)
    hits = 0
    for _ in range(sims):
        d = []
        for _ in range(cases):
            c = rng.gauss(0, case_sd)
            pa, pb = rate(a + c + rng.gauss(0, arm_sd)), rate(b + c + rng.gauss(0, arm_sd))
            d.append(sum((rng.random() < pb) - (rng.random() < pa) for _ in range(repeats))
                     / repeats)
        hits += statistics.fmean(d) > z * statistics.stdev(d) / math.sqrt(cases)
    return hits / sims
