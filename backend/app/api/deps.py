"""Shared FastAPI dependencies."""

from collections.abc import Generator

from sqlalchemy.orm import Session

from app.db.session import SessionLocal


def get_db() -> Generator[Session]:
    """Yield a database session for one request; commits are the service's job."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
