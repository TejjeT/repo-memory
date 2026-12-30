"""Collector for the #43 distractor experiment, exercised with synthetic workers only.

No model is called. The workers here are test doubles; nothing they produce
is trial evidence.
"""

import importlib.util
import json
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1] / "research/experiments/distractor"
ADAPTER = HERE / "adapter_claude_code.py"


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


SETTINGS = {"effort": "medium", "max_tokens": 2048}
ANSWER_V7 = 'print(json.dumps({"answer": "v7", "model": "m", "usage": None}))'


def test_prepare_freezes_inputs_and_refuses_reuse(collect, tmp_path):
    rows = [case(f"c{i}") for i in range(6)]
    out = tmp_path / "study"
    cases_path = write_cases(tmp_path, rows)
    manifest = collect.prepare(out, cases_path, "m", worker(tmp_path, ANSWER_V7), 1, 30, SETTINGS)

    schedule = json.loads((out / "schedule.json").read_text())
    assert sorted(schedule) == sorted(r["case_id"] for r in rows)
    assert set(manifest["frozen"]) == {"cases.jsonl", "prompts.jsonl", "schedule.json"}
    assert "policy.py" in manifest["code"]
    with pytest.raises(SystemExit):
        collect.prepare(out, cases_path, "m", worker(tmp_path, ANSWER_V7), 1, 30, SETTINGS)


def test_relative_worker_command_is_refused(collect, tmp_path):
    with pytest.raises(SystemExit):
        cases_path = write_cases(tmp_path, [case("c1")])
        collect.prepare(tmp_path / "s", cases_path, "m", ["python"], 1, 30, SETTINGS)


def test_run_and_score_end_to_end(collect, tmp_path):
    rows = [case("c1"), case("c2", expected="v9"), case("c3", arm="RM")]
    out = tmp_path / "study"
    command = worker(tmp_path, ANSWER_V7)
    collect.prepare(out, write_cases(tmp_path, rows), "m", command, 3, 30, SETTINGS)

    assert collect.run(out) == {"attempted": 3}
    receipt = json.loads((out / "receipts" / "c1.json").read_text())
    assert receipt["answer"] == "v7" and receipt["model_reported"] == "m"
    report = collect.score(out)
    assert report["by_arm"]["L4"]["correct"] == 1
    assert report["by_arm"]["L4"]["other"] == 1  # c2 expected v9, worker said v7
    assert report["by_arm"]["RM"]["correct"] == 1
    assert report["collection"]["incomplete"] == 0


def test_cases_are_never_rerun_and_incomplete_counts_as_no_response(collect, tmp_path):
    rows = [case("c1"), case("c2")]
    out = tmp_path / "study"
    command = worker(tmp_path, ANSWER_V7)
    collect.prepare(out, write_cases(tmp_path, rows), "m", command, 3, 30, SETTINGS)
    (out / "started" / "c2").write_text("crashed before the receipt\n")

    assert collect.run(out) == {"attempted": 1}
    assert collect.run(out) == {"attempted": 0}
    report = collect.score(out)
    assert report["collection"]["incomplete"] == 1
    assert report["by_arm"]["L4"]["no-response"] == 1


def test_limit_issues_only_part_of_the_schedule(collect, tmp_path):
    out = tmp_path / "study"
    rows = [case(f"c{i}") for i in range(5)]
    command = worker(tmp_path, ANSWER_V7)
    collect.prepare(out, write_cases(tmp_path, rows), "m", command, 3, 30, SETTINGS)

    assert collect.run(out, limit=2) == {"attempted": 2}
    assert collect.score(out)["collection"]["never_issued"] == 3


def test_bad_worker_output_and_timeouts_are_recorded_not_retried(collect, tmp_path):
    out = tmp_path / "study"
    one = write_cases(tmp_path, [case("c1")])
    collect.prepare(out, one, "m", worker(tmp_path, 'print("no json")'), 3, 30, SETTINGS)
    collect.run(out)
    assert json.loads((out / "receipts" / "c1.json").read_text())["answer"] is None

    slow = tmp_path / "slow"
    script = tmp_path / "sleep.py"
    script.write_text("import time\ntime.sleep(5)\n")
    collect.prepare(slow, one, "m", [sys.executable, str(script)], 3, 1, SETTINGS)
    collect.run(slow)
    receipt = json.loads((slow / "receipts" / "c1.json").read_text())
    assert receipt["timed_out"] is True and receipt["answer"] is None


def test_drift_after_prepare_stops_collection_and_scoring(collect, tmp_path):
    out = tmp_path / "study"
    one = write_cases(tmp_path, [case("c1")])
    collect.prepare(out, one, "m", worker(tmp_path, ANSWER_V7), 3, 30, SETTINGS)
    with (out / "cases.jsonl").open("a") as stream:
        stream.write(json.dumps(case("c-added")) + "\n")

    with pytest.raises(SystemExit, match="cases.jsonl"):
        collect.run(out)
    with pytest.raises(SystemExit):
        collect.score(out)


def test_adapter_is_frozen_and_given_the_declared_model_and_settings(collect, tmp_path):
    out = tmp_path / "study"
    echo = worker(tmp_path, 'print(json.dumps({"answer": "v7", "echo": request}))')
    cases_path = write_cases(tmp_path, [case("c1"), case("c2")])
    manifest = collect.prepare(out, cases_path, "m", echo, 1, 30, SETTINGS)
    assert manifest["settings"] == SETTINGS
    assert set(manifest["worker_files"]) == set(echo)

    collect.run(out, limit=1)
    (receipt,) = (json.loads(p.read_text()) for p in (out / "receipts").iterdir())
    sent = json.loads(receipt["stdout"])["echo"]
    assert (sent["model"], sent["settings"]) == ("m", SETTINGS)

    Path(echo[1]).write_text("print('changed')\n")
    with pytest.raises(SystemExit, match="worker file changed"):
        collect.run(out)
    assert len(list((out / "started").iterdir())) == 1


def test_adapter_changed_during_a_run_stops_before_the_next_case(collect, tmp_path):
    out = tmp_path / "study"
    body = f"{ANSWER_V7}\nopen(__file__, 'a').write('# edited')"
    cases_path = write_cases(tmp_path, [case("c1"), case("c2")])
    collect.prepare(out, cases_path, "m", worker(tmp_path, body), 1, 30, SETTINGS)
    with pytest.raises(SystemExit, match="worker file changed"):
        collect.run(out)
    assert len(list((out / "started").iterdir())) == 1


def test_unhashable_or_missing_workers_are_refused(collect, tmp_path):
    cases_path = write_cases(tmp_path, [case("c1")])
    missing = str(tmp_path / "missing.py")
    for command in ([sys.executable, "-m", "adapter"], [sys.executable, missing]):
        with pytest.raises(SystemExit):
            collect.prepare(tmp_path / "s", cases_path, "m", command, 1, 30, SETTINGS)


def gate_study(collect, tmp_path, replies, arms=("L4", "RM")):
    """Two arms of 20 typed and 8 control items; ``replies`` overrides by case id."""

    rows = []
    for arm in arms:
        for i in range(28):
            row = case(f"{arm}-{i}", arm=arm)
            rows.append({**row, "case_type": "control" if i >= 20 else "exception-active"})
    good = {"answer": "v7", "model": "m", "stop_reason": "end_turn"}
    table = {r["case_id"]: {**good, **replies.get(r["case_id"], {})} for r in rows}
    path = tmp_path / "replies.json"
    path.write_text(json.dumps(table))
    body = f"print(json.dumps(json.load(open({str(path)!r}))[request['case_id']]))"
    out = tmp_path / "study"
    command = worker(tmp_path, body)
    collect.prepare(out, write_cases(tmp_path, rows), "m", command, 1, 30, SETTINGS)
    collect.run(out)
    return collect.gate(out)


def failed(report):
    return {name for name, check in report["checks"].items() if not check["pass"]}


def test_gate_passes_a_clean_pilot_with_tolerated_errors(collect, tmp_path):
    report = gate_study(
        collect,
        tmp_path,
        {
            "L4-0": {"answer": "**v7**"},  # one malformed row of 28 is within 5%
            "L4-1": {"answer": "v3"},  # wrong but well formed
            "L4-20": {"answer": "v3"},  # one control error more than RM
            "RM-0": {"answer": None, "stop_reason": "max_tokens"},  # one harness failure
        },
    )
    assert report["pass"], report


def test_gate_counts_answers_the_scorer_cannot_credit(collect, tmp_path):
    replies = {"L4-0": {"answer": "The answer is v7"}, "L4-1": {"answer": "**v7**"}}
    assert failed(gate_study(collect, tmp_path, replies)) == {"format"}


def test_gate_fails_on_controls_harness_and_model(collect, tmp_path):
    report = gate_study(
        collect,
        tmp_path,
        {
            "L4-20": {"answer": "v3"},
            "L4-21": {"answer": "v3"},
            "RM-0": {"answer": None, "error": "HTTP 529", "model": None},
            "RM-1": {"answer": None, "stop_reason": "max_tokens"},
            "RM-2": {"model": "another-model"},
        },
    )
    assert failed(report) == {"controls", "harness", "model"}


def test_gate_fails_an_unfinished_pilot(collect, tmp_path):
    out = tmp_path / "study"
    rows = [{**case(f"c{i}"), "case_type": "control"} for i in range(3)]
    command = worker(tmp_path, ANSWER_V7)
    collect.prepare(out, write_cases(tmp_path, rows), "m", command, 1, 30, SETTINGS)
    collect.run(out, limit=2)
    assert failed(collect.gate(out)) == {"complete"}


def test_dated_snapshots_match_the_declared_model(collect):
    assert collect.same_model("claude-x-1", "claude-x-1-20261201")
    assert not collect.same_model("claude-x-1", "claude-x-1-5")
    assert not collect.same_model("claude-x-1", None)


def test_run_stops_after_two_failed_calls_and_can_continue(collect, tmp_path):
    out = tmp_path / "study"
    flag = tmp_path / "limit"
    flag.write_text("")
    body = (
        "import os\n"
        f"failed = os.path.exists({str(flag)!r})\n"
        "reply = {'answer': None, 'error': 'usage limit'} if failed else {'answer': 'v7'}\n"
        "print(json.dumps(reply))"
    )
    cases_path = write_cases(tmp_path, [case(f"c{i}") for i in range(5)])
    collect.prepare(out, cases_path, "m", worker(tmp_path, body), 1, 30, SETTINGS)
    assert collect.run(out) == {"attempted": 2, "stopped": "usage limit"}
    flag.unlink()
    assert collect.run(out) == {"attempted": 3}


@pytest.fixture(scope="module")
def adapter():
    spec = importlib.util.spec_from_file_location("claude_adapter", ADAPTER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stream(*, text="v7", stop_reason="end_turn", turns=1, tools=(), **final):
    message = {
        "model": "claude-sonnet-5-6",
        "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}],
    }
    result = {
        "type": "result",
        "terminal_reason": "budget_exhausted",
        "stop_reason": stop_reason,
        "num_turns": turns,
        "total_cost_usd": 0.001,
        "modelUsage": {"claude-sonnet-5-6": {"outputTokens": 5}},
        **final,
    }
    init = {"type": "system", "subtype": "init", "tools": list(tools), "claude_code_version": "1"}
    events = [init, {"type": "assistant", "message": message}, result]
    return "\n".join(json.dumps(event) for event in events)


def test_adapter_reads_only_a_finished_single_answer(adapter):
    assert adapter.interpret(stream())["answer"] == "v7"
    for stop_reason in ("max_tokens", "refusal"):
        cut = adapter.interpret(stream(stop_reason=stop_reason))
        assert (cut["answer"], cut["error"], cut["stop_reason"]) == (None, None, stop_reason)
    for bad in (
        stream(turns=2),
        stream(tools=["Bash"]),
        stream(terminal_reason="api_error", result="API Error: 529"),
        "",
    ):
        reply = adapter.interpret(bad)
        assert reply["answer"] is None and reply["error"]


def test_adapter_drops_variables_that_could_redirect_the_run(adapter, monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_EFFORT_LEVEL"):
        monkeypatch.setenv(name, "elsewhere")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "kept")
    env = adapter.environment(2048)
    assert "elsewhere" not in env.values()
    assert env["CLAUDE_CONFIG_DIR"] == "kept"
    assert env["CLAUDE_CODE_MAX_RETRIES"] == "0"
    assert env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] == "2048"


@pytest.fixture
def fake_api():
    """A local stand-in for the Claude API. No request leaves the machine."""

    state = {"requests": [], "stop_reason": "end_turn"}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            state["requests"].append(body)
            if state["stop_reason"] is None:
                error = {"type": "error", "error": {"type": "overloaded_error", "message": "x"}}
                return self.reply(529, "application/json", json.dumps(error))
            start = {
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "model": body["model"],
                "content": [],
                "stop_reason": None,
                "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 1},
            }
            delta = {"stop_reason": state["stop_reason"], "stop_sequence": None}
            events = [
                {"type": "message_start", "message": start},
                {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {"type": "text", "text": ""},
                },
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {"type": "text_delta", "text": "v7"},
                },
                {"type": "content_block_stop", "index": 0},
                {"type": "message_delta", "delta": delta, "usage": {"output_tokens": 5}},
                {"type": "message_stop"},
            ]
            text = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)
            return self.reply(200, "text/event-stream", text)

        def reply(self, status, kind, text):
            self.send_response(status)
            self.send_header("content-type", kind)
            self.send_header("content-length", str(len(text)))
            self.end_headers()
            self.wfile.write(text.encode())

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{server.server_port}"
    yield state
    server.shutdown()
    server.server_close()


@pytest.mark.skipif(shutil.which("claude") is None, reason="Claude Code is not installed")
def test_installed_claude_code_sends_exactly_one_plain_request(adapter, fake_api, tmp_path):
    """Run this before a pilot: it checks the installed version without a model call."""

    env = adapter.environment(2048) | {
        "ANTHROPIC_BASE_URL": fake_api["url"],
        "ANTHROPIC_API_KEY": "test-only-credential",
        "CLAUDE_CONFIG_DIR": str(tmp_path / "config"),
        "NO_PROXY": "127.0.0.1",
    }
    request = {
        "prompt": "Which value?",
        "model": "claude-sonnet-5-6",
        "settings": SETTINGS,
        "timeout_seconds": 70,
    }
    for stop_reason, answer in (("end_turn", "v7"), ("max_tokens", None), ("refusal", None)):
        fake_api["stop_reason"] = stop_reason
        fake_api["requests"].clear()
        reply = adapter.call(request, shutil.which("claude"), env)
        assert (reply["answer"], reply["stop_reason"]) == (answer, stop_reason), reply
        (sent,) = fake_api["requests"]
        assert reply["usage"]["claude-sonnet-5-6"]["outputTokens"] == 5
        assert sent["model"] == "claude-sonnet-5-6"
        assert sent["max_tokens"] == 2048
        assert sent["output_config"] == {"effort": "medium"}
        assert not sent.get("tools")
        (user,) = [m["content"] for m in sent["messages"] if m["role"] == "user"]
        assert user == "Which value?" or [block["text"] for block in user] == ["Which value?"]
        # The context Claude Code adds by itself must stay small and known.
        added = json.dumps([sent["system"], [m for m in sent["messages"] if m["role"] != "user"]])
        assert "# Environment" in added and len(added) < 3000

    fake_api["stop_reason"] = None
    fake_api["requests"].clear()
    reply = adapter.call(request, shutil.which("claude"), env)
    assert reply["answer"] is None and "529" in reply["error"]
    assert len(fake_api["requests"]) == 1
