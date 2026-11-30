"""Ponto de entrada da API."""

from fastapi import FastAPI

from app.api import health


def create_app() -> FastAPI:
    """Cria a aplicação e registra as rotas."""
    application = FastAPI(title="Assistente de Estudos", version="0.1.0")
    application.include_router(health.router, prefix="/api")
    return application


app = create_app()
