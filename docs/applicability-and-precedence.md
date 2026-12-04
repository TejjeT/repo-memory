# Applicability and Precedence

This document defines deterministic v0 semantics for resolving active Engineering Assertions.

The policy engine must not ask an LLM to invent precedence.

## Resolution pipeline

Given a target scope and time:

1. **Authorize**
   - inaccessible assertions never enter the candidate set

2. **Lifecycle filter**
   - status must be `approved`
   - `effective_from` must be active
   - `expires_at` must not have passed

3. **Applicability**
   - parent scopes apply to descendants
   - explicit repository targets may extend applicability across systems
   - explicit targeting may not cross the organization boundary in v0

4. **Supersession**
   - an active successor removes a superseded assertion from normal retrieval
   - the successor may name it directly, or through a chain of assertions that
     were themselves superseded (see "Supersession chains")
   - only assertions the caller can read take part; a hidden successor
     suppresses nothing (see "Hidden successors and restricted guidance")
   - history remains inspectable

5. **Explicit overrides**
   - an `approved-exception` overrides only assertion IDs named in its `overrides` list
   - narrower scope alone is never sufficient to suppress unrelated policy

6. **Conflicts**
   - declared conflicts are surfaced
   - v0 does not silently choose a winner

7. **Ordering**
   - narrower scope first
   - higher importance next
   - stable ID ordering last

## Why authorization comes first

Authorization must constrain the candidate set before semantic ranking or context assembly.

A caller should not be able to infer inaccessible engineering memory merely because it is semantically relevant.

## Scope hierarchy

```text
organization
  → domain
    → system
      → repository
        → component
          → branch
            → pull request
```

A populated level must match the target at the same level for normal inheritance.

## Explicit applicability

`applies_to` exists for legitimate cross-system cases.

Example: an incident-derived rule from Settlement Platform may explicitly apply to `payment-worker` even when that repository is cataloged under another system.

v0 guardrail:

> explicit repository targeting must stay inside the same organization.

This avoids turning a convenient repository ID match into a cross-tenant data leak.

## Exceptions

Example enterprise policy:

> New Java services target Java 25.

Repository exception:

> legacy-settlement remains on Java 17 until retirement milestone M-2027-01.

The exception must say:

```yaml
overrides:
  - EA-001
```

It does **not** suppress unrelated enterprise policies.

## Supersession

Historical rules are not deleted.

```text
EA-005
  status: superseded
  superseded_by: [EA-006]

EA-006
  status: approved
  supersedes: [EA-005]
```

Normal retrieval returns EA-006. Audit retrieval may return both.

### Supersession chains

Decided 2026-12-04 (#41, under the maintainer's delegation; reversible).

An older revision is sometimes left `approved` when its replacement was
recorded only on the successor, and that replacement was later replaced
itself:

```text
EA-R1  approved                      (never marked superseded)
EA-R2  superseded   supersedes EA-R1, superseded_by EA-R3
EA-R3  approved     supersedes EA-R2
```

Normal retrieval returns only EA-R3. An assertion is removed when an active,
applicable successor names it directly **or through a chain** whose every link:

- was itself superseded: status `superseded`, or `archived` while still naming
  a successor in `superseded_by` (it was superseded, then archived);
- is readable by the caller;
- applies to the target scope.

A relationship counts when either side declares it. A rejected, proposed,
expired or otherwise archived assertion does not carry a chain, so a rule it
would have replaced stays current unless the successor names it directly.
Self-links are ignored and cycles terminate.

Governed writes ([lifecycle.md](lifecycle.md)) do not create such chains:
approving a successor marks its predecessors superseded in the same commit.
Chains matter for corpora written directly to storage.

Measured effect on the synthetic ablation: queries with a broken chain went
from 3.7% to about 65% clean delivery; see
[supersession-options.md](../research/experiments/delivery-ablation/supersession-options.md).

### Hidden successors and restricted guidance

Decided 2026-12-04 (#41 gap 2 and #44, under the maintainer's delegation;
reversible).

Resolution uses only what the caller can read. A successor, exception or
related assertion the caller cannot read does not change what they receive.
If a caller can read a rule but not its replacement, they keep receiving the
rule as current.

This is deliberate. Suppressing the rule, or adding a "restricted guidance
exists" marker, would tell the caller that hidden guidance exists in their
topic. That trade-off between freshness and non-interference is well
established (see the
[survey](../research/access-aware-resolution/survey.md)), and returning the
visible view unchanged is the common default in access-controlled search.

The remedy is a governed act, not a read-time inference:

- Approving a successor through the lifecycle marks its predecessor
  `superseded` in the same commit, recorded with actor and reason. That is an
  authorized release of one fact: the old rule is no longer current.
- A caller who can read the old rule then no longer receives it from search,
  and a direct fetch shows `status: superseded` with the successor's ID
  withheld. Status is an attribute of the readable assertion itself and is
  returned as such.
- Corpora written directly to storage bypass this; keep them consistent or
  route writes through the lifecycle.

Not implemented: the retrieval contract distinguishes "may know it exists"
(`discover`) from "may read it", but resolution takes a single yes/no
authorization decision. A "restricted guidance exists" marker would need that
split; add it when a deployment needs one.

## Conflicts

```text
EA-100 conflicts_with EA-101
```

v0 behavior:

- return both active assertions
- emit a conflict marker
- require policy or human reconciliation

The engine does not ask an LLM to decide which organizational rule is authoritative.

## Future work

Potential future semantics:

- richer target expressions
- explicit tenant federation
- policy categories
- source-confidence weighting
- effective-date intervals
- conflict resolution workflows
