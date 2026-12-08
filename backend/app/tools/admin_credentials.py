"""Generate the admin settings for `.env`.

Usage (inside the backend container, interactive):
    python -m app.tools.admin_credentials

Asks for the admin password twice (never echoed, never stored), then prints
the three lines to paste into `.env`. Values are single-quoted so Docker
Compose keeps the `$` characters of the argon2 hash as they are.
"""

import getpass
import secrets
import sys
from collections.abc import Callable

from app.core.security import hash_password

MIN_PASSWORD_CHARS = 12
SECRET_BYTES = 48


def build_lines(username: str, password: str) -> list[str]:
    """The `.env` lines for one admin account and a fresh JWT secret."""
    return [
        f"APP_ADMIN_USERNAME='{username}'",
        f"APP_ADMIN_PASSWORD_HASH='{hash_password(password)}'",
        f"APP_JWT_SECRET='{secrets.token_urlsafe(SECRET_BYTES)}'",
    ]


def main(
    ask: Callable[[str], str] = input,
    ask_secret: Callable[[str], str] = getpass.getpass,
    out: Callable[[str], object] = print,
) -> int:
    """Prompt, validate and print. Returns a process exit code."""
    username = ask("Admin username [admin]: ").strip() or "admin"
    password = ask_secret(f"Admin password (min {MIN_PASSWORD_CHARS} characters): ")
    if len(password) < MIN_PASSWORD_CHARS:
        out(f"Password too short: use at least {MIN_PASSWORD_CHARS} characters.")
        return 1
    if ask_secret("Repeat the password: ") != password:
        out("The passwords don't match.")
        return 1
    out("\nAdd these lines to .env, then restart (make up):\n")
    for line in build_lines(username, password):
        out(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
