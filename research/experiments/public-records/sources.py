"""Fetch the public material and check which source states each rule. No model.

    python sources.py fetch OUT      # about 26,000 merge requests and 691 pages
    python sources.py coverage OUT   # which source states each case's rule

``OUT/records`` holds merged merge requests as they were written: title, date,
labels and description. Author names are left out and @mentions are removed.
``OUT/docs`` holds GitLab's own development guidelines at a pinned commit.
Nothing fetched belongs in this repository: only links to it do.
"""

from __future__ import annotations

import io
import json
import re
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path, PurePosixPath

from cases import CASES

API = "https://gitlab.com/api/v4/projects/gitlab-org%2Fgitlab/"
DOCS_COMMIT = "506af53e81e023e831a8f763ef1674e170f94fe9"
FIRST, LAST = date(2026, 9, 15), date(2026, 12, 30)

#: Text that states the rule. Used for coverage only, never for scoring.
STATES = {
    "stub-permission": r"stub_ability",
    "endpoint-tier": r"route_setting :tier",
    "database-health": r"GLOBAL_INDICATORS",
    "search-backfill": r"item_to_preload",
    "rate-limit-scope": r"characteristic[- ]hash|scope: \{ ?(project|user|scope):",
    "tool-error": r"Response::Reason|error (category|reason) .{0,40}MCP",
    "lint-grace": r"grace_period_rules",
    "tool-default": r"schema_defaults_spec|No stated defaults",
    "ability-call": r"UseAbilityAllowed",
    "dangerfile-names": r"Danger/TopLevelDefinition",
    "async-component": r"vue-require-define-async-component|defineAsyncComponent",
    "spec-locale": r"RSpec/LocaleMocking|I18n\.with_locale",
}


def _get(endpoint: str, **query) -> bytes:
    url = API + endpoint + "?" + urllib.parse.urlencode(query)
    request = urllib.request.Request(url, headers={"User-Agent": "research-script"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return reply.read()
        except urllib.error.HTTPError as exc:
            if exc.code != 429 and exc.code < 500:
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"gave up on {endpoint}")


def merged_on(day: date) -> list[dict]:
    out: list[dict] = []
    for page in range(1, 50):
        found = json.loads(_get("merge_requests", state="merged", merged_after=f"{day}T00:00:00Z",
                                merged_before=f"{day + timedelta(1)}T00:00:00Z",
                                order_by="created_at", per_page=100, page=page))
        out += found
        if len(found) < 100:
            return out
    raise RuntimeError(f"too many merge requests on {day}")


def record(mr: dict) -> tuple[str, str]:
    """File name and text of one merge request, without people's names."""
    body = re.sub(r"<!--.*?-->", "", mr["description"] or "", flags=re.S)
    body = re.sub(r"(?<![\w/`.])@[A-Za-z][\w.\-]*", "@someone", body)
    slug = "-".join(re.findall(r"[a-z0-9]+", mr["title"].lower()))[:60].strip("-")
    text = (f"# {mr['title']}\n\n!{mr['iid']} | merged {mr['merged_at'][:10]} | "
            f"{', '.join(mr['labels'])}\n\n{body.strip()}\n")
    return f"{mr['merged_at'][:7]}/{mr['iid']}-{slug}.md", text


def fetch(out: Path) -> None:
    if out.exists():
        raise SystemExit(f"{out} exists; choose a new folder")
    days = [FIRST + timedelta(n) for n in range((LAST - FIRST).days + 1)]
    with ThreadPoolExecutor(8) as pool:
        for found in pool.map(merged_on, days):
            for mr in found:
                name, text = record(mr)
                path = out / "records" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8", newline="\n")
    raw = _get("repository/archive.tar.gz", path="doc/development", sha=DOCS_COMMIT)
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for member in tar:
            parts = PurePosixPath(member.name).parts
            if member.isfile() and member.name.endswith(".md") and ".." not in parts:
                path = out.joinpath("docs", *parts[3:])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(tar.extractfile(member).read())


def coverage(out: Path) -> str:
    texts = {kind: {p.relative_to(out / kind).as_posix(): p.read_text(encoding="utf-8")
                    for p in (out / kind).rglob("*.md")} for kind in ("records", "docs")}
    lines = [f"{len(texts['records'])} records, {len(texts['docs'])} pages", "",
             "| Case | Records that state it | Pages that state it |", "|---|---|---|"]
    for case in CASES:
        if case.id in STATES:
            hits = {k: sum(re.search(STATES[case.id], t) is not None for t in v.values())
                    for k, v in texts.items()}
            lines.append(f"| `{case.id}` | {hits['records']} | {hits['docs']} |")
    return "\n".join(lines)


if __name__ == "__main__":
    action, folder = sys.argv[1], Path(sys.argv[2])
    print(coverage(folder) if action == "coverage" else fetch(folder) or "fetched")
