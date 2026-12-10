from sqlalchemy import text

from app.api.deps import get_db


def test_get_db_yields_working_session_and_closes() -> None:
    gen = get_db()
    db = next(gen)
    try:
        assert db.execute(text("SELECT 1")).scalar() == 1
    finally:
        gen.close()
