"""Checks for the org-context-timing checkout preparation (issue #33).

Each test builds a tiny git repository: commits c1..c3 on main with tags, and
a later branch. The task revision is c2; everything after it must be gone.
"""

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

STUDY = Path(__file__).resolve().parents[1] / "research/experiments/org-context-timing"
SCRIPT = STUDY / "prepare_checkout.py"
# Tests must not depend on the global git configuration.
IDENTITY = (
    "-c", "user.name=t",
    "-c", "user.email=t@example.com",
    "-c", "commit.gpgsign=false",
    "-c", "tag.gpgsign=false",
)


def git(repo, *args, date=None):
    env = dict(os.environ)
    if date:
        env.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
    result = subprocess.run(
        ["git", *IDENTITY, "-C", str(repo), *args],
        capture_output=True, text=True, check=True, env=env,
    )
    return result.stdout.strip()


def commit(repo, files, message, date):
    for name, content in files.items():
        path = repo / name
        if content is None:
            git(repo, "rm", "-q", name)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        git(repo, "add", name)
    git(repo, "commit", "-q", "-m", message, date=date)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def source(tmp_path):
    repo = tmp_path / "source"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    c1 = commit(repo, {"a.txt": "one\n", "gone.txt": "old\n"}, "c1", "2026-01-01T00:00:00+00:00")
    git(repo, "tag", "old-tag", c1)
    c2 = commit(repo, {"b.txt": "two\n", "gone.txt": None}, "c2", "2026-01-02T00:00:00+00:00")
    c3 = commit(repo, {"later.md": "later\n"}, "c3", "2026-01-03T00:00:00+00:00")
    git(repo, "tag", "-a", "-m", "later", "later-tag", c3, date="2026-01-03T00:00:00+00:00")
    git(repo, "switch", "-q", "-c", "feature")
    c4 = commit(repo, {"later-dir/x.txt": "x\n"}, "c4", "2026-01-04T00:00:00+00:00")
    git(repo, "switch", "-q", "main")
    return {"repo": repo, "c1": c1, "c2": c2, "c3": c3, "c4": c4}


def snapshot(repo):
    """Every file (working tree and .git) with its content hash, plus refs and HEAD."""
    files = {
        str(path.relative_to(repo)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(repo.rglob("*"))
        if path.is_file()
    }
    return files, git(repo, "for-each-ref", "--format=%(refname) %(objectname)")


def prepare(source_repo, revision, dest, *absent):
    args = [sys.executable, str(SCRIPT), str(source_repo), revision, str(dest)]
    if absent:
        args += ["--must-be-absent", *absent]
    return subprocess.run(args, capture_output=True, text=True, check=False)


def test_later_commits_tags_and_paths_are_gone(source, tmp_path):
    before = snapshot(source["repo"])
    dest = tmp_path / "checkouts" / "T1"
    result = prepare(source["repo"], source["c2"][:8], dest, "later.md", "later-dir/")

    assert result.returncode == 0, result.stdout + result.stderr
    record = json.loads((tmp_path / "checkouts" / "T1.leakcheck.json").read_text())
    assert record["passed"] is True
    assert all(record["checks"].values())
    assert record["revision"] == source["c2"]
    assert record["commit_count"] == 2
    assert record["newest_commit_date"] == "2026-01-02T00:00:00+00:00"
    assert record["refs"] == ["refs/heads/task"]
    assert record["remotes"] == []
    assert [item["path"] for item in record["must_be_absent"]] == ["later.md", "later-dir"]
    assert all(item["absent"] for item in record["must_be_absent"])

    assert set(git(dest, "rev-list", "--all").split()) == {source["c1"], source["c2"]}
    assert git(dest, "tag") == ""
    assert git(dest, "remote") == ""
    assert git(dest, "branch", "--format=%(refname:short)") == "task"
    for later in (source["c3"], source["c4"]):
        missing = subprocess.run(["git", "-C", str(dest), "cat-file", "-e", later], check=False)
        assert missing.returncode != 0
    assert (dest / "b.txt").read_text() == "two\n"
    assert not (dest / "later.md").exists()
    assert snapshot(source["repo"]) == before


def test_path_present_at_revision_or_in_history_fails(source, tmp_path):
    dest = tmp_path / "T3a"
    result = prepare(source["repo"], source["c2"], dest, "a.txt", "gone.txt", "later.md")

    assert result.returncode == 1
    record = json.loads((tmp_path / "T3a.leakcheck.json").read_text())
    assert record["passed"] is False
    assert record["checks"]["must_be_absent_paths_absent"] is False
    by_path = {item["path"]: item for item in record["must_be_absent"]}
    assert by_path["a.txt"]["in_worktree"] and by_path["a.txt"]["in_revision_tree"]
    assert by_path["gone.txt"]["in_history"] and not by_path["gone.txt"]["in_revision_tree"]
    assert by_path["later.md"]["absent"]
    # The other checks are unaffected by the path result.
    assert all(ok for name, ok in record["checks"].items() if name != "must_be_absent_paths_absent")


def test_object_outside_revision_history_is_reported(source, tmp_path):
    dest = tmp_path / "T1"
    assert prepare(source["repo"], source["c2"], dest).returncode == 0
    subprocess.run(
        ["git", "-C", str(dest), "hash-object", "-w", "--stdin"],
        input="a later file\n", text=True, capture_output=True, check=True,
    )
    spec = importlib.util.spec_from_file_location("timing_prepare_checkout", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    record = module.leak_checks(dest, source["c2"], [])
    assert record["unreachable_object_count"] == 1
    assert record["checks"]["no_unreachable_object"] is False
    assert record["passed"] is False


def test_shallow_source_is_reported_as_incomplete_history(source, tmp_path):
    shallow = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", "--no-local", str(source["repo"]), str(shallow)],
        check=True,
    )
    dest = tmp_path / "from-shallow"
    result = prepare(shallow, "HEAD", dest)

    assert result.returncode == 1
    record = json.loads((tmp_path / "from-shallow.leakcheck.json").read_text())
    assert record["checks"]["full_history"] is False


def test_setup_errors_write_nothing(source, tmp_path):
    existing = tmp_path / "existing"
    existing.mkdir()
    assert prepare(source["repo"], source["c2"], existing).returncode == 2
    assert not (tmp_path / "existing.leakcheck.json").exists()

    assert prepare(source["repo"], "no-such-revision", tmp_path / "new").returncode == 2
    assert prepare(source["repo"], source["c2"], tmp_path / "new", "../outside").returncode == 2
    assert not (tmp_path / "new").exists()
    assert not (tmp_path / "new.leakcheck.json").exists()
