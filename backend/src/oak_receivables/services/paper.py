"""The eleven-section working paper and its typed sign-off (stage 7, DEC-28).

The section names and order are a PROPOSAL (P-10): the shared link names only some of them.
The wording is not confirmed by a CA.

Nothing here decides a provision, a write-off or any section 41(1) matter (requirement L-15).
Signatures are typed names; the app does not check who typed them. When the preparer signs,
the whole paper is saved as it was, so later changes cannot alter what was signed."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections import Counter
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from oak_receivables.errors import Conflict, NotFound
from oak_receivables.limits import MAX_SIGNATURES, MAX_TEXT_VERSIONS
from oak_receivables.models import PaperSignature, PaperText
from oak_receivables.schemas.paper import (
    NAME_NOTE,
    PaperState,
    QualityRequest,
    ReviewRequest,
    SignatureOut,
    SignRequest,
    TextSave,
    UnlockRequest,
)
from oak_receivables.services import audit_sections
from oak_receivables.services.automatic_procedures import automatic_procedures
from oak_receivables.services.checks import tie_out_checks
from oak_receivables.services.confirmations import confirmation_page
from oak_receivables.services.disclosures import pending_items, read_disclosures
from oak_receivables.services.engagements import (
    LOCKING_ACTIONS,
    describe,
    get_engagement,
    list_bills,
    periods_of,
)
from oak_receivables.services.exceptions import exception_page
from oak_receivables.services.operational_report import operational_ageing
from oak_receivables.services.other_exceptions import other_exceptions
from oak_receivables.services.party_summary import party_summary
from oak_receivables.services.procedures import list_procedures
from oak_receivables.services.register import bills_read_once
from oak_receivables.services.review_attention import review_attention
from oak_receivables.services.signoff_blocks import blockers
from oak_receivables.services.statutory import AGE_METHOD
from oak_receivables.services.statutory_report import statutory_ageing

# More rows than the upload limit allows, so every row is included.
EVERY_ROW = 1_000_000
TOP_CUSTOMERS = 10
FORMAT = 12

PROVISIONAL_NOTE = (
    "PROVISIONAL TEST VERSION. The rules and wording are not confirmed by a CA. Not for a real "
    "audit."
)

OBJECTIVE = (
    "To record the work done on trade receivables (amounts customers owe), the results, the "
    "items that need attention and the auditor's conclusion."
)
STANDARDS = [
    "ICAI Standard on Auditing (SA) 505, External Confirmations: used for the confirmation "
    "record. Its objective is to design and perform confirmation procedures that give "
    "relevant and reliable audit evidence.",
    "Schedule III to the Companies Act, 2013, Division II: trade receivables ageing "
    "disclosure, read with the ICAI Guidance Note on Division II (revised January 2022).",
]
AGEING_CITATION = (
    "Trade receivables ageing: Schedule III to the Companies Act, 2013, Division II, read "
    "with the ICAI Guidance Note on Division II (revised January 2022)."
)
NOT_DECIDED = (
    "This module does not calculate a loss allowance, and does not decide any provision, "
    "write-off or section 41(1) matter. The auditor's judgment on these belongs in the "
    "conclusion."
)
CONFIRMATION_NOTE = (
    "External confirmations, ICAI SA 505. A record of confirmation work. The module does not "
    "send requests, and being chosen does not mean a balance is confirmed."
)

SECTIONS = (
    "Header and scope",
    "Objective and standards",
    "Planning",
    "Total checks (tie-out)",
    "Procedure cards",
    "Ageing and customer analysis",
    "Confirmations",
    "Exceptions",
    "Underlying register",
    "Completion",
    "Conclusion",
)


def latest_text(session: Session, engagement_id: uuid.UUID, kind: str) -> PaperText | None:
    return session.scalars(
        select(PaperText)
        .where(PaperText.engagement_id == engagement_id, PaperText.kind == kind)
        .order_by(PaperText.id.desc())
        .limit(1)
    ).one_or_none()


def _text_out(row: PaperText | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {"body": row.body, "source": row.source, "model": row.model, "saved_by": row.saved_by}


def _open_items(content: dict[str, Any]) -> list[str]:
    """Work the paper itself shows as unfinished. These warn; they do not block signing."""
    items: list[str] = []
    results = Counter(
        check["result"] for year in content["tie_out"]["years"] for check in year["checks"]
    )
    if results["failed"]:
        items.append(f"Total checks that failed: {results['failed']}")
    if results["not_checked"]:
        items.append(f"Total checks not run: {results['not_checked']}")
    flags = content["exceptions"]["items"]
    # An unanswered information flag is not unfinished work.
    unanswered = sum(1 for f in flags if f["response"] is None and f["severity"] != "information")
    follow_up = sum(1 for f in flags if f["response"] and f["response"]["status"] == "follow_up")
    if unanswered:
        items.append(f"Exception flags with no response: {unanswered}")
    if follow_up:
        items.append(f"Exception flags marked follow-up needed: {follow_up}")
    others = content["exceptions"]["other"]
    mismatches = sum(1 for o in others if o["code"] == "E09" and not o["explained"])
    if mismatches:
        items.append(f"Book-to-bill mismatches with no reason: {mismatches}")
    summary = content["confirmations"]["summary"]
    if summary["chosen"] == 0:
        items.append("No customer is chosen for confirmation")
    elif summary["needs_work"]:
        items.append(f"Confirmations still needing work: {summary['needs_work']}")
    cards = [c for c in content["procedures"] if not c["current"]["withdrawn"]]
    if not cards:
        items.append("No procedure card is recorded")
    unrecorded = sum(
        1
        for c in cards
        if c["current"]["test_date"] is None or c["current"]["evidence_examined"] is None
    )
    if unrecorded:
        items.append(f"Procedure cards without a test date or evidence examined: {unrecorded}")
    # .get: absent from versions saved before it was asked.
    unnamed = sum(1 for c in cards if c["current"].get("standard") is None)
    if unnamed:
        items.append(f"Procedure cards that name no standard: {unnamed}")
    unexplained = sum(
        1
        for c in content["confirmations"]["customers"]
        if c["confirmation"]["status"] != "withdrawn" and c["confirmation"]["selection"] is None
    )
    if unexplained:
        items.append(f"Chosen customers with no selection reason recorded: {unexplained}")
    unfinished = sum(1 for c in cards if c["current"]["outcome"] == "not_completed")
    found = sum(1 for c in cards if c["current"]["outcome"] == "exception")
    if unfinished:
        items.append(f"Procedure cards not completed: {unfinished}")
    if found:
        items.append(f"Procedure cards that record an exception: {found}")
    if any(not y["information_complete"] for y in content["ageing"]["statutory"]["years"]):
        items.append("Schedule III information is missing or conflicting")
    if content["scope"] is None:
        items.append("No scope has been written")
    if content["accounting_framework"] is None:
        items.append("No accounting framework is recorded")
    if content["report_date"] is None:
        items.append("No report date is recorded")
    items.extend(pending_items(content["disclosures"]))
    # .get: absent from a copy saved before these sections existed.
    items.extend(audit_sections.open_items(content.get("phases", {})))
    if content["materiality"] is None:
        items.append("No materiality is recorded")
    if content["performance_materiality"] is None:
        items.append("No performance materiality is recorded")
    if content["risk_assessment"] is None:
        items.append("No risk assessment is recorded")
    # SA 230: these have a place of their own. The auditor writes None where there are none.
    if content["significant_matters"] is None:
        items.append("No significant matters and judgments are recorded")
    if content["discussions"] is None:
        items.append("No discussions of significant matters are recorded")
    if content["inconsistencies"] is None:
        items.append("Nothing is recorded about information that disagrees with the conclusion")
    return items


def build_content(session: Session, engagement_id: uuid.UUID) -> dict[str, Any]:
    """The whole paper from what is saved now. The same data always gives the same content:
    nothing in it depends on when it was built."""
    with bills_read_once(session):
        return _build(session, engagement_id)


def _build(session: Session, engagement_id: uuid.UUID) -> dict[str, Any]:
    # Every save takes the engagement's lock, so nothing changes while this reads.
    engagement = get_engagement(session, engagement_id, hold=True)
    header = describe(session, engagement).model_dump(mode="json")
    kinds = periods_of(session, engagement_id)

    worked_out = tie_out_checks(session, engagement_id)
    checks = worked_out.model_dump(mode="json")
    operational = operational_ageing(session, engagement_id, EVERY_ROW, 0).model_dump(mode="json")
    statutory = statutory_ageing(session, engagement_id).model_dump(mode="json")
    parties = party_summary(session, engagement_id, EVERY_ROW, 0).model_dump(mode="json")
    flags = exception_page(session, engagement_id, None, None, EVERY_ROW, 0).model_dump(mode="json")
    confirmations = confirmation_page(session, engagement_id, "all", EVERY_ROW, 0).model_dump(
        mode="json"
    )
    cards = list_procedures(session, engagement_id).model_dump(mode="json")["procedures"]
    register = {
        kind: list_bills(session, engagement_id, kind, EVERY_ROW, 0).model_dump(mode="json")[
            "bills"
        ]
        for kind in ("current", "prior")
        if kind in kinds
    }
    conclusion = _text_out(latest_text(session, engagement_id, "conclusion"))
    phases = audit_sections.paper_part(session, engagement_id)
    content: dict[str, Any] = {
        "format": FORMAT,
        "provisional": PROVISIONAL_NOTE,
        "sections": list(SECTIONS),
        "header": header,
        # Typed for section 1. Neither is assumed or worked out by the module.
        "accounting_framework": _text_out(
            latest_text(session, engagement_id, "accounting_framework")
        ),
        "report_date": _text_out(latest_text(session, engagement_id, "report_date")),
        # Typed by the auditor: the app assumes and works out none of them.
        **{
            kind: _text_out(latest_text(session, engagement_id, kind))
            for kind in (
                "materiality",
                "performance_materiality",
                "risk_assessment",
                "sa705_impact",
            )
        },
        "ageing_method": list(AGE_METHOD),
        "scope": _text_out(latest_text(session, engagement_id, "scope")),
        "objective": {"objective": OBJECTIVE, "standards": STANDARDS},
        # Sections 3 (planning) and 10 (completion), as the auditor recorded them.
        "phases": phases,
        "tie_out": checks,
        "disclosures": read_disclosures(session, engagement_id).model_dump(mode="json"),
        "procedures": cards,
        "ageing": {
            "citation": AGEING_CITATION,
            # Every customer, both years: shown above the ageing totals (L-06).
            "customer_summary": {
                "years": parties["years"],
                "customers": parties["customers"],
            },
            "operational": operational,
            "statutory": statutory,
            # Concentration: the customers with the largest current-year balances.
            "top_customers": parties["customers"][:TOP_CUSTOMERS],
            "share_rule_status": parties["share_rule_status"],
            "over_three_years": [f for f in flags["exceptions"] if f["code"] == "E06"],
        },
        "confirmations": {
            "note": CONFIRMATION_NOTE,
            "reporting_date": confirmations["reporting_date"],
            "summary": confirmations["summary"],
            "customers": [c for c in confirmations["customers"] if c["confirmation"]],
        },
        "exceptions": {
            "counts": flags["counts"],
            "items": flags["exceptions"],
            "other": [
                item.model_dump(mode="json")
                for item in other_exceptions(session, engagement_id, worked_out)
            ],
        },
        "register": register,
        "conclusion": conclusion,
        # For the conclusion section, in the auditor's own words.
        **{
            kind: _text_out(latest_text(session, engagement_id, kind))
            for kind in ("significant_matters", "discussions", "inconsistencies")
        },
        "not_decided": NOT_DECIDED,
    }
    content["review_attention"] = review_attention(content)
    content["automatic_procedures"] = automatic_procedures(content)
    content["open_items"] = _open_items(content)
    return content


def content_hash(content: dict[str, Any]) -> str:
    packed = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(packed.encode("utf-8")).hexdigest()


def signature_rows(session: Session, engagement_id: uuid.UUID) -> list[PaperSignature]:
    """Newest first."""
    return list(
        session.scalars(
            select(PaperSignature)
            .where(PaperSignature.engagement_id == engagement_id)
            .order_by(PaperSignature.id.desc())
        )
    )


def signature_out(row: PaperSignature) -> SignatureOut:
    return SignatureOut.model_validate(
        {
            "id": row.id,
            "action": row.action,
            "name": row.name,
            "identity": NAME_NOTE,
            "note": row.note,
            "reviewed": row.reviewed,
            "content_hash": row.content_hash,
            "prepared_id": row.prepared_id,
            "signed_at": row.created_at,
        }
    )


def state_of(signatures: list[PaperSignature], current_hash: str) -> PaperState:
    """``signatures`` newest first."""
    if not signatures:
        return "draft"
    last = signatures[0]
    if last.action in ("returned", "quality_returned", "unlocked"):
        return last.action  # type: ignore[return-value]
    if last.content_hash != current_hash:
        done = last.action in ("approved", "quality_approved")
        return "changed_since_approved" if done else "changed_since_signed"
    return last.action if last.action in ("approved", "quality_approved") else "signed"  # type: ignore[return-value]


def check_text_room(session: Session, engagement_id: uuid.UUID, kind: str) -> None:
    saved = session.scalar(
        select(func.count())
        .select_from(PaperText)
        .where(PaperText.engagement_id == engagement_id, PaperText.kind == kind)
    )
    if (saved or 0) >= MAX_TEXT_VERSIONS:
        raise Conflict(f"The {kind} has reached {MAX_TEXT_VERSIONS} saved versions.")


def save_text(session: Session, engagement_id: uuid.UUID, data: TextSave) -> None:
    get_engagement(session, engagement_id, lock=True)
    check_text_room(session, engagement_id, data.kind)
    session.add(
        PaperText(
            engagement_id=engagement_id,
            kind=data.kind,
            body=data.body,
            source="auditor",
            saved_by=data.saved_by,
        )
    )
    session.flush()


def sign_as_preparer(session: Session, engagement_id: uuid.UUID, data: SignRequest) -> None:
    # The lock holds back other changes while the paper is read and saved.
    get_engagement(session, engagement_id, lock=True, signing=True)
    if not data.confirm:
        raise Conflict("Tick the box to confirm that you are signing this paper.")
    content = build_content(session, engagement_id)
    current = content_hash(content)
    if data.content_hash != current:
        raise Conflict("The paper has changed since you opened it. Read it again before signing.")
    stopped = blockers(content)
    if stopped:
        raise Conflict(" ".join(stopped))
    if content["open_items"] and not data.acknowledge_open_items:
        raise Conflict("Tick the box to show that you have seen the unfinished items.")
    # A tick is not enough for pending matters: say what you concluded about them.
    if content["open_items"] and not data.evaluation:
        raise Conflict("Write your evaluation of the pending matters before signing.")
    signatures = signature_rows(session, engagement_id)
    if len(signatures) >= MAX_SIGNATURES:
        raise Conflict(f"This paper has reached {MAX_SIGNATURES} signature records.")
    if signatures and state_of(signatures, current) in ("signed", "approved", "quality_approved"):
        raise Conflict("This version of the paper is already signed.")
    session.add(
        PaperSignature(
            engagement_id=engagement_id,
            action="prepared",
            name=data.name,
            note=data.evaluation,
            content_hash=current,
            snapshot=content,
        )
    )
    session.flush()


def same_person(first: str, second: str) -> bool:
    """Whether two typed names read the same. It cannot tell whether two people typed them."""

    def plain(name: str) -> str:
        return " ".join(name.split()).casefold()

    return plain(first) == plain(second)


def review(session: Session, engagement_id: uuid.UUID, data: ReviewRequest) -> None:
    get_engagement(session, engagement_id, lock=True, signing=True)
    if not data.confirm:
        raise Conflict("Tick the box to confirm your review.")
    signatures = signature_rows(session, engagement_id)
    if not signatures or signatures[0].action != "prepared" or signatures[0].id != data.prepared_id:
        raise Conflict("There is no signature waiting for this review. Reload the paper.")
    prepared = signatures[0]
    if same_person(prepared.name, data.name):
        raise Conflict("The reviewer's name must differ from the preparer's name.")
    # A changed or blocked paper can be returned, but not approved.
    if data.decision == "approved":
        content = build_content(session, engagement_id)
        stopped = blockers(content)
        if stopped:
            raise Conflict("This paper cannot be approved. " + " ".join(stopped))
        if content_hash(content) != prepared.content_hash:
            raise Conflict(
                "The paper has changed since it was signed. The preparer must sign it again."
            )
    # SA 230: who reviewed, when, and how far. The first two are recorded anyway.
    if data.decision == "approved" and not data.reviewed:
        raise Conflict("Write what you reviewed before approving.")
    pending = (prepared.snapshot or {}).get("open_items")
    if data.decision == "approved" and pending and not data.note:
        raise Conflict(
            "Matters are pending: write a review note saying why the paper can be approved."
        )
    session.add(
        PaperSignature(
            engagement_id=engagement_id,
            action=data.decision,
            name=data.name,
            note=data.note,
            reviewed=data.reviewed or None,
            content_hash=prepared.content_hash,
            prepared_id=prepared.id,
        )
    )
    session.flush()


def quality_review(session: Session, engagement_id: uuid.UUID, data: QualityRequest) -> None:
    """The quality reviewer's step, after the reviewer approved (DEC-43). Their name must
    differ from the preparer's and the reviewer's. Like the reviewer, they can approve only
    a paper that nothing blocks."""
    get_engagement(session, engagement_id, lock=True, signing=True)
    if not data.confirm:
        raise Conflict("Tick the box to confirm your review.")
    signatures = signature_rows(session, engagement_id)
    newest = signatures[0] if signatures else None
    if newest is None or newest.action != "approved" or newest.id != data.approved_id:
        raise Conflict("There is no approval waiting for a quality review. Reload the paper.")
    prepared = next(s for s in signatures if s.id == newest.prepared_id)
    if same_person(prepared.name, data.name) or same_person(newest.name, data.name):
        raise Conflict(
            "The quality reviewer's name must differ from the preparer's and the reviewer's."
        )
    if data.decision == "approved":
        content = build_content(session, engagement_id)
        stopped = blockers(content)
        if stopped:
            raise Conflict("This paper cannot be approved. " + " ".join(stopped))
        if content_hash(content) != newest.content_hash:
            raise Conflict("The paper has changed since it was approved. It must be signed again.")
        if not data.reviewed:
            raise Conflict("Write what you reviewed before approving.")
    session.add(
        PaperSignature(
            engagement_id=engagement_id,
            action="quality_approved" if data.decision == "approved" else "quality_returned",
            name=data.name,
            note=data.note,
            reviewed=data.reviewed or None,
            content_hash=newest.content_hash,
            prepared_id=newest.id,
        )
    )
    session.flush()


def unlock(session: Session, engagement_id: uuid.UUID, data: UnlockRequest) -> None:
    """Reopens an approved paper so figures can be changed. Kept with a name, a reason and
    the time, so the signed copy and its signatures stay as they were. The preparer must
    sign again afterwards."""
    get_engagement(session, engagement_id, lock=True, signing=True)
    if not data.confirm:
        raise Conflict("Tick the box to confirm that you are unlocking this paper.")
    signatures = signature_rows(session, engagement_id)
    if not signatures or signatures[0].action not in LOCKING_ACTIONS:
        raise Conflict("The paper is not locked.")
    session.add(
        PaperSignature(
            engagement_id=engagement_id,
            action="unlocked",
            name=data.name,
            note=data.reason,
            content_hash=signatures[0].content_hash,
            prepared_id=signatures[0].id,
        )
    )
    session.flush()


def signed_version(
    session: Session, engagement_id: uuid.UUID
) -> tuple[dict[str, Any], list[PaperSignature]]:
    """The latest paper the preparer signed, with that signature and its review."""
    get_engagement(session, engagement_id)
    signatures = signature_rows(session, engagement_id)
    for row in signatures:
        if row.action == "prepared" and row.snapshot is not None:
            if content_hash(row.snapshot) != row.content_hash:
                raise Conflict(
                    "The saved signed copy no longer matches its fingerprint. Do not rely on it."
                )
            # The signature, the review of it, and any quality review or unlock after that.
            chain = {row.id}
            for later in reversed(signatures):
                if later.prepared_id in chain:
                    chain.add(later.id)
            belonging = [s for s in signatures if s.id in chain]
            return row.snapshot, belonging
    raise NotFound("The paper has not been signed yet.")
