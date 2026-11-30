"""Divisão do texto das páginas em chunks.

Só há funções puras aqui: o resultado depende apenas dos argumentos, e nada é
lido ou gravado fora delas. Isso facilita testar e comparar configurações.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from app.services.pdf_extractor import ExtractedPage

# Valores iniciais, que serão avaliados na Fase 5
DEFAULT_MAX_CHARS = 1500
DEFAULT_OVERLAP_CHARS = 200

# Pontos de corte, do melhor para o pior. O (?=...) deixa o espaço ou a quebra
# de linha fora do chunk.
_CUT_PATTERNS = (
    re.compile(r"(?=\n[^\S\n]*\n)"),  # fim de parágrafo
    re.compile(r"""[.!?…]["'”’)\]]*(?=\s)"""),  # fim de frase
    re.compile(r"(?=\n)"),  # fim de linha
    re.compile(r"(?=\s)"),  # fim de palavra
)
_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class TextChunk:
    """Trecho de uma única página. ``index`` é sua ordem nela, a partir de 0."""

    page_number: int
    index: int
    content: str


def chunk_pages(
    pages: Iterable[ExtractedPage],
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    overlap_chars: int = DEFAULT_OVERLAP_CHARS,
) -> list[TextChunk]:
    """Divide cada página separadamente, para cada chunk ter uma só página."""
    return [
        TextChunk(page_number=page.number, index=index, content=content)
        for page in pages
        for index, content in enumerate(
            split_text(page.text, max_chars=max_chars, overlap_chars=overlap_chars)
        )
    ]


def split_text(
    text: str,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    overlap_chars: int = DEFAULT_OVERLAP_CHARS,
) -> list[str]:
    """Divide o texto em trechos de até ``max_chars`` caracteres.

    Cada trecho é copiado do texto sem alterações, exceto pelos espaços
    removidos do início e do fim. O seguinte repete até ``overlap_chars``
    caracteres do anterior e, se possível, começa no início de uma palavra.

    Raises:
        ValueError: os tamanhos são inválidos.
    """
    if max_chars < 2:
        raise ValueError("max_chars deve ser pelo menos 2")
    # Um corte nunca fica antes da metade do chunk. Com uma sobreposição menor
    # que isso, cada chunk começa depois do anterior e o loop sempre termina.
    if not 0 <= overlap_chars < max_chars // 2:
        raise ValueError("overlap_chars deve ser pelo menos 0 e menor que a metade de max_chars")

    text = text.strip()
    chunks: list[str] = []
    start = 0
    while len(text) - start > max_chars:
        end = _find_cut(text, earliest=start + max_chars // 2, latest=start + max_chars)
        chunks.append(text[start:end].strip())
        start = _find_next_start(text, end=end, overlap_chars=overlap_chars)

    if last_chunk := text[start:].strip():
        chunks.append(last_chunk)
    return chunks


def _find_cut(text: str, *, earliest: int, latest: int) -> int:
    """Escolhe o melhor tipo de corte e, dentro dele, a última posição.

    ``earliest`` evita chunks pequenos demais, como um que só tenha o título.
    """
    for pattern in _CUT_PATTERNS:
        # O +1 inclui o espaço logo após o limite, que pode indicar um corte ali
        matches = list(pattern.finditer(text, earliest, latest + 1))
        if matches:
            return matches[-1].end()
    # Sem espaços, como em um link muito longo: corta no limite
    return latest


def _find_next_start(text: str, *, end: int, overlap_chars: int) -> int:
    """Recua para criar a sobreposição sem começar no meio de uma palavra."""
    target = end - overlap_chars
    whitespace = _WHITESPACE.search(text, target, end)
    return whitespace.end() if whitespace else target
