FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv

ENV PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"

# Não executa a aplicação como root
RUN useradd --create-home appuser \
    && mkdir /app \
    && chown appuser:appuser /app
USER appuser
WORKDIR /app

# As dependências vêm antes do código. Se só o código mudar, o Docker
# reaproveita esta camada. O --locked falha se o uv.lock estiver desatualizado.
COPY --chown=appuser:appuser pyproject.toml uv.lock ./
RUN uv sync --locked --no-cache

COPY --chown=appuser:appuser . .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
