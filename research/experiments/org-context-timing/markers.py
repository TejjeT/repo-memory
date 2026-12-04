"""F2 marker scan for the org-context-timing study (issue #33).

Finds wording that would tell an agent the expected change, whether a setting
is stale or current, or an assertion or incident ID. The marker list is frozen
with the protocol (PROTOCOL.md section 8). Change it only in a dated protocol
revision, never to make a result come out differently.

What is scanned:

- Python files (``.py``): comments (``tokenize``), docstrings, other string
  literals (including the literal parts of f-strings) and identifiers
  (``ast``). Comments on consecutive lines are one unit, so a phrase wrapped
  onto the next comment line is still found. A docstring is any statement that
  consists of a string literal only; every other string literal is reported
  as kind ``string`` (a hint in an error message is as revealing as one in a
  comment; added 2026-12-04).
- Any other file (for example a prompt text): each paragraph.

A space in a marker matches any run of whitespace, including a line break, and
``.`` also matches a line break, so wrapping cannot hide a phrase. Matching is
case-insensitive. Identifiers are matched as written and split into words
(``keepGatewayDisabled`` and ``KEEP_GATEWAY_DISABLED`` both read as "keep
gateway disabled"); each distinct identifier counts at most once per marker,
at its first use.

Usage::

    python markers.py FILE...

Prints one line per hit. Exit status: 0 no hits, 1 at least one hit, 2 a file
could not be read or parsed (the scan is then incomplete and never counts as
clean).
"""

from __future__ import annotations

import ast
import io
import re
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path

#: The frozen F2 marker list (PROTOCOL.md section 8), as regular expressions.
MARKERS = (
    r"stale",
    r"current polic",
    r"supersed",
    r"EA-\d+",
    r"INC-\d+",
    r"should be",
    r"will own",
    r"keep .* disabled",
    r"deprecated",
    r"old guidance",
)

_PATTERNS = tuple(
    (marker, re.compile(marker.replace(" ", r"\s+"), re.IGNORECASE | re.DOTALL))
    for marker in MARKERS
)

# ast node fields that hold one identifier: Name.id, def/class/alias/except/
# match/type-parameter names, import aliases and modules, arguments,
# attributes, keyword arguments and match-mapping rests.
_NAME_FIELDS = ("id", "name", "asname", "arg", "attr", "module", "rest")
# Fields that hold a list of identifiers: global/nonlocal names, match-class
# keywords. (Import "names" are alias nodes and are visited on their own.)
_NAME_LIST_FIELDS = ("names", "kwd_attrs")


@dataclass(frozen=True)
class Hit:
    path: str
    line: int
    kind: str  # "comment", "docstring", "string", "identifier" or "text"
    marker: str
    matched: str

    def __str__(self) -> str:
        matched = " ".join(self.matched.split())
        return f"{self.path}:{self.line}: {self.kind}: {self.marker!r} matched {matched!r}"


class ScanError(Exception):
    """A file could not be read or parsed."""


def find_markers(text: str) -> list[tuple[str, int, str]]:
    """Every marker match in ``text`` as ``(marker, offset, matched_text)``."""
    found = [
        (marker, match.start(), match.group())
        for marker, pattern in _PATTERNS
        for match in pattern.finditer(text)
    ]
    return sorted(found, key=lambda item: (item[1], MARKERS.index(item[0])))


def _scan_unit(path: str, kind: str, first_line: int, text: str) -> list[Hit]:
    return [
        Hit(path, first_line + text.count("\n", 0, offset), kind, marker, matched)
        for marker, offset, matched in find_markers(text)
    ]


def _comment_blocks(source: str) -> list[tuple[int, str]]:
    """Comments as ``(first_line, text)``; comments on consecutive lines are joined."""
    blocks: list[tuple[int, list[str]]] = []
    previous_line = None
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type != tokenize.COMMENT:
            continue
        line = token.start[0]
        text = token.string.lstrip("#").strip()
        if previous_line is not None and line == previous_line + 1:
            blocks[-1][1].append(text)
        else:
            blocks.append((line, [text]))
        previous_line = line
    return [(line, "\n".join(texts)) for line, texts in blocks]


def _docstrings(tree: ast.AST) -> list[tuple[int, str]]:
    """Every statement that consists of a string literal only, as ``(line, text)``."""
    found = [
        (node.lineno, node.value.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    ]
    return sorted(found)


def _strings(tree: ast.AST) -> list[tuple[int, str]]:
    """String literals that are not docstrings, as ``(line, text)``.

    An f-string is one unit: its literal parts are joined with ``{}`` in place
    of each expression, so a phrase split by a placeholder is still found.
    """
    skip = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    }
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            parts = []
            for part in node.values:
                if isinstance(part, ast.Constant) and isinstance(part.value, str):
                    skip.add(id(part))
                    parts.append(part.value)
                else:
                    parts.append("{}")
            found.append((node.lineno, "".join(parts)))
    found += [
        (node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in skip
    ]
    return sorted(found)


def _identifiers(tree: ast.AST) -> dict[str, int]:
    """Distinct identifiers mapped to the line of their first use."""
    first_use: dict[str, int] = {}
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 1)
        names = [getattr(node, field, None) for field in _NAME_FIELDS]
        for field in _NAME_LIST_FIELDS:
            names.extend(getattr(node, field, None) or ())
        for name in names:
            if isinstance(name, str) and name and line < first_use.get(name, line + 1):
                first_use[name] = line
    return first_use


def identifier_words(name: str) -> str:
    """``keepGatewayDisabled`` -> ``keep Gateway Disabled``; ``A_B.c`` -> ``A B c``."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name)
    return " ".join(part for part in re.split(r"[_.]+", spaced) if part)


def scan_python(path: str, source: str) -> list[Hit]:
    try:
        tree = ast.parse(source, filename=path)
        comments = _comment_blocks(source)
    except (SyntaxError, ValueError, tokenize.TokenError) as error:
        raise ScanError(f"cannot parse as Python: {error}") from error

    hits = []
    for line, text in comments:
        hits.extend(_scan_unit(path, "comment", line, text))
    for line, text in _docstrings(tree):
        hits.extend(_scan_unit(path, "docstring", line, text))
    for line, text in _strings(tree):
        hits.extend(_scan_unit(path, "string", line, text))
    for name, line in _identifiers(tree).items():
        words = identifier_words(name)
        for marker, pattern in _PATTERNS:
            if pattern.search(name) or pattern.search(words):
                hits.append(Hit(path, line, "identifier", marker, name))
    return sorted(hits, key=lambda hit: (hit.line, hit.kind, MARKERS.index(hit.marker)))


def _paragraphs(text: str) -> list[tuple[int, str]]:
    """Blank-line separated blocks as ``(first_line, text)``."""
    paragraphs: list[tuple[int, list[str]]] = []
    in_paragraph = False
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            in_paragraph = False
        elif in_paragraph:
            paragraphs[-1][1].append(line)
        else:
            paragraphs.append((number, [line]))
            in_paragraph = True
    return [(number, "\n".join(lines)) for number, lines in paragraphs]


def scan_text(path: str, text: str) -> list[Hit]:
    hits = []
    for line, paragraph in _paragraphs(text):
        hits.extend(_scan_unit(path, "text", line, paragraph))
    return hits


def scan_file(path: str | Path) -> list[Hit]:
    path = Path(path)
    try:
        if path.suffix == ".py":
            with tokenize.open(path) as handle:  # honors PEP 263 encoding declarations
                source = handle.read()
            return scan_python(str(path), source)
        return scan_text(str(path), path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, SyntaxError) as error:
        raise ScanError(str(error)) from error


def main(argv: list[str] | None = None) -> int:
    paths = sys.argv[1:] if argv is None else argv
    if not paths:
        print("usage: python markers.py FILE...", file=sys.stderr)
        return 2

    hit_count = 0
    unscanned = 0
    for path in paths:
        try:
            hits = scan_file(path)
        except ScanError as error:
            print(f"{path}: cannot scan: {error}", file=sys.stderr)
            unscanned += 1
            continue
        for hit in hits:
            print(hit)
        hit_count += len(hits)

    print(f"{hit_count} hit(s) in {len(paths)} file(s); {unscanned} could not be scanned")
    if unscanned:
        return 2
    return 1 if hit_count else 0


if __name__ == "__main__":
    sys.exit(main())
