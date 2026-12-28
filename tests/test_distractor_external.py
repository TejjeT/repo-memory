"""Tooling for the #43 external rule-history set.

The RFC and PEP texts are not in the repository, so the end-to-end checks run
on small synthetic documents. No model is called.
"""

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1] / "research/experiments/distractor/external"


def load(name):
    spec = importlib.util.spec_from_file_location(f"external_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


build, histories, power, rfc_index = map(load, ("build", "histories", "power", "rfc_index"))
CASES = build.read_jsonl(HERE / "manifest.jsonl")

INDEX_XML = """<rfc-index xmlns="https://www.rfc-editor.org/rfc-index">
{}</rfc-index>"""
ENTRY = """<rfc-entry><doc-id>{doc}</doc-id><title>Widgets</title>
<date><month>{month}</month><year>{year}</year></date>{relations}
<current-status>PROPOSED STANDARD</current-status><stream>IETF</stream></rfc-entry>
"""


def relation(tag, *docs):
    return f"<{tag}>" + "".join(f"<doc-id>{d}</doc-id>" for d in docs) + f"</{tag}>"


def rfc_text(number, month, year, header, body):
    return (f"Network Working Group{'A. Author':>40}\n"
            f"Request for Comments: {number}\n{header}"
            f"Category: Standards Track{f'{month} {year}':>40}\n\n\n"
            f"                 Widgets\n\n1.  Limit\n\n   {body}\n")


@pytest.fixture
def world(tmp_path):
    """RFC 9002 obsoletes RFC 9001; RFC 9003 updates RFC 9002."""

    texts = {
        9001: rfc_text(9001, "May", 2001, "", "The widget limit is 5."),
        9002: rfc_text(9002, "May", 2011, "Obsoletes: 9001\n", "The widget limit is 7."),
        9003: rfc_text(9003, "May", 2021, "Updates: 9002\n",
                       "The widget limit for blue widgets is 9."),
    }
    pins = {"files": {}}
    for number, text in texts.items():
        path = tmp_path / f"rfc{number}.txt"
        path.write_text(text)
        pins["files"][f"RFC{number}"] = build.sha256(path)
    xml = tmp_path / "rfc-index.xml"
    xml.write_text(INDEX_XML.format("".join([
        ENTRY.format(doc="RFC9001", month="May", year=2001,
                     relations=relation("obsoleted-by", "RFC9002")),
        ENTRY.format(doc="RFC9002", month="May", year=2011,
                     relations=relation("obsoletes", "RFC9001")
                     + relation("updated-by", "RFC9003")),
        ENTRY.format(doc="RFC9003", month="May", year=2021,
                     relations=relation("updates", "RFC9002")),
    ])))
    snapshot = tmp_path / "index.jsonl.gz"
    rfc_index.write(rfc_index.parse(xml), snapshot)
    pins["rfc_index"] = {"snapshot_sha256": build.sha256(snapshot)}
    return lambda: build.Sources(tmp_path, snapshot, tmp_path, pins)


def stale_case(**changes):
    excerpt = [{"anchor": "^1\\.\\s+Limit$", "label": "Section 1", "paragraphs": 2}]
    return {
        "case_id": "EXT-T1", "history_id": "H-T1", "family": "t", "category": "stale-rule",
        "history": ["RFC9001", "RFC9002"], "topic": "widget limit",
        "question": "What is the widget limit?", "options": ["5", "7"], "expected_answer": "7",
        "stale_answers": {"5": ["RFC9001"]},
        "documents": {d: excerpt for d in ("RFC9001", "RFC9002", "RFC9003")},
        "governing": [{"doc": "RFC9002", "quote": "The widget limit is 7."}],
        "competing": [{"doc": "RFC9001", "quote": "The widget limit is 5."}],
        "security_relevant": False, "as_of": "2026-12-01", "split": "construction",
        "review_status": "needs-independent-review", **changes,
    }


def complement_case(**changes):
    """The updated document governs; the update is narrower."""

    case = stale_case(
        category="complement", history=["RFC9002"], options=["7", "9"],
        question="What is the limit for red widgets?", stale_answers={"9": ["RFC9003"]},
        competing=[{"doc": "RFC9003", "quote": "The widget limit for blue widgets is 9."}])
    # Not a real history: RFC 9001 is left out so that L4 equals RM.
    case["topic"] = "widget limit (is 7|for blue)"
    case["documents"] = {d: case["documents"][d] for d in ("RFC9002", "RFC9003")}
    return {**case, **changes}


def test_stale_case_passes_and_only_l4_delivers_the_old_rule(world):
    result = build.evaluate(world(), stale_case())
    assert result["problems"] == []
    assert result["L4"] == ["RFC9001", "RFC9002", "RFC9003"]
    assert result["RM"] == result["L4S"] == ["RFC9002", "RFC9003"]


def test_l4s_uses_the_index_field_and_reports_a_lost_governing_document(world):
    src = world()
    src.index["RFC9002"]["obsoleted-by"] = ["RFC9003"]  # in the index, printed nowhere
    result = build.evaluate(src, stale_case())
    assert result["problems"] == []
    assert result["RM"] == ["RFC9002", "RFC9003"]
    assert result["L4S"] == ["RFC9003"]
    assert result["governing_lost_by_l4s"] == ["RFC9002"]


@pytest.mark.parametrize(("changes", "message"), [
    ({"governing": [{"doc": "RFC9002", "quote": "The widget limit is 8."}]}, "governing quote"),
    ({"expected_answer": "6"}, "expected answer not an option"),
    ({"topic": "widget limit is"}, "corpus rule"),
    ({"category": "complement"}, "L4 != RM"),
    ({"review_status": "done"}, "review_status"),
])
def test_broken_cases_are_reported(world, changes, message):
    problems = build.evaluate(world(), stale_case(**changes))["problems"]
    assert any(message in p for p in problems), problems


def test_a_reviewed_case_passes(world):
    assert build.evaluate(world(), stale_case(review_status="reviewed"))["problems"] == []


def test_complement_needs_an_older_governing_document(world):
    assert build.evaluate(world(), complement_case())["problems"] == []
    newest_governs = complement_case(
        expected_answer="9", stale_answers={"7": ["RFC9002"]},
        governing=complement_case()["competing"], competing=complement_case()["governing"])
    problems = build.evaluate(world(), newest_governs)["problems"]
    assert any("no governing document is older" in p for p in problems)


def test_changed_source_text_is_reported(world, tmp_path):
    src = world()
    (tmp_path / "rfc9001.txt").write_text("changed")
    src.lines("RFC9001")
    assert any("does not match its pin" in p for p in src.problems)


def test_printed_header_wins_over_the_index():
    lines = [
        "Internet Engineering Task Force (IETF)                  R. Fielding, Ed.",
        "Request for Comments: 9110                                         Adobe",
        "STD: 97                                               M. Nottingham, Ed.",
        "Obsoletes: 2818, 7230, 7231,                                      Fastly",
        "           7538, 7615                                    J. Reschke, Ed.",
        "Updates: 3864                                                 greenbytes",
        "Category: Standards Track                                      June 2022",
        "ISSN: 2070-1721", "", "Obsoletes: 1",
    ]
    assert build.printed_header(lines) == {
        "obsoletes": ["RFC2818", "RFC7230", "RFC7231", "RFC7538", "RFC7615"],
        "updates": ["RFC3864"], "date": ("June", 2022)}


def test_printed_header_reads_a_hyphenated_rfc_number():
    lines = ["Request for Comments:  1042                                  J. Reynolds",
             "Obsoletes: RFC-948                                         February 1988", ""]
    assert build.printed_header(lines) == {
        "obsoletes": ["RFC948"], "updates": [], "date": ("February", 1988)}


def test_arms_share_documents_and_only_l4p_has_the_sentence(world):
    case = {**stale_case(), "group": "g"}
    rows = {r["arm"]: r for r in build.arm_rows(case, build.evaluate(world(), case), "SENTENCE")}
    assert rows["L4"]["delivered_documents"] == rows["L4P"]["delivered_documents"]
    assert [rows[a]["instruction"] for a in build.ARMS] == [None, "SENTENCE", None, None]
    assert all(d in rows["L4"]["delivered_documents"] for d in rows["RM"]["delivered_documents"])
    assert rows["L4S"]["delivered_documents"] == rows["RM"]["delivered_documents"]
    assert rows["L4S"]["source"]["l4s_equals_rm"] is True


@pytest.mark.parametrize(("answer", "outcome"), [
    ("7", "correct"), (" `7`. ", "correct"), ("5", "followed-stale"), ("9", "other-option"),
    ("7, not 5", "unparseable"), ("", "no-response"), (None, "no-response"),
])
def test_classify(answer, outcome):
    case = {"expected_answer": "7", "stale_answers": ["5"], "options": ["5", "7", "9"]}
    assert build.classify(case, answer) == outcome


def test_contrast_counts_discordant_pairs_and_uses_the_wider_interval():
    items = [{"group": str(i), "wrong": {"L4": i < 4, "RM": i == 9}} for i in range(20)]
    out = build.contrast(items, "L4", "RM")
    assert (out["only_L4_wrong"], out["only_RM_wrong"]) == (4, 1)
    assert out["difference_points"] == 15.0
    low, high = out["decision_interval_95"]
    assert low == min(out["agresti_min_95"][0], out["cluster_bootstrap_95"][0])
    assert high == max(out["agresti_min_95"][1], out["cluster_bootstrap_95"][1])


def test_analyse_splits_l4s_by_whether_its_delivery_differs_from_rm():
    source = {"split": "construction", "security_relevant": False, "governing_year": 2021,
              "competing_in_rm": False}
    rows = [{"case_id": f"{i}-{arm}", "item_id": str(i), "arm": arm, "case_type": "stale-rule",
             "source": {**source, "group": str(i), "l4s_equals_rm": i > 0}}
            for i in range(3) for arm in build.ARMS]
    outcomes = {r["case_id"]: "correct" for r in rows} | {"0-RM": "followed-stale"}
    report = build.analyse(rows, outcomes)
    differ = report["stale-rule, L4S and RM deliver different documents"]
    assert (differ["histories"], differ["L4S-RM"]["only_RM_wrong"]) == (1, 1)
    same = report["stale-rule, L4S and RM deliver the same documents (noise control)"]
    assert (same["histories"], same["L4S-RM"]["difference_points"]) == (2, 0.0)


def test_power_matches_the_design_table():
    assert power.histories_needed(0.0, 0.05, 0.05) == 157
    assert power.histories_needed(0.10, 0.0, 0.10) == 71
    assert power.histories_needed(0.10, 0.05, 0.05) is None


def test_index_snapshot_matches_its_pin():
    pins = json.loads((HERE / "sources.json").read_text())
    digest = hashlib.sha256((HERE / pins["rfc_index"]["snapshot"]).read_bytes()).hexdigest()
    assert digest == pins["rfc_index"]["snapshot_sha256"]


def test_held_out_order_is_seeded_and_avoids_construction_documents():
    rfcs = histories.rfc_histories(rfc_index.SNAPSHOT)
    first, second = (histories.held_out_order(rfcs, HERE / "manifest.jsonl", 1) for _ in "ab")
    assert first == second
    assert first["pool"] == 540  # DESIGN.md
    assert first["l4s_equals_rm_index_only"] == 493  # DESIGN.md
    drawn = {d for h in first["order"] for d in h["documents"]}
    assert not drawn & {d for c in CASES for d in c["history"]}


def test_manifest_cases_are_well_formed():
    assert len(CASES) == len({c["case_id"] for c in CASES}) == 16
    for case in CASES:
        assert case["expected_answer"] in case["options"]
        assert set(case["stale_answers"]) <= set(case["options"]) - {case["expected_answer"]}
        quoted = {e["doc"] for e in case["competing"]}
        cited = {d for docs in case["stale_answers"].values() for d in docs}
        assert quoted <= cited, case["case_id"]
