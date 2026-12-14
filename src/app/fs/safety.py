from pathlib import Path


def safe_resolve(root: Path, rel: str) -> Path:
    if not rel:
        return root.resolve()
    if "\x00" in rel:
        raise ValueError("NUL bytes are not allowed")
    candidate = Path(rel)
    if candidate.is_absolute():
        raise ValueError("Absolute paths are not allowed")
    if ".." in candidate.parts:
        raise ValueError("Parent path traversal is not allowed")

    resolved_root = root.resolve()
    resolved = (resolved_root / candidate).resolve()
    try:
        resolved.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError("Path escapes the library root") from exc
    return resolved
