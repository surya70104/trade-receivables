"""Requests and responses for the planning and completion sections (DEC-45)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator

from oak_receivables.schemas.names import RecorderName

SectionStatus = Literal["in_progress", "done"]


class SectionSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Checked field by field against the section's own list (services.audit_sections).
    answers: dict[str, Any]
    status: SectionStatus
    recorded_by: RecorderName

    @field_validator("recorded_by")
    @classmethod
    def _storable(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("contains a character that cannot be stored")
        return value


class FieldOut(BaseModel):
    key: str
    label: str
    kind: str
    required: bool
    help: str
    options: list[tuple[str, str]]
    required_if: tuple[str, str] | None


class VersionOut(BaseModel):
    status: SectionStatus
    recorded_by: str
    recorded_at: datetime


class CurrentOut(VersionOut):
    answers: dict[str, Any]


class SectionOut(BaseModel):
    key: str
    phase: Literal["planning", "completion"]
    title: str
    standard: str
    purpose: str
    fields: list[FieldOut]
    # None until the section is first saved.
    current: CurrentOut | None
    # Newest first.
    history: list[VersionOut]
    # Before the first save: answers already typed on the working paper (materiality, risk).
    starting_answers: dict[str, Any] | None = None


class SectionList(BaseModel):
    note: str
    sections: list[SectionOut]
