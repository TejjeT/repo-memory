"""Build the folder an agent sees, for one case and one arm.

Arms add sources to the same repository and task:

- ``code``          the repository only
- ``records``       plus the company's raw records, searchable as files
- ``context-repo``  plus a curated Markdown context repository
- ``repo-memory``   plus the repo-memory MCP tools over the same decisions

The curated arms keep the raw records, so they can only add. ``lag_days``
builds the curated layer as it stood that many days earlier: the case where
nobody has updated it yet.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from cases import Case
from org import ORG, REPOSITORIES, Decision, Record, decisions_as_of, records_as_of

ARMS = ("code", "records", "context-repo", "repo-memory")
HERE = Path(__file__).resolve().parent

_SOURCES = {
    "code": "",
    "records": "Company records (decisions, incidents, reviews, chat) are in ../records.",
    "context-repo": "Company records (decisions, incidents, reviews, chat) are in ../records. "
                    "The company context repository is in ../context.",
    "repo-memory": "Company records (decisions, incidents, reviews, chat) are in ../records. "
                   "Company memory is available through the memory_search and memory_get tools.",
}


def current(decisions: tuple[Decision, ...]) -> tuple[Decision, ...]:
    replaced = {old for d in decisions for old in d.supersedes}
    return tuple(d for d in decisions if d.id not in replaced)


def render_context(decisions: tuple[Decision, ...]) -> dict[str, str]:
    """A curated context repository: current rules only, one file per scope."""
    live = current(decisions)
    exceptions = {old: d for d in live for old in d.overrides}
    files: dict[str, list[str]] = {}
    for d in live:
        if d.repository:
            name = f"repositories/{d.repository}.md"
        elif d.domain:
            name = f"domains/{d.domain.lower()}.md"
        else:
            name = "organization.md"
        line = f"- {d.text} (decided {d.decided:%Y-%m-%d}, source {', '.join(d.sources)})"
        if d.id in exceptions:
            line += f" Exception: {exceptions[d.id].repository}, see its file."
        files.setdefault(name, []).append(line)
    out = {name: f"# {name[:-3]}\n\n" + "\n".join(lines) + "\n" for name, lines in files.items()}
    repos = "\n".join(f"- {name}: domain {domain}. {about}"
                      for name, (domain, about) in REPOSITORIES.items())
    out["README.md"] = (
        "# Company context\n\nCurrent rules. Read organization.md, then the file for the domain, "
        f"then the file for the repository. The narrower file wins.\n\n{repos}\n")
    return out


def to_assertion(d: Decision, decisions: tuple[Decision, ...]) -> dict:
    """The same decision as an Engineering Assertion document."""
    newer = [n.id for n in decisions if d.id in n.supersedes]
    stamp = f"{d.decided:%Y-%m-%dT%H:%M:%SZ}"
    scope = {"organization": ORG}
    if d.domain:
        scope["domain"] = d.domain
    if d.repository:
        scope["repository"] = d.repository
    return {
        "id": d.id, "type": "approved-exception" if d.overrides else "constraint",
        "content": d.text, "scope": scope,
        "status": "superseded" if newer else "approved", "importance": "high",
        "provenance": [{"type": "document", "uri": f"doc://records/{s}"} for s in d.sources],
        "overrides": list(d.overrides), "supersedes": list(d.supersedes),
        "superseded_by": newer, "created_at": stamp, "effective_from": stamp,
    }


def export_records(records: tuple[Record, ...]) -> str:
    """JSONL for tools that build their own memory from raw records (Hindsight)."""
    return "".join(json.dumps({"id": r.id, "timestamp": r.date.isoformat(), "kind": r.kind,
                               "team": r.team, "content": r.text()}) + "\n" for r in records)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(case: Case, arm: str, dest: Path, private: Path, *, lag_days: int = 0,
          background: int = 150) -> Path:
    """Write the workspace to ``dest``; server data and its config to ``private``.

    The config names this folder, which holds the answers, so it stays out of
    the agent's workspace.

    Returns the repository folder, which is the agent's working directory.
    """
    if arm not in ARMS:
        raise ValueError(f"unknown arm: {arm}")
    if dest.exists():
        raise FileExistsError(dest)
    captured: datetime = case.as_of - timedelta(days=lag_days)
    repo = dest / case.repository
    about = REPOSITORIES[case.repository][1]
    _write(repo / case.module, case.starter)
    guide = f"# {case.repository}\n\n{about}\n"
    if _SOURCES[arm]:
        guide += f"\n{_SOURCES[arm]}\n"
    _write(repo / "AGENTS.md", guide)
    if arm == "code":
        return repo
    for record in records_as_of(case.as_of, background):
        _write(dest / "records" / record.path(), record.text())
    decisions = decisions_as_of(captured)
    if arm == "context-repo":
        for name, text in render_context(decisions).items():
            _write(dest / "context" / name, text)
    if arm == "repo-memory":
        corpus = private / "assertions.json"
        _write(corpus, json.dumps({
            "when": case.as_of.isoformat(),
            "assertions": [to_assertion(d, decisions) for d in decisions]}, indent=1))
        _write(private / "mcp.json", json.dumps({"mcpServers": {"company-memory": {
            "command": sys.executable,
            "args": [str(HERE / "memory_server.py"), str(corpus.resolve())]}}}, indent=1))
    return repo
