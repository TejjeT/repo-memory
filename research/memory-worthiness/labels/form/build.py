"""Build the labelling form from the candidate files (issue #8).

    python research/memory-worthiness/labels/form/build.py OUT.html

Embeds RM-C and RM-E candidate text, the annotation guide's decision sections
and the shuffled order from TEMPLATE.csv into ``template.html``. The selector's
dispositions are never read, so they cannot reach the form.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]


def _strip_links(md: str) -> str:
    # Relative links do not resolve inside the published page; keep their text.
    return re.sub(r"\[([^\]]+)\]\((?!https?://)[^)]+\)", r"\1", md)


def _sections(text: str, prefix: str) -> dict[str, dict[str, str]]:
    found = {}
    pattern = rf"^## ({prefix}\d+): (.+?)\n(.*?)(?=^---\s*$|^## |\Z)"
    for match in re.finditer(pattern, text, re.M | re.S):
        body = re.sub(
            r"\*\*Proposed disposition[^\n]*\n(?:[^\n]+\n)*", "", match.group(3)
        ).strip()
        found[match.group(1)] = {"title": match.group(2).strip(), "md": _strip_links(body)}
    return found


def build() -> str:
    candidates = _sections((BASE / "candidates.md").read_text(encoding="utf-8"), "RM-C")
    external = (BASE / "candidates-external.md").read_text(encoding="utf-8")
    candidates |= _sections(external, "RM-E")
    sources = external[external.index("## Sources") : external.index("\n---")]
    guide = (BASE / "annotation-guide.md").read_text(encoding="utf-8")
    guide = guide[guide.index("## The question") : guide.index("## Required metadata")]
    with (BASE / "labels/TEMPLATE.csv").open(newline="", encoding="utf-8") as handle:
        order = [row["candidate_id"] for row in csv.DictReader(handle)]
    missing = set(order) ^ set(candidates)
    if missing:
        raise SystemExit(f"candidate files and TEMPLATE.csv disagree: {sorted(missing)}")
    texts = [c["md"].lower() for c in candidates.values()]
    if any("selector" in t and "guess" in t for t in texts):
        raise SystemExit("a candidate still carries selector guesses")
    data = {
        "order": order,
        "candidates": candidates,
        "guide": _strip_links(guide),
        "sources": _strip_links(sources),
        "guideVersion": "0.2",
    }
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return (HERE / "template.html").read_text(encoding="utf-8").replace("/*DATA*/", payload)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build(), encoding="utf-8")
