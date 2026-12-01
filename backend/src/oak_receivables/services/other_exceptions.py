"""The two exceptions that are not about one bill (stage A2, DEC-31). PROVISIONAL.

E09: the positive bills differ from the book balance by more than the allowed difference. It is
answered by recording a reason (check C3 stays failed). E10: a customer's reply differs from
the books and has not been investigated (SA 505 paragraph 14). It goes when the investigation
is recorded. Neither is stored, and neither takes a response of its own."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from oak_receivables.models import Party
from oak_receivables.schemas.checks import Checks, OtherException
from oak_receivables.services.checks import tie_out_checks
from oak_receivables.services.confirmations import current_confirmations

OTHER_TITLES: dict[str, str] = {
    "E09": "Book-to-bill mismatch",
    "E10": "Unexplained confirmation difference",
}


def other_exceptions(
    session: Session, engagement_id: uuid.UUID, checks: Checks | None = None
) -> list[OtherException]:
    """``checks``: pass them when already worked out for the same moment."""
    found: list[OtherException] = []
    if checks is None:
        checks = tie_out_checks(session, engagement_id)
    for year in checks.years:
        c3 = next(check for check in year.checks if check.code == "C3")
        if c3.result != "failed" or c3.difference is None:
            continue
        explained = year.book_comparison.explained
        found.append(
            OtherException(
                code="E09",
                title=OTHER_TITLES["E09"],
                message=(
                    "Positive bills differ from the book balance by more than allowed. "
                    + ("A reason is recorded." if explained else "No reason is recorded.")
                ),
                period=year.kind,
                party_code=None,
                party_name=None,
                difference=c3.difference,
                explained=explained,
            )
        )
    waiting = [
        (code, out)
        for code, out in current_confirmations(session, engagement_id)
        if out.status == "difference"
    ]
    if waiting:
        names = {
            code: name
            for code, name in session.execute(
                select(Party.code, Party.name).where(Party.engagement_id == engagement_id)
            )
        }
        for code, out in waiting:
            found.append(
                OtherException(
                    code="E10",
                    title=OTHER_TITLES["E10"],
                    message=(
                        "The customer's figure differs from the books and the difference has "
                        "not been investigated."
                    ),
                    period="current",
                    party_code=code,
                    party_name=names.get(code),
                    difference=out.difference or Decimal("0.00"),
                    explained=False,
                )
            )
    return found
