"""Checks the arithmetic behind research/experiments/published-memory-claims."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "research/experiments/published-memory-claims/reanalyse.py"
spec = importlib.util.spec_from_file_location("reanalyse", PATH)
reanalyse = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reanalyse)


def test_bm25_ranks_the_matching_text_first():
    texts = ["the cat sat", "retry limit is three attempts", "the dog ran"]
    assert reanalyse.bm25("what is the retry limit", texts)[0] == 1


def test_paired_difference_and_exact_p_value():
    pairs = [(True, False)] * 5 + [(True, True)] * 4 + [(False, False)]
    diff, low, high, p = reanalyse.paired(pairs)
    assert diff == pytest.approx(50)
    assert low < 50 < high
    assert p == pytest.approx(2 / 2**5)


def test_paired_with_no_disagreement():
    assert reanalyse.paired([(True, True), (False, False)]) == (0, 0, 0, 1.0)


replicate_spec = importlib.util.spec_from_file_location("replicate", PATH.with_name("replicate.py"))
replicate = importlib.util.module_from_spec(replicate_spec)
replicate_spec.loader.exec_module(replicate)

SESSIONS = [
    {"content": "I adopted a cat named Ada", "timestamp": "2023-05-02T00:00:00+00:00"},
    {"content": "my retry limit is three", "timestamp": "2023-04-01T00:00:00+00:00"},
]


def test_dates_are_added_without_changing_the_passages():
    context = "## Memory 1\nretry limit is three\n\n## Memory 2\nnot from any session"
    assert replicate.add_dates(context, SESSIONS) == (
        "## Memory 1\nSession date: 2023-04-01\nretry limit is three\n\n"
        "## Memory 2\nnot from any session"
    )


def test_keyword_search_is_dated_oldest_first_and_within_size():
    found = replicate.keyword_search("cat retry", SESSIONS, 1000)
    assert found.index("2023-04-01") < found.index("2023-05-02")
    small = replicate.keyword_search("what is my retry limit", SESSIONS, 80)
    assert "three" in small and "Ada" not in small and len(small) <= 80


def test_grade_is_read_from_the_last_verdict():
    assert replicate.grade_of('{"reasoning": "x", "correct": true}') is True
    assert replicate.grade_of('```json\n{"correct": False}\n```') is False
    assert replicate.grade_of("yes") is None


@pytest.mark.parametrize(
    ("low", "diff", "high", "expected"),
    [(3, 6, 9, "adds value"), (-3, 0, 3, "does not hold"), (-1, 3, 7, "inconclusive")],
)
def test_verdict_rule(low, diff, high, expected):
    assert expected in replicate.verdict(low, diff, high)


@pytest.fixture
def batch(tmp_path):
    (tmp_path / "receipts").mkdir()
    (tmp_path / "prompts").mkdir()
    plan = []
    for qid in ("q1", "q2"):
        path = tmp_path / "prompts" / f"{qid}.json.gz"
        path.write_bytes(
            replicate.gzip.compress(replicate.json.dumps({a: a for a in replicate.ARMS}).encode())
        )
        sha = replicate.hashlib.sha256(path.read_bytes()).hexdigest()
        plan.append(
            {
                "id": qid,
                "type": "temporal-reasoning",
                "question": "q",
                "gold": ["g"],
                "grade_prompt": "grade <<ANSWER>>",
                "prompts_sha256": sha,
            }
        )
    model = "claude-haiku-5-5"
    whole = {"model": model, "settings": replicate.MODELS[model], "arms": list(replicate.ARMS)}
    (tmp_path / "plan.json").write_text(replicate.json.dumps({**whole, "questions": plan}))
    frozen = {
        "code": replicate.digest(replicate.CODE),
        "plan": replicate.digest([tmp_path / "plan.json"]),
    }
    (tmp_path / "frozen.json").write_text(replicate.json.dumps(frozen))
    return tmp_path


def reply(answer, **extra):
    return {
        "answer": answer,
        "model": "claude-haiku-5-5",
        "stop_reason": "end_turn",
        "list_price_usd": 0.01,
        **extra,
    }


def test_run_and_score_without_a_model(batch, monkeypatch, capsys):
    def call(request, claude, env):
        prompt = request["prompt"]
        if prompt.startswith("grade"):
            return reply('{"correct": %s}' % ("true" if "hindsight" in prompt else "false"))
        return reply(prompt)

    monkeypatch.setattr(replicate.adapter, "call", call)
    replicate.run(batch, "claude", 15, 2, None)
    assert len(list((batch / "receipts").iterdir())) == 16
    replicate.run(batch, "claude", 15, 2, None)
    assert len(list((batch / "receipts").iterdir())) == 16
    replicate.score(batch)
    output = capsys.readouterr().out
    assert "2 of 2 questions complete, $0.16" in output
    assert "hindsight minus search-dated-equal: +100.0" in output
    assert "hindsight" not in (batch / "check.csv").read_text().splitlines()[0]


def test_two_arm_batch_on_another_model(batch, monkeypatch, capsys):
    whole = replicate.json.loads((batch / "plan.json").read_text())
    whole |= {"model": "claude-sonnet-5-6", "arms": ["hindsight", "search-dated-equal"]}
    (batch / "plan.json").write_text(replicate.json.dumps(whole))
    frozen = replicate.json.loads((batch / "frozen.json").read_text())
    frozen["plan"] = replicate.digest([batch / "plan.json"])
    (batch / "frozen.json").write_text(replicate.json.dumps(frozen))
    asked = []

    def call(request, claude, env):
        asked.append(request["model"])
        return reply('{"correct": true}', model=request["model"])

    monkeypatch.setattr(replicate.adapter, "call", call)
    replicate.run(batch, "claude", 15, 1, None)
    assert asked == ["claude-sonnet-5-6"] * 8
    replicate.score(batch)
    output = capsys.readouterr().out
    assert "2 of 2 questions complete" in output
    assert "hindsight minus search-dated-equal: +0.0" in output
    assert "search-published" not in output


def test_run_stops_at_the_budget(batch, monkeypatch, capsys):
    monkeypatch.setattr(replicate.adapter, "call", lambda *a: reply("x"))
    replicate.run(batch, "claude", 0.03, 1, None)
    assert "budget" in capsys.readouterr().out
    assert len(list((batch / "receipts").iterdir())) == 3


def test_plan_limits_pause_and_never_count_as_wrong(batch, monkeypatch, capsys):
    failed = reply(None, error="usage limit", stop_reason=None, list_price_usd=None)
    monkeypatch.setattr(replicate.adapter, "call", lambda *a: dict(failed))
    for _ in range(5):
        replicate.run(batch, "claude", 15, 1, 1)
    assert "paused: usage limit" in capsys.readouterr().out
    assert len(replicate.read_receipts(batch)) == 15
    replicate.score(batch)
    assert "0 of 2 questions complete" in capsys.readouterr().out


def test_timeouts_count_as_wrong_after_three_attempts(batch, monkeypatch, capsys):
    late = {"answer": None, "error": replicate.TIMED_OUT}
    monkeypatch.setattr(replicate.adapter, "call", lambda *a: dict(late))
    for _ in range(9):
        replicate.run(batch, "claude", 15, 1, 1)
    assert len(replicate.read_receipts(batch)) == 12
    replicate.score(batch)
    assert "1 of 2 questions complete" in capsys.readouterr().out


def test_changed_plan_is_refused(batch):
    (batch / "plan.json").write_text("{}")
    with pytest.raises(SystemExit, match="changed"):
        replicate.score(batch)
