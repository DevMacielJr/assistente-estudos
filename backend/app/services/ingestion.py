"""Processamento de um PDF, do arquivo recebido até os dados no banco."""

import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import datetime

from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clients.embeddings import EmbeddingClient
from app.core.errors import (
    DuplicateDocumentError,
    FileTooLargeError,
    UnsupportedFileTypeError,
)
from app.db.models import Chunk, Document, Page
from app.repositories import documents
from app.services.chunker import TextChunk, chunk_pages
from app.services.pdf_extractor import ExtractedPage, extract_pages

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_PAGES = 300
MAX_FILENAME_LENGTH = 255
DEFAULT_FILENAME = "documento.pdf"

PDF_SIGNATURE = b"%PDF-"
# Alguns PDFs válidos têm outros bytes antes da assinatura
PDF_SIGNATURE_SEARCH_BYTES = 1024

_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True, slots=True)
class IngestedDocument:
    """Resumo do documento salvo."""

    id: uuid.UUID
    filename: str
    page_count: int
    pages_without_text: list[int]
    chunk_count: int
    created_at: datetime


def ingest_document(
    session: Session,
    embedding_client: EmbeddingClient,
    *,
    filename: str | None,
    data: bytes,
) -> IngestedDocument:
    """Processa o PDF e salva o documento inteiro ou nada.

    Raises:
        AppError: o arquivo foi recusado ou os embeddings não foram gerados.
    """
    _validate_file(data)

    sha256 = hashlib.sha256(data).hexdigest()
    # Verifica antes de gerar embeddings, para não gastar tokens com um repetido
    if documents.exists_by_sha256(session, sha256):
        raise DuplicateDocumentError
    # A consulta abriu uma transação. Ela termina aqui para liberar a conexão
    # com o banco durante a leitura do PDF e a chamada ao Voyage.
    session.rollback()

    pages = extract_pages(data, max_pages=MAX_PAGES)
    chunks = chunk_pages(pages)
    embeddings = embedding_client.embed_documents([chunk.content for chunk in chunks])

    document = Document(
        filename=normalize_filename(filename),
        sha256=sha256,
        page_count=len(pages),
        embedding_model=embedding_client.model,
        pages=_build_pages(pages, chunks, embeddings),
    )
    _save(session, document)

    return IngestedDocument(
        id=document.id,
        filename=document.filename,
        page_count=document.page_count,
        pages_without_text=[page.number for page in pages if not page.text],
        chunk_count=len(chunks),
        created_at=document.created_at,
    )


def normalize_filename(filename: str | None) -> str:
    """Prepara o nome para ser exibido, sem pastas nem caracteres de controle.

    O arquivo não é salvo, então o nome nunca é usado como caminho.
    """
    # Considera os separadores do Linux e do Windows
    name = re.split(r"[/\\]", filename or "")[-1]
    name = _CONTROL_CHARACTERS.sub("", name).strip()
    return name[:MAX_FILENAME_LENGTH] or DEFAULT_FILENAME


def _validate_file(data: bytes) -> None:
    if len(data) > MAX_FILE_BYTES:
        raise FileTooLargeError(MAX_FILE_BYTES)
    # Confere o conteúdo, porque a extensão e o tipo informado podem estar errados
    if PDF_SIGNATURE not in data[:PDF_SIGNATURE_SEARCH_BYTES]:
        raise UnsupportedFileTypeError


def _build_pages(
    pages: list[ExtractedPage],
    chunks: list[TextChunk],
    embeddings: list[list[float]],
) -> list[Page]:
    """Monta as páginas e coloca cada chunk na página correta."""
    page_models = {page.number: Page(page_number=page.number, text=page.text) for page in pages}
    # strict=True gera um erro se houver mais chunks que vetores, ou o contrário
    for chunk, embedding in zip(chunks, embeddings, strict=True):
        page_models[chunk.page_number].chunks.append(
            Chunk(chunk_index=chunk.index, content=chunk.content, embedding=embedding)
        )
    return list(page_models.values())


def _save(session: Session, document: Document) -> None:
    """Salva o documento, as páginas e os chunks em uma única transação."""
    session.add(document)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        # Outro envio do mesmo arquivo pode ter terminado depois da verificação
        # inicial. Nesse caso, o UNIQUE do banco impede a duplicação.
        if (
            isinstance(error.orig, UniqueViolation)
            and error.orig.diag.constraint_name == "uq_documents_sha256"
        ):
            raise DuplicateDocumentError from error
        raise
