"""The bill data this paper works from, for another paper to read (requirement L-17, DEC-40).

The link says Trade Receivables and an AR Ageing paper share the same bill data and never
disagree on a figure. No AR Ageing paper or connection details are available, so only this
module's side is built: one read-only file with every bill, the totals this paper shows, and a
fingerprint. A paper that reads it uses the same figures. Nothing is sent anywhere, and
whether another paper agrees cannot be checked from here."""

from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from sqlalchemy.orm import Session

from oak_receivables.services.engagements import describe, get_engagement, list_bills
from oak_receivables.services.party_summary import party_summary
from oak_receivables.services.register import bills_read_once
from oak_receivables.services.statutory_report import statutory_ageing

FORMAT = 1
EVERY_ROW = 1_000_000
NOTE = (
    "Provisional test data. Amounts are text, in rupees, assumed to be before any loss "
    "allowance. The fingerprint is SHA-256 of 'years' as JSON with sorted keys, no spaces and "
    "non-ASCII characters kept."
)


def fingerprint(years: list[dict[str, Any]]) -> str:
    packed = json.dumps(years, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(packed.encode("utf-8")).hexdigest()


def shared_bill_data(session: Session, engagement_id: uuid.UUID) -> dict[str, Any]:
    # Held still, so the bills and the totals belong to one moment.
    engagement = get_engagement(session, engagement_id, hold=True)
    with bills_read_once(session):
        header = describe(session, engagement).model_dump(mode="json")
        statutory = statutory_ageing(session, engagement_id).model_dump(mode="json")
        parties = party_summary(session, engagement_id, EVERY_ROW, 0).model_dump(mode="json")
        totals = {year["kind"]: year["totals"] for year in parties["years"]}
        years = []
        for year in statutory["years"]:
            kind = year["kind"]
            bills = list_bills(session, engagement_id, kind, EVERY_ROW, 0)
            years.append(
                {
                    "year": kind,
                    "reporting_date": year["reporting_date"],
                    "totals": totals[kind],
                    "schedule_iii_columns": {
                        table["key"]: table["column_totals"] for table in year["tables"]
                    },
                    "credit_balances_outside_tables": year["credit_balances_outside_tables"],
                    "bills": bills.model_dump(mode="json")["bills"],
                }
            )
    return {
        "format": FORMAT,
        "note": NOTE,
        "engagement_reference": header["reference"],
        "client_name": header["client_name"],
        "fingerprint": fingerprint(years),
        "years": years,
    }
