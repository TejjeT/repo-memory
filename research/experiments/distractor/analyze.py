"""Analysis of a counted distractor run (issue #43), fixed before collection.

    python analyze.py STUDY [--resamples N]

STUDY is a directory made by ``collect.py``. The report follows PROTOCOL.md,
"Analysis": error rates per arm and case type over assigned cases, the primary
contrast L4 - RM with the decision rule, and Holm-corrected secondary tests.

The unit of analysis is the base query. Its six typed items (three distractor
counts by two text conditions) share documents, so they are never treated as
independent.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from math import lcm
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARGIN = 0.05
ALPHA = 0.05
RESAMPLES = 10_000
SEED = 20261231
CONTROL = "control"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"distractor_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------
# Statistics. ``values`` maps a base query to (stratum, value in [-1, 1]).
# --------------------------------------------------------------------------


def estimate(values: dict) -> float:
    return sum(v for _, v in values.values()) / len(values)


def interval(values: dict, low: float, resamples: int = RESAMPLES) -> tuple[float, float]:
    """95% interval for the mean, resampling base queries within case type.

    A bootstrap has no width when every base query agrees, which would turn
    "no errors seen" into "no errors possible". The interval is therefore never
    closer to the edge of its range than the exact 95% bound for an event that
    was seen in none of n base queries, 1 - 0.025 ** (1 / n). ``low`` is the
    bottom of the range: 0 for a rate, -1 for a difference between two arms.
    """

    strata = defaultdict(list)
    for stratum, value in values.values():
        strata[stratum].append(float(value))
    groups = [strata[key] for key in sorted(strata)]
    rng = random.Random(SEED)
    means = sorted(
        sum(sum(rng.choices(group, k=len(group))) for group in groups) / len(values)
        for _ in range(resamples)
    )
    tail = round(resamples * ALPHA / 2)
    lower, upper = means[tail], means[-tail - 1]
    unseen = 1 - (ALPHA / 2) ** (1 / len(values))
    if low < 0 and all(value == 0 for _, value in values.values()):
        return -unseen, unseen
    return min(lower, 1 - unseen), max(upper, unseen)


def sign_flip(values: dict) -> float:
    """Exact two-sided p: under no effect, each base query's sign is a coin flip."""

    scores = [Fraction(v) for _, v in values.values() if v]
    if not scores:
        return 1.0
    scale = lcm(*(s.denominator for s in scores))
    steps = [abs(int(s * scale)) for s in scores]
    observed = abs(sum(int(s * scale) for s in scores))
    totals = {0: 1}
    for step in steps:
        following: Counter = Counter()
        for total, ways in totals.items():
            following[total + step] += ways
            following[total - step] += ways
        totals = following
    extreme = sum(ways for total, ways in totals.items() if abs(total) >= observed)
    return float(Fraction(extreme, 2 ** len(steps)))


def holm(tests: dict[str, float]) -> dict[str, float]:
    adjusted, running = {}, 0.0
    for rank, (name, p) in enumerate(sorted(tests.items(), key=lambda t: (t[1], t[0]))):
        running = max(running, min(1.0, p * (len(tests) - rank)))
        adjusted[name] = running
    return adjusted


def decide(lower: float, upper: float, p: float) -> str:
    """The decision rule of PROTOCOL.md for L4 - RM."""

    harmful = lower > 0 and p < ALPHA
    adequate = upper < MARGIN
    if harmful and adequate:
        return "distractors cause errors, at a rate below the margin"
    if harmful:
        return "distractors cause errors"
    if adequate:
        return "filters are adequate at these counts"
    return "inconclusive at this sample size"


# --------------------------------------------------------------------------
# From cases and answers to base-query values.
# --------------------------------------------------------------------------


def errors_by_item(cases: list[dict], answers: dict[str, str | None], scorer) -> dict:
    """{item id: {"base", "case", arm: 0 or 1}}; a missing answer is an error."""

    items: dict[str, dict] = {}
    for case in cases:
        source = case["source"]
        item = items.setdefault(
            case["item_id"], {"base": (source["seed"], source["query_index"]), "case": case}
        )
        wrong = scorer.classify(case, answers.get(case["case_id"])) != "correct"
        item[case["arm"]] = int(wrong)
    return items


def per_base(items: dict, value, keep=lambda case: True) -> dict:
    """Mean of ``value(item)`` for each base query, with its case type as stratum."""

    grouped = defaultdict(list)
    for item in items.values():
        if keep(item["case"]):
            grouped[item["base"], item["case"]["case_type"]].append(Fraction(value(item)))
    return {base: (kind, sum(v) / len(v)) for (base, kind), v in sorted(grouped.items())}


def typed(case: dict) -> bool:
    return case["case_type"] != CONTROL


def of_type(kind: str):
    return lambda case: case["case_type"] == kind


def gap(arm: str, reference: str = "RM"):
    return lambda item: item[arm] - item[reference]


def analyse(cases: list[dict], answers: dict, scorer, resamples: int = RESAMPLES) -> dict:
    items = errors_by_item(cases, answers, scorer)
    arms = sorted({case["arm"] for case in cases})
    kinds = sorted({case["case_type"] for case in cases if typed(case)})

    def rate(arm: str, keep) -> dict:
        chosen = [i for i in items.values() if keep(i["case"])]
        values = per_base(items, lambda i: i[arm], keep)
        return {
            "errors": sum(i[arm] for i in chosen),
            "assigned": len(chosen),
            "base_queries": len(values),
            "error_rate": round(float(estimate(values)), 4),
            "interval_95": [round(x, 4) for x in interval(values, 0, resamples)],
        }

    def contrast(value, keep) -> dict:
        values = per_base(items, value, keep)
        return {
            "estimate": round(float(estimate(values)), 4),
            "interval_95": [round(x, 4) for x in interval(values, -1, resamples)],
            "base_queries": len(values),
            "base_queries_that_differ": sum(1 for _, v in values.values() if v),
            "p": sign_flip(values),
        }

    primary = contrast(gap("L4"), typed)
    primary["decision"] = decide(*primary["interval_95"], primary["p"])

    counts = sorted({c["distractors"] for c in cases if typed(c)})
    centre = Fraction(sum(counts), len(counts))
    secondary = {
        "L4 error trend over distractor count": contrast(
            lambda i: i["L4"] * (i["case"]["distractors"] - centre) / max(counts), typed
        ),
        "L4 - RM, metadata only minus status in text": contrast(
            lambda i: gap("L4")(i) * (-1 if i["case"]["status_in_text"] else 1), typed
        ),
        **{f"L4 - RM on {kind}": contrast(gap("L4"), of_type(kind)) for kind in kinds},
        "L5 - RM on complement": contrast(gap("L5"), of_type("complement")),
        "L4 - RM on controls": contrast(gap("L4"), of_type(CONTROL)),
        "L5 - RM on controls": contrast(gap("L5"), of_type(CONTROL)),
    }
    for name, p in holm({name: test["p"] for name, test in secondary.items()}).items():
        secondary[name]["p_holm"] = p

    kinds_of_error: dict[str, Counter] = {arm: Counter() for arm in arms}
    not_delivered: Counter = Counter()
    for case in cases:
        result = scorer.classify(case, answers.get(case["case_id"]))
        if result == "correct":
            continue
        kinds_of_error[case["arm"]][result] += 1
        text = " ".join(d["text"].lower() for d in case["delivered_documents"])
        if not set(case["expected_answer"].split()) <= set(scorer.VALUE.findall(text)):
            not_delivered[case["arm"]] += 1
    return {
        "primary": primary,
        "typed_cases_by_arm": {arm: rate(arm, typed) for arm in arms},
        "by_arm_and_case_type": {
            arm: {kind: rate(arm, of_type(kind)) for kind in (*kinds, CONTROL)} for arm in arms
        },
        "by_arm_and_distractors": {
            arm: {
                str(n): rate(arm, lambda c, n=n: typed(c) and c["distractors"] == n)
                for n in counts
            }
            for arm in arms
        },
        "by_arm_and_status_in_text": {
            arm: {
                str(flag).lower(): rate(
                    arm, lambda c, flag=flag: typed(c) and c["status_in_text"] is flag
                )
                for flag in (False, True)
            }
            for arm in arms
        },
        "errors_by_class": {arm: dict(kinds_of_error[arm]) for arm in arms},
        "errors_where_a_required_value_was_not_delivered": {a: not_delivered[a] for a in arms},
        "secondary": secondary,
    }


def analyse_study(out: Path, resamples: int = RESAMPLES) -> dict:
    """Analyse a collected study. Refuses to run until every case was issued."""

    collect, scorer = _load("collect"), _load("score")
    collection = collect.score(out)["collection"]
    if collection["never_issued"]:
        raise SystemExit(f"{collection['never_issued']} cases were never issued; finish the run")
    cases = collect.read_jsonl(out / "cases.jsonl")
    _, digest = collect.verify(out)
    answers = {}
    for case in cases:
        path = out / "receipts" / f"{case['case_id']}.json"
        if path.exists():
            receipt = json.loads(path.read_text(encoding="utf-8"))
            if receipt["manifest_sha256"] == digest:
                answers[case["case_id"]] = receipt["answer"]
    return {"collection": collection, **analyse(cases, answers, scorer, resamples)}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("study", type=Path)
    parser.add_argument("--resamples", type=int, default=RESAMPLES)
    args = parser.parse_args(argv)
    json.dump(analyse_study(args.study, args.resamples), sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
