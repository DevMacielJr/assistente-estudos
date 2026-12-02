"""Contratos da rota de perguntas."""

from pydantic import BaseModel


class QuestionRequest(BaseModel):
    # O tamanho é conferido pelo service, que também atende ao terminal
    question: str


class SegmentResponse(BaseModel):
    text: str
    # Vazio quando a parte não tem fonte no material
    source_ids: list[int]


class SourceResponse(BaseModel):
    id: int
    filename: str
    # Posição no PDF, a partir de 1
    page: int
    # Trecho citado, copiado do banco
    excerpt: str


class AnswerResponse(BaseModel):
    # Falso se o material não responde ou se a resposta não cita nenhum trecho
    found_in_material: bool
    segments: list[SegmentResponse]
    sources: list[SourceResponse]
