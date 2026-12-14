import os
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LibraryRoot(BaseModel):
    id: str
    label: str
    path: Path
    media_type: Literal["movie", "show"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8096
    data_dir: Path = Path("./data")
    tmdb_api_key: str | None = Field(default=None, validation_alias="TMDB_API_KEY")
    tmdb_read_token: str | None = Field(default=None, validation_alias="TMDB_READ_TOKEN")
    api_token: str | None = Field(default=None, validation_alias="API_TOKEN")
    jellyfin_url: str | None = Field(default=None, validation_alias="JELLYFIN_URL")
    jellyfin_api_key: str | None = Field(default=None, validation_alias="JELLYFIN_API_KEY")
    library_roots: list[LibraryRoot] = Field(default_factory=list)

    @classmethod
    def load(cls, config_path: Path | None = None) -> "Settings":
        path = config_path or Path("config.toml")
        values: dict[str, Any] = {}
        if path.exists():
            with path.open("rb") as file:
                config = tomllib.load(file)
            values.update(config.get("server", {}))
            values.update(config.get("paths", {}))
            values["library_roots"] = config.get("library_roots", [])

        for env_name, setting_name in (
            ("HOST", "host"),
            ("PORT", "port"),
            ("DATA_DIR", "data_dir"),
        ):
            if env_name in os.environ:
                values[setting_name] = os.environ[env_name]

        settings = cls(**values)

        base = path.parent
        settings.data_dir = (
            (base / settings.data_dir).resolve()
            if not settings.data_dir.is_absolute()
            else settings.data_dir
        )
        settings.library_roots = [
            root.model_copy(
                update={
                    "path": (
                        (base / root.path).resolve()
                        if not root.path.is_absolute()
                        else root.path
                    )
                }
            )
            for root in settings.library_roots
        ]
        return settings
