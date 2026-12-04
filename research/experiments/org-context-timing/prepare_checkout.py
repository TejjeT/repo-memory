"""Prepare a leak-checked checkout for one org-context-timing trial (issue #33).

Usage::

    python prepare_checkout.py SOURCE_REPO REVISION DEST --must-be-absent PATH...

Clones SOURCE_REPO into the new directory DEST, keeps one branch (``task``)
at REVISION, removes the remote and every other branch, tag and ref, deletes
the ORIG_HEAD/FETCH_HEAD pseudo-refs, expires the reflog and runs
``git gc --prune=now``. It then checks that:

- HEAD is REVISION and ``refs/heads/task`` is the only ref; no remote is left;
- the history is complete (not shallow);
- ``git rev-list --all`` holds no commit that is not REVISION or one of its
  ancestors, and the object store holds no object unreachable from it;
- each ``--must-be-absent`` path is absent from the working tree, from
  REVISION's tree and from every retained commit.

The record of these checks is written to ``DEST/../<name>.leakcheck.json``.
Exit status: 0 every check passed; 1 a check failed or git failed after DEST
was created (the record says which); 2 usage or setup error, nothing written.

SOURCE_REPO is only read: it is cloned with ``--no-local``, so no objects are
hard-linked or shared with it, and no command writes to it.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

BRANCH = "task"


def _iso(value: str) -> str:
    """One spelling for git's ISO dates (``Z`` and ``+00:00`` are both used)."""

    return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat()


class GitError(Exception):
    pass


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def succeeds(repo: Path, *args: str) -> bool:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True).returncode == 0


def record_path(dest: Path) -> Path:
    return dest.parent / f"{dest.name}.leakcheck.json"


def strip_history(source: Path, revision: str, dest: Path) -> None:
    """Clone SOURCE into DEST and keep nothing that is not REVISION's history."""
    subprocess.run(
        ["git", "clone", "--quiet", "--no-local", "--no-checkout", str(source), str(dest)],
        capture_output=True,
        text=True,
        check=True,
    )
    git(dest, "checkout", "--quiet", "-B", BRANCH, revision)
    for remote in git(dest, "remote").split():
        git(dest, "remote", "remove", remote)
    for ref in git(dest, "for-each-ref", "--format=%(refname)").split():
        if ref != f"refs/heads/{BRANCH}":
            git(dest, "update-ref", "--no-deref", "-d", ref)
    git_dir = Path(git(dest, "rev-parse", "--absolute-git-dir").strip())
    for pseudo_ref in ("ORIG_HEAD", "FETCH_HEAD"):
        (git_dir / pseudo_ref).unlink(missing_ok=True)
    git(dest, "reflog", "expire", "--expire=now", "--expire-unreachable=now", "--all")
    git(dest, "gc", "--quiet", "--prune=now")


def absent_path_record(dest: Path, revision: str, path: str) -> dict:
    in_worktree = (dest / path).exists() or (dest / path).is_symlink()
    in_revision_tree = succeeds(dest, "cat-file", "-e", f"{revision}:{path}")
    in_history = bool(git(dest, "--literal-pathspecs", "log", "--all", "--format=%H", "--", path))
    return {
        "path": path,
        "in_worktree": in_worktree,
        "in_revision_tree": in_revision_tree,
        "in_history": in_history,
        "absent": not (in_worktree or in_revision_tree or in_history),
    }


def leak_checks(dest: Path, revision: str, absent_paths: list[str]) -> dict:
    refs = git(dest, "for-each-ref", "--format=%(refname)").split()
    remotes = git(dest, "remote").split()
    shallow = git(dest, "rev-parse", "--is-shallow-repository").strip() == "true"
    retained = git(dest, "rev-list", "--all").split()
    history = set(git(dest, "rev-list", revision).split())
    outside = sorted(set(retained) - history)
    stored = set(
        git(dest, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").split()
    )
    reachable_listing = git(dest, "rev-list", "--objects", "--all").splitlines()
    reachable = {line.split()[0] for line in reachable_listing}
    unreachable = sorted(stored - reachable)
    # Normalised, because git prints UTC as "+00:00" or "Z" depending on version.
    dates = [_iso(value) for value in git(dest, "log", "--all", "--format=%cI").split()]
    absent = [absent_path_record(dest, revision, path) for path in absent_paths]

    checks = {
        "head_is_revision": git(dest, "rev-parse", "HEAD").strip() == revision,
        "only_task_branch": refs == [f"refs/heads/{BRANCH}"],
        "no_remote": not remotes,
        "full_history": not shallow,
        "no_commit_outside_revision_history": not outside,
        "no_unreachable_object": not unreachable,
        "must_be_absent_paths_absent": all(item["absent"] for item in absent),
    }
    return {
        "commit_count": len(retained),
        "revision_commit_date": _iso(git(dest, "log", "-1", "--format=%cI", revision).strip()),
        "newest_commit_date": max(dates, key=datetime.fromisoformat) if dates else None,
        "refs": refs,
        "remotes": remotes,
        "shallow": shallow,
        "commits_outside_revision_history": outside,
        "unreachable_objects": unreachable[:20],
        "unreachable_object_count": len(unreachable),
        "must_be_absent": absent,
        "checks": checks,
        "passed": all(checks.values()),
    }


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("source", type=Path, help="repository to clone (only read)")
    parser.add_argument("revision", help="task revision (commit-ish)")
    parser.add_argument("dest", type=Path, help="new directory for the checkout")
    parser.add_argument(
        "--must-be-absent", nargs="+", default=[], metavar="PATH", dest="absent",
        help="repository-relative paths that must not exist at or before REVISION",
    )
    return parser.parse_args(argv)


def setup_error(args: argparse.Namespace) -> str | None:
    if args.revision.startswith("-"):
        return f"invalid revision {args.revision!r}"
    for path in args.absent:
        parts = PurePosixPath(path).parts
        if not parts or PurePosixPath(path).is_absolute() or ".." in parts:
            return f"--must-be-absent paths must be relative and inside the repository: {path!r}"
    if args.dest.exists() or args.dest.is_symlink():
        return f"{args.dest} already exists"
    if record_path(args.dest).exists():
        return f"{record_path(args.dest)} already exists"
    if not succeeds(args.source, "rev-parse", "--git-dir"):
        return f"{args.source} is not a git repository"
    if not succeeds(args.source, "rev-parse", "--verify", "--quiet", f"{args.revision}^{{commit}}"):
        return f"{args.revision!r} is not a commit in {args.source}"
    return None


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    error = setup_error(args)
    if error:
        print(f"prepare_checkout: {error}", file=sys.stderr)
        return 2

    source = args.source.resolve()
    dest = args.dest.resolve()
    revision = git(source, "rev-parse", "--verify", f"{args.revision}^{{commit}}").strip()
    absent_paths = [path.rstrip("/") for path in args.absent]
    record = {
        "tool": "research/experiments/org-context-timing/prepare_checkout.py",
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_version": git(source, "--version").strip(),
        "source": str(source),
        "requested_revision": args.revision,
        "revision": revision,
        "dest": str(dest),
        "branch": BRANCH,
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        strip_history(source, revision, dest)
        record.update(leak_checks(dest, revision, absent_paths))
    except (GitError, subprocess.CalledProcessError, OSError, ValueError) as failure:
        stderr = getattr(failure, "stderr", None)
        record.update({"passed": False, "error": str(failure) + (f": {stderr}" if stderr else "")})

    record_path(dest).write_text(json.dumps(record, indent=2) + "\n")
    status = "passed" if record["passed"] else "FAILED"
    failed = [name for name, ok in record.get("checks", {}).items() if not ok]
    detail = record.get("error") or (f"failed checks: {', '.join(failed)}" if failed else "")
    summary = f"{dest}: leak check {status} ({record.get('commit_count', '?')} commits)"
    print(f"{summary} {detail}".rstrip())
    print(f"record: {record_path(dest)}")
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
