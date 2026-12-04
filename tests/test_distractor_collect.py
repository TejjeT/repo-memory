"""Collector for the #43 distractor experiment, exercised with synthetic workers only.

No model is called. The workers here are test doubles; nothing they produce
is trial evidence.
"""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1] / "research/experiments/distractor"


@pytest.fixture(scope="module")
def collect():
    spec = importlib.util.spec_from_file_location("distractor_collect", HERE / "collect.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def case(case_id, expected="v7", arm="L4"):
    return {
        "case_id": case_id,
        "case_type": "exception-active",
        "arm": arm,
        "distractors": 1,
        "question": f"Which setting applies? ({case_id})",
        "expected_answer": expected,
        "delivered_documents": [
            {"id": "EA-1", "text": "rule: use setting v3.", "metadata": {"status": "approved"}},
            {"id": "EA-2", "text": f"exempt; uses {expected}.", "metadata": {"status": "approved"}},
        ],
    }


def write_cases(tmp_path, rows):
    path = tmp_path / "cases.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def worker(tmp_path, body):
    """A synthetic adapter: reads the request, prints a response built by ``body``."""

    script = tmp_path / "worker.py"
    script.write_text(
        "import json, sys\n"
        "request = json.load(sys.stdin)\n"
        f"{body}\n"
    )
    return [sys.executable, str(script)]


ANSWER_V7 = 'print(json.dumps({"answer": "v7", "model": "test-double", "usage": None}))'


def test_prepare_freezes_inputs_and_refuses_reuse(collect, tmp_path):
    rows = [case(f"c{i}") for i in range(6)]
    out = tmp_path / "study"
    cases_path = write_cases(tmp_path, rows)
    manifest = collect.prepare(out, cases_path, "m", worker(tmp_path, ANSWER_V7), 1, 30)

    schedule = json.loads((out / "schedule.json").read_text())
    assert sorted(schedule) == sorted(r["case_id"] for r in rows)
    assert set(manifest["frozen"]) == {"cases.jsonl", "prompts.jsonl", "schedule.json"}
    assert "policy.py" in manifest["code"]
    with pytest.raises(SystemExit):
        collect.prepare(out, cases_path, "m", worker(tmp_path, ANSWER_V7), 1, 30)


def test_relative_worker_command_is_refused(collect, tmp_path):
    with pytest.raises(SystemExit):
        cases_path = write_cases(tmp_path, [case("c1")])
        collect.prepare(tmp_path / "s", cases_path, "m", ["python"], 1, 30)


def test_run_and_score_end_to_end(collect, tmp_path):
    rows = [case("c1"), case("c2", expected="v9"), case("c3", arm="RM")]
    out = tmp_path / "study"
    collect.prepare(out, write_cases(tmp_path, rows), "m", worker(tmp_path, ANSWER_V7), 3, 30)

    assert collect.run(out) == {"attempted": 3}
    receipt = json.loads((out / "receipts" / "c1.json").read_text())
    assert receipt["answer"] == "v7" and receipt["model_reported"] == "test-double"
    report = collect.score(out)
    assert report["by_arm"]["L4"]["correct"] == 1
    assert report["by_arm"]["L4"]["other"] == 1  # c2 expected v9, worker said v7
    assert report["by_arm"]["RM"]["correct"] == 1
    assert report["collection"]["incomplete"] == 0


def test_cases_are_never_rerun_and_incomplete_counts_as_no_response(collect, tmp_path):
    rows = [case("c1"), case("c2")]
    out = tmp_path / "study"
    collect.prepare(out, write_cases(tmp_path, rows), "m", worker(tmp_path, ANSWER_V7), 3, 30)
    (out / "started" / "c2").write_text("crashed before the receipt\n")

    assert collect.run(out) == {"attempted": 1}
    assert collect.run(out) == {"attempted": 0}
    report = collect.score(out)
    assert report["collection"]["incomplete"] == 1
    assert report["by_arm"]["L4"]["no-response"] == 1


def test_limit_issues_only_part_of_the_schedule(collect, tmp_path):
    out = tmp_path / "study"
    rows = [case(f"c{i}") for i in range(5)]
    collect.prepare(out, write_cases(tmp_path, rows), "m", worker(tmp_path, ANSWER_V7), 3, 30)

    assert collect.run(out, limit=2) == {"attempted": 2}
    assert collect.score(out)["collection"]["never_issued"] == 3


def test_bad_worker_output_and_timeouts_are_recorded_not_retried(collect, tmp_path):
    out = tmp_path / "study"
    one = write_cases(tmp_path, [case("c1")])
    collect.prepare(out, one, "m", worker(tmp_path, 'print("no json")'), 3, 30)
    collect.run(out)
    assert json.loads((out / "receipts" / "c1.json").read_text())["answer"] is None

    slow = tmp_path / "slow"
    script = tmp_path / "sleep.py"
    script.write_text("import time\ntime.sleep(5)\n")
    collect.prepare(slow, one, "m", [sys.executable, str(script)], 3, 1)
    collect.run(slow)
    receipt = json.loads((slow / "receipts" / "c1.json").read_text())
    assert receipt["timed_out"] is True and receipt["answer"] is None


def test_drift_after_prepare_stops_collection_and_scoring(collect, tmp_path):
    out = tmp_path / "study"
    one = write_cases(tmp_path, [case("c1")])
    collect.prepare(out, one, "m", worker(tmp_path, ANSWER_V7), 3, 30)
    with (out / "cases.jsonl").open("a") as stream:
        stream.write(json.dumps(case("c-added")) + "\n")

    with pytest.raises(SystemExit, match="cases.jsonl"):
        collect.run(out)
    with pytest.raises(SystemExit):
        collect.score(out)
