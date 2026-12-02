"""Interface usada pelos services para gerar respostas com citações."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

# Resposta combinada com o modelo para quando os trechos não respondem à
# pergunta. O service a reconhece, qualquer que seja o provedor.
NO_ANSWER_MARKER = "SEM_RESPOSTA"


@dataclass(frozen=True, slots=True)
class SourceDocument:
    """Trecho enviado ao modelo, dividido nos blocos que ele pode citar."""

    title: str
    blocks: list[str]


@dataclass(frozen=True, slots=True)
class Citation:
    """Posição citada: o documento e o intervalo de blocos, sem incluir ``end_block``."""

    source_index: int
    start_block: int
    end_block: int


@dataclass(frozen=True, slots=True)
class AnswerPart:
    """Parte do texto da resposta e as posições que ela cita, se houver."""

    text: str
    citations: list[Citation]


class AnswerClient(Protocol):
    """Qualquer classe com estes membros serve. Os testes usam um cliente falso."""

    @property
    def model(self) -> str:
        """Nome do modelo que gera as respostas."""
        ...

    def answer(self, question: str, sources: Sequence[SourceDocument]) -> list[AnswerPart]:
        """Responde com base nas fontes, na ordem do texto gerado.

        Raises:
            AnswerError: a resposta não pôde ser gerada.
        """
        ...
