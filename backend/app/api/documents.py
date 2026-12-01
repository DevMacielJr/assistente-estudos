"""Rotas de documentos."""

from typing import Any

from fastapi import APIRouter, UploadFile, status

from app.api.deps import EmbeddingClientDep, SessionDep
from app.schemas.documents import DocumentResponse, ErrorResponse
from app.services import ingestion

router = APIRouter(prefix="/documents", tags=["documents"])

# Erros mostrados na documentação interativa (/docs). O 422 fica de fora para
# manter a descrição padrão do FastAPI, usada quando nenhum arquivo é enviado.
ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    409: {"model": ErrorResponse, "description": "Arquivo já enviado"},
    413: {"model": ErrorResponse, "description": "Arquivo grande demais"},
    415: {"model": ErrorResponse, "description": "O arquivo não é um PDF"},
    502: {"model": ErrorResponse, "description": "Resposta inválida do serviço de embeddings"},
    503: {"model": ErrorResponse, "description": "Serviço de embeddings indisponível"},
}


# Usa def porque ler o PDF, chamar o Voyage e acessar o banco são operações
# síncronas. O FastAPI executa a rota em uma thread.
@router.post("", status_code=status.HTTP_201_CREATED, responses=ERROR_RESPONSES)
def upload_document(
    file: UploadFile,
    session: SessionDep,
    embedding_client: EmbeddingClientDep,
) -> DocumentResponse:
    """Recebe um PDF, gera os embeddings e salva o documento."""
    # Um byte além do limite basta para saber que o arquivo é grande demais,
    # sem carregar o restante na memória
    data = file.file.read(ingestion.MAX_FILE_BYTES + 1)
    document = ingestion.ingest_document(
        session, embedding_client, filename=file.filename, data=data
    )
    return DocumentResponse.model_validate(document)
