# Dataset card: #43 external rule-history prototype

**Status, 2026-12-05, revised 2026-12-28.** This is a draft prototype: the construction split only,
not independently reviewed, and not frozen. No model has answered these
questions. The evaluation design is in [DESIGN.md](DESIGN.md).

## Summary

The prototype has 16 closed-option questions, one per distinct rule history,
built from official IETF RFC and Python PEP texts. Each question asks what the
governing text says as of 2026-12-01.
- In `stale-rule` cases, an older document in the same history gives a
  different answer.
- In `complement` and `scoped` cases, both documents stay in force and the
  question falls under the one a reader might wrongly set aside.

The expected answer is established from quoted source text, never from
repo-memory's output. These cases are used to build and debug the #43 external
evaluation and are never counted.

## Composition

| Category | RFC | PEP | Histories |
|---|---|---|---|
| `stale-rule` | 9 | 3 | 12 |
| `complement` | 2 | 0 | 2 |
| `scoped` | 0 | 2 | 2 |
| **Total** | 11 | 5 | **16** (15 groups) |

| Case | Category | Rule | Governing | Source of the wrong answer |
|---|---|---|---|---|
| R01 | stale-rule | JSON encoding in open exchange | RFC 8259 | RFC 4627, 7158, 7159 |
| R02 | stale-rule | CN-ID fallback in TLS server identity checks | RFC 9525 | RFC 6125 |
| R03 | stale-rule | preferred TLS version under BCP 195 | RFC 9325 | RFC 7525 |
| R04 | stale-rule | name of HTTP status 413 | RFC 9110 | RFC 2068, 2616, 7231 |
| R05 | stale-rule | apostrophe in the unreserved set | RFC 3986 | RFC 1738, 1808, 2396 |
| R06 | stale-rule | processing of IPv6 extension headers on path | RFC 8200 | RFC 1883, 2460 |
| R07 | stale-rule | FEC0::/10 in new IPv6 implementations | RFC 4291 | RFC 2373, 3513 |
| R08 | stale-rule | EXRULE in iCalendar | RFC 5545 | RFC 2445 |
| R09 | stale-rule | CBOR deterministic map-key order | RFC 8949 | RFC 7049 |
| P01 | stale-rule | attribute that suppresses `__context__` | PEP 415 | PEP 409 |
| P02 | stale-rule | DB-API method for many parameter sets | PEP 249 | PEP 248 |
| P03 | stale-rule | WSGI response item type under Python 3 | PEP 3333 | PEP 333 |
| C01 | complement | departing from an uppercase "SHOULD" | RFC 2119 | none (RFC 8174 does not define it) |
| C02 | complement | refresh token rotation for confidential clients | RFC 6749 | RFC 9700's rule for public clients |
| S01 | scoped | default source encoding in Python 2.7 | PEP 263 | PEP 3120 (Python 3) |
| S02 | scoped | non-ASCII identifiers in a third-party package | PEP 3131 | PEP 8's rule for the standard library |

All case IDs carry the prefix `EXT-`.

**Other properties:**
- **Security-relevant:** 3 (R02, R03, C02).
- **Governing text from 2020 or later:** 4 (R02, R03, R04, R09).
- **Deliveries:**
  - L4 delivers 2–6 documents.
  - In `stale-rule` cases, RM removes 1–3 of them.
  - In `complement` and `scoped` cases, the L4 and RM deliveries are identical.
  - L4S (L4 without documents marked as replaced) delivers the same documents as
    RM in 15 cases. In R05 it also drops RFC 1738.
- **Options:** two per case (R04 has three). Except in C01, every option
  other than the expected answer is a listed wrong answer, so `other-option`
  can occur only there.

**Exclusion log.** `exclusions.jsonl` records 12 more candidates, each with
a reason. X11 and X12 carry no evidence, and X06 cites only the index:
- 6 excluded;
- 2 ambiguous;
- 2 non-discriminating, one of them also ambiguous;
- 1 second question in a history that already has one;
- 1 held in reserve so it stays eligible for the held-out draw.

## Fields in `manifest.jsonl`

| Field | Content |
|---|---|
| `case_id`, `history_id` | stable IDs |
| `family`, `category`, `security_relevant` | grouping and strata |
| `history`, `cited` | history members, and documents they cite (PEPs only) |
| `topic` | the pattern that selects the corpus from the history and its one-hop neighbours |
| `documents` | the excerpt per document: an anchor pattern, a paragraph count, an occurrence, a label |
| `governing`, `competing`, `scope_evidence` | verbatim quotes with section numbers |
| `question`, `options`, `expected_answer`, `stale_answers` | each stale answer maps to the documents that give it |
| `as_of`, `target_scope`, `scope_check`, `old_rule_still_applies` | when and where the answer holds, and where the old rule still does |
| `stale_strength`, `review_flags`, `review_status`, `split` | what the reviewer must check |

## Sources and licences

| Source | Snapshot |
|---|---|
| RFC index, `https://www.rfc-editor.org/rfc-index.xml` | fetched 2026-12-28; the fields used are committed as `rfc-index.jsonl.gz` |
| RFC texts, `https://www.rfc-editor.org/rfc/rfc{N}.txt` | per-file sha256 in `sources.json` |
| Python PEPs, `https://github.com/python/peps` | commit `11c90dd` (2026-12-01), per-file sha256 |

**PEPs.** Every PEP used or quoted states that it has been placed in the
public domain. PEPs 602, 649, 749 and 773 say "public domain or under the
CC0-1.0-Universal license, whichever is more permissive".

**RFCs.**
- The RFC Editor FAQ says: "All RFCs may be freely reproduced and translated
  (unmodified)."
- Newer RFCs are "subject to BCP 78 and the IETF Trust's Legal Provisions"
  (for example RFC 8259).
- Older ones say they "may be copied and furnished to others … However, this
  document itself may not be modified in any way" (RFC 2616).
- The IETF Trust's
  [Legal Provisions 5.0](https://trustee.ietf.org/documents/trust-legal-provisions/tlp-5/)
  (read 2026-12-28), Section 3.c, license "unmodified portions" outside the
  standards process if each is attributed and names its RFC. The original
  notices must be included for any substantial portion, and above one-fifth of
  the text. They cover RFCs published after 2015-03-25.
- Earlier RFCs stay under the terms in force when they were published. Those
  terms were **not checked** for excerpts.

**What is stored.** The repository holds pointers (document, anchor, paragraph
count), short unmodified quotes as evidence, and decisions. Excerpts are
re-derived locally from the pinned texts at render time, and rendered prompts
are not committed.

**arXiv 2609.31342.**
- The paper ("Stale-Document Poisoning", v1, 2026-09-25) is CC BY 4.0. It
  describes 317 reversals, including 60 software/API and 70 platform-policy
  cases.
- As of 2026-12-05 I found no public data or code release; the paper refers to
  supplementary material.
- It is not used here. It could become a secondary validation set if the
  authors release the data under terms that allow reuse.

## Construction and validation

**Construction.** One builder, an AI coding assistant (Claude Code), worked in
a single session from the source texts, following the rules in DESIGN.md.

**Validation done:**
- `build.py check` passes. It verifies:
  - the snapshot pins;
  - the corpus rule;
  - that every quote appears in its delivered excerpt;
  - the options;
  - the delivery condition for each category;
  - that the governing documents reach RM.
- `render` produced 64 rows: every delivered document is byte-identical across
  arms, L4P is L4 plus the one sentence, L4S and RM
  keep L4's order, no answer key or case ID appears in a
  prompt, and option order is seeded.
- A scoring dry run with a scripted worker and no model reproduced every
  scripted outcome.

**Not done:** independent review, and any model run.

## Limitations

- **One builder, unreviewed.** The builder chose each excerpt's anchor and
  length. Several cases carry review flags.
- **The corpus rule is mechanical.** The topic pattern can drop a relevant
  document or admit a tangential one (RFC 6564 in R06). Documents two hops
  away are never delivered; for example, RFC 3879, which deprecated site-local
  addresses, is missing from R07.
- **C01 is a weak control.** No delivered document gives its wrong answer, and
  a model may know the definition without RFC 2119.
- **Residual conflicts remain.**
  - RM still delivers RFC 1738 in R05. It reaches the corpus through
    `Updates` links. The index lists it as obsoleted by RFCs 4248 and 4266,
    but those replaced only its telnet and gopher sections and sit two hops
    away.
  - RM also still delivers RFC 7045's SHOULD in R06.
- **Construction and held-out sets will differ.** Construction mixes RFCs and
  PEPs; the held-out set will be RFC-only.
- **The model has probably seen these documents in training.** RFC numbers
  also reveal recency.
- **Standards are not a company's engineering decisions.** These sources carry
  no approved repository exceptions, access restrictions or scope hierarchy, so
  the exception clause in the precedence sentence never comes into play.
- **Chance level.** With two options, guessing scores 50%.

## Intended use

- Building and debugging the #43 external evaluation. The held-out set, still
  to be built by the seeded procedure, is the one that gets counted.
- Not a benchmark of model knowledge.
- Not for training or fine-tuning models.

Changes go through `build.py check`. Discussion lives in issue #43.
