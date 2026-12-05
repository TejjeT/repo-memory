"""Sample size, interval width and cost for the #43 external evaluation. No model calls.

    python power.py [--input-tokens 800] [--output-tokens 1000] [--max-tokens 4000]
                    [--price-input 4] [--price-output 20]

Outcomes are paired and binary, one question per rule history unless stated.
For a true difference D (error rate of one arm minus RM) and a discordance rate
p_d (share of histories where exactly one of the two arms errs), the variance of
the per-history paired difference is p_d - D^2. A two-sided 95% interval then
has half-width z * sqrt((p_d - D^2) / n), and a bound clears a threshold T with
80% power when n >= (z + z_0.8)^2 * (p_d - D^2) / (D - T)^2. Prints Markdown.
"""

from __future__ import annotations

import argparse
import math

Z, Z_POWER = 1.959964, 0.841621  # two-sided 95%; power 0.8
MARGIN = 0.05  # five percentage points, fixed before any run
DISCORDANCE = (0.02, 0.05, 0.10, 0.15, 0.20, 0.30)


def histories_needed(d: float, threshold: float, pd: float) -> int | None:
    """Histories for the 95% bound on the far side of ``threshold`` from ``d``."""

    if pd < abs(d) or d == threshold:
        return None  # impossible: discordance below the net difference
    return math.ceil((Z + Z_POWER) ** 2 * (pd - d * d) / (d - threshold) ** 2)


def table(title: str, rows: list[tuple[str, list[str]]]) -> str:
    head = ["", *(f"p_d {p:.2f}" for p in DISCORDANCE)]
    lines = [f"**{title}**", "", "| " + " | ".join(head) + " |",
             "|" + "---|" * len(head)]
    lines += ["| " + " | ".join([label, *cells]) + " |" for label, cells in rows]
    return "\n".join(lines) + "\n"


def cell(value: int | None) -> str:
    return "–" if value is None else f"{value:,}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input-tokens", type=int, default=800)
    parser.add_argument("--output-tokens", type=int, default=1000)
    parser.add_argument("--max-tokens", type=int, default=4000)
    parser.add_argument("--price-input", type=float, default=4.0, help="USD per million")
    parser.add_argument("--price-output", type=float, default=20.0, help="USD per million")
    args = parser.parse_args()
    out = []

    out.append(table(
        "Histories for L4P - RM upper bound below +5 points (prefer the simpler approach)",
        [(f"true D = {d:+d}", [cell(histories_needed(d / 100, MARGIN, p)) for p in DISCORDANCE])
         for d in (0, 1, 2, 3, 4)]))
    out.append(table(
        "Histories for L4P - RM lower bound above +5 points (retain the engine)",
        [(f"true D = {d:+d}", [cell(histories_needed(d / 100, MARGIN, p)) for p in DISCORDANCE])
         for d in (10, 15, 20)]))
    out.append(table(
        "Histories for L4 - RM lower bound above 0 (stale documents cause errors)",
        [(f"true D = {d:+d}", [cell(histories_needed(d / 100, 0.0, p)) for p in DISCORDANCE])
         for d in (5, 10, 15, 20)]))
    out.append(table(
        "Half-width of the 95% interval, in points, at true D = 0",
        [(f"n = {n}", [f"±{100 * Z * math.sqrt(p / n):.1f}" for p in DISCORDANCE])
         for n in (16, 50, 100, 150, 200, 300, 500)]))

    lines = ["**Clustering: m questions per history, intra-history correlation rho**", "",
             "| m | rho | histories needed (x one-question n) | calls (x one-question calls) |",
             "|---|---|---|---|"]
    for m in (1, 2, 3):
        for rho in ((0.0,) if m == 1 else (0.0, 0.3, 0.6)):
            effect = 1 + (m - 1) * rho
            lines.append(f"| {m} | {rho:.1f} | {effect / m:.2f} | {effect:.2f} |")
    out.append("\n".join(lines) + "\n")

    per_call = (args.input_tokens * args.price_input
                + args.output_tokens * args.price_output) / 1e6
    worst = (args.input_tokens * args.price_input + args.max_tokens * args.price_output) / 1e6
    lines = [f"**Calls and cost, three arms, one question per history** "
             f"(per call: ${per_call:.4f} expected at {args.output_tokens:,} output tokens, "
             f"${worst:.4f} if every call reaches {args.max_tokens:,})", "",
             "| histories | calls | expected USD | worst-case USD | person-hours (build 20-30 min "
             "+ review 15 min) |", "|---|---|---|---|---|"]
    for n in (16, 60, 100, 150, 200, 300):
        calls = 3 * n
        lines.append(f"| {n} | {calls:,} | {calls * per_call:,.2f} | {calls * worst:,.2f} | "
                     f"{n * 35 / 60:.0f}-{n * 45 / 60:.0f} |")
    out.append("\n".join(lines) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
