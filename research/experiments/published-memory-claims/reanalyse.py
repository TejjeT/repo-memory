"""Re-analyse Hindsight's published per-question results. Calls no model.

    git clone --depth 1 https://github.com/vectorize-io/agent-memory-benchmark AMB
    python reanalyse.py AMB

The numbers in README.md come from commit f98e7c5 (2026-12-22). Takes about a minute.
"""

import gzip
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

LME = "outputs/longmemeval/{}/rag/s.json.gz"
LOCOMO = "outputs/locomo/{}/rag/locomo10.json.gz"
SAYS_NO_DATE = re.compile(
    r"dates? (of|for|when|is|are|associated|that|on which)|timestamp"
    r"|not (possible|able) to (calculate|determine)|cannot (calculate|determine)"
    r"|when (that|those|these|this) (past )?(conversation|event|memor)",
    re.I,
)


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def bm25(query, texts, k1=1.2, b=0.75):
    """Indexes of texts, best match first."""
    bags = [Counter(words(t)) for t in texts]
    sizes = [sum(bag.values()) for bag in bags]
    mean = sum(sizes) / len(sizes)
    scores = [0.0] * len(bags)
    for term in sorted(set(words(query))):
        found = sum(term in bag for bag in bags)
        idf = math.log(1 + (len(bags) - found + 0.5) / (found + 0.5))
        for i, bag in enumerate(bags):
            tf = bag[term]
            if tf:
                scores[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * sizes[i] / mean))
    return sorted(range(len(bags)), key=lambda i: -scores[i])


def paired(pairs):
    """Difference in points, 95% interval, exact McNemar p, for (a_correct, b_correct) pairs."""
    n = len(pairs)
    wins = sum(a and not b for a, b in pairs)
    losses = sum(b and not a for a, b in pairs)
    diff = (wins - losses) / n
    half = 1.96 * math.sqrt(max((wins + losses) / n - diff**2, 0) / n)
    m, k = wins + losses, min(wins, losses)
    p = min(1.0, 2 * sum(math.comb(m, i) for i in range(k + 1)) / 2**m)
    return 100 * diff, 100 * (diff - half), 100 * (diff + half), p


def main(root):
    def load(path):
        with gzip.open(root / path) as handle:
            return json.load(handle)

    def compare(label, path_a, path_b, keep=lambda row: True):
        pairs = []
        for a, b in zip(path_a, path_b, strict=True):
            other = {row["query_id"]: row["correct"] for row in load(b)["results"]}
            pairs += [
                (row["correct"], other[row["query_id"]]) for row in load(a)["results"] if keep(row)
            ]
        diff, low, high, p = paired(pairs)
        a_rate, b_rate = (100 * sum(pair[i] for pair in pairs) / len(pairs) for i in (0, 1))
        print(
            f"{label:42} n={len(pairs):5} {a_rate:5.1f} {b_rate:5.1f}"
            f"  {diff:+5.1f} [{low:+.1f}, {high:+.1f}] p={p:.2g}"
        )

    print("Paired comparisons: Hindsight, search baseline, difference")
    lme = [LME.format("hindsight")], [LME.format("hybrid-search")]
    loc = [LOCOMO.format("locomo-hindsight")], [LOCOMO.format("hybrid-search")]

    def timed(row):
        return "temporal" in str(row["category_axes"])

    for name, files in (("LongMemEval", lme), ("LoCoMo", loc)):
        compare(name, *files)
        compare(f"{name}, time questions", *files, keep=timed)
        compare(f"{name}, all other questions", *files, keep=lambda row: not timed(row))
    people = ("alex", "morgan", "riley")
    dolphin = [
        [f"outputs/dolphinbench/{arm}/dolphinbench/{who}.json.gz" for who in people]
        for arm in ("hindsight", "raw-log")
    ]
    compare("DolphinBench vs raw log", *dolphin)
    triage = "outputs/triagebench/{}/triage/hidden-{}.json.gz"
    for size, arm in (("500", "hindsight"), ("1000", "hindsight-back-to-back")):
        compare(
            f"TriageBench {size} vs raw log",
            [triage.format(arm, size)],
            [triage.format("raw-log", size)],
        )

    docs = load("data/longmemeval/s/documents.json.gz")
    dated = sum(doc["timestamp"][:10] in doc["content"] for doc in docs if doc.get("timestamp"))
    print(f"\nLongMemEval sessions whose own text carries the session date: {dated}/{len(docs)}")
    sessions = defaultdict(list)
    for doc in docs:
        sessions[doc["user_id"]].append(doc)
    search = load(LME.format("hybrid-search"))["results"]
    wrong = [row for row in search if timed(row) and not row["correct"]]
    said = sum(bool(SAYS_NO_DATE.search(row["answer"])) for row in wrong)
    print(f"Its wrong time answers that say a date is missing: {said}/{len(wrong)}")
    chunks = mapped = 0
    for row in search:
        for chunk in re.split(r"(?:^|\n\n)## Memory \d+\n", row["context"])[1:]:
            chunks += 1
            text = chunk.strip("\ufffd \n")
            mapped += sum(text in doc["content"] for doc in sessions[row["query_id"]]) == 1
    print(f"Its retrieved chunks that map to exactly one dated session: {mapped}/{chunks}")

    print("\nKeyword search (BM25), no model: all evidence sessions reached, by token budget")
    budgets = (5_000, 10_000, 23_200, 43_600)
    hits, total = Counter(), 0
    for query in load("data/longmemeval/s/queries.json.gz"):
        if query["id"].endswith("_abs"):
            continue
        total += 1
        parts = []
        for doc in sessions[query["user_id"]]:
            split = doc["content"].split()
            parts += [
                (doc["id"], " ".join(split[i : i + 380])) for i in range(0, len(split), 350)
            ]
        order = bm25(query["query"], [text for _, text in parts])
        for budget in budgets:
            used, got = 0.0, set()
            for i in order:
                used += len(parts[i][1]) / 4.25
                if used > budget:
                    break
                got.add(parts[i][0])
            hits[budget] += set(query["gold_ids"]) <= got
    for budget in budgets:
        print(f"  {budget:6} tokens: {hits[budget]}/{total} = {100 * hits[budget] / total:.1f}%")

    print("\nsdebench: rank of the last deciding chat when the bug report is the search query")
    corpus = defaultdict(list)
    for doc in load("data/sdebench/boltons/documents.json.gz"):
        corpus[doc["user_id"]].append(doc)
    ranks = defaultdict(list)
    for query in load("data/sdebench/boltons/queries.json.gz"):
        items = corpus[query["user_id"]]
        chats = [i for i, doc in enumerate(items) if ":chat" in doc["id"]]
        if chats:
            order = bm25(query["query"], [doc["content"] for doc in items])
            ranks[query["meta"]["source"]].append(max(order.index(i) for i in chats) + 1)
    for source, found in sorted(ranks.items()):
        print(f"  {source}: {sorted(found)}")

    print("\nsdebench with Claude Code: corrections per task, mean of three runs")
    for arm in ("vanilla-claude", "hindsight-claude"):
        by_source = defaultdict(list)
        for run in (1, 2, 3):
            for row in load(f"outputs/sdebench/{arm}-{run}/coding/boltons.json.gz")["results"]:
                by_source[row["meta"]["source"]].append(row["meta"]["interventions"])
        cells = ", ".join(f"{s} {sum(v) / len(v):.2f}" for s, v in sorted(by_source.items()))
        print(f"  {arm}: {cells}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
