"""Saving and reading the planning and completion sections (DEC-45).

Each save adds a new version; nothing is changed or deleted. A section saved "in progress" may
be part-filled. "Done" needs every required answer. The answers are checked here, field by
field, against services.audit_section_fields. Materiality and the overall risk assessment are
also kept as the working paper's own text records, so the two always agree."""

from __future__ import annotations

import re
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from oak_receivables.errors import BadRequest, Conflict, NotFound
from oak_receivables.limits import MAX_TEXT_VERSIONS
from oak_receivables.models import AuditSectionRecord, PaperText
from oak_receivables.schemas.audit_sections import (
    CurrentOut,
    FieldOut,
    SectionList,
    SectionOut,
    SectionSave,
    VersionOut,
)
from oak_receivables.services.audit_section_fields import (
    BY_KEY,
    MIRRORED,
    RISK_LEVELS,
    SECTIONS,
    Field,
    Section,
)
from oak_receivables.services.engagements import get_engagement, periods_of
from oak_receivables.services.paper_pdf import day, money
from oak_receivables.services.values import FIRST_YEAR, LAST_YEAR, read_amount

NOTE = (
    "Entered by the auditor. The app records these answers and checks that they are complete; "
    "it decides nothing. The wording follows the Standards on Auditing named on each section "
    "and is not confirmed by a CA."
)
SHORT = 200
LONG = 5000
PERCENT = re.compile(r"^\d{1,3}(\.\d{1,2})?$")
WHOLE = re.compile(r"^\d{1,7}$")
LEVELS = {value for value, _ in RISK_LEVELS}


def _refuse(item: Field, problem: str) -> BadRequest:
    return BadRequest(f"Nothing was saved. {item.label}: {problem}.")


def _words(item: Field, value: Any, longest: int) -> str:
    if not isinstance(value, str):
        raise _refuse(item, "give text")
    text = value.strip()
    if "\x00" in text:
        raise _refuse(item, "contains a character that cannot be stored")
    if len(text) > longest:
        raise _refuse(item, f"use up to {longest} characters")
    return text


def _clean(item: Field, value: Any) -> Any:
    """The answer as it is stored, or None when nothing was given."""
    if value is None:
        return None
    if item.kind == "tick":
        if not isinstance(value, bool):
            raise _refuse(item, "tick or untick it")
        return True if value else None
    if item.kind == "risk":
        if not isinstance(value, dict) or set(value) - {"level", "response"}:
            raise _refuse(item, "give a risk level and a planned response")
        level = _words(item, value.get("level") or "", SHORT)
        response = _words(item, value.get("response") or "", LONG)
        if level and level not in LEVELS:
            raise _refuse(item, "choose low, medium or high")
        return {"level": level, "response": response} if level or response else None
    text = _words(item, value, LONG if item.kind == "long" else SHORT)
    if not text:
        return None
    if item.kind == "yes_no" and text not in ("yes", "no"):
        raise _refuse(item, "choose yes or no")
    if item.kind == "choice" and text not in {v for v, _ in item.options}:
        raise _refuse(item, "choose one of the listed answers")
    if item.kind == "date":
        try:
            given = date.fromisoformat(text)
        except ValueError:
            raise _refuse(item, "give the date as YYYY-MM-DD") from None
        if text != given.isoformat() or not FIRST_YEAR <= given.year <= LAST_YEAR:
            raise _refuse(item, "give the date as YYYY-MM-DD")
    if item.kind == "amount":
        try:
            amount = read_amount(text)
        except ValueError as problem:
            raise _refuse(item, str(problem)) from None
        if amount < 0:
            raise _refuse(item, "cannot be negative")
        return f"{amount:.2f}"
    if item.kind == "percent":
        if not PERCENT.fullmatch(text) or not Decimal(0) < Decimal(text) <= Decimal(100):
            raise _refuse(item, "give a percentage above 0 and up to 100, with up to 2 decimals")
    if item.kind == "number" and not WHOLE.fullmatch(text):
        raise _refuse(item, "give a whole number")
    return text


def _missing(section: Section, answers: dict[str, Any]) -> list[str]:
    missing = []
    for item in section.fields:
        needed = item.required or (
            item.required_if is not None and answers.get(item.required_if[0]) == item.required_if[1]
        )
        given = answers.get(item.key)
        if item.kind == "risk" and given is not None:
            given = given if given["level"] and given["response"] else None
        if needed and given is None:
            missing.append(item.label)
    return missing


def _money(answers: dict[str, Any], key: str) -> Decimal | None:
    value = answers.get(key)
    try:
        return None if value is None else Decimal(value)
    except InvalidOperation:  # pragma: no cover - stored values are already checked
        return None


def _day(answers: dict[str, Any], key: str) -> date | None:
    value = answers.get(key)
    return None if value is None else date.fromisoformat(value)


def _agree(section: Section, answers: dict[str, Any], year_end: date) -> None:
    """Answers that cannot all be true together. Checked only when both are given."""
    problems: list[str] = []
    if section.key == "materiality":
        overall, performance = _money(answers, "overall"), _money(answers, "performance")
        trivial = _money(answers, "trivial")
        for amount, label in ((overall, "Materiality"), (performance, "Performance materiality")):
            if amount is not None and amount <= 0:
                problems.append(f"{label} must be more than zero")
        if overall is not None and performance is not None and performance > overall:
            problems.append("Performance materiality cannot be more than materiality")
        if trivial is not None and performance is not None and trivial >= performance:
            problems.append("The clearly trivial threshold must be below performance materiality")
    if section.key == "engagement_letter":
        sent, accepted = _day(answers, "date_sent"), _day(answers, "date_accepted")
        if sent and accepted and accepted < sent:
            problems.append("The letter cannot be signed by the client before it was sent")
    if section.key == "subsequent_receipts":
        start, end = _day(answers, "period_from"), _day(answers, "period_to")
        if start and start <= year_end:
            problems.append("Receipts examined must start after the year-end")
        if start and end and end < start:
            problems.append("The end of the period cannot be before its start")
    if section.key == "representation":
        dated = _day(answers, "letter_date")
        if dated and dated <= year_end:
            problems.append("The representation letter must be dated after the year-end")
    if problems:
        raise BadRequest("Nothing was saved. " + ". ".join(problems) + ".")


def _rows(session: Session, engagement_id: uuid.UUID) -> dict[str, list[AuditSectionRecord]]:
    found: dict[str, list[AuditSectionRecord]] = {key: [] for key in BY_KEY}
    for row in session.scalars(
        select(AuditSectionRecord)
        .where(AuditSectionRecord.engagement_id == engagement_id)
        .order_by(AuditSectionRecord.id.desc())
    ):
        found.setdefault(row.section, []).append(row)
    return found


def _paper_texts(session: Session, engagement_id: uuid.UUID) -> dict[str, str]:
    kinds = set(MIRRORED.values())
    latest: dict[str, str] = {}
    for row in session.scalars(
        select(PaperText)
        .where(PaperText.engagement_id == engagement_id, PaperText.kind.in_(kinds))
        .order_by(PaperText.id)
    ):
        latest[row.kind] = row.body  # the newest wins
    return latest


def _with_paper(section: Section, answers: dict[str, Any], texts: dict[str, str]) -> dict[str, Any]:
    """The answers, with materiality and the overall risk taken from the paper's own record."""
    merged = dict(answers)
    for (key, name), kind in MIRRORED.items():
        if key == section.key and kind in texts:
            merged[name] = texts[kind]
    return merged


def _section_out(
    section: Section, rows: list[AuditSectionRecord], texts: dict[str, str]
) -> SectionOut:
    newest = rows[0] if rows else None
    mirrored = _with_paper(section, newest.answers if newest else {}, texts)
    current = None
    if newest is not None:
        current = CurrentOut(
            status=newest.status,
            recorded_by=newest.recorded_by,
            recorded_at=newest.created_at,
            answers=mirrored,
        )
    return SectionOut(
        key=section.key,
        phase=section.phase,
        title=section.title,
        standard=section.standard,
        purpose=section.purpose,
        fields=[
            FieldOut(
                key=f.key,
                label=f.label,
                kind=f.kind,
                required=f.required,
                help=f.help,
                options=list(f.options),
                required_if=f.required_if,
            )
            for f in section.fields
        ],
        current=current,
        history=[
            VersionOut(
                status=row.status,
                recorded_by=row.recorded_by,
                recorded_at=row.created_at,
            )
            for row in rows
        ],
    )


def read_sections(session: Session, engagement_id: uuid.UUID) -> SectionList:
    get_engagement(session, engagement_id)
    rows = _rows(session, engagement_id)
    texts = _paper_texts(session, engagement_id)
    listed = []
    for section in SECTIONS:
        out = _section_out(section, rows[section.key], texts)
        if out.current is None:
            # Materiality or risk typed on the working paper earlier shows as a starting point.
            start = _with_paper(section, {}, texts)
            if start:
                out = out.model_copy(update={"starting_answers": start})
        listed.append(out)
    return SectionList(note=NOTE, sections=listed)


def save_section(session: Session, engagement_id: uuid.UUID, key: str, data: SectionSave) -> None:
    section = BY_KEY.get(key)
    if section is None:
        raise NotFound("There is no such section.")
    get_engagement(session, engagement_id, lock=True)
    known = {f.key: f for f in section.fields}
    unknown = sorted(set(data.answers) - set(known))
    if unknown:
        raise BadRequest(f"Nothing was saved. This section has no answer called {unknown[0]}.")
    answers = {}
    for name, value in data.answers.items():
        cleaned = _clean(known[name], value)
        if cleaned is not None:
            answers[name] = cleaned
    year_end = periods_of(session, engagement_id)["current"].reporting_date
    _agree(section, answers, year_end)
    if data.status == "done":
        missing = _missing(section, answers)
        if missing:
            raise BadRequest(
                "Nothing was saved. To mark this section done, answer: " + "; ".join(missing) + "."
            )
    saved = session.scalar(
        select(func.count())
        .select_from(AuditSectionRecord)
        .where(
            AuditSectionRecord.engagement_id == engagement_id,
            AuditSectionRecord.section == key,
        )
    )
    if (saved or 0) >= MAX_TEXT_VERSIONS:
        raise Conflict(f"This section has reached {MAX_TEXT_VERSIONS} saved versions.")
    texts = _paper_texts(session, engagement_id)
    for (owner, name), kind in MIRRORED.items():
        value = answers.get(name)
        if owner == key and value is not None and texts.get(kind) != value:
            session.add(
                PaperText(
                    engagement_id=engagement_id,
                    kind=kind,
                    body=value,
                    source="auditor",
                    saved_by=data.recorded_by,
                )
            )
    session.add(
        AuditSectionRecord(
            engagement_id=engagement_id,
            section=key,
            status=data.status,
            answers=answers,
            recorded_by=data.recorded_by,
        )
    )
    session.flush()


# ---- for the working paper ---------------------------------------------------------------


def _shown(item: Field, value: Any) -> str:
    if value is None:
        return "Not answered"
    if item.kind == "tick":
        return "Yes"
    if item.kind == "yes_no":
        return "Yes" if value == "yes" else "No"
    if item.kind == "choice":
        return str(dict(item.options).get(value, value))
    if item.kind == "risk":
        level = dict(RISK_LEVELS).get(value["level"], "Not assessed")
        return f"{level} risk. Planned response: {value['response'] or 'not recorded'}"
    if item.kind == "percent":
        return f"{value}%"
    if item.kind == "amount":
        return money(value)
    if item.kind == "date":
        return day(value)
    return str(value)


def _plain_label(item: Field) -> str:
    """The question as printed: the answer itself shows rupees or a percentage."""
    return item.label.removesuffix(" (₹)").removesuffix(" (%)")


def paper_part(session: Session, engagement_id: uuid.UUID) -> dict[str, Any]:
    """The sections as the working paper prints them, split by phase. The same saved data
    always gives the same result."""
    rows = _rows(session, engagement_id)
    texts = _paper_texts(session, engagement_id)
    part: dict[str, list[dict[str, Any]]] = {"planning": [], "completion": []}
    for section in SECTIONS:
        newest = rows[section.key][0] if rows[section.key] else None
        answers = _with_paper(section, newest.answers if newest else {}, texts)
        part[section.phase].append(
            {
                "key": section.key,
                "title": section.title,
                "standard": section.standard,
                "status": newest.status if newest else "not_started",
                "recorded_by": newest.recorded_by if newest else None,
                "recorded_at": newest.created_at.isoformat() if newest else None,
                "lines": [
                    [_plain_label(item), _shown(item, answers.get(item.key))]
                    for item in section.fields
                    if answers.get(item.key) is not None or item.required
                ],
                "declined": section.key == "acceptance" and answers.get("decision") == "decline",
            }
        )
    return part


def open_items(part: dict[str, Any]) -> list[str]:
    found = []
    for phase in ("planning", "completion"):
        for section in part.get(phase, []):
            if section["status"] != "done":
                found.append(f"{section['title']} is not marked done")
            if section.get("declined"):
                found.append("Engagement acceptance records a decision to decline")
    return found
