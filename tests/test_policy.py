from datetime import UTC, datetime

from repo_memory.models import EngineeringAssertion, Provenance, Scope, Target
from repo_memory.policy import ResolutionContext, resolve_assertions

NOW = datetime(2026, 10, 3, tzinfo=UTC)
SOURCE = (Provenance(type="document", uri="test://source"),)


def assertion(
    assertion_id: str,
    *,
    type: str = "constraint",
    scope: Scope,
    status: str = "approved",
    importance: str = "high",
    applies_to: tuple[Target, ...] = (),
    overrides: tuple[str, ...] = (),
    supersedes: tuple[str, ...] = (),
    superseded_by: tuple[str, ...] = (),
    conflicts_with: tuple[str, ...] = (),
) -> EngineeringAssertion:
    return EngineeringAssertion(
        id=assertion_id,
        type=type,
        content=assertion_id,
        scope=scope,
        applies_to=applies_to,
        status=status,
        importance=importance,
        provenance=SOURCE,
        overrides=overrides,
        supersedes=supersedes,
        superseded_by=superseded_by,
        conflicts_with=conflicts_with,
        created_at=NOW,
    )


def test_parent_scope_applies_to_repository():
    item = assertion("EA-001", scope=Scope(organization="Acme", domain="Payments"))
    context = ResolutionContext(
        scope=Scope(
            organization="Acme",
            domain="Payments",
            system="Settlement",
            repository="payment-worker",
        ),
        when=NOW,
    )

    result = resolve_assertions([item], context)

    assert [a.id for a in result.active] == ["EA-001"]


def test_explicit_repository_target_can_cross_system_inside_same_org():
    item = assertion(
        "EA-002",
        scope=Scope(organization="Acme", domain="Payments", system="Settlement"),
        applies_to=(Target(kind="repository", id="payment-worker"),),
    )
    context = ResolutionContext(
        scope=Scope(
            organization="Acme",
            domain="Operations",
            system="WorkerFleet",
            repository="payment-worker",
        ),
        when=NOW,
    )

    result = resolve_assertions([item], context)

    assert [a.id for a in result.active] == ["EA-002"]


def test_explicit_repository_target_cannot_cross_organization():
    item = assertion(
        "EA-002",
        scope=Scope(organization="Acme", domain="Payments"),
        applies_to=(Target(kind="repository", id="payment-worker"),),
    )
    context = ResolutionContext(
        scope=Scope(
            organization="OtherCo",
            domain="Payments",
            repository="payment-worker",
        ),
        when=NOW,
    )

    result = resolve_assertions([item], context)

    assert result.active == ()


def test_superseded_assertion_is_not_active():
    old = assertion(
        "EA-005",
        scope=Scope(organization="Acme", domain="Payments", system="Settlement"),
        superseded_by=("EA-006",),
    )
    current = assertion(
        "EA-006",
        scope=Scope(organization="Acme", domain="Payments", system="Settlement"),
        supersedes=("EA-005",),
    )
    context = ResolutionContext(
        scope=Scope(
            organization="Acme",
            domain="Payments",
            system="Settlement",
            repository="payment-api",
        ),
        when=NOW,
    )

    result = resolve_assertions([old, current], context)

    assert [a.id for a in result.active] == ["EA-006"]


def test_exception_only_overrides_policy_it_names():
    policy = assertion(
        "EA-001",
        type="policy",
        scope=Scope(organization="Acme"),
    )
    unrelated_policy = assertion(
        "EA-010",
        type="policy",
        scope=Scope(organization="Acme"),
    )
    exception = assertion(
        "EA-003",
        type="approved-exception",
        scope=Scope(
            organization="Acme",
            domain="Payments",
            system="Settlement",
            repository="legacy-settlement",
        ),
        overrides=("EA-001",),
    )
    context = ResolutionContext(
        scope=Scope(
            organization="Acme",
            domain="Payments",
            system="Settlement",
            repository="legacy-settlement",
        ),
        when=NOW,
    )

    result = resolve_assertions([policy, unrelated_policy, exception], context)

    assert {a.id for a in result.active} == {"EA-003", "EA-010"}


def test_authorization_happens_before_candidate_resolution():
    visible = assertion(
        "EA-visible",
        scope=Scope(organization="Acme", domain="Payments"),
    )
    hidden = assertion(
        "EA-hidden",
        scope=Scope(organization="Acme", domain="Payments"),
    )
    context = ResolutionContext(
        scope=Scope(
            organization="Acme",
            domain="Payments",
            repository="payment-api",
        ),
        when=NOW,
    )

    result = resolve_assertions(
        [visible, hidden],
        context,
        authorize=lambda item: item.id != "EA-hidden",
    )

    assert [a.id for a in result.active] == ["EA-visible"]


def test_declared_conflicts_are_reported_not_silently_resolved():
    first = assertion(
        "EA-100",
        scope=Scope(organization="Acme", domain="Payments"),
        conflicts_with=("EA-101",),
    )
    second = assertion(
        "EA-101",
        scope=Scope(organization="Acme", domain="Payments"),
    )
    context = ResolutionContext(
        scope=Scope(organization="Acme", domain="Payments"),
        when=NOW,
    )

    result = resolve_assertions([first, second], context)

    assert result.conflicts == (("EA-100", "EA-101"),)
    assert {a.id for a in result.active} == {"EA-100", "EA-101"}


# -- supersession chains (#41) ------------------------------------------------

ORG = Scope(organization="Acme")
REPO = Scope(organization="Acme", domain="Payments", repository="payment-worker")


def _active(items, **kwargs):
    context = ResolutionContext(scope=REPO, when=NOW)
    return [a.id for a in resolve_assertions(items, context, **kwargs).active]


def test_chain_through_superseded_revision_removes_older_revision_left_approved():
    # rev1 was never marked superseded; rev2 replaced it and was itself replaced.
    rev1 = assertion("EA-R1", scope=ORG)
    rev2 = assertion(
        "EA-R2", scope=ORG, status="superseded", supersedes=("EA-R1",), superseded_by=("EA-R3",)
    )
    rev3 = assertion("EA-R3", scope=ORG, supersedes=("EA-R2",))

    assert _active([rev1, rev2, rev3]) == ["EA-R3"]


def test_chain_counts_links_declared_from_either_side():
    successor_side = [
        assertion("EA-R1", scope=ORG),
        assertion("EA-R2", scope=ORG, status="superseded", supersedes=("EA-R1",)),
        assertion("EA-R3", scope=ORG, supersedes=("EA-R2",)),
    ]
    predecessor_side = [
        assertion("EA-R1", scope=ORG, superseded_by=("EA-R2",)),
        assertion("EA-R2", scope=ORG, status="superseded", superseded_by=("EA-R3",)),
        assertion("EA-R3", scope=ORG),
    ]

    assert _active(successor_side) == ["EA-R3"]
    assert _active(predecessor_side) == ["EA-R3"]


def test_archived_after_supersession_still_carries_the_chain():
    rev1 = assertion("EA-R1", scope=ORG)
    rev2 = assertion(
        "EA-R2", scope=ORG, status="archived", supersedes=("EA-R1",), superseded_by=("EA-R3",)
    )
    rev3 = assertion("EA-R3", scope=ORG, supersedes=("EA-R2",))

    assert _active([rev1, rev2, rev3]) == ["EA-R3"]


def test_rejected_or_never_superseded_intermediate_does_not_carry_the_chain():
    rev1 = assertion("EA-R1", scope=ORG)
    rev3 = assertion("EA-R3", scope=ORG, supersedes=("EA-R2",))
    for status in ("rejected", "proposed", "expired", "archived"):
        rev2 = assertion("EA-R2", scope=ORG, status=status, supersedes=("EA-R1",))

        assert sorted(_active([rev1, rev2, rev3])) == ["EA-R1", "EA-R3"], status


def test_unreadable_intermediate_does_not_carry_the_chain():
    rev1 = assertion("EA-R1", scope=ORG)
    rev2 = assertion(
        "EA-R2", scope=ORG, status="superseded", supersedes=("EA-R1",), superseded_by=("EA-R3",)
    )
    rev3 = assertion("EA-R3", scope=ORG, supersedes=("EA-R2",))

    visible = _active([rev1, rev2, rev3], authorize=lambda a: a.id != "EA-R2")

    assert sorted(visible) == ["EA-R1", "EA-R3"]


def test_intermediate_must_apply_to_the_target_scope():
    elsewhere = Scope(organization="Acme", domain="Identity")
    rev1 = assertion("EA-R1", scope=ORG)
    rev2 = assertion("EA-R2", scope=elsewhere, status="superseded", supersedes=("EA-R1",))
    rev3 = assertion("EA-R3", scope=ORG, supersedes=("EA-R2",))

    assert sorted(_active([rev1, rev2, rev3])) == ["EA-R1", "EA-R3"]


def test_hidden_successor_does_not_suppress_its_visible_predecessor():
    # Documented position (#41 gap 2, #44): resolution uses only what the
    # caller can read, so stale guidance stays visible rather than revealing
    # that a restricted successor exists.
    old = assertion("EA-OLD", scope=ORG)
    new = assertion("EA-NEW", scope=ORG, supersedes=("EA-OLD",))

    assert _active([old, new], authorize=lambda a: a.id != "EA-NEW") == ["EA-OLD"]
    assert _active([old, new]) == ["EA-NEW"]


def test_cycles_and_self_links_terminate_without_removing_anything_wrongly():
    loop = [
        assertion("EA-A", scope=ORG),
        assertion("EA-B", scope=ORG, status="superseded", supersedes=("EA-A", "EA-C")),
        assertion("EA-C", scope=ORG, status="superseded", supersedes=("EA-B",)),
    ]
    self_link = [assertion("EA-S", scope=ORG, supersedes=("EA-S",))]

    assert _active(loop) == ["EA-A"]
    assert _active(self_link) == ["EA-S"]
