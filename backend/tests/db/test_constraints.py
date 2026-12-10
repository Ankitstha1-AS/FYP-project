from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Feedback, ModelVersion, Movie, Rating, User, WatchlistItem

FAKE_HASH = "not-a-real-hash"


def _user(email: str, **fields: str) -> User:
    return User(email=email, password_hash=FAKE_HASH, display_name="Viewer", **fields)


@pytest.fixture
def user(session: Session) -> User:
    row = _user("viewer@example.com")
    session.add(row)
    session.flush()
    return row


@pytest.fixture
def movie(session: Session) -> Movie:
    row = Movie(ml_movie_id=1, title="Toy Story", year=1995, genres=["Animation", "Comedy"])
    session.add(row)
    session.flush()
    return row


def _flush_fails(session: Session, row: object) -> None:
    session.add(row)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_user_defaults(session: Session, user: User) -> None:
    session.refresh(user)

    assert user.role == "viewer"
    assert user.is_active is True
    assert user.preferred_genres == []
    assert user.created_at is not None
    assert user.updated_at is not None


def test_user_email_unique(session: Session, user: User) -> None:
    _flush_fails(session, _user(user.email))


def test_user_role_checked(session: Session) -> None:
    _flush_fails(session, _user("a@example.com", role="root"))


@pytest.mark.parametrize("score", ["0.5", "3.5", "5.0"])
def test_rating_accepts_half_steps(session: Session, user: User, movie: Movie, score: str) -> None:
    session.add(Rating(user_id=user.id, movie_id=movie.id, score=Decimal(score)))
    session.flush()


@pytest.mark.parametrize("score", ["0.0", "5.5", "3.3"])
def test_rating_rejects_bad_scores(session: Session, user: User, movie: Movie, score: str) -> None:
    _flush_fails(session, Rating(user_id=user.id, movie_id=movie.id, score=Decimal(score)))


def test_rating_unique_per_user_and_movie(session: Session, user: User, movie: Movie) -> None:
    session.add(Rating(user_id=user.id, movie_id=movie.id, score=Decimal("4.0")))
    session.flush()

    _flush_fails(session, Rating(user_id=user.id, movie_id=movie.id, score=Decimal("2.0")))


def test_watchlist_unique_per_user_and_movie(session: Session, user: User, movie: Movie) -> None:
    session.add(WatchlistItem(user_id=user.id, movie_id=movie.id))
    session.flush()

    _flush_fails(session, WatchlistItem(user_id=user.id, movie_id=movie.id))


def test_feedback_kind_checked(session: Session, user: User, movie: Movie) -> None:
    _flush_fails(session, Feedback(user_id=user.id, movie_id=movie.id, kind="meh"))


def test_deleting_user_cascades_to_their_rows(session: Session, user: User, movie: Movie) -> None:
    session.add_all(
        [
            Rating(user_id=user.id, movie_id=movie.id, score=Decimal("4.0")),
            WatchlistItem(user_id=user.id, movie_id=movie.id),
            Feedback(user_id=user.id, movie_id=movie.id, kind="thumbs_up"),
        ]
    )
    session.flush()

    session.delete(user)
    session.flush()

    for model in (Rating, WatchlistItem, Feedback):
        assert session.scalar(select(func.count()).select_from(model)) == 0


def test_only_one_active_model_version(session: Session) -> None:
    session.add(ModelVersion(version="v001", path="/r/v001", manifest={}, is_active=True))
    session.flush()

    _flush_fails(session, ModelVersion(version="v002", path="/r/v002", manifest={}, is_active=True))


def test_inactive_model_versions_allowed(session: Session) -> None:
    session.add_all(
        [ModelVersion(version=f"v00{i}", path=f"/r/v00{i}", manifest={}) for i in range(1, 4)]
    )
    session.flush()


def test_full_text_search_matches_title_and_overview(session: Session, movie: Movie) -> None:
    movie.overview = "A cowboy doll is threatened by a new spaceman figure."
    session.flush()

    def search(query: str) -> list[str]:
        stmt = select(Movie.title).where(
            Movie.search_vector.op("@@")(func.plainto_tsquery("english", query))
        )
        return list(session.scalars(stmt))

    assert search("toy") == ["Toy Story"]
    assert search("cowboys") == ["Toy Story"]  # stemmed
    assert search("dinosaur") == []
