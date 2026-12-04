"""Collector for the distractor experiment (issue #43). DRAFT; no model is bundled.

    python collect.py prepare OUT --cases CASES.jsonl --model NAME \\
        --worker-command '["/abs/python", "/abs/adapter.py"]' [--schedule-seed N] [--timeout S]
    python collect.py run OUT [--limit N]
    python collect.py score OUT

The worker command is a provider adapter supplied by the operator. For each
scheduled case it is started once, receives one JSON object on stdin,

    {"case_id": "...", "prompt": "..."}

and must print one JSON object on stdout,

    {"answer": "...", "model": "<provider-reported model or null>", "usage": {...} or null}

Credentials stay in the adapter's own environment, never in argv or in files
written here. Evidence rules (PROTOCOL.md): the manifest freezes inputs before
collection; every case is attempted at most once, in the recorded random order;
a receipt is written when the response is captured and never afterwards; a case
started without a receipt is incomplete and counts as no response; inputs or
code that change after ``prepare`` stop collection and scoring.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import random
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CODE = {
    "collect.py": HERE / "collect.py",
    "cases.py": HERE / "cases.py",
    "score.py": HERE / "score.py",
    "ablation.py": HERE.parent / "delivery-ablation" / "ablation.py",
    "policy.py": ROOT / "src" / "repo_memory" / "policy.py",
}
FROZEN = ("cases.jsonl", "prompts.jsonl", "schedule.json")
PROMPT = (
    "You are given engineering documents retrieved for a question. Use only these\n"
    "documents. Answer with the requested values only, with no other words.\n\n"
    "{instruction}Documents:\n{documents}\n\nQuestion: {question}"
)


def now() -> str:
    return datetime.now(UTC).isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_hash(path: Path) -> str:
    return sha256(path.read_bytes())


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def write_new(path: Path, text: str) -> None:
    """Write a file that must not exist yet, atomically."""

    if path.exists():
        raise FileExistsError(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def render(case: dict) -> str:
    lines = []
    for number, document in enumerate(case["delivered_documents"], start=1):
        metadata = json.dumps(document["metadata"], sort_keys=True)
        lines.append(f"[{number}] {document['text']}\n    metadata: {metadata}")
    documents = "\n".join(lines)
    instruction = f"{case['instruction']}\n\n" if case.get("instruction") else ""
    return PROMPT.format(instruction=instruction, documents=documents, question=case["question"])


def _git(*args: str) -> str:
    try:
        return subprocess.run(
            ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def prepare(out: Path, cases_path: Path, model: str, worker: list[str], seed: int, timeout: int):
    if out.exists():
        raise SystemExit(f"{out} exists; a study directory is never reused")
    if not worker or not Path(worker[0]).is_absolute():
        raise SystemExit("worker command must be a JSON list starting with an absolute path")
    cases = read_jsonl(cases_path)
    ids = [case["case_id"] for case in cases]
    if len(set(ids)) != len(ids):
        raise SystemExit("duplicate case_id in cases")
    out.mkdir(parents=True)
    (out / "receipts").mkdir()
    (out / "started").mkdir()
    write_new(out / "cases.jsonl", cases_path.read_text(encoding="utf-8"))
    write_new(
        out / "prompts.jsonl",
        "".join(
            json.dumps({"case_id": case["case_id"], "prompt": render(case)}) + "\n"
            for case in cases
        ),
    )
    schedule = sorted(ids)
    random.Random(seed).shuffle(schedule)
    write_new(out / "schedule.json", json.dumps(schedule, indent=1) + "\n")
    manifest = {
        "study": "distractor (#43)",
        "prepared_at": now(),
        "git_revision": _git("rev-parse", "HEAD"),
        "git_dirty": bool(_git("status", "--porcelain")),
        "python": platform.python_version(),
        "model": model,
        "worker_command": worker,
        "timeout_seconds": timeout,
        "schedule_seed": seed,
        "cases": len(ids),
        "frozen": {name: file_hash(out / name) for name in FROZEN},
        "code": {name: file_hash(path) for name, path in CODE.items()},
    }
    text = json.dumps(manifest, indent=1, sort_keys=True) + "\n"
    write_new(out / "manifest.json", text)
    write_new(out / "manifest.sha256", sha256(text.encode()) + "\n")
    return manifest


def verify(out: Path) -> tuple[dict, str]:
    """Return the manifest and its hash, refusing any drift since prepare."""

    text = (out / "manifest.json").read_text(encoding="utf-8")
    digest = sha256(text.encode())
    if digest != (out / "manifest.sha256").read_text(encoding="utf-8").strip():
        raise SystemExit("manifest changed after prepare")
    manifest = json.loads(text)
    drift = [n for n, h in manifest["frozen"].items() if file_hash(out / n) != h]
    drift += [n for n, h in manifest["code"].items() if file_hash(CODE[n]) != h]
    if drift:
        raise SystemExit(f"inputs or code changed since prepare: {', '.join(sorted(drift))}")
    return manifest, digest


def run(out: Path, limit: int | None = None) -> dict:
    manifest, digest = verify(out)
    prompts = {row["case_id"]: row["prompt"] for row in read_jsonl(out / "prompts.jsonl")}
    schedule = json.loads((out / "schedule.json").read_text(encoding="utf-8"))
    attempted = 0
    for case_id in schedule:
        if limit is not None and attempted >= limit:
            break
        if (out / "started" / case_id).exists():
            continue  # issued before: either receipted or incomplete, never re-run
        attempted += 1
        request = json.dumps({"case_id": case_id, "prompt": prompts[case_id]}).encode()
        write_new(out / "started" / case_id, now() + "\n")
        started = now()
        try:
            done = subprocess.run(
                manifest["worker_command"],
                input=request,
                capture_output=True,
                timeout=manifest["timeout_seconds"],
            )
            stdout, stderr, code, timed_out = done.stdout, done.stderr, done.returncode, False
        except subprocess.TimeoutExpired as expired:
            stdout, stderr = expired.stdout or b"", expired.stderr or b""
            code, timed_out = None, True
        parsed = None
        if code == 0:
            try:
                parsed = json.loads(stdout)
            except (ValueError, UnicodeDecodeError):
                parsed = None
        receipt = {
            "case_id": case_id,
            "manifest_sha256": digest,
            "request_sha256": sha256(request),
            "started_at": started,
            "captured_at": now(),
            "exit_code": code,
            "timed_out": timed_out,
            "stdout": stdout.decode("utf-8", "replace"),
            "stderr_sha256": sha256(stderr),
            "answer": parsed.get("answer") if isinstance(parsed, dict) else None,
            "model_reported": parsed.get("model") if isinstance(parsed, dict) else None,
            "usage": parsed.get("usage") if isinstance(parsed, dict) else None,
        }
        write_new(out / "receipts" / f"{case_id}.json", json.dumps(receipt, indent=1) + "\n")
    return {"attempted": attempted}


def _load_scorer():
    spec = importlib.util.spec_from_file_location("distractor_score", CODE["score.py"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def score(out: Path) -> dict:
    manifest, digest = verify(out)
    cases = read_jsonl(out / "cases.jsonl")
    responses, incomplete, foreign = [], 0, 0
    for case in cases:
        receipt_path = out / "receipts" / f"{case['case_id']}.json"
        if not receipt_path.exists():
            incomplete += (out / "started" / case["case_id"]).exists()
            continue
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if receipt["manifest_sha256"] != digest:
            foreign += 1
            continue
        if receipt["answer"] is not None:
            responses.append({"case_id": case["case_id"], "answer": receipt["answer"]})
    report = _load_scorer().score(cases, responses)
    report["collection"] = {
        "assigned": len(cases),
        "receipted": sum(1 for _ in (out / "receipts").glob("*.json")),
        "incomplete": incomplete,
        "never_issued": len(cases) - len(list((out / "started").iterdir())),
        "receipts_from_another_manifest": foreign,
        "model_declared": manifest["model"],
    }
    return report


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("out", type=Path)
    p.add_argument("--cases", type=Path, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--worker-command", required=True, help="JSON list, absolute paths")
    p.add_argument("--schedule-seed", type=int, default=20261204)
    p.add_argument("--timeout", type=int, default=120)
    r = sub.add_parser("run")
    r.add_argument("out", type=Path)
    r.add_argument("--limit", type=int)
    s = sub.add_parser("score")
    s.add_argument("out", type=Path)
    args = parser.parse_args(argv)
    if args.command == "prepare":
        worker = json.loads(args.worker_command)
        result = prepare(args.out, args.cases, args.model, worker, args.schedule_seed, args.timeout)
    elif args.command == "run":
        result = run(args.out, args.limit)
    else:
        result = score(args.out)
    json.dump(result, sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
