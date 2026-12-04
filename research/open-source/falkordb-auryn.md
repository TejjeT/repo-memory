# FalkorDB Auryn

Observed: 2026-12-04. Source: public repository
[FalkorDB/code-graph](https://github.com/FalkorDB/code-graph) at commit
`f87fbbc` (2026-12-03); `FalkorDB/Auryn` resolves to the same commit. Package
`falkordb-auryn` 0.8.13 (PyPI, 2026-12-03). MIT licence. Release 0.1.0
(2026-11-16) was published under SSPL-1.0; the changelog records the move to
MIT and PyPI shows MIT from 0.8.1, uploaded the same day.

Read in full or in large part: `README.md`, `docs/graph-model.md`,
`docs/architecture.md`, ADRs 0004 and 0008, the status and decision sections
of ADRs 0001–0003 and 0005–0007, `CHANGELOG.md`, `benchmarks/README.md`,
`benchmarks/agent/` (both READMEs, `run_ab.py`, the four task files,
`priming/`), `benchmarks/hook/README.md`, and the tool registration in
`packages/core/src/auryn/mcp/server.py`. Everything else was surveyed by file
listing and keyword search. Shallow clone, so no commit history. Nothing was
installed or run. falkordb.com was refused by the network proxy and is unread.

## Documented behavior

- **Positioning.** "The codegraph for your coding agents": parse a repository
  into a FalkorDB property graph that the agent traverses over MCP, citing
  file and line "instead of grepping and guessing".
- **Graph model.** One vocabulary across languages: `Function`/`Method`,
  types, `File`, `Table`, `APIEndpoint`; edges `CALLS`, `EXTENDS`,
  `IMPLEMENTS`, `DEPENDS_ON`, `READS`/`WRITES`, plus cross-language seams
  (HTTP, ORM, gRPC, events). Sixteen languages and live SQL/Oracle schemas.
- **Edge provenance.** Every `CALLS` edge carries `resolution` (`name`,
  `resolved`, `inferred`, `external`). The ingestor rule is "emit no edge
  rather than a wrong one".
- **Identifiers.** Each node `id` is "stable (the same source symbol always
  produces the same id)", hierarchical and project-scoped, for example
  `go://<project>/package/<pkg>.func.<name>(<param-types>)`. Exported symbols
  also carry a project-independent `linkage_key`. An unresolved call into
  another repository becomes a placeholder node that is healed when the
  defining repository is ingested into the same graph (ADR 0004).
- **Freshness.** Incremental graph-level delta sync on commit, branch switch
  or save (ADRs 0002, 0003, 0005); "about 150x faster than a full re-ingest"
  on Django.
- **Git and GitHub layer** (ADR 0008, accepted 2026-11-22). Opt-in and public
  repositories only: commits, authors, pull requests, issues, releases and
  check runs, joined to code by stable keys. The intended ownership rollup is
  marked "not yet implemented".
- **MCP.** Read tools (`locate`, `search_code`, `related`, `path_between`,
  `get_entities`, `get_schema`, `run_cypher`) issue only `GRAPH.RO_QUERY`;
  `index_repository` and `ingest_repository` write. `auryn install` also adds
  a SessionStart rule and a PreToolUse nudge so that agents use the graph.
- **Sharing.** Point a team at one remote FalkorDB, or copy the Redis RDB file.

**Not found** in the docs, ADRs or a keyword search of `packages/core`:
decisions, rules or ADRs as graph objects; lifecycle states, supersession or
precedence between statements; per-caller authorization. The server's own
docstring says "one session can query and index across ALL graphs on the
instance"; access control is whatever the FalkorDB credentials allow. The
architecture page's "one server instance binds one graph" is out of date on
this point.

## How the README's Django result was produced

The headline (accuracy 22% → 92%, time −66%, cost −47%) is "Round 2" in
`benchmarks/agent/README.md`.

- **Tasks.** Three questions in `tasks-django-hard.json`: the full call
  closure of `reverse`, the transitive impact of `get_resolver`, and the
  callers of `import_string`. Each has 3–5 gold "key facts", written by the
  authors and "verified against the Django code graph", that is, against the
  tool under test.
- **Arms.** Headless Claude Code (`claude -p`, model `sonnet`, 25-turn cap,
  300 s timeout) with all its tools. Arm B adds the MCP server and a priming
  prompt.
- **Scoring.** Key-fact coverage, `(covered + 0.5·partial) / total`, graded by
  a second `claude -p` call (default `sonnet`) that must quote the answer. The
  arm is not passed to the judge, but graph answers cite node ids. No human
  scoring is described.
- **Runs.** Not stated. The harness defaults to one repetition and the
  README's command passes none. Result directories are git-ignored, so no raw
  runs are in the repository.
- **Failures.** An arm-A timeout is scored 0 and 300 s; the summary code
  counts a missing cost or token record as zero.
- **Reproducibility.** The findings credit single-call tools
  (`behavioral_inventory`, `impact_of`, `who_calls`) that the current
  changelog removes (#916); `behavioral_inventory` no longer appears in the
  source.
- **Counter-evidence in the same file.** Round 1 (four easier questions) tied
  on accuracy (1.00 each) and the graph arm cost more ($0.28 vs $0.19). The
  test-scored SWE-bench Verified A/B (`README-swe.md`) has no results yet.

## Interpretation

Auryn is a structural code index, not engineering memory. It answers "what
calls what" from current source, which is the live-retrieval side of this
project's guiding question. The headline is a three-question, LLM-judged
result whose gold facts were checked against the tool's own graph: it shows
the tool answers the questions it was built for, not a general improvement in
agent outcomes. Independent work points the same way. Codebase-Memory
([arXiv 2603.27277](https://arxiv.org/abs/2603.27277)) scored 0.83 against
0.92 for file exploration, at about a tenth of the tokens, graded by its first
author. [arXiv 2611.07286](https://arxiv.org/abs/2611.07286) found that map
workflows cut tokens by 17–26% on SWE-bench Pro while resolution stayed level
(44.3–50.6% vs 49.0%).

| Dimension | Auryn (this commit) | repo-memory |
|---|---|---|
| Primary unit | Code symbol and edge, derived from source | Engineering Assertion, authored and approved |
| Scope | Project; repositories co-located in one graph | Organization → domain → system → repository, plus explicit targets |
| Cross-repository | Placeholder healing by linkage key | Declared applicability |
| Provenance | `resolution` per edge; file and line; opt-in Git/GitHub layer | Typed provenance with caller-safe redaction |
| Freshness | Incremental resync from source | Lifecycle states, effective dates, supersession |
| Precedence and exceptions | Not found | Deterministic, tested |
| Per-caller authorization | Not found; every graph on an instance is reachable | Before resolution and ranking |
| Agent interface | MCP, hooks, CLI, web viewer | Read-only MCP reference |
| Evaluation | Small LLM-judged A/B; ingest and freshness benchmarks | Small agent trials (ties); model-free ablation |

Consequences for repo-memory:

1. **No overlap in the core.** Auryn derives facts that can be rebuilt from
   code; repo-memory holds assertions that cannot. Nothing here changes the
   open items.
2. **A possible integration point, not a recommendation.** Stable node ids
   could name code-level targets: an `applies_to` entry of kind `component`,
   or a provenance `uri`, could carry an id such as
   `python://billing/module/billing.core.func.charge(amount)`. Ids embed
   signatures and the project name chosen at ingest, so a signature change
   yields a new id. A reference would need revalidation, as Copilot does for
   its citations.
3. **Benchmark lessons for #42.** Report per-task results and repetitions,
   keep gold answers independent of any arm's tooling, include easy controls,
   and commit raw runs. Auryn's own Round 1 shows that the sign of the effect
   depends on the task mix.

Not verified: the reported numbers (no raw runs), website claims, team or
hosted deployments, and any version other than this commit.
`docs/website/product.md` still says "No embeddings" and "Apache-2.0",
contradicting the README and `LICENSE`.
