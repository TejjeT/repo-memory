# Access-aware resolution: freshness versus non-interference

Literature survey for issue #44. Observation date for every source: **2026-12-03**.
No code was changed. Sources are marked **read** (full text or the named
sections), **partly read**, or **summary only** (known only from a search
result summary; the host could not be fetched from this session).

## 1. Problem statement

### What resolution does today

`resolve_assertions` (`src/repo_memory/policy.py`) computes

```text
O(P, q) = order( overrides( supersession( { a : authorize_P(a) ∧ active(a) ∧ applies(a, q) } ) ) )
```

Authorization is a boolean hook applied first. Supersession and override links
are followed only between assertions that survived it. A hidden assertion can
therefore never change the output, so the output is a function of what the
caller may see. That is the non-interference property the retrieval contract
asks for ("A caller should not be able to infer inaccessible engineering memory
merely because it is semantically relevant", `docs/applicability-and-precedence.md`).

### What the caller may learn

Let `V_P` be the assertions caller `P` may discover, and `H_P` the rest.
Non-interference here means: two stores that differ only in `H_P` give `P` the
same output. Anything in the output that depends on `H_P` (an item removed, a
marker added, a different ordering, a different count) tells `P` something
about `H_P`. The smallest such fact is "some hidden assertion relates to this
one".

### What "stale exposure" means

An assertion `a` is **stale-exposed** to `P` when `a ∈ resolve(V_P)` but
`a ∉ resolve(V_P ∪ H_P)`: it is delivered as current only because the assertion
that would remove it is hidden. Three cases:

| Case | Hidden item | What `P` receives | Ablation evidence |
|---|---|---|---|
| Hidden exception | `approved-exception` overriding the base rule for `P`'s repository | the base rule, as if it governed | part of the 125 governing-hidden queries |
| Hidden successor | a newer revision whose `supersedes` link would remove an older, still-`approved` revision | the older revision as active | 13 queries; 93.3% needs-resolution for every system with structural scope, repo-memory included |
| Hidden governing rule generally | whatever governs the query | a non-governing same-topic assertion | 125 queries; about 38–39% misleading for every authorization-first system (RM full: 38.4% misleading, 61.6% missed) |

Two details from the repository matter for interpretation:

- In the ablation's `hidden-successor` tag the **current** revision is visible
  (governing-hidden queries are excluded from the per-case tables). The case is
  a hidden *middle* link in an unflipped chain, so the caller gets the current
  rule plus a stale one, and the visible current revision's `supersedes` field
  names the hidden middle revision. Whether a deployed response would redact that
  ID is not specified by `policy.py`.
- The governed write path already chose differently. `docs/lifecycle.md` flips
  the predecessor to `superseded` and withholds the successor ID: "They learn
  that a replacement exists but not what it says." Read-time resolution hides the
  relation; the write path reveals it. The read-time hidden-successor case can
  only arise from records written outside that service.

### Candidate behaviours

- **(a) Unchanged:** return visible guidance as is.
- **(b) Suppress:** remove the predecessor or base rule when a hidden successor or exception applies.
- **(c) Marker:** return the visible guidance or nothing, plus "restricted guidance exists for this scope/topic", possibly with an escalation path.
- **(d) Cover story / sanitized surrogate:** a visible assertion written for callers without clearance, as in multilevel databases.
- **(e) Classify existence separately from content:** per assertion, decide whether its existence and relations may be discovered, then apply (b) or (c) only where they may.
- **(f) Unconditional caveat:** every response says "only guidance visible to you is shown". This is constant, so it leaks nothing.
- **(g) Trusted downgrader:** route the question to a cleared resolver that releases only a verdict.
- **(h) Write-time constraint:** refuse to approve a restricted assertion that governs callers who cannot discover it.

## 2. Survey

### 2.1 Multilevel secure databases

**Cuppens & Gabillon, "Cover Story Management", arXiv 1405.5628. Read** (sections 1–3.5, the update rules in section 4, and section 5. The worked update examples were skimmed.) https://arxiv.org/abs/1405.5628

*Documented:*
- A cover story is "a lie inserted in a multilevel database in order to hide the existence of a sensitive data".
- In their salary example, answering "You are not allowed to know this data" lets an Unclassified user deduce "there exists a Secret salary for Dupont". If the administrator classifies *that existence fact* as Secret, the refusal is not allowed, and a cover story is needed.
- Footnote 2: if the existence fact is classified Unclassified, the refusal "would have been acceptable".
- Polyinstantiation (same key, different levels; introduced by SeaView) makes low tuples *implicitly* cover stories. The authors list three problems with it:
  - the data is ambiguous: is it one value plus a lie, or two true values?
  - it cannot express entity-level cover stories;
  - it fails on partially ordered levels.
- Their alternative declares cover stories *explicitly*, in a classified set, so each level derives a consistent view.
- They define a database as secure if no level can derive higher data from its own view and the low-classified integrity constraints. Example 5 shows a visible constraint ("each employee has a salary") revealing that a hidden salary exists.
- Updates: a transaction at level `l` is rejected only if `DB_l` is insecure. Rejecting it because the *whole* database is insecure "would open a covert channel".
- They note that Sandhu and Jajodia first proposed a special "Restricted" value as the alternative to cover stories.

*Interpretation:*
- This paper states the repo-memory trade-off exactly. Cases (b) and (c) are the "refusal reveals existence" problem.
- Footnote 2 is the textbook resolution: classify existence separately from content (behaviour e).
- Example 5 maps onto visible relation fields: a visible `supersedes: [hidden-id]` is an inference channel like the visible integrity constraint.
- The update rule maps to governed writes: validation errors must depend only on what the writer can see. `lifecycle.md` already returns an identical `not_found` for an unknown ID and an unreadable one.

**Sandhu & Jajodia, "Polyinstantiation for Cover Stories", ESORICS 1992. Summary only.** profsandhu.com was refused by the proxy. https://www.profsandhu.com/confrnc/esorics/e92_pcs.pdf

Per the search summary, it limits polyinstantiation to one tuple per class per entity, created only when a user with visibility asks for it. Related work by the same authors, also summary only:
- "Restricted Polyinstantiation, or How to Close Signaling Channels Without Duplicity" (RADC 1990), https://www.profsandhu.com/confrnc/radc/radc90p.pdf
- "Eliminating Polyinstantiation Securely" (Computers & Security 11, 1992), https://www.profsandhu.com/journals/csec/csec_poly_92_org.pdf. The summary says alternatives to polyinstantiation carry denial-of-service and integrity costs.

I did not verify the semantics of the "restricted" value from the primary text.

**SeaView (Lunt, Denning et al., IEEE TSE 1990), Denning et al. "Views for Multilevel Database Security" (IEEE TSE 1987). Summary only.** https://faculty.nps.edu/dedennin/publications/SeaViewSecurityModel-IEEE.pdf

The summary says SeaView coined "polyinstantiation" and defined polyinstantiation integrity, and that later critiques report referential ambiguity.

### 2.2 Non-interference and declassification

**Goguen & Meseguer, "Security Policies and Security Models", IEEE S&P 1982. Summary only.** https://www.cs.purdue.edu/homes/ninghui/readings/AccessControl/goguen_meseguer_82.pdf

One group's actions must have no effect on what another group can see.

**Sabelfeld & Sands, "Declassification: Dimensions and Principles", JCS 17(5), 2009. Summary only.** https://www.cse.chalmers.se/~andrei/sabelfeld-sands-jcs07.pdf

It classifies declassification by *what* is released, *who* releases it, *where* and *when*. Its principles include conservativity and non-occlusion.

*Interpretation:* behaviours (b), (c) and (g) are declassifications of one bit ("a hidden related assertion exists"). In this vocabulary, the design question is who may authorize releasing that bit, and for which callers.

### 2.3 Existence leakage in access-controlled search and RAG

**Bodea et al., "SoK: Privacy Risks and Mitigations in RAG Systems", arXiv 2601.03979. Partly read** (abstract, introduction, taxonomy, mitigation sections, Table III by search). https://arxiv.org/abs/2601.03979

*Documented:*
- The SoK reviews 72 papers.
- It defines membership inference in RAG as determining "if such data is present in the knowledge base".
- It lists access control as a mitigation for dataset leakage.

*Interpretation:* in what I read, it does not discuss what an authorized-filtered result reveals about hidden items, or staleness caused by filtering.

**Anderson et al., arXiv 2405.20446; Naseh et al., "Riddle Me This!", arXiv 2502.00306 (CCS 2025). Abstract and introduction read.** https://arxiv.org/abs/2405.20446, https://arxiv.org/abs/2502.00306

*Documented:* an attacker can infer whether a document is in the retrieval store from outputs alone. Naseh et al. use natural queries answerable only if the target is present.

*Interpretation:* these attacks assume the hidden document reaches the generator's context. Under authorization-first resolution it does not. They become relevant again the moment resolution output depends on hidden items, as in (b) and (c), because those leak membership by design rather than by attack.

**Liu et al., "Protection Is Not One Event", arXiv 2610.30193. Partly read** (abstract, §4.4, §6.1 excerpt). https://arxiv.org/abs/2610.30193

*Documented:*
- Retrieve-then-filter still exposes unauthorized context in 86.1% of base queries (citing Namboothiri 2026).
- Engine-level row security drives tenant leakage to zero when metadata is clean.
- Under fail-open handling, a 12.5% rate of missing metadata labels restores 9.4–12.5% verbatim copying.
- "Suppressing access or answerability is not the same as preventing content disclosure."

**Bhatt et al., "Enterprise AI Must Enforce Participant-Aware Access Control", arXiv 2509.14608. Partly read** (abstract, search within text). https://arxiv.org/abs/2509.14608

*Documented:* deterministic enforcement; any content used must be "explicitly authorized for all users involved in the interaction". The parts I read do not discuss existence leakage or staleness.

**Windley, "Authorization Before Retrieval: Making RAG Safe by Construction", January 2026. Summary only.** https://www.windley.com/archives/2026/01/authorization_before_retrieval_making_rag_safe_by_construction.shtml

**Namboothiri, "Authorization-First Retrieval", TrustNLP 2026. Summary only.** https://aclanthology.org/2026.trustnlp-main.15/

Both argue for constraining the candidate set before any learned component. This is repo-memory's current order.

### 2.4 How real systems behave when an item is hidden

All of the following are **summary only**: the vendor documentation hosts were refused.

| System | Documented behaviour (per summary) | Behaviour class |
|---|---|---|
| GitHub REST API | Returns 404, not 403, for private repositories "to avoid confirming the existence of private repositories". https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api | (a) |
| SharePoint search | Security trimming removes results the user cannot read. Pre-trimming rewrites the query; post-trimming filters afterwards and can produce short or blank pages. https://learn.microsoft.com/en-us/archive/blogs/security_trimming_in_sharepoint_2013/custom-security-trimming-for-search-in-sharepoint-2013 | (a), with a paging side channel |
| Elasticsearch DLS | Restricted documents are never returned. Aggregations can reveal terms and counts from inaccessible documents, and scoring uses index-wide statistics that ignore the role filter. https://www.elastic.co/guide/en/elasticsearch/reference/8.19/security-limitations.html | (a), with documented side channels |
| Google Drive | A user holding a link to a file they cannot read gets "You need access" and can request it from the owner. A 2021 article notes the attacker "will only know of its existence". https://uit.stanford.edu/news/why-can-i-no-longer-access-file-google-drive | (c), only when the caller already holds a reference |
| XACML 3.0 | Obligations must be discharged by the policy enforcement point (PEP); advice may be ignored. No obligations or advice are returned with NotApplicable or Indeterminate. https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html (spec unread) | a carrier for (c), not a policy |
| SpiceDB (Zanzibar-style) | LookupResources returns accessible IDs, which then filter the database query. https://authzed.com/docs/spicedb/modeling/protecting-a-list-endpoint | (a) |

*Interpretation:*
- The common default for search and listing is (a).
- Systems reveal existence (c) mainly when the caller already holds an identifier. Drive's request page and repo-memory's own `superseded` status with the successor ID withheld are both examples.
- Elastic's documented limitations show that (a) is only as strong as its side channels. Ranking statistics computed over hidden items are one.

### 2.5 Stale or superseded documents under access control

I found no peer-reviewed work on this exact problem: a visible older version treated as current because the newer version is restricted.

Search summaries (**summary only**) turned up adjacent items:
- a patent where a document-control authority releases keys only for the current version (US8375290B1, https://patents.google.com/patent/US8375290);
- a 2007 TISSEC paper on version-aware XML access control (Iwaihara et al.);
- product bug reports where ACL changes do not propagate to old versions (Nuxeo NXP-8606).

The closest formal treatment I read is the polyinstantiation ambiguity in Cuppens & Gabillon. A low user sees a value that is true at their level but not true in the world.

## 3. Behaviours compared

| Behaviour | What leaks | What stays stale | Prior art | Engineering cost in repo-memory |
|---|---|---|---|---|
| (a) unchanged | nothing (if ranking and statistics exclude hidden items) | all three cases | GitHub 404, trimming, DLS, LookupResources, authorization-first RAG | none; current behaviour |
| (b) suppress | absence of an item the caller can otherwise read or knows of. This is membership inference by construction. | nothing, but the caller gets *missed* instead of stale (ablation: "missed is the safe outcome") | Sandhu–Jajodia alternatives (summary only); current-version-only patent; repo-memory's own status flip | low: evaluate relations over the full set, then authorize the output. Every visible field must be audited for references to hidden IDs. |
| (c) marker / escalate | existence of a related hidden assertion, and its scope/topic if shown | content only; the caller knows to ask | "Restricted" value (Sandhu–Jajodia via Cuppens); Drive request access; `lifecycle.md` hidden successor | moderate: needs the `discover` permission the contract defines but `policy.py`'s boolean hook lacks, a response field, and an owner/escalation route |
| (d) cover story / surrogate | nothing if the surrogate is consistent; inconsistent surrogates leak through inference (Cuppens Example 5) | a lie is worse than stale. A *truthful* sanitized summary ("legacy-settlement has an approved runtime exception; contact platform-security") is (c) in authored form. | Cuppens & Gabillon; SeaView; Sandhu–Jajodia | high: second authoring path, keeping it consistent on every update (Cuppens section 4) |
| (e) classify existence | only what the owner marks discoverable | only for assertions whose existence is itself secret | Cuppens footnote 2; contract's discover/read/read_provenance split | moderate: per-assertion field plus a two-level authorization hook |
| (f) unconditional caveat | nothing (constant output) | all, but the reader is warned | none found | trivial; weak signal, likely ignored |
| (g) trusted downgrader | one released verdict per question | none for answered questions | declassification "who/where" (summary only) | high: human or service in the loop; audit |
| (h) write-time constraint | nothing at read time | removes hidden-exception and hidden-successor cases at the source | Cuppens commit check (closest); Bhatt et al.'s "authorized for all participants" | low to moderate: a validation rule in governed writes, e.g. an exception overriding EA-x for repository R must be discoverable by every caller who can read EA-x at R |

## 4. Conclusion

**Is it already solved?** The trade-off is solved in the sense that it is fully
characterized. Multilevel-database research (SeaView, Sandhu–Jajodia, Cuppens–Gabillon,
roughly 1987–2000) established three points:

- a refusal or suppression that depends on hidden data reveals that the data exists;
- you cannot have freshness and non-interference for the same bit;
- the remedy is a policy decision about whether *existence* is classified separately from *content*.

The available answers are the ones listed above: show the low view unchanged,
return "restricted", or maintain a cover story. Industry systems default to (a)
for search and use (c) only where the caller already holds an identifier.
Nothing here needs new theory, and claiming novelty for the trade-off would be
manufactured differentiation.

**What applies directly to engineering guidance:**
- Cover stories as lies are unsuitable: an agent acting on a fabricated rule is worse off than one acting on a stale rule.
- The useful forms are (e), plus (c) where existence is discoverable, and (h) to prevent the case at write time.
- Most hidden exceptions in practice are probably *not* secret in existence. A team working on a repository usually needs to know an exception governs it, even if the incident behind it is restricted. The contract already handles that pattern with redacted provenance. This frequency is an assumption, not a measurement.

**What remains open for repo-memory (engineering decisions, not research gaps):**

1. `policy.py` has one boolean authorization hook. The retrieval contract defines `discover` separately from `read`, but resolution does not use it. Behaviours (c) and (e) need that split.
2. The governed write path reveals a successor's existence (`status: superseded`). Read-time resolution hides it. One documented position is needed.
3. Visible relation fields (`supersedes`, `overrides`, `superseded_by`) can name hidden IDs. *Correction by the reviewing session, 2026-12-03:* the read path already handles this. `filter_relationship_links` in `src/repo_memory/context.py` (issue #28) withholds links to IDs the caller cannot read, and both `memory_search` and `memory_get` apply it; `LifecycleService.history` does the same for related IDs. What remains is that a withheld link is silent, so a caller who sees `status: superseded` with no successor can still infer a hidden one (item 2).
4. If (b) or (c) is adopted, ranking or count metadata must not be computed over hidden items (the Elastic DLS lesson).
5. Whether stale exposure actually changes agent outcomes is unmeasured. The ablation measures delivery only, and its hidden-successor sample is 13 queries.

## 5. Limits of this survey

- **Hosts refused.** The proxy refused every host except arxiv.org (WebFetch: DNS failure; curl: CONNECT 403). These were therefore not read: profsandhu.com, docs.github.com, elastic.co, learn.microsoft.com, cs.purdue.edu, cse.chalmers.se, usenix.org, docs.oasis-open.org, windley.com, aclanthology.org and export.arxiv.org. Network settings were not changed.
- **Primary MLS sources unread.** Sandhu & Jajodia 1992, SeaView, Denning and Goguen–Meseguer are known only from search summaries. The Sandhu–Jajodia "restricted" semantics are known only via Cuppens & Gabillon's one-sentence citation.
- **Not read at all.** The Zanzibar paper (USENIX ATC 2019) and the XACML 3.0 normative text.
- **Search was not systematic.** Work on version-aware access control and on inference control in deductive databases (for example Biskup's controlled query evaluation, which addresses lying versus refusal directly) was not reached. It is the most likely place for closer prior art.
- **Partial reads.** arXiv papers marked "partly read" were read in the sections named, plus keyword search of the full text. Claims that a paper "does not discuss" a topic rest on that search.
