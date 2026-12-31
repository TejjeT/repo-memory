"""Company memory for stage 1: ``recall_server.py RULES.json``. Read-only MCP server.

Returns the five rules that best match the query by word overlap (BM25). It is
deliberately ordinary: the study is about recording what a memory returned, not
about returning it better.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

TOP = 5


def words(text: str) -> list[str]:
    return [w[:-1] if w.endswith("s") and len(w) > 3 else w
            for w in re.findall(r"[a-z0-9]+", text.lower())]


def search(rules: list[dict], query: str) -> list[dict]:
    docs = [Counter(words(r["text"])) for r in rules]
    average = sum(sum(d.values()) for d in docs) / len(docs)
    scores = []
    for d in docs:
        total = 0.0
        for w in set(words(query)):
            if d[w]:
                n = sum(1 for other in docs if other[w])
                idf = math.log(1 + (len(docs) - n + 0.5) / (n + 0.5))
                total += idf * d[w] * 2.2 / (d[w] + 1.2 * (0.25 + 0.75 * sum(d.values()) / average))
        scores.append(total)
    best = sorted(range(len(rules)), key=lambda i: (-scores[i], rules[i]["id"]))
    return [rules[i] for i in best[:TOP] if scores[i] > 0]


def main() -> None:
    from mcp.server.mcpserver import MCPServer

    rules = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    server = MCPServer("company-memory")

    @server.tool(description="The company rules, at most five, that best match a description.")
    def memory_search(query: str) -> dict:
        return {"rules": search(rules, query)}

    server.run()


if __name__ == "__main__":
    main()
