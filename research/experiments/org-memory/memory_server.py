"""Read-only MCP server for the repo-memory arm: ``memory_server.py ASSERTIONS.json``.

Wires the project's real tool functions to this study's decisions. The caller
and the clock are fixed by the study, never supplied by the agent.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path[:0] = [str(Path(__file__).resolve().parent),
                str(Path(__file__).resolve().parents[3] / "src")]

from org import ORG, REPOSITORIES  # noqa: E402

from repo_memory import tools  # noqa: E402
from repo_memory.auth import VerifiedSession  # noqa: E402
from repo_memory.loader import assertion_from_dict  # noqa: E402
from repo_memory.models import Scope  # noqa: E402

SESSION = VerifiedSession(
    subject="study-agent", authenticated_at=datetime(2026, 1, 1, tzinfo=UTC), method="study")


class Directory:
    def grants_for(self, subject: str) -> tuple[str, ...]:
        return ("doc://",)


def load(path: Path) -> tuple[datetime, tuple]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return (datetime.fromisoformat(raw["when"]),
            tuple(assertion_from_dict(a) for a in raw["assertions"]))


def search(path: Path, task: str, repository: str) -> dict[str, Any]:
    when, assertions = load(path)
    if repository not in REPOSITORIES:
        return {"error": {"code": "unknown_repository", "known": sorted(REPOSITORIES)}}
    scope = Scope(organization=ORG, domain=REPOSITORIES[repository][0], repository=repository)
    try:
        return tools.memory_search(SESSION, Directory(), assertions, task, scope, when=when)
    except tools.ToolError as exc:
        return exc.to_dict()


def get(path: Path, assertion_id: str) -> dict[str, Any]:
    try:
        return tools.memory_get(SESSION, Directory(), load(path)[1], assertion_id)
    except tools.ToolError as exc:
        return exc.to_dict()


def main() -> None:
    from mcp.server.mcpserver import MCPServer

    path = Path(sys.argv[1])
    server = MCPServer("company-memory")

    @server.tool(description="Company rules in force for a task in a repository.")
    def memory_search(task: str, repository: str) -> dict[str, Any]:
        return search(path, task, repository)

    @server.tool(description="One company rule by ID, including replaced ones.")
    def memory_get(assertion_id: str) -> dict[str, Any]:
        return get(path, assertion_id)

    server.run()


if __name__ == "__main__":
    main()
