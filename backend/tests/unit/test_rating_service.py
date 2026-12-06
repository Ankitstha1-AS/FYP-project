"""RatingService business rules with the repository and session mocked."""

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.models import Rating
from app.repositories.rating import RatingRepository
from app.services.rating import RatingService


class Deps:
    def __init__(self) -> None:
        self.db = create_autospec(Session, instance=True)
        self.repo = create_autospec(RatingRepository, instance=True)
        self.service = RatingService(self.db, self.repo)


@pytest.fixture
def deps() -> Deps:
    return Deps()


def test_upsert_creates(deps: Deps) -> None:
    deps.repo.movie_exists.return_value = True
    deps.repo.get.return_value = None
    created_row = Rating(user_id=1, movie_id=2, score=Decimal("4.5"))
    deps.repo.add.return_value = created_row

    rating, created = deps.service.upsert(1, 2, 4.5)

    assert created is True
    assert rating is created_row
    deps.repo.add.assert_called_once_with(1, 2, Decimal("4.5"))
    deps.db.commit.assert_called_once()


def test_upsert_updates(deps: Deps) -> None:
    deps.repo.movie_exists.return_value = True
    existing = Rating(user_id=1, movie_id=2, score=Decimal("1.0"))
    deps.repo.get.return_value = existing

    rating, created = deps.service.upsert(1, 2, 3.5)

    assert created is False
    assert rating.score == Decimal("3.5")
    deps.repo.add.assert_not_called()
    deps.db.commit.assert_called_once()


def test_upsert_unknown_movie(deps: Deps) -> None:
    deps.repo.movie_exists.return_value = False

    with pytest.raises(NotFoundError):
        deps.service.upsert(1, 99, 3.0)

    deps.db.commit.assert_not_called()


def test_get_returns_rating(deps: Deps) -> None:
    existing = Rating(user_id=1, movie_id=2, score=Decimal("2.0"))
    deps.repo.get.return_value = existing

    assert deps.service.get(1, 2) is existing


def test_get_missing(deps: Deps) -> None:
    deps.repo.get.return_value = None

    with pytest.raises(NotFoundError):
        deps.service.get(1, 2)


def test_delete_removes_and_commits(deps: Deps) -> None:
    existing = Rating(user_id=1, movie_id=2, score=Decimal("2.0"))
    deps.repo.get.return_value = existing

    deps.service.delete(1, 2)

    deps.repo.delete.assert_called_once_with(existing)
    deps.db.commit.assert_called_once()


def test_delete_missing(deps: Deps) -> None:
    deps.repo.get.return_value = None

    with pytest.raises(NotFoundError):
        deps.service.delete(1, 2)

    deps.db.commit.assert_not_called()


def test_list_builds_page(deps: Deps) -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    movie = SimpleNamespace(id=2, title="Heat", year=1995, genres=["Crime"], poster_path=None)
    rating = SimpleNamespace(score=Decimal("4.5"), updated_at=now)
    deps.repo.list_for_user.return_value = ([(rating, movie)], 7)

    page = deps.service.list(1, page=2, page_size=3)

    deps.repo.list_for_user.assert_called_once_with(1, 3, 3)
    assert (page.total, page.page, page.page_size) == (7, 2, 3)
    assert page.items[0].score == 4.5
    assert page.items[0].movie.title == "Heat"
