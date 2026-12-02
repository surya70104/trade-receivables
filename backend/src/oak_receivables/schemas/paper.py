"""Requests and responses for procedure cards, evidence and the working paper."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    StrictBool,
    StringConstraints,
    model_validator,
)

from oak_receivables.services.values import FIRST_YEAR, LAST_YEAR, read_amount

NAME_NOTE = "Name typed, identity not checked"


def _storable(value: str) -> str:
    if "\x00" in value:
        raise ValueError("contains a character that cannot be stored")
    return value


def _words(longest: int, shortest: int = 1) -> Any:
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=shortest, max_length=longest),
        AfterValidator(_storable),
    ]


# A person's name, as typed. Nothing checks who typed it.
PersonName = _words(100)
Title = _words(200)
Short = _words(2000)
Long = _words(5000)
OptionalLong = _words(5000, 0)
OptionalShort = _words(2000, 0)
Body = _words(20000)

Outcome = Literal["no_exception", "exception", "not_completed"]
TextKind = Literal[
    "scope",
    "conclusion",
    "accounting_framework",
    "report_date",
    "significant_matters",
    "discussions",
    "inconsistencies",
    "materiality",
    "performance_materiality",
    "risk_assessment",
    "sa705_impact",
]
MAX_FRAMEWORK_CHARACTERS = 200


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProcedureSave(_Input):
    title: Title  # type: ignore[valid-type]
    objective: Short  # type: ignore[valid-type]
    work_done: Long  # type: ignore[valid-type]
    finding: OptionalLong = ""  # type: ignore[valid-type]
    outcome: Outcome
    done_by: PersonName  # type: ignore[valid-type]
    test_date: date
    evidence_examined: Long  # type: ignore[valid-type]
    # The standard the test follows, in the auditor's words. The app does not check it.
    standard: Title  # type: ignore[valid-type]
    withdrawn: StrictBool = False

    @model_validator(mode="after")
    def _exception_needs_finding(self) -> ProcedureSave:
        if self.outcome == "exception" and not self.finding:
            raise ValueError("say what was found when you record an exception")
        return self


class EvidenceOut(BaseModel):
    id: uuid.UUID
    file_name: str
    size: int
    sha256: str
    added_by: str
    added_at: datetime


class ProcedureVersionOut(BaseModel):
    title: str
    objective: str
    work_done: str
    finding: str
    outcome: Outcome
    withdrawn: bool
    done_by: str
    # None only on versions saved before these were recorded.
    test_date: date | None
    evidence_examined: str | None
    standard: str | None = None
    saved_at: datetime


class ProcedureOut(BaseModel):
    id: uuid.UUID
    number: int
    current: ProcedureVersionOut
    # Newest first; the first one is the current one.
    history: list[ProcedureVersionOut]
    evidence: list[EvidenceOut]


class ProcedureList(BaseModel):
    procedures: list[ProcedureOut]


class TextSave(_Input):
    kind: TextKind
    body: Body  # type: ignore[valid-type]
    saved_by: PersonName  # type: ignore[valid-type]

    @model_validator(mode="after")
    def _fits_its_kind(self) -> TextSave:
        if self.kind == "accounting_framework" and len(self.body) > MAX_FRAMEWORK_CHARACTERS:
            raise ValueError(f"use up to {MAX_FRAMEWORK_CHARACTERS} characters")
        if self.kind in ("materiality", "performance_materiality"):
            try:
                amount = read_amount(self.body)
            except ValueError:
                raise ValueError("give an amount in rupees, with up to 2 decimals") from None
            if amount <= 0:
                raise ValueError("the amount must be more than zero")
        if self.kind == "report_date":
            try:
                given = date.fromisoformat(self.body)
            except ValueError:
                raise ValueError("give the report date as YYYY-MM-DD") from None
            if not FIRST_YEAR <= given.year <= LAST_YEAR or self.body != given.isoformat():
                raise ValueError("give the report date as YYYY-MM-DD, from 1900 to 2100")
        return self


class AiDraftRequest(_Input):
    requested_by: PersonName  # type: ignore[valid-type]
    # The user has seen what will be sent and asks for it to be sent.
    confirm_send: StrictBool


class SignRequest(_Input):
    name: PersonName  # type: ignore[valid-type]
    # The version of the paper the signer was looking at.
    content_hash: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    confirm: StrictBool
    acknowledge_open_items: StrictBool = False
    # Needed when matters are pending: what the preparer concluded about them.
    evaluation: OptionalShort = ""  # type: ignore[valid-type]


class ReviewRequest(_Input):
    prepared_id: int
    name: PersonName  # type: ignore[valid-type]
    decision: Literal["approved", "returned"]
    note: OptionalShort = ""  # type: ignore[valid-type]
    # What the reviewer reviewed. Needed to approve.
    reviewed: OptionalShort = ""  # type: ignore[valid-type]
    confirm: StrictBool

    @model_validator(mode="after")
    def _return_needs_note(self) -> ReviewRequest:
        if self.decision == "returned" and not self.note:
            raise ValueError("say why you are returning the paper")
        return self


class QualityRequest(_Input):
    """The quality reviewer, after the reviewer has approved."""

    # The reviewer's approval this acts on.
    approved_id: int
    name: PersonName  # type: ignore[valid-type]
    decision: Literal["approved", "returned"]
    note: OptionalShort = ""  # type: ignore[valid-type]
    # What the quality reviewer reviewed. Needed to approve.
    reviewed: OptionalShort = ""  # type: ignore[valid-type]
    confirm: StrictBool

    @model_validator(mode="after")
    def _return_needs_note(self) -> QualityRequest:
        if self.decision == "returned" and not self.note:
            raise ValueError("say why you are returning the paper")
        return self


class UnlockRequest(_Input):
    """Reopening an approved paper. The reason is kept with the name and the time."""

    name: PersonName  # type: ignore[valid-type]
    reason: OptionalShort  # type: ignore[valid-type]
    confirm: StrictBool

    @model_validator(mode="after")
    def _needs_a_reason(self) -> UnlockRequest:
        if not self.reason:
            raise ValueError("say why the paper is being unlocked")
        return self


class SignatureOut(BaseModel):
    id: int
    action: Literal[
        "prepared", "approved", "returned", "quality_approved", "quality_returned", "unlocked"
    ]
    name: str
    identity: str = NAME_NOTE
    note: str
    reviewed: str | None = None
    content_hash: str
    prepared_id: int | None
    signed_at: datetime


PaperState = Literal[
    "draft",
    "signed",
    "approved",
    "returned",
    "quality_approved",
    "quality_returned",
    "unlocked",
    "changed_since_signed",
    "changed_since_approved",
]


class AiState(BaseModel):
    # "local": the model on this computer. "claude": an outside paid service.
    provider: Literal["local", "claude"] = "claude"
    available: bool
    model: str
    reason: str | None


class PaperOut(BaseModel):
    state: PaperState
    content: dict[str, Any]
    content_hash: str
    # What stops the preparer signing.
    blockers: list[str]
    # Newest first.
    signatures: list[SignatureOut]
    ai: AiState


class AiPreview(BaseModel):
    ai: AiState
    # Exactly what would be sent: the instructions and the figures.
    instructions: str
    data: dict[str, Any]
