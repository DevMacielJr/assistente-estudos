"""Resposta a uma pergunta com base nos chunks encontrados."""

import logging
import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.clients.answers import (
    NO_ANSWER_MARKER,
    AnswerClient,
    AnswerPart,
    Citation,
    SourceDocument,
)
from app.clients.embeddings import EmbeddingClient
from app.core.errors import NoMaterialError
from app.repositories.chunks import FoundChunk
from app.services.search import search_chunks

logger = logging.getLogger(__name__)

# O modelo cita blocos inteiros. Blocos menores deixam os trechos citados mais
# precisos, mas blocos muito pequenos separam frases que dependem umas das outras.
MAX_BLOCK_CHARS = 300

NO_ANSWER_TEXT = "O material enviado não traz informações para responder a esta pergunta."

_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
_SENTENCE_END = re.compile(r"(?<=[.!?;:])\s+")


@dataclass(frozen=True, slots=True)
class AnswerSource:
    """Fonte citada. Arquivo e página vêm do banco, não do texto do modelo."""

    id: int
    filename: str
    page_number: int
    excerpt: str


@dataclass(frozen=True, slots=True)
class AnswerSegment:
    """Parte da resposta. Sem ``source_ids``, não tem fonte no material."""

    text: str
    source_ids: list[int]


@dataclass(frozen=True, slots=True)
class Answer:
    segments: list[AnswerSegment]
    sources: list[AnswerSource]

    @property
    def found_in_material(self) -> bool:
        """Falso se o material não responde ou se nenhuma citação é válida."""
        return bool(self.sources)


def answer_question(
    session: Session,
    embedding_client: EmbeddingClient,
    answer_client: AnswerClient,
    question: str,
) -> Answer:
    """Busca os chunks e pede ao modelo uma resposta com citações.

    Raises:
        AppError: a pergunta foi recusada, não há material ou um serviço falhou.
    """
    found = search_chunks(session, embedding_client, question)
    # A busca abriu uma transação. Ela termina aqui para liberar a conexão com
    # o banco durante a chamada ao Claude, que pode levar vários segundos.
    session.rollback()
    if not found:
        raise NoMaterialError

    blocks_by_source = [split_into_blocks(chunk.content) for chunk in found]
    sources = [
        SourceDocument(title=f"{chunk.filename}, página {chunk.page_number}", blocks=blocks)
        for chunk, blocks in zip(found, blocks_by_source, strict=True)
    ]
    parts = answer_client.answer(question.strip(), sources)
    if any(NO_ANSWER_MARKER in part.text for part in parts):
        # O marcador vale para a resposta toda, mesmo com outro texto junto
        return Answer(segments=[AnswerSegment(text=NO_ANSWER_TEXT, source_ids=[])], sources=[])

    answer = _build_answer(parts, found, blocks_by_source)
    if not answer.found_in_material:
        logger.warning("A resposta não tem nenhuma citação válida")
    return answer


def split_into_blocks(text: str, max_chars: int = MAX_BLOCK_CHARS) -> list[str]:
    """Divide o texto em parágrafos e junta linhas curtas até ``max_chars``.

    Uma linha maior que o limite é dividida em frases. Uma frase maior que o
    limite fica inteira.
    """
    blocks: list[str] = []
    for paragraph in _PARAGRAPH_BREAK.split(text):
        pieces: list[str] = []
        for line in paragraph.splitlines():
            line = line.strip()
            if len(line) > max_chars:
                pieces.extend(_SENTENCE_END.split(line))
            elif line:
                pieces.append(line)
        blocks.extend(_pack(pieces, max_chars))
    return blocks


def _pack(pieces: list[str], max_chars: int) -> list[str]:
    """Junta partes seguidas, separadas por quebra de linha, até o limite."""
    blocks: list[str] = []
    for piece in pieces:
        if blocks and len(blocks[-1]) + 1 + len(piece) <= max_chars:
            blocks[-1] = f"{blocks[-1]}\n{piece}"
        else:
            blocks.append(piece)
    return blocks


def _build_answer(
    parts: list[AnswerPart], found: list[FoundChunk], blocks_by_source: list[list[str]]
) -> Answer:
    """Troca as posições citadas pelos dados do banco e numera as fontes."""
    sources: dict[Citation, AnswerSource] = {}
    segments: list[AnswerSegment] = []
    for part in parts:
        source_ids: list[int] = []
        for citation in part.citations:
            if not _is_valid(citation, blocks_by_source):
                # Uma posição inválida ligaria o texto à fonte errada
                logger.warning("Citação ignorada por apontar para uma posição inexistente")
                continue
            if citation not in sources:
                chunk = found[citation.source_index]
                blocks = blocks_by_source[citation.source_index]
                sources[citation] = AnswerSource(
                    id=len(sources) + 1,
                    filename=chunk.filename,
                    page_number=chunk.page_number,
                    excerpt="\n".join(blocks[citation.start_block : citation.end_block]),
                )
            source_id = sources[citation].id
            if source_id not in source_ids:
                source_ids.append(source_id)
        segments.append(AnswerSegment(text=part.text, source_ids=source_ids))
    return Answer(segments=segments, sources=list(sources.values()))


def _is_valid(citation: Citation, blocks_by_source: list[list[str]]) -> bool:
    if not 0 <= citation.source_index < len(blocks_by_source):
        return False
    block_count = len(blocks_by_source[citation.source_index])
    return 0 <= citation.start_block < citation.end_block <= block_count
