# Research

This folder tracks the evolving landscape around repository memory, agent memory, coding-agent context, and enterprise engineering context.

The purpose is not to collect vendor links. It is to answer three questions continuously:

1. What is the industry already doing?
2. How do the approaches compare using the same dimensions?
3. Where are the meaningful gaps that repo-memory could explore?

Research should feed product and architecture decisions in the main project.

Last baseline refresh: 2026-10-03

## Research structure

- industry-landscape.md — normalized map of relevant products/projects
- benchmark-framework.md — common dimensions used for comparison
- gap-analysis.md — emerging whitespace and hypotheses
- sources.md — primary documentation and research sources

Future deep dives should go under research/vendors, research/open-source, research/papers, and research/experiments.

## Categories

We currently separate the landscape into five categories:

1. Coding-agent repository memory — systems that explicitly learn or persist repository-specific facts, such as GitHub Copilot Memory and Cursor Memories.
2. Repository instructions / persistent rules — context committed into the repository and loaded by coding agents, such as AGENTS.md, CLAUDE.md, GitHub Copilot instructions, and Cursor rules.
3. Agent memory infrastructure — general-purpose long-term memory platforms such as Amazon Bedrock AgentCore Memory, Letta, and Zep / Graphiti.
4. Context databases / engineering context layers — broader context systems such as OpenViking and Sourcegraph-style code context.
5. Research systems — work on memory extraction, temporal memory, hierarchical retrieval, provenance, consolidation, context selection, and evaluation.

## Research method

For every system we evaluate:

1. Prefer primary documentation or papers.
2. Record the observation date.
3. Separate documented behavior from our inference.
4. Classify it using the same benchmark dimensions.
5. Identify the primary abstraction: instruction, fact, event, conversation, graph, document/resource, engineering decision, or preference.
6. Ask what happens when the repository changes, a fact becomes stale, two memories conflict, the caller loses access, context spans multiple repositories, or another agent wants to consume the memory.

## Important principle

The benchmark is not intended to prove repo-memory is superior.

If an existing system solves the problem well, we should adopt the idea, integrate with it, or narrow repo-memory's scope.

The useful output of research is clarity, not competitive theater.

## Current evaluation slice

[Company memory study](experiments/org-memory/PROTOCOL.md) (draft, 2026-12-29,
issue #33): do a context repository, an automatic memory or repo-memory beat
searching a company's ordinary records? [Pilot 1](experiments/org-memory/results/PILOT-1.md)
could not tell them apart: all three scored 16/18 against 0/18 for code alone.
[Pilot 2](experiments/org-memory/results/PILOT-2.md), with messier records, gave
20/20 for all three against 0/20. Next, in draft:
[the same question on GitLab's public records](experiments/public-records/PROTOCOL.md).

[Policy-routing study](experiments/policy-routing/README.md) (2026-10-16,
issue #5) adds a synthetic cross-repository default/exception task and a
frozen-input, per-trial MCP collection path. The ordinary-document baseline
receives all permitted policy facts. The [nine fresh built-in Sol trials](experiments/policy-routing/runs/builtin-sol-20261016-01/REPORT.md)
completed with repo-only 0/3 (all abstentions), generic retrieval 3/3 and
repo-memory 3/3. No incremental memory benefit was observed; retain the
policy/reference-layer scope. Existing Java, retry and supersession results
retain their original qualifications.

That closes the bounded #5 study. All batches supplied context at task start,
so they measured *application* of context, not the time to discover, refresh
or reuse it. That broader organizational hypothesis is open in #33 and needs
the real candidate cases from #8 first. Consolidated results, per-batch
delivery protocols and the next-work order: [docs/status.md](../docs/status.md).

## Model-free delivery ablation

[Delivery ablation](experiments/delivery-ablation/README.md) (2026-11-10,
synthetic, no model) compares a ladder of ordinary metadata filters with the
policy engine. A flat filter stack with structural scope equals the engine
without relations; supersession/override links remove distractors but never
recover missing guidance. It found two engine gaps (broken supersession chain,
hidden successor), decided in #41 on 2026-12-04: chains are now followed
(clean delivery 79.0% at L4 → 99.4% for the engine, up from 97.2%, a gain
expected by construction), and hidden successors stay unsuppressed by design.
"Topic tag + latest wins" comes close (96.8%) but silently drops
complementary constraints. [publication-readiness.md](publication-readiness.md)
assesses what this and the earlier ties mean for papers and patents.

## December 2026 additions

- [Landscape update, October–December 2026](landscape-update-2026-12.md) and a
  [FalkorDB Auryn profile](open-source/falkordb-auryn.md): what changed since
  the 2026-10-03 baseline, spot-checked. The most relevant new work for this
  project: revoked facts in agent-memory systems are returned and acted on
  (arXiv 2609.08258); instruction files outrank code because tool output
  ranks lower (arXiv 2610.30571); memory harms some otherwise solvable tasks
  (MemDev-Bench, arXiv 2610.27524).
- [Access-aware resolution survey](access-aware-resolution/survey.md) (#44):
  the freshness versus non-interference trade-off is long established.
- [Distractor experiment](experiments/distractor/RESULTS.md) (#43): stale rules
  delivered next to the governing one raised errors by less than one point;
  "keep only the newest" failed half of the typed cases.
- Protocols without counted results:
  [external benchmark study](experiments/external-benchmark/PROTOCOL.md)
  (#42) and [timing case study](experiments/org-context-timing/PROTOCOL.md)
  (#33).
