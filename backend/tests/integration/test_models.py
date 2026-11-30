"""Testes das tabelas, dos relacionamentos e das regras do banco."""

from collections.abc import Callable

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.db.models import EMBEDDING_DIMENSIONS, Chunk, Document, Page

pytestmark = pytest.mark.integration


def make_document(sha256: str = "a" * 64) -> Document:
    """Monta um documento com uma página e um chunk."""
    chunk = Chunk(chunk_index=0, content="Árvore AVL", embedding=[0.5] * EMBEDDING_DIMENSIONS)
    page = Page(page_number=1, text="Árvore AVL", chunks=[chunk])
    return Document(
        filename="aula05.pdf",
        sha256=sha256,
        page_count=1,
        embedding_model="voyage-4",
        pages=[page],
    )


def count_rows(session: Session, model: type[Document] | type[Page] | type[Chunk]) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_saves_and_loads_document_with_page_and_embedding(db_session: Session) -> None:
    db_session.add(make_document())
    db_session.commit()
    # Esquece os objetos em memória para ler tudo de novo do banco
    db_session.expunge_all()

    chunk = db_session.scalars(select(Chunk)).one()

    assert chunk.embedding == [0.5] * EMBEDDING_DIMENSIONS
    assert chunk.page.page_number == 1
    assert chunk.page.document.filename == "aula05.pdf"
    assert chunk.page.document.created_at.tzinfo is not None


# Roda duas vezes. Se os dados da primeira continuassem no banco, a segunda
# falharia por causa do sha256 repetido.
@pytest.mark.parametrize("_run", [1, 2])
def test_committed_data_does_not_leak_between_tests(db_session: Session, _run: int) -> None:
    assert count_rows(db_session, Document) == 0

    db_session.add(make_document())
    db_session.commit()

    assert count_rows(db_session, Document) == 1


def test_deleting_document_in_database_removes_pages_and_chunks(db_session: Session) -> None:
    db_session.add(make_document())
    db_session.commit()

    # Este DELETE vai direto ao banco, então testa o ON DELETE CASCADE das FKs
    db_session.execute(delete(Document))

    assert count_rows(db_session, Page) == 0
    assert count_rows(db_session, Chunk) == 0


def test_deleting_document_through_session_removes_pages_and_chunks(db_session: Session) -> None:
    document = make_document()
    db_session.add(document)
    db_session.commit()

    db_session.delete(document)
    db_session.commit()

    assert count_rows(db_session, Page) == 0
    assert count_rows(db_session, Chunk) == 0


def test_rejects_duplicate_file(db_session: Session) -> None:
    db_session.add_all([make_document(), make_document()])

    with pytest.raises(IntegrityError, match="uq_documents_sha256"):
        db_session.flush()


def add_duplicate_page(document: Document) -> None:
    document.pages.append(Page(page_number=1, text="Repetida"))


def add_duplicate_chunk(document: Document) -> None:
    embedding = [0.1] * EMBEDDING_DIMENSIONS
    document.pages[0].chunks.append(Chunk(chunk_index=0, content="Repetido", embedding=embedding))


def set_page_count_to_zero(document: Document) -> None:
    document.page_count = 0


def set_page_number_to_zero(document: Document) -> None:
    document.pages[0].page_number = 0


def set_negative_chunk_index(document: Document) -> None:
    document.pages[0].chunks[0].chunk_index = -1


@pytest.mark.parametrize(
    ("make_invalid", "constraint"),
    [
        (add_duplicate_page, "uq_pages_document_id_page_number"),
        (add_duplicate_chunk, "uq_chunks_page_id_chunk_index"),
        (set_page_count_to_zero, "ck_documents_page_count_positive"),
        (set_page_number_to_zero, "ck_pages_page_number_positive"),
        (set_negative_chunk_index, "ck_chunks_chunk_index_not_negative"),
    ],
)
def test_database_rejects_invalid_data(
    db_session: Session, make_invalid: Callable[[Document], None], constraint: str
) -> None:
    document = make_document()
    make_invalid(document)
    db_session.add(document)

    with pytest.raises(IntegrityError, match=constraint):
        db_session.flush()


def test_rejects_embedding_with_wrong_dimensions(db_session: Session) -> None:
    document = make_document()
    document.pages[0].chunks[0].embedding = [0.5] * (EMBEDDING_DIMENSIONS - 1)
    db_session.add(document)

    with pytest.raises(DataError, match="expected 1024 dimensions"):
        db_session.flush()
