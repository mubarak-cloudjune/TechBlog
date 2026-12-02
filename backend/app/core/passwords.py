"""Password policy.

Kept in one place so signup and password reset cannot drift apart. The frontend
mirrors these rules, but the backend is the only authority.
"""

from __future__ import annotations

from app.core.config import get_settings
from app.core.exceptions import ValidationAppError


def validate_password(password: str, *, email: str | None = None) -> None:
    """Raise `ValidationAppError` (422) when `password` is not acceptable."""
    settings = get_settings()

    problems: list[str] = []
    if len(password) < settings.password_min_length:
        problems.append(f"Password must be at least {settings.password_min_length} characters.")
    if len(password) > settings.password_max_length:
        problems.append(f"Password must be at most {settings.password_max_length} characters.")
    if not any(character.isalpha() for character in password):
        problems.append("Password must contain at least one letter.")
    if not any(character.isdigit() for character in password):
        problems.append("Password must contain at least one number.")
    if email and password.strip().lower() == email.strip().lower():
        problems.append("Password must not be your email address.")

    if problems:
        raise ValidationAppError(
            "Password does not meet the security policy.",
            code="WEAK_PASSWORD",
            details=[{"field": "password", "message": problem} for problem in problems],
        )
