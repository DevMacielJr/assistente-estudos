"""Rota de perguntas."""

from typing import Any

from fastapi import APIRouter

from app.api.deps import AnswerClientDep, EmbeddingClientDep, SessionDep
from app.schemas.documents import ErrorResponse
from app.schemas.questions import (
    AnswerResponse,
    QuestionRequest,
    SegmentResponse,
    SourceResponse,
)
from app.services import answering

router = APIRouter(prefix="/questions", tags=["questions"])

ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    409: {"model": ErrorResponse, "description": "Nenhum material foi enviado"},
    502: {"model": ErrorResponse, "description": "Resposta inválida ou interrompida"},
    503: {"model": ErrorResponse, "description": "Serviço externo indisponível"},
}


# Usa def porque as chamadas ao Voyage, ao banco e ao Claude são síncronas
@router.post("", responses=ERROR_RESPONSES)
def ask_question(
    body: QuestionRequest,
    session: SessionDep,
    embedding_client: EmbeddingClientDep,
    answer_client: AnswerClientDep,
) -> AnswerResponse:
    """Responde com base no material enviado e indica as fontes."""
    answer = answering.answer_question(session, embedding_client, answer_client, body.question)
    return AnswerResponse(
        found_in_material=answer.found_in_material,
        segments=[
            SegmentResponse(text=segment.text, source_ids=segment.source_ids)
            for segment in answer.segments
        ],
        sources=[
            SourceResponse(
                id=source.id,
                filename=source.filename,
                page=source.page_number,
                excerpt=source.excerpt,
            )
            for source in answer.sources
        ],
    )
