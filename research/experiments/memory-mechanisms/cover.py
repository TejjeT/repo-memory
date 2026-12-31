"""Test B: flags that stop silent use of a replaced rule without exposing the hidden change.

A caller sees which rules are flagged "under review", since when, and which
flags started together. The attacker knows every rate and duration used here
and computes the exact chance that a flag hides a replacement. No model is
called. See PREDICTIONS.md.

    python cover.py            # default setting, sensitivity, simulated check
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

AGES = np.arange(400)  # weeks


@dataclass(frozen=True)
class World:
    """Assumed, not measured. Rates are events per week over the whole store."""

    rules: int = 1000
    hidden_rate: float = 0.5
    hidden_weeks: float = 13.0  # mean time until a hidden change is published
    hidden_sizes: tuple = (0.6, 0.15, 0.1, 0.1, 0.05)  # share replacing 1..5 rules
    review_rate: float = 8.0
    review_weeks: float = 3.0
    review_sizes: tuple = (0.85, 0.08, 0.04, 0.02, 0.01)


def survival(mean: float) -> np.ndarray:
    """Chance a flag is still up at each age (geometric duration)."""
    return (1 - 1 / mean) ** AGES


def streams(w: World) -> tuple[np.ndarray, np.ndarray]:
    """Expected flags up, by [size, age], for hidden changes and real reviews."""
    hidden = w.hidden_rate * np.outer(w.hidden_sizes, survival(w.hidden_weeks))
    review = w.review_rate * np.outer(w.review_sizes, survival(w.review_weeks))
    return hidden, review


def decoys(w: World, cap: float, design: str) -> np.ndarray:
    """Expected decoy flags up, by [size, age]."""
    hidden, review = streams(w)
    odds = (1 - cap) / cap
    sizes = np.arange(1, 6)[:, None]
    out = np.zeros_like(hidden)
    if design == "number":  # enough single decoys overall, lasting like reviews
        short = max(0.0, (odds * hidden * sizes).sum() - (review * sizes).sum())
        s = survival(w.review_weeks)
        out[0] = short * s / s.sum()
    elif design in ("age", "age+group"):
        need = odds * hidden - review
        if design == "age":  # treats every rule as if it changed alone
            need = np.zeros_like(need)
            need[0] = odds * (hidden * sizes).sum(0) - (review * sizes).sum(0)
        # A decoy only ever ends, so its curve cannot rise with age. The
        # smallest non-rising curve above the need is its running max from the right.
        out = np.maximum.accumulate(np.maximum(need, 0)[:, ::-1], axis=1)[:, ::-1]
    return out


def evaluate(w: World, cap: float, design: str) -> dict:
    hidden, review = streams(w)
    sizes = np.arange(1, 6)[:, None]
    stock = (hidden * sizes).sum()
    sound = w.rules - stock
    base = (review * sizes).sum() / sound
    if design == "silent":
        return dict(silent_stale=1.0, worst=stock / w.rules, extra=0.0, base=base)
    if design == "marker":
        return dict(silent_stale=0.0, worst=1.0, extra=0.0, base=0.0)
    if design == "flag all":
        return dict(silent_stale=0.0, worst=stock / w.rules, extra=1 - base, base=base)
    if design == "fresh noise":  # each read flags a sound rule with chance q; 20 reads
        p = stock / w.rules
        q = p * (1 - cap) / (cap * (1 - p))
        return dict(silent_stale=0.0, worst=p / (p + (1 - p) * q**20), extra=q, base=0.0)
    d = decoys(w, cap, design)
    total = hidden + review + d
    live = hidden > hidden.sum() * 1e-4  # ignore ages almost no flag reaches
    posterior = np.where(live, hidden / total, 0)
    exposed = (hidden * sizes * (posterior > cap + 1e-9)).sum() / stock
    return dict(silent_stale=0.0, worst=posterior.max(), extra=(d * sizes).sum() / sound,
                base=base, exposed=exposed)


DESIGNS = ("silent", "marker", "flag all", "fresh noise",
           "shared flag", "number", "age", "age+group")


def simulate(w: World, cap: float, design: str, weeks: int = 200_000, seed: int = 1) -> tuple:
    """Draw events; among flags the attacker rates most suspicious, how many hide a change?"""
    rng = np.random.default_rng(seed)
    d = decoys(w, cap, design)
    hidden, review = streams(w)
    total = hidden + review + d
    drawn = [rng.poisson(x * weeks / 100) for x in (hidden, review, d)]
    rated = np.where(total > 0, hidden / np.where(total > 0, total, 1), 0)
    seen = sum(drawn)
    top = np.sort(np.unique(np.round(rated[seen >= 200], 6)))[::-1][:1]
    pick = (np.round(rated, 6) >= top[0]) & (seen >= 200)
    return float(rated[pick].max()), drawn[0][pick].sum() / seen[pick].sum(), int(seen[pick].sum())


def with_deadline(w: World, cap: float, deadline: int) -> tuple[np.ndarray, ...]:
    """Added after the first results: every flag must end by a deadline.

    The decoys assume the worst, that hidden changes always last until then,
    so the cap no longer depends on guessing how long they stay hidden.
    """
    hidden, review = streams(w)
    inside = deadline > AGES
    longest = w.hidden_rate * np.outer(w.hidden_sizes, inside.astype(float))
    need = np.maximum((1 - cap) / cap * longest - review * inside, 0)
    d = np.maximum.accumulate(need[:, ::-1], axis=1)[:, ::-1]
    return hidden * inside, review * inside, d


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


if __name__ == "__main__":
    w, cap = World(), 0.2
    print(f"Default setting, cap {pct(cap)}")
    print("design | replaced rules used silently | attacker's best certainty | "
          "hidden changes exposed above cap | sound rules flagged extra (plus real reviews)")
    for name in DESIGNS:
        r = evaluate(w, cap, name)
        exposed = r.get("exposed", float(r["worst"] > cap))
        print(f"{name} | {pct(r['silent_stale'])} | {pct(r['worst'])} | {pct(exposed)} | "
              f"{pct(r['extra'])} (+{pct(r['base'])})")

    print("\nCost of age+group decoys: extra sound rules flagged")
    print("weeks hidden | cap 10% | cap 20% | cap 33% | cap 50%")
    for weeks in (4, 13, 26, 52):
        v = replace(w, hidden_weeks=weeks)
        costs = [evaluate(v, c, "age+group")["extra"] for c in (0.1, 0.2, 1 / 3, 0.5)]
        print(weeks, "|", " | ".join(pct(x) for x in costs))
    print("with no real reviews, cap 20%:",
          pct(evaluate(replace(w, review_rate=1e-9), cap, "age+group")["extra"]))

    print("\nWhen the design's assumptions are wrong (cap 20%, age+group)")
    planned = decoys(w, cap, "age+group")
    for label, v in (("hidden changes 3x as common", replace(w, hidden_rate=1.5)),
                     ("hidden changes last twice as long", replace(w, hidden_weeks=26)),
                     ("half as many real reviews", replace(w, review_rate=4))):
        h, r = streams(v)
        post = np.where(h > h.sum() * 1e-4, h / (h + r + planned), 0)
        print(f"{label} | attacker up to {pct(post.max())}")
    for k in (3, 10):
        odds = cap / (1 - cap) * k
        print(f"attacker has an outside hint worth {k}x | up to {pct(odds / (1 + odds))}")

    print("\nWith a publish-by deadline (added after seeing the results above), cap 20%")
    print("deadline | extra sound rules flagged | attacker, as planned | "
          "attacker, if hidden changes last twice as long | "
          "hidden changes forced out by the deadline")
    sizes = np.arange(1, 6)[:, None]
    for weeks in (4, 8, 13, 26):
        h, r, d = with_deadline(w, cap, weeks)
        h2, _, _ = with_deadline(replace(w, hidden_weeks=26), cap, weeks)
        worst = [(x / np.maximum(x + r + d, 1e-300)).max() for x in (h, h2)]
        print(f"{weeks} weeks | {pct((d * sizes).sum() / w.rules)} | {pct(worst[0])} | "
              f"{pct(worst[1])} | {pct(survival(w.hidden_weeks)[weeks])}")

    print("\nSimulated check: attacker's rating, share truly hidden, flags")
    for name in ("shared flag", "number", "age", "age+group"):
        a, b, n = simulate(w, cap, name)
        print(f"{name} | {pct(a)} | {pct(b)} | {n}")
