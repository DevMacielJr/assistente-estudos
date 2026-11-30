"""Mostra os chunks de um PDF sem usar o banco nem serviços externos.

Uso: python -m app.cli.preview_chunks arquivo.pdf [--page 3]
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from statistics import median

from app.core.errors import PdfError
from app.services.chunker import (
    DEFAULT_MAX_CHARS,
    DEFAULT_OVERLAP_CHARS,
    TextChunk,
    chunk_pages,
)
from app.services.pdf_extractor import ExtractedPage, extract_pages


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Mostra os chunks de um PDF.")
    parser.add_argument("pdf", type=Path, help="caminho do PDF")
    parser.add_argument("--page", type=int, help="mostra só os chunks desta página")
    parser.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS)
    parser.add_argument("--overlap", type=int, default=DEFAULT_OVERLAP_CHARS)
    return parser.parse_args(argv)


def print_summary(pages: list[ExtractedPage], chunks: list[TextChunk]) -> None:
    sizes = [len(chunk.content) for chunk in chunks]
    empty_pages = [str(page.number) for page in pages if not page.text]
    print(f"Páginas: {len(pages)}")
    print(f"Páginas sem texto: {', '.join(empty_pages) or 'nenhuma'}")
    print(f"Chunks: {len(chunks)}")
    print(
        f"Caracteres por chunk: mínimo {min(sizes)}, "
        f"mediana {median(sizes):.0f}, máximo {max(sizes)}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Executa o comando e retorna 0 (sucesso) ou 1 (erro)."""
    args = parse_args(argv)
    try:
        pages = extract_pages(args.pdf.read_bytes())
        chunks = chunk_pages(pages, max_chars=args.max_chars, overlap_chars=args.overlap)
    except (OSError, PdfError, ValueError) as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1

    if args.page is not None and not 1 <= args.page <= len(pages):
        print(f"Erro: escolha uma página de 1 a {len(pages)}.", file=sys.stderr)
        return 1

    print_summary(pages, chunks)
    for chunk in chunks:
        if args.page in (None, chunk.page_number):
            size = len(chunk.content)
            print(f"\n--- página {chunk.page_number}, chunk {chunk.index} ({size} caracteres) ---")
            print(chunk.content)
    return 0


if __name__ == "__main__":
    sys.exit(main())
