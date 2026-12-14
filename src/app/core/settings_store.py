import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel


class UserSettings(BaseModel):
    placeholder_style: Literal["disc", "disc_dvd", "disc_bluray", "empty_mkv"] = "disc"
    include_episode_titles: bool = False
    provider_tag: Literal["none", "tmdbid", "imdbid", "tvdbid"] = "none"
    include_unaired: bool = False
    year_in_folder: bool = True


class SettingsStore:
    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "settings.json"
        self._settings = self.load()

    def load(self) -> UserSettings:
        if not self.path.exists():
            return UserSettings()
        try:
            return UserSettings.model_validate_json(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, ValueError):
            return UserSettings()

    def get(self) -> UserSettings:
        return self._settings.model_copy(deep=True)

    def patch(self, updates: dict[str, object]) -> UserSettings:
        current = self.get().model_dump()
        current.update(updates)
        self._settings = UserSettings.model_validate(current)
        self.path.write_text(
            self._settings.model_dump_json(indent=2),
            encoding="utf-8",
        )
        return self.get()
