from app.plans.builder import build_plan
from app.plans.models import PlanRequest, SeasonRequest


def test_movie_golden_plan() -> None:
    plan = build_plan(
        PlanRequest(
            root_id="movies",
            media_type="movie",
            title="Blade Runner",
            year=1982,
        )
    )

    assert [entry.rel_path for entry in plan.entries] == [
        "Blade Runner (1982)",
        "Blade Runner (1982)/Blade Runner (1982).disc",
    ]


def test_movie_versions_and_provider_tag() -> None:
    plan = build_plan(
        PlanRequest(
            root_id="movies",
            media_type="movie",
            title="Movie",
            year=2021,
            provider_ids={"imdb": "tt12801262"},
            movie_versions=["1080p", "4K"],
        )
    )

    assert plan.entries[0].rel_path == "Movie (2021) [imdbid-tt12801262]"
    assert plan.entries[1].rel_path.endswith("Movie (2021) - 1080p.disc")
    assert plan.entries[2].rel_path.endswith("Movie (2021) - 4K.disc")


def test_show_golden_plan() -> None:
    plan = build_plan(
        PlanRequest(
            root_id="shows",
            media_type="show",
            title="Series Name A",
            year=2010,
            specials_count=2,
            seasons=[
                SeasonRequest(
                    number=1,
                    episode_count=4,
                    multi_episode_ranges=[[1, 2]],
                ),
                SeasonRequest(
                    number=2,
                    episode_count=3,
                    split_episodes={3: [1, 2]},
                ),
            ],
        )
    )

    paths = [entry.rel_path for entry in plan.entries]
    assert "Series Name A (2010)/Season 00/Series Name A S00E01.disc" in paths
    assert "Series Name A (2010)/Season 00/Series Name A S00E02.disc" in paths
    assert "Series Name A (2010)/Season 01/Series Name A S01E01-E02.disc" in paths
    assert "Series Name A (2010)/Season 01/Series Name A S01E03.disc" in paths
    assert "Series Name A (2010)/Season 01/Series Name A S01E04.disc" in paths
    assert "Series Name A (2010)/Season 02/Series Name A S02E03 Part 1.disc" in paths
    assert "Series Name A (2010)/Season 02/Series Name A S02E03 Part 2.disc" in paths


def test_episode_title_option_and_dest_subpath() -> None:
    plan = build_plan(
        PlanRequest(
            root_id="shows",
            dest_subpath="Nested/Shows",
            media_type="show",
            title="Example Show",
            year=2020,
            seasons=[
                SeasonRequest(
                    number=1,
                    episode_count=1,
                    titles=["Pilot"],
                )
            ],
            options={"include_episode_titles": True},
        )
    )

    assert plan.entries[0].rel_path == "Nested/Shows"
    assert plan.entries[-1].rel_path.endswith(
        "Example Show (2020)/Season 01/Example Show S01E01 - Pilot.disc"
    )
    assert plan.tree.children[0].name == "Nested"
