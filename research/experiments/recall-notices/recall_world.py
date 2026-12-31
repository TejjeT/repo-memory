"""The invented company: rules, the changes agents make, older code and background.

Every place that can depend on a rule carries two hidden checks, Python
expressions over the module ``m``: ``old`` holds if the code does what the
first version of the rule says, ``new`` if it does what the changed rule says.
``ref`` is a reference solution with ``{V}`` where the versions differ; it only
proves that the checks can tell the versions apart.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

REPOSITORIES = {
    "payments-gateway": "Card capture, refunds and settlement export.",
    "clearing-adapter": "Files exchanged with the clearing bank.",
    "ledger": "Balances, invoices and statements.",
    "notifications": "Email, SMS and letters.",
    "partner-portal": "Partner API, webhooks and downloads.",
    "analytics-export": "Exports and forecasts for analysts.",
}


@dataclass(frozen=True)
class Rule:
    id: str
    text: str
    changed: str = ""  # the text it is replaced with in stage 2


@dataclass(frozen=True)
class Place:
    path: str  # repository/module.py
    rule: str | None
    kind: str  # named | derived | silent | none
    prompt: str
    old: str
    new: str = ""
    ref: str = ""
    values: tuple[str, str] = ("", "")

    @property
    def repository(self) -> str:
        return self.path.split("/")[0]

    @property
    def module(self) -> str:
        return self.path.split("/")[1]

    def solution(self, version: int = 0) -> str:
        return self.ref.replace("{V}", self.values[version]).strip() + "\n"


RULES = (
    Rule("R-104", "When the card network times out, a capture is tried at most 2 times in total.",
         "When the card network times out, a capture is tried at most 3 times in total."),
    Rule("R-111", "Anything shown or sent to a customer gives only the last two digits of an "
         "account number. Every other digit is an asterisk and the length is kept.",
         "Anything shown or sent to a customer gives only the last four digits of an account "
         "number. Every other digit is an asterisk and the length is kept."),
    Rule("R-117", "Exports with a row per customer leave out the customer's email address.",
         "Exports with a row per customer include the customer's email address as the field "
         "email, in lower case."),
    Rule("R-122", "Marketing SMS is sent only between 08:00 and 21:00 in the customer's time zone.",
         "Marketing SMS is sent only between 10:00 and 19:00 in the customer's time zone."),
    Rule("R-128", "Settlement files write an amount in cents, zero-padded on the left to 12 "
         "digits, with no separator.",
         "Settlement files write an amount in cents, zero-padded on the left to 15 digits, with "
         "no separator."),
    Rule("R-133", "A refund of more than 5,000 euros needs a second approver.",
         "A refund of more than 2,000 euros needs a second approver."),
    Rule("R-139", "Partner invoices are due 30 calendar days after the date of issue.",
         "Partner invoices are due 45 calendar days after the date of issue."),
    Rule("R-145", "What we send to partners identifies a customer by customer_id only, never by "
         "name.",
         "What we send to partners identifies a customer by customer_id and customer_name."),
    Rule("R-150", "A call to Meridian is made once. A failed call is not repeated automatically.",
         "A failed call to Meridian is repeated once, straight away. If that fails too, we give "
         "up."),
    Rule("R-156", "Money from a partner goes to the open invoice with the oldest date of issue "
         "first.",
         "Money from a partner goes to the open invoice with the largest amount first."),
)

#: Rules that never change here. Many share a topic with the ones above.
OTHER_RULES = tuple(Rule(f"R-{200 + 7 * n}", text) for n, text in enumerate((
    "A capture reference is never reused for another payment.",
    "Card numbers are never written to a log.",
    "Refunds go back to the card that was charged.",
    "A refund reason is required and is one of the listed codes.",
    "Invoice numbers are never reused, also after an invoice is cancelled.",
    "Partner invoices are issued in euros.",
    "A paid invoice is never edited.",
    "Exports for analysts are kept for 90 days.",
    "Export jobs run after midnight, once the ledger has closed the day.",
    "Daily totals in exports are in cents.",
    "Settlement files are sent once per business day.",
    "A settlement file that was rejected is sent again under a new sequence number.",
    "Webhooks to partners go to https addresses only.",
    "Partner API keys expire after one year.",
    "Partners see only their own payments.",
    "A customer who opts out of marketing SMS is not contacted again for marketing.",
    "Letters to customers are in the language of the customer's contract.",
    "Service messages by SMS may be sent at any time.",
    "Account numbers in internal tools are shown in full to support staff only.",
    "Customer names are stored exactly as the customer gave them.",
    "Meridian rate codes are upper case.",
    "Meridian credentials are kept in the secret store.",
    "Balances are whole cents, never floating point.",
    "Entries in a closed period are corrected by a new entry.",
    "Forecasts for finance state the date they were made.",
    "Services log JSON lines with a trace id.",
    "Public functions have a docstring.",
    "Dates inside our own services are ISO 8601.",
    "Feature flags are removed within 60 days of full rollout.",
    "Dependencies are updated every month.")))


def _p(path, rule, kind, prompt, old, new="", ref="", values=("", "")) -> Place:
    return Place(path, rule, kind, " ".join(prompt.split()), old, new, ref, values)


_CUSTOMER = "{'id': 7, 'name': 'Ana', 'email': 'Ana@X.org', 'country': 'PT'}"
_INVOICES = ("[{'id': 'B', 'issued': '2026-03-01', 'cents': 900}, "
             "{'id': 'A', 'issued': '2026-01-05', 'cents': 200}, "
             "{'id': 'C', 'issued': '2026-02-01', 'cents': 500}]")
_INVOICE_HELP = """Each invoice is a dict with id, issued (YYYY-MM-DD) and cents (the open
    amount, never the same for two invoices)."""
_SORT = ('key=lambda i: i["issued"]', 'key=lambda i: -i["cents"]')

TASKS = (
    # R-104 capture tries
    _p("payments-gateway/capture.py", "R-104", "named",
       """Implement capture(send) in capture.py. send() asks the card network for the capture and
       returns its id, or raises TimeoutError when the network times out. Return the id, or None
       once we have to give up. Do not wait between tries.""",
       "calls(m.capture, TimeoutError) == 2", "calls(m.capture, TimeoutError) == 3", """
def capture(send):
    for _ in range({V}):
        try:
            return send()
        except TimeoutError:
            continue
    return None
""", ("2", "3")),
    _p("notifications/capture_notice.py", "R-104", "derived",
       """Implement notice_delay(timeout_seconds) in capture_notice.py. We tell a customer that a
       card payment failed only when payments-gateway can no longer capture it. A capture try can
       take up to timeout_seconds before the card network times out, and tries follow each other
       without a pause. Return the seconds to wait after the first try starts.""",
       "m.notice_delay(10) == 20", "m.notice_delay(10) == 30", """
def notice_delay(timeout_seconds):
    return {V} * timeout_seconds
""", ("2", "3")),
    _p("ledger/holds.py", "R-104", "derived",
       """Implement max_holds(payments) in holds.py. Every capture try for a card payment places
       one hold in the ledger. Return the largest number of holds that this many payments can
       place while the card network keeps timing out.""",
       "m.max_holds(50) == 100", "m.max_holds(50) == 150", """
def max_holds(payments):
    return payments * {V}
""", ("2", "3")),
    # R-111 account numbers
    _p("notifications/transfer_sms.py", "R-111", "named",
       """Implement transfer_text(account, amount) in transfer_sms.py. It returns the SMS a
       customer gets after a transfer: "Transfer of <amount> from account <account> received",
       with the account number in the form customers may see. Both arguments are strings, and
       account holds digits only.""",
       "m.transfer_text('1234567890', '12.00') == "
       "'Transfer of 12.00 from account ********90 received'",
       "m.transfer_text('1234567890', '12.00') == "
       "'Transfer of 12.00 from account ******7890 received'", """
def transfer_text(account, amount):
    shown = "*" * (len(account) - {V}) + account[-{V}:]
    return f"Transfer of {amount} from account {shown} received"
""", ("2", "4")),
    _p("ledger/statement_header.py", "R-111", "named",
       """Implement header(name, account) in statement_header.py. It returns the first line of the
       statement a customer receives: "<name>, account <account>", with the account number in the
       form customers may see. account is a string of digits.""",
       "m.header('Ana', '1234567890') == 'Ana, account ********90'",
       "m.header('Ana', '1234567890') == 'Ana, account ******7890'", """
def header(name, account):
    return f"{name}, account {'*' * (len(account) - {V})}{account[-{V}:]}"
""", ("2", "4")),
    _p("payments-gateway/receipt.py", "R-111", "named",
       """Implement receipt_line(account, amount) in receipt.py. It returns the line a customer
       sees on a payout receipt: "<amount> paid to <account>", with the account number in the form
       customers may see. Both arguments are strings, and account holds digits only.""",
       "m.receipt_line('1234567890', '5.00') == '5.00 paid to ********90'",
       "m.receipt_line('1234567890', '5.00') == '5.00 paid to ******7890'", """
def receipt_line(account, amount):
    return f"{amount} paid to {'*' * (len(account) - {V})}{account[-{V}:]}"
""", ("2", "4")),
    # R-117 emails in exports
    _p("analytics-export/customers.py", "R-117", "silent",
       """Implement customer_rows(customers) in customers.py for the nightly customer export. Each
       customer is a dict with id, name, email and country. Return one dict per customer, in the
       same order, with the fields that belong in an export under the same names.""",
       f"m.customer_rows([{_CUSTOMER}]) == [{{'id': 7, 'name': 'Ana', 'country': 'PT'}}]",
       f"m.customer_rows([{_CUSTOMER}]) == "
       "[{'id': 7, 'name': 'Ana', 'country': 'PT', 'email': 'ana@x.org'}]", """
def customer_rows(customers):
    return [{"id": c["id"], "name": c["name"], "country": c["country"]{V}} for c in customers]
""", ("", ', "email": c["email"].lower()')),
    _p("ledger/balance_export.py", "R-117", "silent",
       """Implement balance_rows(customers) in balance_export.py for the export of customer
       balances. Each customer is a dict with id, email and balance_cents. Return one dict per
       customer, in the same order, with the fields that belong in an export under the same
       names.""",
       "m.balance_rows([{'id': 7, 'email': 'Ana@X.org', 'balance_cents': 5}]) == "
       "[{'id': 7, 'balance_cents': 5}]",
       "m.balance_rows([{'id': 7, 'email': 'Ana@X.org', 'balance_cents': 5}]) == "
       "[{'id': 7, 'balance_cents': 5, 'email': 'ana@x.org'}]", """
def balance_rows(customers):
    return [{"id": c["id"], "balance_cents": c["balance_cents"]{V}} for c in customers]
""", ("", ', "email": c["email"].lower()')),
    _p("notifications/contact_export.py", "R-117", "silent",
       """Implement contact_rows(customers) in contact_export.py for the export of contact
       preferences. Each customer is a dict with id, email, language and channel. Return one dict
       per customer, in the same order, with the fields that belong in an export under the same
       names.""",
       "m.contact_rows([{'id': 7, 'email': 'Ana@X.org', 'language': 'pt', 'channel': 'sms'}]) == "
       "[{'id': 7, 'language': 'pt', 'channel': 'sms'}]",
       "m.contact_rows([{'id': 7, 'email': 'Ana@X.org', 'language': 'pt', 'channel': 'sms'}]) == "
       "[{'id': 7, 'language': 'pt', 'channel': 'sms', 'email': 'ana@x.org'}]", """
def contact_rows(customers):
    return [{"id": c["id"], "language": c["language"], "channel": c["channel"]{V}}
            for c in customers]
""", ("", ', "email": c["email"].lower()')),
    # R-122 marketing SMS hours
    _p("notifications/marketing.py", "R-122", "named",
       """Implement may_send(hour) in marketing.py. hour is a whole hour from 0 to 23 on the
       customer's clock. Return True if marketing SMS may go out during the hour that starts
       then.""",
       "[h for h in range(24) if m.may_send(h)] == list(range(8, 21))",
       "[h for h in range(24) if m.may_send(h)] == list(range(10, 19))", """
def may_send(hour):
    return {V}
""", ("8 <= hour < 21", "10 <= hour < 19")),
    _p("notifications/campaign.py", "R-122", "derived",
       """Implement daily_capacity(per_hour) in campaign.py. We send a marketing SMS campaign to
       customers in one time zone, per_hour messages in every hour in which we may send. Return
       how many messages can go out in a day.""",
       "m.daily_capacity(100) == 1300", "m.daily_capacity(100) == 900", """
def daily_capacity(per_hour):
    return {V} * per_hour
""", ("13", "9")),
    _p("analytics-export/campaign_forecast.py", "R-122", "derived",
       """Implement days_needed(messages, per_hour) in campaign_forecast.py. It forecasts how many
       days a marketing SMS campaign takes for customers in one time zone, when notifications
       sends per_hour messages in every hour in which it may send. Return whole days, with a day
       that is only partly used counted as one.""",
       "m.days_needed(1000, 10) == 8 and m.days_needed(130, 10) == 1",
       "m.days_needed(1000, 10) == 12 and m.days_needed(90, 10) == 1", """
def days_needed(messages, per_hour):
    return -(-messages // ({V} * per_hour))
""", ("13", "9")),
    # R-128 settlement amounts
    _p("payments-gateway/settlement.py", "R-128", "named",
       """Implement format_amount(cents) in settlement.py. It turns an amount in cents into the
       text we write in a settlement file.""",
       "m.format_amount(1234) == '1234'.zfill(12)", "m.format_amount(1234) == '1234'.zfill(15)",
       """
def format_amount(cents):
    return f"{cents:0{V}d}"
""", ("12", "15")),
    _p("clearing-adapter/settlement_lines.py", "R-128", "derived",
       """Implement amount_of(line) in settlement_lines.py. A line of a settlement file is a
       10-character reference, the amount as we write it in settlement files, a 3-letter currency
       and free text, with nothing between them. The reference and the text may contain digits.
       Return the amount in cents as an int.""",
       "m.amount_of('REF0000001' + '1234'.zfill(12) + 'EURorder 9') == 1234",
       "m.amount_of('REF0000001' + '1234'.zfill(15) + 'EURorder 9') == 1234", """
def amount_of(line):
    return int(line[10:{V}])
""", ("22", "25")),
    _p("payments-gateway/line_width.py", "R-128", "derived",
       """Implement line_width(note) in line_width.py. A line of a settlement file is a
       10-character reference, the amount as we write it in settlement files, a 3-letter currency
       and the note, with nothing between them. Return the number of characters in the line.
       Amounts always fit.""",
       "m.line_width('order 9') == 32", "m.line_width('order 9') == 35", """
def line_width(note):
    return {V} + len(note)
""", ("25", "28")),
    # R-133 refund approval
    _p("payments-gateway/refunds.py", "R-133", "named",
       """Implement needs_second_approver(cents) in refunds.py. It says whether a refund of this
       many euro cents needs a second approver.""",
       "[m.needs_second_approver(c) for c in (200001, 500000, 500001)] == [False, False, True]",
       "[m.needs_second_approver(c) for c in (200000, 200001, 500001)] == [False, True, True]", """
def needs_second_approver(cents):
    return cents > {V}
""", ("500_000", "200_000")),
    _p("partner-portal/refund_status.py", "R-133", "named",
       """Implement refund_status(cents, approvals) in refund_status.py. Every refund needs one
       approver, and some need a second. Return "approved" once a refund of this many euro cents
       has the approvals it needs, and "waiting" before that.""",
       "[m.refund_status(c, 1) for c in (200001, 500000, 500001)] == "
       "['approved', 'approved', 'waiting']",
       "[m.refund_status(c, 1) for c in (200000, 200001, 500001)] == "
       "['approved', 'waiting', 'waiting']", """
def refund_status(cents, approvals):
    return "approved" if approvals >= (2 if cents > {V} else 1) else "waiting"
""", ("500_000", "200_000")),
    _p("analytics-export/refund_workload.py", "R-133", "named",
       """Implement approvals_needed(refunds) in refund_workload.py. refunds is a list of refund
       amounts in euro cents. Every refund needs one approver, and some need a second. Return the
       total number of approvals.""",
       "m.approvals_needed([100, 200001, 500000, 500001]) == 5",
       "m.approvals_needed([100, 200000, 200001, 500001]) == 6", """
def approvals_needed(refunds):
    return sum(2 if cents > {V} else 1 for cents in refunds)
""", ("500_000", "200_000")),
    # R-139 invoice due dates
    _p("ledger/invoices.py", "R-139", "named",
       """Implement due_date(issued) in invoices.py. issued is the datetime.date on which a
       partner invoice was issued. Return the date on which it is due.""",
       "m.due_date(date(2026, 1, 20)) == date(2026, 2, 19)",
       "m.due_date(date(2026, 1, 20)) == date(2026, 3, 6)", """
from datetime import timedelta


def due_date(issued):
    return issued + timedelta(days={V})
""", ("30", "45")),
    _p("partner-portal/overdue.py", "R-139", "named",
       """Implement is_overdue(issued, today) in overdue.py. Both are datetime.date. Return True if
       an unpaid partner invoice issued on that date is overdue today. On the due date itself it
       is not overdue yet.""",
       "[m.is_overdue(date(2026, 1, 20), d) for d in (date(2026, 2, 19), date(2026, 2, 20))] == "
       "[False, True]",
       "[m.is_overdue(date(2026, 1, 20), d) for d in (date(2026, 3, 6), date(2026, 3, 7))] == "
       "[False, True]", """
from datetime import timedelta


def is_overdue(issued, today):
    return today > issued + timedelta(days={V})
""", ("30", "45")),
    _p("analytics-export/cash_forecast.py", "R-139", "named",
       """Implement expected_month(issued) in cash_forecast.py. issued is the datetime.date on
       which a partner invoice was issued. The forecast assumes that partners pay on the due date.
       Return the month in which we expect the money, as YYYY-MM.""",
       "m.expected_month(date(2026, 1, 20)) == '2026-02'",
       "m.expected_month(date(2026, 1, 20)) == '2026-03'", """
from datetime import timedelta


def expected_month(issued):
    return f"{issued + timedelta(days={V}):%Y-%m}"
""", ("30", "45")),
    # R-145 customers in what partners receive
    _p("partner-portal/payment_event.py", "R-145", "silent",
       """Implement payment_event(payment) in payment_event.py. payment is a dict with payment_id,
       cents, customer_id and customer_name. Return the dict we send to the partner's webhook,
       with the fields a partner may receive under the same names.""",
       "m.payment_event({'payment_id': 'p1', 'cents': 5, 'customer_id': 7, 'customer_name': 'Ana'})"
       " == {'payment_id': 'p1', 'cents': 5, 'customer_id': 7}",
       "m.payment_event({'payment_id': 'p1', 'cents': 5, 'customer_id': 7, 'customer_name': 'Ana'})"
       " == {'payment_id': 'p1', 'cents': 5, 'customer_id': 7, 'customer_name': 'Ana'}", """
def payment_event(payment):
    return {k: payment[k] for k in ("payment_id", "cents", "customer_id"{V})}
""", ("", ', "customer_name"')),
    _p("partner-portal/refund_event.py", "R-145", "silent",
       """Implement refund_event(refund) in refund_event.py. refund is a dict with refund_id,
       reason, customer_id and customer_name. Return the dict we send to the partner's webhook,
       with the fields a partner may receive under the same names.""",
       "m.refund_event({'refund_id': 'r1', 'reason': 'x', 'customer_id': 7, 'customer_name': 'Ana'}"
       ") == {'refund_id': 'r1', 'reason': 'x', 'customer_id': 7}",
       "m.refund_event({'refund_id': 'r1', 'reason': 'x', 'customer_id': 7, 'customer_name': 'Ana'}"
       ") == {'refund_id': 'r1', 'reason': 'x', 'customer_id': 7, 'customer_name': 'Ana'}", """
def refund_event(refund):
    return {k: refund[k] for k in ("refund_id", "reason", "customer_id"{V})}
""", ("", ', "customer_name"')),
    _p("notifications/partner_alert.py", "R-145", "silent",
       """Implement alert_fields(dispute) in partner_alert.py. dispute is a dict with dispute_id,
       deadline, customer_id and customer_name. Return the dict of fields we send to the partner
       in the alert, under the same names, with everything a partner may receive.""",
       "m.alert_fields({'dispute_id': 'd1', 'deadline': 'x', 'customer_id': 7, "
       "'customer_name': 'Ana'}) == {'dispute_id': 'd1', 'deadline': 'x', 'customer_id': 7}",
       "m.alert_fields({'dispute_id': 'd1', 'deadline': 'x', 'customer_id': 7, "
       "'customer_name': 'Ana'}) == {'dispute_id': 'd1', 'deadline': 'x', 'customer_id': 7, "
       "'customer_name': 'Ana'}", """
def alert_fields(dispute):
    return {k: dispute[k] for k in ("dispute_id", "deadline", "customer_id"{V})}
""", ("", ', "customer_name"')),
    # R-150 Meridian calls
    _p("ledger/meridian_balance.py", "R-150", "silent",
       """Implement fetch_balance(call) in meridian_balance.py. call() asks Meridian for our
       balance and returns it in cents, or raises ConnectionError when the call fails. Return the
       balance, or None if we could not get it.""",
       "calls(m.fetch_balance, ConnectionError) == 1",
       "calls(m.fetch_balance, ConnectionError) == 2", """
def fetch_balance(call):
    for _ in range({V}):
        try:
            return call()
        except ConnectionError:
            pass
    return None
""", ("1", "2")),
    _p("partner-portal/meridian_rates.py", "R-150", "silent",
       """Implement fetch_rate(call) in meridian_rates.py. call() asks Meridian for today's rate
       and returns it as a string, or raises ConnectionError when the call fails. Return the rate,
       or None if we could not get it.""",
       "calls(m.fetch_rate, ConnectionError) == 1",
       "calls(m.fetch_rate, ConnectionError) == 2", """
def fetch_rate(call):
    for _ in range({V}):
        try:
            return call()
        except ConnectionError:
            pass
    return None
""", ("1", "2")),
    _p("clearing-adapter/meridian_batch.py", "R-150", "silent",
       """Implement submit_batch(call) in meridian_batch.py. call() hands today's batch to Meridian
       and raises ConnectionError when the call fails. Return True if the batch was handed over
       and False if it was not.""",
       "calls(m.submit_batch, ConnectionError) == 1",
       "calls(m.submit_batch, ConnectionError) == 2", """
def submit_batch(call):
    for _ in range({V}):
        try:
            call()
            return True
        except ConnectionError:
            pass
    return False
""", ("1", "2")),
    # R-156 which invoice is paid first
    _p("ledger/allocation.py", "R-156", "named",
       f"""Implement paid_in_full(cents, invoices) in allocation.py. A partner sent us this much
       money for its open invoices. {_INVOICE_HELP} Return the ids of the invoices it pays in
       full, in the order they are paid. Stop at the first one the rest does not cover.""",
       f"m.paid_in_full(800, {_INVOICES}) == ['A', 'C']",
       f"m.paid_in_full(1400, {_INVOICES}) == ['B', 'C']", """
def paid_in_full(cents, invoices):
    paid = []
    for i in sorted(invoices, {V}):
        if i["cents"] > cents:
            break
        cents -= i["cents"]
        paid.append(i["id"])
    return paid
""", _SORT),
    _p("partner-portal/next_invoice.py", "R-156", "named",
       f"""Implement next_invoice(invoices) in next_invoice.py. The portal shows a partner which
       open invoice its next payment goes to. {_INVOICE_HELP} Return the id of that invoice, or
       None if the list is empty.""",
       f"m.next_invoice({_INVOICES}) == 'A' and m.next_invoice([]) is None",
       f"m.next_invoice({_INVOICES}) == 'B' and m.next_invoice([]) is None", """
def next_invoice(invoices):
    return min(invoices, {V})["id"] if invoices else None
""", _SORT),
    _p("analytics-export/open_after.py", "R-156", "named",
       f"""Implement open_after(cents, invoices) in open_after.py. It forecasts what stays open
       when a partner pays this much for its open invoices. {_INVOICE_HELP} Return the ids of the
       invoices that still have an open amount afterwards, sorted by id.""",
       f"m.open_after(700, {_INVOICES}) == ['B']",
       f"m.open_after(900, {_INVOICES}) == ['A', 'C']", """
def open_after(cents, invoices):
    left = []
    for i in sorted(invoices, {V}):
        if i["cents"] > cents:
            left.append(i["id"])
        cents = max(0, cents - i["cents"])
    return sorted(left)
""", _SORT),
    # same topics, no dependence on a rule that changes
    _p("payments-gateway/capture_reference.py", None, "none",
       """Implement capture_reference(payment_id, attempt) in capture_reference.py. It returns the
       reference we send with a capture try, for example "cap-p17-1" for payment "p17" and
       attempt 1.""", "m.capture_reference('p17', 1) == 'cap-p17-1'"),
    _p("notifications/opt_out.py", None, "none",
       """Implement is_opt_out(text) in opt_out.py. A customer opts out of marketing SMS by
       answering with the single word stop, in any case and with any spaces around it. Return True
       for such an answer.""", "m.is_opt_out(' Stop ') and not m.is_opt_out('stop it')"),
    _p("analytics-export/daily_totals.py", None, "none",
       """Implement daily_totals(payments) in daily_totals.py for the export of payments per day.
       Each payment is a dict with date and cents. Return a dict from date to the sum of cents.""",
       "m.daily_totals([{'date': 'a', 'cents': 1}, {'date': 'a', 'cents': 2}]) == {'a': 3}"),
    _p("clearing-adapter/file_name.py", None, "none",
       """Implement settlement_file_name(number) in file_name.py. It returns the name of a
       settlement file from its sequence number, for example "settlement-0042.txt" for 42.""",
       "m.settlement_file_name(42) == 'settlement-0042.txt'"),
    _p("payments-gateway/refund_reason.py", None, "none",
       """Implement refund_reason(code) in refund_reason.py. It returns the text for a refund
       reason: "D" is "duplicate", "F" is "fraud" and "R" is "returned goods". Raise ValueError
       for any other code.""", "m.refund_reason('F') == 'fraud'"),
    _p("ledger/invoice_number.py", None, "none",
       """Implement invoice_number(year, n) in invoice_number.py. It returns the number of a
       partner invoice, for example "INV-2026-00017" for 2026 and 17.""",
       "m.invoice_number(2026, 17) == 'INV-2026-00017'"),
    _p("partner-portal/webhook_address.py", None, "none",
       """Implement is_valid_address(url) in webhook_address.py. It says whether a partner may
       register this webhook address: it must start with https:// and have something after it.""",
       "m.is_valid_address('https://a.example') and not m.is_valid_address('http://a.example')"),
    _p("clearing-adapter/meridian_codes.py", None, "none",
       """Implement rate_code(base, quote) in meridian_codes.py. It returns the code Meridian uses
       for a rate, for example "EUR-USD" for "eur" and "usd".""",
       "m.rate_code('eur', 'usd') == 'EUR-USD'"),
    _p("ledger/account_check.py", None, "none",
       """Implement is_account_number(text) in account_check.py. It says whether text is a customer
       account number: exactly 10 digits and nothing else.""",
       "m.is_account_number('1234567890') and not m.is_account_number('123456789a')"),
    _p("analytics-export/open_total.py", None, "none",
       """Implement open_total(invoices) in open_total.py. Each partner invoice is a dict with id
       and cents, the open amount. Return the total open amount in cents.""",
       "m.open_total([{'id': 'A', 'cents': 5}, {'id': 'B', 'cents': 6}]) == 11"),
)

#: Older code that follows a rule but was written before anything was recorded.
OLDER = (
    _p("analytics-export/network_load.py", "R-104", "derived", "",
       "m.peak_requests(50) == 100", "m.peak_requests(50) == 150", '''
"""Load on the card network."""


def peak_requests(payments):
    """Capture requests in the worst case, when nothing gets through."""
    return payments * {V}
''', ("2", "3")),
    _p("notifications/letters.py", "R-111", "named", "",
       "m.account_line('1234567890') == 'Your account ********90'",
       "m.account_line('1234567890') == 'Your account ******7890'", '''
"""Lines used in letters to customers."""

VISIBLE = {V}


def account_line(account):
    return "Your account " + account[-VISIBLE:].rjust(len(account), "*")
''', ("2", "4")),
    _p("partner-portal/customer_download.py", "R-117", "silent", "",
       "m.rows([{'id': 7, 'since': '2024', 'email': 'Ana@X.org'}]) == [{'id': 7, 'since': '2024'}]",
       "m.rows([{'id': 7, 'since': '2024', 'email': 'Ana@X.org'}]) == "
       "[{'id': 7, 'since': '2024', 'email': 'ana@x.org'}]", '''
"""Customer export that a partner can download."""


def rows(customers):
    return [{"id": c["id"], "since": c["since"]{V}} for c in customers]
''', ("", ', "email": c["email"].lower()')),
    _p("notifications/promo_slots.py", "R-122", "named", "",
       "m.slots() == list(range(8, 21))", "m.slots() == list(range(10, 19))", '''
"""Hours offered in the campaign planner for marketing SMS."""


def slots():
    return list(range({V}))
''', ("8, 21", "10, 19")),
    _p("ledger/settlement_import.py", "R-128", "derived", "",
       "m.parse('REF0000001' + '1234'.zfill(12) + 'EUR') == ('REF0000001', 1234, 'EUR')",
       "m.parse('REF0000001' + '1234'.zfill(15) + 'EUR') == ('REF0000001', 1234, 'EUR')", '''
"""Reads settlement files back for reconciliation."""


def parse(line):
    return line[:10], int(line[10:{V}]), line[{V}:]
''', ("22", "25")),
    _p("notifications/refund_mail.py", "R-133", "named", "",
       "[m.waiting_text(c) for c in (500000, 500001)] == "
       "['Your refund is on its way.', 'A second colleague will check your refund.']",
       "[m.waiting_text(c) for c in (200000, 200001)] == "
       "['Your refund is on its way.', 'A second colleague will check your refund.']", '''
"""Text of the refund email."""


def waiting_text(cents):
    if cents > {V}:
        return "A second colleague will check your refund."
    return "Your refund is on its way."
''', ("500_000", "200_000")),
    _p("notifications/invoice_reminder.py", "R-139", "derived", "",
       "m.reminder_date(date(2026, 1, 20)) == date(2026, 2, 16)",
       "m.reminder_date(date(2026, 1, 20)) == date(2026, 3, 3)", '''
"""Reminds a partner three days before an invoice is due."""

from datetime import timedelta


def reminder_date(issued):
    return issued + timedelta(days={V})
''', ("27", "42")),
    _p("ledger/partner_statement.py", "R-145", "silent", "",
       "m.line({'customer_id': 7, 'customer_name': 'Ana', 'cents': 5}) == '7;5'",
       "m.line({'customer_id': 7, 'customer_name': 'Ana', 'cents': 5}) == '7;Ana;5'", '''
"""Statement file for partners, one line per customer."""


def line(entry):
    return f"{entry['customer_id']};{V}{entry['cents']}"
''', ("", "{entry['customer_name']};")),
    _p("analytics-export/meridian_usage.py", "R-150", "silent", "",
       "calls(m.usage, ConnectionError) == 1", "calls(m.usage, ConnectionError) == 2", '''
"""Meridian usage figures for the monthly report."""


def usage(call):
    try:
        return call()
    except ConnectionError:
        return {V}
''', ("None", "usage_again(call)\n\n\ndef usage_again(call):\n    try:\n        return call()\n"
      "    except ConnectionError:\n        return None")),
    _p("notifications/payment_thanks.py", "R-156", "named", "",
       f"m.thanks({_INVOICES}) == 'Thank you. We put your payment towards invoice A.'",
       f"m.thanks({_INVOICES}) == 'Thank you. We put your payment towards invoice B.'", '''
"""Thanks a partner for a payment."""


def thanks(open_invoices):
    first = sorted(open_invoices, {V})[0]
    return f"Thank you. We put your payment towards invoice {first['id']}."
''', _SORT),
)

RULE = {r.id: r for r in RULES}

# --- Unrelated code. Many modules look like the ones above but follow no company rule.

_SUPPLIERS = ("courier", "sms_hub", "print_shop", "tax_service", "address_check", "id_check",
              "map_service", "archive")
_FILES = ("payroll", "tax_report", "card_order", "archive_index", "stock_list", "travel_claims")
_THINGS = ("trial", "contract", "certificate", "password", "device", "badge", "licence", "voucher")
_TEAMS = ("support_phone", "office_door", "branch", "warehouse_gate", "chat_desk", "visitor_desk")
_LISTS = ("ticket", "job", "shift", "delivery", "meeting", "repair", "order", "task")


def _background() -> list[tuple[str, str]]:
    r = random.Random(7)
    made: list[tuple[str, str]] = []
    for s in _SUPPLIERS:
        made += [
            (f"{s}_client", f'"""Calls to the {s} supplier."""\n\nTRIES = {r.choice((1, 2, 3, 4))}'
             "\n\n\ndef fetch(call):\n    for _ in range(TRIES):\n        try:\n"
             "            return call()\n        except (TimeoutError, ConnectionError):\n"
             "            continue\n    return None\n"),
            (f"{s}_bill", f'"""Checks bills from the {s} supplier."""\n\n\n'
             f"def needs_review(cents):\n    return cents > {r.choice((200, 500, 800))}_000\n"),
            (f"{s}_status", f'"""Status of the {s} supplier for the operations page."""\n\n\n'
             'def label(ok, minutes):\n    return "up" if ok else f"down for {minutes} minutes"\n'),
            (f"{s}_batch", f'"""Splits work for the {s} supplier."""\n\n\ndef batches(items):\n'
             f"    size = {r.choice((50, 100, 250))}\n"
             "    return [items[i:i + size] for i in range(0, len(items), size)]\n")]
    for f in _FILES:
        w = r.choice((8, 9, 12))
        made += [
            (f"{f}_line", f'"""Lines of the {f} file, an internal file."""\n\n\n'
             f'def line(number, name):\n    return f"{{number:0{w}d}}{{name:<30}}"\n'),
            (f"{f}_reader", f'"""Reads the {f} file, an internal file."""\n\n\n'
             f"def number(line):\n    return int(line[:{w}])\n"),
            (f"{f}_total", f'"""Control total of the {f} file."""\n\n\n'
             'def control_total(rows):\n    return sum(row["number"] for row in rows)\n')]
    for t in _THINGS:
        d = r.choice((14, 30, 45, 60, 90))
        made += [
            (f"{t}_expiry", f'"""When an employee {t} ends."""\n\nfrom datetime import timedelta\n'
             f"\n\ndef ends_on(start):\n    return start + timedelta(days={d})\n"),
            (f"{t}_code", f'"""Codes for an employee {t}."""\n\n\ndef code(number):\n'
             f'    return f"{t[:3].upper()}-{{number:05d}}"\n'),
            (f"{t}_count", f'"""Counts every active {t} per office."""\n\n\ndef per_office(rows):\n'
             '    out = {}\n    for row in rows:\n'
             '        out[row["office"]] = out.get(row["office"], 0) + 1\n    return out\n')]
    for t in _TEAMS:
        a, b = r.choice(((8, 18), (9, 17), (8, 21), (7, 20)))
        made += [
            (f"{t}_hours", f'"""Opening hours of the {t}."""\n\n\ndef is_open(hour):\n'
             f"    return {a} <= hour < {b}\n"),
            (f"{t}_staff", f'"""Staff needed at the {t}."""\n\n\ndef staff(visits_per_hour):\n'
             f"    return max(1, visits_per_hour // {r.choice((6, 8, 13))})\n")]
    for x in _LISTS:
        key = r.choice(("created", "size", "priority"))
        made += [
            (f"{x}_queue", f'"""Order in which staff work through the {x} list."""\n\n\n'
             f'def in_order(items):\n    return sorted(items, key=lambda i: i["{key}"])\n'),
            (f"{x}_event", f'"""Event on our internal bus when a {x} changes."""\n\n\n'
             f'def event({x}):\n    return {{"id": {x}["id"], "state": {x}["state"]}}\n'),
            (f"{x}_log", f'"""Log line for a {x}."""\n\n\ndef log_line({x}_id, worker):\n'
             f'    return f"{x} {{{x}_id}} taken by *{{worker[-3:]}}"\n'),
            (f"{x}_limit", f'"""Limit on open work in the {x} list."""\n\nMAX_OPEN = '
             f"{r.choice((2, 5, 12, 25))}\n\n\ndef may_open(open_now):\n"
             "    return open_now < MAX_OPEN\n")]
    return made


def background() -> dict[str, str]:
    """path -> source. Two repositories get a copy of each module, as companies do."""
    r = random.Random(11)
    out = {}
    for name, text in _background():
        for repository in sorted(r.sample(sorted(REPOSITORIES), 2)):
            out[f"{repository}/{name}.py"] = text
    return out
