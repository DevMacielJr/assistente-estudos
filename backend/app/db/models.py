"""Tabelas do banco: documento → páginas → chunks."""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# Faz parte da estrutura da tabela: mudar este valor exige uma migração e
# novos embeddings. Por isso, não é uma configuração do .env.
EMBEDDING_DIMENSIONS = 1024


class Document(Base):
    """Um PDF enviado. Só o texto é guardado, não o arquivo original."""

    __tablename__ = "documents"
    __table_args__ = (CheckConstraint("page_count >= 1", name="page_count_positive"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(String(255))
    # Hash do conteúdo em hexadecimal: identifica repetidos mesmo com outro nome
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    page_count: Mapped[int]
    # Vetores de modelos diferentes não devem ser comparados entre si
    embedding_model: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # passive_deletes deixa a exclusão em cascata a cargo do banco
    pages: Mapped[list["Page"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Page.page_number",
    )


class Page(Base):
    """Texto de uma página. Permite refazer os chunks sem reenviar o PDF."""

    __tablename__ = "pages"
    __table_args__ = (
        # O índice desta constraint começa por document_id e também atende às
        # buscas por documento. Por isso, a FK não precisa de outro índice.
        UniqueConstraint("document_id", "page_number"),
        CheckConstraint("page_number >= 1", name="page_number_positive"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    # Posição no PDF, a partir de 1; pode diferir do número impresso
    page_number: Mapped[int]
    # Fica vazio se a página não tiver texto, como em páginas escaneadas
    text: Mapped[str] = mapped_column(Text)

    document: Mapped[Document] = relationship(back_populates="pages")
    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="page",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Chunk.chunk_index",
    )


class Chunk(Base):
    """Trecho de uma única página, com o embedding usado na busca."""

    __tablename__ = "chunks"
    __table_args__ = (
        # O índice desta constraint também atende às buscas por página
        UniqueConstraint("page_id", "chunk_index"),
        CheckConstraint("chunk_index >= 0", name="chunk_index_not_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    page_id: Mapped[int] = mapped_column(ForeignKey("pages.id", ondelete="CASCADE"))
    # Ordem do chunk na página, a partir de 0
    chunk_index: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))

    page: Mapped[Page] = relationship(back_populates="chunks")
