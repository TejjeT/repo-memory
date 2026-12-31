"""Prepare, run and score a batch on GitLab's public records.

    python sources.py fetch SOURCES
    python run.py seal SOURCES
    python run.py prepare OUT SOURCES --repeats 2 --seed 3
    python run.py run OUT SOURCES --stop-usd 30 --worker-command '["...", "...", "..."]'
    python run.py score OUT SOURCES

The batch loop, spending stop and Claude Code worker are those of ``org-memory``.
All trials read one shared copy of the sources. ``seal`` records its checksum;
the run stops if a trial changes any file, and starts only if the content still
matches the seal.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / "org-memory"
ARMS = {"code": (), "records": ("records",), "docs": ("docs",), "both": ("records", "docs")}
_TELL = {
    "records": "Descriptions of the merge requests merged since mid-September 2026 are in {}.",
    "docs": "The company's development guidelines are in {}.",
}


def _module(name: str, path: Path):
    """Load a file under its own name, because both studies have a run.py and a cases.py."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _engine():
    names = ("org", "cases", "hard_org", "hard_cases", "workspace", "score", "analyze")
    saved = {n: sys.modules.pop(n, None) for n in names}
    sys.path.insert(0, str(ENGINE))
    try:
        loaded = _module("org_memory_run", ENGINE / "run.py"), __import__("analyze")
    finally:
        sys.path.remove(str(ENGINE))
        for name, module in saved.items():
            sys.modules.pop(name, None)
            if module is not None:
                sys.modules[name] = module
    return loaded


cases = _module("public_records_cases", HERE / "cases.py")
engine, analyze = _engine()


def _files(sources: Path) -> list[Path]:
    return sorted(p for kind in ("records", "docs") for p in (sources / kind).rglob("*")
                  if p.is_file())


def checksum(sources: Path) -> str:
    total = hashlib.sha256()
    for path in _files(sources):
        total.update(path.relative_to(sources).as_posix().encode() + b"\0")
        total.update(hashlib.sha256(path.read_bytes()).digest())
    return total.hexdigest()


def _glance(sources: Path) -> dict[str, tuple[int, int]]:
    return {str(p): (s.st_size, s.st_mtime_ns) for p in _files(sources) for s in (p.stat(),)}


def build(case, arm: str, dest: Path, private: Path, *, sources: Path, **_) -> Path:
    if dest.exists():
        raise FileExistsError(dest)
    repo = dest / case.repository
    tell = "\n".join(_TELL[k].format((sources / k).as_posix()) for k in ARMS[arm])
    files = {**case.starter, "AGENTS.md": f"# GitLab\n\nPart of the GitLab codebase.\n\n{tell}\n"}
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return repo


def score(case, repo: Path) -> str:
    files = {p.relative_to(repo).as_posix(): p.read_text(encoding="utf-8", errors="replace")
             for p in repo.rglob("*") if p.is_file()}
    return cases.outcome(case, files)


def study(sources: Path):
    sources = sources.resolve()
    before = _glance(sources)
    own = ("cases.py", "run.py", "PROTOCOL.md")
    shared = ("run.py", "analyze.py", "worker_claude_code.py")
    return engine.Study(
        by_id={c.id: c for c in cases.CASES}, sets={"pilot-1": cases.CASES}, arms=tuple(ARMS),
        build=lambda *a, **kw: build(*a, sources=sources, **kw), score=score,
        files=(*(HERE / n for n in own), sources / "seal.json", *(ENGINE / n for n in shared)),
        sources=lambda arm: [sources / k for k in ARMS[arm]],
        unchanged=lambda: _glance(sources) == before)


def report(rows: list[dict]) -> str:
    out = ["| Arm | Documented rules | Undocumented rules | Controls | Cost | Median seconds |",
           "|---|---|---|---|---|---|"]
    for arm in ARMS:
        mine = [r for r in rows if r["arm"] == arm]
        cells = []
        for kind in ("documented", "undocumented", "control"):
            seen = Counter(r["outcome"] for r in mine if r["kind"] == kind)
            cells.append(f"{seen['correct']}/{seen.total()}")
        cost = sum(r["cost_usd"] or 0 for r in mine)
        seconds = statistics.median(r["seconds"] or 0 for r in mine)
        out.append(f"| {arm} | {' | '.join(cells)} | ${cost:.2f} | {seconds:.0f} |")
    unfinished = sum(r["outcome"] == "incomplete" for r in rows)
    out.append(f"\n{unfinished} of {len(rows)} trials did not finish and count as not correct.")
    if unfinished < len(rows):
        for kind in ("documented", "undocumented"):
            for a, b in (("docs", "records"), ("both", "records"), ("both", "docs")):
                c = analyze.contrast(rows, a, b, kinds=(kind,))
                out.append(f"\n{kind}: {a} minus {b}: {100 * c['difference']:+.0f} points "
                           f"({c['cases']} cases): {c['verdict']}")
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("seal").add_argument("sources", type=Path)
    for action in ("prepare", "run", "score"):
        p = sub.add_parser(action)
        p.add_argument("out", type=Path)
        p.add_argument("sources", type=Path)
        if action == "prepare":
            p.add_argument("--repeats", type=int, required=True)
            p.add_argument("--seed", type=int, required=True)
        if action == "run":
            p.add_argument("--worker-command", type=json.loads, required=True)
            p.add_argument("--timeout", type=float, default=900)
            p.add_argument("--stop-usd", type=float, required=True)
    a = parser.parse_args()
    seal = a.sources / "seal.json"
    if a.action == "seal":
        if seal.exists():
            raise SystemExit("already sealed")
        seal.write_text(json.dumps({"files": len(_files(a.sources)),
                                    "sha256": checksum(a.sources)}) + "\n", encoding="utf-8")
        print(seal.read_text(encoding="utf-8").strip())
        return
    if json.loads(seal.read_text(encoding="utf-8"))["sha256"] != checksum(a.sources):
        raise SystemExit("the sources no longer match their seal")
    s = study(a.sources)
    if a.action == "prepare":
        made = engine.prepare(a.out, repeats=a.repeats, seed=a.seed, study=s)
        print(f"{len(made['trials'])} trials prepared")
    elif a.action == "run":
        ended = engine.run(a.out, a.worker_command, a.timeout, a.stop_usd, study=s)
        print(f"{ended}: ${engine.spent(a.out, s):.2f} recorded so far")
    else:
        print(report(engine.score_all(a.out, s)))


if __name__ == "__main__":
    main()
