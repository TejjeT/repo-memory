"""Checks for the distractor analysis (no model involved)."""

import importlib.util
import itertools
import json
import sys
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1] / "research/experiments/distractor"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"analysis_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def analyze():
    return _load("analyze")


@pytest.fixture(scope="module")
def scorer():
    return _load("score")


@pytest.fixture(scope="module")
def cases():
    return _load("cases").build(0, 2, arms=("L4", "L5", "RM"))


def _perfect(cases):
    return {c["case_id"]: c["expected_answer"] for c in cases}


def _constant(value, n):
    return {i: ("t", Fraction(value)) for i in range(n)}


def test_leaving_arms_out_changes_no_remaining_row(cases):
    every = _load("cases").build(0, 2)
    assert [r for r in every if r["arm"] in ("L4", "L5", "RM")] == cases


def test_sign_flip_matches_enumeration(analyze):
    values = [Fraction(1, 6), Fraction(1, 2), Fraction(-1, 3), Fraction(1), Fraction(0)]
    observed = abs(sum(values))
    flips = list(itertools.product((1, -1), repeat=4))
    extreme = sum(
        abs(sum(s * v for s, v in zip(signs, values, strict=False))) >= observed for signs in flips
    )
    got = analyze.sign_flip({i: ("t", v) for i, v in enumerate(values)})
    assert got == pytest.approx(extreme / len(flips))
    assert analyze.sign_flip(_constant(0, 5)) == 1.0
    assert analyze.sign_flip(_constant(1, 6)) == pytest.approx(2 / 64)


def test_intervals_never_claim_certainty(analyze):
    unseen = 1 - 0.025 ** (1 / 120)
    assert analyze.interval(_constant(0, 120), 0, 200) == pytest.approx((0, unseen))
    assert analyze.interval(_constant(1, 120), 0, 200) == pytest.approx((1 - unseen, 1))
    assert analyze.interval(_constant(0, 120), -1, 200) == pytest.approx((-unseen, unseen))
    assert 0.03 < unseen < 0.031


def test_interval_covers_a_mixed_sample(analyze):
    values = {i: ("ab"[i % 2], Fraction(i % 4 == 0)) for i in range(120)}
    lower, upper = analyze.interval(values, 0, 1000)
    assert lower < 0.25 < upper
    assert 0.1 < upper - lower < 0.2
    assert analyze.interval(values, 0, 1000) == (lower, upper)


def test_holm_is_monotone_and_capped(analyze):
    adjusted = analyze.holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.9})
    assert adjusted == pytest.approx({"a": 0.04, "c": 0.09, "b": 0.09, "d": 0.9})


@pytest.mark.parametrize(
    ("lower", "upper", "p", "expected"),
    [
        (-0.03, 0.03, 1.0, "filters are adequate at these counts"),
        (0.06, 0.2, 0.001, "distractors cause errors"),
        (0.01, 0.04, 0.01, "distractors cause errors, at a rate below the margin"),
        (-0.01, 0.08, 0.2, "inconclusive at this sample size"),
        (0.001, 0.08, 0.12, "inconclusive at this sample size"),  # bootstrap alone is not enough
    ],
)
def test_decision_rule(analyze, lower, upper, p, expected):
    assert analyze.decide(lower, upper, p) == expected


def test_perfect_answers_give_no_errors_in_any_arm(analyze, scorer, cases):
    report = analyze.analyse(cases, _perfect(cases), scorer, 200)
    assert report["primary"]["estimate"] == 0
    assert report["primary"]["base_queries"] == 6
    assert report["primary"]["decision"] == "inconclusive at this sample size"  # six is too few
    for arm in ("L4", "L5", "RM"):
        assert report["typed_cases_by_arm"][arm]["errors"] == 0
        assert report["typed_cases_by_arm"][arm]["assigned"] == 36
        assert report["by_arm_and_case_type"][arm]["control"]["assigned"] == 8


def test_errors_are_counted_once_per_base_query_and_missing_answers_are_wrong(
    analyze, scorer, cases
):
    answers = _perfect(cases)
    first = next(c for c in cases if c["arm"] == "L4" and c["case_type"] == "complement")
    base = first["source"]["query_index"]
    for case in cases:
        if case["arm"] == "L4" and case["source"]["query_index"] == base:
            del answers[case["case_id"]]
    report = analyze.analyse(cases, answers, scorer, 200)
    assert report["typed_cases_by_arm"]["L4"]["errors"] == 6
    assert report["primary"]["estimate"] == pytest.approx(1 / 6, abs=1e-4)
    assert report["primary"]["base_queries_that_differ"] == 1
    assert report["primary"]["p"] == 1.0
    assert report["errors_by_class"]["L4"] == {"no-response": 6}
    assert report["secondary"]["L4 - RM on complement"]["estimate"] == 0.5
    trend = report["secondary"]["L4 error trend over distractor count"]
    assert trend["estimate"] == 0  # equally wrong at every count
    assert "p_holm" in trend


def test_errors_only_at_four_distractors_give_a_positive_trend(analyze, scorer, cases):
    answers = _perfect(cases)
    for case in cases:
        if case["arm"] == "L4" and case["distractors"] == 4:
            answers[case["case_id"]] = "v0"
    report = analyze.analyse(cases, answers, scorer, 200)
    assert report["secondary"]["L4 error trend over distractor count"]["estimate"] > 0
    assert report["by_arm_and_distractors"]["L4"]["4"]["error_rate"] == 1
    assert report["by_arm_and_distractors"]["L4"]["1"]["error_rate"] == 0


def test_undelivered_values_are_reported_separately(analyze, scorer, cases):
    report = analyze.analyse(cases, {}, scorer, 200)
    missing = report["errors_where_a_required_value_was_not_delivered"]
    assert missing["L4"] == missing["RM"] == 0
    assert missing["L5"] == 18  # 12 complement items and 6 with an older exception


def test_study_must_be_complete_before_analysis(analyze, cases, tmp_path):
    collect = _load("collect")
    source = tmp_path / "cases.jsonl"
    few = [c for c in cases if c["distractors"] in (0, 1)]
    source.write_text("".join(json.dumps(c) + "\n" for c in few), encoding="utf-8")
    worker = tmp_path / "worker.py"
    answers = tmp_path / "answers.json"
    answers.write_text(json.dumps(_perfect(few)), encoding="utf-8")
    worker.write_text(
        "import json, sys\n"
        "r = json.load(sys.stdin)\n"
        "a = json.load(open(sys.argv[1]))[r['case_id']]\n"
        "print(json.dumps({'answer': a, 'model': r['model'], 'stop_reason': 'end_turn'}))\n",
        encoding="utf-8",
    )
    out = tmp_path / "study"
    command = [sys.executable, str(worker), str(answers)]
    manifest = collect.prepare(out, source, "m", command, 1, 30, {"effort": "medium"})
    assert {"PROTOCOL.md", "analyze.py"} <= set(manifest["code"])
    collect.run(out, limit=2)
    with pytest.raises(SystemExit, match="never issued"):
        analyze.analyse_study(out, 200)
    collect.run(out)
    report = analyze.analyse_study(out, 200)
    assert report["collection"]["receipted"] == len(few)
    assert report["primary"]["estimate"] == 0
