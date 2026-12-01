"""Interface usada pelos services para gerar embeddings."""

from collections.abc import Sequence
from typing import Protocol


class EmbeddingClient(Protocol):
    """Qualquer classe com estes membros serve, sem precisar de herança.

    Assim, os testes podem usar um cliente falso no lugar do Voyage.
    """

    @property
    def model(self) -> str:
        """Nome do modelo, salvo com cada documento."""
        ...

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Retorna um vetor por texto, na mesma ordem.

        Raises:
            EmbeddingError: os embeddings não puderam ser gerados.
        """
        ...
