"""Long-form document text for the distractor cases (issue #43). DRAFT.

``cases.py --documents long`` uses this instead of one-sentence texts, which
neither pilot model misread. The differences are meant to match how real
decision records read:

- the value sits inside prose, between background, rationale and rollout notes;
- each document also names one option that was considered and not chosen (its
  "decoy"), a value that appears nowhere else in the item;
- an exception states its value without saying "exempt from the rule".

Wording is drawn at random from the same pool for every document of a type. The
functions here are never told whether a document is stale, so wording cannot
reveal it. The relations that settle each question stay in the metadata (and in
the closing record line when status is in the text).
"""

from __future__ import annotations

import random

BACKGROUND = (
    "Teams had been choosing {topic} values on their own, and two on-call rotations in a "
    "row lost time working out which one was live.",
    "The platform group reviewed {topic} after a quarter in which several services behaved "
    "differently under the same load.",
    "During the capacity review we found {topic} handled in three different ways, none of "
    "them written down.",
    "Support kept receiving the same question about {topic}, usually from people who had "
    "just joined a team.",
)
REASONS = (
    "It held up in the load test at twice the usual traffic, and the dashboards stayed readable.",
    "It was the only option that did not need a change in the deployment pipeline.",
    "It leaves enough headroom for the nightly batch window without extra hardware.",
    "The storage and network groups both signed off on it after a two-week trial.",
)
ROLLOUT = (
    "Owners should make the change with their next regular release. Nobody needs to schedule "
    "separate downtime for it.",
    "The configuration linter reports a warning, not a failure, for the first two weeks.",
    "Please raise problems in the platform channel so that the answers stay searchable.",
    "Dashboards and alerts do not need changes. The runbook links here.",
)
RULE = (
    "After comparing the options we settled on {value} for {topic}. We also looked at {decoy}, "
    "but it did not give a clear benefit.",
    "{decoy} was the first proposal for {topic} and was turned down in review. Services are "
    "to run with {value}.",
    "Services set {topic} to {value}. The alternative on the table was {decoy}, which the "
    "review did not accept.",
)
EXCEPTION = (
    "{repository} depends on a vendor client that has its own limits, so the review board "
    "agreed that it runs {topic} with {value}. The team had first asked for {decoy}, which "
    "was not approved.",
    "The team that owns {repository} showed traces from its peak hours. {decoy} was discussed "
    "and dropped. The board approved {value} as the {topic} setting for this repository.",
    "For {repository} the approved {topic} setting is {value}. {decoy} was also considered "
    "for this repository but was not approved.",
)
CONSTRAINT = (
    "The incident review found that a single safeguard would have stopped the failure, so "
    "guard {value} stays on wherever this document applies, next to the regular {topic} "
    "setting. Guard {decoy} was suggested too, but it was not adopted.",
    "One action from the incident concerns {topic}: keep guard {value} enabled in addition to "
    "the regular setting. The group decided against guard {decoy}.",
)
DECISION = {
    "policy": RULE,
    "approved-exception": EXCEPTION,
    "incident-derived-constraint": CONSTRAINT,
}
TITLE = {
    "policy": "Decision record: {topic}",
    "approved-exception": "Review board note: {topic} in {repository}",
    "incident-derived-constraint": "Incident follow-up: {topic}",
}


def body(kind: str, topic: str, repository: str, value: str, decoy: str, seed: str) -> str:
    """Return the prose of one document. The same arguments give the same text."""

    rng = random.Random(f"distractor-document:{seed}")
    words = {"topic": topic, "repository": repository, "value": value, "decoy": decoy}
    decision = f"{rng.choice(DECISION[kind])} {rng.choice(REASONS)}"
    paragraphs = [rng.choice(BACKGROUND), decision, " ".join(rng.sample(ROLLOUT, 2))]
    return "\n".join(part.format(**words) for part in (TITLE[kind] + ".", *paragraphs))
