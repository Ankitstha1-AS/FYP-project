"""Unit tests for the MovieLens movie seeder's pure helpers and CSV link handling."""

import logging
from pathlib import Path

import pytest

from app.cli.seed_movies import (
    _load_links,
    format_imdb_id,
    parse_genres,
    parse_title,
    parse_tmdb_id,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Toy Story (1995)", ("Toy Story", 1995)),
        ("Heat", ("Heat", None)),
        ("Babylon 5 (1994)", ("Babylon 5", 1994)),
        ("  Jumanji (1995)  ", ("Jumanji", 1995)),
        ("Matrix,  The   (1999)", ("Matrix, The", 1999)),
        ("1984 (1984)", ("1984", 1984)),
        ("(1995)", ("", 1995)),
        ("Mr. (2001) Returns", ("Mr. (2001) Returns", None)),
        ("   Spaced   Title  ", ("Spaced Title", None)),
    ],
)
def test_parse_title(raw: str, expected: tuple[str, int | None]) -> None:
    assert parse_title(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Adventure|Animation|Children", ["Adventure", "Animation", "Children"]),
        ("Drama", ["Drama"]),
        ("(no genres listed)", []),
        ("", []),
        ("   ", []),
        ("Comedy||Romance|", ["Comedy", "Romance"]),
    ],
)
def test_parse_genres(raw: str, expected: list[str]) -> None:
    assert parse_genres(raw) == expected


def test_format_imdb_id_pads_to_seven_digits() -> None:
    assert format_imdb_id("114709") == "tt0114709"
    assert format_imdb_id("0113497") == "tt0113497"


def test_format_imdb_id_empty_is_none() -> None:
    assert format_imdb_id("") is None
    assert format_imdb_id("  ") is None


def test_parse_tmdb_id() -> None:
    assert parse_tmdb_id("862") == 862
    assert parse_tmdb_id(" 8844 ") == 8844
    assert parse_tmdb_id("") is None


def test_load_links_keeps_tmdb_id_on_first_movie_only(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    links = tmp_path / "links.csv"
    links.write_text(
        "movieId,imdbId,tmdbId\n1,0114709,862\n2,0113497,862\n3,0113228,\n4,0113041,862\n",
        encoding="utf-8",
    )

    with caplog.at_level(logging.WARNING):
        result = _load_links(links)

    assert result == {
        1: ("tt0114709", 862),
        2: ("tt0113497", None),
        3: ("tt0113228", None),
        4: ("tt0113041", None),
    }
    duplicates = [r for r in caplog.records if "duplicate tmdbId" in r.getMessage()]
    assert len(duplicates) == 2
    assert all(r.levelno == logging.WARNING for r in duplicates)
