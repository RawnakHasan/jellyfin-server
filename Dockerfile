FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS uv

FROM python:3.12-slim-bookworm

COPY --from=uv /uv /uv

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY config.toml ./

RUN /uv sync --frozen --no-dev

EXPOSE 8096
CMD ["/app/.venv/bin/python", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8096"]
