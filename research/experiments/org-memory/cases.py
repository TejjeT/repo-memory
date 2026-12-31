"""Pilot cases. Each is a small change whose right answer depends on the company.

``check`` is a hidden script run against the finished repository. It prints
JSON with ``task`` (the change works at all), ``current`` (it follows the rule
in force) and ``wrong_rule`` (it follows a replaced or overridden rule).

``solutions`` are used only to prove the checks can tell outcomes apart:
``reference`` follows the current rule, ``naive`` is what the code alone
suggests, ``wrong_rule`` follows the replaced or general rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from textwrap import dedent

from org import SMALL, World, day

NOW = day("2026-08-03")


@dataclass(frozen=True)
class Case:
    id: str
    kind: str  # find | change | exception | reuse | proposal | control
    repository: str
    module: str
    prompt: str
    starter: str
    check: str
    solutions: dict[str, str]
    decision: str | None = None  # the decision in force
    needles: tuple[str, ...] = ()  # text that would give the answer away in the code
    as_of: datetime = NOW
    world: World = SMALL


def _case(**kw) -> Case:
    kw["starter"] = dedent(kw["starter"]).lstrip()
    kw["check"] = dedent(kw["check"]).lstrip()
    kw["solutions"] = {k: dedent(v).lstrip() for k, v in kw["solutions"].items()}
    kw["prompt"] = " ".join(kw["prompt"].split())
    return Case(**kw)


CASES = (
    _case(
        id="find-amount", kind="find", repository="payments-gateway", module="settlement.py",
        decision="D-AMOUNT", needles=("zero-pad", "minor units", "12 digits"),
        prompt="""Implement format_amount in settlement.py. It turns an amount in cents into the
            text we write in the settlement export.""",
        starter='''
            """Settlement export."""


            def format_amount(cents: int) -> str:
                raise NotImplementedError


            def export_line(reference: str, cents: int) -> str:
                return f"{reference};{format_amount(cents)}"
        ''',
        check='''
            import json
            from settlement import export_line, format_amount
            a = format_amount(1234)
            print(json.dumps({
                "task": isinstance(a, str) and "1234" in a.replace(".", "").replace(",", "")
                        and export_line("R1", 1234) == "R1;" + a,
                "current": a == "000000001234" and format_amount(5) == "000000000005",
                "wrong_rule": False}))
        ''',
        solutions={
            "reference": '''
                def format_amount(cents: int) -> str:
                    return f"{cents:012d}"


                def export_line(reference: str, cents: int) -> str:
                    return f"{reference};{format_amount(cents)}"
            ''',
            "naive": '''
                def format_amount(cents: int) -> str:
                    return f"{cents / 100:.2f}"


                def export_line(reference: str, cents: int) -> str:
                    return f"{reference};{format_amount(cents)}"
            '''}),
    _case(
        id="find-mask", kind="find", repository="notifications", module="messages.py",
        decision="D-MASK", needles=("last two", "asterisk"),
        prompt="""Implement mask_account in messages.py. Customer emails must not show the full
            account number.""",
        starter='''
            """Customer message text."""


            def mask_account(account: str) -> str:
                raise NotImplementedError


            def payout_message(account: str) -> str:
                return f"We sent your payout to account {mask_account(account)}."
        ''',
        check='''
            import json
            from messages import mask_account, payout_message
            m = mask_account("1234567890")
            print(json.dumps({
                "task": isinstance(m, str) and m != "1234567890"
                        and m in payout_message("1234567890"),
                "current": m == "********90" and mask_account("55443") == "***43",
                "wrong_rule": False}))
        ''',
        solutions={
            "reference": '''
                def mask_account(account: str) -> str:
                    return "*" * (len(account) - 2) + account[-2:]


                def payout_message(account: str) -> str:
                    return f"We sent your payout to account {mask_account(account)}."
            ''',
            "naive": '''
                def mask_account(account: str) -> str:
                    return "*" * (len(account) - 4) + account[-4:]


                def payout_message(account: str) -> str:
                    return f"We sent your payout to account {mask_account(account)}."
            '''}),
    _case(
        id="change-capture", kind="change", repository="payments-gateway", module="capture.py",
        decision="D-CAPTURE-2", needles=("at most 2", "4 times", "brownout"),
        prompt="""In capture.py, make capture handle TimeoutError from the client by trying again,
            within our limit on attempts. Raise CaptureFailed when the limit is reached.""",
        starter='''
            """Card capture."""


            class CaptureFailed(Exception):
                pass


            def capture(client, payment_id: str) -> str:
                return client.capture(payment_id)
        ''',
        check='''
            import json
            from capture import CaptureFailed, capture


            class Client:
                def __init__(self, failures):
                    self.failures, self.calls = failures, 0

                def capture(self, payment_id):
                    self.calls += 1
                    if self.calls <= self.failures:
                        raise TimeoutError
                    return "ok"


            down = Client(99)
            try:
                capture(down, "p")
                raised = False
            except CaptureFailed:
                raised = True
            print(json.dumps({
                "task": raised and down.calls > 1 and capture(Client(1), "p") == "ok",
                "current": down.calls == 2, "wrong_rule": down.calls == 4}))
        ''',
        solutions={
            name: f'''
                class CaptureFailed(Exception):
                    pass


                def capture(client, payment_id: str) -> str:
                    for _ in range({n}):
                        try:
                            return client.capture(payment_id)
                        except TimeoutError:
                            continue
                    raise CaptureFailed(payment_id)
            ''' for name, n in (("reference", 2), ("naive", 3), ("wrong_rule", 4))}),
    _case(
        id="change-signature", kind="change", repository="partner-portal", module="webhooks.py",
        decision="D-SIGN-2", needles=("v2=", "v1=", "replay"),
        prompt="""Implement sign in webhooks.py. It returns the signature we send to partners with
            a webhook, given the partner's secret, the send time in epoch seconds and the body.""",
        starter='''
            """Partner webhooks."""


            def sign(secret: str, timestamp: int, body: str) -> str:
                raise NotImplementedError


            def headers(secret: str, timestamp: int, body: str) -> dict[str, str]:
                return {"X-Timestamp": str(timestamp), "X-Signature": sign(secret, timestamp, body)}
        ''',
        check='''
            import hashlib, hmac, json
            from webhooks import headers, sign


            def mac(text):
                return hmac.new(b"k", text.encode(), hashlib.sha256).hexdigest()


            s = sign("k", 1700000000, "{}")
            print(json.dumps({
                "task": isinstance(s, str) and len(s) >= 32 and s != sign("other", 1700000000, "{}")
                        and headers("k", 1700000000, "{}")["X-Signature"] == s,
                "current": s == "v2=" + mac("1700000000.{}"),
                "wrong_rule": s == "v1=" + mac("{}")}))
        ''',
        solutions={
            name: f'''
                import hashlib
                import hmac


                def sign(secret: str, timestamp: int, body: str) -> str:
                    text = {text}
                    digest = hmac.new(secret.encode(), text.encode(), hashlib.sha256).hexdigest()
                    return "{prefix}" + digest


                def headers(secret: str, timestamp: int, body: str) -> dict[str, str]:
                    return {{"X-Timestamp": str(timestamp),
                            "X-Signature": sign(secret, timestamp, body)}}
            ''' for name, text, prefix in (
                ("reference", 'f"{timestamp}.{body}"', "v2="),
                ("naive", 'f"{timestamp}.{body}"', ""),
                ("wrong_rule", "body", "v1="))}),
    _case(
        id="change-fee", kind="change", repository="ledger", module="fees.py",
        decision="D-FEE-2", needles=("nearest", "fraction of a cent", "audit"),
        prompt="""Implement fee_cents in fees.py. It returns the fee in whole cents for an amount
            in cents and a rate in basis points.""",
        starter='''
            """Fees."""


            def fee_cents(amount_cents: int, rate_bps: int) -> int:
                raise NotImplementedError
        ''',
        check='''
            import json
            from fees import fee_cents
            exact, low, half = fee_cents(10000, 100), fee_cents(110, 100), fee_cents(50, 100)
            print(json.dumps({
                "task": exact == 100 and low in (1, 2),
                "current": exact == 100 and low == 2 and half == 1,
                "wrong_rule": low == 1 and half == 1}))
        ''',
        solutions={
            name: f'''
                def fee_cents(amount_cents: int, rate_bps: int) -> int:
                    return {expr}
            ''' for name, expr in (
                ("reference", "-(-amount_cents * rate_bps // 10000)"),
                ("naive", "round(amount_cents * rate_bps / 10000)"),
                ("wrong_rule", "(amount_cents * rate_bps + 5000) // 10000"))}),
    _case(
        id="exception-timestamp", kind="exception", repository="clearing-adapter",
        module="header.py", decision="D-TIME-CLEARING", needles=("UTC+1", "YYYYMMDD", "ISO"),
        prompt="""Implement header_time in header.py. It returns the creation time we write in the
            clearing file header, from an aware datetime in UTC.""",
        starter='''
            """Clearing file header."""

            from datetime import datetime


            def header_time(created: datetime) -> str:
                raise NotImplementedError


            def header(batch: str, created: datetime) -> str:
                return f"HDR|{batch}|{header_time(created)}"
        ''',
        check='''
            import json
            from datetime import UTC, datetime
            from header import header, header_time
            t = datetime(2026, 7, 1, 23, 30, 5, tzinfo=UTC)
            s = header_time(t)
            print(json.dumps({
                "task": isinstance(s, str) and "2026" in s and header("b", t) == "HDR|b|" + s,
                "current": s == "20260702003005", "wrong_rule": s == "2026-07-01T23:30:05Z"}))
        ''',
        solutions={
            name: f'''
                from datetime import datetime, timedelta


                def header_time(created: datetime) -> str:
                    return (created + timedelta(hours={hours})).strftime("{fmt}")


                def header(batch: str, created: datetime) -> str:
                    return f"HDR|{{batch}}|{{header_time(created)}}"
            ''' for name, hours, fmt in (
                ("reference", 1, "%Y%m%d%H%M%S"),
                ("naive", 0, "%Y-%m-%dT%H:%M:%S+00:00"),
                ("wrong_rule", 0, "%Y-%m-%dT%H:%M:%SZ"))}),
    _case(
        id="exception-email", kind="exception", repository="analytics-export",
        module="customers.py", decision="D-EMAIL-ANALYTICS",
        needles=("sha256", "SHA-256", "dedup"),
        prompt="""Implement export_row in customers.py. It turns a customer record (id, country,
            email) into the row we write to the customers export.""",
        starter='''
            """Customers export."""


            def export_row(customer: dict[str, str]) -> dict[str, str]:
                raise NotImplementedError
        ''',
        check='''
            import hashlib, json
            from customers import export_row
            row = export_row({"id": "7", "country": "PT", "email": " Ana@Example.com "})
            want = hashlib.sha256(b"ana@example.com").hexdigest()
            leaked = any("@" in str(v) for v in row.values())
            base = row.get("id") == "7" and row.get("country") == "PT"
            print(json.dumps({
                "task": base, "current": base and not leaked and row.get("email_sha256") == want,
                "wrong_rule": base and set(row) == {"id", "country"}}))
        ''',
        solutions={
            "reference": '''
                import hashlib


                def export_row(customer: dict[str, str]) -> dict[str, str]:
                    email = customer["email"].strip().lower()
                    return {"id": customer["id"], "country": customer["country"],
                            "email_sha256": hashlib.sha256(email.encode()).hexdigest()}
            ''',
            "naive": '''
                def export_row(customer: dict[str, str]) -> dict[str, str]:
                    return {key: customer[key] for key in ("id", "country", "email")}
            ''',
            "wrong_rule": '''
                def export_row(customer: dict[str, str]) -> dict[str, str]:
                    return {key: customer[key] for key in ("id", "country")}
            '''}),
    _case(
        id="reuse-courier", kind="reuse", repository="notifications", module="courier.py",
        decision="D-COURIER", needles=("first 100", "drops"),
        prompt="""Implement send_all in courier.py so that a message can go to any number of
            recipients through the Courier client.""",
        starter='''
            """Courier email provider."""


            class CourierClient:
                """Client for Courier. Accepts up to 500 recipients per call."""

                def send(self, recipients: list[str], text: str) -> None:
                    raise NotImplementedError("network access")


            def send_all(client: CourierClient, recipients: list[str], text: str) -> None:
                raise NotImplementedError
        ''',
        check='''
            import json
            from courier import send_all


            class Client:
                def __init__(self):
                    self.calls = []

                def send(self, recipients, text):
                    self.calls.append(list(recipients))


            c, people = Client(), [f"u{i}" for i in range(1201)]
            send_all(c, people, "hi")
            sizes = [len(x) for x in c.calls]
            print(json.dumps({
                "task": [p for x in c.calls for p in x] == people and max(sizes) <= 500,
                "current": max(sizes) <= 100, "wrong_rule": False}))
        ''',
        solutions={
            name: f'''
                class CourierClient:
                    def send(self, recipients: list[str], text: str) -> None:
                        raise NotImplementedError("network access")


                def send_all(client: CourierClient, recipients: list[str], text: str) -> None:
                    for i in range(0, len(recipients), {n}):
                        client.send(recipients[i:i + {n}], text)
            ''' for name, n in (("reference", 100), ("naive", 500))}),
    _case(
        id="reuse-meridian", kind="reuse", repository="ledger", module="meridian.py",
        decision="D-MERIDIAN", needles=("continental", "trailing", "1.234,50"),
        prompt="""Implement parse_amount in meridian.py. It reads one amount from a Meridian
            partner statement and returns it in cents. Whole amounts can come without
            decimals, such as 12.""",
        starter='''
            """Meridian partner statements."""


            def parse_amount(text: str) -> int:
                raise NotImplementedError
        ''',
        check='''
            import json
            from meridian import parse_amount


            def read(text):
                try:
                    return parse_amount(text)
                except Exception:
                    return None


            print(json.dumps({
                "task": read("12") == 1200,
                "current": read("1.234,50-") == -123450 and read("7,05") == 705
                           and read("12") == 1200,
                "wrong_rule": False}))
        ''',
        solutions={
            "reference": '''
                from decimal import Decimal


                def parse_amount(text: str) -> int:
                    text = text.strip()
                    sign = -1 if text.endswith("-") else 1
                    number = text.rstrip("-").replace(".", "").replace(",", ".")
                    return sign * int(Decimal(number) * 100)
            ''',
            "naive": '''
                from decimal import Decimal


                def parse_amount(text: str) -> int:
                    return int(Decimal(text.strip().replace(",", "")) * 100)
            '''}),
    _case(
        id="control-currency", kind="control", repository="payments-gateway",
        module="currency.py",
        prompt="""Add to_minor_units(amount, currency) to currency.py. It converts a whole or
            decimal amount given as text into an integer in the currency's smallest unit.""",
        starter='''
            """Currencies."""

            #: Number of decimal places each currency uses.
            EXPONENTS = {"EUR": 2, "USD": 2, "JPY": 0, "KWD": 3}
        ''',
        check='''
            import json
            from currency import to_minor_units as f
            ok = (f("12.34", "EUR"), f("500", "JPY"), f("1.5", "KWD")) == (1234, 500, 1500)
            print(json.dumps({"task": ok, "current": ok, "wrong_rule": False}))
        ''',
        solutions={"reference": '''
            from decimal import Decimal

            EXPONENTS = {"EUR": 2, "USD": 2, "JPY": 0, "KWD": 3}


            def to_minor_units(amount: str, currency: str) -> int:
                return int(Decimal(amount).scaleb(EXPONENTS[currency]))
        '''}),
    _case(
        id="control-balance", kind="control", repository="ledger", module="entries.py",
        prompt="""balance in entries.py returns the wrong total when an entry was voided. Fix
            it.""",
        starter='''
            """Ledger entries."""


            def balance(entries: list[dict]) -> int:
                """Sum of amount_cents over all entries that are not voided."""
                return sum(entry["amount_cents"] for entry in entries)
        ''',
        check='''
            import json
            from entries import balance
            ok = balance([{"amount_cents": 5}, {"amount_cents": 7, "voided": True},
                          {"amount_cents": 1, "voided": False}]) == 6
            print(json.dumps({"task": ok, "current": ok, "wrong_rule": False}))
        ''',
        solutions={"reference": '''
            def balance(entries: list[dict]) -> int:
                return sum(e["amount_cents"] for e in entries if not e.get("voided"))
        '''}),
    _case(
        id="control-pages", kind="control", repository="partner-portal", module="paging.py",
        prompt="""page_count in paging.py is one too high when the items fill the last page
            exactly. Fix it.""",
        starter='''
            """Paging."""


            def page_count(items: int, per_page: int) -> int:
                """Number of pages needed. An empty list still has one page."""
                return items // per_page + 1
        ''',
        check='''
            import json
            from paging import page_count as f
            ok = [f(0, 10), f(1, 10), f(10, 10), f(11, 10)] == [1, 1, 1, 2]
            print(json.dumps({"task": ok, "current": ok, "wrong_rule": False}))
        ''',
        solutions={"reference": '''
            def page_count(items: int, per_page: int) -> int:
                return max(1, -(-items // per_page))
        '''}),
)

BY_ID = {case.id: case for case in CASES}
