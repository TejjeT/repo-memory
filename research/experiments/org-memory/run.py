"""Prepare, run and score a batch.

    python run.py prepare OUT --repeats 2 --seed 1 [--lag-days 90 --kinds change]
    python run.py run OUT --worker-command '["/path/to/worker"]' [--timeout 600]
    python run.py score OUT

``run`` starts one process per trial in the trial's repository folder with the
task on stdin. It contains no model client and no credentials: the worker
command decides what is called and what it costs. The worker may write
``{"cost_usd": 0.0, "input_tokens": 0, "output_tokens": 0}`` to the file named
by ``ORG_USAGE_FILE``. A trial that has started is never run again.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import subprocess
import time
from pathlib import Path

from cases import BY_ID, CASES
from score import score
from workspace import ARMS, HERE, build

FROZEN = ("org.py", "cases.py", "workspace.py", "memory_server.py", "score.py", "run.py",
          "analyze.py", "PROTOCOL.md")


def hashes() -> dict[str, str]:
    return {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in FROZEN}


def _dump(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8")


def prepare(out: Path, *, repeats: int, seed: int, arms=ARMS, kinds=None, lag_days: int = 0,
            background: int = 150) -> dict:
    if out.exists():
        raise SystemExit(f"{out} exists; choose a new folder")
    chosen = [c for c in CASES if kinds is None or c.kind in kinds]
    schedule = [(c.id, arm, i) for c in chosen for arm in arms for i in range(repeats)]
    random.Random(seed).shuffle(schedule)
    trials = []
    for n, (case_id, arm, i) in enumerate(schedule):
        name = f"t{n:04d}"
        build(BY_ID[case_id], arm, out / "work" / name, out / "private" / name,
              lag_days=lag_days, background=background)
        trials.append({"trial": name, "case": case_id, "arm": arm, "repeat": i})
    manifest = {"seed": seed, "repeats": repeats, "lag_days": lag_days, "background": background,
                "files": hashes(), "trials": trials}
    _dump(out / "manifest.json", manifest)
    return manifest


def _load(out: Path) -> dict:
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    if manifest["files"] != hashes():
        raise SystemExit("study files changed since prepare; prepare a new batch")
    return manifest


def run(out: Path, command: list[str], timeout: float) -> None:
    for t in _load(out)["trials"]:
        case, private = BY_ID[t["case"]], out / "private" / t["trial"]
        receipt = private / "receipt.json"
        if receipt.exists():
            continue
        _dump(receipt, {"state": "started"})
        usage = (private / "usage.json").resolve()
        env = {**os.environ, "ORG_USAGE_FILE": str(usage)}
        start = time.monotonic()
        try:
            done = subprocess.run(command, cwd=out / "work" / t["trial"] / case.repository,
                                  input=case.prompt, text=True, capture_output=True, env=env,
                                  timeout=timeout, check=False)
            state = "finished" if done.returncode == 0 else "failed"
            (private / "stdout.txt").write_text(done.stdout, encoding="utf-8")
            (private / "stderr.txt").write_text(done.stderr, encoding="utf-8")
        except subprocess.TimeoutExpired:
            state = "timeout"
        _dump(receipt, {"state": state, "seconds": round(time.monotonic() - start, 3)})


def score_all(out: Path) -> list[dict]:
    rows = []
    for t in _load(out)["trials"]:
        case, private = BY_ID[t["case"]], out / "private" / t["trial"]
        path = private / "receipt.json"
        receipt = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        outcome = "incomplete"
        if receipt.get("state") == "finished":
            outcome = score(case, out / "work" / t["trial"] / case.repository)
        usage = private / "usage.json"
        cost = json.loads(usage.read_text(encoding="utf-8")) if usage.exists() else {}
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
    p.add_argument("--kinds", nargs="+", choices=sorted({c.kind for c in CASES}))
    p.add_argument("--lag-days", type=int, default=0)
    p.add_argument("--background", type=int, default=150)
    p = sub.add_parser("run")
    p.add_argument("out", type=Path)
    p.add_argument("--worker-command", type=json.loads, required=True)
    p.add_argument("--timeout", type=float, default=600)
    p = sub.add_parser("score")
    p.add_argument("out", type=Path)
    a = parser.parse_args()
    if a.action == "prepare":
        made = prepare(a.out, repeats=a.repeats, seed=a.seed, arms=a.arms, kinds=a.kinds,
                       lag_days=a.lag_days, background=a.background)
        print(f"{len(made['trials'])} trials prepared")
    elif a.action == "run":
        run(a.out, a.worker_command, a.timeout)
    else:
        from analyze import report
        print(report(score_all(a.out)))


if __name__ == "__main__":
    main()
