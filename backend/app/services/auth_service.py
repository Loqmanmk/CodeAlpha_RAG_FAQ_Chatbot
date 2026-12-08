"""Admin sign-in: check credentials, issue and verify session tokens."""

import asyncio
import hmac
from datetime import timedelta

from app.core.config import Settings
from app.core.exceptions import AdminDisabledError, InvalidCredentialsError
from app.core.logging import get_logger
from app.core.security import create_token, read_token, verify_password

logger = get_logger(__name__)


class AuthService:
    """One admin account, configured through the environment (no user table).

    Credentials never live in code or the database: the username, an argon2
    hash of the password and the JWT secret come from settings.
    """

    def __init__(self, settings: Settings) -> None:
        self._username = settings.admin_username
        self._hash = settings.admin_password_hash
        self._secret = settings.jwt_secret
        self.token_ttl = timedelta(minutes=settings.jwt_ttl_minutes)

    @property
    def enabled(self) -> bool:
        """False when admin credentials are not configured."""
        return self._username is not None

    async def login(self, username: str, password: str) -> str:
        """Return a session token, or raise ``InvalidCredentialsError``."""
        if self._username is None or self._hash is None or self._secret is None:
            raise AdminDisabledError
        # Always run the (slow) hash check, even for a wrong username, so response
        # time does not reveal whether a username exists.
        password_ok = await asyncio.to_thread(
            verify_password, self._hash.get_secret_value(), password
        )
        username_ok = hmac.compare_digest(username.encode(), self._username.encode())
        if not (password_ok and username_ok):
            logger.warning("admin_login_failed")
            raise InvalidCredentialsError
        logger.info("admin_login_succeeded")
        return create_token(self._username, self._secret.get_secret_value(), self.token_ttl)

    def identify(self, token: str | None) -> str | None:
        """The admin username behind a session token, or None."""
        if not token or self._secret is None:
            return None
        return read_token(token, self._secret.get_secret_value())
