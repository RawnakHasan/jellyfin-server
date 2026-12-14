from typing import Literal

from pydantic import BaseModel, Field


class SeasonRequest(BaseModel):
    number: int = Field(ge=0)
    episode_count: int = Field(ge=0)
    titles: list[str] | None = None
    multi_episode_ranges: list[list[int]] = Field(default_factory=list)
    split_episodes: dict[int, list[int]] = Field(default_factory=dict)


class PlanRequest(BaseModel):
    root_id: str
    dest_subpath: str | None = None
    media_type: Literal["movie", "show"]
    title: str = Field(min_length=1)
    year: int | None = None
    provider_ids: dict[str, str | int] = Field(default_factory=dict)
    seasons: list[SeasonRequest] = Field(default_factory=list)
    specials_count: int = Field(default=0, ge=0)
    movie_versions: list[str] = Field(default_factory=list)
    options: dict[str, str | bool] = Field(default_factory=dict)


class PlanEntry(BaseModel):
    rel_path: str
    type: Literal["dir", "file"]


class TreeNode(BaseModel):
    name: str
    type: Literal["dir", "file"]
    children: list["TreeNode"] = Field(default_factory=list)


class Plan(BaseModel):
    entries: list[PlanEntry]
    tree: TreeNode = Field(default_factory=lambda: TreeNode(name="", type="dir"))
