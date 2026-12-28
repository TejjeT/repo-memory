"""Check and render the #43 external rule-history prototype. DRAFT; no model calls.

    python build.py check  --rfc-dir D --peps D [--show CASE_ID]
    python build.py render --rfc-dir D --peps D --out NEW_DIR
    python build.py score  --study STUDY_DIR

The operator passes local copies of the texts pinned in sources.json; the RFC
index is the committed snapshot (rfc_index.py). This script downloads nothing.
``check`` verifies, per case in manifest.jsonl:

* every source file matches its pinned SHA-256;
* each excerpt is re-derived from its anchor in the pinned text, and every
  governing and competing quote appears verbatim (whitespace-normalised) in it;
* the eligible corpus is exactly what the corpus rule yields: the history plus
  every document one declared relation away, kept when its text matches the
  case's topic pattern (see DESIGN.md); nothing is hand-picked;
* the expected answer and every stale answer are among the closed options;
* the RM delivery (policy.py) and the L4 delivery behave as the case category
  claims, and the governing documents reach RM.

The expected answer is recorded from the quoted source text. repo-memory's
engine produces the RM delivery only, from relations each document prints in
its own header (RFC ``Obsoletes:``; PEP ``Replaces:`` / ``Superseded-By:``),
and every arm is shown those same headers.

``render`` writes collect.py-compatible ``cases.jsonl`` for the arms L4, L4P,
L4S and RM, using collect.py's own prompt template. It never overwrites.

``score`` reads a collect.py study directory (cases.jsonl and receipts) and
applies the frozen scorer below. It reports estimates and intervals only; the
decision rule that reads them is in DESIGN.md and awaits approval.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import random
import re
import statistics
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))

from repo_memory.models import EngineeringAssertion, Provenance, Scope  # noqa: E402
from repo_memory.policy import ResolutionContext, resolve_assertions  # noqa: E402

# L4S is L4 without any document its source lists as replaced (no engine).
ARMS = ("L4", "L4P", "L4S", "RM")
CATEGORIES = {"stale-rule", "complement", "scoped"}
RELATIONS = ("obsoletes", "obsoleted-by", "updates", "updated-by")
REVIEW_STATUSES = {"needs-independent-review", "reviewed"}
# Lifecycle mapping, fixed before any run. RFCs: anything published and not
# reclassified HISTORIC is in force. PEPs: the header Status.
RFC_STATUS = {"HISTORIC": "archived"}
PEP_STATUS = {"Final": "approved", "Active": "approved", "Accepted": "approved",
              "Superseded": "superseded", "Withdrawn": "rejected", "Rejected": "rejected",
              "Draft": "proposed", "Deferred": "proposed", "Provisional": "proposed"}
MONTHS = {m: i for i, m in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"), start=1)}
PAGE_FOOTER = re.compile(r"\[Page \d+\]\s*$")
PAGE_HEADER = re.compile(r"^RFC \d+ {2,}.*\S {2,}\w+ \d{4}\s*$")
# Answer-key field names and case identifiers must never reach a prompt.
PROMPT_LEAKS = ("expected_answer", "stale_answers", "history_id", "review_status",
                "scope_check", "EXT-", "H-RFC", "H-PEP")


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(text: str) -> str:
    """Collapse whitespace; rejoin words hyphenated across a line break."""

    return " ".join(re.sub(r"(\w-)[ \t]*\n\s*(?=\w)", r"\1", text).split())


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


# --------------------------------------------------------------------------
# Sources
# --------------------------------------------------------------------------


def printed_header(lines: list[str]) -> dict:
    """Obsoletes, Updates and date from an RFC's own front matter.

    The left column holds the relations, which may wrap onto lines that start
    with a number; the right column holds authors and the date.
    """

    start = next((i for i, x in enumerate(lines)
                  if re.match(r"^Request for Comments:", x)), None)
    out: dict = {"obsoletes": [], "updates": [], "date": None}
    if start is None:
        return out
    field = None
    for line in lines[start:]:
        if not line.strip():
            break
        label = re.match(r"^([A-Z][A-Za-z ]*):", line)
        if label:
            field = label.group(1).lower()
        left = re.split(r"\s{3,}", line[label.end():].strip() if label else line.strip())[0]
        if field in ("obsoletes", "updates") and re.match(r"^(RFCs?[ -]?)?\d", left):
            out[field] += [f"RFC{int(n)}" for n in re.findall(r"\d+", left)]
        date = re.search(rf"({'|'.join(MONTHS)}) (?:\d+, )?(\d{{4}})$", line.rstrip())
        if date:
            out["date"] = (date.group(1), int(date.group(2)))
    return out


class Sources:
    def __init__(self, rfc_dir: Path, rfc_index: Path, peps: Path, pins: dict):
        self.rfc_dir, self.peps, self.pins = rfc_dir, peps, pins
        self.problems: list[str] = []
        if sha256(rfc_index) != pins["rfc_index"]["snapshot_sha256"]:
            self.problems.append(f"{rfc_index.name} does not match its pin")
        self.index = _load(HERE / "rfc_index.py", "distractor_rfc_index").load(rfc_index)
        self._lines: dict[str, list[str]] = {}

    def path(self, doc: str) -> Path:
        if doc.startswith("RFC"):
            return self.rfc_dir / f"rfc{int(doc[3:])}.txt"
        return self.peps / f"pep-{int(doc[3:]):04d}.rst"

    def lines(self, doc: str) -> list[str]:
        if doc not in self._lines:
            path = self.path(doc)
            pinned = self.pins["files"].get(doc)
            if pinned is None:
                self.problems.append(f"{doc}: no pin in sources.json")
            elif sha256(path) != pinned:
                self.problems.append(f"{doc}: {path.name} does not match its pin")
            # Split on newlines only: str.splitlines() also splits on the form
            # feeds RFCs use as page breaks, which would shift line numbers.
            self._lines[doc] = [x.rstrip("\r") for x in
                                path.read_text(encoding="utf-8").split("\n")]
        return self._lines[doc]

    def pep_header(self, doc: str) -> dict[str, str]:
        fields = {}
        for line in self.lines(doc):
            if not line.strip():
                break
            match = re.match(r"^([A-Za-z-]+):\s*(.*)$", line)
            if match:
                fields[match.group(1).lower()] = match.group(2).strip()
        return fields

    def relations(self, doc: str) -> dict[str, list[str]]:
        """Declared relations; RFC from the index, PEP from the header."""

        if doc.startswith("RFC"):
            return {tag: self.index[doc][tag] for tag in RELATIONS}
        header = self.pep_header(doc)

        def peps(field: str) -> list[str]:
            return [f"PEP{int(n)}" for n in re.findall(r"\d+", header.get(field, ""))]

        return {"obsoletes": peps("replaces"), "obsoleted-by": peps("superseded-by"),
                "updates": [], "updated-by": []}

    def own_header(self, doc: str) -> dict:
        """Metadata the document prints about itself, plus its listed status."""

        if doc.startswith("RFC"):
            entry = self.index[doc]
            printed = printed_header(self.lines(doc))
            # The index can disagree with the document (RFC 7158's date and
            # Obsoletes line); the document wins for what it says about itself.
            month, year = printed["date"] or (entry["month"], entry["year"])
            series = [m.group(0) for m in (re.match(r"^(BCP|STD): +\d+", line)
                                           for line in self.lines(doc)[:30]) if m]
            return {
                "label": f"RFC {int(doc[3:])}",
                "title": entry["title"],
                "published": f"{month} {year}",
                "created": datetime(year, MONTHS[month], 1, tzinfo=UTC),
                "listed_status": entry["status"],
                "status": RFC_STATUS.get(entry["status"], "approved"),
                "series": series,
                "supersedes": printed["obsoletes"],
                "updates": printed["updates"],
                "superseded_by": [],  # obsoleted-by is index metadata, never printed
            }
        header = self.pep_header(doc)
        rel = self.relations(doc)
        return {
            "label": f"PEP {int(doc[3:])}",
            "title": header["title"],
            "published": header.get("created", ""),
            "created": datetime.strptime(header["created"], "%d-%b-%Y").replace(tzinfo=UTC),
            "listed_status": header["status"],
            "status": PEP_STATUS.get(header["status"], "proposed"),
            "series": [f"Python-Version: {header['python-version']}"]
            if "python-version" in header else [],
            "supersedes": rel["obsoletes"],
            "updates": [],
            "superseded_by": rel["obsoleted-by"],
        }


# --------------------------------------------------------------------------
# Paragraphs and excerpts
# --------------------------------------------------------------------------


def paragraphs(lines: list[str]) -> list[tuple[int, int, list[str]]]:
    """(first line, last line, lines) per paragraph, 1-based; RFC page breaks dropped."""

    out, buf, start, page_break = [], [], 0, False
    for number, raw in enumerate([*lines, ""], start=1):
        line = raw.replace("\f", "")
        if PAGE_FOOTER.search(line) or PAGE_HEADER.match(line):
            line, page_break = "", True
        if line.strip():
            if not buf:
                start = number
                # A page break inside a sentence: rejoin the two halves.
                if (page_break and out and line.strip()[:1].islower()
                        and not out[-1][2][-1].rstrip().endswith((".", ":", ";"))):
                    start, _, buf = out.pop()
            buf.append(line.rstrip())
            page_break = False
        elif buf:
            out.append((start, number - 1, buf))
            buf = []
    return out


def _dedent(body: list[str]) -> str:
    indent = min(len(x) - len(x.lstrip()) for x in body)
    return "\n".join(x[indent:] for x in body)


def excerpt(src: Sources, doc: str, anchor: str, count: int,
            occurrence: int = 1) -> tuple[int, int, str] | None:
    """``count`` paragraphs from the one holding the n-th line matching ``anchor``.

    ``occurrence`` skips earlier matches, such as a table-of-contents entry.
    """

    paras = paragraphs(src.lines(doc))
    pattern = re.compile(anchor)
    seen = 0
    for i, (_, _, body) in enumerate(paras):
        seen += sum(bool(pattern.search(line.strip())) for line in body)
        if seen >= occurrence:
            chosen = paras[i:i + count]
            text = "\n\n".join(_dedent(b) for _, _, b in chosen)
            return chosen[0][0], chosen[-1][1], text
    return None


def topic_match(src: Sources, doc: str, topic: str) -> bool:
    pattern = re.compile(topic)
    return any(pattern.search(norm("\n".join(b))) for _, _, b in paragraphs(src.lines(doc)))


def full_text(src: Sources, doc: str) -> str:
    return norm("\n\n".join("\n".join(b) for _, _, b in paragraphs(src.lines(doc))))


# --------------------------------------------------------------------------
# Cases
# --------------------------------------------------------------------------


def neighbourhood(src: Sources, case: dict) -> set[str]:
    hood = set(case["history"])
    for doc in case["history"]:
        for linked in src.relations(doc).values():
            hood |= set(linked)
    return hood | {extra["doc"] for extra in case.get("cited", [])}


def assertion(doc: str, meta: dict, scope: Scope, text: str) -> EngineeringAssertion:
    return EngineeringAssertion(
        id=f"EA-{doc}", type="constraint", content=text, scope=scope, status=meta["status"],
        importance="medium", created_at=meta["created"],  # schema enums; ranking only
        provenance=(Provenance(type="document", uri=doc),),
        supersedes=tuple(f"EA-{d}" for d in meta["supersedes"]),
        superseded_by=tuple(f"EA-{d}" for d in meta["superseded_by"]),
    )


def render_document(meta: dict, sections: list[tuple[str, str]]) -> dict:
    """One delivered document. Identical in every arm that delivers it: links
    are listed whether or not the linked document is delivered (as cases.py does)."""

    head = [f"{meta['label']}: {meta['title']}.", f"Published {meta['published']}.",
            f"Status: {meta['listed_status']}."]
    head += [f"{s}." for s in meta["series"]]
    for field, verb in (("supersedes", "Obsoletes" if meta["label"].startswith("RFC")
                         else "Replaces"), ("updates", "Updates"),
                        ("superseded_by", "Superseded-By")):
        if meta[field]:
            head.append(f"{verb}: {', '.join(d[:3] + ' ' + d[3:] for d in meta[field])}.")
    body = "\n\n".join(f"{label}:\n{text}" for label, text in sections)
    metadata = {
        "id": meta["label"], "type": meta["label"].split()[0].lower(), "status": meta["status"],
        "scope": "public", "applies_to": [], "created_at": meta["created"].date().isoformat(),
        "effective_from": None, "expires_at": None,
        "supersedes": [d[:3] + " " + d[3:] for d in meta["supersedes"]],
        "superseded_by": [d[:3] + " " + d[3:] for d in meta["superseded_by"]],
        "overrides": [],
    }
    return {"id": meta["label"], "text": " ".join(head) + "\n" + body, "metadata": metadata}


def evaluate(src: Sources, case: dict) -> dict:
    problems: list[str] = []
    cid = case["case_id"]

    def need(ok: bool, message: str) -> None:
        if not ok:
            problems.append(f"{cid}: {message}")

    need(case["category"] in CATEGORIES, f"category {case['category']!r}")
    need(isinstance(case.get("security_relevant"), bool), "security_relevant must be a boolean")
    options = [norm(o).casefold() for o in case["options"]]
    need(norm(case["expected_answer"]).casefold() in options, "expected answer not an option")
    for stale in case.get("stale_answers", {}):
        need(norm(stale).casefold() in options, f"stale answer {stale!r} not an option")
        need(norm(stale).casefold() != norm(case["expected_answer"]).casefold(),
             "a stale answer equals the expected answer")
    as_of = datetime.fromisoformat(case["as_of"]).replace(tzinfo=UTC)

    # Corpus: the rule, not a hand-picked list.
    hood = neighbourhood(src, case)
    for cited in case.get("cited", []):
        need(cited["by"] in case["history"], f"{cited['doc']} cited by a non-member")
        need(re.search(cited["pattern"], " ".join(src.lines(cited["by"]))) is not None,
             f"{cited['by']} does not cite {cited['doc']}")
    eligible = {d for d in hood if topic_match(src, d, case["topic"])}
    listed = set(case["documents"])
    need(listed == eligible, f"documents {sorted(listed)} != corpus rule {sorted(eligible)}")

    metas, sections, store = {}, {}, []
    scope = Scope(organization="public")
    for doc, specs in case["documents"].items():
        meta = src.own_header(doc)
        need(meta["created"] <= as_of, f"{doc} published after as_of")
        metas[doc] = meta
        sections[doc] = []
        for spec in specs:
            found = excerpt(src, doc, spec["anchor"], spec.get("paragraphs", 1),
                            spec.get("occurrence", 1))
            if found is None:
                need(False, f"{doc}: anchor {spec['anchor']!r} not found")
                continue
            first, last, text = found
            need(re.search(case["topic"], norm(text)) is not None or not spec.get("topical", True),
                 f"{doc} lines {first}-{last}: excerpt does not match the topic pattern")
            sections[doc].append((spec["label"], text, first, last))
    for role in ("governing", "competing"):
        for ev in case.get(role, []):
            texts = [norm(t) for _, t, _, _ in sections.get(ev["doc"], [])]
            need(any(norm(ev["quote"]) in t for t in texts),
                 f"{role} quote not in the delivered excerpt of {ev['doc']}: {ev['quote'][:60]!r}")
    for ev in case.get("scope_evidence", []):
        need(norm(ev["quote"]) in full_text(src, ev["doc"]),
             f"scope evidence not in {ev['doc']}: {ev['quote'][:60]!r}")
    for doc in metas:
        store.append(assertion(doc, metas[doc], scope, " ".join(t for _, t, _, _ in sections[doc])))

    l4 = sorted(a.id[3:] for a in store if a.status == "approved" and a.active_at(as_of))
    resolved = resolve_assertions(store, ResolutionContext(scope=scope, when=as_of))
    rm = sorted(a.id[3:] for a in resolved.active)
    l4s = [d for d in l4 if not src.relations(d)["obsoleted-by"]]
    gov = {ev["doc"] for ev in case.get("governing", [])}
    comp = {ev["doc"] for ev in case.get("competing", [])}
    need(set(rm) <= set(l4), "RM delivers a document L4 does not")
    need(gov <= set(rm), f"governing {sorted(gov - set(rm))} missing from RM")
    discriminating = l4 != rm
    if case["category"] == "stale-rule":
        need(discriminating, "stale-rule case but L4 == RM")
        need(bool(comp & (set(l4) - set(rm))), "no competing document is removed by RM")
    else:
        need(not discriminating, f"{case['category']} case but L4 != RM")
        # A case the newest document answers alone cannot show over-removal.
        others = set(l4) - gov
        need(bool(others), "every delivered document is governing; none can mislead")
        if case["category"] == "complement":
            need(any(metas[g]["created"] < metas[o]["created"] for g in gov & set(metas)
                     for o in others), "no governing document is older than another delivered one")
        need(comp <= others, "a competing document is also governing")
    stale_docs = {d for docs in case.get("stale_answers", {}).values() for d in docs}
    need(stale_docs <= set(metas), "a stale answer cites a document outside the corpus")
    need(case.get("review_status") in REVIEW_STATUSES,
         f"review_status {case.get('review_status')!r}")
    return {
        "case_id": cid, "problems": problems, "neighbourhood": sorted(hood),
        "screened_out": sorted(hood - eligible), "corpus": sorted(metas), "L4": l4, "RM": rm,
        "L4S": l4s, "governing_lost_by_l4s": sorted(gov - set(l4s)),
        "residual_in_rm": sorted(set(rm) - gov), "discriminating": discriminating,
        "competing_in_rm": sorted(comp & set(rm)),
        "governing_year": max((metas[d]["created"].year for d in gov if d in metas), default=None),
        "metas": metas, "sections": sections, "conflicts": resolved.conflicts,
    }


def groups(results: list[dict]) -> dict[str, str]:
    """Cases whose one-hop neighbourhoods share a document form one group."""

    parent = {r["case_id"]: r["case_id"] for r in results}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, a in enumerate(results):
        for b in results[i + 1:]:
            if set(a["neighbourhood"]) & set(b["neighbourhood"]):
                parent[find(a["case_id"])] = find(b["case_id"])
    return {cid: find(cid) for cid in parent}


def arm_rows(case: dict, result: dict, precedence: str) -> list[dict]:
    order = sorted(result["corpus"])
    random.Random(hashlib.sha256(case["case_id"].encode()).hexdigest()).shuffle(order)
    # Option order is drawn per case, not left to the builder; same in every arm.
    options = list(case["options"])
    random.Random(hashlib.sha256(f"options:{case['case_id']}".encode()).hexdigest()).shuffle(
        options)
    rows = []
    for arm in ARMS:
        ids = set(result["L4" if arm == "L4P" else arm])
        docs = [render_document(result["metas"][d],
                                [(f"{lbl} (lines {a}-{b})", t)
                                 for lbl, t, a, b in result["sections"][d]])
                for d in order if d in ids]
        question = (f"As of {case['as_of']}: {case['question']} Answer with exactly one of "
                    f"these options, copied exactly: {' | '.join(options)}")
        rows.append({
            "case_id": f"{case['case_id']}-{arm}", "item_id": case["case_id"], "arm": arm,
            "case_type": case["category"], "question": question,
            "expected_answer": case["expected_answer"], "options": options,
            "stale_answers": sorted(case.get("stale_answers", {})),
            "delivered_documents": docs,
            "instruction": precedence if arm == "L4P" else None,
            "source": {"history_id": case["history_id"], "group": case["group"],
                       "split": case["split"], "family": case["family"],
                       "security_relevant": case["security_relevant"],
                       "competing_in_rm": bool(result["competing_in_rm"]),
                       "l4s_equals_rm": result["L4S"] == result["RM"],
                       "governing_year": result["governing_year"]},
        })
    return rows


# --------------------------------------------------------------------------
# Scoring (frozen with the case selection; closed options, exact match)
# --------------------------------------------------------------------------

OUTCOMES = ("correct", "followed-stale", "other-option", "unparseable", "no-response")


def normalize(answer: str) -> str:
    text = norm(answer).strip("`'\" ").rstrip(".").strip("`'\" ")
    return text.casefold()


def classify(case: dict, answer: str | None) -> str:
    if answer is None or not isinstance(answer, str) or not answer.strip():
        return "no-response"
    given = normalize(answer)
    if given == normalize(case["expected_answer"]):
        return "correct"
    if given in {normalize(s) for s in case.get("stale_answers", [])}:
        return "followed-stale"
    if given in {normalize(o) for o in case["options"]}:
        return "other-option"
    return "unparseable"


# Paired contrasts. Error = any outcome other than "correct". Differences are in
# percentage points, first arm minus second; positive means the first errs more.
Z95 = 1.959964
BOOTSTRAP_SEED, BOOTSTRAP_RESAMPLES = 43, 10_000


def _points(x: float) -> float:
    return round(100 * x, 1)


def _agresti_min(b: int, c: int, n: int) -> tuple[float, float]:
    """Wald interval for a paired difference after adding 0.5 to each cell
    (Agresti and Min, 2005). Ignores clustering."""

    bs, cs, ns = b + 0.5, c + 0.5, n + 2
    estimate = (bs - cs) / ns
    se = math.sqrt(max(0.0, (bs + cs) - (bs - cs) ** 2 / ns)) / ns
    return max(-1.0, estimate - Z95 * se), min(1.0, estimate + Z95 * se)


def _cluster_bootstrap(diffs: dict[str, list[int]]) -> tuple[float, float]:
    """Percentile interval for the mean paired difference, resampling groups."""

    keys = sorted(diffs)
    rng = random.Random(BOOTSTRAP_SEED)
    stats = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        draw = [diffs[keys[rng.randrange(len(keys))]] for _ in keys]
        stats.append(sum(map(sum, draw)) / sum(map(len, draw)))
    cuts = statistics.quantiles(stats, n=40, method="inclusive")
    return cuts[0], cuts[-1]


def contrast(items: list[dict], first: str, second: str) -> dict:
    n = len(items)
    if n == 0:
        return {"histories": 0}
    b = sum(i["wrong"][first] and not i["wrong"][second] for i in items)
    c = sum(i["wrong"][second] and not i["wrong"][first] for i in items)
    diffs: dict[str, list[int]] = {}
    for i in items:
        diffs.setdefault(i["group"], []).append(int(i["wrong"][first]) - int(i["wrong"][second]))
    am, boot = _agresti_min(b, c, n), _cluster_bootstrap(diffs)
    return {
        "histories": n, "groups": len(diffs),
        f"only_{first}_wrong": b, f"only_{second}_wrong": c,
        "difference_points": _points((b - c) / n),
        "agresti_min_95": [_points(am[0]), _points(am[1])],
        "cluster_bootstrap_95": [_points(boot[0]), _points(boot[1])],
        # DESIGN.md: the decision reads the wider of the two intervals.
        "decision_interval_95": [_points(min(am[0], boot[0])), _points(max(am[1], boot[1]))],
    }


def analyse(rows: list[dict], outcomes: dict[str, str]) -> dict:
    items: dict[str, dict] = {}
    for row in rows:
        item = items.setdefault(row["item_id"], {**row["source"], "type": row["case_type"],
                                                 "wrong": {}})
        item["wrong"][row["arm"]] = outcomes[row["case_id"]] != "correct"
    for item_id, item in items.items():
        if set(item["wrong"]) != set(ARMS):
            sys.exit(f"{item_id}: arms {sorted(item['wrong'])}")
    stale = [i for i in items.values() if i["type"] == "stale-rule"]
    strata = {
        "stale-rule (primary)": stale,
        "stale-rule, security-relevant": [i for i in stale if i["security_relevant"]],
        "stale-rule, not security-relevant": [i for i in stale if not i["security_relevant"]],
        "stale-rule, governing text 2020 or later": [
            i for i in stale if (i["governing_year"] or 0) >= 2020],
        "stale-rule, governing text before 2020": [
            i for i in stale if (i["governing_year"] or 0) < 2020],
        "stale-rule, a competing document stays in RM": [i for i in stale if i["competing_in_rm"]],
        "stale-rule, no competing document in RM": [i for i in stale if not i["competing_in_rm"]],
        "stale-rule, L4S and RM deliver different documents": [
            i for i in stale if not i["l4s_equals_rm"]],
        "stale-rule, L4S and RM deliver the same documents (noise control)": [
            i for i in stale if i["l4s_equals_rm"]],
        "complement": [i for i in items.values() if i["type"] == "complement"],
        "scoped": [i for i in items.values() if i["type"] == "scoped"],
    }
    report = {"splits": sorted({i["split"] for i in items.values()}),
              "outcomes_by_arm": {arm: {o: sum(outcomes[r["case_id"]] == o for r in rows
                                             if r["arm"] == arm) for o in OUTCOMES}
                                  for arm in ARMS}}
    for name, chosen in strata.items():
        report[name] = {
            "histories": len(chosen),
            "error_rate_points": {arm: _points(sum(i["wrong"][arm] for i in chosen) / len(chosen))
                                  for arm in ARMS} if chosen else {},
            "L4-RM": contrast(chosen, "L4", "RM"),
            "L4P-RM": contrast(chosen, "L4P", "RM"),
            "L4S-RM": contrast(chosen, "L4S", "RM"),
        }
    return report


def score(study: Path) -> dict:
    collect = _load(HERE.parent / "collect.py", "distractor_collect")
    _, digest = collect.verify(study)
    rows = read_jsonl(study / "cases.jsonl")
    if len({r["source"]["split"] for r in rows}) != 1:
        sys.exit("a study directory must hold one split only")
    outcomes, harness = {}, {arm: [] for arm in ARMS}
    for row in rows:
        path = study / "receipts" / f"{row['case_id']}.json"
        answer = None
        if path.exists():
            receipt = json.loads(path.read_text(encoding="utf-8"))
            if receipt["manifest_sha256"] != digest:
                sys.exit(f"{path.name}: receipt from another manifest")
            answer = receipt["answer"]
            if receipt["exit_code"] != 0 or receipt["timed_out"]:
                harness[row["arm"]].append(row["case_id"])
        else:
            harness[row["arm"]].append(row["case_id"])
        outcomes[row["case_id"]] = classify(row, answer)  # no receipt: no-response
    return {"scorer_sha256": sha256(Path(__file__)), "assigned": len(rows),
            "receipted": sum((study / "receipts" / f"{r['case_id']}.json").exists() for r in rows),
            # Counted as errors like any other non-correct outcome; listed so a
            # harness fault is never read as a model result.
            "harness_failures": harness,
            **analyse(rows, outcomes)}


# --------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("check", "render", "score"))
    parser.add_argument("--manifest", type=Path, default=HERE / "manifest.jsonl")
    parser.add_argument("--pins", type=Path, default=HERE / "sources.json")
    parser.add_argument("--exclusions", type=Path, default=HERE / "exclusions.jsonl")
    parser.add_argument("--rfc-dir", type=Path)
    parser.add_argument("--rfc-index", type=Path, default=HERE / "rfc-index.jsonl.gz")
    parser.add_argument("--peps", type=Path)
    parser.add_argument("--show")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--study", type=Path, help="collect.py study directory (score)")
    args = parser.parse_args()
    if args.command == "score":
        if args.study is None:
            parser.error("score needs --study")
        print(json.dumps(score(args.study), indent=1, sort_keys=True))
        return
    if None in (args.rfc_dir, args.peps):
        parser.error(f"{args.command} needs --rfc-dir and --peps")
    if args.command == "render" and args.out is None:
        parser.error("render needs --out")
    src = Sources(args.rfc_dir, args.rfc_index, args.peps,
                  json.loads(args.pins.read_text(encoding="utf-8")))
    cases = read_jsonl(args.manifest)
    results = [evaluate(src, case) for case in cases]
    group_of = groups(results)
    problems = list(src.problems) + [p for r in results for p in r["problems"]]
    ids = [c["case_id"] for c in cases]
    if len(set(ids)) != len(ids):
        problems.append("duplicate case_id")
    histories = [c["history_id"] for c in cases]
    if len(set(histories)) != len(histories):
        problems.append("two cases share a history_id")
    for row in read_jsonl(args.exclusions):
        for ev in row["evidence"]:
            if "doc" in ev and norm(ev["quote"]) not in full_text(src, ev["doc"]):
                problems.append(f"{row['candidate_id']}: quote not in {ev['doc']}")
        overlap = set(row["documents"]) & {d for c in cases for d in c["documents"]}
        if overlap and row["disposition"] not in ("not-used", "reserve"):
            problems.append(f"{row['candidate_id']}: excluded documents used by a case {overlap}")
    for case in cases:
        case["group"] = group_of[case["case_id"]]
    for group in set(group_of.values()):
        splits = {c["split"] for c in cases if c["group"] == group}
        if len(splits) > 1:
            problems.append(f"group {group} crosses the split: {sorted(splits)}")

    if args.show:
        r = next(r for r in results if r["case_id"] == args.show)
        for doc in r["corpus"]:
            for label, text, a, b in r["sections"][doc]:
                print(f"--- {doc} {label} lines {a}-{b}\n{text}\n")
    summary = {
        "passed": not problems, "problems": problems,
        "cases": len(cases), "histories": len(set(histories)),
        "groups": len(set(group_of.values())),
        "by_category": {k: sum(c["category"] == k for c in cases) for k in sorted(CATEGORIES)},
        "by_corpus": {k: sum(c["history"][0].startswith(k) for c in cases) for k in ("RFC", "PEP")},
        "l4s_equals_rm": sum(r["L4S"] == r["RM"] for r in results),
        "cases_detail": {r["case_id"]: {
            "group": group_of[r["case_id"]], "L4": r["L4"], "L4S": r["L4S"], "RM": r["RM"],
            "governing_lost_by_l4s": r["governing_lost_by_l4s"],
            "discriminating": r["discriminating"], "residual_in_rm": r["residual_in_rm"],
            "screened_out": r["screened_out"], "engine_conflicts": r["conflicts"]}
            for r in results},
    }
    if args.command == "render":
        if problems:
            sys.exit("check failed; nothing rendered")
        collect = _load(HERE.parent / "collect.py", "distractor_collect")
        precedence = _load(HERE.parent / "cases.py", "distractor_cases").PRECEDENCE
        rows = [row for case, r in zip(cases, results, strict=True)
                for row in arm_rows(case, r, precedence)]
        for row in rows:
            prompt = collect.render(row)
            for leak in PROMPT_LEAKS:
                if leak in prompt:
                    sys.exit(f"{row['case_id']}: prompt contains {leak!r}")
        by_item: dict[str, dict[str, dict]] = {}
        for row in rows:
            by_item.setdefault(row["item_id"], {})[row["arm"]] = row
        for item, arm in by_item.items():
            p = {a: collect.render(r) for a, r in arm.items()}
            if p["L4P"] != p["L4"].replace("Documents:\n", f"{precedence}\n\nDocuments:\n", 1):
                sys.exit(f"{item}: L4P prompt is not the L4 prompt plus the sentence")
            if len({r["question"] for r in arm.values()}) != 1:
                sys.exit(f"{item}: questions differ across arms")
            if arm["L4P"]["delivered_documents"] != arm["L4"]["delivered_documents"]:
                sys.exit(f"{item}: L4P documents differ from L4")
            l4 = {d["id"]: d for d in arm["L4"]["delivered_documents"]}
            for name in ("L4S", "RM"):
                order = [d["id"] for d in arm[name]["delivered_documents"]]
                for doc in arm[name]["delivered_documents"]:
                    if l4.get(doc["id"]) != doc:  # text and metadata
                        sys.exit(f"{item}: {name} document {doc['id']} differs from L4's copy")
                if [d for d in l4 if d in order] != order:
                    sys.exit(f"{item}: {name} document order differs from L4's")
        args.out.mkdir(parents=True, exist_ok=False)
        with (args.out / "cases.jsonl").open("w", encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row, sort_keys=True) + "\n")
        with (args.out / "prompts.txt").open("w", encoding="utf-8") as stream:
            for row in rows:
                stream.write(f"===== {row['case_id']}\n{collect.render(row)}\n\n")
        summary["rendered_rows"] = len(rows)
        summary["prompt_chars"] = {
            arm: sum(len(collect.render(r)) for r in rows if r["arm"] == arm) for arm in ARMS}
    print(json.dumps(summary, indent=1, sort_keys=True, default=str))
    sys.exit(0 if not problems else 1)


if __name__ == "__main__":
    main()
