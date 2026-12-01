"""A procedure card for each test the module runs itself (requirement L-12: "procedure cards
for every test run"; decision DEC-30).

Each card states what was run and what came out, taken from the paper's own figures. It gives
no conclusion and judges nothing: that stays with the auditor."""

from __future__ import annotations

from collections import Counter
from typing import Any

YEAR = {"current": "current year", "prior": "previous year"}


def _count(number: int, thing: str) -> str:
    return f"{number} {thing}" if number == 1 else f"{number} {thing}s"


NO_STANDARD = "No Standard on Auditing is claimed for this module test."


def _card(
    title: str, performed: str, results: list[str], standard: str = NO_STANDARD
) -> dict[str, Any]:
    return {"title": title, "performed": performed, "results": results, "standard": standard}


def automatic_procedures(content: dict[str, Any]) -> list[dict[str, Any]]:
    ageing = content["ageing"]
    operational = ageing["operational"]["years"]
    statutory = ageing["statutory"]["years"]
    summary = ageing["customer_summary"]
    flags = content["exceptions"]["items"]
    confirmations = content["confirmations"]["summary"]

    check_results = []
    for year in content["tie_out"]["years"]:
        found = Counter(check["result"] for check in year["checks"])
        failed = ", ".join(c["code"] for c in year["checks"] if c["result"] == "failed")
        check_results.append(
            f"{YEAR[year['kind']].capitalize()}: {found['passed']} passed, "
            f"{found['failed']} failed{f' ({failed})' if failed else ''}, "
            f"{found['not_checked']} not checked."
        )

    by_code = Counter(flag["code"] for flag in flags)
    flag_results = [
        f"{_count(len(flags), 'flag')} raised; "
        f"{sum(1 for f in flags if f['response'])} with a response."
    ]
    if by_code:
        flag_results.append(
            "By type: " + ", ".join(f"{code} {by_code[code]}" for code in sorted(by_code)) + "."
        )

    others = content["exceptions"]["other"]
    flag_results.append(
        f"E09 book-to-bill mismatches: {sum(1 for o in others if o['code'] == 'E09')}. "
        f"E10 unexplained confirmation differences: "
        f"{sum(1 for o in others if o['code'] == 'E10')}."
    )

    return [
        _card(
            "Operational ageing from the bill date",
            "Every saved bill was placed in a band by its age from the bill date.",
            [
                f"{YEAR[y['kind']].capitalize()}: {_count(y['total']['bills'], 'bill')} aged."
                for y in operational
            ],
        ),
        _card(
            "Schedule III Division II ageing",
            "Positive and zero bills were placed in the Schedule III tables; credits were "
            "kept outside them.",
            [f"{YEAR[y['kind']].capitalize()}: {y['disclosure_status']}" for y in statutory],
            "Schedule III Division II (a disclosure requirement, not a Standard on Auditing).",
        ),
        _card(
            "Customer-wise summary",
            "Bills were totalled for each customer code, for both years.",
            [
                f"{_count(len(summary['customers']), 'customer code')}. "
                f"{sum(1 for c in summary['customers'] if not c['in_customer_list'])} not in "
                "the customer list."
            ],
        ),
        _card(
            "Exception checks",
            "Each bill was tested for exception flags E01 to E08. The book comparison and "
            "confirmation replies were tested for E09 and E10.",
            flag_results,
        ),
        _card(
            "Total checks (tie-out)",
            "Totals from each view and the entered book balance were compared.",
            check_results,
        ),
        _card(
            "Confirmation tracking (SA 505)",
            "Recorded confirmation work was read for the current year's customers. The module "
            "sends no requests.",
            [
                f"{confirmations['chosen']} of "
                f"{_count(confirmations['customers'], 'customer')} chosen; "
                f"{confirmations['needs_work']} still needing work."
            ],
            "SA 505, External Confirmations: the record of the auditor's confirmation work.",
        ),
    ]
