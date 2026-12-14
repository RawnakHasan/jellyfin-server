from typing import Literal

from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    provider: str
    id: str
    media_type: Literal["movie", "show"]
    title: str
    original_title: str | None = None
    year: int | None = None
    poster_url: str | None = None
    overview: str | None = None


class SeasonInfo(BaseModel):
    number: int
    name: str
    episode_count: int
    air_year: int | None = None


class TitleDetails(BaseModel):
    provider: str
    id: str
    media_type: Literal["movie", "show"]
    title: str
    original_title: str | None = None
    year: int | None = None
    poster_url: str | None = None
    overview: str | None = None
    provider_ids: dict[str, str] = Field(default_factory=dict)
    seasons: list[SeasonInfo] = Field(default_factory=list)
    specials_count: int = 0


class EpisodeInfo(BaseModel):
    season: int
    number: int
    title: str | None = None
    air_date: str | None = None
    aired: bool = False
