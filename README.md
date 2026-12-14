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

## Naming rules

Path components are NFC-normalized and sanitized for SMB/NFS compatibility:

| Input rule | Replacement |
|---|---|
| `": "` | `" - "` |
| `/` or `\` | `-` |
| `?`, `*`, `"`, `<`, `>`, `|` | removed |
| Whitespace | collapsed |
| Trailing dot or space | removed, with an ellipsis exception |
| Component length | truncated by UTF-8 to 255 bytes, preserving year, tags, and extension suffixes |

Placeholder extensions are data-driven:

| Setting | Extension |
|---|---|
| `disc` | `.disc` |
| `disc_dvd` | `.dvd.disc` |
| `disc_bluray` | `.bluray.disc` |
| `empty_mkv` | `.mkv` |

The `.dvd.disc` and `.bluray.disc` infixes should be verified against the current Jellyfin documentation.

## Configuration

Defaults live in `config.toml`. Environment variables override the server, data path, providers,
optional bearer token, and Jellyfin integration:

- `HOST`, `PORT`, `DATA_DIR`
- `TMDB_API_KEY` or `TMDB_READ_TOKEN`
- `API_TOKEN`
- `JELLYFIN_URL`, `JELLYFIN_API_KEY`

Non-loopback binds require `API_TOKEN`. Override this refusal only with
`uv run app --insecure-no-auth`.

## Example requests

```sh
curl http://127.0.0.1:8096/api/health
curl -H "Authorization: Bearer $API_TOKEN" \
  "http://127.0.0.1:8096/api/search?q=Frieren&media_type=show&provider=tmdb"
curl -H "Authorization: Bearer $API_TOKEN" \
  -X POST http://127.0.0.1:8096/api/jellyfin/refresh
```

## Docker

```sh
docker compose up --build
```

The compose file uses bind mounts and does not run a privileged container. Set UID/GID ownership
on mounted library and data directories so the container can write to them. API keys belong in
environment variables or a secret manager, not in source control.

## systemd

Install the application under `/opt/jellyfin-server`, run `uv sync --frozen --no-dev`, and copy
`jellyfin-server.service` to `/etc/systemd/system/`. The unit uses the synced virtual-environment
interpreter so it does not require an active shell environment.