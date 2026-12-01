"""Procedure cards, evidence, the working paper, sign-off and export. Provisional.

There is no sign-in: every name is typed and is not checked."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Request, Response, UploadFile

from oak_receivables.api.deps import SessionDep
from oak_receivables.errors import BadRequest, Conflict
from oak_receivables.models import PaperText
from oak_receivables.schemas.paper import (
    AiDraftRequest,
    AiPreview,
    AiState,
    PaperOut,
    ProcedureList,
    ProcedureOut,
    ProcedureSave,
    ReviewRequest,
    SignRequest,
    TextSave,
)
from oak_receivables.services import ai_draft, paper, procedures
from oak_receivables.services.engagements import get_engagement
from oak_receivables.services.paper_pdf import build_pdf
from oak_receivables.services.signoff_blocks import blockers

router = APIRouter()
BASE = "/engagements/{engagement_id}"


def _key(request: Request) -> str | None:
    secret = request.app.state.settings.anthropic_api_key
    return None if secret is None else secret.get_secret_value()


def _paper(session: SessionDep, engagement_id: uuid.UUID, ai: AiState) -> PaperOut:
    content = paper.build_content(session, engagement_id)
    current = paper.content_hash(content)
    signatures = paper.signature_rows(session, engagement_id)
    return PaperOut(
        state=paper.state_of(signatures, current),
        content=content,
        content_hash=current,
        blockers=blockers(content),
        signatures=[paper.signature_out(s) for s in signatures],
        ai=ai,
    )


def _download(data: bytes, name: str, media_type: str) -> Response:
    # "attachment" makes the browser save the file instead of showing it inside the app.
    return Response(
        data,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name, safe='')}"},
    )


@router.get(BASE + "/procedures")
def get_procedures(engagement_id: uuid.UUID, session: SessionDep) -> ProcedureList:
    return procedures.list_procedures(session, engagement_id)


@router.post(BASE + "/procedures", status_code=201)
def add_procedure(
    engagement_id: uuid.UUID, data: ProcedureSave, session: SessionDep
) -> ProcedureOut:
    out = procedures.add_procedure(session, engagement_id, data)
    session.commit()
    return out


@router.post(BASE + "/procedures/{card_id}/versions", status_code=201)
def change_procedure(
    engagement_id: uuid.UUID, card_id: uuid.UUID, data: ProcedureSave, session: SessionDep
) -> ProcedureOut:
    out = procedures.change_procedure(session, engagement_id, card_id, data)
    session.commit()
    return out


@router.post(BASE + "/procedures/{card_id}/evidence", status_code=201)
def add_evidence(
    engagement_id: uuid.UUID,
    card_id: uuid.UUID,
    file: Annotated[UploadFile, File()],
    added_by: Annotated[str, Form()],
    session: SessionDep,
) -> ProcedureOut:
    name = added_by.strip()
    if not name or len(name) > 100 or "\x00" in name:
        raise BadRequest("Type your name (up to 100 characters).")
    # One byte past the limit is enough to know the file is too large.
    data = file.file.read(procedures.MAX_EVIDENCE_BYTES + 1)
    out = procedures.add_evidence(session, engagement_id, card_id, file.filename, data, name)
    session.commit()
    return out


@router.get(BASE + "/evidence/{file_id}", response_class=Response)
def download_evidence(
    engagement_id: uuid.UUID, file_id: uuid.UUID, session: SessionDep
) -> Response:
    name, data = procedures.read_evidence(session, engagement_id, file_id)
    return _download(data, name, "application/octet-stream")


@router.get(BASE + "/paper")
def get_paper(engagement_id: uuid.UUID, request: Request, session: SessionDep) -> PaperOut:
    return _paper(session, engagement_id, ai_draft.ai_state(_key(request)))


@router.post(BASE + "/paper/texts", status_code=201)
def save_text(
    engagement_id: uuid.UUID, data: TextSave, request: Request, session: SessionDep
) -> PaperOut:
    paper.save_text(session, engagement_id, data)
    session.commit()
    return _paper(session, engagement_id, ai_draft.ai_state(_key(request)))


@router.get(BASE + "/paper/ai-preview")
def preview_ai(engagement_id: uuid.UUID, request: Request, session: SessionDep) -> AiPreview:
    content = paper.build_content(session, engagement_id)
    return AiPreview(
        ai=ai_draft.ai_state(_key(request)),
        instructions=ai_draft.INSTRUCTIONS,
        data=ai_draft.figures(content),
    )


@router.post(BASE + "/paper/ai-draft", status_code=201)
def make_ai_draft(
    engagement_id: uuid.UUID, data: AiDraftRequest, request: Request, session: SessionDep
) -> PaperOut:
    key = _key(request)
    if key is None:
        raise Conflict(ai_draft.ai_state(None).reason or "The AI draft is off.")
    if not data.confirm_send:
        raise Conflict("Confirm that the shown figures may be sent to the Claude API.")
    content = paper.build_content(session, engagement_id)
    if not any(content["register"].values()):
        raise Conflict("No bills have been uploaded.")
    figures = ai_draft.figures(content)
    asked_about = paper.content_hash(content)
    paper.check_text_room(session, engagement_id, "conclusion")
    # Do not keep a database transaction open while waiting for the AI.
    session.rollback()
    draft, model = ai_draft.request_draft(key, figures)
    get_engagement(session, engagement_id, lock=True)
    if paper.content_hash(paper.build_content(session, engagement_id)) != asked_about:
        raise Conflict(
            "The paper changed while the AI was writing, so the draft was not saved. "
            "Reload the paper and ask again."
        )
    session.add(
        PaperText(
            engagement_id=engagement_id,
            kind="conclusion",
            body=draft,
            source="ai",
            model=model,
            saved_by=data.requested_by,
        )
    )
    session.commit()
    return _paper(session, engagement_id, ai_draft.ai_state(key))


@router.post(BASE + "/paper/sign", status_code=201)
def sign_paper(
    engagement_id: uuid.UUID, data: SignRequest, request: Request, session: SessionDep
) -> PaperOut:
    paper.sign_as_preparer(session, engagement_id, data)
    session.commit()
    return _paper(session, engagement_id, ai_draft.ai_state(_key(request)))


@router.post(BASE + "/paper/review", status_code=201)
def review_paper(
    engagement_id: uuid.UUID, data: ReviewRequest, request: Request, session: SessionDep
) -> PaperOut:
    paper.review(session, engagement_id, data)
    session.commit()
    return _paper(session, engagement_id, ai_draft.ai_state(_key(request)))


@router.get(BASE + "/paper/pdf", response_class=Response)
def export_pdf(
    engagement_id: uuid.UUID,
    session: SessionDep,
    version: Literal["current", "signed"] = "current",
) -> Response:
    if version == "signed":
        content, rows = paper.signed_version(session, engagement_id)
    else:
        content = paper.build_content(session, engagement_id)
        rows = []
    signatures = [paper.signature_out(r) for r in reversed(rows)]
    # Laying out a long PDF takes time; saving must not wait for it.
    session.rollback()
    data = build_pdf(content, paper.content_hash(content), signatures)
    label = "signed" if version == "signed" else "draft"
    return _download(data, f"trade-receivables-working-paper-{label}.pdf", "application/pdf")
