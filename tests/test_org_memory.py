"""The org-memory study's cases, workspaces, scoring and analysis. No model is called."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

STUDY = Path(__file__).resolve().parents[1] / "research/experiments/org-memory"
_NAMES = ("org", "cases", "workspace", "score", "run", "analyze", "memory_server")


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
    for case in study.cases.CASES:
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
    for case in study.cases.CASES:
        if case.kind == "control":
            assert case.decision is None
            continue
        assert "naive" in case.solutions
        assert ("wrong_rule" in case.solutions) == (case.kind in ("change", "exception"))


def test_answer_is_missing_from_code_and_present_in_records(study, tmp_path):
    decisions = {d.id: d for d in study.org.DECISIONS}
    for case in study.cases.CASES:
        study.workspace.build(case, "code", tmp_path / case.id, tmp_path / "p")
        seen = (_text(tmp_path / case.id) + case.prompt).lower()
        assert not [n for n in case.needles if n.lower() in seen], case.id
        if case.decision:
            available = {r.id for r in study.org.records_as_of(case.as_of)}
            assert set(decisions[case.decision].sources) <= available


def test_curated_layers_only_hold_decisions_backed_by_earlier_records(study):
    records = {r.id: r for r in study.org.AUTHORED_RECORDS}
    for d in study.org.DECISIONS:
        assert d.sources
        assert all(records[s].date <= d.decided for s in d.sources), d.id


def test_nothing_from_the_study_leaks_into_a_workspace(study, tmp_path):
    for arm in study.workspace.ARMS:
        for n, case in enumerate(study.cases.CASES):
            dest = tmp_path / arm / f"w{n}"
            study.workspace.build(case, arm, dest, tmp_path / arm / f"p{n}")
            text = _text(dest)
            assert case.check not in text
            assert case.id not in text
            assert "wrong_rule" not in text


def test_records_after_the_task_date_are_hidden(study):
    before = study.org.day("2026-05-01")
    ids = {r.id for r in study.org.records_as_of(before)}
    assert "ADR-012" in ids and "INC-241" not in ids


def _memory(study, case, tmp_path, lag_days=0):
    study.workspace.build(case, "repo-memory", tmp_path / "w", tmp_path / "p", lag_days=lag_days)
    found = study.memory_server.search(tmp_path / "p/assertions.json", case.prompt, case.repository)
    return {a["id"] for a in found["assertions"]}


@pytest.mark.parametrize("case_id", [
    "find-amount", "find-mask", "change-capture", "change-signature", "change-fee",
    "exception-timestamp", "exception-email", "reuse-courier", "reuse-meridian"])
def test_both_curated_arms_deliver_the_rule_in_force(study, tmp_path, case_id):
    case = study.cases.BY_ID[case_id]
    decisions = {d.id: d for d in study.org.DECISIONS}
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


def test_memory_server_answers_over_stdio(study, tmp_path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    case = study.cases.BY_ID["change-fee"]
    repo = study.workspace.build(case, "repo-memory", tmp_path / "w", tmp_path / "p")
    config = json.loads((repo / ".mcp.json").read_text())["mcpServers"]["company-memory"]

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
        "import sys\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {str(STUDY)!r})\n"
        "from cases import CASES\n"
        "prompt = sys.stdin.read()\n"
        "case = next(c for c in CASES if c.prompt == prompt)\n"
        "curated = Path('.mcp.json').exists() or Path('../context').exists()\n"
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
