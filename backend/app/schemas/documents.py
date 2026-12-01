"""Contratos das rotas de documentos."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    # Permite criar a resposta a partir dos atributos de outro objeto
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    page_count: int
    # Números das páginas que ficam fora da busca por não terem texto
    pages_without_text: list[int]
    chunk_count: int
    created_at: datetime


class ErrorResponse(BaseModel):
    detail: str
