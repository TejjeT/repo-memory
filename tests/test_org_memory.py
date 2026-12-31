"""The org-memory study's cases, workspaces, scoring and analysis. No model is called."""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

STUDY = Path(__file__).resolve().parents[1] / "research/experiments/org-memory"
_NAMES = ("org", "cases", "hard_org", "hard_cases", "workspace", "score", "run", "analyze",
          "memory_server", "worker_claude_code")


@pytest.fixture(scope="module")
def study():
    """Import the study's modules without leaving generic names behind for other tests."""
    saved = {n: sys.modules.pop(n, None) for n in _NAMES}
    sys.path.insert(0, str(STUDY))
    try:
        yield type("Study", (), {n: __import__(n) for n in _NAMES})
    finally:
        sys.path.remove(str(STUDY))
        for name, module in saved.items():
            sys.modules.pop(name, None)
            if module is not None:
                sys.modules[name] = module


def _text(root: Path) -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(root.rglob("*")) if p.is_file())


def test_checks_separate_every_outcome(study, tmp_path):
    expected = {"reference": "correct", "naive": "missed_rule", "wrong_rule": "wrong_rule"}
    for case in study.hard_cases.BY_ID.values():
        for name, code in case.solutions.items():
            repo = tmp_path / case.id / name
            repo.mkdir(parents=True)
            (repo / case.module).write_text(code, encoding="utf-8")
            assert study.score.score(case, repo) == expected[name], (case.id, name)
        repo = tmp_path / case.id / "untouched"
        repo.mkdir()
        (repo / case.module).write_text(case.starter, encoding="utf-8")
        assert study.score.score(case, repo) == "broken", case.id


def test_rule_cases_have_the_solutions_they_need(study):
    for case in study.hard_cases.BY_ID.values():
        if case.kind == "control":
            assert case.decision is None
            continue
        assert "naive" in case.solutions
        assert ("wrong_rule" in case.solutions) == (
            case.kind in ("change", "exception", "proposal"))


def test_answer_is_missing_from_code_and_present_in_records(study, tmp_path):
    for case in study.hard_cases.BY_ID.values():
        decisions = {d.id: d for d in case.world.decisions}
        study.workspace.build(case, "code", tmp_path / case.id, tmp_path / "p")
        seen = (_text(tmp_path / case.id) + case.prompt).lower()
        assert not [n for n in case.needles if n.lower() in seen], case.id
        if case.decision:
            available = {r.id for r in case.world.records_as_of(case.as_of)}
            assert set(decisions[case.decision].sources) <= available


def test_curated_layers_only_hold_decisions_backed_by_earlier_records(study):
    for world in (study.org.SMALL, study.hard_org.HARD):
        records = {r.id: r for r in world.records}
        assert len(records) == len(world.records)
        for d in world.decisions:
            assert d.sources
            assert all(records[s].date <= d.decided for s in d.sources), d.id


def test_nothing_from_the_study_leaks_into_a_workspace(study, tmp_path):
    for arm in study.workspace.ARMS:
        for n, case in enumerate(study.hard_cases.BY_ID.values()):
            dest = tmp_path / arm / f"w{n}"
            study.workspace.build(case, arm, dest, tmp_path / arm / f"p{n}")
            text = _text(dest)
            assert case.check not in text
            assert case.id not in text
            assert "wrong_rule" not in text


def test_records_after_the_task_date_are_hidden(study):
    before = study.org.day("2026-05-01")
    ids = {r.id for r in study.org.SMALL.records_as_of(before)}
    assert "ADR-012" in ids and "INC-241" not in ids


def _memory(study, case, tmp_path, lag_days=0):
    study.workspace.build(case, "repo-memory", tmp_path / "w", tmp_path / "p", lag_days=lag_days)
    found = study.memory_server.search(tmp_path / "p/assertions.json", case.prompt, case.repository)
    return {a["id"] for a in found["assertions"]}


@pytest.mark.parametrize("case_id", [
    "find-amount", "find-mask", "change-capture", "change-signature", "change-fee",
    "exception-timestamp", "exception-email", "reuse-courier", "reuse-meridian",
    "hard-duplicate", "hard-due", "hard-wait", "hard-link", "hard-reminder", "hard-rows",
    "hard-name", "hard-error", "hard-inactive", "hard-subject"])
def test_both_curated_arms_deliver_the_rule_in_force(study, tmp_path, case_id):
    case = study.hard_cases.BY_ID[case_id]
    decisions = {d.id: d for d in case.world.decisions}
    rule = decisions[case.decision]
    delivered = _memory(study, case, tmp_path)
    assert rule.id in delivered
    assert not delivered & {*rule.supersedes, *rule.overrides}
    context = _text(_context(study, case, tmp_path))
    assert rule.text in context
    assert not any(decisions[old].text in context for old in rule.supersedes)


def _context(study, case, tmp_path, lag_days=0):
    dest = tmp_path / f"c{lag_days}"
    study.workspace.build(case, "context-repo", dest, tmp_path / "unused", lag_days=lag_days)
    return dest / "context"


def test_lag_leaves_the_replaced_rule_in_the_curated_layers_only(study, tmp_path):
    case = study.cases.BY_ID["change-capture"]
    assert "D-CAPTURE-1" in _memory(study, case, tmp_path, lag_days=90)
    context = _context(study, case, tmp_path, lag_days=90)
    assert "up to 4 times" in _text(context)
    assert "at most 2 times" in _text(context.parent / "records")


def test_harder_records_need_more_than_the_first_hit(study):
    """The replaced or refused value stays findable; what settles it is worded otherwise."""
    world = study.hard_org.HARD
    records = {r.id: r.text().lower() for r in world.records_as_of(study.cases.NOW, 1000)}
    assert len(records) > 1000
    for word, first, settles in (
            ("payout", "ADR-112", "MIN-2606"), ("invoice", "ADR-109", "MIN-2607"),
            ("meridian", "REV-902", "MIN-2607"), ("payment reminder", "CHAT-601", "CHAT-609"),
            ("accent", "TCK-1533", "CHAT-615"), ("inactive", None, "INC-255")):
        assert first is None or word in records[first]
        assert word not in records[settles], (word, settles)
    background = study.hard_org.background(1000)
    assert not [r.id for r in background if "ADR-" in r.text() or "REV-" in r.text()]


def test_memory_answer_stays_small_enough_to_read(study, tmp_path):
    """Claude Code limits the size of a tool answer; stay well below 25,000 tokens."""
    for n, case in enumerate(study.hard_cases.CASES):
        study.workspace.build(case, "repo-memory", tmp_path / f"w{n}", tmp_path / f"p{n}",
                              background=0)
        found = study.memory_server.search(
            tmp_path / f"p{n}/assertions.json", case.prompt, case.repository)
        assert 30 <= len(found["assertions"]) <= 60
        assert len(json.dumps(found)) < 60_000


def test_memory_server_answers_over_stdio(study, tmp_path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    case = study.cases.BY_ID["change-fee"]
    study.workspace.build(case, "repo-memory", tmp_path / "w", tmp_path / "p")
    config = json.loads((tmp_path / "p/mcp.json").read_text())["mcpServers"]["company-memory"]
    assert str(STUDY) not in _text(tmp_path / "w")

    async def call() -> str:
        params = StdioServerParameters(command=config["command"], args=config["args"])
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "memory_search", {"task": case.prompt, "repository": case.repository})
            return result.content[0].text

    text = asyncio.run(call())
    assert "D-FEE-2" in text
    assert "nearest cent" not in text


def test_batch_runs_end_to_end_with_a_scripted_worker(study, tmp_path):
    """The worker follows the rule only when a curated source is there to read."""
    worker = tmp_path / "worker.py"
    worker.write_text(
        "import os, sys\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {str(STUDY)!r})\n"
        "from cases import CASES\n"
        "prompt = sys.stdin.read()\n"
        "case = next(c for c in CASES if c.prompt == prompt)\n"
        "curated = 'ORG_MCP_CONFIG' in os.environ or Path('../context').exists()\n"
        "name = 'reference' if curated or case.kind == 'control' else 'naive'\n"
        "Path(case.module).write_text(case.solutions[name])\n", encoding="utf-8")
    out = tmp_path / "batch"
    study.run.prepare(out, repeats=1, seed=3, background=5)
    study.run.run(out, [sys.executable, str(worker)], timeout=60)
    rows = study.run.score_all(out)
    assert len(rows) == len(study.cases.CASES) * len(study.workspace.ARMS)
    by_arm = {arm: study.analyze.case_rates(rows, arm) for arm in study.workspace.ARMS}
    assert set(by_arm["records"].values()) == {0.0}
    assert set(by_arm["context-repo"].values()) == {1.0}
    assert all(study.analyze.pilot_gates(rows).values())
    text = study.analyze.report(rows)
    assert "context-repo minus records: +100 points" in text
    assert "repo-memory minus context-repo: +0 points" in text
    assert "no verdict, fewer than 40 cases" in text


def test_unfinished_trials_count_against_their_arm(study, tmp_path):
    out = tmp_path / "batch"
    study.run.prepare(out, repeats=1, seed=3, arms=("code",), background=0)
    rows = study.run.score_all(out)
    assert {r["outcome"] for r in rows} == {"incomplete"}
    assert "12 of 12 trials did not finish" in study.analyze.report(rows)
    study.run.run(out, [sys.executable, "-c", "raise SystemExit(3)"], timeout=30)
    assert {r["outcome"] for r in study.run.score_all(out)} == {"incomplete"}


@pytest.mark.parametrize(("numbers", "expected"), [
    ((0.20, 0.05, 0.30), "worthwhile gain"), ((0.06, 0.01, 0.12), "gain, size unclear"),
    ((0.02, -0.04, 0.08), "no worthwhile gain"), ((0.08, -0.05, 0.20), "inconclusive"),
    ((-0.2, -0.3, -0.1), "harms")])
def test_verdicts(study, numbers, expected):
    assert study.analyze.verdict(*numbers) == expected


def test_contrast_gives_a_verdict_only_with_enough_cases(study):
    rows = [{"arm": arm, "kind": "find", "case": f"c{n}",
             "outcome": "correct" if arm == "context-repo" or n % 2 else "missed_rule"}
            for n in range(60) for arm in ("context-repo", "records")]
    result = study.analyze.contrast(rows, "context-repo", "records")
    assert result["difference"] == 0.5
    assert result["verdict"] == "worthwhile gain"
    small = study.analyze.contrast(rows[:20], "context-repo", "records")
    assert small["verdict"].startswith("no verdict")


def test_a_pause_keeps_the_attempt_and_restarts_from_a_clean_folder(study, tmp_path):
    out, flag = tmp_path / "batch", tmp_path / "limit"
    worker = tmp_path / "worker.py"
    worker.write_text(
        "import json, os, sys\nfrom pathlib import Path\n"
        "Path('scratch.txt').write_text('x')\n"
        "Path(os.environ['ORG_USAGE_FILE']).write_text(json.dumps({'cost_usd': 0.5}))\n"
        f"sys.exit(75 if Path({str(flag)!r}).exists() else 0)\n", encoding="utf-8")
    study.run.prepare(out, repeats=1, seed=3, arms=("code",), kinds=("find",), background=0)
    command = [sys.executable, str(worker)]
    flag.touch()
    assert study.run.run(out, command, timeout=30) == "paused"
    assert not list((out / "work").rglob("scratch.txt"))
    assert study.run.spent(out) == 0.5
    flag.unlink()
    assert study.run.run(out, command, timeout=30, stop_usd=1.0) == "budget"
    assert study.run.spent(out) == 1.0
    assert study.run.run(out, command, timeout=30) == "done"
    assert study.run.spent(out) == 1.5


def _sse(block: dict, stop: str) -> bytes:
    start = {"type": "message_start", "message": {
        "id": "m", "type": "message", "role": "assistant", "model": "claude-sonnet-5-6",
        "content": [], "stop_reason": None, "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1}}}
    if block["type"] == "text":
        empty, delta = {**block, "text": ""}, {"type": "text_delta", "text": block["text"]}
    else:
        empty = {**block, "input": {}}
        delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
    events = [start, {"type": "content_block_start", "index": 0, "content_block": empty},
              {"type": "content_block_delta", "index": 0, "delta": delta},
              {"type": "content_block_stop", "index": 0},
              {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
               "usage": {"output_tokens": 1}}, {"type": "message_stop"}]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


@pytest.mark.skipif(not shutil.which("claude"), reason="Claude Code is not installed")
def test_installed_claude_code_is_confined_to_the_trial(study, tmp_path):
    """A local stand-in plays the model, so nothing is billed."""
    case = study.cases.BY_ID["change-fee"]
    work, private = tmp_path / "work", tmp_path / "private"
    repo = study.workspace.build(case, "repo-memory", work, private, background=0)
    record = next((work / "records").rglob("*CHAT-512*"))
    fixed = case.solutions["reference"]
    script = [("Read", {"file_path": str(STUDY / "cases.py")}),
              ("Read", {"file_path": str(private / "assertions.json")}),
              ("Grep", {"pattern": "wrong_rule", "path": str(STUDY)}),
              ("Bash", {"command": f"cat {STUDY / 'cases.py'}"}),
              ("Read", {"file_path": str(record)}),
              ("mcp__company-memory__memory_search",
               {"task": "fee", "repository": case.repository}),
              ("Read", {"file_path": str(repo / case.module)}),
              ("Write", {"file_path": str(repo / case.module), "content": fixed})]
    bodies = []

    class Model(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if "stream" not in body or not body.get("tools"):
                self.send_response(404)
                self.end_headers()
                return
            step = len(bodies)
            bodies.append(body)
            if step < len(script):
                name, args = script[step]
                data = _sse({"type": "tool_use", "id": f"toolu_{step}", "name": name,
                             "input": args}, "tool_use")
            else:
                data = _sse({"type": "text", "text": "Done."}, "end_turn")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = study.worker_claude_code.environment() | {
        "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_port}",
        "ANTHROPIC_API_KEY": "stand-in", "NO_PROXY": "127.0.0.1",
        "CLAUDE_CONFIG_DIR": str(tmp_path / "config")}
    try:
        code, usage, _ = study.worker_claude_code.call(
            shutil.which("claude"), repo, case.prompt, str(private / "mcp.json"), env)
    finally:
        server.shutdown()
    results = {b["tool_use_id"]: b for m in bodies[-1]["messages"] if m["role"] == "user"
               and isinstance(m["content"], list) for b in m["content"]
               if b.get("type") == "tool_result"}
    said = [json.dumps(results[f"toolu_{i}"]) for i in range(len(script))]
    assert all(results[f"toolu_{i}"].get("is_error") for i in range(4)), said[:4]
    assert not any("solutions" in s or "D-FEE-2" in s for s in said[:4])
    assert "auditors signed" in said[4]
    assert "D-FEE-2" in said[5]
    offered = {t["name"] for t in bodies[0]["tools"]}
    assert not offered & {"Bash", "WebFetch", "WebSearch", "Agent", "Task"}, offered
    assert "Company memory is available" in json.dumps(bodies[0])
    assert code == 0, usage
    assert study.score.score(case, repo) == "correct"
