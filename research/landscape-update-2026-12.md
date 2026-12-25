# Landscape Update: October–December 2026

Observed: 2026-12-04. Updates [industry-landscape.md](industry-landscape.md)
(baseline 2026-10-03). Prepared by an AI research assistant; reviewed by the
session that commissioned it, not yet by the maintainer.

**Spot-checks and follow-ups (2026-12-04, reviewing session).** The five new
arXiv papers cited for #42–#44 were confirmed to exist with the stated titles
and dates, and their abstracts match the descriptions here. OpenViking's
"Rules (Beta)" API and its optional, default-off `jev_rule_matcher` were
confirmed in the v0.5.7 documentation. Already acted on: the #41 broken-chain
rule was adopted in the engine; #43 now holds the delivery channel constant,
cites the revocation study as prior evidence and adds a one-sentence
precedence arm (`L4P`); #42 moved to VibeMemBench with a channel comparison.
Still to do: re-verify the OpenViking adapter against 0.5.x (needs a live
server), and check licences before drawing #8 candidates from Mneme's O1A set
or the 2611.29916 replication package.

**How to read this page.** "Read" means the named files or sections were read:
from shallow git clones, raw GitHub files, PyPI or npm metadata, arXiv
abstract and HTML pages, or code.claude.com. **Summary only** means the claim
is known only from a web-search result summary; the page itself was not read,
usually because this session's network proxy refused the host. Dates taken
from documentation at a repository's HEAD may describe unreleased behaviour.
Nothing was installed or run.

## Short version

1. **OpenViking**, the backend this project adapts to, added Rules (Beta) in
   v0.5.3 (2026-11-02): durable constraints with applicability conditions,
   exceptions, evidence and status. When configured, an external
   probabilistic "decision model" judges applicability and exceptions.
   Graphiti can route contradiction resolution to the same model.
2. **Copilot Memory** documentation now says memories expire after 90 days
   unless reinforced, citation checks are a model judgment, and memories are
   not rules. Copilot Dreaming (preview) curates memories and proposes edits
   to instruction files. Repository facts are still not pooled across
   repositories.
3. **Research:** in synthetic projects, stale instruction files beat the code
   in 90% of agent choices because instructions outrank tool output, and one
   precedence sentence reverses this. MemDev-Bench finds memory harms otherwise
   solvable tasks when applicability is not reassessed.
4. **Mneme** published no release; its DG2 hierarchy and waiver enforcement
   remain unimplemented. Its O1A decision benchmark had not been profiled.
5. **Code graphs** (FalkorDB Auryn, Codebase-Memory) are structural indexes
   with task-dependent benefits and no overlap with repo-memory's core.
6. **Standards:** Claude Code reads AGENTS.md natively; MCP 2026-07-28 adds
   per-authorization cache scopes and a Skills extension; no memory standard
   has formed.

## 1. Coding-agent memory and context

### GitHub Copilot Memory and Dreaming

Read: GitHub's documentation source on `main` for
[Copilot Memory](https://github.com/github/docs/blob/main/content/copilot/concepts/prompting-and-context/copilot-memory.md),
[Copilot Dreaming](https://github.com/github/docs/blob/main/content/copilot/concepts/prompting-and-context/copilot-dreaming.md)
and memory import
([create-memories](https://github.com/github/docs/blob/main/content/copilot/how-tos/use-copilot-agents/copilot-memory/create-memories.md)).
docs.github.com and github.blog were refused.

*Documented:*

- Available on all paid plans; the page carries no preview notice. General
  availability was announced on 2026-10-28 (summary only).
- Memories expire after 90 days by default; the period resets when Copilot
  upvotes a memory, not when it retrieves one. Owners can set 7–180 days for
  repository facts. The baseline recorded deletion after 28 unused days.
- An internal voting system ranks memories; heavily downvoted ones stop being
  used and are deleted after disuse.
- "Because this is a judgment Copilot makes, rather than a guarantee enforced
  by the system, a stored fact should not be relied on as a rule that will
  always be followed. To provide instructions consistently, use custom
  instructions instead." Facts can come from pull requests closed without
  merging.
- "Repository facts are not pooled across an organization's repositories."
- New: `copilot memories import` reads JSONL memory objects with `scope`
  (`user` or `repository`), `subject`, `fact`, `reason` and `citations`
  (file and lines, or quoted text).
- Dreaming (public preview, requires GPT-6.1 Sol) analyses synced sessions and
  pull-request review feedback. It adds, updates and deletes memories without
  per-change approval, and proposes changes to `copilot-instructions.md`,
  `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` and skills as pull requests. Every
  run uses AI credits.

*Interpretation:* GitHub separates a learned, usage-reinforced working set
from rules and keeps it fresh by LLM curation, with human review only for
checked-in files. Organization and system memory are still absent. Dreaming
is an industrial form of #33's "propagate a change", by curation rather than
declared supersession; it cannot be measured here without access.

*For repo-memory:* no change of direction. The import format is a possible
export target, limited to user and repository scope, with expiry and voting.

### Claude Code

Read: [memory](https://code.claude.com/docs/en/memory.md),
[skills](https://code.claude.com/docs/en/skills.md) and the
[changelog](https://code.claude.com/docs/en/changelog.md).

- Reads `AGENTS.md` natively when no `CLAUDE.md` exists, from v2.1.277
  (2026-09-18, just before the baseline). A setting chooses CLAUDE.md,
  AGENTS.md, both, or managed files only.
- Auto memory (since 2026-02-26) writes typed notes (`user`, `feedback`,
  `project`, `reference`) into one machine-local directory per repository. It
  "skips anything it can derive from the codebase".
- Organization guidance is a managed `CLAUDE.md` deployed per machine.
  "Claude treats CLAUDE.md files and auto memory as context. They aren't
  enforced configuration."
- October–December entries are mostly fixes. New: skills served by MCP
  servers (beta, 2026-11-25) and MCP 2026-07-28 negotiated by default.

*For repo-memory:* no change. "Skip what can be derived from code" is a
vendor-encoded memory-worthiness rule, relevant to #8.

### OpenAI Codex

Read: `openai/codex` at `5a11878` (2026-12-03): `codex-rs/memories/README.md`,
the feature registry and `external-agent-migration/src/memory.rs`.
developers.openai.com was refused.

- Memories are marked stable and off by default. A background job has a model
  extract one memory per eligible session, redacts secrets, and runs a
  consolidation sub-agent over a git-tracked `~/.codex/memories/`. Selection
  favours usage and recency; memories unused for `max_unused_days` drop out.
- An importer under development reads Markdown from another agent's
  `projects/<project>/memory/` directory. *Interpretation:* that layout
  matches Claude Code's auto memory.
- AGENTS.md handling (32 KiB cap, `AGENTS.override.md`) is unchanged.

*For repo-memory:* no change. Memory portability is arriving by copying
another vendor's file layout, not through a shared schema.

### Gemini CLI

Read: `google-gemini/gemini-cli` at `d2d10b9`. Auto Memory, experimental and
off by default since v0.42.0 (2026-05-12), proposes memory patches and skill
drafts from past sessions and applies them only after approval. `GEMINI.md`
is the default context file; `AGENTS.md` loads only if configured. Release
notes for October–November list no memory changes. No change.

### Cursor, Windsurf, Amp, Augment, Tabnine (summary only)

- **Cursor:** staff forum posts say Memories were removed in the 2.1 line
  (November 2025), with an export to rules; Team Rules are set from a
  dashboard. The baseline's Cursor Memories entry was already stale.
- **Windsurf:** memories are local per workspace; durable or shared items
  belong in `.windsurf/rules/` or `AGENTS.md`. No dated 2026 change found.
- **Amp:** reads hierarchical `AGENTS.md`; no native memory documented.
- **Augment:** one secondary source reports Harness acquiring its Context
  Engine on 2026-10-08. Unverified.
- **Tabnine:** markets an Enterprise Context Engine as a "permission-aware"
  memory of architecture, standards and policies. The closest framing to
  organizational engineering context; vendor claims only.

## 2. Decision memory and enforcement

### Mneme HQ

Read: `MnemeHQ/mneme` at `504e8a0` (2026-12-02), raw files at the profiled
commit `1575008`, and the [PyPI JSON](https://pypi.org/pypi/mneme-hq/json).

- **No new release:** PyPI's latest is still 0.11.0 (2026-11-07). The only
  new changelog section since `1575008` is memory-file selection (a
  discovered `.mneme/project_memory.json` always governs). The rest is
  documentation, including a proposed agent-runtime A/B charter (2026-11-17).
- **Unchanged:** "No authoritative consumer acts on waivers"; DG2 federation
  is still roadmap. A charter cites an issue in `MnemeHQ/mneme-enterprise`,
  so an enterprise repository exists (not opened).
- **Not covered by the 2026-11-11 profile, though present at `1575008`:** the
  O1A Open Architecture Benchmark, Batch 01, "closed / frozen". Five public
  repositories, 100 human-reviewed decisions and 50 applicability scenarios
  with expected governing decisions. Heuristic discovery reached macro recall
  0.85 at precision 0.13 with no model calls; end-to-end governing-set macro
  F1 was 0.65 (22 of 50 exact).

*For repo-memory:* the profile's conclusions stand. O1A is the closest public
set of real decisions with applicability ground truth, useful for #8 and a
real-case resolution check. It is single-repository, with no access control.
Licences of the quoted excerpts were not checked.

### Qodo and single-repository decision tools

- **Qodo (summary only):** its Rules System learns rules from code and
  pull-request decisions, has an agent flag conflicts, suggests deprecating
  rules that have not fired for months, and exposes a `get-qodo-rules` skill.
  Feature dates were not established.
- **adrkit** (read: [README](https://github.com/mbeacom/adrkit), npm
  metadata): Apache-2.0, first published 2026-07-20, 0.20.1 on 2026-11-27.
  Typed ADRs with an `affects` field answer "which decisions govern this pull
  request?"; a read-only MCP server includes `list_superseded`.
- **adr-kit, decision-cli, AdrMcp (summary only):** ADRs compiled to lint
  rules, MCP tools, drift flags.

*Interpretation:* decision memory for agents is now a crowded
single-repository niche whose shared pattern is "the agent reads, a
deterministic check enforces". None combines a cross-repository hierarchy
with per-caller authorization, on a light search. That argues for measuring,
not building.

## 3. Code graphs for agents

- **FalkorDB Auryn:** profiled in
  [open-source/falkordb-auryn.md](open-source/falkordb-auryn.md). A
  structural code graph over MCP; no decisions, lifecycle, precedence or
  per-caller authorization found. Its Django headline rests on three
  LLM-judged questions.
- **Codebase-Memory** ([arXiv 2603.27277](https://arxiv.org/abs/2603.27277),
  read: abstract, evaluation, threats). Posted 2026-03-28, recorded here for
  the first time. One repository per language for 31 languages; the MCP agent
  scored 0.83 against 0.92 for file exploration with about ten times fewer
  tokens, graded by the first author.
- **"How Should Agents See Code?"**
  ([arXiv 2611.07286](https://arxiv.org/abs/2611.07286), 2026-11-05, read:
  abstract, sampling, threats). Five map workflows with Claude Code and Haiku
  4.5: better fault localization with 25–39% fewer tokens; SWE-bench Pro
  resolution 44.3–50.6% against 49.0%; costlier test generation.

*For repo-memory:* none stores engineering decisions. They support the
guiding question: what is derivable from code belongs to live retrieval.

## 4. Agent memory infrastructure

### OpenViking

Read: `volcengine/OpenViking` at `10a6a5b` (2026-12-04), docs at release tags,
PyPI. Release pages were refused.

- **Versions:** 0.4.23 (2026-10-02, the version the adapter was verified
  against), 0.5.0 (2026-10-09), now 0.5.7 (2026-12-01). `openviking-sdk`
  0.1.22 is inside the pinned range. Licences (server AGPL-3.0, SDK
  Apache-2.0) are unchanged.
- **Rules (Beta)**, first in the docs at tag v0.5.3 (2026-11-02): "A Rule is a
  durable constraint an Agent must follow when its conditions hold." A record
  holds `content`, `applies_when`, `exception`, sources with exact evidence, a
  stable `atomic_id`, a `revision` and a `status` (`active`, `paused`,
  `archived`). A model compiles rules from sources; "an explicit full
  replacement creates a new identity and archives the old record". Search
  recalls scenarios semantically, then the external Jev model, if configured
  (the setting defaults to `null`), judges conditions and exceptions. Rules
  scoring 0.65 or more are returned; an
  exception vetoes a rule only if its score passes the threshold and exceeds
  the applicability score. If the judge is unavailable, candidates pass
  through. Libraries are per user (`viking://user/<user_id>/memories/rules/`).
- **ACL documentation since 0.4.23:** deleting or moving a file needs
  `manage`; copies and moves no longer carry source ACLs, so new destinations
  inherit their parent's; ACL updates remain eventually consistent.
- **Unreleased changelog:** Working Memory off by default; coding-agent
  plugins share one memory space per repository, keyed by git `origin`.

*Interpretation:* Rules is the nearest thing to an Engineering Assertion in
any backend surveyed, with applicability decided probabilistically and
libraries scoped per user rather than by engineering hierarchy.

*For repo-memory:* re-run the smoke test against 0.5.7 before relying on the
0.4.23 ACL observations (the adapter does not move or copy records). Rules
makes the #43 comparison concrete: judged applicability against declared
resolution on the same cases.

### Cross-cutting: probabilistic decision models

Graphiti (`736cc2a`, read: README) offers an optional client that routes
deduplication and contradiction resolution to the same model, from v0.31
(PyPI 2026-10-15): "Jev is a decision
model. It answers typed questions with probabilities. It does not generate
text." Graphiti "sends dedupe prompt content to TypeSafe", the model's host.
*Interpretation:* applicability, exceptions and contradiction, which this
project keeps deterministic, can now be delegated to a probabilistic judge
in two systems surveyed. Deterministic precedence is established practice (XACML,
Mneme), so the contribution here is measuring where the approaches disagree
and at what cost, not novelty.

### Hindsight (added 2026-12-10)

Read: `vectorize-io/hindsight` at `1c80461` (2026-12-09), MIT; full profile in
[open-source/hindsight.md](open-source/hindsight.md). Not in the 2026-12-04
pass.

- An agent memory server whose retain step stores LLM-extracted facts, with
  background model consolidation that "strengthens, weakens or extends an
  existing belief instead of silently replacing it".
- A coding-agents plugin builds a per-repository bank automatically from git
  history and past sessions and injects it at session start. On the vendor's
  own `sdebench` (61 tasks in one repository), task success is unchanged
  (60–61 of 61 either way) while corrections and cost per task fall.
- Tag filters are applied in SQL before ranking; the default tag mode also
  returns untagged memories.

*Interpretation:* the strongest generic-memory competitor for the
coding-agent claim, and a candidate baseline for #42; not a fit for the
engine's deterministic semantics.

### Others

- **Zep:** SDK v4 (4.0.0 in October, 4.2.0 on 2026-11-24). Changelog content,
  including "typed rules" in private preview, is summary only.
- **Letta:** Letta Code keeps all context, memory blocks included, in git
  ("MemFS", read in its README), since March 2026 (summary only). The
  baseline's memory-block description is outdated.
- **Mem0** (last release 2026-09-25), **LangMem** (2025-10-27, apparently
  inactive), **Supermemory** (SDK 5.0.0, 2026-10-06): no relevant change.
- **AgentCore Memory (summary only):** additions before the window include
  record metadata, tenant- or team-scoped namespace variables (2026-08-28),
  fine-grained access control and direct ingestion (2026-09-08). Nothing
  found for October–December.

## 5. Standards

- **MCP 2026-07-28** (read:
  [changelog](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx)
  and caching page; the spec site was refused). Published before the baseline
  and recorded here first. Requests are stateless, carrying version and
  capabilities in `_meta`. List results and `resources/read` must carry
  `ttlMs` and `cacheScope`; for `"private"`, "Caches MUST NOT be shared
  across authorization contexts", and servers "MUST NOT rely on `cacheScope`
  alone" for access control. Issuer validation is required and Dynamic Client
  Registration is deprecated.
- **MCP extensions:** Skills (SEP-2640, Final) serves `SKILL.md` directories
  through resources. Enterprise-Managed Authorization lets an organization's
  identity provider decide which servers employees reach. No memory proposal
  found.
- **AGENTS.md:** the format repository is unchanged since 2026-09-10 and is
  stewarded by the Agentic AI Foundation. Adoption widened (Claude Code,
  Copilot, Codex, Amp; Gemini CLI by configuration). It has no precedence or
  supersession semantics.
- **Portable memory:** Copilot's import format and Codex's importer are the
  concrete paths. IETF individual drafts (July 2026), a W3C community group
  (2026-06-19) and [arXiv 2605.11032](https://arxiv.org/abs/2605.11032)
  propose formats (summary only); whether any models engineering scope or
  supersession is unknown.

*For repo-memory:* caller-dependent results served as MCP resources would
need `cacheScope: "private"`; the current server exposes only tools, whose
results are not covered.

## 6. Research and benchmarks, October–December 2026

Known benchmarks were not revised in the window (SWE-ContextBench's latest is
v3 of 2026-05-06; the others remain v1).

| Paper | Read | Finding | Bears on |
|---|---|---|---|
| [2610.30571](https://arxiv.org/abs/2610.30571) Stale instruction files override the code (10-22) | Full | 40 synthetic Python projects, Claude Code + Sonnet 5.5 and Codex CLI + GPT-6 Sol, 320 runs. 90.1% of choices followed the stale file; Claude Code named the conflict in 79/80 runs and still followed it; Codex rewrote existing code in 20/80 runs. One user-level sentence giving code precedence raised code-following from 4.2% to 91.4%. Attributed to channel: the file arrives as an instruction, the code as tool output. Data public. | #43 |
| [2610.27524](https://arxiv.org/abs/2610.27524) MemDev-Bench (10-20) | Abstract, setup, results, limitations | 555 tasks with 4,869 relevance-annotated earlier tasks. Claude Code + DeepSeek-V4-Flash: open web access let the no-memory agent resolve 93.3%, isolation 73.2%. On hard tasks memory raised resolution from 35.3% to at most 42.6% while harming 4.8–9.9% of tasks; on easy tasks it lowered resolution under noisy history. Failures "stem from agents reusing memory without reassessing its applicability". Data location not found. | #42 |
| [2611.29916](https://arxiv.org/abs/2611.29916) Architectural claims in context files (11-23) | Abstract, method, data statement | 41,090 path claims, 184 dependency rules. About 2.2% of path claims are real errors and 61% of stale ones were fixed, mostly in the same commit; 18% of dependency rules were broken when written and nearly all stayed broken. "Good maps but less reliable rulebooks." Replication package public. | #8 |
| [2611.02383](https://arxiv.org/abs/2611.02383) Instruction-file template (11-02) | Abstract | 42.2% of popular instruction-bearing repositories keep several formats; 16.1% of 386 matched sections disagree; 40.4% of files changed once. | #43, #8 |
| [2610.10265](https://arxiv.org/abs/2610.10265) Where personal memory fails before generation (10-07) | Abstract | Serving only active values removes stale exposure; without update resolution, 70.3% of prompts expose a superseded value. BM25 matches the reference ranker; assigning revisions to the right slot is the hard part. | Engine |
| [2611.13709](https://arxiv.org/abs/2611.13709), [2611.04367](https://arxiv.org/abs/2611.04367), [2611.27112](https://arxiv.org/abs/2611.27112) | Abstracts | Adherence splits between instructions followed consistently and instructions never followed; conditional wording is followed less; a rules file "acted as advice" while a gate enforced. | #43 |
| [2610.07258](https://arxiv.org/abs/2610.07258) Lineage-aware memory governance (10-05) | Abstract | Serve a result only if the caller may read everything it was derived from; removes 18.8–25.5% cross-department leakage at 75–90% lineage completeness. | #44 |

Before the window, not previously recorded:
[2609.08258](https://arxiv.org/abs/2609.08258) (2026-09-08; read: abstract,
setup, results by keyword) loaded Graphiti, Zep CE, mem0, langmem and cognee
with a revoked policy and its replacement. "No system enforces revocation by
default"; where exposed, the revoked record ranked first because revoked
policies tend to be phrased more absolutely. Summary only: STALE
(2605.06527), stale constraints under verification budgets (2608.25553),
"Evaluating AGENTS.md" (2602.11988).

*Interpretation:* these results agree with this project's: benefit depends
on delivering the right, current context, and the delivery channel can
matter as much as the content.

## Implications for open items

| Item | What changed | Implication |
|---|---|---|
| #42 external benchmark | MemDev-Bench (release not located); no revisions elsewhere; code-graph effects are task-dependent; Hindsight's automatic per-repository memory and its `sdebench` (added 2026-12-10) | Add MemDev-Bench as a candidate behind VibeMemBench once data is found. Report harm alongside resolved rate. Enforce information isolation. Consider Hindsight as a generic-memory arm and `sdebench` as a second benchmark (proposed in the protocol, not adopted). |
| #43 distractor experiment | Channel effect (2610.30571); absolute phrasing outranks replacements (2609.08258); pre-generation measurement (2610.10265); OpenViking Rules | Hold the delivery channel constant or make it a factor: MCP results arrive as tool output, below instruction files. Add a one-sentence precedence baseline. Balance phrasing strength. Score delivered context as well as answers. A judged-applicability arm is possible as a measured comparator, not as engine behaviour. |
| #44 access-aware resolution | `cacheScope`; OpenViking per-user rules and move semantics; lineage gating | Add derivation gating (an assertion derived from restricted evidence is restricted) as a candidate behaviour. Nothing found solves the hidden-governing-rule case. |
| #8 memory-worthiness | Rules drift while path facts stay fresh; vendors skip what is derivable; Mneme O1A | Draw real candidates from the 2611.29916 replication package and O1A after licence checks. Consider a criterion: an unenforced rule may record intent, not fact. |
| Engine | Optional probabilistic judges in OpenViking (applicability) and Graphiti (contradiction); Copilot says memories are not rules; linking is the hard part | Keep the deterministic contract. Treat #41's broken-chain case as the more consequential gap. Re-verify the adapter on OpenViking 0.5.7. |

## Limits

- Refused by the proxy and unread: docs.github.com, github.blog, GitHub web
  pages other than git and raw files, developers.openai.com, cursor.com,
  docs.windsurf.com, ampcode.com, docs.augmentcode.com, docs.tabnine.com,
  AWS, help.getzep.com, docs.letta.com, docs.mem0.ai, the LangMem docs,
  supermemory.ai, modelcontextprotocol.io, agents.md, qodo.ai,
  sourcegraph.com, oreilly.com, ietf.org, w3.org, falkordb.com. Public
  repositories holding the same documentation were read instead where they
  existed.
- Summary-only claims may be wrong. Vendor numbers were not checked.
- Documentation at HEAD may describe unreleased features; release tags were
  used where possible. Clones were shallow and the GitHub API was not
  available, so history and authorship were not examined.
- Papers were read only to the depth stated, and search surely missed some.
  Most are single preprints, several on synthetic tasks.
- No benchmark, model or package was run.

## Sources

Read (2026-12-04): GitHub docs source (Copilot Memory, Dreaming, import,
repository instructions); code.claude.com memory, skills, changelog;
[openai/codex](https://github.com/openai/codex) `5a11878`;
[google-gemini/gemini-cli](https://github.com/google-gemini/gemini-cli)
`d2d10b9`; [MnemeHQ/mneme](https://github.com/MnemeHQ/mneme) `504e8a0` and
`1575008`; [volcengine/OpenViking](https://github.com/volcengine/OpenViking)
`10a6a5b` and tags v0.4.23–v0.5.7;
[getzep/graphiti](https://github.com/getzep/graphiti) `736cc2a`;
[letta-ai/letta-code](https://github.com/letta-ai/letta-code) README;
[mbeacom/adrkit](https://github.com/mbeacom/adrkit) README;
[FalkorDB/code-graph](https://github.com/FalkorDB/code-graph) `f87fbbc`;
[modelcontextprotocol](https://github.com/modelcontextprotocol/modelcontextprotocol)
`e1effa0`; [agentsmd/agents.md](https://github.com/agentsmd/agents.md)
`d001185`; PyPI JSON for mneme-hq, openviking, openviking-sdk,
falkordb-auryn, graphiti-core, zep-cloud, letta, mem0ai, langmem,
supermemory, bedrock-agentcore, adr-kit; npm `@adrkit/cli`; arXiv 2603.27277,
2609.08258, 2610.07258, 2610.10265, 2610.27524, 2610.30571, 2611.02383,
2611.04367, 2611.07286, 2611.13709, 2611.27112, 2611.29916 (depth as stated),
and submission histories of 2602.08316, 2606.26511, 2607.26819, 2607.27250,
2609.23570, 2609.31342.

Read (2026-12-10): [vectorize-io/hindsight](https://github.com/vectorize-io/hindsight)
`1c80461`;
[vectorize-io/agent-memory-benchmark](https://github.com/vectorize-io/agent-memory-benchmark)
`d0c47a0`;
[vectorize-io/hindsight-datasets](https://github.com/vectorize-io/hindsight-datasets)
`aec9bdd`. Depth as stated in the profile.

Summary only: Copilot GA announcement (2026-10-28); Cursor Memories removal;
Windsurf, Amp, Augment, Tabnine and Qodo descriptions; adr-kit, decision-cli
and AdrMcp; Zep v4 changelog; Letta MemFS date; AgentCore Memory
announcements; IETF and W3C memory proposals; arXiv 2605.11032, 2605.06527,
2608.25553, 2602.11988.
