# Jellyfin Structure Builder

Local FastAPI service that builds Jellyfin-compatible library directory trees.

## Development

```sh
uv sync
uv run fastapi dev src/app/main.py
```

Run checks with:

```sh
uv run pytest
uv run ruff check .
uv run pyright
uv run python scripts/export_openapi.py
```