from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect

EXPECTED_TABLES = {
    "users",
    "movies",
    "ratings",
    "feedback",
    "watchlist",
    "model_versions",
    "recommendation_logs",
    "refresh_tokens",
}


def test_upgrade_creates_all_tables(engine: Engine) -> None:
    tables = set(inspect(engine).get_table_names())

    assert tables >= EXPECTED_TABLES


def test_downgrade_then_upgrade_round_trips(alembic_config: Config, engine: Engine) -> None:
    command.downgrade(alembic_config, "base")
    assert not EXPECTED_TABLES & set(inspect(engine).get_table_names())

    command.upgrade(alembic_config, "head")
    assert set(inspect(engine).get_table_names()) >= EXPECTED_TABLES


def test_models_match_migrations(alembic_config: Config) -> None:
    # Fails if a model was changed without a new migration.
    command.check(alembic_config)
