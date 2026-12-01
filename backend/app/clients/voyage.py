"""Cliente da API de embeddings do Voyage."""

import logging
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from itertools import batched
from typing import Literal

import httpx2
from pydantic import BaseModel, SecretStr, ValidationError

from app.core.errors import (
    EmbeddingNotConfiguredError,
    EmbeddingResponseError,
    EmbeddingUnavailableError,
)

logger = logging.getLogger(__name__)

# A API aceita até 1.000 textos e 320 mil tokens por requisição. Com chunks de
# até 1.500 caracteres, 128 textos somam no máximo 192 mil caracteres. Isso
# deixa uma boa margem sem precisar contar os tokens.
BATCH_SIZE = 128
TIMEOUT_SECONDS = 60.0
# Espera antes de cada nova tentativa, como sugere a documentação do Voyage
RETRY_DELAYS_SECONDS = (1.0, 2.0, 4.0)
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
# Chave recusada ou acesso bloqueado
CONFIGURATION_STATUS_CODES = frozenset({401, 403})


class _EmbeddingItem(BaseModel):
    index: int
    embedding: list[float]


class _EmbeddingResponse(BaseModel):
    data: list[_EmbeddingItem]


class VoyageEmbeddingClient:
    """Gera embeddings e confere a resposta antes de usá-la."""

    def __init__(
        self,
        http_client: httpx2.Client,
        *,
        model: str,
        dimensions: int,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._http_client = http_client
        self._model = model
        self._dimensions = dimensions
        # Nos testes, uma função falsa evita esperas reais
        self._sleep = sleep

    @property
    def model(self) -> str:
        return self._model

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        embeddings: list[list[float]] = []
        for batch in batched(texts, BATCH_SIZE, strict=False):
            embeddings.extend(self._embed_batch(batch, input_type="document"))
        return embeddings

    def embed_query(self, text: str) -> list[float]:
        return self._embed_batch([text], input_type="query")[0]

    def _embed_batch(
        self, texts: Sequence[str], *, input_type: Literal["document", "query"]
    ) -> list[list[float]]:
        response = self._post_with_retries(
            {
                "input": list(texts),
                "model": self._model,
                # O modelo prepara documentos e perguntas de formas diferentes
                "input_type": input_type,
                "output_dimension": self._dimensions,
                # Textos longos demais geram erro em vez de serem cortados
                "truncation": False,
            }
        )
        return self._parse(response, expected_count=len(texts))

    def _post_with_retries(self, payload: dict[str, object]) -> httpx2.Response:
        """Tenta de novo só em falhas que podem ser temporárias."""
        # O None indica a última tentativa, que não tem outra espera depois
        for delay in (*RETRY_DELAYS_SECONDS, None):
            try:
                response = self._http_client.post("embeddings", json=payload)
            except httpx2.TransportError as error:
                # Inclui timeouts e falhas de conexão
                failure = type(error).__name__
            else:
                if response.is_success:
                    return response
                if response.status_code in CONFIGURATION_STATUS_CODES:
                    logger.error("Voyage recusou o acesso: HTTP %s", response.status_code)
                    raise EmbeddingNotConfiguredError
                if response.status_code not in RETRYABLE_STATUS_CODES:
                    # O corpo fica fora do log, pois pode repetir o texto enviado
                    logger.error("Voyage recusou a requisição: HTTP %s", response.status_code)
                    raise EmbeddingResponseError
                failure = f"HTTP {response.status_code}"

            logger.warning("Falha ao chamar o Voyage: %s", failure)
            if delay is not None:
                self._sleep(delay)
        raise EmbeddingUnavailableError

    def _parse(self, response: httpx2.Response, *, expected_count: int) -> list[list[float]]:
        """Ordena os vetores e confere a quantidade e as dimensões.

        Um vetor ligado ao chunk errado não causaria erro no banco, mas
        prejudicaria a busca e poderia levar a citações erradas.
        """
        try:
            items = _EmbeddingResponse.model_validate_json(response.content).data
        except ValidationError:
            # "from None" evita que os dados da resposta apareçam no log
            logger.error("O Voyage enviou uma resposta em formato inesperado")
            raise EmbeddingResponseError from None

        items.sort(key=lambda item: item.index)
        has_expected_indexes = [item.index for item in items] == list(range(expected_count))
        has_expected_dimensions = all(len(item.embedding) == self._dimensions for item in items)
        if not (has_expected_indexes and has_expected_dimensions):
            logger.error("O Voyage enviou vetores em quantidade ou tamanho inesperado")
            raise EmbeddingResponseError
        return [item.embedding for item in items]


@contextmanager
def open_voyage_client(
    *, api_key: SecretStr, base_url: str, model: str, dimensions: int
) -> Iterator[VoyageEmbeddingClient]:
    """Abre o cliente e fecha as conexões no final.

    Raises:
        EmbeddingNotConfiguredError: a chave está vazia.
    """
    key = api_key.get_secret_value().strip()
    if not key:
        raise EmbeddingNotConfiguredError
    with httpx2.Client(
        base_url=base_url,
        headers={"Authorization": f"Bearer {key}"},
        timeout=TIMEOUT_SECONDS,
    ) as http_client:
        yield VoyageEmbeddingClient(http_client, model=model, dimensions=dimensions)
