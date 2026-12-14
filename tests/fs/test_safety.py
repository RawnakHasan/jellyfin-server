from pathlib import Path

import pytest

from app.fs.safety import safe_resolve


def test_safe_resolve_accepts_relative_path(tmp_path: Path) -> None:
    resolved = safe_resolve(tmp_path, "Movies/Blade Runner")
    assert resolved == tmp_path / "Movies" / "Blade Runner"


@pytest.mark.parametrize("rel", ["../outside", "/tmp/outside"])
def test_safe_resolve_rejects_traversal(tmp_path: Path, rel: str) -> None:
    with pytest.raises(ValueError):
        safe_resolve(tmp_path, rel)


def test_safe_resolve_rejects_nul(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="NUL"):
        safe_resolve(tmp_path, "bad\x00name")


def test_safe_resolve_rejects_symlink_escape(tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    (tmp_path / "escape").symlink_to(outside, target_is_directory=True)
    try:
        with pytest.raises(ValueError, match="escapes"):
            safe_resolve(tmp_path, "escape/file")
    finally:
        (tmp_path / "escape").unlink()
        outside.rmdir()
