"""Gera PDFs pequenos para os testes, sem guardar arquivos no repositório."""

from fpdf import FPDF


def make_pdf(*page_texts: str, password: str | None = None) -> bytes:
    """Cria um PDF com uma página por texto. Um texto vazio gera uma página em branco."""
    pdf = FPDF()
    pdf.set_font("Helvetica", size=12)
    if password is not None:
        pdf.set_encryption(owner_password="owner", user_password=password)
    for text in page_texts:
        pdf.add_page()
        if text:
            pdf.multi_cell(0, 8, text)
    return bytes(pdf.output())
