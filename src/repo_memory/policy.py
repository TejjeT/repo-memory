"""Deterministic applicability and precedence rules.

The policy engine intentionally does not call an LLM. It computes the active
assertion set from authorization, hierarchy, lifecycle, explicit targeting,
supersession, and explicit overrides.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime

from .models import EngineeringAssertion, Scope

AuthorizationHook = Callable[[EngineeringAssertion], bool]


@dataclass(frozen=True, slots=True)
class ResolutionContext:
    """Inputs required to resolve active engineering assertions."""

    scope: Scope
    when: datetime


@dataclass(frozen=True, slots=True)
class ResolutionResult:
    """Resolved active assertions plus non-fatal conflicts."""

    active: tuple[EngineeringAssertion, ...]
    conflicts: tuple[tuple[str, str], ...]


def resolve_assertions(
    assertions: Iterable[EngineeringAssertion],
    context: ResolutionContext,
    *,
    authorize: AuthorizationHook | None = None,
) -> ResolutionResult:
    """Resolve assertions applicable to a target engineering scope.

    Resolution is deterministic:
    authorization -> lifecycle -> applicability -> supersession -> overrides
    -> conflict reporting -> ordering.

    Supersession follows chains through readable assertions that were
    themselves superseded, so an older assertion left ``approved`` is still
    removed when its successor was later replaced.
    """

    authorize = authorize or (lambda _: True)

    readable = [assertion for assertion in assertions if authorize(assertion)]
    candidates = [
        assertion
        for assertion in readable
        if assertion.active_at(context.when) and _applies(assertion, context.scope)
    ]
    # Superseded assertions never become candidates, but they can link an
    # active successor to an older assertion that was left approved.
    links = [
        assertion
        for assertion in readable
        if _was_superseded(assertion) and _applies(assertion, context.scope)
    ]

    remaining = _remove_superseded(candidates, links)
    remaining = _apply_explicit_overrides(remaining)

    return ResolutionResult(
        active=tuple(sorted(remaining, key=_sort_key)),
        conflicts=_detect_declared_conflicts(remaining),
    )


def _applies(assertion: EngineeringAssertion, target_scope: Scope) -> bool:
    if assertion.scope.applies_to(target_scope):
        return True

    return (
        assertion.scope.same_organization(target_scope)
        and assertion.explicitly_targets_repository(target_scope.repository)
    )


def _was_superseded(assertion: EngineeringAssertion) -> bool:
    """Return whether the assertion was replaced by a successor.

    Its status is ``superseded``, or it was archived after being superseded
    (it still names a successor). Rejected, withdrawn or expired assertions
    never carry a supersession chain.
    """

    if assertion.status == "superseded":
        return True
    return assertion.status == "archived" and bool(assertion.superseded_by)


def _remove_superseded(
    candidates: list[EngineeringAssertion],
    links: list[EngineeringAssertion],
) -> list[EngineeringAssertion]:
    """Remove candidates that an active candidate supersedes.

    A successor may name a candidate directly, or through a chain of
    assertions in ``links`` (readable, applicable, already superseded).
    A relationship counts when either side declares it. Assertions the caller
    cannot read are never part of a chain, so hidden successors suppress
    nothing.
    """

    active_ids = {assertion.id for assertion in candidates}
    known = active_ids | {assertion.id for assertion in links}
    successors: dict[str, set[str]] = {}
    for assertion in (*candidates, *links):
        for older in assertion.supersedes:
            if older in known:
                successors.setdefault(older, set()).add(assertion.id)
        for newer in assertion.superseded_by:
            if newer in known:
                successors.setdefault(assertion.id, set()).add(newer)

    def has_active_successor(start: str) -> bool:
        seen: set[str] = set()
        pending = list(successors.get(start, ()))
        while pending:
            node = pending.pop()
            if node in seen or node == start:
                continue
            seen.add(node)
            if node in active_ids:
                return True
            pending.extend(successors.get(node, ()))
        return False

    return [assertion for assertion in candidates if not has_active_successor(assertion.id)]


def _apply_explicit_overrides(
    assertions: list[EngineeringAssertion],
) -> list[EngineeringAssertion]:
    """Remove only assertions explicitly overridden by an active exception."""

    by_id = {assertion.id: assertion for assertion in assertions}
    overridden_ids = {
        overridden_id
        for assertion in assertions
        if assertion.type == "approved-exception"
        for overridden_id in assertion.overrides
        if overridden_id in by_id
    }
    return [assertion for assertion in assertions if assertion.id not in overridden_ids]


def _detect_declared_conflicts(
    assertions: list[EngineeringAssertion],
) -> tuple[tuple[str, str], ...]:
    ids = {assertion.id for assertion in assertions}
    pairs: set[tuple[str, str]] = set()

    for assertion in assertions:
        for other in assertion.conflicts_with:
            if other in ids:
                pairs.add(tuple(sorted((assertion.id, other))))

    return tuple(sorted(pairs))


def _sort_key(assertion: EngineeringAssertion) -> tuple[int, int, str]:
    importance_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    return (
        -assertion.scope.depth(),
        importance_order.get(assertion.importance, 99),
        assertion.id,
    )
