# Hindsight

Observed: 2026-12-10. Source: public repository
[vectorize-io/hindsight](https://github.com/vectorize-io/hindsight) at commit
`1c80461` (2026-12-09); API package 1.3.1, coding-agents plugin 0.9.1. MIT
licence, "Copyright (c) 2025 Vectorize AI, Inc." The README says the company
is now Hindsight AI (hindsight.ai) and the project, still MIT, is "now at
[github.com/hindsightai](https://github.com/hindsightai)"; the
`vectorize-io` address still served this commit on 2026-12-28.
Benchmark material from
[vectorize-io/agent-memory-benchmark](https://github.com/vectorize-io/agent-memory-benchmark)
at `d0c47a0` (2026-12-07) and
[vectorize-io/hindsight-datasets](https://github.com/vectorize-io/hindsight-datasets)
at `aec9bdd` (2026-12-07), MIT, "Copyright (c) 2026 Vectorize, Inc."

Read in full or in large part: `README.md`; developer docs for retain, recall,
documents, memories, observations (including "Observation Lifecycle &
Invalidation") and extensions; the coding-agents integration README; the blog
posts of 2026-03-23 (benchmark manifesto) and 2026-12-07 (comparison with a raw
log); the `sdebench` datasheet, generation guide and manifest. Code read:
`engine/search/tags.py` (match modes) and the tag-filter placement in
`engine/memories/pg/recall.py` and `engine/sql/postgresql.py`. Everything else
was surveyed by file listing and keyword search. Shallow clones, so no commit
history. Nothing was installed or run, and no reported number was reproduced.

External, summary or abstract only: the paper
([arXiv 2512.12818](https://arxiv.org/abs/2512.12818)), an ACL 2026 demo paper
([2026.acl-demo.27](https://aclanthology.org/2026.acl-demo.27.pdf)), a
[VentureBeat article](https://venturebeat.com/data/with-91-accuracy-open-source-hindsight-agentic-memory-provides-20-20-vision)
reporting a LongMemEval reproduction by Virginia Tech and The Washington Post,
and the
[Thoughtworks Technology Radar entry](https://www.thoughtworks.com/radar/languages-and-frameworks/hindsight),
which advises comparing it with Mem0 before adopting.

## Documented behavior

- **Positioning.** A general agent memory server: "retain", "recall" and
  "reflect" over isolated memory **banks**, with a per-bank MCP endpoint and
  plugins for many agent frameworks.
- **Retain is LLM extraction.** "The content itself is never stored verbatim;
  what gets stored are the structured facts the LLM extracts from it." Recall
  can nevertheless return "the raw source text chunks from which each fact was
  extracted" (`include_chunks`), so source chunks are kept; the two pages
  disagree on wording.
- **Recall.** Semantic, keyword, graph and temporal search run in parallel,
  are fused and reranked, then trimmed to a token budget. A time window "ranks,
  it does not filter".
- **Observations** are consolidated by a model in the background. New
  evidence "strengthens, weakens or extends an existing belief instead of
  silently replacing it". Deleting a document or memory deletes the
  observations derived from it and re-consolidates the remaining sources.
- **Corrections.** A memory can be edited, invalidated (reversibly) or
  restored; the docs recommend invalidation for facts that are "no longer
  true" or superseded. A document can be re-retained (replacing its content),
  re-tagged or deleted, and has a history log.
- **Small judgment models.** Hindsight ships decision, rerank and embedding
  models for the "small judgments" (decision model Apache-2.0; rerank and
  embed MIT, per the README).
- **Scoping and isolation.** Banks are separate stores. Tags filter recall in
  five modes; the default, `any`, "includes untagged memories", and only the
  `_strict` and `exact` modes exclude them. Boolean tag groups and fuzzy tag
  matching are also offered. A `TenantExtension` authenticates requests and
  selects a PostgreSQL schema; the external `StaticKeysTenantExtension` gives
  each user their own schema. An `OperationValidatorExtension` hook is
  documented for "permission checks and content filtering".
- **Storage.** PostgreSQL with pgvector, or Oracle 23ai; a hosted cloud; a
  local daemon.
- **Coding-agents plugin.** One package wires Claude Code, Codex CLI,
  opencode and about twenty other agents. "Ingestion is fully automatic": a
  repository's git history and the agent's conversations flow into a
  per-repository bank, which is injected when the agent starts. It also keeps
  curated **pages** (architecture, conventions, in-flight work) that the agent
  reads through MCP tools. Its stated premise: the last mile of a fix "hinges
  on a project-specific decision that isn't in the code at all — a rounding
  rule, a retry allowlist, a tie-break policy".

**Code check.** In the PostgreSQL recall path the tag clause is part of each
search arm's `WHERE` clause, ahead of that arm's `ORDER BY … LIMIT` (semantic
arm in `sql/postgresql.py`; temporal and graph-spreading arms in
`memories/pg/recall.py`). Tag filtering therefore constrains candidates before
ranking. Other retrieval paths (Oracle, graph retrieval) were not checked.

**Not found** in the docs read: authored rules with declared scope,
precedence between statements, approved exceptions, or a deterministic
supersession relation. Contradictions are handled by model consolidation and
by manual invalidation.

## How the coding results were produced

**`sdebench`** (Agent Memory Benchmark, the vendor's own benchmark). The
coding-agents README reports, for no memory → Hindsight, mean of three runs:

| Agent | Corrections / task | Cost / task |
|---|---|---|
| Claude Code | 0.85 → 0.36 | $0.445 → $0.338 |
| Codex CLI | 1.34 → 0.47 | $0.577 → $0.276 |
| opencode | 1.20 → 0.80 | $0.634 → $0.553 |

"Accuracy is not what moves — every run solves 60–61 of the 61 either way."

- **Tasks.** 61 bug fixes inside the real `boltons` repository, each hinging on
  "a non-guessable, project-specific decision". The obvious ("naive") fix
  passes the visible repro but fails a held-out test; generator validators
  assert this for every task.
- **Where the decision lives.** `history` (a commit rationale both arms can
  reach with git), 28; `conversation` (a past chat only memory has), 27;
  `conversation-amended` (an early chat amended by a later one, where the
  stale rule is one of the proven naive fixes), 6.
- **Construction.** 52 tasks are planted modules written into the repository;
  9 sit on untested edges of real `boltons` functions. Seven decision
  categories (mapping, set-membership, numeric policy, ordering, collection
  merge, filter rule, invariant). Tasks are generated from trap definitions
  written by the dataset authors.
- **Limits visible in the material.** One repository; the dataset, harness and
  leaderboard are maintained by the memory system's vendor; the datasheet
  notes that a strong agent "reliably mines git history", so `history` tasks
  discriminate mainly for weaker agents.

**CL Bench and the raw-log comparison** (blog, 2026-12-07; the post says "We
build one of those memory systems, so read what follows with that in mind").
On CL Bench, after a schema migration that leaves renamed tables and stale
columns behind, Hindsight held 0.449 (51% correct) while a raw searchable log
fell from 0.451 to 0.215 (30%), on the same small model. On DolphinBench, a
fact-recall benchmark, the two tied (71.3% vs 70.3%); the raw log was slower.

**Added 2026-12-31.** `sdebench` publishes no search arm, and the vendor's
LongMemEval and LoCoMo search baseline was not given conversation dates. See
[the re-analysis](../experiments/published-memory-claims/README.md).

## Interpretation

Hindsight is the closest open-source system to this project's problem
statement on the **coding-agent** side: it claims the same kind of
decision-shaped context and gets it with no authoring. It solves the problem
differently. Decisions are extracted and reconciled by models, not authored
and resolved deterministically.

| Dimension | Hindsight (this commit) | repo-memory |
|---|---|---|
| Primary unit | Extracted fact, consolidated observation, curated page | Engineering Assertion, authored and approved |
| Ingestion | Automatic from git history and sessions; LLM extraction | Governed writes |
| Scope | Bank per repository; tags | Organization → domain → system → repository, plus explicit targets |
| Staleness | Model consolidation; manual invalidation; deletion cascades | Lifecycle states, effective dates, supersession |
| Precedence and exceptions | Not found | Deterministic, tested |
| Access | Tenant schemas; tags in SQL before ranking (default mode admits untagged) | Authorization before resolution and ranking |
| Evaluation | Vendor benchmarks; LongMemEval reproduced externally | Small agent trials (ties); model-free ablation; #43 pending |

Consequences for repo-memory:

1. **Not an engine.** Its consolidation decides what is currently true with a
   model, which AGENTS.md rules out for supersession, exceptions and
   precedence. Retain would also rewrite authored assertions into extracted
   facts.
2. **Not a second backend for now.** Tag filtering before ranking and
   per-tenant schemas are what a backend needs to supply, but adding one
   duplicates the OpenViking role before that adapter is re-verified, and
   would switch off Hindsight's central feature.
3. **The baseline to beat.** Its sdebench result matches this project's own
   pattern: on tasks a good agent can already do, memory changes cost and
   corrections, not success. repo-memory's remaining claim is the cases a
   consolidating model cannot guarantee (scoped exceptions, explicit
   supersession, access before ranking, auditability), won by enough to pay
   for authoring. Proposed tests are in
   [the re-test of published claims](../experiments/published-memory-claims/README.md).
4. **A relevant dataset.** sdebench's `conversation-amended` tasks are
   stale-rule cases graded by tests, the agentic counterpart of #43. With six
   tasks they are too few to decide anything alone.

Not verified: every reported number (no runs reproduced), the hosted service,
the Oracle and graph retrieval paths, the published paper beyond its abstract,
and any version other than this commit.
