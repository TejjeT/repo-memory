"""Worker for ``run.py``: one trial in the Claude Code signed in on this computer.

    python run.py run OUT --stop-usd 100 \\
        --worker-command '["/abs/python", "/abs/worker_claude_code.py", "/abs/claude"]'

The agent gets file tools only, confined to its trial folder, so it cannot open
the study's answers. It has no shell and cannot run code. The memory server runs
outside its reach. Personal settings, memory, plugins and MCP servers are left out.

Exit codes: 0 finished, 75 pause the batch (sign-in, usage limit, or the service
is down), anything else a failed trial.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

MODEL = "claude-sonnet-5-6"
EFFORT = "medium"
TRIAL_BUDGET_USD = "2.00"
PAUSE = 75
FILE_TOOLS = "Read,Edit,Write,Glob,Grep"
KEEP = {"CLAUDE_CONFIG_DIR", "CLAUDE_CODE_GIT_BASH_PATH"}
OVERRIDES = {
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    "CLAUDE_CODE_DISABLE_TERMINAL_TITLE": "1",
    "CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK": "1",
}


def command(claude: str, repo: Path, mcp_config: str | None, shared=()) -> list[str]:
    sources = [str(p) for p in (repo.parent / "records", repo.parent / "context") if p.is_dir()]
    sources += [str(p) for p in shared]
    argv = [claude, "-p", "--model", MODEL, "--effort", EFFORT, "--restricted",
            "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
            "--tools", FILE_TOOLS, "--permission-mode", "acceptEdits",
            "--permission-prompts", "none", "--max-budget-usd", TRIAL_BUDGET_USD,
            "--output-format", "stream-json", "--verbose",
            # Restricted mode does not load AGENTS.md, so pass its text to every arm.
            "--append-system-prompt", (repo / "AGENTS.md").read_text(encoding="utf-8")]
    if mcp_config:
        argv += ["--mcp-config", mcp_config, "--allowedTools",
                 "mcp__company-memory__memory_search,mcp__company-memory__memory_get"]
    if sources:
        argv += ["--add-dir", *sources]
    return argv


def environment() -> dict[str, str]:
    """This environment without anything that could redirect the run or add billing."""
    kept = {k: v for k, v in os.environ.items() if k in KEEP or not k.upper().startswith(
        ("ANTHROPIC", "CLAUDE", "MAX_THINKING", "DISABLE_"))}
    return kept | OVERRIDES


def outcome(stdout: str, memory_expected: bool) -> tuple[int, dict]:
    """Exit code and usage record from Claude Code's event stream."""
    events = [json.loads(line) for line in stdout.splitlines() if line.startswith("{")]
    init = next((e for e in events if e.get("subtype") == "init"), {})
    final = next((e for e in reversed(events) if e.get("type") == "result"), None)
    calls = [b["name"] for e in events if e.get("type") == "assistant"
             for b in e["message"]["content"] if b.get("type") == "tool_use"]
    usage = {"cost_usd": final and final.get("total_cost_usd"),
             "models": sorted((final or {}).get("modelUsage") or {}),
             "turns": final and final.get("num_turns"), "tool_calls": calls,
             "claude_code_version": init.get("claude_code_version"),
             "credential_source": init.get("apiKeySource"),
             "reason": final and final.get("terminal_reason")}
    connected = [s["name"] for s in init.get("mcp_servers", []) if s.get("status") == "connected"]
    if memory_expected != ("company-memory" in connected):
        return PAUSE, usage | {"error": "memory server state is not what this arm needs"}
    if final is None:
        return PAUSE, usage | {"error": "no result from Claude Code"}
    if final.get("is_error") and final.get("subtype") == "success":
        return PAUSE, usage | {"error": str(final.get("result"))[:500]}
    return 0, usage


def call(claude: str, repo: Path, prompt: str, mcp_config: str | None,
         env: dict[str, str], shared=()) -> tuple[int, dict, str]:
    done = subprocess.run(command(claude, repo, mcp_config, shared), input=prompt, cwd=repo,
                          env=env, capture_output=True, text=True, encoding="utf-8", check=False)
    sys.stderr.write(done.stderr)
    code, usage = outcome(done.stdout, bool(mcp_config))
    return code, usage, done.stdout


def main() -> None:
    (claude,) = sys.argv[1:]
    code, usage, stdout = call(claude, Path.cwd(), sys.stdin.read(),
                               os.environ.get("ORG_MCP_CONFIG"), environment(),
                               json.loads(os.environ.get("ORG_SOURCES", "[]")))
    sys.stdout.write(stdout)
    Path(os.environ["ORG_USAGE_FILE"]).write_text(json.dumps(usage), encoding="utf-8")
    raise SystemExit(code)


if __name__ == "__main__":
    main()
