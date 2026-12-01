"""Configurações da aplicação, lidas das variáveis de ambiente."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings
from sqlalchemy import URL


class Settings(BaseSettings):
    """Valida as configurações e falha se faltar alguma obrigatória."""

    postgres_user: str
    # SecretStr evita que a senha apareça quando o objeto é impresso
    postgres_password: SecretStr
    postgres_db: str
    postgres_host: str = "localhost"
    postgres_port: int = 5433

    # A chave pode ficar vazia: só o envio de PDFs e a busca precisam dela
    voyage_api_key: SecretStr = SecretStr("")
    # Chaves criadas no Atlas usam este endereço. As criadas na plataforma do
    # Voyage usam https://api.voyageai.com/v1.
    voyage_base_url: str = "https://ai.mongodb.com/v1"
    embedding_model: str = "voyage-4"

    @property
    def database_url(self) -> URL:
        """Monta a URL sem quebrar com senhas que tenham ``@`` ou ``/``."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    """Lê as configurações uma vez e reaproveita o resultado."""
    return Settings()
