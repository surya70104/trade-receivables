"""Procedure cards and the evidence files attached to them (stage 7, DEC-28).

Evidence is kept in the database exactly as received, with its SHA-256 fingerprint. The type
check looks at the start of the file only; files are NOT scanned for viruses."""

from __future__ import annotations

import hashlib
import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from oak_receivables.errors import BadRequest, Conflict, NotFound
from oak_receivables.limits import MAX_CARD_VERSIONS, MAX_EVIDENCE_BYTES_PER_ENGAGEMENT
from oak_receivables.models import EvidenceFile, ProcedureCard, ProcedureVersion
from oak_receivables.schemas.paper import (
    EvidenceOut,
    ProcedureList,
    ProcedureOut,
    ProcedureSave,
    ProcedureVersionOut,
)
from oak_receivables.services.engagements import get_engagement
from oak_receivables.services.uploads import safe_file_name

MAX_EVIDENCE_BYTES = 5 * 1024 * 1024
MAX_FILES_PER_CARD = 20
MAX_CARDS = 500

# File ending -> how the file must begin. None means it must be plain UTF-8 text.
KINDS: dict[str, tuple[bytes, ...] | None] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".xlsx": (b"PK\x03\x04",),
    ".docx": (b"PK\x03\x04",),
    ".csv": None,
    ".txt": None,
}


def check_evidence(name: str, data: bytes) -> None:
    ending = "." + name.rsplit(".", 1)[-1].casefold() if "." in name else ""
    if ending not in KINDS:
        raise BadRequest(f"This file type is not accepted. Accepted: {', '.join(KINDS)}.")
    if not data:
        raise BadRequest("The file is empty.")
    if len(data) > MAX_EVIDENCE_BYTES:
        raise BadRequest("The file is larger than 5 MB.")
    starts = KINDS[ending]
    if starts is not None:
        if not data.startswith(starts):
            raise BadRequest("The file's content does not match its ending.")
        return
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise BadRequest("A text or CSV file must be saved as UTF-8.") from None
    if "\x00" in text:
        raise BadRequest("The file's content does not match its ending.")


def _version_out(row: ProcedureVersion) -> ProcedureVersionOut:
    return ProcedureVersionOut.model_validate(
        {
            "title": row.title,
            "objective": row.objective,
            "work_done": row.work_done,
            "finding": row.finding,
            "outcome": row.outcome,
            "withdrawn": row.withdrawn,
            "done_by": row.done_by,
            "test_date": row.test_date,
            "evidence_examined": row.evidence_examined,
            "standard": row.standard,
            "saved_at": row.created_at,
        }
    )


def _evidence_out(row: EvidenceFile) -> EvidenceOut:
    return EvidenceOut(
        id=row.id,
        file_name=row.file_name,
        size=row.size,
        sha256=row.sha256,
        added_by=row.added_by,
        added_at=row.created_at,
    )


def _cards_out(session: Session, cards: list[ProcedureCard]) -> list[ProcedureOut]:
    ids = [card.id for card in cards]
    versions: dict[uuid.UUID, list[ProcedureVersionOut]] = {i: [] for i in ids}
    evidence: dict[uuid.UUID, list[EvidenceOut]] = {i: [] for i in ids}
    if ids:
        for version in session.scalars(
            select(ProcedureVersion)
            .where(ProcedureVersion.card_id.in_(ids))
            .order_by(ProcedureVersion.id.desc())
        ):
            versions[version.card_id].append(_version_out(version))
        for file in session.scalars(
            select(EvidenceFile)
            .where(EvidenceFile.card_id.in_(ids))
            .order_by(EvidenceFile.created_at, EvidenceFile.id)
        ):
            evidence[file.card_id].append(_evidence_out(file))
    return [
        ProcedureOut(
            id=card.id,
            number=card.number,
            current=versions[card.id][0],
            history=versions[card.id],
            evidence=evidence[card.id],
        )
        for card in cards
    ]


def list_procedures(session: Session, engagement_id: uuid.UUID) -> ProcedureList:
    get_engagement(session, engagement_id)
    cards = list(
        session.scalars(
            select(ProcedureCard)
            .where(ProcedureCard.engagement_id == engagement_id)
            .order_by(ProcedureCard.number)
        )
    )
    return ProcedureList(procedures=_cards_out(session, cards))


def _card_of(session: Session, engagement_id: uuid.UUID, card_id: uuid.UUID) -> ProcedureCard:
    card = session.scalars(
        select(ProcedureCard).where(
            ProcedureCard.id == card_id, ProcedureCard.engagement_id == engagement_id
        )
    ).one_or_none()
    if card is None:
        raise NotFound("There is no such procedure card in this engagement.")
    return card


def _add_version(session: Session, card: ProcedureCard, data: ProcedureSave) -> None:
    # "Today" is this computer's date.
    if data.test_date > date.today():
        raise BadRequest("The test date cannot be in the future.")
    session.add(ProcedureVersion(card_id=card.id, **data.model_dump()))
    session.flush()


def add_procedure(session: Session, engagement_id: uuid.UUID, data: ProcedureSave) -> ProcedureOut:
    # The lock stops two new cards taking the same number.
    get_engagement(session, engagement_id, lock=True)
    if data.withdrawn:
        raise BadRequest("A new card cannot start as removed.")
    last = session.scalar(
        select(func.max(ProcedureCard.number)).where(ProcedureCard.engagement_id == engagement_id)
    )
    if (last or 0) >= MAX_CARDS:
        raise Conflict(f"An engagement can have up to {MAX_CARDS} procedure cards.")
    card = ProcedureCard(engagement_id=engagement_id, number=(last or 0) + 1)
    session.add(card)
    session.flush()
    _add_version(session, card, data)
    return _cards_out(session, [card])[0]


def change_procedure(
    session: Session, engagement_id: uuid.UUID, card_id: uuid.UUID, data: ProcedureSave
) -> ProcedureOut:
    get_engagement(session, engagement_id, lock=True)
    card = _card_of(session, engagement_id, card_id)
    versions = session.scalar(
        select(func.count())
        .select_from(ProcedureVersion)
        .where(ProcedureVersion.card_id == card.id)
    )
    if (versions or 0) >= MAX_CARD_VERSIONS:
        raise Conflict(f"This card has reached {MAX_CARD_VERSIONS} saved versions.")
    _add_version(session, card, data)
    return _cards_out(session, [card])[0]


def add_evidence(
    session: Session,
    engagement_id: uuid.UUID,
    card_id: uuid.UUID,
    file_name: str | None,
    data: bytes,
    added_by: str,
) -> ProcedureOut:
    get_engagement(session, engagement_id, lock=True)
    card = _card_of(session, engagement_id, card_id)
    name = safe_file_name(file_name)
    check_evidence(name, data)
    count = session.scalar(
        select(func.count()).select_from(EvidenceFile).where(EvidenceFile.card_id == card.id)
    )
    if (count or 0) >= MAX_FILES_PER_CARD:
        raise Conflict(f"A card can have up to {MAX_FILES_PER_CARD} files.")
    stored = session.scalar(
        select(func.coalesce(func.sum(EvidenceFile.size), 0))
        .join(ProcedureCard, ProcedureCard.id == EvidenceFile.card_id)
        .where(ProcedureCard.engagement_id == engagement_id)
    )
    if (stored or 0) + len(data) > MAX_EVIDENCE_BYTES_PER_ENGAGEMENT:
        raise Conflict("This engagement has reached its limit of 200 MB of evidence.")
    session.add(
        EvidenceFile(
            card_id=card.id,
            file_name=name,
            size=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            content=data,
            added_by=added_by,
        )
    )
    session.flush()
    return _cards_out(session, [card])[0]


def read_evidence(
    session: Session, engagement_id: uuid.UUID, file_id: uuid.UUID
) -> tuple[str, bytes]:
    row = session.execute(
        select(EvidenceFile.file_name, EvidenceFile.content)
        .join(ProcedureCard, ProcedureCard.id == EvidenceFile.card_id)
        .where(EvidenceFile.id == file_id, ProcedureCard.engagement_id == engagement_id)
    ).one_or_none()
    if row is None:
        raise NotFound("There is no such file in this engagement.")
    return row.file_name, row.content
