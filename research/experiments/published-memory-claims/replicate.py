"""Replication A of README.md: LongMemEval with a fair search baseline.

    python replicate.py prepare OUT AMB [--model MODEL] [--arms ARM ...]
    python replicate.py run OUT CLAUDE_EXE --stop-usd 15 [--workers 4] [--questions N]
    python replicate.py score OUT

AMB is a clone of vectorize-io/agent-memory-benchmark at commit AMB_COMMIT.
``prepare`` and ``score`` call no model. ``run`` answers each question once per
arm with the batch's model through the signed-in Claude Code, using the adapter
of the distractor experiment, and has the same model grade each answer. The
grader is not told the arm.

Questions run in a fixed random order and all arms of a question run together,
so a run that stops at the budget still leaves a balanced sample. A finished
answer or grade is never requested again. A failed call is logged and may be
tried on a later ``run``. Timeouts and failures that were billed count towards
MAX_ATTEMPTS, after which the answer counts as wrong; plan limits and sign-in
problems do not count. Three failures in a row pause the run.
"""

import argparse
import ast
import csv
import gzip
import hashlib
import importlib.util
import json
import random
import re
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
AMB_COMMIT = "f98e7c5a78f61a1f63fbfde71189f4d21dfcfbf2"
MODELS = {
    "claude-haiku-5-5": {"effort": "medium", "max_tokens": 4096},
    "claude-sonnet-5-6": {"effort": "medium", "max_tokens": 8192},
}
TIMEOUT_SECONDS = 300
SEED = 20261231
MAX_ATTEMPTS = 3
TIMED_OUT = "claude timed out"  # the adapter's wording
PAUSE_AFTER_FAILURES = 3
PASSAGE_WORDS = 350
WORTHWHILE_POINTS = 5
ARMS = ("hindsight", "search-published", "search-dated", "search-dated-equal")
MEMORY = re.compile(r"(?:^|\n\n)## Memory \d+\n")
GRADE_FORMAT = '\n\nReply with JSON only: {"reasoning": "one sentence", "correct": true or false}'


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


reanalyse = module("reanalyse", HERE / "reanalyse.py")
adapter = module("adapter_claude_code", HERE.parent / "distractor" / "adapter_claude_code.py")
CODE = (Path(__file__).resolve(), HERE / "reanalyse.py", Path(adapter.__file__))


def digest(paths):
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def vendor_prompts(source):
    """The benchmark's own answer and grading prompts, without importing its package."""
    wanted = {"build_rag_prompt", "get_judge_prompt_fn"}
    functions = [
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef) and node.name in wanted
    ]
    names = {"json": json}
    future = ast.parse("from __future__ import annotations").body
    exec(compile(ast.Module(future + functions, []), "longmemeval.py", "exec"), names)
    return names["build_rag_prompt"], names["get_judge_prompt_fn"]


def render(passages):
    return "\n\n".join(f"## Memory {i}\n{text}" for i, text in enumerate(passages, 1))


def dated(text, date):
    return f"Session date: {date}\n{text}" if date else text


def add_dates(context, sessions):
    """The same passages in the same order, each with the date of the session it came from."""
    passages = []
    for passage in MEMORY.split(context)[1:]:
        key = passage.strip("\ufffd \n")
        dates = {doc["timestamp"][:10] for doc in sessions if key in doc["content"]}
        passages.append(dated(passage, dates.pop() if len(dates) == 1 else None))
    return render(passages)


def keyword_search(question, sessions, size):
    """Best keyword matches with their dates, oldest first, filled to ``size`` characters."""
    passages = []
    for doc in sessions:
        parts = doc["content"].split()
        for start in range(0, len(parts), PASSAGE_WORDS):
            text = " ".join(parts[start : start + PASSAGE_WORDS])
            passages.append((doc["timestamp"][:10], text))
    chosen, used = [], 0
    for i in reanalyse.bm25(question, [text for _, text in passages]):
        cost = len(dated(passages[i][1], passages[i][0])) + 20
        if used + cost > size:
            break
        chosen.append(i)
        used += cost
    chosen.sort(key=lambda i: (passages[i][0], i))
    return render([dated(passages[i][1], passages[i][0]) for i in chosen])


def prepare(out, amb, model, arms):
    if not {"hindsight", "search-dated-equal"} <= set(arms):
        raise SystemExit("the rule set in advance needs hindsight and search-dated-equal")
    arms = [arm for arm in ARMS if arm in arms]
    head = subprocess.run(
        ["git", "-C", str(amb), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    if head != AMB_COMMIT:
        raise SystemExit(f"expected benchmark commit {AMB_COMMIT}, found {head}")

    def load(path):
        with gzip.open(amb / path) as handle:
            return json.load(handle)

    source = (amb / "src/memory_bench/dataset/longmemeval.py").read_text(encoding="utf-8")
    answer_prompt, grade_prompt_for = vendor_prompts(source)
    published = {
        arm: {
            row["query_id"]: row["context"] for row in load(reanalyse.LME.format(name))["results"]
        }
        for arm, name in (("hindsight", "hindsight"), ("search-published", "hybrid-search"))
    }
    sessions = {}
    for doc in load("data/longmemeval/s/documents.json.gz"):
        sessions.setdefault(doc["user_id"], []).append(doc)
    queries = load("data/longmemeval/s/queries.json.gz")
    random.Random(SEED).shuffle(queries)

    (out / "prompts").mkdir(parents=True)
    (out / "receipts").mkdir()
    plan, sizes = [], dict.fromkeys(arms, 0)
    for query in queries:
        qid, text, own = query["id"], query["query"], sessions[query["user_id"]]
        contexts = {arm: published[arm][qid] for arm in published}
        contexts["search-dated"] = add_dates(contexts["search-published"], own)
        contexts["search-dated-equal"] = keyword_search(text, own, len(contexts["hindsight"]))
        prompts = {
            arm: answer_prompt(None, text, contexts[arm], "open", "s", meta=query["meta"])
            for arm in arms
        }
        with gzip.open(out / "prompts" / f"{qid}.json.gz", "wt", encoding="utf-8") as handle:
            json.dump(prompts, handle)
        for arm in arms:
            sizes[arm] += len(prompts[arm])
        grade = grade_prompt_for(None, query["meta"]["question_type"])
        plan.append(
            {
                "id": qid,
                "type": query["meta"]["question_type"],
                "question": text,
                "gold": query["gold_answers"],
                "grade_prompt": grade(text, query["gold_answers"], "<<ANSWER>>") + GRADE_FORMAT,
                "prompts_sha256": hashlib.sha256(
                    (out / "prompts" / f"{qid}.json.gz").read_bytes()
                ).hexdigest(),
            }
        )
    batch = {"model": model, "settings": MODELS[model], "arms": arms, "questions": plan}
    text = json.dumps(batch, indent=1)
    (out / "plan.json").write_text(text, encoding="utf-8")
    frozen = {"code": digest(CODE), "plan": digest([out / "plan.json"])}
    (out / "frozen.json").write_text(json.dumps(frozen, indent=1), encoding="utf-8")
    print(f"{len(plan)} questions, {len(plan) * len(arms)} answers and as many grades prepared")
    for arm, size in sizes.items():
        print(f"  {arm}: {size / len(plan):,.0f} characters per prompt")


def frozen_plan(out):
    frozen = json.loads((out / "frozen.json").read_text(encoding="utf-8"))
    if frozen != {"code": digest(CODE), "plan": digest([out / "plan.json"])}:
        raise SystemExit("code or plan changed after prepare")
    return json.loads((out / "plan.json").read_text(encoding="utf-8"))


def used_up(receipts):
    """Names whose failures were the model's or the prompt's, MAX_ATTEMPTS times over."""
    counts = {}
    for r in receipts:
        result = r["result"]
        if not r["ok"] and (result.get("list_price_usd") or result.get("error") == TIMED_OUT):
            counts[r["name"]] = counts.get(r["name"], 0) + 1
    return {name for name, count in counts.items() if count >= MAX_ATTEMPTS}


def grade_of(answer):
    found = re.findall(r'"correct"\s*:\s*(true|false)', answer or "", re.I)
    return found[-1].lower() == "true" if found else None


def read_receipts(out):
    return [
        json.loads(path.read_text(encoding="utf-8")) for path in (out / "receipts").glob("*.json")
    ]


class Run:
    def __init__(self, out, claude, stop_usd, batch):
        self.model, self.settings = batch["model"], batch["settings"]
        self.arms = batch["arms"]
        self.out, self.claude, self.stop_usd = out, claude, stop_usd
        self.lock = threading.Lock()
        done = read_receipts(out)
        self.spent = sum(r["result"].get("list_price_usd") or 0 for r in done)
        self.attempts = {}
        for r in done:
            self.attempts[r["name"]] = max(self.attempts.get(r["name"], 0), r["attempt"])
        self.finished = {r["name"]: r["result"] for r in done if r["ok"]}
        self.given_up = used_up(done)
        self.failures = 0
        self.stopped = None

    def ask(self, name, prompt):
        """The finished result for ``name``, or None if it failed or the run has stopped."""
        if name in self.finished:
            return self.finished[name]
        with self.lock:
            if self.spent >= self.stop_usd:
                self.stopped = self.stopped or "budget"
            if self.stopped or name in self.given_up:
                return None
            attempt = self.attempts[name] = self.attempts.get(name, 0) + 1
        request = {
            "model": self.model,
            "settings": self.settings,
            "prompt": prompt,
            "timeout_seconds": TIMEOUT_SECONDS,
        }
        environment = adapter.environment(self.settings["max_tokens"])
        result = adapter.call(request, self.claude, environment)
        right_model = (result.get("model") or "").startswith(self.model)
        cut_off = result.get("stop_reason") == "max_tokens"
        ok = right_model and (result.get("answer") is not None or cut_off)
        for bulky in ("provider_response", "argv", "environment"):
            result.pop(bulky, None)
        receipt = {"name": name, "attempt": attempt, "ok": ok, "result": result}
        path = self.out / "receipts" / f"{name}.{attempt}.json"
        path.write_text(json.dumps(receipt), encoding="utf-8")
        with self.lock:
            self.spent += result.get("list_price_usd") or 0
            self.failures = 0 if ok else self.failures + 1
            if self.failures >= PAUSE_AFTER_FAILURES:
                self.stopped = f"paused: {result.get('error') or result.get('claude_stderr')}"
            if ok:
                self.finished[name] = result
        return result if ok else None

    def question(self, item):
        if self.stopped:
            return
        path = self.out / "prompts" / f"{item['id']}.json.gz"
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["prompts_sha256"]:
            raise SystemExit(f"{path} changed after prepare")
        prompts = json.loads(gzip.decompress(path.read_bytes()))
        for arm in self.arms:
            answer = self.ask(f"{item['id']}.{arm}.answer", prompts[arm])
            if answer and answer.get("answer"):
                grade_prompt = item["grade_prompt"].replace("<<ANSWER>>", answer["answer"])
                self.ask(f"{item['id']}.{arm}.grade", grade_prompt)


def run(out, claude, stop_usd, workers, questions):
    batch = frozen_plan(out)
    plan = batch["questions"][:questions]
    state = Run(out, claude, stop_usd, batch)
    with ThreadPoolExecutor(workers) as pool:
        for i, _ in enumerate(pool.map(state.question, plan), 1):
            if i % 25 == 0 and not state.stopped:
                print(f"{i} questions, ${state.spent:.2f}", flush=True)
    print(f"{state.stopped or 'done'}; ${state.spent:.2f} at list price")


def outcomes(plan, receipts, arms):
    """Questions with an outcome in every arm: {id: {arm: correct}}, plus counts of gaps."""
    finished = {r["name"]: r["result"] for r in receipts if r["ok"]}
    given_up = used_up(receipts)
    results, unusable = {}, 0
    for item in plan:
        row = {}
        for arm in arms:
            name = f"{item['id']}.{arm}"
            answer = finished.get(f"{name}.answer")
            grade = finished.get(f"{name}.grade")
            if grade is not None or (answer is not None and not answer.get("answer")):
                verdict = grade_of(grade.get("answer")) if grade else None
                unusable += verdict is None
                row[arm] = bool(verdict)
            elif given_up & {f"{name}.answer", f"{name}.grade"}:
                unusable += 1
                row[arm] = False
        if len(row) == len(arms):
            results[item["id"]] = row
    return results, unusable


def verdict(low, diff, high):
    if low > 0 and diff >= WORTHWHILE_POINTS:
        return "memory adds value over fair search here"
    if high < WORTHWHILE_POINTS:
        return "the claimed lead does not hold for this model"
    return "inconclusive"


def score(out):
    batch = frozen_plan(out)
    plan, arms = batch["questions"], batch["arms"]
    receipts = read_receipts(out)
    results, unusable = outcomes(plan, receipts, arms)
    kinds = {item["id"]: item["type"] for item in plan}
    cost = sum(r["result"].get("list_price_usd") or 0 for r in receipts)
    print(f"{len(results)} of {len(plan)} questions complete, ${cost:.2f} at list price")
    print(f"Answers counted wrong because no usable answer or grade came back: {unusable}")
    print(f"Failed calls: {sum(not r['ok'] for r in receipts)}")
    groups = {
        "all questions": list(results),
        "time questions": [q for q in results if kinds[q] == "temporal-reasoning"],
        "other questions": [q for q in results if kinds[q] != "temporal-reasoning"],
    }
    contrasts = (
        ("search-dated", "search-published"),
        ("hindsight", "search-dated-equal"),
        ("hindsight", "search-dated"),
        ("hindsight", "search-published"),
    )
    for label, ids in groups.items():
        if not ids:
            continue
        print(f"\n{label} (n={len(ids)})")
        for arm in arms:
            print(f"  {arm:20} {100 * sum(results[q][arm] for q in ids) / len(ids):5.1f}%")
        for a, b in contrasts:
            if not {a, b} <= set(arms):
                continue
            diff, low, high, p = reanalyse.paired([(results[q][a], results[q][b]) for q in ids])
            print(f"  {a} minus {b}: {diff:+.1f} [{low:+.1f}, {high:+.1f}] p={p:.2g}")
            if label == "all questions" and (a, b) == contrasts[1]:
                primary = verdict(low, diff, high)
    if results:
        print(f"\nRule set in advance (hindsight minus search-dated-equal): {primary}")
    write_check(out, plan, results, {r["name"]: r["result"] for r in receipts if r["ok"]})


def write_check(out, plan, results, finished):
    """Fifty answers where the two main arms disagree, for a person to grade without the arm."""
    a, b = "hindsight", "search-dated-equal"
    split = [item for item in plan if item["id"] in results]
    split = [item for item in split if results[item["id"]][a] != results[item["id"]][b]]
    rows, key = [], []
    for n, item in enumerate(split[:25], 1):
        arms = [a, b]
        random.Random(f"{SEED}{item['id']}").shuffle(arms)
        for side, arm in zip("xy", arms, strict=True):
            answer = (finished.get(f"{item['id']}.{arm}.answer") or {}).get("answer")
            rows.append([f"{n}{side}", item["question"], "; ".join(map(str, item["gold"])), answer])
            key.append([f"{n}{side}", item["id"], arm, results[item["id"]][arm]])
    tables = (
        ("check.csv", ["item", "question", "correct answer", "model answer"], rows),
        ("check-key.csv", ["item", "id", "arm", "graded correct"], key),
    )
    for name, header, body in tables:
        with open(out / name, "w", newline="", encoding="utf-8") as handle:
            csv.writer(handle).writerows([header, *body])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "run", "score"):
        commands.add_parser(name).add_argument("out", type=Path)
    commands.choices["prepare"].add_argument("amb", type=Path)
    commands.choices["prepare"].add_argument("--model", choices=MODELS, default="claude-haiku-5-5")
    commands.choices["prepare"].add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    commands.choices["run"].add_argument("claude")
    commands.choices["run"].add_argument("--stop-usd", type=float, required=True)
    commands.choices["run"].add_argument("--workers", type=int, default=4)
    commands.choices["run"].add_argument("--questions", type=int)
    args = vars(parser.parse_args())
    globals()[args.pop("command")](**args)


if __name__ == "__main__":
    main()
