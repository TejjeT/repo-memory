"""Score a finished repository with the case's hidden check. No model involved.

The check runs the agent's code. Run it only where the agent itself was allowed
to run code; the subprocess has a timeout but is not a sandbox.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from cases import Case

#: Every assigned trial ends in exactly one of these. Only ``correct`` passes.
OUTCOMES = ("correct", "wrong_rule", "missed_rule", "broken", "incomplete")


def score(case: Case, repo: Path, timeout: float = 20.0) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "check.py"
        script.write_text(case.check, encoding="utf-8")
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(repo.resolve()),
               "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            done = subprocess.run([sys.executable, str(script)], cwd=tmp, env=env, timeout=timeout,
                                  capture_output=True, text=True, check=False)
            result = json.loads(done.stdout.strip().splitlines()[-1])
        except (subprocess.TimeoutExpired, IndexError, json.JSONDecodeError):
            return "broken"
    if done.returncode != 0 or not isinstance(result, dict) or not result.get("task"):
        return "broken"
    if result.get("current"):
        return "correct"
    return "wrong_rule" if result.get("wrong_rule") else "missed_rule"
