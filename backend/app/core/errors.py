"""Erros da aplicação.

Os services usam estes erros sem depender do HTTP. As rotas vão convertê-los
em respostas da API. As mensagens podem ser mostradas ao usuário.
"""


class PdfError(Exception):
    """Base dos erros de leitura de PDF."""


class InvalidPdfError(PdfError):
    def __init__(self) -> None:
        super().__init__("O arquivo não é um PDF válido ou está corrompido.")


class PasswordProtectedPdfError(PdfError):
    def __init__(self) -> None:
        super().__init__("O PDF está protegido por senha. Remova a senha e tente novamente.")


class PdfWithoutTextError(PdfError):
    def __init__(self) -> None:
        super().__init__(
            "Nenhum texto foi encontrado no PDF. Ele pode ter sido escaneado, "
            "e imagens de texto ainda não são reconhecidas."
        )
