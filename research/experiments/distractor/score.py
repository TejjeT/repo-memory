"""Mechanical scorer for distractor cases. DRAFT for issue #43; no LLM judge.

Usage: python score.py CASES.jsonl RESPONSES.jsonl [--json]

Each response line is {"case_id": ..., "answer": "..."}. An answer is correct
only if its normalized form equals the case's ``expected_answer`` exactly:
lower-cased, split on whitespace, commas and semicolons, trailing full stops
dropped, de-duplicated and sorted. A case with no response is incorrect.

Errors are split as:

followed-distractor  the answer contains a value (vN or gN) that appears in a
                     delivered document but is not part of the expected answer;
                     values a document names only as not chosen (the case's
                     ``decoy_values``) do not count here
missed-complement    no such value, but a required guard (gN) is absent
other                any other wrong answer (missing or invented setting, a
                     value named only as not chosen, prose around the value, wrong format)
no-response          the case has no response
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

VALUE = re.compile(r"\b[vg]\d+\b")
ERRORS = ("followed-distractor", "missed-complement", "other", "no-response")


def normalize(answer: str) -> str:
    parts = (p.strip().rstrip(".") for p in re.split(r"[\s,;]+", answer.lower()))
    return " ".join(sorted({p for p in parts if p}))


def is_bare(answer: object) -> bool:
    """True if the answer is only vN/gN values, the one format scoring can credit."""

    if not isinstance(answer, str):
        return False
    tokens = normalize(answer).split()
    return bool(tokens) and all(VALUE.fullmatch(token) for token in tokens)


def classify(case: dict, answer: str | None) -> str:
    """Return "correct" or one of ERRORS."""

    if answer is None:
        return "no-response"
    if not isinstance(answer, str):
        return "other"
    if normalize(answer) == case["expected_answer"]:
        return "correct"
    expected = set(case["expected_answer"].split())
    given = set(VALUE.findall(answer.lower()))
    delivered = set()
    for document in case["delivered_documents"]:
        delivered |= set(VALUE.findall(document["text"].lower()))
    if given & (delivered - expected - set(case.get("decoy_values", ()))):
        return "followed-distractor"
    if any(v.startswith("g") for v in expected - given):
        return "missed-complement"
    return "other"


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def score(cases: list[dict], responses: list[dict]) -> dict:
    ids = [c["case_id"] for c in cases]
    known = set(ids)
    if len(known) != len(ids):
        raise ValueError("duplicate case_id in cases")
    answers: dict[str, str] = {}
    for response in responses:
        case_id = response["case_id"]
        if case_id in answers:
            raise ValueError(f"duplicate response for {case_id}")
        if case_id not in known:
            raise ValueError(f"response for unknown case {case_id}")
        answers[case_id] = response.get("answer")

    def blank() -> dict:
        return {"assigned": 0, "correct": 0, **{e: 0 for e in ERRORS}}

    by_arm: dict[str, dict] = defaultdict(blank)
    by_cell: dict[str, dict] = defaultdict(blank)
    for case in cases:
        result = classify(case, answers.get(case["case_id"]))
        cell = f"{case['arm']} | {case['case_type']} | d={case['distractors']}"
        for table in (by_arm[case["arm"]], by_cell[cell]):
            table["assigned"] += 1
            table[result] += 1
    return {"by_arm": dict(sorted(by_arm.items())), "by_cell": dict(sorted(by_cell.items()))}


def _table(rows: dict[str, dict], label: str) -> list[str]:
    lines = [
        f"| {label} | correct / assigned | " + " | ".join(ERRORS) + " |",
        "|---|---|" + "---|" * len(ERRORS),
    ]
    for name, row in rows.items():
        cells = " | ".join(str(row[e]) for e in ERRORS)
        lines.append(f"| {name} | {row['correct']} / {row['assigned']} | {cells} |")
    return lines


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Score distractor-case responses.")
    parser.add_argument("cases", type=Path)
    parser.add_argument("responses", type=Path)
    parser.add_argument("--json", action="store_true", help="print raw counts as JSON")
    args = parser.parse_args(argv)
    report = score(read_jsonl(args.cases), read_jsonl(args.responses))
    if args.json:
        json.dump(report, sys.stdout, indent=1)
        print()
        return
    print("\n".join(_table(report["by_arm"], "arm")))
    print()
    print("\n".join(_table(report["by_cell"], "arm | case type | distractors")))


if __name__ == "__main__":
    main()
