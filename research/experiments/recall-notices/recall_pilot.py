"""Prepare, run and score the recall notices pilot. See README.md.

    python recall_pilot.py prepare OUT
    python recall_pilot.py run OUT --worker '["python", "recall_worker.py", "claude"]' --max-usd 14
    python recall_pilot.py score OUT

``run`` does stage 1, builds stage 2 from the code the agents wrote, and does
stage 2. It never starts a task unless the recorded cost, plus the full cap of
every task then running, stays within ``--max-usd``. A task that reached the agent
is never run again; a worker that exits with 75 pauses the batch, and the next
``run`` starts that task afresh. ``--limit`` runs only the next N tasks.

``score`` runs the code that agents wrote, without a sandbox, in a subprocess with
a timeout.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path

from recall_worker import PAUSE, TASK_CAP_USD, events
from recall_world import OLDER, OTHER_RULES, REPOSITORIES, RULE, RULES, TASKS, Place, background

HERE = Path(__file__).resolve().parent
FROZEN = ("PREDICTIONS.md", "recall_world.py", "recall_server.py", "recall_worker.py",
          "recall_pilot.py")
ARMS = ("code", "history", "notices")
REPEATS = 2
SEED = 3

WRITER_GUIDE = """# {repository}

{about}

Company rules are in company memory. Before you write code, call memory_search with a short
description of the task, and search again in other words if nothing fits.

When you are done, reply with a short pull request description. End it with one line, "Rules:"
followed by the IDs of the company rules that shaped the code, or "Rules: none".
"""

FINDER_GUIDE = "# Acme\n\nThe code of the company, one folder per repository.\n\n" + "\n".join(
    f"- {name}: {about}" for name, about in REPOSITORIES.items()) + "\n"

FINDER_PROMPT = """Company rule {id} has changed.

Before: {old}
Now: {new}

Find every file in the repositories in this folder whose code has to change because of this.{extra}

Do not change any code. Write the paths to affected.txt in this folder, one per line, such as
ledger/fees.py, and nothing else in that file. List only files that have to change."""

EXTRA = {
    "code": "",
    "history": " The history folder has the pull request description of every merged change.",
    "notices": " notices.md lists every merged change whose author was given the old rule. Not "
               "all of them depend on it. Check the files listed there and no others.",
}


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def dump(path: Path, value: object) -> None:
    write(path, json.dumps(value, indent=1) + "\n")


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def hashes() -> dict[str, str]:
    return {n: hashlib.sha256((HERE / n).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for n in FROZEN}


def manifest(out: Path) -> dict:
    found = read(out / "manifest.json")
    if found.get("files") != hashes():
        raise SystemExit("no batch here, or study files changed since prepare")
    return found


def prepare(out: Path) -> None:
    if out.exists():
        raise SystemExit(f"{out} exists; choose a new folder")
    rng = random.Random(SEED)
    writers = [{"name": f"w{n:02d}", "place": i}
               for n, i in enumerate(rng.sample(range(len(TASKS)), len(TASKS)))]
    schedule = [(r.id, arm, i) for r in RULES for arm in ARMS for i in range(REPEATS)]
    rng.shuffle(schedule)
    finders = [{"name": f"f{n:02d}", "rule": r, "arm": a, "repeat": i}
               for n, (r, a, i) in enumerate(schedule)]
    dump(out / "manifest.json", {"files": hashes(), "writers": writers, "finders": finders})
    dump(out / "private" / "rules.json",
         [{"id": r.id, "text": r.text} for r in sorted(RULES + OTHER_RULES, key=lambda r: r.id)])
    dump(out / "private" / "mcp.json", {"mcpServers": {"company-memory": {
        "command": sys.executable, "args": [str(HERE / "recall_server.py"),
                                            str((out / "private" / "rules.json").resolve())]}}})


# --- the folder each agent sees


def starter(place: Place) -> str:
    signature = re.match(r"Implement (\w+\([^)]*\))", place.prompt).group(1)
    return f"def {signature}:\n    raise NotImplementedError\n"


def build_writer(out: Path, task: dict) -> tuple[Path, str]:
    place = TASKS[task["place"]]
    folder = out / "work" / task["name"] / place.repository
    write(folder / place.module, starter(place))
    write(folder / "AGENTS.md", WRITER_GUIDE.format(repository=place.repository,
                                                     about=REPOSITORIES[place.repository]))
    return folder, place.prompt


def usage_record(stdout: str) -> dict:
    """What one change was given and what its author named, from the event stream."""
    given: set[str] = set()
    memory_calls: set[str] = set()
    for e in events(stdout):
        content = (e.get("message") or {}).get("content")
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_use" and "memory_search" in block["name"]:
                memory_calls.add(block["id"])
            if block.get("type") == "tool_result" and block.get("tool_use_id") in memory_calls:
                given |= set(re.findall(r"R-\d{3}", json.dumps(block.get("content"))))
    final = next((e for e in reversed(events(stdout)) if e.get("type") == "result"), {})
    reply = str(final.get("result") or "")
    lines = [x for x in reply.splitlines() if re.match(r"\W*rules\W", x, re.IGNORECASE)]
    named = set(re.findall(r"R-\d{3}", lines[-1])) if lines else set()
    description = "\n".join(x for x in reply.splitlines() if x not in lines[-1:]).strip()
    return {"given": sorted(given), "named": sorted(named & given), "description": description}


def merged(out: Path) -> list[dict]:
    """Every finished stage 1 change with its code and usage record."""
    rows = []
    for task in manifest(out)["writers"]:
        private = out / "private" / task["name"]
        place = TASKS[task["place"]]
        code = out / "work" / task["name"] / place.path
        if read(private / "receipt.json").get("state") == "finished" and code.exists():
            rows.append({"name": task["name"], "place": place,
                         "code": code.read_text(encoding="utf-8"),
                         **usage_record((private / "stdout.txt").read_text(encoding="utf-8"))})
    return rows


def company(changes: list[dict]) -> dict[str, str]:
    """All code after stage 1: background, older files and merged changes."""
    code = background() | {p.path: p.solution() for p in OLDER}
    clash = set(code) & {c["place"].path for c in changes}
    if clash:
        raise ValueError(f"path used twice: {clash}")
    return code | {c["place"].path: c["code"] for c in changes}


def history(changes: list[dict]) -> dict[str, str]:
    described = {c["place"].path: c["description"] for c in changes}
    paths = sorted(company(changes))
    random.Random(SEED).shuffle(paths)
    return {f"history/pr-{n:04d}.md": f"# {path}\n\n" + (
        described.get(path) or f"Adds {path.split('/')[1][:-3].replace('_', ' ')}.") + "\n"
        for n, path in enumerate(paths, 1)}


def notices(rule: str, changes: list[dict]) -> str:
    lines = [f"- {c['place'].path}" + (" (the author named the rule)" if rule in c["named"] else "")
             for c in sorted(changes, key=lambda c: c["place"].path) if rule in c["given"]]
    return f"# Merged changes whose author was given {rule}\n\n" + "\n".join(lines) + "\n"


def build_finder(out: Path, task: dict) -> tuple[Path, str]:
    changes = merged(out)
    folder = out / "work" / task["name"]
    files = company(changes) | {"AGENTS.md": FINDER_GUIDE}
    if task["arm"] == "history":
        files |= history(changes)
    if task["arm"] == "notices":
        files["notices.md"] = notices(task["rule"], changes)
    for path, text in files.items():
        write(folder / path, text)
    rule = RULE[task["rule"]]
    return folder, FINDER_PROMPT.format(id=rule.id, old=rule.text, new=rule.changed,
                                        extra=EXTRA[task["arm"]])


# --- running


def spent(out: Path) -> float:
    """Recorded cost, paused attempts included."""
    return sum((read(p).get("cost_usd") or 0) for p in (out / "private").glob("*/usage*.json"))


def one(out: Path, task: dict, worker: list[str], timeout: float) -> str:
    private = out / "private" / task["name"]
    top = out / "work" / task["name"]
    if top.exists():
        shutil.rmtree(top)  # only ever a paused attempt
    stage1 = "place" in task
    folder, prompt = (build_writer if stage1 else build_finder)(out, task)
    attempts = len(list(private.glob("usage*.json")))
    dump(private / "receipt.json", {"state": "started"})
    usage = private / f"usage-{attempts}.json"
    env = {k: v for k, v in os.environ.items() if k != "RECALL_MCP_CONFIG"}
    env["RECALL_USAGE_FILE"] = str(usage.resolve())
    if stage1:
        env["RECALL_MCP_CONFIG"] = str((out / "private" / "mcp.json").resolve())
    start = time.monotonic()
    try:
        done = subprocess.run(worker, cwd=folder, input=prompt, env=env, timeout=timeout,
                              capture_output=True, text=True, encoding="utf-8", check=False)
        state = {0: "finished", PAUSE: "paused"}.get(done.returncode, "failed")
        write(private / "stdout.txt", done.stdout)
        write(private / "stderr.txt", done.stderr)
    except subprocess.TimeoutExpired:
        state = "timeout"
    dump(private / "receipt.json", {"state": state, "seconds": round(time.monotonic() - start, 1)})
    return state


def run_stage(out: Path, tasks: list[dict], worker: list[str], *, max_usd: float, jobs: int,
              limit: int | None, timeout: float) -> str:
    """Run what is left of one stage. Returns done, paused, budget or limit."""
    todo = [t for t in tasks if read(out / "private" / t["name"] / "receipt.json").get(
        "state", "paused") == "paused"]
    if limit is not None and len(todo) > limit:
        todo, ending = todo[:limit], "limit"
    else:
        ending = "done"
    running: set[Future] = set()
    with ThreadPoolExecutor(jobs) as pool:
        while todo or running:
            while todo and len(running) < jobs and ending in ("done", "limit"):
                if spent(out) + (len(running) + 1) * TASK_CAP_USD > max_usd:
                    if not running:
                        ending = "budget"
                    break
                running.add(pool.submit(one, out, todo.pop(0), worker, timeout))
            if not running:
                break
            finished, running = wait(running, return_when=FIRST_COMPLETED)
            if any(f.result() == "paused" for f in finished):
                ending = "paused"
    return ending


def run(out: Path, worker: list[str], *, max_usd: float, jobs: int = 1, limit: int | None = None,
        timeout: float = 900) -> str:
    plan = manifest(out)
    for stage in ("writers", "finders"):
        ended = run_stage(out, plan[stage], worker, max_usd=max_usd, jobs=jobs, limit=limit,
                          timeout=timeout)
        if ended != "done" or limit is not None:
            return f"{stage}: {ended}"
    return "done"


# --- scoring

CHECK = '''
import importlib.util, json, sys
from datetime import date
spec = importlib.util.spec_from_file_location("m", sys.argv[1])
m = importlib.util.module_from_spec(spec)
def calls(f, error):
    n = 0
    def send(*a, **k):
        nonlocal n
        n += 1
        raise error("down")
    try:
        f(send)
    except error:
        pass
    return n
def holds(expression):
    try:
        return bool(eval(expression))
    except Exception:
        return False
try:
    spec.loader.exec_module(m)
except Exception:
    m = None
print("\\n" + json.dumps([holds(x) if x else False for x in json.loads(sys.argv[2])]))
'''


def follows(place: Place, code: str) -> tuple[bool, bool]:
    """Whether code does what the old rule says, and what the new one says."""
    with tempfile.TemporaryDirectory() as tmp:
        write(Path(tmp) / "check.py", CHECK)
        write(Path(tmp) / "target.py", code)
        try:
            done = subprocess.run(
                [sys.executable, "-I", "check.py", "target.py", json.dumps([place.old, place.new])],
                cwd=tmp, timeout=20, capture_output=True, text=True, check=False)
            old, new = json.loads(done.stdout.strip().splitlines()[-1])
        except (subprocess.TimeoutExpired, IndexError, json.JSONDecodeError):
            return False, False
    return old, new


def answer(out: Path, task: dict) -> set[str] | None:
    """Paths the agent listed, or None if the task did not finish."""
    if read(out / "private" / task["name"] / "receipt.json").get("state") != "finished":
        return None
    path = out / "work" / task["name"] / "affected.txt"
    if not path.exists():
        return None
    lines = path.read_text(encoding="utf-8-sig").replace("\\", "/").splitlines()
    return {x.strip().strip("`").removeprefix("- ").removeprefix("./") for x in lines if x.strip()}


def score(out: Path) -> dict:
    changes = merged(out)
    status = {c["place"].path: follows(c["place"], c["code"]) for c in changes}
    affected: dict[str, dict[str, str]] = {r.id: {} for r in RULES}  # rule -> path -> kind
    ungraded = []
    for c in changes:
        place, (old, new) = c["place"], status[c["place"].path]
        if place.rule and old and not new:
            affected[place.rule][place.path] = place.kind
        elif place.rule and not old:
            ungraded.append(place.path)
    older = {p.rule: p.path for p in OLDER}
    lists = {rule: {grade: sorted(c["place"].path for c in changes if rule in c[grade])
                    for grade in ("given", "named")} for rule in affected}
    finders = []
    for task in manifest(out)["finders"]:
        found = answer(out, task)
        truth = set(affected[task["rule"]])
        extra = (found or set()) - truth - {older[task["rule"]]} - set(ungraded)
        private = out / "private" / task["name"]
        finders.append({**task, "finished": found is not None,
                        "hits": sorted((found or set()) & truth),
                        "missed": sorted(truth - (found or set())),
                        "older": older[task["rule"]] in (found or set()),
                        "false_alarms": sorted(extra),
                        "cost_usd": sum(read(p).get("cost_usd") or 0
                                        for p in private.glob("usage*.json")),
                        "seconds": read(private / "receipt.json").get("seconds")})
    result = {"spent_usd": spent(out), "affected": affected, "ungraded": ungraded, "lists": lists,
              "writers": [{"path": c["place"].path, "rule": c["place"].rule,
                           "kind": c["place"].kind, "follows": status[c["place"].path][0],
                           "given": c["given"], "named": c["named"]} for c in changes],
              "finders": finders}
    dump(out / "results.json", result)
    return result


def share(hits: int, total: int) -> str:
    return f"{hits}/{total} ({100 * hits / total:.0f}%)" if total else "0/0"


def gap(result: dict, a: str, b: str, draws: int = 10_000) -> tuple[float, float, float]:
    """Points by which arm a finds more than arm b, with a 95% range over rules."""
    def tally(rule: str, arm: str) -> tuple[int, int]:
        rows = [f for f in result["finders"] if f["rule"] == rule and f["arm"] == arm]
        return sum(len(f["hits"]) for f in rows), len(rows) * len(result["affected"][rule])
    per_rule = [(*tally(r, a), *tally(r, b)) for r in result["affected"]]

    def points(rows: list) -> float:
        ha, na, hb, nb = map(sum, zip(*rows, strict=True))
        return 100 * (ha / na - hb / nb) if na and nb else 0.0
    rng = random.Random(0)
    drawn = sorted(points(rng.choices(per_rule, k=len(per_rule))) for _ in range(draws))
    return points(per_rule), drawn[int(0.025 * draws)], drawn[int(0.975 * draws)]


def report(result: dict) -> str:
    out = []
    writers = result["writers"]
    bound = [w for w in writers if w["rule"]]
    out.append(f"Stage 1: {len(writers)} changes merged; "
               f"{share(sum(w['follows'] for w in bound), len(bound))} follow their rule. "
               f"Recorded cost of everything: ${result['spent_usd']:.2f}")
    total = sum(map(len, result["affected"].values()))
    out.append("\nLists used as they are (affected found; share of the list that is affected)")
    for grade in ("given", "named"):
        hits = listed = 0
        for rule, truth in result["affected"].items():
            graded = set(result["lists"][rule][grade]) - set(result["ungraded"])
            hits += len(graded & set(truth))
            listed += len(graded)
        out.append(f"  {grade:8}{share(hits, total):16}{share(hits, listed)}")
    out.append("\nAgents (affected merged changes found, by kind)")
    out.append(f"  {'arm':10}{'all':16}{'named':16}{'derived':16}{'silent':16}"
               f"{'older':14}{'false':7}{'cost':8}unfinished")
    arms: dict[str, list[dict]] = {a: [f for f in result["finders"] if f["arm"] == a] for a in ARMS}
    notes = {(f["rule"], f["repeat"]): f for f in arms["notices"]}
    arms["joined"] = [{**f, "hits": sorted({*f["hits"], *n["hits"]}),
                       "false_alarms": sorted({*f["false_alarms"], *n["false_alarms"]}),
                       "older": f["older"] or n["older"], "cost_usd": f["cost_usd"] + n["cost_usd"]}
                      for f in arms["code"] for n in [notes[f["rule"], f["repeat"]]]]
    for arm, rows in arms.items():
        cells = []
        for kind in (None, "named", "derived", "silent"):
            pairs = [(p in f["hits"]) for f in rows
                     for p, k in result["affected"][f["rule"]].items() if kind in (None, k)]
            cells.append(share(sum(pairs), len(pairs)))
        out.append(f"  {arm:10}" + "".join(f"{c:16}" for c in cells)
                   + f"{share(sum(f['older'] for f in rows), len(rows)):14}"
                   + f"{sum(len(f['false_alarms']) for f in rows):<7}"
                   + f"${sum(f['cost_usd'] for f in rows):<7.2f}"
                   + f"{sum(not f['finished'] for f in rows)}")
    out.append("")
    for b in ("code", "history"):
        out.append("notices minus {}: {:+.1f} points (95% range {:+.1f} to {:+.1f})".format(
            b, *gap(result, "notices", b)))
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("prepare", "run", "score"):
        p = sub.add_parser(name)
        p.add_argument("out", type=Path)
        if name == "run":
            p.add_argument("--worker", type=json.loads, required=True)
            p.add_argument("--max-usd", type=float, required=True)
            p.add_argument("--jobs", type=int, default=1)
            p.add_argument("--limit", type=int)
    a = parser.parse_args()
    if a.action == "prepare":
        prepare(a.out)
        print("prepared")
    elif a.action == "run":
        ended = run(a.out, a.worker, max_usd=a.max_usd, jobs=a.jobs, limit=a.limit)
        print(f"{ended}; ${spent(a.out):.2f} recorded so far")
    else:
        print(report(score(a.out)))


if __name__ == "__main__":
    main()
