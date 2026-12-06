from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from app.core.errors import NotFoundError
from app.services import movie_service
from app.services.movie_service import InvalidYearRangeError

REPO = "app.services.movie_service.movie_repository"


def _row(movie_id: int) -> Any:
    return SimpleNamespace(
        id=movie_id, title=f"M{movie_id}", year=2000, genres=["Drama"], poster_path=None
    )


def test_list_movies_computes_offset_and_page() -> None:
    with patch(f"{REPO}.search_movies", return_value=([_row(1), _row(2)], 42)) as repo:
        page = movie_service.list_movies(MagicMock(), page=3, page_size=10, q="  toys ")
    kwargs = repo.call_args.kwargs
    assert kwargs["offset"] == 20
    assert kwargs["limit"] == 10
    assert kwargs["q"] == "toys"
    assert (page.total, page.page, page.page_size) == (42, 3, 10)
    assert [m.id for m in page.items] == [1, 2]


def test_list_movies_blank_q_is_ignored() -> None:
    with patch(f"{REPO}.search_movies", return_value=([], 0)) as repo:
        movie_service.list_movies(MagicMock(), page=1, page_size=20, q="   ")
    assert repo.call_args.kwargs["q"] is None


def test_invalid_year_range_raises_without_querying() -> None:
    with patch(f"{REPO}.search_movies") as repo, pytest.raises(InvalidYearRangeError) as exc:
        movie_service.list_movies(MagicMock(), page=1, page_size=20, year_from=2000, year_to=1990)
    assert exc.value.code == "INVALID_YEAR_RANGE"
    assert exc.value.status_code == 400
    repo.assert_not_called()


def test_equal_years_are_valid() -> None:
    with patch(f"{REPO}.search_movies", return_value=([], 0)):
        page = movie_service.list_movies(
            MagicMock(), page=1, page_size=20, year_from=1995, year_to=1995
        )
    assert page.items == []


def test_get_movie_not_found() -> None:
    with patch(f"{REPO}.get_movie", return_value=None), pytest.raises(NotFoundError):
        movie_service.get_movie(MagicMock(), 9)


def test_get_movie_returns_row() -> None:
    row = _row(5)
    with patch(f"{REPO}.get_movie", return_value=row):
        assert movie_service.get_movie(MagicMock(), 5) is row


def test_list_genres_delegates() -> None:
    with patch(f"{REPO}.list_genres", return_value=["A", "B"]):
        assert movie_service.list_genres(MagicMock()) == ["A", "B"]
