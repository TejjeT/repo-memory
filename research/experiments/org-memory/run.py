"""Prepare, run and score a batch.

    python run.py prepare OUT --set pilot-2 --background 1000 --repeats 2 --seed 2
    python run.py run OUT --worker-command '["/path/to/worker"]' --stop-usd 100
    python run.py score OUT

``run`` starts one process per trial in the trial's repository folder with the
task on stdin. It contains no model client and no credentials: the worker
command decides what is called and what it costs. The worker may write
``{"cost_usd": 0.0, "input_tokens": 0, "output_tokens": 0}`` to the file named
by ``ORG_USAGE_FILE``. ``ORG_MCP_CONFIG`` names the memory server's config in the
arm that has one.

A trial that reached the agent is never run again. A worker that exits with 75
pauses the batch (for example at a usage limit): that attempt is kept on record,
its folder is rebuilt, and the next ``run`` starts it afresh. ``--stop-usd`` stops
before the next trial once the recorded cost reaches the limit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import subprocess
import time
from pathlib import Path

from hard_cases import BY_ID, SETS
from score import score
from workspace import ARMS, HERE, build

FROZEN = ("org.py", "cases.py", "hard_org.py", "hard_cases.py", "workspace.py",
          "memory_server.py", "score.py", "run.py", "analyze.py",
          "worker_claude_code.py", "PROTOCOL.md")
PAUSE = 75


def hashes() -> dict[str, str]:
    return {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in FROZEN}


def _dump(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8")


def prepare(out: Path, *, repeats: int, seed: int, arms=ARMS, kinds=None, lag_days: int = 0,
            background: int = 150, cases: str = "pilot-1") -> dict:
    if out.exists():
        raise SystemExit(f"{out} exists; choose a new folder")
    chosen = [c for c in SETS[cases] if kinds is None or c.kind in kinds]
    schedule = [(c.id, arm, i) for c in chosen for arm in arms for i in range(repeats)]
    random.Random(seed).shuffle(schedule)
    trials = []
    for n, (case_id, arm, i) in enumerate(schedule):
        name = f"t{n:04d}"
        build(BY_ID[case_id], arm, out / "work" / name, out / "private" / name,
              lag_days=lag_days, background=background)
        trials.append({"trial": name, "case": case_id, "arm": arm, "repeat": i})
    manifest = {"set": cases, "seed": seed, "repeats": repeats, "lag_days": lag_days,
                "background": background, "files": hashes(), "trials": trials}
    _dump(out / "manifest.json", manifest)
    return manifest


def _load(out: Path) -> dict:
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    if manifest["files"] != hashes():
        raise SystemExit("study files changed since prepare; prepare a new batch")
    return manifest


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def spent(out: Path) -> float:
    """Recorded cost of the batch, paused attempts included."""
    total = 0.0
    for t in _load(out)["trials"]:
        private = out / "private" / t["trial"]
        total += _read(private / "usage.json").get("cost_usd") or 0
        total += sum(a.get("cost_usd") or 0
                     for a in _read(private / "receipt.json").get("paused_attempts", []))
    return total


def run(out: Path, command: list[str], timeout: float, stop_usd: float | None = None) -> str:
    """Run what is left. Returns ``done``, ``paused`` or ``budget``."""
    manifest = _load(out)
    for t in manifest["trials"]:
        case, private = BY_ID[t["case"]], out / "private" / t["trial"]
        receipt, usage = private / "receipt.json", (private / "usage.json").resolve()
        before = _read(receipt)
        if before and before["state"] != "paused":
            continue
        if stop_usd is not None and spent(out) >= stop_usd:
            return "budget"
        attempts = before.get("paused_attempts", [])
        _dump(receipt, {"state": "started", "paused_attempts": attempts})
        env = {k: v for k, v in os.environ.items() if k != "ORG_MCP_CONFIG"}
        env["ORG_USAGE_FILE"] = str(usage)
        if (private / "mcp.json").exists():
            env["ORG_MCP_CONFIG"] = str((private / "mcp.json").resolve())
        work = out / "work" / t["trial"]
        start = time.monotonic()
        try:
            done = subprocess.run(command, cwd=work / case.repository, input=case.prompt,
                                  text=True, capture_output=True, env=env, timeout=timeout,
                                  check=False)
            state = {0: "finished", PAUSE: "paused"}.get(done.returncode, "failed")
            (private / "stdout.txt").write_text(done.stdout, encoding="utf-8")
            (private / "stderr.txt").write_text(done.stderr, encoding="utf-8")
        except subprocess.TimeoutExpired:
            state = "timeout"
        seconds = round(time.monotonic() - start, 3)
        if state == "paused":
            attempts = [*attempts, {**_read(usage), "seconds": seconds}]
            usage.unlink(missing_ok=True)
            shutil.rmtree(work)
            build(case, t["arm"], work, private, lag_days=manifest["lag_days"],
                  background=manifest["background"])
        _dump(receipt, {"state": state, "seconds": seconds, "paused_attempts": attempts})
        if state == "paused":
            return "paused"
    return "done"


def score_all(out: Path) -> list[dict]:
    rows = []
    for t in _load(out)["trials"]:
        case, private = BY_ID[t["case"]], out / "private" / t["trial"]
        receipt = _read(private / "receipt.json")
        outcome = "incomplete"
        if receipt.get("state") == "finished":
            outcome = score(case, out / "work" / t["trial"] / case.repository)
        cost = _read(private / "usage.json")
        rows.append({**t, "kind": case.kind, "outcome": outcome,
                     "seconds": receipt.get("seconds"), "cost_usd": cost.get("cost_usd")})
    _dump(out / "results.json", rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("out", type=Path)
    p.add_argument("--repeats", type=int, required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--arms", nargs="+", choices=ARMS, default=list(ARMS))
    p.add_argument("--kinds", nargs="+", choices=sorted({c.kind for c in BY_ID.values()}))
    p.add_argument("--lag-days", type=int, default=0)
    p.add_argument("--background", type=int, default=150)
    p.add_argument("--set", dest="cases", choices=sorted(SETS), default="pilot-1")
    p = sub.add_parser("run")
    p.add_argument("out", type=Path)
    p.add_argument("--worker-command", type=json.loads, required=True)
    p.add_argument("--timeout", type=float, default=600)
    p.add_argument("--stop-usd", type=float, required=True)
    p = sub.add_parser("score")
    p.add_argument("out", type=Path)
    a = parser.parse_args()
    if a.action == "prepare":
        made = prepare(a.out, repeats=a.repeats, seed=a.seed, arms=a.arms, kinds=a.kinds,
                       lag_days=a.lag_days, background=a.background, cases=a.cases)
        print(f"{len(made['trials'])} trials prepared")
    elif a.action == "run":
        ended = run(a.out, a.worker_command, a.timeout, a.stop_usd)
        print(f"{ended}: ${spent(a.out):.2f} recorded so far")
    else:
        from analyze import report
        print(report(score_all(a.out)))


if __name__ == "__main__":
    main()
