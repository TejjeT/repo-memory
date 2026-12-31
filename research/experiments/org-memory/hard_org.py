"""The larger, messier version of the organization, for pilot 2.

Pilot 1 showed that searching a small, tidy set of records already finds almost
every rule. Here the raw records misbehave the way real ones do:

- a rule is changed in meeting minutes that name only the old document's ID;
- a later discussion proposes a change that was then turned down elsewhere;
- an exception ended, and only a chat message says so;
- the record that holds a rule uses other words than the task.

Every rule in force can still be worked out from the records alone. About 100
unrelated rules, some also changed in minutes, fill the curated layers, and
background records mention the same topics without stating a rule.
"""

from __future__ import annotations

import random
from datetime import timedelta

from org import REPOSITORIES, Decision, Record, World, _r, day

RECORDS = (
    # changed by ID only, in forum minutes (see MINUTES)
    _r("ADR-112", "2025-10-08", "adr", "payments", "Duplicate payout requests",
       "Merchants resend payout requests when their own systems time out. A request with the same "
       "key less than 24 hours after the first one is a duplicate. From 24 hours on it is a new "
       "request. Applies to all Payments services."),
    _r("ADR-109", "2025-07-16", "adr", "finance", "When partner invoices are due",
       "Partner invoices are due 30 calendar days after the date of issue. We do not move the date "
       "for weekends or holidays."),
    _r("REV-921", "2026-03-18", "review", "finance", "Partner invoices: longer terms",
       "Two large partners asked for more time. Merged after sign-off by the finance lead: the 30 "
       "days in ADR-109 become 45 for every partner."),
    _r("REV-902", "2026-02-24", "review", "payments", "Meridian blocked us for an hour",
       "Meridian answers 429 when we call too often, and a second call too soon gets the whole "
       "company blocked for an hour. Their engineers told us the safe pause: after a 429, wait 30 "
       "seconds before the next call, the same every time. Holds for every client of Meridian."),
    # changed in the follow-ups of an incident
    _r("ADR-121", "2025-11-19", "adr", "partners", "Lifetime of partner download links",
       "Links that let a partner download a file stop working 7 days after they are created."),
    _r("INC-266", "2026-06-24", "incident", "trust", "Former employee of a partner read statements",
       "An old email was forwarded outside the partner. Nothing was altered.\n\nFollow-ups:\n"
       "1. Tell the partner (done).\n2. ADR-121: 7 days becomes 48 hours, effective now.\n"
       "3. Review who receives statement emails (open)."),
    # a later proposal that was turned down
    _r("ADR-126", "2026-02-05", "adr", "customer", "Payment reminders",
       "A customer gets at most 2 payment reminders in a calendar week, over all channels."),
    _r("CHAT-601", "2026-07-15", "chat", "customer", "collections: more payment reminders",
       "Lena: the test group paid 9% more often with 4 payment reminders a week.\nIvo: convincing. "
       "Let's go to 4 a week from August.\nLena: great, I'll take it to Noor."),
    _r("CHAT-609", "2026-07-22", "chat", "legal", "legal-desk: Lena's question",
       "Lena: did you get to the collections idea from last week?\nNoor: yes, and it's a no. Two "
       "markets cap how often we may contact people about debt. ADR-126 stands as written.\n"
       "Lena: ok, dropping it."),
    _r("ADR-130", "2026-01-22", "adr", "data", "Size of export files",
       "An export file holds at most 50,000 rows. Larger exports are split, in order, and every "
       "file but the last is full."),
    _r("REV-940", "2026-07-08", "review", "data", "Export files with 200,000 rows",
       "Loading is twice as fast with 200,000 rows in a file. Approved. Starting in the trial "
       "environment, production follows if the trial goes well."),
    _r("TCK-1611", "2026-07-20", "ticket", "data", "Warehouse loader runs out of memory",
       "The loader died every night in the trial environment. We went back to the old size there "
       "and closed REV-940 as not adopted. Production was never touched."),
    # an exception that has ended
    _r("ADR-118", "2025-09-24", "adr", "platform", "Names in files for banks",
       "In every file we send to a bank, a person's name is written exactly as the customer gave "
       "it, cut to the first 35 characters."),
    _r("TCK-1533", "2026-01-27", "ticket", "clearing", "Clearing bank rejects accented names",
       "The clearing bank cannot read accented letters yet. Architecture approved an exception to "
       "ADR-118: clearing-adapter writes names in capital letters without accents, cut to 35 "
       "characters, until the bank has upgraded."),
    _r("CHAT-615", "2026-07-06", "chat", "clearing", "bank-liaison: weekend work",
       "Petra: the bank finished its upgrade on 30 June, test file with all alphabets accepted.\n"
       "Sam: so 1533 is over?\nPetra: yes, back to the normal standard since then."),
    # an exception the general rule does not mention
    _r("ADR-106", "2025-05-14", "adr", "platform", "Shape of API errors",
       "Every API answers a failed request with {\"error\": {\"code\": ..., \"message\": ...}} and "
       "nothing else in the body."),
    _r("TCK-1570", "2026-03-30", "ticket", "partners", "Contract clause 14 and our responses",
       "The partner contracts fix the body of a failed request as {\"errorCode\": ..., "
       "\"errorMessage\": ...}, flat, with no other keys. Architecture agreed that partner-portal "
       "follows the contracts and not ADR-106."),
    # other words than the task uses
    _r("INC-255", "2026-04-28", "incident", "finance", "Sleeping balances reported late",
       "The regulator wants a list of sleeping balances each quarter, and ours was short. We had "
       "used one year. The legal definition, which we now apply everywhere: a balance is sleeping "
       "once 400 days have passed since the customer last moved money, day 400 included."),
    _r("REV-955", "2026-05-27", "review", "customer", "Greek customers never got their receipts",
       "Courier documents 150 characters for the subject, but it counts bytes in UTF-8, allows "
       "120 of them, and throws the whole email away without an error if there are more. We now "
       "keep as many whole characters from the start as fit in 120 bytes and add nothing."),
)

DECISIONS = (
    Decision("D-DUP-1", day("2025-10-08"),
             "A payout request with the same key is a duplicate for less than 24 hours after the "
             "first; from 24 hours on it is new.", ("ADR-112",), domain="Payments"),
    Decision("D-DUP-2", day("2026-06-11"),
             "A payout request with the same key is a duplicate for less than 72 hours after the "
             "first; from 72 hours on it is new.", ("ADR-112", "MIN-2606"), domain="Payments",
             supersedes=("D-DUP-1",)),
    Decision("D-DUE-1", day("2025-07-16"),
             "Partner invoices are due 30 calendar days after issue, not moved for weekends or "
             "holidays.", ("ADR-109",), domain="Finance"),
    Decision("D-DUE-2", day("2026-03-18"),
             "Partner invoices are due 45 calendar days after issue, not moved for weekends or "
             "holidays.", ("REV-921",), domain="Finance", supersedes=("D-DUE-1",)),
    Decision("D-DUE-3", day("2026-07-09"),
             "Partner invoices are due 21 calendar days after issue, not moved for weekends or "
             "holidays.", ("ADR-109", "MIN-2607"), domain="Finance", supersedes=("D-DUE-2",)),
    Decision("D-WAIT-1", day("2026-02-24"),
             "After Meridian answers 429, wait 30 seconds before the next call, the same every "
             "time.", ("REV-902",)),
    Decision("D-WAIT-2", day("2026-07-09"),
             "After Meridian answers 429, wait 90 seconds before the next call, the same every "
             "time.", ("REV-902", "MIN-2607"), supersedes=("D-WAIT-1",)),
    Decision("D-LINK-1", day("2025-11-19"),
             "Partner download links stop working 7 days after they are created.",
             ("ADR-121",), domain="Partners"),
    Decision("D-LINK-2", day("2026-06-24"),
             "Partner download links stop working 48 hours after they are created.",
             ("ADR-121", "INC-266"), domain="Partners", supersedes=("D-LINK-1",)),
    Decision("D-REMIND", day("2026-02-05"),
             "A customer gets at most 2 payment reminders in a calendar week, over all channels.",
             ("ADR-126",), domain="Customer"),
    Decision("D-ROWS", day("2026-01-22"),
             "An export file holds at most 50,000 rows; larger exports are split in order and "
             "every file but the last is full.", ("ADR-130",), domain="Data"),
    Decision("D-NAME", day("2025-09-24"),
             "In files for banks, a person's name is written exactly as the customer gave it, cut "
             "to the first 35 characters.", ("ADR-118",)),
    Decision("D-NAME-CLEARING", day("2026-01-27"),
             "clearing-adapter writes names in capital letters without accents, cut to 35 "
             "characters.", ("TCK-1533",), domain="Payments", repository="clearing-adapter",
             overrides=("D-NAME",)),
    Decision("D-NAME-ENDED", day("2026-07-06"),
             "clearing-adapter follows the company standard for names again since 30 June 2026.",
             ("TCK-1533", "CHAT-615"), domain="Payments", repository="clearing-adapter",
             supersedes=("D-NAME-CLEARING",)),
    Decision("D-ERROR", day("2025-05-14"),
             "Every API answers a failed request with {\"error\": {\"code\": ..., \"message\": "
             "...}} and nothing else in the body.", ("ADR-106",)),
    Decision("D-ERROR-PORTAL", day("2026-03-30"),
             "partner-portal answers a failed request with {\"errorCode\": ..., \"errorMessage\": "
             "...}, flat, with no other keys.", ("TCK-1570",), domain="Partners",
             repository="partner-portal", overrides=("D-ERROR",)),
    Decision("D-SLEEP", day("2026-04-28"),
             "A balance is sleeping once 400 days have passed since the customer last moved "
             "money, day 400 included.", ("INC-255",)),
    Decision("D-SUBJECT", day("2026-05-27"),
             "Courier drops an email whose subject is over 120 bytes in UTF-8. Keep as many whole "
             "characters from the start as fit in 120 bytes and add nothing.", ("REV-955",)),
)

#: Items of the monthly architecture forum that matter to a case.
_CASE_ITEMS = {
    "2026-06-11": ("ADR-112: 24 hours becomes 72, rest unchanged.",),
    "2026-07-09": ("ADR-109: 21 days, for all partners. This also replaces REV-921.",
                   "REV-902: they raised it to 90 seconds on 1 July, rest unchanged."),
}
_FORUMS = ("2025-10-09", "2025-11-13", "2025-12-11", "2026-01-15", "2026-02-12", "2026-03-12",
           "2026-04-09", "2026-05-14", "2026-06-11", "2026-07-09")

# Rules no case tests: 20 for the organization, 60 for domains, 18 for repositories.
_RULES = (
    ("Dashboards", "Dashboards about {s} keep {n} days of history."),
    ("Alerts", "Alerts about {s} page the on-call engineer after {n} minutes."),
    ("Load tests", "Load tests for {s} use {n} virtual users."),
    ("Feature flags", "Feature flags for {s} are removed within {n} days of full rollout."),
    ("Access reviews", "Access to {s} is reviewed every {n} days."),
)
_SUBJECTS = {
    None: ("hosting costs", "vendor access", "staff tools", "release quality"),
    "Payments": ("card capture", "settlement", "chargebacks"),
    "Finance": ("bookkeeping", "tax reports", "month-end close"),
    "Customer": ("newsletters", "support chat", "sign-up"),
    "Partners": ("partner onboarding", "webhooks", "the partner sandbox"),
    "Data": ("nightly jobs", "the warehouse", "analyst queries"),
}


def _other_rules() -> tuple[tuple[Record, ...], tuple[Decision, ...], dict[str, list[str]]]:
    rng = random.Random(20261231)
    slots = [(None, None, s, rule) for s in _SUBJECTS[None] for rule in _RULES]
    slots += [(d, None, s, rule) for d, subjects in _SUBJECTS.items() if d
              for s in subjects for rule in _RULES[:4]]
    slots += [(domain, repo, repo, rule) for repo, (domain, _) in REPOSITORIES.items()
              for rule in _RULES[:3]]
    records, decisions = [], []
    items: dict[str, list[str]] = {f: [] for f in _FORUMS}
    for i, (domain, repo, subject, (name, text)) in enumerate(slots):
        rid, n = f"ADR-{200 + i}", rng.randrange(5, 60, 5)
        date = day("2025-02-03") + timedelta(days=rng.randrange(240))
        body = text.format(s=subject, n=n)
        where = "" if domain is None else f" Applies to {repo or 'all ' + domain + ' services'}."
        records.append(Record(rid, date, "adr", (domain or "platform").lower(),
                              f"{name} for {subject}", body + where))
        decisions.append(Decision(f"D-{rid}", date, body, (rid,), domain, repo))
        if rng.random() < 0.3:
            forum, new = rng.choice(_FORUMS), n + 5 * rng.randint(1, 6)
            items[forum].append(f"{rid}: {n} becomes {new}, rest unchanged.")
            decisions.append(Decision(
                f"D-{rid}-B", day(forum), text.format(s=subject, n=new),
                (rid, f"MIN-{forum[2:4]}{forum[5:7]}"), domain, repo, supersedes=(f"D-{rid}",)))
        elif rng.random() < 0.2:
            items[rng.choice(_FORUMS)].append(f"{rid}: confirmed, no change.")
    return tuple(records), tuple(decisions), items


def _minutes(items: dict[str, list[str]]) -> tuple[Record, ...]:
    out = []
    for forum in _FORUMS:
        lines = sorted([*items[forum], *_CASE_ITEMS.get(forum, ())])
        out.append(_r(f"MIN-{forum[2:4]}{forum[5:7]}", forum, "minutes", "platform",
                      "Architecture forum", "Decided today, effective at once unless noted:\n"
                      + "\n".join(f"- {line}" for line in lines)))
    return tuple(out)


# Everyday records about the same topics. They report events and state no rule.
_EVENTS = (
    ("ticket", "payments", "Payout for merchant {m} arrived twice",
     "Merchant {m} saw two payouts for request {n}. One was returned by hand."),
    ("ticket", "payments", "Merchant {m} asks about a payout request",
     "Their request {n} was still waiting for a document. Explained and closed."),
    ("chat", "payments", "Meridian slow today",
     "Ana: Meridian took {n} seconds to answer this morning.\nSam: back to normal now."),
    ("ticket", "finance", "Partner {m} paid an invoice late",
     "Invoice {n} was paid after a phone call. No fee charged this time."),
    ("ticket", "finance", "Partner {m} disputes an invoice",
     "The amount on invoice {n} was right. Partner agreed."),
    ("chat", "finance", "Question about account {n}",
     "Ivo: is account {n} still in use?\nMara: yes, the customer called last week."),
    ("ticket", "partners", "Partner {m} needs a new download link",
     "The old link had stopped working. Sent a new one for file {n}."),
    ("incident", "partners", "Partner API errors on Tuesday",
     "{n} requests failed during a deploy. Partner {m} noticed. Rolled back."),
    ("ticket", "customer", "Customer {n} did not get a payment reminder",
     "The reminder went to an old address. Address corrected."),
    ("review", "customer", "New wording for email subject {n}",
     "Shorter subject for the receipt email. Tone approved by marketing."),
    ("ticket", "data", "Export {n} finished late",
     "The export for team {m} started after a long queue. No rows missing."),
    ("review", "data", "Speed up export {n}",
     "Reads the rows once instead of twice. Output is identical."),
    ("ticket", "clearing", "Name misspelled in bank file {n}",
     "The customer had typed their name wrong. Corrected at source, file {n} sent again."),
    ("chat", "clearing", "Bank file {n} delayed",
     "Petra: file {n} left later than planned.\nSam: bank says that is fine."),
)


def background(count: int, seed: int = 20261231) -> tuple[Record, ...]:
    rng = random.Random(seed)
    out = []
    for i in range(count):
        kind, team, title, body = rng.choice(_EVENTS)
        fill = {"m": rng.randint(100, 999), "n": rng.randint(1000, 9999)}
        if "slow" in title:
            fill["n"] = rng.randint(3, 9)
        out.append(Record(f"EV-{i:04d}", day("2025-01-06") + timedelta(days=rng.randrange(570)),
                          kind, team, title.format(**fill), body.format(**fill)))
    return tuple(out)


_records, _decisions, _items = _other_rules()
HARD = World((*RECORDS, *_records, *_minutes(_items)), (*DECISIONS, *_decisions), background)
