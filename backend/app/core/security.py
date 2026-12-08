"""Password hashing (argon2) and session tokens (JWT), with no framework code."""

from datetime import UTC, datetime, timedelta
from typing import Final

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

JWT_ALGORITHM: Final = "HS256"
JWT_ISSUER: Final = "faq-assistant"
JWT_AUDIENCE: Final = "faq-admin"
ADMIN_ROLE: Final = "admin"

# argon2id with the library's current recommended parameters.
_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Return an argon2id hash (salted, slow by design)."""
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Constant-time check of ``password`` against ``password_hash``."""
    try:
        return _hasher.verify(password_hash, password)
    except VerificationError, InvalidHashError:
        return False


def create_token(subject: str, secret: str, ttl: timedelta, now: datetime | None = None) -> str:
    """Signed, short-lived admin session token."""
    issued = now or datetime.now(UTC)
    claims = {
        "sub": subject,
        "role": ADMIN_ROLE,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": issued,
        "exp": issued + ttl,
    }
    return jwt.encode(claims, secret, algorithm=JWT_ALGORITHM)


def read_token(token: str, secret: str) -> str | None:
    """The admin username if the token is valid, unexpired and has the admin role."""
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],  # pinned: never trust the token's own "alg"
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError:
        return None
    if claims.get("role") != ADMIN_ROLE:
        return None
    # "sub" is required above, and PyJWT rejects a non-string subject.
    return str(claims["sub"])
