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