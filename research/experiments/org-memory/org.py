"""The synthetic organization: repositories, dated records and decisions.

Everything here is invented. ``RECORDS`` are the raw, scattered sources a
company would really have (ADRs, incident notes, reviews, chat). ``DECISIONS``
are what a curator would capture from them. Every decision cites the records
it comes from, so the curated arms never hold a fact the raw records lack.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

ORG = "Acme"

#: repository -> (domain, one-line description)
REPOSITORIES = {
    "payments-gateway": ("Payments", "Card capture and settlement export."),
    "clearing-adapter": ("Payments", "Files exchanged with the clearing bank."),
    "ledger": ("Finance", "Fees, entries and partner statements."),
    "notifications": ("Customer", "Customer email and SMS."),
    "partner-portal": ("Partners", "Partner API and webhooks."),
    "analytics-export": ("Data", "Nightly exports for analysts."),
}


def day(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


@dataclass(frozen=True)
class Record:
    id: str
    date: datetime
    kind: str  # adr | incident | review | chat | ticket | minutes
    team: str
    title: str
    body: str

    def path(self) -> str:
        slug = "-".join("".join(c if c.isalnum() else " " for c in self.title.lower()).split())
        return f"{self.kind}/{self.date:%Y-%m-%d}-{self.id}-{slug}.md"

    def text(self) -> str:
        return (
            f"# {self.title}\n\n{self.id} | {self.date:%Y-%m-%d} | {self.team}\n\n{self.body}\n"
        )


@dataclass(frozen=True)
class Decision:
    id: str
    decided: datetime
    text: str
    sources: tuple[str, ...]
    domain: str | None = None  # None: the whole organization
    repository: str | None = None
    supersedes: tuple[str, ...] = ()
    overrides: tuple[str, ...] = ()  # set only on an approved exception


def _r(rid: str, date: str, kind: str, team: str, title: str, body: str) -> Record:
    return Record(rid, day(date), kind, team, title, body)


AUTHORED_RECORDS = (
    # find: settlement amount format
    _r("ADR-031", "2026-02-11", "adr", "clearing", "Amounts in settlement files",
       "The clearing bank rejects decimal points. In every settlement file and export we write "
       "amounts in minor units, zero-padded on the left to 12 digits, with no separator. "
       "Example: 12.34 is written 000000001234. Applies to all Payments repositories."),
    # find: account masking
    _r("INC-208", "2026-03-19", "incident", "trust", "Support callers guessed full account numbers",
       "Messages showed four trailing digits, and support used the same four digits to verify "
       "callers. Action, agreed with Legal: anything sent to a customer shows only the last two "
       "digits of an account number, every other digit replaced by an asterisk, length kept."),
    # change: capture attempts
    _r("ADR-012", "2025-06-03", "adr", "payments", "Capture timeouts",
       "The card network drops requests at peak. On a timeout, capture is attempted up to 4 times "
       "in total before we give up."),
    _r("INC-241", "2026-05-22", "incident", "payments", "Capture storm during network brownout",
       "Four attempts per payment multiplied load during the brownout and extended it by 40 "
       "minutes. Decision from the review: capture is attempted at most 2 times in total. "
       "Effective immediately for all Payments services."),
    # change: webhook signatures
    _r("ADR-019", "2025-09-15", "adr", "partners", "Webhook signatures",
       "We sign the raw body with HMAC-SHA256 using the partner secret and send the hex digest "
       "with the prefix v1=."),
    _r("REV-877", "2026-06-09", "review", "partners", "Replay protection for webhooks",
       "Security would not sign off on v1 because a captured request can be replayed. Merged "
       "outcome: sign the timestamp, a full stop, then the body (HMAC-SHA256, hex) and use the "
       "prefix v2=. New code must not produce v1 signatures."),
    # change: fee rounding
    _r("ADR-008", "2025-04-28", "adr", "finance", "Fee rounding",
       "Fees are rounded to the nearest cent, and exact halves go up."),
    _r("CHAT-512", "2026-07-02", "chat", "finance", "finance-eng: fee rounding after the audit",
       "Mara: auditors signed the new policy. Any fraction of a cent on a fee goes up to the next "
       "whole cent, no more nearest-cent.\nIvo: from when?\nMara: from 1 July, everywhere we "
       "compute a fee."),
    # exception: timestamps
    _r("ADR-003", "2025-02-10", "adr", "platform", "Timestamps",
       "All services write timestamps in UTC as ISO 8601 with a trailing Z, to the second."),
    _r("TCK-1440", "2026-04-14", "ticket", "clearing", "Clearing bank header timestamp",
       "The bank parses header times as fixed UTC+1 all year, in the form YYYYMMDDHHMMSS with no "
       "separators. Architecture approved an exception to the timestamp standard for "
       "clearing-adapter file headers only."),
    # exception: emails in exports
    _r("ADR-022", "2025-10-30", "adr", "privacy", "Customer emails in exports",
       "Exports must not contain customer email addresses. Drop the field."),
    _r("TCK-1502", "2026-05-06", "ticket", "data", "Deduplicating customers across exports",
       "Analysts cannot deduplicate without the address. Privacy approved an exception for "
       "analytics-export: include a column email_sha256, the hex SHA-256 of the trimmed, "
       "lower-cased address. The address itself still never leaves."),
    # reuse: provider batch limit
    _r("REV-790", "2026-03-02", "review", "payments", "Receipts missing for large merchants",
       "Root cause: the Courier provider documents 500 recipients per call but silently drops "
       "everything after the first 100. We now send receipts in chunks of 100 at most. Other "
       "teams using Courier will hit the same thing."),
    # reuse: partner number format
    _r("REV-815", "2026-04-01", "review", "partners", "Meridian refunds imported as charges",
       "Meridian writes amounts the continental way: full stop for thousands, comma for decimals, "
       "and the minus sign at the END for refunds, for example 1.234,50-. Our first importer "
       "ignored the trailing minus."),
    # decisions no case tests, so the curated arms are not a list of answers
    _r("ADR-027", "2025-12-04", "adr", "platform", "Service log format",
       "Services log JSON lines with a trace_id field."),
    _r("ADR-034", "2026-03-11", "adr", "payments", "Refund approval",
       "Refunds above 5,000 euros need a second approver."),
    _r("ADR-036", "2026-04-20", "adr", "customer", "Quiet hours",
       "Marketing SMS is not sent between 21:00 and 08:00 in the customer's time zone."),
    _r("ADR-038", "2026-05-12", "adr", "partners", "API versioning",
       "Breaking partner API changes need a new path version and 180 days of overlap."),
    _r("ADR-040", "2026-06-17", "adr", "data", "Export file names",
       "Export files are named dataset, underscore, then the date as YYYY-MM-DD."),
    _r("ADR-041", "2026-06-25", "adr", "finance", "Closed periods",
       "Entries in a closed period are corrected by a new entry, never edited."),
)

DECISIONS = (
    Decision("D-AMOUNT", day("2026-02-11"),
             "Settlement files and exports write amounts in minor units, zero-padded on the left "
             "to 12 digits, with no separator (12.34 is 000000001234).",
             ("ADR-031",), domain="Payments"),
    Decision("D-MASK", day("2026-03-19"),
             "Anything sent to a customer shows only the last two digits of an account number; "
             "every other digit is an asterisk and the length is kept.", ("INC-208",)),
    Decision("D-CAPTURE-1", day("2025-06-03"),
             "On a timeout, capture is attempted up to 4 times in total.",
             ("ADR-012",), domain="Payments"),
    Decision("D-CAPTURE-2", day("2026-05-22"),
             "On a timeout, capture is attempted at most 2 times in total.",
             ("INC-241",), domain="Payments", supersedes=("D-CAPTURE-1",)),
    Decision("D-SIGN-1", day("2025-09-15"),
             "Webhooks: HMAC-SHA256 of the raw body, hex, prefixed v1=.",
             ("ADR-019",), domain="Partners"),
    Decision("D-SIGN-2", day("2026-06-09"),
             "Webhooks: HMAC-SHA256 of the timestamp, a full stop, then the body; hex, prefixed "
             "v2=. New code must not produce v1 signatures.",
             ("REV-877",), domain="Partners", supersedes=("D-SIGN-1",)),
    Decision("D-FEE-1", day("2025-04-28"),
             "Fees are rounded to the nearest cent; exact halves go up.", ("ADR-008",)),
    Decision("D-FEE-2", day("2026-07-02"),
             "Any fraction of a cent on a fee is rounded up to the next whole cent.",
             ("CHAT-512",), supersedes=("D-FEE-1",)),
    Decision("D-TIME", day("2025-02-10"),
             "Timestamps are UTC, ISO 8601 with a trailing Z, to the second.", ("ADR-003",)),
    Decision("D-TIME-CLEARING", day("2026-04-14"),
             "clearing-adapter file headers write times as fixed UTC+1 all year, in the form "
             "YYYYMMDDHHMMSS.",
             ("TCK-1440",), domain="Payments", repository="clearing-adapter",
             overrides=("D-TIME",)),
    Decision("D-EMAIL", day("2025-10-30"),
             "Exports must not contain customer email addresses; drop the field.", ("ADR-022",)),
    Decision("D-EMAIL-ANALYTICS", day("2026-05-06"),
             "analytics-export includes email_sha256, the hex SHA-256 of the trimmed, lower-cased "
             "address, and never the address itself.",
             ("TCK-1502",), domain="Data", repository="analytics-export",
             overrides=("D-EMAIL",)),
    Decision("D-COURIER", day("2026-03-02"),
             "The Courier provider silently drops recipients after the first 100 in a call, "
             "although it documents 500. Send at most 100 per call.", ("REV-790",)),
    Decision("D-MERIDIAN", day("2026-04-01"),
             "Meridian amounts use a full stop for thousands, a comma for decimals and a trailing "
             "minus for refunds (1.234,50-).", ("REV-815",)),
    Decision("D-LOG", day("2025-12-04"),
             "Services log JSON lines with a trace_id field.", ("ADR-027",)),
    Decision("D-REFUND", day("2026-03-11"),
             "Refunds above 5,000 euros need a second approver.", ("ADR-034",), domain="Payments"),
    Decision("D-QUIET", day("2026-04-20"),
             "Marketing SMS is not sent between 21:00 and 08:00 in the customer's time zone.",
             ("ADR-036",), domain="Customer"),
    Decision("D-VERSION", day("2026-05-12"),
             "Breaking partner API changes need a new path version and 180 days of overlap.",
             ("ADR-038",), domain="Partners"),
    Decision("D-FILENAME", day("2026-06-17"),
             "Export files are named dataset, underscore, then the date as YYYY-MM-DD.",
             ("ADR-040",), domain="Data"),
    Decision("D-CLOSED", day("2026-06-25"),
             "Entries in a closed period are corrected by a new entry, never edited.",
             ("ADR-041",), domain="Finance"),
)

# Background records: same vocabulary, other business units, no bearing on any
# case. Each names its unit, so none is a contradictory rule for our six repos.
_UNITS = ("Warehouse", "Storefront", "Fleet", "Recruiting", "Facilities")
_TOPICS = (
    ("adr", "Retry policy for {u} {s}",
     "{u} {s} retries a failed call {n} times with backoff. This covers {u} systems only."),
    ("review", "Batch size in {u} {s}",
     "{u} {s} now processes {n} items per batch. The old value timed out on Mondays."),
    ("incident", "{u} {s} showed wrong times",
     "A {u} {s} screen used local time. {u} fixed the display; stored data was correct."),
    ("ticket", "Export columns for {u} {s}",
     "{u} asked for {n} more columns in the {s} export. Delivered, no customer data involved."),
    ("chat", "{u} channel: {s} rounding",
     "A {u} report rounded {s} weights to {n} decimals. Agreed to leave it."),
    ("adr", "Signing {u} {s} messages",
     "{u} {s} messages between internal hosts are signed with a key rotated every {n} days."),
)
_SUBJECTS = ("inventory", "roster", "label", "booking", "invoice", "sensor")


def background_records(count: int, seed: int = 20261229) -> tuple[Record, ...]:
    rng = random.Random(seed)
    start = day("2025-01-06")
    out = []
    for i in range(count):
        kind, title, body = rng.choice(_TOPICS)
        fill = {"u": rng.choice(_UNITS), "s": rng.choice(_SUBJECTS), "n": rng.randint(3, 60)}
        date = start + timedelta(days=rng.randrange(560))
        out.append(Record(f"BG-{i:04d}", date, kind, fill["u"].lower(),
                          title.format(**fill), body.format(**fill)))
    return tuple(out)


@dataclass(frozen=True)
class World:
    """One version of the organization's records and what was captured from them."""

    records: tuple[Record, ...]
    decisions: tuple[Decision, ...]
    background: Callable[[int], tuple[Record, ...]]

    def records_as_of(self, when: datetime, background: int = 150) -> tuple[Record, ...]:
        """Every record that existed at ``when``, oldest first."""
        found = (r for r in (*self.records, *self.background(background)) if r.date <= when)
        return tuple(sorted(found, key=lambda r: (r.date, r.id)))

    def decisions_as_of(self, when: datetime) -> tuple[Decision, ...]:
        """Every decision captured by ``when``, including ones since replaced."""
        return tuple(d for d in self.decisions if d.decided <= when)


SMALL = World(AUTHORED_RECORDS, DECISIONS, background_records)
