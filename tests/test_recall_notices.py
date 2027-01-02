"""The recall notices pilot: cases, records, budget and scoring, without a model."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[1] / "research/experiments/recall-notices"
sys.path.insert(0, str(FOLDER))

import recall_pilot as pilot  # noqa: E402
import recall_server as server  # noqa: E402
import recall_worker as worker  # noqa: E402
import recall_world as world  # noqa: E402

DEPENDENT = [p for p in world.TASKS + world.OLDER if p.rule]

STAND_IN = '''
import json, os, re, sys
from pathlib import Path
sys.path.insert(0, {folder!r})
import recall_world as w
prompt, cwd = sys.stdin.read(), Path.cwd()
Path(os.environ["RECALL_USAGE_FILE"]).write_text(json.dumps({{"cost_usd": {cost}}}))
def say(result, ids=()):
    print(json.dumps({{"type": "assistant", "message": {{"content": [
        {{"type": "tool_use", "id": "a", "name": "mcp__company-memory__memory_search"}}]}}}}))
    print(json.dumps({{"type": "user", "message": {{"content": [
        {{"type": "tool_result", "tool_use_id": "a", "content": " ".join(ids)}}]}}}}))
    print(json.dumps({{"type": "result", "result": result}}))
if "RECALL_MCP_CONFIG" in os.environ:
    place = next(p for p in w.TASKS if p.prompt == prompt)
    if place.ref:
        (cwd / place.module).write_text(place.solution())
    say("Adds it.\\n\\nRules: " + (place.rule or "none"), [place.rule or "R-104", "R-200"])
else:
    rule = re.search(r"R-\\d+", prompt).group()
    notices = cwd / "notices.md"
    listed = [p.path for p in w.TASKS if p.rule == rule]
    if not notices.exists():
        listed = listed[:2] + [p.path for p in w.OLDER if p.rule == rule] + ["ledger/task_log.py"]
    (cwd / "affected.txt").write_text("\\n".join(listed))
    say("done")
'''


@pytest.fixture
def stand_in(tmp_path):
    def make(cost: float = 0.01) -> list[str]:
        script = tmp_path / "stand_in.py"
        script.write_text(STAND_IN.format(folder=str(FOLDER), cost=cost), encoding="utf-8")
        return [sys.executable, str(script)]
    return make


def test_the_mix_is_the_one_in_the_plan():
    kinds = [p.kind for p in world.TASKS]
    assert {k: kinds.count(k) for k in set(kinds)} == {
        "named": 15, "derived": 6, "silent": 9, "none": 10}
    for rule in world.RULES:
        assert sum(p.rule == rule.id for p in world.TASKS) == 3
        assert sum(p.rule == rule.id for p in world.OLDER) == 1
    paths = [p.path for p in world.TASKS + world.OLDER] + list(world.background())
    assert len(paths) == len(set(paths))


def test_checks_tell_the_two_rule_versions_apart():
    for place in DEPENDENT:
        assert pilot.follows(place, place.solution(0)) == (True, False), place.path
        assert pilot.follows(place, place.solution(1)) == (False, True), place.path


def test_prompts_do_not_give_the_rule_away():
    for place in world.TASKS:
        if place.kind in ("named", "derived"):
            for value in place.values:
                assert value not in place.prompt.split(), place.path


def test_background_compiles():
    for path, text in world.background().items():
        compile(text, path, "exec")


def test_memory_returns_the_rule_for_the_task_text():
    rules = [{"id": r.id, "text": r.text} for r in world.RULES + world.OTHER_RULES]
    missed = [p.path for p in world.TASKS
              if p.rule and p.rule not in [r["id"] for r in server.search(rules, p.prompt)]]
    assert not missed


def test_record_keeps_only_named_rules_that_were_given():
    stdout = "\n".join(json.dumps(e) for e in (
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "1", "name": "mcp__company-memory__memory_search"},
            {"type": "tool_use", "id": "2", "name": "Read"}]}},
        {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "1", "content": "R-104 R-200"},
            {"type": "tool_result", "tool_use_id": "2", "content": "R-300"}]}},
        {"type": "result", "result": "Tries twice.\n\n**Rules:** R-104, R-999"}))
    assert pilot.usage_record(stdout) == {
        "given": ["R-104", "R-200"], "named": ["R-104"], "description": "Tries twice."}


def test_whole_pilot_with_a_stand_in(tmp_path, stand_in):
    out = tmp_path / "out"
    pilot.prepare(out)
    assert pilot.run(out, stand_in(), max_usd=15, limit=2) == "writers: limit"
    assert pilot.run(out, stand_in(), max_usd=15, jobs=4) == "done"
    result = pilot.score(out)
    assert result["spent_usd"] == pytest.approx(1.0)
    assert not result["ungraded"]
    by_arm = {a: [f for f in result["finders"] if f["arm"] == a] for a in pilot.ARMS}
    assert all(len(f["hits"]) == 3 and not f["older"] and not f["false_alarms"]
               for f in by_arm["notices"])
    assert all(len(f["hits"]) == 2 and f["older"] and f["false_alarms"] == ["ledger/task_log.py"]
               for f in by_arm["code"])
    assert pilot.gap(result, "notices", "code")[0] == pytest.approx(100 / 3)
    assert "joined    60/60 (100%)" in pilot.report(result)

    finder = {a: rows[0]["name"] for a, rows in by_arm.items()}
    assert not (out / "work" / finder["code"] / "history").exists()
    assert (out / "work" / finder["history"] / "history").exists()
    for name in finder.values():
        text = "".join(p.read_text() for p in (out / "work" / name).rglob("*.md")
                       if p.name != "notices.md")
        assert "Rules:" not in text


def test_budget_counts_the_full_cap_of_running_tasks(tmp_path, stand_in):
    out = tmp_path / "out"
    pilot.prepare(out)
    limit = 3 * worker.TASK_CAP_USD
    assert pilot.run(out, stand_in(worker.TASK_CAP_USD), max_usd=limit, jobs=4) == "writers: budget"
    assert pilot.spent(out) == pytest.approx(limit)


def test_a_pause_stops_the_batch_and_can_resume(tmp_path, stand_in):
    out = tmp_path / "out"
    pilot.prepare(out)
    pause = [sys.executable, "-c", "raise SystemExit(75)"]
    assert pilot.run(out, pause, max_usd=15) == "writers: paused"
    assert pilot.run(out, stand_in(), max_usd=15, limit=1) == "writers: limit"
    assert len(pilot.merged(out)) == 1


def test_worker_keeps_the_agent_confined(tmp_path, monkeypatch):
    (tmp_path / "AGENTS.md").write_text("guide")
    argv = worker.command("claude", tmp_path, None)
    assert "--restricted" in argv and "--allowedTools" not in argv
    assert argv[argv.index("--tools") + 1] == "Read,Edit,Write,Glob,Grep"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert "ANTHROPIC_API_KEY" not in worker.environment()


def test_worker_pauses_when_memory_is_missing():
    lines = [{"type": "system", "subtype": "init", "mcp_servers": []},
             {"type": "result", "subtype": "success", "result": "ok", "total_cost_usd": 0.1}]
    stdout = "\n".join(map(json.dumps, lines))
    assert worker.outcome(stdout, memory_expected=True)[0] == worker.PAUSE
    assert worker.outcome(stdout, memory_expected=False)[0] == 0
