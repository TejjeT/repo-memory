# Roadmap

repo-memory is built in small slices that test the core thesis before adding
infrastructure. Current state, trial results and the detailed next-work order
live in [docs/status.md](docs/status.md). The architectural decision is
[docs/v0-scope.md](docs/v0-scope.md): a deterministic contract and policy layer
over a replaceable backend, **not** a mandatory SQLite/REST/vector service.

## Delivered

| Area | Status | Issues |
|---|---|---|
| Contract: schema, scope hierarchy, provenance, lifecycle states | Done | #1 |
| Permission-aware retrieval contract | Done | #2 |
| Applicability, overrides, supersession, conflict reporting | Done | #11 |
| OpenViking-backed storage path (storage, hierarchy, ACLs, indexing) | Done | #9, #10 |
| Context assembly with budgets and caller-safe evidence | Done | #15 |
| Authenticated callers and external-provider boundary | Done | #20, #28 |
| Read-only MCP tools: `memory_search`, `memory_get` | Done | #4 |
| Bounded coding-agent evaluation (repo only / generic retrieval / repo-memory) | Done; no incremental memory benefit shown; three runs per arm | #5 |
| Governed lifecycle writes with roles and redacted history | Done in-process; OpenViking store is single-writer only | #3 |
| Docs reconciliation | Done | #29 |
| Time-to-correct-context protocol | v0.2: descriptive case study, scanner and leak-checked checkouts built; not frozen | #33 |
| Model-free delivery ablation, calibrated with real supersession rates | Done | #40 |
| External benchmark selection | VibeMemBench recommended (data verified public) | #39 |
| Supersession chains; hidden-successor position | Decided and implemented 2026-12-04 (delegated) | #41 |
| Access-aware resolution survey | Done; no read-time design change now | #44 |
| Distractor experiment | Protocol v0.2, collector built; not frozen | #43 |
| External benchmark study | Draft v0.1 on VibeMemBench; needs a Docker host | #42 |

## Next, in order

Direction decided 2026-11-11: **research and independent measurement**, not a
competing product, and no patent filing. The plan and its reasons are in #38.

1. **Memory-worthiness labels** (#8) — 20 candidates and a labelling form
   exist; the maintainer's labels are pending. Agreement needs a second
   reviewer.
2. **Distractor experiment** (#43) — run first once a model and budget are
   chosen: the cheapest study (short calls) and the one that tests what is
   distinctive about the engine. Pilot, freeze, collect.
3. **External benchmark study** (#42) — VibeMemBench; needs a Docker host as
   well as a model and budget. Measures whether verified experience helps a
   frontier model and whether tool delivery costs anything.
4. **Timing case study** (#33) — descriptive, per case; 141 agentic trials.
5. **OpenViking adapter re-verification** against 0.5.x (needs a live
   server); the backend added a Rules (Beta) API since the adapter was
   verified on 0.4.23.

## Deferred

- **Write tools over MCP** (`memory_propose`, `memory_supersede`,
  `memory_feedback`): a separate decision; the server stays read-only.
- **Conditional writes for the OpenViking lifecycle store**: needs backend
  support; single governing writer until then.

## Not planned unless evidence demands it

- Ingestion/extraction from merged PRs, ADRs or incidents; a GitHub review
  workflow for proposed memories.
- A repo-memory-owned REST API, relational metadata store or vector index.
- Graph databases, event buses or distributed deployment.
- Integrations (Backstage, Jira, incident systems, CI/CD, enterprise identity)
  before the core semantics have demonstrated value.

## History

The original milestone plan (M0 contract → M1 local SQLite/REST reference
implementation → M2 MCP → M3 GitHub workflow → M4 permission hierarchy → M5
evaluation → M6 integrations) was exploratory. M0, the permission hierarchy of
M4, the read-only half of M2 and a bounded M5 evaluation were delivered; the
M1 SQLite/REST stack was superseded by the v0 scope decision. See git history
for the original text.
