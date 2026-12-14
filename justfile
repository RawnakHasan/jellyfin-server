set dotenv-load

dev:
    uv run fastapi dev src/app/main.py

test:
    uv run pytest

lint:
    uv run ruff check .
    uv run pyright

openapi:
    uv run python scripts/export_openapi.py
