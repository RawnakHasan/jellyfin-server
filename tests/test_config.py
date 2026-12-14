from app.core.config import Settings


def test_default_settings_load_library_roots(tmp_path) -> None:
    settings = Settings.load(tmp_path / "missing.toml")

    assert settings.host == "127.0.0.1"
    assert settings.port == 8096
    assert settings.library_roots == []
