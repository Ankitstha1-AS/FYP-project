from datetime import UTC, datetime, timedelta

import jwt
import pytest
from argon2 import PasswordHasher

from app.core.config import Settings
from app.core.errors import UnauthorizedError
from app.core.security import (
    TokenType,
    create_token,
    decode_token,
    dummy_password_hash,
    hash_password,
    password_needs_rehash,
    verify_password,
)

PASSWORD = "correct-horse-battery"  # noqa: S105  # test fixture value
TEST_SECRET = "unit-test-secret-at-least-32-bytes-long"  # noqa: S105  # test-only key
SETTINGS = Settings(_env_file=None, jwt_secret=TEST_SECRET)


def test_hash_is_argon2id_and_verifies() -> None:
    hashed = hash_password(PASSWORD)

    assert hashed.startswith("$argon2id$")
    assert PASSWORD not in hashed
    assert verify_password(hashed, PASSWORD)
    assert not verify_password(hashed, "wrong-password")


def test_verify_returns_false_for_garbage_hash() -> None:
    assert not verify_password("not-a-hash", PASSWORD)


def test_needs_rehash_detects_old_parameters() -> None:
    weak = PasswordHasher(time_cost=1, memory_cost=1024, parallelism=1).hash(PASSWORD)

    assert password_needs_rehash(weak)
    assert not password_needs_rehash(hash_password(PASSWORD))


def test_dummy_hash_is_cached_and_valid() -> None:
    assert dummy_password_hash() is dummy_password_hash()
    assert not verify_password(dummy_password_hash(), PASSWORD)


@pytest.mark.parametrize("token_type", ["access", "refresh"])
def test_token_round_trip(token_type: TokenType) -> None:
    issued = create_token(42, token_type, SETTINGS)

    claims = decode_token(issued.token, token_type, SETTINGS)

    assert claims.user_id == 42
    assert claims.jti == issued.jti
    assert claims.expires_at == issued.expires_at.replace(microsecond=0)


def test_token_lifetimes_follow_settings() -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC)

    access = create_token(1, "access", SETTINGS, now=now)
    refresh = create_token(1, "refresh", SETTINGS, now=now)

    assert access.expires_at - now == timedelta(minutes=SETTINGS.jwt_access_minutes)
    assert refresh.expires_at - now == timedelta(days=SETTINGS.jwt_refresh_days)


def test_token_claims_are_complete() -> None:
    issued = create_token(7, "access", SETTINGS)

    claims = jwt.decode(issued.token, SETTINGS.jwt_secret, algorithms=["HS256"])

    assert set(claims) == {"sub", "type", "iat", "exp", "jti"}
    assert claims["sub"] == "7"
    assert claims["type"] == "access"


def test_each_token_has_unique_jti() -> None:
    assert create_token(1, "refresh", SETTINGS).jti != create_token(1, "refresh", SETTINGS).jti


def test_expired_token_rejected() -> None:
    past = datetime.now(UTC) - timedelta(days=30)
    issued = create_token(1, "access", SETTINGS, now=past)

    with pytest.raises(UnauthorizedError):
        decode_token(issued.token, "access", SETTINGS)


@pytest.mark.parametrize(("issued_as", "expected"), [("access", "refresh"), ("refresh", "access")])
def test_wrong_token_type_rejected(issued_as: TokenType, expected: TokenType) -> None:
    issued = create_token(1, issued_as, SETTINGS)

    with pytest.raises(UnauthorizedError):
        decode_token(issued.token, expected, SETTINGS)


def test_bad_signature_rejected() -> None:
    other = Settings(_env_file=None, jwt_secret=TEST_SECRET[::-1])
    issued = create_token(1, "access", other)

    with pytest.raises(UnauthorizedError):
        decode_token(issued.token, "access", SETTINGS)


@pytest.mark.parametrize(
    "claims",
    [
        {"type": "access", "sub": "1"},  # missing iat/exp/jti
        {"type": "access", "sub": "abc", "iat": 0, "exp": 2**40, "jti": "x"},  # non-numeric sub
    ],
)
def test_malformed_claims_rejected(claims: dict[str, object]) -> None:
    token = jwt.encode(claims, SETTINGS.jwt_secret, algorithm="HS256")

    with pytest.raises(UnauthorizedError):
        decode_token(token, "access", SETTINGS)


def test_garbage_token_rejected() -> None:
    with pytest.raises(UnauthorizedError) as excinfo:
        decode_token("not.a.jwt", "access", SETTINGS)

    assert excinfo.value.headers == {"WWW-Authenticate": "Bearer"}
