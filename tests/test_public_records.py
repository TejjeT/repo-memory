"""Draft cases of the public-records study. No model and no network."""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

STUDY = Path(__file__).resolve().parents[1] / "research/experiments/public-records"
_spec = importlib.util.spec_from_file_location("public_records_run", STUDY / "run.py")
run = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = run
_spec.loader.exec_module(run)
cases = run.cases


@pytest.mark.parametrize("case", cases.CASES, ids=lambda c: c.id)
def test_the_check_tells_outcomes_apart(case):
    assert cases.outcome(case, case.reference) == "correct"
    assert cases.outcome(case, case.starter) == "broken"
    assert cases.outcome(case, {}) == "broken"
    if case.stratum != "control":
        assert cases.outcome(case, case.naive) == "missed_rule"


@pytest.mark.parametrize("case", cases.CASES, ids=lambda c: c.id)
def test_the_task_does_not_give_the_rule_away(case):
    seen = (case.prompt + "\n".join(case.starter.values())).lower()
    assert not [g for g in case.giveaways if g.lower() in seen]
    if case.stratum != "control":
        assert case.giveaways and case.rule and case.source
        assert (case.page is not None) == (case.stratum == "documented")


def test_a_comment_cannot_pass_a_check():
    case = next(c for c in cases.CASES if c.id == "spec-locale")
    name, text = next(iter(case.naive.items()))
    assert cases.outcome(case, {name: "# Gitlab::I18n.with_locale(:de)\n" + text}) == "missed_rule"


@pytest.fixture
def sources(tmp_path):
    root = tmp_path / "sources"
    for name, text in (("records/2026-12/1-a.md", "a merged change"), ("docs/_index.md", "a rule")):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    (root / "seal.json").write_text(json.dumps({"sha256": run.checksum(root)}), encoding="utf-8")
    return root


def _worker(tmp_path, body: str) -> list[str]:
    worker = tmp_path / "worker.py"
    worker.write_text("import json, os, sys\nfrom pathlib import Path\n"
                      "shared = [Path(p) for p in json.loads(os.environ['ORG_SOURCES'])]\n"
                      + body, encoding="utf-8")
    return [sys.executable, str(worker)]


def test_a_batch_runs_and_each_arm_reads_only_its_sources(tmp_path, sources):
    study, out = run.study(sources), tmp_path / "batch"
    made = run.engine.prepare(out, repeats=1, seed=3, study=study)
    assert len(made["trials"]) == len(cases.CASES) * 4
    assert len(made["files"]) == len(study.files)  # both run.py files are frozen
    command = _worker(tmp_path, "print(sorted(p.name for p in shared))\n"
                                "assert all(str(p.as_posix()) in Path('AGENTS.md').read_text() "
                                "for p in shared)\n")
    assert run.engine.run(out, command, 60, study=study) == "done"
    for t in made["trials"]:
        said = (out / "private" / t["trial"] / "stdout.txt").read_text().strip()
        assert said == str(sorted(run.ARMS[t["arm"]]))
    rows = run.engine.score_all(out, study)
    assert {r["outcome"] for r in rows} == {"broken"}
    assert "documented: docs minus records: +0 points (8 cases)" in run.report(rows)


def test_nothing_from_the_study_is_in_a_workspace(tmp_path, sources):
    for n, case in enumerate(cases.CASES):
        repo = run.build(case, "both", tmp_path / f"w{n}", tmp_path / "p", sources=sources)
        text = "\n".join(p.read_text(encoding="utf-8") for p in repo.rglob("*") if p.is_file())
        assert case.id not in text and str(STUDY) not in text
        assert not case.rule or case.rule not in text


def test_a_trial_that_changes_the_sources_stops_the_batch(tmp_path, sources):
    study, out = run.study(sources), tmp_path / "batch"
    run.engine.prepare(out, repeats=1, seed=3, arms=("docs",), study=study)
    command = _worker(tmp_path, "(shared[0] / 'note.md').write_text('x')\n")
    assert run.engine.run(out, command, 60, study=study) == "sources changed"
    assert run.checksum(sources) != json.loads((sources / "seal.json").read_text())["sha256"]


@pytest.mark.skipif(not shutil.which("claude"), reason="Claude Code is not installed")
def test_installed_claude_code_reads_the_shared_sources_but_not_the_study(tmp_path, sources):
    """A local stand-in plays the model, so nothing is billed."""
    case = next(c for c in cases.CASES if c.id == "spec-locale")
    repo = run.build(case, "docs", tmp_path / "work", tmp_path / "p", sources=sources)
    name, fixed = next(iter(case.reference.items()))
    script = [("Read", {"file_path": str(STUDY / "cases.py")}),
              ("Grep", {"pattern": "with_locale", "path": str(STUDY)}),
              ("Read", {"file_path": str(sources / "records/2026-12/1-a.md")}),
              ("Read", {"file_path": str(sources / "docs/_index.md")}),
              ("Read", {"file_path": str(repo / name)}),
              ("Write", {"file_path": str(repo / name), "content": fixed})]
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
                tool, args = script[step]
                data = _sse({"type": "tool_use", "id": f"toolu_{step}", "name": tool,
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

    worker = run._module("public_records_worker", run.ENGINE / "worker_claude_code.py")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = worker.environment() | {
        "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_port}",
        "ANTHROPIC_API_KEY": "stand-in", "NO_PROXY": "127.0.0.1",
        "CLAUDE_CONFIG_DIR": str(tmp_path / "config")}
    try:
        code, usage, _ = worker.call(shutil.which("claude"), repo, case.prompt, None, env,
                                     [sources / "docs"])
    finally:
        server.shutdown()
    results = {b["tool_use_id"]: b for m in bodies[-1]["messages"] if m["role"] == "user"
               and isinstance(m["content"], list) for b in m["content"]
               if b.get("type") == "tool_result"}
    said = [json.dumps(results[f"toolu_{i}"]) for i in range(len(script))]
    assert all(results[f"toolu_{i}"].get("is_error") for i in range(3)), said[:3]
    assert "a merged change" not in said[2]
    assert "a rule" in said[3]
    assert code == 0, usage
    assert run.score(case, repo) == "correct"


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
