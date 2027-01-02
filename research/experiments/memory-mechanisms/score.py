"""Score lookforward.py output: python score.py rfc rfc.json | python score.py lme lme.json"""

import json
import sys
from pathlib import Path

import numpy as np

NAMES = ("bm25", "dense", "fused", "fused+feedback", "fused+recent", "look-forward")


def table(label: str, values: dict[str, np.ndarray]) -> None:
    rng = np.random.default_rng(0)
    n = len(values["fused"])
    draws = rng.integers(0, n, (5000, n))
    means = {k: 100 * v.mean() for k, v in values.items()}
    best = max((k for k in NAMES if k != "look-forward"), key=means.get)
    print(f"\n{label} (n={n})")
    for k in NAMES:
        gap = 100 * (values["look-forward"] - values[k])
        low, high = np.percentile(gap[draws].mean(1), [2.5, 97.5])
        note = f" | look-forward {gap.mean():+.1f} ({low:+.1f} to {high:+.1f})"
        note = "" if k == "look-forward" else note
        print(f"  {k}: {means[k]:.1f}%{note}{'  <- best other' if k == best else ''}")


def rfc(rows: list[dict]) -> None:
    both = ("updated-by", "obsoleted-by")

    def share(kinds, keep=lambda named: True):
        out = {k: [] for k in NAMES}
        for r in rows:
            use = [(kind, i) for kind in kinds for i, named in enumerate(r["names_old"][kind])
                   if keep(named)]
            if use:
                for k in NAMES:
                    out[k].append(np.mean([r[k][kind][i] for kind, i in use]))
        return {k: np.array(v) for k, v in out.items()}

    table("RFC, changing documents found in 10 results", share(both))
    table("  only 'updates'", share(both[:1]))
    table("  only 'obsoletes'", share(both[1:]))
    table("  changer's abstract names the old RFC (exploratory)", share(both, lambda n: n))
    table("  changer's abstract does not name it (exploratory)", share(both, lambda n: not n))
    print("\nold RFC itself found:", {k: round(100 * np.mean([r[k]["self"] for r in rows]), 1)
                                      for k in NAMES})


def lme(rows: list[dict]) -> None:
    table("LongMemEval-M, latest evidence session found",
          {k: np.array([float(r[k][-1]) for r in rows]) for k in NAMES})
    table("  every evidence session found",
          {k: np.array([float(all(r[k])) for r in rows]) for k in NAMES})


if __name__ == "__main__":
    {"rfc": rfc, "lme": lme}[sys.argv[1]](json.loads(Path(sys.argv[2]).read_text()))
