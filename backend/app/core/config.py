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
