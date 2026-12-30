"""Claude Code adapter for ``collect.py`` (issue #43). One request per process.

    python collect.py prepare OUT --cases CASES.jsonl --model claude-sonnet-5-6 \\
        --settings '{"effort": "medium", "max_tokens": 2048}' \\
        --worker-command '["/abs/python", "/abs/adapter_claude_code.py", "/abs/claude"]'

It runs ``claude -p`` under the login already stored on this computer. It never
reads that login, and it removes every variable that could select another
credential, provider, model or effort. Naming the ``claude`` executable in the
worker command puts it under the manifest's hash, so an update stops the run.

What Claude Code lets this adapter fix: model, effort, output limit, no tools,
no MCP servers, no settings files, no project or user instructions, no saved
session, no retries. ``--max-budget-usd`` is set below the price of any request:
the first request always completes, and Claude Code then stops instead of
sending the follow-up it would otherwise send after a cut-off or refused answer.
Every completed row therefore ends in ``error_max_budget_usd``; that is expected.

What it cannot fix: Claude Code adds a one-line identity and an environment note
(working directory, operating system, date, model name, general cautions) to
every request, and does not report the request it sent. Both are the same for
every arm. PROTOCOL.md, "Running through Claude Code", records this.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SETTINGS = {"effort", "max_tokens"}
KEEP = {"CLAUDE_CONFIG_DIR", "CLAUDE_CODE_GIT_BASH_PATH"}
ONE_REQUEST_BUDGET = "0.000001"
MARGIN_SECONDS = 10  # end claude before the collector ends this process


def command(claude: str, model: str, effort: str) -> list[str]:
    return [
        claude,
        "-p",
        *("--model", model),
        *("--effort", effort),
        *("--system-prompt", ""),
        *("--tools", ""),
        *("--setting-sources", ""),
        *("--max-turns", "1"),
        *("--max-budget-usd", ONE_REQUEST_BUDGET),
        *("--output-format", "stream-json"),
        "--verbose",
        "--safe-mode",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--no-session-persistence",
    ]


def overrides(max_tokens: int) -> dict[str, str]:
    return {
        "CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(max_tokens),
        "CLAUDE_CODE_MAX_RETRIES": "0",
        "CLAUDE_CODE_DISABLE_NONSTREAMING_FALLBACK": "1",
        "CLAUDE_CODE_DISABLE_REFUSAL_FALLBACK": "1",
        "CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK": "1",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1",
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "CLAUDE_CODE_DISABLE_TERMINAL_TITLE": "1",
        "DISABLE_PROMPT_CACHING": "1",
    }


def environment(max_tokens: int) -> dict[str, str]:
    """This process's environment without anything that could redirect the run."""

    kept = {
        name: value
        for name, value in os.environ.items()
        if name in KEEP
        or not name.upper().startswith(("ANTHROPIC", "CLAUDE", "MAX_THINKING", "DISABLE_"))
    }
    return kept | overrides(max_tokens)


def working_directory() -> Path:
    """One fixed, empty directory, because its path is part of every request."""

    path = Path(tempfile.gettempdir()) / "distractor-empty"
    path.mkdir(exist_ok=True)
    if any(path.iterdir()):
        raise RuntimeError(f"{path} must be empty")
    return path


def interpret(stdout: str) -> dict:
    """Reduce Claude Code's event stream to the collector's worker contract."""

    events = [json.loads(line) for line in stdout.splitlines() if line.startswith("{")]
    init = next((e for e in events if e.get("subtype") == "init"), {})
    final = next((e for e in reversed(events) if e.get("type") == "result"), None)
    # Claude Code words its own errors as messages from the model "<synthetic>".
    messages = [
        e["message"]
        for e in events
        if e.get("type") == "assistant" and e["message"]["model"] != "<synthetic>"
    ]
    models = {m["model"] for m in messages}
    result = {
        "answer": None,
        "model": ", ".join(sorted(models)) or None,
        # Not "usage": that field is zero when the budget ends the run.
        "usage": final and final.get("modelUsage"),
        "stop_reason": final and final.get("stop_reason"),
        "error": None,
        "list_price_usd": final and final.get("total_cost_usd"),
        "claude_code_version": init.get("claude_code_version"),
        "credential_source": init.get("apiKeySource"),
        "tools": init.get("tools"),
    }
    if final is None:
        result["error"] = "no result event"
    elif final.get("num_turns") != 1:
        result["error"] = f"expected one request, saw {final.get('num_turns')} turns"
    elif init.get("tools") or init.get("mcp_servers"):
        result["error"] = "tools were available"
    elif final.get("terminal_reason") not in ("completed", "budget_exhausted"):
        result["error"] = str(final.get("result") or final.get("terminal_reason"))
    elif result["stop_reason"] == "end_turn":
        result["answer"] = "".join(
            block["text"]
            for message in messages
            for block in message["content"]
            if block["type"] == "text"
        )
    return result


def call(request: dict, claude: str, env: dict[str, str]) -> dict:
    argv = command(claude, request["model"], request["settings"]["effort"])
    try:
        done = subprocess.run(
            argv,
            input=request["prompt"].encode(),
            capture_output=True,
            cwd=working_directory(),
            env=env,
            timeout=request["timeout_seconds"] - MARGIN_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return {"answer": None, "error": "claude timed out", "argv": argv}
    stdout = done.stdout.decode("utf-8", "replace")
    return {
        **interpret(stdout),
        "argv": argv,
        "environment": overrides(request["settings"]["max_tokens"]),
        "claude_exit_code": done.returncode,
        "claude_stderr": done.stderr.decode("utf-8", "replace"),
        "provider_response": stdout,
    }


def main() -> None:
    (claude,) = sys.argv[1:]
    if Path(claude).suffix.lower() in (".cmd", ".bat", ".ps1"):
        raise SystemExit("name the claude executable itself, not a wrapper script")
    request = json.load(sys.stdin)
    if set(request["settings"]) != SETTINGS:
        raise SystemExit(f"settings must be exactly {sorted(SETTINGS)}")
    json.dump(call(request, claude, environment(request["settings"]["max_tokens"])), sys.stdout)


if __name__ == "__main__":
    main()
