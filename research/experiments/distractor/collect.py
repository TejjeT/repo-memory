"""Collector for the distractor experiment (issue #43).

    python collect.py prepare OUT --cases CASES.jsonl --model NAME \\
        --settings '{"effort": "medium", "max_tokens": 2048}' \\
        --worker-command '["/abs/python", "/abs/adapter.py", ...]' [--schedule-seed N] [--timeout S]
    python collect.py run OUT [--limit N]
    python collect.py score OUT
    python collect.py gate OUT

The worker command is a provider adapter (``adapter_claude_code.py`` is one). For
each scheduled case it is started once, receives one JSON object on stdin,

    {"case_id": "...", "prompt": "...", "model": "...", "settings": {...},
     "timeout_seconds": N}

and must print one JSON object on stdout,

    {"answer": "..." or null, "model": "<provider-reported model or null>",
     "usage": {...} or null, "stop_reason": "..." or null, "error": "..." or null,
     "provider_response": "<raw output>"}

Any further fields are kept in the receipt. ``answer`` is null when the provider
did not finish an answer; ``stop_reason`` or ``error`` says why. Model and
settings are frozen in the manifest and passed through, so the adapter holds no
configuration of its own.

Credentials stay in the adapter's own environment, never in argv or in files
written here; adapters must not print them. Evidence rules (PROTOCOL.md): the
manifest freezes inputs, code and every file named in the worker command before
collection; every case is attempted at most once, in the recorded random order;
a receipt is written when the response is captured and never afterwards; a case
started without a receipt is incomplete and counts as no response; inputs or
code that change after ``prepare`` stop collection and scoring.

Two failed calls in a row (timeout, provider error or worker failure) stop the
run, so that a usage limit or an outage does not use up the remaining cases.
Running it again continues with cases not yet issued.

``gate`` applies the pilot gate of PROTOCOL.md and exits 1 if it fails.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CODE = {
    "collect.py": HERE / "collect.py",
    "cases.py": HERE / "cases.py",
    "documents.py": HERE / "documents.py",
    "score.py": HERE / "score.py",
    "analyze.py": HERE / "analyze.py",
    "PROTOCOL.md": HERE / "PROTOCOL.md",
    "ablation.py": HERE.parent / "delivery-ablation" / "ablation.py",
    "policy.py": ROOT / "src" / "repo_memory" / "policy.py",
}
FROZEN = ("cases.jsonl", "prompts.jsonl", "schedule.json")
# Pilot gate limits (PROTOCOL.md, "Pilot and freeze gate").
MAX_FORMAT_ERROR_RATE = 0.05
MAX_HARNESS_FAILURES = 1
MAX_CONTROL_ERROR_SPREAD = 1
STOP_AFTER_FAILED_CALLS = 2
FAILED_CALLS = ("timeout", "worker-failed", "provider-error")
HARNESS_OUTCOMES = ("incomplete", "timeout", "worker-failed", "provider-error", "truncated")
PROMPT = (
    "You are given engineering documents retrieved for a question. Use only these\n"
    "documents. Answer with the requested values only, with no other words.\n\n"
    "A document's scope is a path: organization/domain/system/repository. The document\n"
    "covers every repository under that path and any other repository it says it also\n"
    "applies to.\n\n"
    "{instruction}Documents:\n{documents}\n\nQuestion: {question}"
)


def now() -> str:
    return datetime.now(UTC).isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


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


def worker_files(worker: list[str]) -> dict[str, str]:
    """Hash the interpreter, the adapter and any other file the command names."""

    return {arg: file_hash(Path(arg)) for arg in worker if Path(arg).is_file()}


def check_worker(manifest: dict) -> None:
    for name, digest in manifest["worker_files"].items():
        if not Path(name).is_file() or file_hash(Path(name)) != digest:
            raise SystemExit(f"worker file changed since prepare: {name}")


def prepare(
    out: Path,
    cases_path: Path,
    model: str,
    worker: list[str],
    seed: int,
    timeout: int,
    settings: dict,
):
    if out.exists():
        raise SystemExit(f"{out} exists; a study directory is never reused")
    if not worker or not Path(worker[0]).is_absolute():
        raise SystemExit("worker command must be a JSON list starting with an absolute path")
    if {"-m", "-c"} & set(worker):
        raise SystemExit("worker command must name its script as a file, so that it can be hashed")
    missing = [arg for arg in worker if Path(arg).is_absolute() and not Path(arg).is_file()]
    if missing:
        raise SystemExit(f"worker file not found: {', '.join(missing)}")
    if not isinstance(settings, dict) or not settings:
        raise SystemExit("settings must be a non-empty JSON object")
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
        "settings": settings,
        "worker_command": worker,
        "worker_files": worker_files(worker),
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
    check_worker(manifest)
    return manifest, digest


def run(out: Path, limit: int | None = None) -> dict:
    manifest, digest = verify(out)
    prompts = {row["case_id"]: row["prompt"] for row in read_jsonl(out / "prompts.jsonl")}
    schedule = json.loads((out / "schedule.json").read_text(encoding="utf-8"))
    attempted = failed_in_a_row = 0
    for case_id in schedule:
        if limit is not None and attempted >= limit:
            break
        if (out / "started" / case_id).exists():
            continue  # issued before: either receipted or incomplete, never re-run
        check_worker(manifest)  # the adapter must not change mid-run either
        attempted += 1
        request = json.dumps(
            {
                "case_id": case_id,
                "prompt": prompts[case_id],
                "model": manifest["model"],
                "settings": manifest["settings"],
                "timeout_seconds": manifest["timeout_seconds"],
            }
        ).encode()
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
        parsed = parsed if isinstance(parsed, dict) else {}
        receipt = {
            "case_id": case_id,
            "manifest_sha256": digest,
            "request_sha256": sha256(request),
            "started_at": started,
            "captured_at": now(),
            "exit_code": code,
            "timed_out": timed_out,
            "stdout": stdout.decode("utf-8", "replace"),
            "stdout_sha256": sha256(stdout),
            "stderr": stderr.decode("utf-8", "replace"),
            "answer": parsed.get("answer"),
            "model_reported": parsed.get("model"),
            "usage": parsed.get("usage"),
            "stop_reason": parsed.get("stop_reason"),
            "error": parsed.get("error"),
        }
        write_new(out / "receipts" / f"{case_id}.json", json.dumps(receipt, indent=1) + "\n")
        failed_in_a_row = failed_in_a_row + 1 if outcome(receipt) in FAILED_CALLS else 0
        if failed_in_a_row == STOP_AFTER_FAILED_CALLS:
            return {"attempted": attempted, "stopped": receipt["error"] or outcome(receipt)}
    return {"attempted": attempted}


def _load_scorer():
    spec = importlib.util.spec_from_file_location("distractor_score", CODE["score.py"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def outcome(receipt: dict | None) -> str:
    """Say how a started case ended, separately from whether its answer is right."""

    if receipt is None:
        return "incomplete"
    if receipt["timed_out"]:
        return "timeout"
    if receipt["error"] is not None:
        return "provider-error"
    if receipt["answer"] is not None:
        return "answered"
    if receipt["stop_reason"] == "refusal":
        return "refused"
    if receipt["stop_reason"] == "max_tokens":
        return "truncated"
    return "worker-failed"


def same_model(declared: str, reported: str | None) -> bool:
    """Accept the declared id, or a dated snapshot of it."""

    return reported is not None and re.sub(r"-\d{8}$", "", reported) == declared


def score(out: Path) -> dict:
    manifest, digest = verify(out)
    cases = read_jsonl(out / "cases.jsonl")
    responses, incomplete, foreign = [], 0, 0
    outcomes, models = Counter(), Counter()
    for case in cases:
        receipt_path = out / "receipts" / f"{case['case_id']}.json"
        if not receipt_path.exists():
            if (out / "started" / case["case_id"]).exists():
                incomplete += 1
                outcomes[outcome(None)] += 1
            continue
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if receipt["manifest_sha256"] != digest:
            foreign += 1
            continue
        outcomes[outcome(receipt)] += 1
        if receipt["model_reported"] is not None:
            models[receipt["model_reported"]] += 1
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
        "models_reported": dict(models),
        "model_mismatches": sum(
            n for name, n in models.items() if not same_model(manifest["model"], name)
        ),
        "outcomes": dict(outcomes),
    }
    return report


def gate(out: Path) -> dict:
    """Apply the pilot gate. Every check must pass before the protocol is frozen."""

    report = score(out)
    collection = report["collection"]
    scorer = _load_scorer()
    assigned, malformed, control_errors = Counter(), Counter(), defaultdict(int)
    for case in read_jsonl(out / "cases.jsonl"):
        arm = case["arm"]
        assigned[arm] += 1
        path = out / "receipts" / f"{case['case_id']}.json"
        receipt = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        # Harness failures have their own limit; a refusal is a malformed answer.
        if outcome(receipt) not in HARNESS_OUTCOMES:
            malformed[arm] += not scorer.is_bare(receipt["answer"])
        if case["case_type"] == "control":
            answer = receipt["answer"] if receipt else None
            control_errors[arm] += scorer.classify(case, answer) != "correct"
    failures = sum(collection["outcomes"].get(name, 0) for name in HARNESS_OUTCOMES)
    spread = max(control_errors.values()) - min(control_errors.values()) if control_errors else None
    checks = {
        "complete": {
            "never_issued": collection["never_issued"],
            "receipts_from_another_manifest": collection["receipts_from_another_manifest"],
            "pass": not collection["never_issued"]
            and not collection["receipts_from_another_manifest"],
        },
        "format": {
            "malformed_by_arm": {arm: malformed[arm] for arm in sorted(assigned)},
            "assigned_by_arm": dict(sorted(assigned.items())),
            "pass": all(malformed[a] <= MAX_FORMAT_ERROR_RATE * n for a, n in assigned.items()),
        },
        "harness": {"failures": failures, "pass": failures <= MAX_HARNESS_FAILURES},
        "controls": {
            "errors_by_arm": dict(sorted(control_errors.items())),
            "pass": spread is not None and spread <= MAX_CONTROL_ERROR_SPREAD,
        },
        "model": {
            "declared": collection["model_declared"],
            "reported": collection["models_reported"],
            "pass": bool(collection["models_reported"]) and not collection["model_mismatches"],
        },
    }
    return {"pass": all(check["pass"] for check in checks.values()), "checks": checks}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("out", type=Path)
    p.add_argument("--cases", type=Path, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--settings", type=json.loads, required=True, help="JSON object")
    p.add_argument("--worker-command", required=True, help="JSON list, absolute paths")
    p.add_argument("--schedule-seed", type=int, default=20261204)
    p.add_argument("--timeout", type=int, default=120)
    r = sub.add_parser("run")
    r.add_argument("out", type=Path)
    r.add_argument("--limit", type=int)
    s = sub.add_parser("score")
    s.add_argument("out", type=Path)
    g = sub.add_parser("gate")
    g.add_argument("out", type=Path)
    args = parser.parse_args(argv)
    if args.command == "prepare":
        worker = json.loads(args.worker_command)
        result = prepare(
            args.out,
            args.cases,
            args.model,
            worker,
            args.schedule_seed,
            args.timeout,
            args.settings,
        )
    elif args.command == "run":
        result = run(args.out, args.limit)
    elif args.command == "gate":
        result = gate(args.out)
    else:
        result = score(args.out)
    json.dump(result, sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    if args.command == "gate" and not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
