import unicodedata

import pytest

from app.naming.naming import (
    episode_file_name,
    movie_file_name,
    movie_folder_name,
    placeholder_extension,
    sanitize_component,
    season_folder_name,
    show_folder_name,
)


def test_sanitize_component_rules() -> None:
    assert sanitize_component(" Mission: Impossible ") == "Mission - Impossible"
    assert sanitize_component("Fate/Zero") == "Fate-Zero"
    assert sanitize_component("What If...?") == "What If..."
    assert sanitize_component("a\\b") == "a-b"
    assert sanitize_component("*Title* | Test") == "Title Test"


def test_sanitize_component_normalizes_unicode() -> None:
    decomposed = "Cafe\u0301"
    result = sanitize_component(decomposed)
    assert result == "Caf\u00e9"
    assert unicodedata.is_normalized("NFC", result)


def test_sanitize_component_preserves_suffix_and_limit() -> None:
    suffix = " (2021) [imdbid-tt12801262].disc"
    result = sanitize_component("A" * 300, suffix)
    assert len(result.encode("utf-8")) <= 255
    assert result.endswith(suffix)
    assert result.startswith("A")


def test_movie_names() -> None:
    assert movie_folder_name("Blade Runner", 1982) == "Blade Runner (1982)"
    assert (
        movie_folder_name("Movie", 2021, {"imdb": "tt12801262"})
        == "Movie (2021) [imdbid-tt12801262]"
    )
    assert (
        movie_file_name("Blade Runner", 1982) == "Blade Runner (1982).disc"
    )
    assert (
        movie_file_name("Movie", 2021, "1080p") == "Movie (2021) - 1080p.disc"
    )


def test_show_names_and_episode_padding() -> None:
    assert show_folder_name("Example Show", 2020) == "Example Show (2020)"
    assert show_folder_name("Show", 2018, {"tvdb": 12345}) == "Show (2018) [tvdbid-12345]"
    assert season_folder_name(0) == "Season 00"
    assert season_folder_name(1) == "Season 01"
    assert episode_file_name("Example Show", 1, 1) == "Example Show S01E01.disc"
    assert episode_file_name("Show", 1, 1, end_episode=2) == "Show S01E01-E02.disc"
    assert episode_file_name("Show", 2, 3, part=1) == "Show S02E03 Part 1.disc"
    assert (
        episode_file_name(
            "Show",
            1,
            100,
            episode_title="The Last",
            include_episode_title=True,
        )
        == "Show S01E100 - The Last.disc"
    )


def test_placeholder_extensions() -> None:
    assert placeholder_extension("disc") == ".disc"
    assert placeholder_extension("disc_dvd") == ".dvd.disc"
    assert placeholder_extension("disc_bluray") == ".bluray.disc"
    assert placeholder_extension("empty_mkv") == ".mkv"


def test_invalid_placeholder_and_excessive_suffix() -> None:
    with pytest.raises(ValueError, match="Unknown placeholder style"):
        placeholder_extension("invalid")
    with pytest.raises(ValueError, match="suffix is longer"):
        sanitize_component("Title", "X" * 256)
