import pytest

from app.core.config import DEV_JWT_SECRET, Settings


def test_cors_origins_split_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, http://b.test")

    assert Settings(_env_file=None).cors_origins == ["http://a.test", "http://b.test"]


@pytest.mark.parametrize("secret", [DEV_JWT_SECRET, "too-short"])
def test_production_rejects_weak_jwt_secret(secret: str) -> None:
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(_env_file=None, app_env="production", jwt_secret=secret)


def test_production_accepts_strong_jwt_secret() -> None:
    settings = Settings(_env_file=None, app_env="production", jwt_secret="x" * 32)

    assert settings.app_env == "production"


def test_development_allows_default_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)

    assert Settings(_env_file=None, app_env="development").jwt_secret == DEV_JWT_SECRET
