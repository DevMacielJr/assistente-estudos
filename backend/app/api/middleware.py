"""Middlewares da API."""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

JSON_CONTENT_TYPE = "application/json"
JSON_UTF8_CONTENT_TYPE = "application/json; charset=utf-8"


class JsonCharsetMiddleware:
    """Indica o UTF-8 em todas as respostas JSON, inclusive as de erro.

    O padrão do JSON já é UTF-8, mas alguns clientes, como o Invoke-RestMethod
    do PowerShell 5.1, usam outra codificação quando o charset não é informado
    e mostram "autÃ´mato" no lugar de "autômato".
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_charset(message: Message) -> None:
            if message["type"] == "http.response.start":
                # Altera a lista de cabeçalhos da própria mensagem
                headers = MutableHeaders(raw=message["headers"])
                if headers.get("content-type") == JSON_CONTENT_TYPE:
                    headers["content-type"] = JSON_UTF8_CONTENT_TYPE
            await send(message)

        await self.app(scope, receive, send_with_charset)
