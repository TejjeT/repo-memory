"""Draft cases of the public-records study. No model and no network."""

from __future__ import annotations

import importlib.util
import json
import re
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
        assert said == str(sorted(run.PILOT_1.arms[t["arm"]]))
    rows = run.engine.score_all(out, study)
    assert {r["outcome"] for r in rows} == {"broken"}
    assert "documented: docs minus records: +0 points (+0 to +0, 8 cases)" in run.report(rows)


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


# --- second pilot: more rules, and notes distilled from the same records -----

_spec = importlib.util.spec_from_file_location("public_records_distill", STUDY / "distill.py")
distill = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(distill)
SECOND = run.cases_2.CASES


@pytest.mark.parametrize("case", SECOND, ids=lambda c: c.id)
def test_the_second_checks_tell_outcomes_apart_and_give_nothing_away(case):
    assert cases.outcome(case, case.reference) == "correct"
    assert cases.outcome(case, case.starter) == cases.outcome(case, {}) == "broken"
    if case.kind != "control":
        assert cases.outcome(case, case.naive) == "missed_rule"
        assert case.giveaways and case.rule and case.source
    seen = (case.prompt + "\n".join(case.starter.values())).lower()
    assert not [g for g in case.giveaways if g.lower() in seen]


def test_the_second_pilot_has_enough_rules_for_a_verdict():
    assert len({c.id for c in SECOND}) == len(SECOND)
    assert sum(c.kind != "control" for c in SECOND) >= run.analyze.MIN_CASES


def _record(root, number, day, body):
    path = root / f"records/{day[:7]}/{number}-x.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# Change {number}\n\n!{number} | merged {day} | backend\n\n{body}\n",
                    encoding="utf-8")


FAKE_CLAUDE = """
import json, re, sys
text = sys.stdin.read()
rows = [{"change": int(n), "topic": "backend", "rule": f"Use the new call from {n}."}
        for n in re.findall(r'<change id="(\\d+)">', text)]
rows += [{"change": 999, "topic": "backend", "rule": "Not in this batch."}, {"done": True}]
print(json.dumps({"result": "\\n".join(map(json.dumps, rows)), "total_cost_usd": 0.01,
                  "modelUsage": {"m": {}}}))
"""


@pytest.fixture
def distilled(tmp_path, monkeypatch):
    monkeypatch.setattr(distill, "BATCH_CHARS", 120)
    root, out, fake = tmp_path / "sources", tmp_path / "distilled", tmp_path / "fake.py"
    _record(root, 1, "2026-10-02", "First.")
    _record(root, 2, "2026-12-01", "Second.")
    _record(root, 3, "2026-11-01", "Third.")
    fake.write_text(FAKE_CLAUDE, encoding="utf-8")
    distill.prepare(out, root)
    return root, out, [sys.executable, str(fake)]


def test_notes_are_dated_linked_and_newest_first(distilled):
    root, out, claude = distilled
    assert distill.run(out, claude, stop_usd=1) == "done"
    batches = len(distill.plan_of(out)["batches"])
    assert batches > 1 and distill.spent(out) == pytest.approx(0.01 * batches)
    assert distill.write(out, root) == {"rejected_lines": batches, "unfinished_batches": 0,
                                        "rules": 3, "changes_with_a_rule": 3}
    lines = (root / "notes/backend.md").read_text(encoding="utf-8").splitlines()[2:]
    assert [line[2:12] for line in lines] == ["2026-12-01", "2026-11-01", "2026-10-02"]
    assert lines[0].endswith("[!2](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/2): "
                             "Use the new call from 2.")
    assert set(run.captured(root).values()) == {"missing"}


def test_distilling_stops_at_the_budget_and_goes_on_after_a_pause(distilled):
    root, out, claude = distilled
    assert distill.run(out, claude, stop_usd=0) == "budget"
    assert distill.run(out, [sys.executable, "-c", "print('no sign-in')"], 1) == "paused"
    with pytest.raises(SystemExit, match="has not been read"):
        distill.write(out, root)
    assert distill.run(out, claude, stop_usd=1) == "done"


def test_an_answer_without_its_last_line_is_read_once_more(distilled):
    _, out, _ = distilled
    short = [sys.executable, "-c", "print('{\"result\": \"\", \"total_cost_usd\": 0.01}')"]
    assert distill.run(out, short, stop_usd=1, limit=1) == "done"
    assert distill.spent(out) == pytest.approx(0.02)


def test_trimming_keeps_what_follows_a_template_section():
    text, cut = distill.trim("# T\n\n## How to set up and validate locally\n\n### Step\n"
                             "```shell\n# run\n```\n<!-- hidden -->\n## Rule\n\nUse `x`.\n")
    assert text == "# T\n\n## Rule\n\nUse `x`." and not cut


def test_the_distilling_prompt_names_no_rule_of_the_study():
    traces = run.cases_2.TRACES
    assert set(traces) == {c.id for c in SECOND if c.kind != "control"}
    assert not [k for k, v in traces.items() if re.search(v, distill.SYSTEM, re.I)]


def test_the_second_pilot_offers_records_and_notes(tmp_path, sources):
    (sources / "notes").mkdir()
    (sources / "notes/backend.md").write_text("# Backend\n", encoding="utf-8")
    (sources / "seal-2.json").write_text("{}", encoding="utf-8")
    assert run.checksum(sources) == json.loads((sources / "seal.json").read_text())["sha256"]
    study, out = run.study(sources, run.PILOT_2), tmp_path / "batch"
    made = run.engine.prepare(out, repeats=1, seed=5, cases="pilot-2", study=study)
    assert len(made["trials"]) == len(SECOND) * 4
    command = _worker(tmp_path, "print(sorted(p.name for p in shared))\n")
    assert run.engine.run(out, command, 60, study=study) == "done"
    for t in made["trials"]:
        said = (out / "private" / t["trial"] / "stdout.txt").read_text().strip()
        assert said == str(sorted(run.PILOT_2.arms[t["arm"]]))
    report = run.report(run.engine.score_all(out, study), run.PILOT_2)
    assert "all rules: notes minus records: +0 points (+0 to +0, 40 cases)" in report


@pytest.mark.skipif(not shutil.which("claude"), reason="Claude Code is not installed")
def test_installed_claude_code_distills_without_tools(tmp_path):
    """A local stand-in plays the model, so nothing is billed."""
    rule = '{"change": 7, "topic": "api", "rule": "Use `x`."}\n{"done": true}'
    bodies = []

    class Model(BaseHTTPRequestHandler):
        def do_POST(self):
            bodies.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            data = _sse({"type": "text", "text": rule}, "end_turn")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = distill._environment() | {
        "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_port}",
        "ANTHROPIC_API_KEY": "stand-in", "NO_PROXY": "127.0.0.1",
        "CLAUDE_CONFIG_DIR": str(tmp_path / "config")}
    try:
        got = distill.read(distill.command(shutil.which("claude")), '<change id="7">A</change>',
                           [7], env, str(tmp_path))
    finally:
        server.shutdown()
    assert got["state"] == "finished", got
    assert distill.parse(got["text"], [7])["rules"] == [
        {"change": 7, "topic": "api", "rule": "Use `x`."}]
    asked = [b for b in bodies if '<change id=\\"7\\">' in json.dumps(b.get("messages"))]
    assert asked and all(b["model"] == distill.MODEL and not b.get("tools") for b in asked)
    assert distill.SYSTEM in "\n".join(x["text"] for x in asked[-1]["system"])


# --- third pilot: rules put in front of the agent before it edits ------------

THIRD = run.cases_3.CASES
RULES = [c for c in THIRD if c.kind != "control"]


@pytest.mark.parametrize("case", RULES, ids=lambda c: c.id)
def test_the_third_checks_tell_outcomes_apart_and_give_nothing_away(case):
    assert cases.outcome(case, case.reference) == "correct"
    assert cases.outcome(case, case.starter) == cases.outcome(case, {}) == "broken"
    assert cases.outcome(case, case.naive) == "missed_rule"
    assert case.giveaways and case.rule and case.source
    seen = (case.prompt + "\n".join(case.starter.values())).lower()
    assert not [g for g in case.giveaways if g.lower() in seen]


def test_the_third_pilot_uses_enough_rules_and_none_of_the_earlier_ones():
    assert len({c.id for c in THIRD}) == len(THIRD)
    assert len({c.source for c in RULES}) == len(RULES) >= run.analyze.MIN_CASES
    assert not {c.source for c in RULES} & {c.source for c in (*cases.CASES, *SECOND) if c.source}
    hints = re.compile(r"\b(rules?|conventions?|guidelines?|notes\b|our way|usual way)", re.I)
    assert [c.id for c in RULES if hints.search(c.prompt)] == ["ai-by-group"]  # a user's rule


@pytest.fixture
def scoped(tmp_path):
    """Notes with a scope: one from the same folder, one enforced for Ruby, one for Vue."""
    root = tmp_path / "scoped"
    changes = {1: ["app/services/projects/star_service.rb"], 2: ["rubocop/cop/gon.rb", "lib/a.rb"],
               3: ["eslint.config.mjs", "app/x.vue"]}
    changes |= {n: [f"doc/page_{n}.md"] for n in range(10, 80)}
    (root / "notes").mkdir(parents=True)
    (root / "changes").mkdir()
    (root / "changes/files.json").write_text(json.dumps(changes), encoding="utf-8")
    (root / "notes/all.md").write_text("# All\n\n" + "".join(
        f"- 2026-10-01 [!{n}](https://example.com/{n}): Rule number {n}.\n" for n in changes),
        encoding="utf-8")
    (root / "seal-3.json").write_text("{}", encoding="utf-8")
    return root


def _numbers(lines) -> list[int]:
    return [int(re.search(r"\[!(\d+)]", x)[1]) for x in lines]


def test_notes_are_picked_by_path_and_enforced_ones_by_kind_of_file(scoped):
    matcher = run.match.Matcher(scoped)
    picked = _numbers(matcher.pick("app/services/projects/star_label.rb", "Say who starred it"))
    assert picked[0] == 1 and 2 in picked and len(picked) <= run.match.BEST + run.match.ENFORCED
    vue = _numbers(matcher.pick("ee/unrelated/thing.vue", "")[run.match.BEST:])
    assert 2 not in vue and 3 in _numbers(matcher.pick("ee/unrelated/thing.vue", ""))
    assert picked == _numbers(run.match.Matcher(scoped).pick(
        "app/services/projects/star_label.rb", "Say who starred it"))


def test_kinds_of_files():
    kinds = {"app/a.rb": "ruby", "spec/a_spec.rb": "spec", "ee/spec/frontend/a_spec.js":
             "frontend spec", "app/a.vue": "vue", "db/post_migrate/2_a.rb": "migration",
             "danger/a/Dangerfile": "danger", "app/a.js": "js", "VERSION": "other"}
    assert {p: run.match.kind(p) for p in kinds} == kinds


def test_only_one_arm_is_shown_the_picked_notes(tmp_path, scoped):
    study, out = run.study(scoped, run.PILOT_3), tmp_path / "batch"
    made = run.engine.prepare(out, repeats=1, seed=7, cases="pilot-3", study=study)
    assert len(made["trials"]) == len(THIRD) * 4
    command = _worker(tmp_path, "print(sorted(p.name for p in shared))\n"
                                "print(Path('AGENTS.md').read_text(encoding='utf-8'))\n")
    assert run.engine.run(out, command, 60, study=study) == "done"
    for t in made["trials"]:
        said = (out / "private" / t["trial"] / "stdout.txt").read_text(encoding="utf-8")
        assert said.startswith("[]" if t["arm"] == "code" else "['notes']")
        assert ("A script picked" in said) == ("Rule number" in said) == (t["arm"] == "shown")
        assert ("Before you edit" in said) == (t["arm"] == "remind")
        assert run._REST in said and "changes/files.json" not in said
    report = run.report(run.engine.score_all(out, study), run.PILOT_3)
    assert "all rules: shown minus notes: +0 points (+0 to +0, 40 cases)" in report
    assert set(run.shown(scoped)) == {c.id for c in RULES}


def test_the_earlier_pilots_say_what_they_said(tmp_path, sources):
    case = cases.CASES[0]
    repo = run.build(case, "records", tmp_path / "t", tmp_path, sources=sources)
    assert (repo / "AGENTS.md").read_text(encoding="utf-8") == (
        "# GitLab\n\nPart of the GitLab codebase.\n\n"
        + run._TELL["records"].format((sources / "records").as_posix()) + "\n")
