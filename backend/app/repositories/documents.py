"""Consultas da tabela de documentos."""

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.db.models import Document


def exists_by_sha256(session: Session, sha256: str) -> bool:
    """Informa se já existe um documento com o mesmo conteúdo."""
    return bool(session.scalar(select(exists().where(Document.sha256 == sha256))))
