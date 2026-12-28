"""Snapshot of the RFC index used by build.py and histories.py (#43 external set).

    python rfc_index.py rfc-index.xml        # writes rfc-index.jsonl.gz beside this file

The RFC Editor serves only the current ``rfc-index.xml``, and it changes with
every new RFC. The snapshot keeps the fields the tools read, so the corpus, the
candidate pool and the seeded held-out order can be reproduced later. The
committed file's hash is pinned in sources.json.
"""

from __future__ import annotations

import gzip
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {"r": "https://www.rfc-editor.org/rfc-index"}
RELATIONS = ("obsoletes", "obsoleted-by", "updates", "updated-by")
SNAPSHOT = Path(__file__).resolve().parent / "rfc-index.jsonl.gz"


def parse(xml: Path) -> list[dict]:
    rows = []
    for entry in ET.parse(xml).getroot().findall("r:rfc-entry", NS):
        row = {"doc": entry.findtext("r:doc-id", namespaces=NS),
               "title": entry.findtext("r:title", default="", namespaces=NS),
               "status": entry.findtext("r:current-status", default="", namespaces=NS),
               "stream": entry.findtext("r:stream", default="", namespaces=NS),
               "month": entry.findtext("r:date/r:month", default="", namespaces=NS),
               "year": int(entry.findtext("r:date/r:year", default="0", namespaces=NS))}
        for tag in RELATIONS:
            ids = [d.text for d in entry.findall(f"r:{tag}/r:doc-id", NS)]
            row[tag] = [d for d in ids if d and d.startswith("RFC")]
        rows.append(row)
    return rows


def write(rows: list[dict], path: Path) -> None:
    text = "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows)
    path.write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))


def load(path: Path = SNAPSHOT) -> dict[str, dict]:
    text = gzip.decompress(path.read_bytes()).decode("utf-8")
    return {row["doc"]: row for row in map(json.loads, text.splitlines())}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    write(parse(Path(sys.argv[1])), SNAPSHOT)
    print(f"{SNAPSHOT.name}: {len(load())} entries")
