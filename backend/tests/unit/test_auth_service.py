"""AuthService business rules with repositories and the session mocked."""

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, create_autospec

import pytest
from argon2 import PasswordHasher
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.db.models import RefreshToken, User
from app.repositories.refresh_token import RefreshTokenRepository
from app.repositories.user import UserRepository
from app.services.auth import AuthService

PASSWORD = "correct-horse-battery"  # noqa: S105  # test fixture value
TEST_SECRET = "unit-test-secret-at-least-32-bytes-long"  # noqa: S105  # test-only key
SETTINGS = Settings(_env_file=None, jwt_secret=TEST_SECRET)
PASSWORD_HASH = hash_password(PASSWORD)


class Deps:
    """The mocks behind one AuthService."""

    def __init__(self) -> None:
        self.db = create_autospec(Session, instance=True)
        self.users = create_autospec(UserRepository, instance=True)
        self.tokens = create_autospec(RefreshTokenRepository, instance=True)
        self.service = AuthService(self.db, SETTINGS, self.users, self.tokens)


@pytest.fixture
def deps() -> Deps:
    return Deps()


def _user(**fields: object) -> User:
    values: dict[str, object] = {
        "id": 1,
        "email": "ana@example.com",
        "password_hash": PASSWORD_HASH,
        "display_name": "Ana",
        "role": "viewer",
        "is_active": True,
    }
    values.update(fields)
    return User(**values)


def _stored_refresh(user_id: int = 1, **fields: object) -> tuple[str, RefreshToken]:
    issued = create_token(user_id, "refresh", SETTINGS)
    row = RefreshToken(user_id=user_id, jti=issued.jti, expires_at=issued.expires_at, **fields)
    return issued.token, row


# --- register ---------------------------------------------------------------------------


def test_register_hashes_password_normalises_email_and_commits(deps: Deps) -> None:
    deps.users.get_by_email.return_value = None

    user = deps.service.register("  Ana@Example.COM ", PASSWORD, "Ana")

    deps.users.get_by_email.assert_called_once_with("ana@example.com")
    deps.users.add.assert_called_once_with(user)
    deps.db.commit.assert_called_once()
    assert user.email == "ana@example.com"
    assert user.password_hash != PASSWORD
    assert verify_password(user.password_hash, PASSWORD)


def test_register_duplicate_email_conflicts(deps: Deps) -> None:
    deps.users.get_by_email.return_value = _user()

    with pytest.raises(ConflictError):
        deps.service.register("ana@example.com", PASSWORD, "Ana")

    deps.users.add.assert_not_called()
    deps.db.commit.assert_not_called()


def test_register_race_on_insert_conflicts_and_rolls_back(deps: Deps) -> None:
    deps.users.get_by_email.return_value = None
    deps.users.add.side_effect = IntegrityError("INSERT", {}, Exception("duplicate"))

    with pytest.raises(ConflictError):
        deps.service.register("ana@example.com", PASSWORD, "Ana")

    deps.db.rollback.assert_called_once()
    deps.db.commit.assert_not_called()


# --- login ------------------------------------------------------------------------------


def test_login_issues_pair_and_stores_refresh_jti(deps: Deps) -> None:
    deps.users.get_by_email.return_value = _user()

    pair = deps.service.login(" ANA@example.com", PASSWORD)

    deps.users.get_by_email.assert_called_once_with("ana@example.com")
    assert decode_token(pair.access_token, "access", SETTINGS).user_id == 1
    refresh = decode_token(pair.refresh_token, "refresh", SETTINGS)
    stored: RefreshToken = deps.tokens.add.call_args.args[0]
    assert (stored.user_id, stored.jti) == (1, refresh.jti)
    assert pair.token_type == "bearer"  # noqa: S105  # token kind, not a secret
    deps.db.commit.assert_called_once()


@pytest.mark.parametrize(
    ("found", "password"),
    [
        (None, PASSWORD),  # unknown email
        (_user(), "wrong-password"),  # wrong password
        (_user(is_active=False), PASSWORD),  # inactive user
    ],
)
def test_login_failures_share_one_generic_error(
    deps: Deps, found: User | None, password: str
) -> None:
    deps.users.get_by_email.return_value = found

    with pytest.raises(UnauthorizedError) as excinfo:
        deps.service.login("ana@example.com", password)

    assert excinfo.value.message == "Incorrect email or password."
    deps.tokens.add.assert_not_called()
    deps.db.commit.assert_not_called()


def test_login_rehashes_outdated_hash(deps: Deps) -> None:
    weak = PasswordHasher(time_cost=1, memory_cost=1024, parallelism=1).hash(PASSWORD)
    user = _user(password_hash=weak)
    deps.users.get_by_email.return_value = user

    deps.service.login("ana@example.com", PASSWORD)

    assert user.password_hash != weak
    assert verify_password(user.password_hash, PASSWORD)


def test_login_keeps_current_hash(deps: Deps) -> None:
    user = _user()
    deps.users.get_by_email.return_value = user

    deps.service.login("ana@example.com", PASSWORD)

    assert user.password_hash == PASSWORD_HASH


# --- refresh ----------------------------------------------------------------------------


def test_refresh_rotates_token(deps: Deps) -> None:
    token, row = _stored_refresh()
    deps.tokens.get_by_jti_for_update.return_value = row
    deps.users.get.return_value = _user()

    pair = deps.service.refresh(token)

    assert row.revoked_at is not None
    new_row: RefreshToken = deps.tokens.add.call_args.args[0]
    assert new_row.jti == decode_token(pair.refresh_token, "refresh", SETTINGS).jti
    assert new_row.jti != row.jti
    deps.db.commit.assert_called_once()


def test_refresh_reuse_of_revoked_token_revokes_all(deps: Deps) -> None:
    token, row = _stored_refresh(revoked_at=datetime.now(UTC))
    deps.tokens.get_by_jti_for_update.return_value = row

    with pytest.raises(UnauthorizedError):
        deps.service.refresh(token)

    deps.tokens.revoke_all_active.assert_called_once()
    assert deps.tokens.revoke_all_active.call_args.args[0] == 1
    deps.db.commit.assert_called_once()
    deps.tokens.add.assert_not_called()


def test_refresh_unknown_jti_rejected(deps: Deps) -> None:
    token, _ = _stored_refresh()
    deps.tokens.get_by_jti_for_update.return_value = None

    with pytest.raises(UnauthorizedError):
        deps.service.refresh(token)

    deps.tokens.add.assert_not_called()


def test_refresh_jti_of_another_user_rejected(deps: Deps) -> None:
    token, row = _stored_refresh(user_id=1)
    row.user_id = 2
    deps.tokens.get_by_jti_for_update.return_value = row

    with pytest.raises(UnauthorizedError):
        deps.service.refresh(token)


def test_refresh_expired_row_rejected(deps: Deps) -> None:
    token, row = _stored_refresh()
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)  # revoked server-side early
    deps.tokens.get_by_jti_for_update.return_value = row
    deps.users.get.return_value = _user()

    with pytest.raises(UnauthorizedError):
        deps.service.refresh(token)

    assert row.revoked_at is None


@pytest.mark.parametrize("user", [None, _user(is_active=False)])
def test_refresh_for_missing_or_inactive_user_rejected(deps: Deps, user: User | None) -> None:
    token, row = _stored_refresh()
    deps.tokens.get_by_jti_for_update.return_value = row
    deps.users.get.return_value = user

    with pytest.raises(UnauthorizedError):
        deps.service.refresh(token)

    deps.tokens.add.assert_not_called()


def test_refresh_rejects_access_token(deps: Deps) -> None:
    access = create_token(1, "access", SETTINGS).token

    with pytest.raises(UnauthorizedError):
        deps.service.refresh(access)

    deps.tokens.get_by_jti_for_update.assert_not_called()


# --- logout -----------------------------------------------------------------------------


def test_logout_revokes_token(deps: Deps) -> None:
    token, row = _stored_refresh()
    deps.tokens.get_by_jti_for_update.return_value = row

    deps.service.logout(token)

    assert row.revoked_at is not None
    deps.db.commit.assert_called_once()


@pytest.mark.parametrize("row", [None, _stored_refresh(revoked_at=datetime.now(UTC))[1]])
def test_logout_is_idempotent(deps: Deps, row: RefreshToken | None) -> None:
    token, _ = _stored_refresh()
    deps.tokens.get_by_jti_for_update.return_value = row
    before = row.revoked_at if row else None

    deps.service.logout(token)

    assert (row.revoked_at if row else None) == before
    deps.db.commit.assert_not_called()


def test_logout_invalid_token_rejected(deps: Deps) -> None:
    with pytest.raises(UnauthorizedError):
        deps.service.logout("garbage")


# --- access tokens ----------------------------------------------------------------------


def test_user_for_access_token_returns_user(deps: Deps) -> None:
    user = _user()
    deps.users.get.return_value = user

    assert deps.service.user_for_access_token(create_token(1, "access", SETTINGS).token) is user
    deps.users.get.assert_called_once_with(1)


@pytest.mark.parametrize("user", [None, _user(is_active=False)])
def test_user_for_access_token_missing_or_inactive(deps: Deps, user: User | None) -> None:
    deps.users.get.return_value = user

    with pytest.raises(UnauthorizedError):
        deps.service.user_for_access_token(create_token(1, "access", SETTINGS).token)


def test_default_repositories_are_built_from_session() -> None:
    db = MagicMock(spec=Session)

    service = AuthService(db, SETTINGS)

    assert isinstance(service.users, UserRepository)
    assert isinstance(service.tokens, RefreshTokenRepository)
