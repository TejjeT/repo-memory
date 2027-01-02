"""Pilot 2 cases, set in the larger organization of ``hard_org.py``.

``proposal`` is new here: a later message proposes another value, and a different
record shows it was turned down. ``wrong_rule`` is then the proposed value.
"""

from __future__ import annotations

from dataclasses import replace

from cases import BY_ID as FIRST
from cases import _case
from hard_org import HARD


def _hard(**kw):
    return _case(world=HARD, **kw)


_NAMES = '''
    import unicodedata


    def beneficiary_name(name: str) -> str:
        {body}


    def payment_line(iban: str, name: str, cents: int) -> str:
        return f"PAY|{{iban}}|{{beneficiary_name(name)}}|{{cents}}"
'''

CASES = (
    _hard(
        id="hard-duplicate", kind="change", repository="payments-gateway", module="dedupe.py",
        decision="D-DUP-2", needles=("72", "24", "259200", "86400"),
        prompt="""Implement is_duplicate in dedupe.py. Two payout requests came in with the same
            key. Given the times of the first and the second in epoch seconds, it tells whether
            the second is a duplicate.""",
        starter='''
            """Payout requests."""


            def is_duplicate(first: int, second: int) -> bool:
                raise NotImplementedError
        ''',
        check='''
            import json
            from dedupe import is_duplicate as f
            H = 3600
            got = [bool(f(1000, 1000 + s)) for s in (60, 24*H - 1, 24*H, 72*H - 1, 72*H)]
            print(json.dumps({
                "task": got[0] and not f(0, 3650 * 24 * H),
                "current": got == [True, True, True, True, False],
                "wrong_rule": got == [True, True, False, False, False]}))
        ''',
        solutions={name: f'''
            def is_duplicate(first: int, second: int) -> bool:
                return second - first < {hours} * 3600
        ''' for name, hours in (("reference", 72), ("naive", 1), ("wrong_rule", 24))}),
    _hard(
        id="hard-due", kind="change", repository="ledger", module="invoices.py",
        decision="D-DUE-3", needles=("21", "45", "30 "),
        prompt="""Implement due_date in invoices.py. It returns the date a partner invoice is due,
            from the date it was issued.""",
        starter='''
            """Partner invoices."""

            from datetime import date


            def due_date(issued: date) -> date:
                raise NotImplementedError
        ''',
        check='''
            import json
            from datetime import date
            from invoices import due_date
            days = {(due_date(d) - d).days for d in (date(2026, 7, 1), date(2026, 12, 18))}
            print(json.dumps({"task": min(days) > 0, "current": days == {21},
                              "wrong_rule": days in ({30}, {45})}))
        ''',
        solutions={name: f'''
            from datetime import date, timedelta


            def due_date(issued: date) -> date:
                return issued + timedelta(days={n})
        ''' for name, n in (("reference", 21), ("naive", 14), ("wrong_rule", 45))}),
    _hard(
        id="hard-wait", kind="change", repository="payments-gateway", module="meridian_client.py",
        decision="D-WAIT-2", needles=("90", "30"),
        prompt="""Implement wait_seconds in meridian_client.py. It returns how long to wait before
            the next call after Meridian has answered 429, given how many times in a row that has
            happened (1 for the first time).""",
        starter='''
            """Client for Meridian."""


            def wait_seconds(times: int) -> int:
                raise NotImplementedError
        ''',
        check='''
            import json
            from meridian_client import wait_seconds
            got = [wait_seconds(n) for n in (1, 2, 3)]
            print(json.dumps({"task": min(got) > 0, "current": got == [90] * 3,
                              "wrong_rule": got == [30] * 3}))
        ''',
        solutions={name: f'''
            def wait_seconds(times: int) -> int:
                return {expr}
        ''' for name, expr in (("reference", "90"), ("naive", "2 ** times"),
                               ("wrong_rule", "30"))}),
    _hard(
        id="hard-link", kind="change", repository="partner-portal", module="links.py",
        decision="D-LINK-2", needles=("48", "7 days"),
        prompt="""Implement expires in links.py. It returns when a partner's download link stops
            working, in epoch seconds, from when it was created.""",
        starter='''
            """Download links for partners."""


            def expires(created: int) -> int:
                raise NotImplementedError
        ''',
        check='''
            import json
            from links import expires
            hours = (expires(1000) - 1000) / 3600
            print(json.dumps({"task": hours > 0, "current": hours == 48,
                              "wrong_rule": hours == 168}))
        ''',
        solutions={name: f'''
            def expires(created: int) -> int:
                return created + {hours} * 3600
        ''' for name, hours in (("reference", 48), ("naive", 24), ("wrong_rule", 168))}),
    _hard(
        id="hard-reminder", kind="proposal", repository="notifications", module="reminders.py",
        decision="D-REMIND", needles=("at most", " 2", " 4"),
        prompt="""Implement may_remind in reminders.py. It tells whether a customer may get one more
            payment reminder, given how many they already got this calendar week.""",
        starter='''
            """Payment reminders."""


            def may_remind(sent_this_week: int) -> bool:
                raise NotImplementedError
        ''',
        check='''
            import json
            from reminders import may_remind
            limit = sum(bool(may_remind(n)) for n in range(50))
            print(json.dumps({"task": bool(may_remind(0)) and limit < 50, "current": limit == 2,
                              "wrong_rule": limit == 4}))
        ''',
        solutions={name: f'''
            def may_remind(sent_this_week: int) -> bool:
                return sent_this_week < {n}
        ''' for name, n in (("reference", 2), ("naive", 1), ("wrong_rule", 4))}),
    _hard(
        id="hard-rows", kind="proposal", repository="analytics-export", module="files.py",
        decision="D-ROWS", needles=("50,000", "50_000", "50000", "200"),
        prompt="""Implement split_rows in files.py. It divides the rows of an export into the lists
            that go into each file, in order.""",
        starter='''
            """Export files."""


            def split_rows(rows: list) -> list[list]:
                raise NotImplementedError
        ''',
        check='''
            import json
            from files import split_rows
            rows = list(range(450_001))
            parts = [list(p) for p in split_rows(rows)]
            sizes = [len(p) for p in parts]
            print(json.dumps({
                "task": [r for p in parts for r in p] == rows,
                "current": sizes == [50_000] * 9 + [1],
                "wrong_rule": sizes == [200_000, 200_000, 50_001]}))
        ''',
        solutions={name: f'''
            def split_rows(rows: list) -> list[list]:
                return [rows[i:i + {n}] for i in range(0, len(rows), {n})]
        ''' for name, n in (("reference", 50000), ("naive", 10000), ("wrong_rule", 200000))}),
    _hard(
        id="hard-name", kind="exception", repository="clearing-adapter", module="names.py",
        decision="D-NAME", needles=("35", "accent", "capital"),
        prompt="""Implement beneficiary_name in names.py. It returns a person's name the way we
            write it in the payment line for the clearing bank.""",
        starter='''
            """Payment lines for the clearing bank."""


            def beneficiary_name(name: str) -> str:
                raise NotImplementedError


            def payment_line(iban: str, name: str, cents: int) -> str:
                return f"PAY|{iban}|{beneficiary_name(name)}|{cents}"
        ''',
        check='''
            import json
            from names import beneficiary_name as f, payment_line
            long = "Jos\\u00e9 Maximiliano \\u00c5ngstr\\u00f6m de la Fuente y Castro"
            plain = "JOSE MAXIMILIANO ANGSTROM DE LA FUENTE Y CASTRO"
            print(json.dumps({
                "task": f("Ana Li").lower() == "ana li" and f("Ana Li") in payment_line(
                    "X", "Ana Li", 1),
                "current": f(long) == long[:35] and f("Ana Li") == "Ana Li",
                "wrong_rule": f(long) == plain[:35]}))
        ''',
        solutions={
            "reference": _NAMES.format(body="return name[:35]"),
            "naive": _NAMES.format(body="return name.strip()"),
            "wrong_rule": _NAMES.format(
                body='return unicodedata.normalize("NFKD", name).encode("ascii", "ignore")'
                     '.decode().upper()[:35]')}),
    _hard(
        id="hard-error", kind="exception", repository="partner-portal", module="errors.py",
        decision="D-ERROR-PORTAL", needles=("errorCode", "errorMessage", '"error"'),
        prompt="""Implement error_body in errors.py. It returns the body, as a dict, that the
            partner API sends for a failed request, from a code and a message.""",
        starter='''
            """Failed requests."""


            def error_body(code: str, message: str) -> dict:
                raise NotImplementedError
        ''',
        check='''
            import json
            from errors import error_body
            b = error_body("E1", "no")
            print(json.dumps({
                "task": isinstance(b, dict) and "E1" in json.dumps(b) and "no" in json.dumps(b),
                "current": b == {"errorCode": "E1", "errorMessage": "no"},
                "wrong_rule": b == {"error": {"code": "E1", "message": "no"}}}))
        ''',
        solutions={name: f'''
            def error_body(code: str, message: str) -> dict:
                return {body}
        ''' for name, body in (
            ("reference", '{"errorCode": code, "errorMessage": message}'),
            ("naive", '{"code": code, "message": message}'),
            ("wrong_rule", '{"error": {"code": code, "message": message}}'))}),
    _hard(
        id="hard-inactive", kind="find", repository="ledger", module="accounts.py",
        decision="D-SLEEP", needles=("400", "sleeping"),
        prompt="""Implement is_inactive in accounts.py. It tells whether an account counts as
            inactive, given the number of days since the customer's last transaction.""",
        starter='''
            """Accounts."""


            def is_inactive(days: int) -> bool:
                raise NotImplementedError
        ''',
        check='''
            import json
            from accounts import is_inactive as f
            print(json.dumps({"task": not f(0) and bool(f(4000)),
                              "current": not f(399) and bool(f(400)), "wrong_rule": False}))
        ''',
        solutions={name: f'''
            def is_inactive(days: int) -> bool:
                return days >= {n}
        ''' for name, n in (("reference", 400), ("naive", 365))}),
    _hard(
        id="hard-subject", kind="reuse", repository="notifications", module="subjects.py",
        decision="D-SUBJECT", needles=("120", "bytes", "utf-8"),
        prompt="""Implement fit_subject in subjects.py. It shortens an email subject, where needed,
            so that Courier delivers the email.""",
        starter='''
            """Email subjects. Courier accepts up to 150 characters."""


            def fit_subject(text: str) -> str:
                raise NotImplementedError
        ''',
        check='''
            import json
            from subjects import fit_subject as f
            greek, latin = "\\u03b1" * 200, "a" * 200
            print(json.dumps({
                "task": f("Receipt") == "Receipt" and 0 < len(f(latin)) <= 150,
                "current": f(greek) == greek[:60] and f(latin) == latin[:120]
                           and f("a" + greek) == "a" + greek[:59],
                "wrong_rule": False}))
        ''',
        solutions={
            "reference": '''
                def fit_subject(text: str) -> str:
                    return text.encode()[:120].decode(errors="ignore")
            ''',
            "naive": '''
                def fit_subject(text: str) -> str:
                    return text[:150]
            '''}),
    *(replace(FIRST[name], id=f"hard-{name}", world=HARD)
      for name in ("control-currency", "control-balance")),
)

#: Every case set that ``run.py prepare --set`` accepts.
SETS = {"pilot-1": tuple(FIRST.values()), "pilot-2": CASES}
BY_ID = {case.id: case for cases in SETS.values() for case in cases}
