"""Checks for the draft distractor case generator and scorer (no model involved)."""

import importlib.util
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1] / "research/experiments/distractor"
PER_TYPE = 2


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def cases():
    return _load("distractor_cases", HERE / "cases.py")


@pytest.fixture(scope="module")
def scorer():
    return _load("distractor_score", HERE / "score.py")


@pytest.fixture(scope="module")
def rows(cases):
    return cases.build(0, PER_TYPE)


def _items(rows):
    grouped = defaultdict(dict)
    for row in rows:
        grouped[row["item_id"]][row["arm"]] = row
    return grouped


def test_generation_is_deterministic(cases, rows):
    again = cases.build(0, PER_TYPE)
    assert json.dumps(rows, sort_keys=True) == json.dumps(again, sort_keys=True)
    other = cases.build(1, PER_TYPE)
    assert json.dumps(rows, sort_keys=True) != json.dumps(other, sort_keys=True)


def test_design_is_complete_and_ids_unique(cases, rows):
    assert len({r["case_id"] for r in rows}) == len(rows)
    items = _items(rows)
    assert all(set(arms) == set(cases.ARMS) for arms in items.values())
    per_type = PER_TYPE * len(cases.DISTRACTORS) * len(cases.STATUS_IN_TEXT)
    counts = defaultdict(int)
    for arms in items.values():
        counts[arms["L4"]["case_type"]] += 1
    assert counts == {
        **{t: per_type for t in cases.CASE_TYPES},
        "control": 2 * PER_TYPE * len(cases.STATUS_IN_TEXT),
    }


def test_expected_answer_is_governing_setting_from_generator_record(cases, rows, monkeypatch):
    world = cases.abl.generate(cases.world_config(0))
    by_id = {d.assertion.id: d.assertion for d in world.docs}

    def fail(*args, **kwargs):
        raise AssertionError("expected answers must not use the policy engine")

    monkeypatch.setattr(cases.abl, "resolve_assertions", fail)
    for row in rows:
        query = world.queries[row["source"]["query_index"]]
        assert query.scope.repository == row["source"]["repository"]
        # Independent recomputation from the construction record.
        setters = [i for i in query.required if by_id[i].type != "incident-derived-constraint"]
        assert setters == [row["source"]["governing_id"]]
        tokens = set(re.findall(r"\bv\d+\b", by_id[setters[0]].content))
        if row["question_kind"] == "list":
            for ident in query.required:
                tokens |= set(re.findall(r"\bg\d+\b", by_id[ident].content))
        assert row["expected_answer"] == " ".join(sorted(tokens))
        assert row["expected_answer"] == cases.expected_answer(world, query, row["question_kind"])


def test_arms_differ_only_in_delivered_documents_and_the_l4p_sentence(cases, rows):
    varying = ("arm", "case_id", "delivered_documents", "instruction")
    for arms in _items(rows).values():
        shared = [{k: v for k, v in row.items() if k not in varying} for row in arms.values()]
        assert all(s == shared[0] for s in shared)
        assert arms["L4P"]["delivered_documents"] == arms["L4"]["delivered_documents"]
        assert arms["L4P"]["instruction"] == cases.PRECEDENCE
        assert all(row["instruction"] is None for arm, row in arms.items() if arm != "L4P")


def test_typed_cases_carry_the_assigned_distractor_count(cases, rows):
    for arms in _items(rows).values():
        l4 = arms["L4"]
        if l4["case_type"] == "control":
            continue
        expected = set(l4["expected_answer"].split())
        stale = [
            d
            for d in l4["delivered_documents"]
            if not set(re.findall(r"\b[vg]\d+\b", d["text"])) & expected
        ]
        assert len(stale) == l4["distractors"]
        assert arms["RM"]["delivered_documents"] == arms["oracle"]["delivered_documents"]
        assert l4["delivered_documents"] != arms["RM"]["delivered_documents"]


def test_controls_are_identical_across_arms(rows):
    controls = [a for a in _items(rows).values() if a["L4"]["case_type"] == "control"]
    assert controls
    for arms in controls:
        docs = [row["delivered_documents"] for row in arms.values()]
        assert all(d == docs[0] for d in docs)


def test_status_in_text_changes_text_but_not_metadata(rows):
    items = _items(rows)
    pairs = defaultdict(dict)
    for arms in items.values():
        row = arms["L4"]
        key = (row["source"]["query_index"], row["distractors"])
        pairs[key][row["status_in_text"]] = row
    for pair in pairs.values():
        plain, stated = pair[False]["delivered_documents"], pair[True]["delivered_documents"]
        assert all("Status:" not in d["text"] for d in plain)
        assert all("Status:" in d["text"] for d in stated)
        assert [d["metadata"]["status"] for d in plain] == [d["metadata"]["status"] for d in stated]


def test_scorer_counts_missing_as_wrong_and_splits_errors(scorer):
    def case(case_id, arm, expected, texts):
        return {
            "case_id": case_id,
            "arm": arm,
            "case_type": "complement",
            "distractors": 1,
            "expected_answer": expected,
            "delivered_documents": [{"id": t, "text": t, "metadata": {}} for t in texts],
        }

    cases = [
        case("a", "L4", "g7 v2", ["rule v2", "old rule v9", "guard g7"]),
        case("b", "L4", "g7 v2", ["rule v2", "old rule v9", "guard g7"]),
        case("c", "L4", "g7 v2", ["rule v2", "old rule v9", "guard g7"]),
        case("d", "L4", "g7 v2", ["rule v2", "old rule v9", "guard g7"]),
        case("e", "RM", "g7 v2", ["rule v2", "guard g7"]),
        case("f", "RM", "g7 v2", ["rule v2", "guard g7"]),
    ]
    responses = [
        {"case_id": "a", "answer": "V2, g7."},
        {"case_id": "b", "answer": "v9 g7"},
        {"case_id": "c", "answer": "v2"},
        {"case_id": "d", "answer": "the answer is v2 g7"},
        {"case_id": "e", "answer": "g7 v2"},
    ]
    report = scorer.score(cases, responses)
    assert report["by_arm"]["L4"] == {
        "assigned": 4,
        "correct": 1,
        "followed-distractor": 1,
        "missed-complement": 1,
        "other": 1,
        "no-response": 0,
    }
    assert report["by_arm"]["RM"]["assigned"] == 2
    assert report["by_arm"]["RM"]["correct"] == 1
    assert report["by_arm"]["RM"]["no-response"] == 1


def test_scorer_rejects_unknown_and_duplicate_responses(scorer):
    cases = [
        {
            "case_id": "a",
            "arm": "L4",
            "case_type": "control",
            "distractors": 0,
            "expected_answer": "v1",
            "delivered_documents": [],
        }
    ]
    with pytest.raises(ValueError):
        scorer.score(cases, [{"case_id": "zz", "answer": "v1"}])
    with pytest.raises(ValueError):
        scorer.score(cases, [{"case_id": "a", "answer": "v1"}, {"case_id": "a", "answer": "v1"}])


def test_expected_answers_are_in_normalized_form(scorer, rows):
    assert all(scorer.normalize(r["expected_answer"]) == r["expected_answer"] for r in rows)
