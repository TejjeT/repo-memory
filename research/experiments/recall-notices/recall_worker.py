"""One agent task in the Claude Code signed in on this computer: ``recall_worker.py CLAUDE``.

The prompt arrives on stdin and the working folder is the agent's. The agent has
file tools only, confined to that folder: no shell, so it cannot run code or open
the study's answers. Personal settings, memory, plugins and other MCP servers are
left out. Adapted from the company memory study's worker (pull request 55).

Exit codes: 0 finished, 75 pause the batch (sign-in, usage limit, service down),
anything else a failed task.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

MODEL = "claude-sonnet-5-6"
EFFORT = "medium"
TASK_CAP_USD = 0.75
PAUSE = 75
KEEP = {"CLAUDE_CONFIG_DIR", "CLAUDE_CODE_GIT_BASH_PATH"}
OVERRIDES = {
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    "CLAUDE_CODE_DISABLE_TERMINAL_TITLE": "1",
    "CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK": "1",
}


def command(claude: str, folder: Path, mcp_config: str | None) -> list[str]:
    argv = [claude, "-p", "--model", MODEL, "--effort", EFFORT, "--restricted",
            "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
            "--tools", "Read,Edit,Write,Glob,Grep", "--permission-mode", "acceptEdits",
            "--permission-prompts", "none", "--max-budget-usd", str(TASK_CAP_USD),
            "--output-format", "stream-json", "--verbose",
            # Restricted mode does not load AGENTS.md.
            "--append-system-prompt", (folder / "AGENTS.md").read_text(encoding="utf-8")]
    if mcp_config:
        argv += ["--mcp-config", mcp_config,
                 "--allowedTools", "mcp__company-memory__memory_search"]
    return argv


def environment() -> dict[str, str]:
    kept = {k: v for k, v in os.environ.items() if k in KEEP or not k.upper().startswith(
        ("ANTHROPIC", "CLAUDE", "MAX_THINKING", "DISABLE_"))}
    return kept | OVERRIDES


def events(stdout: str) -> list[dict]:
    return [json.loads(line) for line in stdout.splitlines() if line.startswith("{")]


def outcome(stdout: str, memory_expected: bool) -> tuple[int, dict]:
    """Exit code and usage record from Claude Code's event stream."""
    seen = events(stdout)
    init = next((e for e in seen if e.get("subtype") == "init"), {})
    final = next((e for e in reversed(seen) if e.get("type") == "result"), None)
    usage = {"cost_usd": final and final.get("total_cost_usd"),
             "models": sorted((final or {}).get("modelUsage") or {}),
             "turns": final and final.get("num_turns"),
             "version": init.get("claude_code_version"),
             "credential_source": init.get("apiKeySource"),
             "ended": final and final.get("subtype")}
    connected = [s["name"] for s in init.get("mcp_servers", []) if s.get("status") == "connected"]
    if memory_expected != ("company-memory" in connected):
        return PAUSE, usage | {"error": "memory server state is not what this stage needs"}
    if final is None:
        return PAUSE, usage | {"error": "no result from Claude Code"}
    if final.get("is_error") and final.get("subtype") == "success":
        return PAUSE, usage | {"error": str(final.get("result"))[:500]}
    return 0, usage


def main() -> None:
    (claude,) = sys.argv[1:]
    mcp_config = os.environ.get("RECALL_MCP_CONFIG")
    folder = Path.cwd()
    done = subprocess.run(command(claude, folder, mcp_config), input=sys.stdin.read(), cwd=folder,
                          env=environment(), capture_output=True, text=True, encoding="utf-8",
                          check=False)
    sys.stderr.write(done.stderr)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(done.stdout)
    code, usage = outcome(done.stdout, bool(mcp_config))
    Path(os.environ["RECALL_USAGE_FILE"]).write_text(json.dumps(usage), encoding="utf-8")
    raise SystemExit(code)


if __name__ == "__main__":
    main()
