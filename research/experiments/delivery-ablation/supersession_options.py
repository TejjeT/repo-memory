"""Quantify the #41 supersession options on the delivery-ablation generator.

    python research/experiments/delivery-ablation/supersession_options.py

The engine is not modified. Each option is applied as a post-filter on the
shipped resolver's active set:

- shipped: ``repo_memory.policy.resolve_assertions`` as it is
- A: supersession is transitive across inactive links the caller can read
- B: A, plus suppression by successors the caller cannot read; this reveals
  that a hidden successor exists

Results: ``supersession-options.md``.
"""

from __future__ import annotations

import importlib.util
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from repo_memory.policy import (  # noqa: E402
    ResolutionContext,
    _applies,
    resolve_assertions,
)

_SPEC = importlib.util.spec_from_file_location("abl", Path(__file__).with_name("ablation.py"))
abl = importlib.util.module_from_spec(_SPEC)
sys.modules["abl"] = abl
_SPEC.loader.exec_module(abl)

OPTIONS = ("shipped", "A transitive", "B suppress via hidden")
CASES = ("broken-chain", "hidden-successor", "governing-hidden")
CONFIGS = {
    "original assumptions": {},
    "calibrated, 89% unmarked": {"chain_weights": abl.MEASURED_CHAINS, "p_unflipped": 0.89},
}


def successor_graph(pool):
    """Map each assertion ID to the IDs that supersede it, from either side's links."""

    known = {a.id for a in pool}
    graph = defaultdict(set)
    for assertion in pool:
        for old in assertion.supersedes:
            if old in known:
                graph[old].add(assertion.id)
        for new in assertion.superseded_by:
            if new in known:
                graph[assertion.id].add(new)
    return graph


def has_live_successor(start, graph, live):
    seen, stack = set(), list(graph.get(start, ()))
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        if node in live:
            return True
        stack.extend(graph.get(node, ()))
    return False


def run(config, k=5):
    world = abl.generate(config)
    index = abl.Bm25(world.docs)
    assertions = [d.assertion for d in world.docs]
    restricted = {d.assertion.id for d in world.docs if d.restricted}
    topic_of = {d.assertion.id: d.topic for d in world.docs}
    full_graph = successor_graph(assertions)
    headline = {option: Counter() for option in OPTIONS}
    cases = {option: defaultdict(Counter) for option in OPTIONS}
    observable = uncleared = 0

    for query in world.queries:

        def authorize(assertion, query=query):
            return query.cleared or assertion.id not in restricted

        context = ResolutionContext(scope=query.scope, when=abl.NOW)
        result = resolve_assertions(assertions, context, authorize=authorize)
        shipped = {a.id for a in result.active}
        visible_graph = successor_graph([a for a in assertions if authorize(a)])
        option_a = {x for x in shipped if not has_live_successor(x, visible_graph, shipped)}
        live_anywhere = {
            a.id for a in assertions if a.active_at(abl.NOW) and _applies(a, query.scope)
        }
        option_b = {
            x for x in option_a if not has_live_successor(x, full_graph, live_anywhere)
        }

        delivered = {
            name: index.top(query.text, sorted(ids), k)
            for name, ids in zip(OPTIONS, (shipped, option_a, option_b), strict=True)
        }
        if not query.cleared:
            uncleared += 1
            observable += delivered["A transitive"] != delivered["B suppress via hidden"]
        for option, got in delivered.items():
            result = abl.outcome(query, got, topic_of)
            if "governing-hidden" not in query.tags:
                headline[option][result] += 1
            for case in query.tags & set(CASES):
                cases[option][case][result] += 1
    return headline, cases, observable, uncleared


def describe(counter):
    total = sum(counter.values())
    if not total:
        return "n=0"
    parts = [f"{key} {100 * counter[key] / total:.1f}" for key in abl.OUTCOMES]
    return f"n={total} " + " ".join(parts)


def main():
    for label, overrides in CONFIGS.items():
        totals = defaultdict(Counter)
        observable = uncleared = 0
        for seed in range(5):
            headline, cases, seen, n = run(abl.Config(seed=seed, **overrides))
            observable += seen
            uncleared += n
            for option in OPTIONS:
                totals[(option, "headline")] += headline[option]
                for case in CASES:
                    totals[(option, case)] += cases[option][case]
        print(f"\n== {label} (16 systems, k=5, seeds 0-4)")
        for option in OPTIONS:
            print(f"  {option}")
            for part in ("headline", *CASES):
                print(f"    {part}: {describe(totals[(option, part)])}")
        print(
            f"  B delivers differently from A for {observable} of {uncleared} "
            "uncleared queries (each difference can reveal a hidden successor)"
        )


if __name__ == "__main__":
    main()
