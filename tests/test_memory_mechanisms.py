"""Checks for research/experiments/memory-mechanisms (skipped without numpy)."""

import sys
from dataclasses import replace
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
FOLDER = Path(__file__).parents[1] / "research/experiments/memory-mechanisms"
sys.path.insert(0, str(FOLDER))

import cover  # noqa: E402


@pytest.mark.parametrize("cap", [0.1, 0.2, 0.5])
@pytest.mark.parametrize("weeks", [4, 13, 52])
def test_matched_decoys_keep_the_attacker_at_the_cap(cap, weeks):
    result = cover.evaluate(replace(cover.World(), hidden_weeks=weeks), cap, "age+group")
    assert result["silent_stale"] == 0
    assert result["worst"] <= cap + 1e-9


def test_decoy_flags_only_ever_end():
    decoys = cover.decoys(cover.World(), 0.2, "age+group")
    assert (np.diff(decoys, axis=1) <= 1e-12).all()


@pytest.mark.parametrize("design", ["shared flag", "number", "age"])
def test_weaker_designs_are_exposed(design):
    assert cover.evaluate(cover.World(), 0.2, design)["worst"] > 0.9


def test_deadline_holds_when_secrets_last_longer_than_planned():
    world = cover.World()
    _, reviews, decoys = cover.with_deadline(world, 0.2, 13)
    longer, _, _ = cover.with_deadline(replace(world, hidden_weeks=200), 0.2, 13)
    total = longer + reviews + decoys
    assert (longer[total > 0] / total[total > 0]).max() <= 0.2 + 1e-9


def test_simulated_flags_match_the_attackers_rating():
    rated, true_share, flags = cover.simulate(cover.World(), 0.2, "age+group")
    assert flags > 10_000
    assert abs(rated - true_share) < 0.02


def test_look_forward_only_adds_later_records():
    pytest.importorskip("scipy")
    import lookforward

    texts = [f"rule {w} timeout" for w in ("alpha", "beta", "gamma", "delta", "epsilon", "zeta",
                                           "eta", "theta", "iota", "kappa", "lamda", "mu")]
    vectors = np.eye(len(texts))
    corpus = lookforward.Corpus(texts, list(range(len(texts))), vectors)
    base = [9, 8, 7, 6, 5, 4]
    added = lookforward.expand(corpus, base, later_only=True)[6:]
    assert added and min(added[:2]) > 7
