"""The working paper as a PDF (stage 7, DEC-28).

It prints the content it is given (the saved copy for a signed paper) and calculates nothing.
Text typed by people or uploaded from Excel is always escaped, so it can never act as PDF
formatting. A character the font cannot print is shown as "?" and the paper says so; scripts
that need letter shaping, such as Devanagari, are not supported."""

from __future__ import annotations

import io
import re
from collections.abc import Callable, Sequence
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from oak_receivables.schemas.paper import NAME_NOTE, SignatureOut
from oak_receivables.services.signoff_blocks import blockers
from oak_receivables.services.statutory_report import SUB_CLASSES

FONT_FILES = (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf"))
PAGE = landscape(A4)
MARGIN = 14 * mm
WIDTH = PAGE[0] - 2 * MARGIN
# A very long table is printed in pieces, which is much faster.
PIECE = 400

CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
MONEY = re.compile(r"^(-?)(\d+)(?:\.(\d{1,2}))?$")

STATUS_WORDS = {
    "passed": "Passed",
    "failed": "Failed",
    "not_checked": "Not checked",
    "follow_up": "Follow-up needed",
    "reviewed": "Reviewed",
    "no_exception": "No exception",
    "exception": "Exception found",
    "not_completed": "Not completed",
    "prepared": "Signed by preparer",
    "approved": "Approved by reviewer",
    "returned": "Returned by reviewer",
    "current": "Current year",
    "prior": "Previous year",
    "selected": "Chosen, not sent",
    "withdrawn": "Removed from the list",
    "waiting": "Sent, waiting",
    "no_response": "No reply",
    "check_reply": "Check the reply",
    "agrees": "Reply agrees",
    "difference": "Different amount",
    "difference_explained": "Difference, not a misstatement",
    "misstatement": "Misstatement found",
    "unreliable": "Reply not reliable",
    "refused": "Management refused",
    "alternative_done": "Other checks done",
    "alternative_insufficient": "More evidence needed",
    "sent": "Request sent",
    "undelivered": "Returned undelivered",
    "no_disagreement": "No disagreement received (not a confirmation)",
    "follow_up_sent": "Follow-up sent",
    "reply": "Reply received",
    "reliability": "Reliability checked",
    "no_reply": "No reply",
    "investigated": "Difference investigated",
    "alternative": "Other checks",
    "not_misstatement": "Not a misstatement",
    "sufficient": "Gave enough evidence",
    "not_sufficient": "Did not give enough evidence",
    "reasonable": "Refusal reasonable",
    "unreasonable": "Refusal unreasonable",
}

# A saved copy comes back from the database with some entries in another order, so the
# order of printing is fixed here.
YEARS = ("current", "prior")
DIRECTOR_ORDER = ("yes", "no", "not_given")


def words(value: str) -> str:
    return STATUS_WORDS.get(value, value.replace("_", " ").capitalize())


def counted(number: int, thing: str) -> str:
    return f"{number} {thing}" if number == 1 else f"{number} {thing}s"


def money(value: str | None) -> str:
    """Indian digit grouping, done on the text so no paise can change."""
    if value is None:
        return "-"
    found = MONEY.match(value)
    if not found:
        return value
    sign, whole, paise = found.group(1), found.group(2), found.group(3) or ""
    head, tail = whole[:-3], whole[-3:]
    if head:
        head = re.sub(r"\B(?=(\d{2})+(?!\d))", ",", head)
        tail = f"{head},{tail}"
    return f"{sign}Rs {tail}.{paise.ljust(2, '0')}"


def day(value: str | None) -> str:
    if value is None:
        return "-"
    return date.fromisoformat(value).strftime("%d %b %Y")


@lru_cache(maxsize=1)
def fonts() -> tuple[str, str, frozenset[int] | None]:
    """(plain, bold, characters it can print). Falls back to the built-in PDF font."""
    plain, bold = FONT_FILES
    if plain.is_file() and bold.is_file():
        face = TTFont("PaperFont", str(plain))
        pdfmetrics.registerFont(face)
        pdfmetrics.registerFont(TTFont("PaperFont-Bold", str(bold)))
        pdfmetrics.registerFontFamily("PaperFont", normal="PaperFont", bold="PaperFont-Bold")
        return "PaperFont", "PaperFont-Bold", frozenset(face.face.charToGlyph)
    return "Helvetica", "Helvetica-Bold", None


class _Writer:
    def __init__(self) -> None:
        self.plain, self.bold, self.glyphs = fonts()
        self.replaced = False
        self.story: list[Flowable] = []
        base = ParagraphStyle("body", fontName=self.plain, fontSize=8.5, leading=11)
        self.styles = {
            "body": base,
            "small": ParagraphStyle("small", parent=base, fontSize=7, leading=9),
            "title": ParagraphStyle(
                "title", parent=base, fontName=self.bold, fontSize=16, leading=20, spaceAfter=6
            ),
            "section": ParagraphStyle(
                "section",
                parent=base,
                fontName=self.bold,
                fontSize=12,
                leading=15,
                spaceBefore=10,
                spaceAfter=5,
                keepWithNext=1,
            ),
            "sub": ParagraphStyle(
                "sub",
                parent=base,
                fontName=self.bold,
                spaceBefore=5,
                spaceAfter=2,
                keepWithNext=1,
            ),
        }

    def clean(self, text: object) -> str:
        value = CONTROL.sub("", str(text))
        out: list[str] = []
        for character in value:
            code = ord(character)
            printable = character in "\n\t" or (
                code < 256 if self.glyphs is None else code in self.glyphs
            )
            if not printable:
                self.replaced = True
            out.append(character if printable else "?")
        return "".join(out)

    def paragraph(self, text: object, style: str = "body", *, lines: bool = True) -> Paragraph:
        safe = escape(self.clean(text))
        if lines:
            safe = safe.replace("\r\n", "\n").replace("\n", "<br/>")
        return Paragraph(safe, self.styles[style])

    def add(self, text: object, style: str = "body") -> None:
        self.story.append(self.paragraph(text, style))

    def gap(self) -> None:
        self.story.append(Spacer(1, 3 * mm))

    def table(
        self,
        headings: Sequence[str],
        rows: Sequence[Sequence[object]],
        shares: Sequence[float],
        numbers: Sequence[int] = (),
    ) -> None:
        """``shares`` are column widths in parts; ``numbers`` are right-aligned columns."""
        if not rows:
            self.add("None.")
            return
        widths = [WIDTH * part / sum(shares) for part in shares]
        head = [self.paragraph(h, "small") for h in headings]
        style = TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), self.plain),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("LEADING", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                *[("ALIGN", (c, 1), (c, -1), "RIGHT") for c in numbers],
            ]
        )
        for start in range(0, len(rows), PIECE):
            body = [
                [
                    # Cells stay on one paragraph, so no row can grow taller than a page.
                    self.paragraph(str(value)[:600], "small", lines=False)
                    if index not in numbers
                    else self.clean(value)
                    for index, value in enumerate(row)
                ]
                for row in rows[start : start + PIECE]
            ]
            piece = Table([head, *body], colWidths=widths, repeatRows=1)
            piece.setStyle(style)
            self.story.append(piece)
        self.gap()


def _who(signatures: Sequence[SignatureOut]) -> tuple[str, str, str]:
    """(preparer, reviewer, quality reviewer) from the signature records, oldest first. They
    are printed beside the saved copy: the others sign after it is saved."""
    preparer, reviewer, quality = "Not signed", "Not reviewed", "No quality review"
    for signature in signatures:
        if signature.action == "prepared":
            preparer = f"{signature.name} ({NAME_NOTE})"
        elif signature.action in ("quality_approved", "quality_returned"):
            done = (
                "approved" if signature.action == "quality_approved" else "returned, not approved"
            )
            quality = f"{signature.name} ({NAME_NOTE}): {done}"
        elif signature.action == "unlocked":
            quality = f"Unlocked after approval by {signature.name} ({NAME_NOTE})"
        else:
            result = "approved" if signature.action == "approved" else "returned, not approved"
            reviewer = f"{signature.name} ({NAME_NOTE}): {result}"
    return preparer, reviewer, quality


AUDIT_TYPE_NAME = {
    "statutory": "Statutory audit",
    "tax": "Tax audit",
    "internal": "Internal audit",
    "stock": "Stock and book-debts audit",
}


def _header(out: _Writer, content: dict[str, Any], signatures: Sequence[SignatureOut]) -> None:
    header = content["header"]
    out.add(f"Client: {header['client_name']}")
    if header.get("client_address"):
        out.add(f"Client address: {header['client_address']}")
    if header.get("audit_type"):
        out.add(f"Type of audit: {AUDIT_TYPE_NAME.get(header['audit_type'], header['audit_type'])}")
    out.add(f"Engagement reference: {header['reference']}")
    out.table(
        ["Year", "Year ended", "Book balance entered"],
        [
            [words(p["kind"]), day(p["reporting_date"]), money(p["book_balance"])]
            for p in header["periods"]
        ],
        [2, 2, 3],
        [2],
    )
    # .get: a copy signed before these existed has neither.
    framework = content.get("accounting_framework")
    reported = content.get("report_date")
    for kind, label in (
        ("materiality", "Materiality"),
        ("performance_materiality", "Performance materiality"),
    ):
        saved_amount = content.get(kind)
        out.add(f"{label}: {money(saved_amount['body']) if saved_amount else 'not recorded'}")
    risk = content.get("risk_assessment")
    out.add(f"Risk assessment: {risk['body'] if risk else 'not recorded'}")
    out.add(f"Accounting framework: {framework['body'] if framework else 'not recorded'}")
    out.add(f"Report date: {day(reported['body']) if reported else 'not recorded'}")
    preparer, reviewer, quality = _who(signatures)
    out.add(f"Preparer: {preparer}")
    out.add(f"Reviewer: {reviewer}")
    out.add(f"Quality reviewer: {quality}")
    # Before the longer text, so a reader learns on page 1 what is unfinished.
    out.add("Pending matters", "sub")
    for item in content["open_items"]:
        out.add(f"- {item}")
    if not content["open_items"]:
        out.add("None found by the module. This does not show that the work is complete.")
    out.add(f"Conclusion, stated early (also in section {len(content['sections'])})", "sub")
    conclusion = content["conclusion"]
    if conclusion is None:
        out.add("No conclusion has been saved.")
    else:
        if conclusion["source"] == "ai":
            out.add("Drafted with AI. Section 9 says whether the auditor signed it.", "small")
        out.add(conclusion["body"])
    if content.get("ageing_method"):
        out.add("How Schedule III ages are counted", "sub")
        for line in content["ageing_method"]:
            out.add(line)
    out.add("Scope", "sub")
    scope = content["scope"]
    out.add(scope["body"] if scope else "No scope has been written.")


def _objective(out: _Writer, content: dict[str, Any]) -> None:
    part = content["objective"]
    out.add(part["objective"])
    out.add("Standards referred to", "sub")
    for line in part["standards"]:
        out.add(f"- {line}")


def _tie_out(out: _Writer, content: dict[str, Any]) -> None:
    out.add(content["tie_out"]["note"])
    for year in content["tie_out"]["years"]:
        out.add(f"{words(year['kind'])}, ended {day(year['reporting_date'])}", "sub")
        rows = []
        for check in year["checks"]:
            # C5 compares numbers of bills; the others compare money.
            show = (lambda v: "-" if v is None else str(v)) if check["code"] == "C5" else money
            rows.append(
                [
                    f"{check['code']} {check['title']}",
                    words(check["result"]),
                    show(check["expected"]),
                    show(check["found"]),
                    show(check["difference"]),
                    money(check["allowed_difference"]),
                ]
            )
        out.table(
            ["Check", "Result", "Compared with", "Found", "Difference", "Allowed"],
            rows,
            [7, 2, 3, 3, 3, 2],
            [2, 3, 4, 5],
        )
        # A copy signed before reasons were recorded has none.
        for reason in year["book_comparison"].get("reasons", []):
            if reason["applies"]:
                out.add(
                    f"Reason recorded for the difference of {money(reason['difference'])} "
                    f"between positive bills and the book balance, by {reason['recorded_by']} "
                    f"({NAME_NOTE}): {reason['reason']}"
                )


def _procedures(out: _Writer, content: dict[str, Any]) -> None:
    # A copy signed before these existed has none.
    automatic = content.get("automatic_procedures", [])
    if automatic:
        out.add("Tests run by the module", "sub")
    for card in automatic:
        out.add(card["title"], "sub")
        if card.get("standard"):
            out.add(f"Standard: {card['standard']}")
        out.add(f"Performed: {card['performed']}")
        for line in card["results"]:
            out.add(f"Result: {line}")
    out.add("Tests recorded by the auditor", "sub")
    if not content["procedures"]:
        out.add("No procedure card is recorded.")
    for card in content["procedures"]:
        now = card["current"]
        removed = " (removed)" if now["withdrawn"] else ""
        out.add(f"Card {card['number']}: {now['title']}{removed}", "sub")
        out.add(f"Standard followed: {now.get('standard') or 'not recorded'}")
        out.add(f"Objective: {now['objective']}")
        out.add(f"Work done: {now['work_done']}")
        # .get: a copy signed before these were recorded has neither.
        out.add(f"Test date: {day(now['test_date']) if now.get('test_date') else 'not recorded'}")
        out.add(f"Evidence examined: {now.get('evidence_examined') or 'not recorded'}")
        out.add(f"Finding: {now['finding'] or '-'}")
        out.add(
            f"Result: {words(now['outcome'])}. Recorded by {now['done_by']} ({NAME_NOTE}). "
            f"Versions saved: {len(card['history'])}."
        )
        for file in card["evidence"]:
            out.add(
                f"Evidence: {file['file_name']} ({file['size']} bytes), added by "
                f"{file['added_by']}. SHA-256 {file['sha256']}",
                "small",
            )
    out.add("Evidence files are not inside this PDF and were not scanned for viruses.", "small")


def _customer_summary(out: _Writer, summary: dict[str, Any]) -> None:
    years = summary["years"]
    out.add("Customer-wise summary, both years side by side", "sub")
    headings = ["Customer", "Name"]
    for year in years:
        label = words(year["kind"])
        headings += [f"{label}: bills", f"{label}: net", f"{label}: share %"]
    rows = []
    for customer in summary["customers"]:
        row = [customer["party_code"], customer["party_name"] or "not in customer list"]
        for year in years:
            figures = customer[year["kind"]]
            row += [figures["bills"], money(figures["net"]), figures["share_percent"] or "-"]
        rows.append(row)
    total: list[object] = ["Total", "All customers"]
    for year in years:
        total += [year["totals"]["bills"], money(year["totals"]["net"]), "-"]
    rows.append(total)
    numbers = range(2, 2 + 3 * len(years))
    out.table(headings, rows, [2, 5, *[1.4, 2.6, 1.4] * len(years)], numbers)


def _operational_side_by_side(out: _Writer, operational: dict[str, Any]) -> None:
    years = operational["years"]
    out.add("Age from bill date (for follow-up; not the Schedule III ageing)", "sub")
    headings = ["Age from bill date"]
    for year in years:
        headings += [f"{words(year['kind'])}: bills", f"{words(year['kind'])}: amount"]
    rows = []
    for column in operational["columns"]:
        row: list[object] = [column["label"]]
        for year in years:
            cell = year["totals"][column["key"]]
            row += [cell["bills"], money(cell["amount"])]
        rows.append(row)
    total: list[object] = ["Total"]
    for year in years:
        total += [year["total"]["bills"], money(year["total"]["amount"])]
    rows.append(total)
    out.table(headings, rows, [4, *[1.5, 3] * len(years)], range(1, 1 + 2 * len(years)))


def _statutory_side_by_side(out: _Writer, statutory: dict[str, Any]) -> None:
    years = statutory["years"]
    for index, first in enumerate(years[0]["tables"]):
        out.add(f"{first['label']}: both years side by side", "sub")
        rows = [
            [
                column["label"],
                *[
                    money(y["tables"][index]["column_totals"][column["key"]]["amount"])
                    for y in years
                ],
            ]
            for column in statutory["columns"]
        ]
        rows.append(["Total", *[money(y["tables"][index]["total"]["amount"]) for y in years]])
        out.table(
            ["Age", *[words(y["kind"]) for y in years]],
            rows,
            [4, *[3] * len(years)],
            range(1, 1 + len(years)),
        )


def _ageing(out: _Writer, content: dict[str, Any]) -> None:
    part = content["ageing"]
    if "citation" in part:
        out.add(part["citation"])
    if "customer_summary" in part:
        _customer_summary(out, part["customer_summary"])
    _operational_side_by_side(out, part["operational"])
    statutory = part["statutory"]
    out.add("Schedule III Division II ageing (provisional)", "sub")
    out.add(statutory["basis"])
    _statutory_side_by_side(out, statutory)
    columns = statutory["columns"]
    for year in statutory["years"]:
        out.add(f"{words(year['kind'])}: {year['disclosure_status']}", "sub")
        if year.get("bill_date_comparison"):
            out.add(
                "Comparison only, not for disclosure: the same bills counted from the bill date. "
                "Schedule III counts from the due date, or the transaction date where none was "
                "agreed.",
                "small",
            )
            out.table(
                ["Group", "For disclosure", "From bill date (comparison)"],
                [
                    [
                        row["label"],
                        money(row["for_disclosure"]["amount"]),
                        money(row["from_bill_date"]["amount"]),
                    ]
                    for row in year["bill_date_comparison"]
                ],
                [3, 2, 2],
                [1, 2],
            )
        for line in year["missing_information"]:
            out.add(f"Missing or conflicting: {line}", "small")
        for table in year["tables"]:
            out.add(table["label"], "sub")
            out.table(
                ["Row", *[c["label"] for c in columns], "Total"],
                [
                    [
                        row["label"],
                        *[money(row["cells"][c["key"]]["amount"]) for c in columns],
                        money(row["total"]["amount"]),
                    ]
                    for row in table["rows"]
                ]
                + [
                    [
                        "Total",
                        *[money(table["column_totals"][c["key"]]["amount"]) for c in columns],
                        money(table["total"]["amount"]),
                    ]
                ],
                [4, *[2] * len(columns), 2],
                range(1, len(columns) + 2),
            )
        credit = year["credit_balances_outside_tables"]
        out.add(
            f"Credit balances outside the tables: {money(credit['amount'])} "
            f"({counted(credit['bills'], 'bill')}). Net of all bills: "
            f"{money(year['net_of_all_bills'])}."
        )
        for title, key, order in (
            ("Sub-classification", "sub_classification", SUB_CLASSES),
            ("Due from directors and related", "director_related", DIRECTOR_ORDER),
        ):
            out.add(
                f"{title}: "
                + "; ".join(
                    f"{name.replace('_', ' ').capitalize()} {money(year[key][name]['amount'])}"
                    for name in order
                )
            )
    out.add("Concentration: customers with the largest current-year balances", "sub")
    out.add(f"Share rule: {part['share_rule_status']}.", "small")
    out.table(
        ["Customer", "Name", "Bills", "Net balance", "Share %"],
        [
            [
                c["party_code"],
                c["party_name"] or "not in customer list",
                c["current"]["bills"],
                money(c["current"]["net"]),
                c["current"]["share_percent"] or "-",
            ]
            for c in part["top_customers"]
        ],
        [2, 5, 1, 3, 1],
        [2, 3, 4],
    )
    out.add("Balances over 3 years old by bill date", "sub")
    out.table(
        ["Year", "Customer", "Bill", "Bill date", "Amount"],
        [
            [
                words(f["period"]),
                f["party_code"],
                f["bill_number"] or "-",
                day(f["bill_date"]),
                money(f["amount"]),
            ]
            for f in part["over_three_years"]
        ],
        [2, 3, 3, 2, 3],
        [4],
    )


RELATED = {
    "holding": "Holding company",
    "subsidiary": "Subsidiary",
    "associate": "Associate",
    "joint_venture": "Joint venture",
    "key_management_personnel": "Key management personnel",
    "other": "Other related party",
}


def _disclosures(out: _Writer, content: dict[str, Any]) -> None:
    """Loss allowance, related parties and director interest, as the auditor entered them."""
    part = content.get("disclosures")
    if not part:
        return
    out.add("Loss allowance, related parties and director interest", "sub")
    out.add(part["note"], "small")
    for year in part["years"]:
        name = words(year["kind"])
        allowance = year["allowance"]
        if allowance is None:
            out.add(f"{name}: no loss allowance is recorded.")
            continue
        out.add(
            f"{name}: gross receivables {money(year['gross_receivables'])}; loss allowance entered "
            f"{money(allowance['amount'])}; gross less the allowance entered "
            f"{money(year['after_allowance'])}. Source given: {allowance['basis']} (entered by "
            f"{allowance['recorded_by']}, {NAME_NOTE})."
        )
    totals = part["totals"]
    out.add(
        f"Current-year balances of customers recorded as related parties: "
        f"{money(totals['related_party_net'])}. Of customers recorded as having a director's or "
        f"officer's interest: {money(totals['director_interest_net'])}. Customers with no record: "
        f"{totals['customers_without_record']}."
    )
    recorded = [c for c in part["customers"] if c["record"]]
    out.table(
        ["Customer", "Related party", "Director interest", "Entered by"],
        [
            [
                f"{c['party_code']} {c['party_name'] or ''}".strip(),
                RELATED[c["record"]["related_category"]] if c["record"]["related_party"] else "No",
                "Yes" if c["record"]["director_interest"] else "No",
                c["record"]["recorded_by"],
            ]
            for c in recorded
        ],
        [4, 3, 2, 3],
        [],
    )


def _ageing_and_disclosures(out: _Writer, content: dict[str, Any]) -> None:
    _ageing(out, content)
    _disclosures(out, content)


def _confirmations(out: _Writer, content: dict[str, Any]) -> None:
    part = content["confirmations"]
    summary = part["summary"]
    out.add(part["note"])
    percent = summary["chosen_percent"]
    out.add(
        f"Customers: {summary['customers']}. Chosen: {summary['chosen']}. Still needing work: "
        f"{summary['needs_work']}. Chosen customers make up "
        f"{money(summary['chosen_positive_net'])} of {money(summary['positive_net_total'])} in "
        f"positive balances{'' if percent is None else f' ({percent}%)'}."
    )
    for customer in part["customers"]:
        made = customer["confirmation"]
        out.add(
            f"{customer['party_code']}: {customer['party_name'] or 'not in customer list'} - "
            f"{words(made['status'])}",
            "sub",
        )
        replied = (
            ""
            if made["replied_amount"] is None
            else f" Customer's figure: {money(made['replied_amount'])}. Difference: "
            f"{money(made['difference'])}."
        )
        out.add(f"Books: {money(made['book_amount'])}.{replied}")
        chosen = made.get("selection")
        out.add(
            "Why chosen: not recorded. Selection method: not recorded."
            if chosen is None
            else f"Why chosen: {chosen['reason']} Selection method: {chosen['method']}"
        )
        for alert in made["alerts"]:
            out.add(f"Needs attention: {alert}")
        for entry in reversed(made["history"]):
            # "follow_up" also means a response status, so the step has its own words.
            step = entry["action"]
            step = "follow_up_sent" if step == "follow_up" else step
            details = [words(step), day(entry["happened_on"])]
            if entry.get("request_type"):
                details.append(f"{entry['request_type']} request")
            if entry.get("only_substantive") is True:
                details.append(
                    "the only substantive procedure, all four conditions of paragraph 15 recorded"
                )
            elif entry.get("only_substantive") is False:
                details.append("not the only substantive procedure")
            if entry["amount"] is not None:
                details.append(money(entry["amount"]))
            if entry["outcome"] is not None:
                details.append(words(entry["outcome"]))
            out.add(f"{', '.join(details)}: {entry['note']}", "small")


def _exceptions(out: _Writer, content: dict[str, Any]) -> None:
    items = content["exceptions"]["items"]
    out.add("A flag does not by itself mean there is an error.")
    out.table(
        ["No.", "Flag", "Year", "Customer", "Ledger", "Bill", "Amount", "Response"],
        [
            [
                number,
                f"{f['code']} {f['title']}"
                + (" (information)" if f.get("severity") == "information" else ""),
                words(f["period"]),
                f"{f['party_code']} {f['party_name'] or '(not in customer list)'}",
                f["ledger"] or "ledger not given",
                f["bill_number"] or "-",
                money(f["amount"]),
                words(f["response"]["status"]) if f["response"] else "No response",
            ]
            for number, f in enumerate(items, 1)
        ],
        [1, 5, 2, 4, 3, 2.5, 2.5, 2.5],
        [6],
    )
    others = content["exceptions"].get("other", [])
    if others:
        out.add("Other exceptions (not about one bill)", "sub")
        out.table(
            ["Flag", "Year", "Customer", "Difference", "Position"],
            [
                [
                    f"{o['code']} {o['title']}",
                    words(o["period"]),
                    "-"
                    if o["party_code"] is None
                    else f"{o['party_code']} {o['party_name'] or '(not in customer list)'}",
                    money(o["difference"]),
                    o["message"],
                ]
                for o in others
            ],
            [5, 2, 4, 3, 7],
            [3],
        )
    noted = [(number, f) for number, f in enumerate(items, 1) if f["response"]]
    if noted:
        out.add("Response notes", "sub")
        for number, flag in noted:
            out.add(f"No. {number}: {flag['response']['note']}", "small")


def _register(out: _Writer, content: dict[str, Any]) -> None:
    for kind in YEARS:
        if kind not in content["register"]:
            continue
        bills = content["register"][kind]
        out.add(f"{words(kind)}: {counted(len(bills), 'bill')}", "sub")
        out.table(
            ["Customer", "Name", "Ledger", "Bill", "Bill date", "Due date", "Amount"],
            [
                [
                    b["party_code"],
                    b["party_name"] or "not in customer list",
                    b["ledger"] or "-",
                    b["bill_number"] or "-",
                    day(b["bill_date"]),
                    day(b["due_date"]),
                    money(b["amount"]),
                ]
                for b in bills
            ],
            [2, 5, 3, 3, 2, 2, 3],
            [6],
        )


REVIEW_TEXTS = (
    ("significant_matters", "Significant matters and judgments"),
    ("discussions", "Discussions of significant matters"),
    ("inconsistencies", "Information that disagrees with the conclusion"),
)


def _conclusion(out: _Writer, content: dict[str, Any], signed: bool) -> None:
    text = content["conclusion"]
    if text is None:
        out.add("No conclusion has been saved.")
    else:
        if text["source"] == "ai":
            origin = f"Drafted with AI ({text['model']}), asked for by {text['saved_by']}. " + (
                "The preparer signed it without editing it."
                if signed
                else "AI DRAFT: not yet checked or signed by the auditor."
            )
        else:
            origin = f"Saved by {text['saved_by']} ({NAME_NOTE})."
        out.add(origin, "small")
        out.add(text["body"])
    out.gap()
    out.add(content["not_decided"])
    # .get: a copy signed before these existed has none of them.
    if "review_attention" in content:
        out.add("For the reviewer: matters the app found", "sub")
        for item in content["review_attention"]:
            out.add(f"- {item}")
        if not content["review_attention"]:
            out.add("None.")
        out.add("This is not a complete list of significant matters or judgments.", "small")
        for kind, heading in REVIEW_TEXTS:
            out.add(heading, "sub")
            saved = content[kind]
            out.add(saved["body"] if saved else "Not recorded.")
            if saved:
                out.add(f"Saved by {saved['saved_by']} ({NAME_NOTE}).", "small")
    impact = content.get("sa705_impact")
    if impact:
        out.add("SA 705 audit report impact", "sub")
        out.add(impact["body"])
    out.add("Unfinished items shown by this paper", "sub")
    if not content["open_items"]:
        out.add("None found by the module. This does not show that the work is complete.")
    for item in content["open_items"]:
        out.add(f"- {item}")


STATUS_NAME = {"done": "Done", "in_progress": "In progress", "not_started": "Not started"}


def _phase(out: _Writer, content: dict[str, Any], phase: str) -> None:
    for section in content["phases"][phase]:
        out.add(f"{section['title']} ({section['standard']})", "sub")
        status = STATUS_NAME[section["status"]]
        if section["recorded_by"]:
            when = datetime.fromisoformat(section["recorded_at"]).astimezone()
            status += (
                f". Last saved by {section['recorded_by']} ({NAME_NOTE}) on "
                f"{when.strftime('%d %b %Y %H:%M %z')}"
            )
        out.add(f"Status: {status}.", "small")
        if section["status"] == "not_started":
            continue
        # Lines, not a table, so a long answer is printed in full.
        for label, answer in section["lines"]:
            out.add(f"{label}: {answer}")


def _status_line(signatures: Sequence[SignatureOut]) -> str:
    """``signatures`` oldest first: the preparer's, then any review of it."""
    if not signatures:
        return "DRAFT - NOT SIGNED"
    last = signatures[-1]
    if last.action == "quality_approved":
        return "Signed, approved and quality reviewed (typed names, identity not checked)"
    if last.action == "quality_returned":
        return "RETURNED BY THE QUALITY REVIEWER - NOT APPROVED"
    if last.action == "unlocked":
        return "UNLOCKED AFTER APPROVAL - the paper may have changed since this copy"
    if last.action == "approved":
        return "Signed and approved (typed names, identity not checked)"
    if last.action == "returned":
        return "RETURNED BY REVIEWER - NOT APPROVED"
    return "Signed by preparer - NOT REVIEWED (typed name, identity not checked)"


def build_pdf(
    content: dict[str, Any], fingerprint: str, signatures: Sequence[SignatureOut]
) -> bytes:
    out = _Writer()
    status = _status_line(signatures)
    signed = bool(signatures)
    out.add("Trade receivables working paper", "title")
    out.add(content["provisional"], "sub")
    out.add(status, "sub")
    for signature in signatures:
        label = "Evaluation of pending matters" if signature.action == "prepared" else "Note"
        note = f" {label}: {signature.note}" if signature.note else ""
        if signature.reviewed:
            note = f" Reviewed: {signature.reviewed}.{note}"
        out.add(
            f"{words(signature.action)}: {signature.name} ({NAME_NOTE}) on "
            f"{signature.signed_at.astimezone().strftime('%d %b %Y %H:%M %z')}.{note}"
        )
    out.add(f"Content fingerprint (SHA-256): {fingerprint}", "small")
    stopped = [] if signatures else blockers(content)
    if stopped:
        out.add("Items that block signing", "sub")
        for item in stopped:
            out.add(f"- {item}")

    # By name, so a copy signed before sections were added still prints in its own order.
    writers: dict[str, Callable[[], None]] = {
        "Header and scope": lambda: _header(out, content, signatures),
        "Objective and standards": lambda: _objective(out, content),
        "Planning": lambda: _phase(out, content, "planning"),
        "Total checks (tie-out)": lambda: _tie_out(out, content),
        "Procedure cards": lambda: _procedures(out, content),
        "Ageing and customer analysis": lambda: _ageing_and_disclosures(out, content),
        "Confirmations": lambda: _confirmations(out, content),
        "Exceptions": lambda: _exceptions(out, content),
        "Underlying register": lambda: _register(out, content),
        "Completion": lambda: _phase(out, content, "completion"),
        "Conclusion": lambda: _conclusion(out, content, signed),
    }
    for number, name in enumerate(content["sections"], 1):
        out.add(f"{number}. {name}", "section")
        writers[name]()
    if out.replaced:
        out.story.insert(
            2,
            out.paragraph(
                'Some characters could not be printed and appear as "?". Check names and notes '
                "on the screen.",
                "sub",
            ),
        )

    def frame(canvas: Canvas, document: Any) -> None:
        canvas.saveState()
        canvas.setFont(out.plain, 7)
        canvas.drawString(MARGIN, PAGE[1] - 8 * mm, status)
        canvas.drawString(MARGIN, 7 * mm, content["provisional"])
        canvas.drawRightString(PAGE[0] - MARGIN, 7 * mm, f"Page {document.page}")
        canvas.restoreState()

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=PAGE,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        title="Trade receivables working paper",
        author="Trade Receivables",
    )
    document.build(out.story, onFirstPage=frame, onLaterPages=frame)
    return buffer.getvalue()
