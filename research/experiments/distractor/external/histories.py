"""Enumerate candidate rule histories in the PEP and RFC corpora (#43 external set).

DRAFT. No model is called and nothing is downloaded: the operator passes a local
PEP checkout, and the RFC index is the committed snapshot (rfc_index.py).

    python histories.py --peps <python/peps checkout>/peps [--summary] \
        [--held-out-seed N --manifest manifest.jsonl]

A *history* is a connected component of replacement links (RFC ``obsoletes`` /
``obsoleted-by``; PEP ``Replaces`` / ``Superseded-By``). Counts here are an
upper bound on eligible histories: each still needs a concrete question whose
answer differs between the old and the governing text, verified in the source
text by a person. Partial updates (RFC ``updates``) are counted separately;
they never remove the older document.

``--held-out-seed`` prints the held-out processing order (DESIGN.md): RFC
candidates whose one-hop neighbourhood shares no document with any
construction case's, shuffled once with the given seed. Candidates are taken
strictly in this order; each is built into a case or logged as an exclusion.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
RELATIONS = ("obsoletes", "obsoleted-by", "updates", "updated-by")
NORMATIVE = {"INTERNET STANDARD", "DRAFT STANDARD", "PROPOSED STANDARD", "BEST CURRENT PRACTICE"}
PEP_IN_FORCE = {"Final", "Active", "Accepted"}
PEP_ADOPTED = PEP_IN_FORCE | {"Superseded"}


def components(nodes: set[str], edges: set[tuple[str, str]]) -> list[set[str]]:
    neighbours: dict[str, set[str]] = {n: set() for n in nodes}
    for a, b in edges:
        neighbours[a].add(b)
        neighbours[b].add(a)
    seen: set[str] = set()
    out = []
    for start in sorted(nodes):
        if start in seen:
            continue
        stack, part = [start], set()
        while stack:
            node = stack.pop()
            if node in part:
                continue
            part.add(node)
            stack.extend(neighbours[node] - part)
        seen |= part
        out.append(part)
    return out


def rfc_histories(index: Path) -> dict:
    spec = importlib.util.spec_from_file_location("distractor_rfc_index", HERE / "rfc_index.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    docs = {doc: {**row, **{tag: set(row[tag]) for tag in RELATIONS}}
            for doc, row in module.load(index).items()}
    published = {d for d, v in docs.items() if v["status"] != "NOT ISSUED"}
    replace = {(o, n) for o, v in docs.items() for n in v["obsoleted-by"]}
    replace |= {(o, n) for n, v in docs.items() for o in v["obsoletes"]}
    replace = {(o, n) for o, n in replace if o in published and n in published}
    replaced = {o for o, _ in replace}
    kept = []
    for part in components({d for e in replace for d in e}, replace):
        heads = sorted(d for d in part if d not in replaced)
        olds = sorted(part - set(heads))
        normative_heads = [h for h in heads if docs[h]["status"] in NORMATIVE]
        unmarked_old = [o for o in olds if docs[o]["status"] in NORMATIVE]
        in_force_old = [o for o in olds if docs[o]["status"] != "HISTORIC"]
        hood = set(part).union(*(docs[d][t] for d in part for t in RELATIONS))
        # Index-only estimate, before any topic filter: does dropping documents
        # marked obsoleted-by (arm L4S) leave what following the delivered
        # documents' own ``obsoletes`` links leaves (arm RM)?
        delivered = {d for d in hood & published if docs[d]["status"] != "HISTORIC"}
        named = set().union(*(docs[d]["obsoletes"] for d in delivered))
        kept.append({
            "documents": sorted(part, key=lambda d: int(d[3:])),
            "neighbourhood": sorted(hood & published, key=lambda d: int(d[3:])),
            "heads": heads,
            "head_years": sorted({docs[h]["year"] for h in heads}),
            "normative_head": bool(normative_heads),
            "unmarked_normative_predecessors": unmarked_old,
            "unmarked_predecessors": in_force_old,
            "l4s_equals_rm_index_only": (
                {d for d in delivered if not docs[d]["obsoleted-by"]} == delivered - named),
            "ietf_stream": all(docs[d]["stream"] == "IETF" for d in part),
        })
    eligible = [h for h in kept if h["normative_head"] and h["unmarked_normative_predecessors"]]
    # build.py's mapping: any predecessor not reclassified HISTORIC reaches L4.
    broad = [h for h in kept if h["normative_head"] and h["unmarked_predecessors"]]
    updates = {(o, n) for o, v in docs.items() for n in v["updated-by"]}
    updates |= {(o, n) for n, v in docs.items() for o in v["updates"]}
    live_updates = {
        (o, n) for o, n in updates
        if o in published and n in published and o not in replaced and n not in replaced
        and docs[o]["status"] in NORMATIVE and docs[n]["status"] in NORMATIVE
    }
    return {
        "documents": len(published),
        "replacement_histories": len(kept),
        "with_normative_head": sum(h["normative_head"] for h in kept),
        "with_normative_head_and_unmarked_predecessor": len(eligible),
        "of_those_head_published_2015_or_later": sum(
            max(h["head_years"]) >= 2015 for h in eligible),
        "of_those_head_published_2020_or_later": sum(
            max(h["head_years"]) >= 2020 for h in eligible),
        "documents_per_history": dict(sorted(
            Counter(len(h["documents"]) for h in eligible).items())),
        "with_normative_head_and_any_unmarked_predecessor": len(broad),
        "of_those_head_published_2020_or_later_any": sum(
            max(h["head_years"]) >= 2020 for h in broad),
        "partial_update_pairs_both_in_force_and_normative": len(live_updates),
        "documents_updated_by_such_pairs": len({o for o, _ in live_updates}),
        "candidates": broad,
        "relations": {d: set().union(*(v[t] for t in RELATIONS)) for d, v in docs.items()},
    }


def held_out_order(rfcs: dict, manifest: Path, seed: int) -> dict:
    construction: set[str] = set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if line.strip():
            case = json.loads(line)
            construction |= set(case["history"]) | {c["doc"] for c in case.get("cited", [])}
            for doc in case["history"]:
                construction |= rfcs["relations"].get(doc, set())
    pool = sorted((h for h in rfcs["candidates"] if not set(h["neighbourhood"]) & construction),
                  key=lambda h: int(h["documents"][0][3:]))
    random.Random(seed).shuffle(pool)
    return {"seed": seed, "construction_neighbourhood_documents": len(construction),
            "pool": len(pool),
            "l4s_equals_rm_index_only": sum(h["l4s_equals_rm_index_only"] for h in pool),
            "order": [{"heads": h["heads"], "documents": h["documents"],
                       "head_years": h["head_years"]} for h in pool]}


def pep_histories(directory: Path) -> dict:
    headers: dict[str, dict[str, str]] = {}
    for path in sorted(directory.glob("pep-*.rst")):
        fields: dict[str, str] = {}
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                break
            match = re.match(r"^([A-Za-z-]+):\s*(.*)$", line)
            if match:
                fields[match.group(1).lower()] = match.group(2).strip()
        if "pep" in fields:
            headers[str(int(fields["pep"]))] = fields

    def refs(value: str | None) -> set[str]:
        return {str(int(n)) for n in re.findall(r"\d+", value or "")}

    pairs = {(o, n) for n, h in headers.items() for o in refs(h.get("replaces")) if o in headers}
    pairs |= {(o, n) for o, h in headers.items() for n in refs(h.get("superseded-by"))
              if n in headers}
    replaced = {o for o, _ in pairs}
    kept = []
    for part in components({d for e in pairs for d in e}, pairs):
        heads = sorted((d for d in part if d not in replaced), key=int)
        olds = sorted(part - set(heads), key=int)
        kept.append({
            "documents": sorted(part, key=int),
            "heads": heads,
            "head_status": {h: headers[h].get("status", "") for h in heads},
            "predecessor_status": {o: headers[o].get("status", "") for o in olds},
            "in_force_head": any(headers[h].get("status") in PEP_IN_FORCE for h in heads),
            "adopted_predecessor": any(headers[o].get("status") in PEP_ADOPTED for o in olds),
            "unmarked_predecessor": any(headers[o].get("status") in PEP_IN_FORCE for o in olds),
        })
    eligible = [h for h in kept if h["in_force_head"] and h["adopted_predecessor"]]
    return {
        "documents": len(headers),
        "replacement_histories": len(kept),
        "with_in_force_head_and_adopted_predecessor": len(eligible),
        "of_those_with_predecessor_still_in_force_status": sum(
            h["unmarked_predecessor"] for h in eligible),
        "candidates": eligible,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--peps", type=Path, required=True)
    parser.add_argument("--rfc-index", type=Path, default=HERE / "rfc-index.jsonl.gz")
    parser.add_argument("--summary", action="store_true", help="omit candidate lists")
    parser.add_argument("--held-out-seed", type=int)
    parser.add_argument("--manifest", type=Path, help="construction cases (manifest.jsonl)")
    args = parser.parse_args()
    out = {"peps": pep_histories(args.peps), "rfcs": rfc_histories(args.rfc_index)}
    if args.held_out_seed is not None:
        if args.manifest is None:
            parser.error("--held-out-seed needs --manifest")
        out["held_out"] = held_out_order(out["rfcs"], args.manifest, args.held_out_seed)
    out["rfcs"].pop("relations")
    if args.summary:
        for part in (out["peps"], out["rfcs"]):
            part.pop("candidates")
        if "held_out" in out:
            out["held_out"].pop("order")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
