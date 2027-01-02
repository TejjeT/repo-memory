"""Pick the notes that may apply to a file, before anyone edits it. No model is called.

    python match.py SOURCES PATH < task.txt

A note comes from a merge request, and ``SOURCES/changes/files.json`` says which files that
merge request touched. This gives every note a scope without anybody writing one. A note
scores by

- words it shares with the file's path, the task and the file's content (BM25), and
- how much of the file's path is in the paths its merge request touched.

The 30 best are shown, plus the 10 best of those whose merge request changed a lint rule and
touched a file of the same kind, because such a rule holds for every file of that kind. The
numbers were chosen on the 40 rules of pilot 2 and are not changed after that.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import NamedTuple

BEST, ENFORCED, WORDS_WEIGHT = 30, 10, 1 / 20
FILES_READ = 60  # of a merge request
_NOTE = re.compile(r"- (\S+) \[!(\d+)\]\(\S+\): (.*)")
_LINT = re.compile(r"(rubocop/cop/|(ee/)?tooling/eslint-config/eslint-local-rules/|eslint\.config"
                   r"|\.rubocop\.yml|\.haml-lint|\.stylelint|haml_lint/)")
_KINDS = (  # the first that fits
    ("danger", r"^danger/|(^|/)Dangerfile$"), ("frontend spec", r"(^|/)spec/frontend|_spec\.m?js$"),
    ("spec", r"(^|/)(spec|qa)/|_spec\.rb$"), ("vue", r"\.vue$"), ("js", r"\.(m?js|ts)$"),
    ("graphql", r"\.graphql$"), ("migration", r"/(post_)?migrate/"),
    ("script", r"^(scripts|bin|tooling)/"), ("ruby", r"\.(rb|rake)$"), ("css", r"\.s?css$"),
    ("haml", r"\.haml$"), ("doc", r"\.md$"))


def kind(path: str) -> str:
    return next((name for name, like in _KINDS if re.search(like, path)), "other")


def words(text: str) -> list[str]:
    split = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text).replace("_", " ")
    found = (w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9]+", split))
    return [re.sub(r"(ies|s)$", "", w) if len(w) > 4 else w for w in found if len(w) > 2]


class _Note(NamedTuple):
    line: str
    words: Counter
    length: int
    change: int


class _Change(NamedTuple):
    paths: list[set[str]]
    kinds: set[str]
    lint: bool


def _rarity(counts: Counter, total: int) -> dict[str, float]:
    return {w: math.log(1 + (total - n + 0.5) / (n + 0.5)) for w, n in counts.items()}


class Matcher:
    def __init__(self, sources: Path):
        touched = json.loads((sources / "changes/files.json").read_text(encoding="utf-8"))
        self.notes = []
        for page in sorted((sources / "notes").glob("*.md")):
            for line in page.read_text(encoding="utf-8").splitlines():
                if m := _NOTE.match(line):
                    seen = words(m[3])
                    self.notes.append(_Note(line, Counter(seen), len(seen), int(m[2])))
        self.changes = {}
        for number in {n.change for n in self.notes}:
            files = touched.get(str(number), [])
            self.changes[number] = _Change([set(words(f)) for f in files[:FILES_READ]],
                                           {kind(f) for f in files},
                                           any(_LINT.match(f) for f in files))
        self.mean = sum(n.length for n in self.notes) / max(len(self.notes), 1)
        self.rare = _rarity(Counter(w for n in self.notes for w in n.words), len(self.notes))
        in_paths = Counter(w for c in self.changes.values() for w in set().union(*c.paths))
        self.rare_path = _rarity(in_paths, len(self.changes))
        self.unseen = math.log(1 + (len(self.changes) + 0.5) / 0.5)

    def _path_weight(self, seen: set[str]) -> float:
        return sum(self.rare_path.get(w, self.unseen) for w in seen)

    def pick(self, path: str, text: str) -> list[str]:
        """Note lines for ``path``, best first, then the enforced ones."""
        query, place = set(words(f"{path} {text}")), set(words(path))
        whole = self._path_weight(place) or 1
        near = {number: max((self._path_weight(p & place) for p in c.paths), default=0) / whole
                for number, c in self.changes.items()}
        scored = []
        for i, note in enumerate(self.notes):
            shared = sum(self.rare[w] * note.words[w] * 2.2
                         / (note.words[w] + 1.2 * (0.25 + 0.75 * note.length / self.mean))
                         for w in note.words.keys() & query)
            scored.append((-(shared * WORDS_WEIGHT + near[note.change]), i))
        order = [self.notes[i] for _, i in sorted(scored)]
        same = kind(path)
        standing = [n for n in order[BEST:]
                    if self.changes[n.change].lint and same in self.changes[n.change].kinds]
        return [n.line for n in (*order[:BEST], *standing[:ENFORCED])]


if __name__ == "__main__":
    print("\n".join(Matcher(Path(sys.argv[1])).pick(sys.argv[2], sys.stdin.read())))
