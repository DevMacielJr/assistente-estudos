"""Mostra os chunks mais parecidos com uma pergunta.

A pergunta é enviada ao Voyage. O banco só é usado para leitura.

Uso: python -m app.cli.search "O que é um autômato?" [--limit 5]
"""

import argparse
import sys
from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.clients.factory import open_embedding_client
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import get_engine
from app.repositories.chunks import FoundChunk
from app.services.search import TOP_K, search_chunks


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("use um número a partir de 1")
    return number


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Busca chunks parecidos com uma pergunta.")
    parser.add_argument("question", help="pergunta, entre aspas")
    parser.add_argument("--limit", type=positive_int, default=TOP_K, help="máximo de resultados")
    return parser.parse_args(argv)


def print_results(results: list[FoundChunk]) -> None:
    if not results:
        print("Nenhum chunk encontrado. Envie um PDF antes de buscar.")
    for position, chunk in enumerate(results, start=1):
        print(
            f"\n--- {position}. {chunk.filename}, página {chunk.page_number} "
            f"(similaridade {chunk.similarity:.3f}) ---"
        )
        print(chunk.content)


def main(argv: Sequence[str] | None = None) -> int:
    """Executa o comando e retorna 0 (sucesso) ou 1 (erro)."""
    args = parse_args(argv)
    try:
        with (
            open_embedding_client(get_settings()) as embedding_client,
            Session(get_engine()) as session,
        ):
            results = search_chunks(session, embedding_client, args.question, limit=args.limit)
    except AppError as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1

    print_results(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
