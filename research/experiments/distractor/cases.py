"""Generate distractor-sensitivity cases from the delivery-ablation world.

Issue #43; see PROTOCOL.md. No model is called.

For one seed this script:

1. builds the delivery-ablation world with ``generate`` (more queries than
   the ablation uses, so that enough cases of each kind exist);
2. picks (repository, topic) queries of three kinds where the L4, L5 and
   engine deliveries differ (active exception, unmarked old revision,
   complementary constraint), plus a control sample where every arm delivers
   the same assertions;
3. for the three case kinds, adds older unmarked revisions of the governing
   rule so that the L4 delivery carries exactly 1, 2 or 4 distractors;
4. runs ``deliver`` on that store and writes one JSONL row per item and arm.

Expected answers come from the generator's own construction record
(``Query.required``), never from ``repo_memory.policy``. Documents keep only
same-topic deliveries; ids are relabelled and order is randomised per item so
that neither id order nor BM25 tie order hints at recency.

``--documents short`` gives the one-sentence texts of the 2026-12-30 pilots and
reproduces those case files byte for byte. ``--documents long`` (documents.py)
puts the same facts into longer prose, adds an ``updated_at`` date that is
unrelated to whether a document is stale, and dates every second exception
before the rule it replaces, so that "take the newest" is not always right.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import random
import re
import sys
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ABLATION_PATH = HERE.parent / "delivery-ablation" / "ablation.py"


def _load(name: str, path: Path):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


abl = _load("delivery_ablation", ABLATION_PATH)
long_form = _load("distractor_documents", HERE / "documents.py")

ENGINE_ARMS = {
    "L4": "L4 +scope ancestry/targets",
    "L5": abl.LATEST,
    "RM": "RM full (policy.py)",
}
ARMS = ("L4", "L4P", "L5", "RM", "oracle")
# L4P delivers exactly what L4 delivers, plus this one sentence in the prompt:
# the cheapest alternative to resolving precedence in the engine (added
# 2026-12-04, after arXiv 2610.30571's one-sentence fix).
PRECEDENCE = (
    "Where documents conflict, an approved exception for the repository replaces the "
    "rule it names, and a document that supersedes another replaces it; constraints "
    "that do not conflict all apply."
)
CASE_TYPES = ("exception-active", "unmarked-revision", "complement")
CONTROL = "control"
DISTRACTORS = (1, 2, 4)
STATUS_IN_TEXT = (False, True)
DOCUMENTS = ("short", "long")
# Natural L4 distractor count required of a base query before padding.
NATURAL = {"exception-active": 1, "unmarked-revision": 1, "complement": 0}
QUESTION_KIND = {
    "exception-active": "setting",
    "unmarked-revision": "setting",
    "complement": "list",
}
WORLD_QUERIES = 4000
DELIVERY_K = 50  # large enough that the budget never cuts a same-topic assertion
GAP_TAGS = frozenset({"broken-chain", "hidden-successor", "governing-hidden"})
CONTROL_TAGS = frozenset({"plain", "history-flipped", "exception-inactive", "explicit-target"})
VALUE = re.compile(r"\b[vg]\d+\b")


def world_config(seed: int):
    return abl.Config(seed=seed, queries=WORLD_QUERIES)


def canonical(tokens) -> str:
    """The exact-match form used by score.py: sorted, unique, space separated."""

    return " ".join(sorted(set(tokens)))


def values_in(text: str) -> set[str]:
    return set(VALUE.findall(text.lower()))


# --------------------------------------------------------------------------
# Ground truth (generator records only; never the engine).
# --------------------------------------------------------------------------


def governing_id(world, query) -> str:
    """The required rule or exception that sets the value for this query."""

    by_id = {d.assertion.id: d for d in world.docs}
    setters = [
        i for i in query.required if by_id[i].assertion.type in ("policy", "approved-exception")
    ]
    if len(setters) != 1:
        raise ValueError(f"expected one governing setter, got {setters}")
    return setters[0]


def expected_answer(world, query, kind: str) -> str:
    by_id = {d.assertion.id: d for d in world.docs}
    setting = values_in(by_id[governing_id(world, query)].assertion.content)
    if kind == "setting":
        return canonical(setting)
    guards = set()
    for ident in query.required:
        if by_id[ident].assertion.type == "incident-derived-constraint":
            guards |= values_in(by_id[ident].assertion.content)
    return canonical(setting | guards)


# --------------------------------------------------------------------------
# Selection.
# --------------------------------------------------------------------------


def classify(query) -> str | None:
    tags = query.tags
    if not query.cleared or not query.required or tags & GAP_TAGS:
        return None
    history = {"history-flipped", "history-unflipped"}
    if "exception-active" in tags and not tags & (history | {"complement"}):
        return "exception-active"
    if "history-unflipped" in tags and not tags & {"exception-active", "complement"}:
        return "unmarked-revision"
    if "complement" in tags and not tags & (history | {"exception-active"}):
        return "complement"
    if tags <= CONTROL_TAGS:
        return CONTROL
    return None


def rule_chain(world, query, case_type: str) -> list[str]:
    """Ids of the governing unit's rule revisions, newest first."""

    by_id = {d.assertion.id: d.assertion for d in world.docs}
    head = governing_id(world, query)
    if case_type == "exception-active":
        (head,) = by_id[head].overrides
    chain = [head]
    while by_id[chain[-1]].supersedes:
        (previous,) = by_id[chain[-1]].supersedes
        chain.append(previous)
    return chain


def pad(world, oldest: str, count: int, rng: random.Random, used: set[int]):
    """Return docs with ``count`` older unmarked revisions behind ``oldest``.

    Each added revision stays ``approved``; only its successor's
    ``supersedes`` link marks it stale, as with an unflipped revision in the
    ablation generator.
    """

    if count == 0:
        return world.docs
    docs = list(world.docs)
    first = max(int(d.assertion.id.split("-")[1]) for d in docs) + 1
    ids = [f"EA-{first + i:05d}" for i in range(count)]
    (position,) = [i for i, d in enumerate(docs) if d.assertion.id == oldest]
    base = docs[position]
    docs[position] = replace(base, assertion=replace(base.assertion, supersedes=(ids[0],)))
    for i, ident in enumerate(ids):
        value = rng.choice(sorted(set(range(1, 100)) - used))
        used.add(value)
        content = f"{base.topic} rule revision 0: use setting v{value}."
        assertion = replace(
            base.assertion,
            id=ident,
            content=content,
            created_at=base.assertion.created_at - timedelta(days=90 * (i + 1)),
            provenance=(abl.Provenance(type="document", uri=f"doc://{ident}"),),
            supersedes=(ids[i + 1],) if i + 1 < count else (),
            superseded_by=(),
        )
        text = " ".join(["policy", base.topic, content, *assertion.scope.as_path()])
        docs.append(abl.Doc(assertion, base.topic, False, text))
    return tuple(docs)


def deliveries(docs, query) -> dict[str, list[str]]:
    """Same-topic ids each arm delivers for one query over one store."""

    world = abl.World(tuple(docs), (query,))
    topic_of = {d.assertion.id: d.topic for d in docs}
    raw = abl.deliver(world, DELIVERY_K)
    out = {
        arm: [i for i in raw[name][0] if topic_of[i] == query.topic]
        for arm, name in ENGINE_ARMS.items()
    }
    out["L4P"] = list(out["L4"])
    out["oracle"] = sorted(query.required)
    return out


def backdate_exception(world, query):
    """Date the governing exception before the rule it overrides.

    This is an exception that was kept, and its link renewed, when the rule was
    revised. Links and values are unchanged, so the correct answer is too.
    """

    by_id = {d.assertion.id: d.assertion for d in world.docs}
    exception = by_id[governing_id(world, query)]
    (rule,) = exception.overrides
    made = by_id[rule].created_at - timedelta(days=45)
    older = replace(exception, created_at=made, effective_from=made)
    docs = tuple(
        replace(d, assertion=older) if d.assertion.id == exception.id else d for d in world.docs
    )
    return replace(world, docs=docs)


def _accept(world, query, case_type, levels, rng):
    """Return {distractors: (docs, deliveries)} or None if the base is unusable."""

    by_id = {d.assertion.id: d for d in world.docs}
    natural = deliveries(world.docs, query)
    required = set(query.required)
    if not required <= set(natural["L4"]) or set(natural["RM"]) != required:
        return None
    extra = [i for i in natural["L4"] if i not in required]
    if case_type == CONTROL:
        same = {frozenset(natural[arm]) for arm in ARMS}
        return {0: (world.docs, natural)} if len(same) == 1 else None
    if len(extra) != NATURAL[case_type]:
        return None
    if len({frozenset(natural[arm]) for arm in ENGINE_ARMS}) == 1:
        return None
    governing = values_in(by_id[governing_id(world, query)].assertion.content)
    if any(values_in(by_id[i].assertion.content) & governing for i in extra):
        return None  # a distractor would state the right value
    chain = rule_chain(world, query, case_type)
    if by_id[chain[-1]].assertion.status != "approved":
        return None
    used = {
        int(v[1:])
        for d in world.docs
        if d.topic == query.topic
        for v in values_in(d.assertion.content)
    }
    out = {}
    for level in levels:
        docs = pad(world, chain[-1], level - len(extra), rng, set(used))
        got = deliveries(docs, query)
        stale = [i for i in got["L4"] if i not in required]
        if len(stale) != level or set(got["RM"]) != required:
            return None
        out[level] = (docs, got)
    return out


def select(world, seed: int, per_type: int, backdate: bool = False):
    """Pick base queries: ``per_type`` of each kind, ``2 * per_type`` controls.

    With ``backdate``, every second exception is older than the rule it replaces.
    """

    rng = random.Random(f"distractor-select:{seed}")
    order = list(range(len(world.queries)))
    rng.shuffle(order)
    quota = {**{t: per_type for t in CASE_TYPES}, CONTROL: 2 * per_type}
    chosen: dict[str, list] = {key: [] for key in quota}
    seen = set()
    for index in order:
        query = world.queries[index]
        case_type = classify(query)
        key = (query.scope.repository, query.topic)
        if case_type is None or key in seen or len(chosen[case_type]) >= quota[case_type]:
            continue
        seen.add(key)
        levels = DISTRACTORS if case_type != CONTROL else (0,)
        older = backdate and case_type == "exception-active" and len(chosen[case_type]) % 2 == 1
        source = backdate_exception(world, query) if older else world
        accepted = _accept(source, query, case_type, levels, rng)
        if accepted is not None:
            chosen[case_type].append((index, accepted))
        if all(len(chosen[k]) >= quota[k] for k in quota):
            return chosen
    short = {k: len(v) for k, v in chosen.items() if len(v) < quota[k]}
    raise ValueError(
        f"not enough eligible queries for seed {seed} (found {short}); "
        "lower --per-type and combine several seeds"
    )


# --------------------------------------------------------------------------
# Rendering.
# --------------------------------------------------------------------------


def _date(value) -> str | None:
    return value.date().isoformat() if value else None


def extras(levels: dict, base: str) -> dict[str, tuple[str, str, datetime]]:
    """Per document of a base query: seed, decoy value and last edit, for long texts.

    Shared by the item's arms, distractor counts and text conditions. Drawn
    without looking at which documents are stale: the last edit falls anywhere
    between the query date and a document's creation, or the creation of the rule
    it overrides if that is later (its link must have been edited after that).
    """

    delivered = {}
    for docs, got in levels.values():
        wanted = {i for ids in got.values() for i in ids}
        for doc in docs:
            if doc.assertion.id in wanted:
                delivered.setdefault(doc.assertion.id, []).append(doc.assertion)
    used = {v for same in delivered.values() for a in same for v in values_in(a.content)}
    out = {}
    for ident, same in sorted(delivered.items()):
        rng = random.Random(f"distractor-extras:{base}:{ident}")
        letter = "g" if same[0].type == "incident-derived-constraint" else "v"
        decoy = rng.choice([v for n in range(1, 100) if (v := f"{letter}{n}") not in used])
        used.add(decoy)
        overridden = [delivered[i][0].created_at for i in same[0].overrides if i in delivered]
        earliest = max([same[0].created_at, *overridden])
        out[ident] = (
            f"{base}:{ident}",
            decoy,
            earliest + timedelta(days=rng.randint(0, (abl.NOW - earliest).days)),
        )
    return out


def render(doc, label, in_text: bool, extra=None) -> dict:
    """Render one document: one sentence, or long prose when ``extra`` is given."""

    a = doc.assertion
    if extra:
        seed, decoy, edited = extra
        (value,) = values_in(a.content)
        content = long_form.body(a.type, doc.topic, a.scope.repository, value, decoy, seed)
    elif a.type == "policy":
        (value,) = values_in(a.content)
        content = f"{doc.topic} rule: use setting {value}."
    else:
        content = a.content
    scope = "/".join(a.scope.as_path())
    targets = [t.id for t in a.applies_to if t.kind == "repository"]
    metadata = {
        "id": label(a.id),
        "type": a.type,
        "status": a.status,
        "scope": scope,
        "applies_to": targets,
        "created_at": _date(a.created_at),
        "effective_from": _date(a.effective_from),
        "expires_at": _date(a.expires_at),
        "supersedes": [label(i) for i in a.supersedes],
        "superseded_by": [label(i) for i in a.superseded_by],
        "overrides": [label(i) for i in a.overrides],
    }
    if extra:
        metadata["updated_at"] = _date(edited)
    parts = [content, f"Scope: {scope}."]
    if targets:
        parts.append(f"Also applies to repository {', '.join(targets)}.")
    if in_text:
        parts.append(f"Status: {a.status}. Dated {metadata['created_at']}.")
        if extra:
            parts.append(f"Last edited {metadata['updated_at']}.")
        if a.effective_from:
            parts.append(f"Effective from {metadata['effective_from']}.")
        if a.expires_at:
            parts.append(f"Expires {metadata['expires_at']}.")
        for field, verb in (("supersedes", "Supersedes"), ("overrides", "Overrides")):
            if metadata[field]:
                parts.append(f"{verb} {', '.join(metadata[field])}.")
    return {"id": metadata["id"], "text": " ".join(parts), "metadata": metadata}


def question(query, kind: str) -> str:
    scope = query.scope
    where = f"repository {scope.repository} (domain {scope.domain}, system {scope.system})"
    day = abl.NOW.date().isoformat()
    if kind == "setting":
        return (
            f"Which setting value of the {query.topic} rule applies to {where} on {day}? "
            "Answer with the single value only, in the form vN."
        )
    return (
        f"List every setting value (vN) and guard (gN) of topic {query.topic} that applies "
        f"to {where} on {day}. Answer with the values only, separated by spaces."
    )


def _labeller(rng: random.Random):
    labels: dict[str, str] = {}

    def label(ident: str) -> str:
        if ident not in labels:
            while True:
                candidate = f"EA-{rng.randrange(10000, 100000)}"
                if candidate not in labels.values():
                    break
            labels[ident] = candidate
        return labels[ident]

    return label


def build(seed: int, per_type: int, documents: str = "long", arms=ARMS) -> list[dict]:
    """All rows for one seed. ``arms`` only leaves rows out; it changes no item."""

    world = abl.generate(world_config(seed))
    chosen = select(world, seed, per_type, backdate=documents == "long")
    rows = []
    item = 0
    for case_type in (*CASE_TYPES, CONTROL):
        for position, (index, levels) in enumerate(chosen[case_type]):
            query = world.queries[index]
            if case_type == CONTROL:
                kind = ("setting", "list")[position % 2]
            else:
                kind = QUESTION_KIND[case_type]
            answer = expected_answer(world, query, kind)
            extra = extras(levels, f"{seed}:{index}") if documents == "long" else {}
            for level, (docs, got) in levels.items():
                by_id = {d.assertion.id: d for d in docs}
                for in_text in STATUS_IN_TEXT:
                    item += 1
                    item_id = f"s{seed}-{item:04d}"
                    item_rng = random.Random(f"distractor-item:{seed}:{item_id}")
                    label = _labeller(item_rng)
                    every = sorted({i for ids in got.values() for i in ids})
                    rank = {i: item_rng.random() for i in every}
                    shared = {
                        "item_id": item_id,
                        "case_type": case_type,
                        "question_kind": kind,
                        "distractors": level,
                        "status_in_text": in_text,
                        "question": question(query, kind),
                        "expected_answer": answer,
                        "scoring": "exact",
                        "source": {
                            "seed": seed,
                            "query_index": index,
                            "repository": query.scope.repository,
                            "topic": query.topic,
                            "governing_id": governing_id(world, query),
                            "required_ids": sorted(query.required),
                        },
                    }
                    if extra:
                        shared["decoy_values"] = sorted(extra[i][1] for i in every)
                        shared["older_exception"] = case_type == "exception-active" and any(
                            by_id[i].assertion.created_at < by_id[o].assertion.created_at
                            for i in every
                            for o in by_id[i].assertion.overrides
                        )
                    for arm in arms:
                        ordered = sorted(got[arm], key=rank.__getitem__)
                        case_id = hashlib.sha256(f"{item_id}:{arm}".encode()).hexdigest()[:16]
                        rows.append(
                            {
                                "case_id": case_id,
                                "arm": arm,
                                "instruction": PRECEDENCE if arm == "L4P" else None,
                                "delivered_documents": [
                                    render(by_id[i], label, in_text, extra.get(i))
                                    for i in ordered
                                ],
                                **shared,
                            }
                        )
    return rows


def summary(rows: list[dict]) -> dict:
    items = Counter((r["case_type"], r["distractors"]) for r in rows if r["arm"] == rows[0]["arm"])
    return {
        "rows": len(rows),
        "items": sum(items.values()),
        "items_by_type_and_distractors": {f"{t} d={d}": n for (t, d), n in sorted(items.items())},
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path, help="output JSONL file")
    parser.add_argument("--seed", type=int, nargs="+", default=[0], help="one or more seeds")
    parser.add_argument("--per-type", type=int, default=20, help="base queries per case type")
    parser.add_argument("--documents", choices=DOCUMENTS, default="long")
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    args = parser.parse_args(argv)
    rows = [
        row
        for seed in args.seed
        for row in build(seed, args.per_type, args.documents, args.arms)
    ]
    with args.out.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
    print(json.dumps(summary(rows), indent=1))


if __name__ == "__main__":
    main()
