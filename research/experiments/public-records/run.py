"""Prepare, run and score a batch on GitLab's public records.

    python sources.py fetch SOURCES
    python run.py seal SOURCES
    python run.py prepare OUT SOURCES --repeats 2 --seed 3
    python run.py run OUT SOURCES --stop-usd 30 --worker-command '["...", "...", "..."]'
    python run.py score OUT SOURCES

``--pilot 2`` on every command uses the cases of ``cases_2.py`` and the notes that
``distill.py`` wrote from the same records, in place of the guidelines. ``--pilot 3``
uses ``cases_3.py`` and those notes, and compares searching them with being shown the
ones that ``match.py`` picks for the file. ``python run.py shown SOURCES --pilot 3``
tells which rules it picks.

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
import re
import statistics
import sys
from collections import Counter
from dataclasses import dataclass
from functools import cache, lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / "org-memory"
_TELL = {
    "records": "Descriptions of the merge requests merged since mid-September 2026 are in {}.",
    "docs": "The company's development guidelines are in {}.",
    "notes": "The company's engineering notes, taken from merged changes, are in {}.",
}
_REST = "Only the files for your task are here. The rest of GitLab's code exists elsewhere."
_REMIND = ("Before you edit a file, look in the notes for rules about that kind of file and about "
           "what your change calls or replaces. Follow the ones that apply.")
_SHOWN = "A script picked these notes for {}. Follow the ones that apply. Many will not."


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
sys.modules["cases"] = cases  # cases_2.py builds on it
cases_2 = _module("public_records_cases_2", HERE / "cases_2.py")
sys.modules["cases_2"] = cases_2
cases_3 = _module("public_records_cases_3", HERE / "cases_3.py")
del sys.modules["cases"], sys.modules["cases_2"]
match = _module("public_records_match", HERE / "match.py")
engine, analyze = _engine()


@dataclass(frozen=True)
class Pilot:
    name: str
    cases: tuple
    arms: dict[str, tuple[str, ...]]
    seal: str
    files: tuple[str, ...]
    groups: dict[str, tuple[str, ...]]  # reported name -> kinds of case
    contrasts: tuple[tuple[str, str], ...]
    sealed: tuple[str, ...]  # folders of SOURCES under the seal


PILOT_1 = Pilot(
    name="pilot-1",
    cases=tuple(cases.CASES),
    arms={"code": (), "records": ("records",), "docs": ("docs",), "both": ("records", "docs")},
    seal="seal.json", files=("cases.py", "run.py", "PROTOCOL.md"),
    groups={"documented": ("documented",), "undocumented": ("undocumented",)},
    contrasts=(("docs", "records"), ("both", "records"), ("both", "docs")),
    sealed=("records", "docs"))
PILOT_2 = Pilot(
    name="pilot-2",
    cases=tuple(cases_2.CASES),
    arms={"code": (), "records": ("records",), "notes": ("notes",), "both": ("records", "notes")},
    seal="seal-2.json",
    files=("cases.py", "cases_2.py", "distill.py", "run.py", "PROTOCOL-2.md"),
    groups={"all rules": ("convention", "permission"), "convention": ("convention",),
            "permission": ("permission",)},
    contrasts=(("notes", "records"), ("both", "records"), ("both", "notes")),
    sealed=("records", "notes"))
PILOT_3 = Pilot(
    name="pilot-3",
    cases=tuple(cases_3.CASES),
    arms={"code": (), "notes": ("notes",), "remind": ("notes",), "shown": ("notes",)},
    seal="seal-3.json",
    files=("cases.py", "cases_2.py", "cases_3.py", "match.py", "run.py", "PROTOCOL-3.md"),
    groups={"all rules": ("habit", "helper"), "habit": ("habit",), "helper": ("helper",)},
    contrasts=(("shown", "notes"), ("shown", "remind"), ("remind", "notes")),
    sealed=("notes", "changes"))
PILOTS = {1: PILOT_1, 2: PILOT_2, 3: PILOT_3}


def _files(sources: Path, pilot: Pilot) -> list[Path]:
    return sorted(p for kind in pilot.sealed for p in (sources / kind).rglob("*") if p.is_file())


def checksum(sources: Path, pilot: Pilot = PILOT_1) -> str:
    total = hashlib.sha256()
    for path in _files(sources, pilot):
        total.update(path.relative_to(sources).as_posix().encode() + b"\0")
        total.update(hashlib.sha256(path.read_bytes()).digest())
    return total.hexdigest()


def _glance(sources: Path, pilot: Pilot) -> dict[str, tuple[int, int]]:
    return {str(p): (s.st_size, s.st_mtime_ns)
            for p in _files(sources, pilot) for s in (p.stat(),)}


@lru_cache(maxsize=1)
def _matcher(sources: Path):
    return match.Matcher(sources)


@cache
def picked(case_id: str, sources: Path) -> tuple[str, ...]:
    """The notes that the ``shown`` arm gets: from the file's path, its content and the task."""
    case = next(c for c in cases_3.CASES if c.id == case_id)
    (path, text), = case.starter.items()
    return tuple(_matcher(sources).pick(path, f"{case.prompt} {text}"))


def _advice(case, arm: str, sources: Path, pilot: Pilot) -> str:
    """What pilot 3 adds to AGENTS.md. The earlier pilots stay as they ran."""
    if pilot is not PILOT_3:
        return ""
    extra = f"{_REMIND}\n" if arm == "remind" else ""
    if arm == "shown":
        lines = "\n".join(picked(case.id, sources))
        extra = f"\n{_SHOWN.format(next(iter(case.starter)))}\n\n{lines}\n"
    return f"{_REST}\n{extra}"


def build(case, arm: str, dest: Path, private: Path, *, sources: Path,
          pilot: Pilot = PILOT_1, **_) -> Path:
    if dest.exists():
        raise FileExistsError(dest)
    repo = dest / case.repository
    tell = "\n".join(_TELL[k].format((sources / k).as_posix()) for k in pilot.arms[arm])
    files = {**case.starter, "AGENTS.md": f"# GitLab\n\nPart of the GitLab codebase.\n\n{tell}\n"
                                          + _advice(case, arm, sources, pilot)}
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return repo


def score(case, repo: Path) -> str:
    files = {p.relative_to(repo).as_posix(): p.read_text(encoding="utf-8", errors="replace")
             for p in repo.rglob("*") if p.is_file()}
    return cases.outcome(case, files)


def study(sources: Path, pilot: Pilot = PILOT_1):
    sources = sources.resolve()
    before = _glance(sources, pilot)
    shared = ("run.py", "analyze.py", "worker_claude_code.py")
    return engine.Study(
        by_id={c.id: c for c in pilot.cases}, sets={pilot.name: pilot.cases},
        arms=tuple(pilot.arms),
        build=lambda *a, **kw: build(*a, sources=sources, pilot=pilot, **kw), score=score,
        files=(*(HERE / n for n in pilot.files), sources / pilot.seal,
               *(ENGINE / n for n in shared)),
        sources=lambda arm: [sources / k for k in pilot.arms[arm]],
        unchanged=lambda: _glance(sources, pilot) == before)


def captured(sources: Path) -> dict[str, str]:
    """Whether the notes hold each rule: from its own change, from another, or not at all.

    It looks for the text in ``cases_2.TRACES``, so a match still has to be read.
    """
    lines = [line for p in (sources / "notes").glob("*.md")
             for line in p.read_text(encoding="utf-8").splitlines() if line.startswith("- 20")]
    found = {}
    for case in cases_2.CASES:
        if case.kind == "control":
            continue
        named = [x for x in lines if re.search(cases_2.TRACES[case.id], x)]
        own = any(f"[!{case.source}]" in x for x in named)
        found[case.id] = "own change" if own else "another change" if named else "missing"
    return found


def shown(sources: Path) -> dict[str, str]:
    """Where each rule stands in the notes picked for its task. Known before any trial."""
    places = {}
    for case in cases_3.CASES:
        if case.kind != "control":
            lines = picked(case.id, sources.resolve())
            place = next((i for i, x in enumerate(lines, 1) if f"[!{case.source}]" in x), None)
            places[case.id] = f"{place} of {len(lines)}" if place else "missing"
    return places


def report(rows: list[dict], pilot: Pilot = PILOT_1) -> str:
    groups = pilot.groups | {"controls": ("control",)}
    out = [f"| Arm | {' | '.join(groups)} | Cost | Median seconds |",
           "|---" * (len(groups) + 3) + "|"]
    for arm in pilot.arms:
        mine = [r for r in rows if r["arm"] == arm]
        cells = []
        for kinds in groups.values():
            seen = Counter(r["outcome"] for r in mine if r["kind"] in kinds)
            cells.append(f"{seen['correct']}/{seen.total()}")
        cost = sum(r["cost_usd"] or 0 for r in mine)
        seconds = statistics.median(r["seconds"] or 0 for r in mine)
        out.append(f"| {arm} | {' | '.join(cells)} | ${cost:.2f} | {seconds:.0f} |")
    unfinished = sum(r["outcome"] == "incomplete" for r in rows)
    out.append(f"\n{unfinished} of {len(rows)} trials did not finish and count as not correct.")
    if unfinished < len(rows):
        for name, kinds in pilot.groups.items():
            for a, b in pilot.contrasts:
                c = analyze.contrast(rows, a, b, kinds=kinds)
                out.append(f"\n{name}: {a} minus {b}: {100 * c['difference']:+.0f} points "
                           f"({100 * c['low']:+.0f} to {100 * c['high']:+.0f}, "
                           f"{c['cases']} cases): {c['verdict']}")
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("seal", "captured", "shown", "prepare", "run", "score"):
        p = sub.add_parser(action)
        if action in ("prepare", "run", "score"):
            p.add_argument("out", type=Path)
        p.add_argument("sources", type=Path)
        p.add_argument("--pilot", type=int, choices=PILOTS, default=1)
        if action == "prepare":
            p.add_argument("--repeats", type=int, required=True)
            p.add_argument("--seed", type=int, required=True)
        if action == "run":
            p.add_argument("--worker-command", type=json.loads, required=True)
            p.add_argument("--timeout", type=float, default=900)
            p.add_argument("--stop-usd", type=float, required=True)
    a = parser.parse_args()
    pilot = PILOTS[a.pilot]
    seal = a.sources / pilot.seal
    if a.action == "seal":
        if seal.exists():
            raise SystemExit("already sealed")
        if missing := [k for k in pilot.sealed if not (a.sources / k).is_dir()]:
            raise SystemExit(f"nothing to seal in {', '.join(missing)}")
        seal.write_text(json.dumps({"files": len(_files(a.sources, pilot)),
                                    "sha256": checksum(a.sources, pilot)}) + "\n",
                        encoding="utf-8")
        print(seal.read_text(encoding="utf-8").strip())
        return
    if json.loads(seal.read_text(encoding="utf-8"))["sha256"] != checksum(a.sources, pilot):
        raise SystemExit("the sources no longer match their seal")
    if a.action in ("captured", "shown"):
        print(json.dumps((captured if a.action == "captured" else shown)(a.sources), indent=1))
        return
    s = study(a.sources, pilot)
    if a.action == "prepare":
        made = engine.prepare(a.out, repeats=a.repeats, seed=a.seed, cases=pilot.name, study=s)
        print(f"{len(made['trials'])} trials prepared")
    elif a.action == "run":
        ended = engine.run(a.out, a.worker_command, a.timeout, a.stop_usd, study=s)
        print(f"{ended}: ${engine.spent(a.out, s):.2f} recorded so far")
    else:
        print(report(engine.score_all(a.out, s), pilot))


if __name__ == "__main__":
    main()
