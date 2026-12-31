"""Checks the arithmetic behind research/experiments/published-memory-claims."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "research/experiments/published-memory-claims/reanalyse.py"
spec = importlib.util.spec_from_file_location("reanalyse", PATH)
reanalyse = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reanalyse)


def test_bm25_ranks_the_matching_text_first():
    texts = ["the cat sat", "retry limit is three attempts", "the dog ran"]
    assert reanalyse.bm25("what is the retry limit", texts)[0] == 1


def test_paired_difference_and_exact_p_value():
    pairs = [(True, False)] * 5 + [(True, True)] * 4 + [(False, False)]
    diff, low, high, p = reanalyse.paired(pairs)
    assert diff == pytest.approx(50)
    assert low < 50 < high
    assert p == pytest.approx(2 / 2**5)


def test_paired_with_no_disagreement():
    assert reanalyse.paired([(True, True), (False, False)]) == (0, 0, 0, 1.0)
