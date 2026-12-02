"""Ponto de entrada da API."""

from fastapi import FastAPI

from app.api import documents, health, questions
from app.api.error_handlers import register_error_handlers
from app.api.middleware import JsonCharsetMiddleware


def create_app() -> FastAPI:
    """Cria a aplicação e registra as rotas e o tratamento de erros."""
    application = FastAPI(title="Assistente de Estudos", version="0.1.0")
    application.add_middleware(JsonCharsetMiddleware)
    register_error_handlers(application)
    application.include_router(health.router, prefix="/api")
    application.include_router(documents.router, prefix="/api")
    application.include_router(questions.router, prefix="/api")
    return application


app = create_app()
