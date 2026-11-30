"""Rota que verifica a API e o banco."""

import logging

from fastapi import APIRouter, Response, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import SessionDep
from app.schemas.health import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


# Usa def, e não async def, porque o acesso ao banco é síncrono.
# O FastAPI executa esta função em uma thread e não trava o event loop.
@router.get(
    "/health",
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthResponse}},
)
def check_health(session: SessionDep, response: Response) -> HealthResponse:
    """Retorna 200 se o banco responder e 503 se estiver indisponível."""
    try:
        session.execute(select(1))
    except SQLAlchemyError:
        # O detalhe fica no log; o cliente não recebe dados internos
        logger.exception("Falha ao consultar o banco de dados")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(status="unavailable", database="unavailable")
    return HealthResponse(status="ok", database="ok")
