"""Draft cases of the public-records study. No model and no network."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[1] / "research/experiments/public-records/cases.py"
_spec = importlib.util.spec_from_file_location("public_records_cases", PATH)
cases = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = cases
_spec.loader.exec_module(cases)


@pytest.mark.parametrize("case", cases.CASES, ids=lambda c: c.id)
def test_the_check_tells_outcomes_apart(case):
    assert cases.outcome(case, case.reference) == "correct"
    assert cases.outcome(case, case.starter) == "broken"
    assert cases.outcome(case, {}) == "broken"
    if case.stratum != "control":
        assert cases.outcome(case, case.naive) == "missed_rule"


@pytest.mark.parametrize("case", cases.CASES, ids=lambda c: c.id)
def test_the_task_does_not_give_the_rule_away(case):
    seen = (case.prompt + "\n".join(case.starter.values())).lower()
    assert not [g for g in case.giveaways if g.lower() in seen]
    if case.stratum != "control":
        assert case.giveaways and case.rule and case.source
        assert (case.page is not None) == (case.stratum == "documented")


def test_a_comment_cannot_pass_a_check():
    case = next(c for c in cases.CASES if c.id == "spec-locale")
    name, text = next(iter(case.naive.items()))
    assert cases.outcome(case, {name: "# Gitlab::I18n.with_locale(:de)\n" + text}) == "missed_rule"
